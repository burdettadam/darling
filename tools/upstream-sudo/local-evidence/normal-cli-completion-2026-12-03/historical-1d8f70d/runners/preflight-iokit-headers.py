#!/usr/bin/env python3
"""Enumerate dependencies for remaining actual IOKit target units, without compiling."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time

base = Path('/workspace/scratch/77906fa79d60')
build = base / 'normal-cli-build'
source = base / 'normal-cli-source'
evidence = Path(__file__).resolve().parent / sys.argv[1]
evidence.mkdir(exist_ok=False)
target = build / 'src/external/IOKitUser/CMakeFiles/IOKit.dir'
flags_text = (target / 'flags.make').read_text()
flags = dict(re.findall(r'^([A-Z_]+) = (.*)$', flags_text, re.M))
custom = dict(re.findall(r'^# Custom flags: (.+)_FLAGS = (.*)$', flags_text, re.M))
rows = re.findall(r'^  "([^"]+)" "([^"]+)" "gcc" "([^"]+)"',
                  (target / 'DependInfo.cmake').read_text(), re.M)
selected = [row for row in rows if not (build / row[1]).exists()]
configuration = json.loads((base / 'normal-cli-build-evidence/configure-9.json').read_text())
environment = dict(os.environ, **configuration['environment'])
compiler = base / 'native-prerequisites/root/usr/lib/llvm-19/bin/clang'
started = time.monotonic()


def run(item):
    number, row = item
    path, obj, _ = row
    language = 'CXX' if Path(path).suffix in ['.cpp', '.cc', '.cxx', '.mm'] else 'C'
    deps = evidence / f'{number:02d}.d'
    stderr = evidence / f'{number:02d}.stderr'
    arguments = []
    for kind in ['DEFINES', 'INCLUDES', 'FLAGS']:
        arguments.extend(shlex.split(flags[language + '_' + kind]))
    arguments.extend(shlex.split(custom.get(obj, '')))
    command = [str(compiler), *arguments, '-M', '-MG', '-MT', 'probe',
               '-MF', str(deps), path]
    with stderr.open('wb') as log:
        result = subprocess.run(command, cwd=build, env=environment,
                                stdout=log, stderr=subprocess.STDOUT, timeout=30)
    dependencies = shlex.split(deps.read_text().replace('\\\n', ' '))[1:] if deps.exists() else []
    missing = [name for name in dependencies if not (build / name).exists()]
    return dict(source=path, object=obj, argv=command, exit_code=result.returncode,
                dependency_count=len(dependencies), missing_dependencies=missing,
                stderr=stderr.name, dependency_file=deps.name if deps.exists() else None,
                source_sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest())


with ThreadPoolExecutor(max_workers=2) as pool:
    results = list(pool.map(run, enumerate(selected)))
missing = sorted({path for row in results for path in row['missing_dependencies']})
resolved = []
sdk = source / 'Developer/Platforms/MacOSX.platform/Developer/SDKs/MacOSX.sdk/usr/include'
for path in missing:
    candidate = sdk / path
    resolved.append(dict(include=path, sdk_symlink=str(candidate),
                         is_symlink=candidate.is_symlink(),
                         target=os.readlink(candidate) if candidate.is_symlink() else None,
                         resolved=str(candidate.resolve())))
report = dict(kind='bounded-iokit-remaining-header-dependency-preflight',
              target_source_count=len(rows), remaining_sources=len(selected),
              seconds=round(time.monotonic() - started, 3), jobs=2,
              all_preprocessors_succeeded=all(row['exit_code'] == 0 for row in results),
              missing_dependencies=resolved, sources=results,
              production_sources_edited=False, implementation_bodies_inspected=False,
              object_code_generated=False, guest_execution=False)
(evidence / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({key: report[key] for key in ['target_source_count', 'remaining_sources',
      'seconds', 'all_preprocessors_succeeded', 'missing_dependencies']}, indent=2))
