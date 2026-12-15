#!/usr/bin/env python3
"""Run one source-bound local image-capacity validation; no network or publication."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

parser = argparse.ArgumentParser()
parser.add_argument('--server', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--sanitize', action='store_true')
parser.add_argument('--driver')
parser.add_argument('tests', nargs='*')
args = parser.parse_args()
root = Path('/workspace/scratch/8c7f57c41726/darling')
args.output.mkdir(parents=True, exist_ok=False)
shutil.copyfile(__file__, args.output / 'run-evidence-source.py')
scoped = []
for directory in ('src', 'internal-include'):
    scoped.extend((p, 'server/' + str(p.relative_to(args.server)))
                  for p in (args.server / directory).rglob('*') if p.is_file())
for name in ('tests/host/image_generation_authority_test.cpp', 'tests/CMakeLists.txt', 'CMakeLists.txt'):
    scoped.append((args.server / name, 'server/' + name))
if args.driver:
    scoped.extend((p, 'server/' + str(p.relative_to(args.server)))
                  for p in (args.server / 'tests').rglob('*') if p.is_file())
for name in ('tests/image-generation-authority.py', 'tests/image-generation.py',
             'tools/install/publish-image-generation.py', 'cmake/guest-metadata-payloads.py'):
    scoped.append((root / name, 'root/' + name))
scoped = sorted({name: path for path, name in scoped}.items())
scoped = [(path, name) for name, path in scoped]

def manifest():
    return {name: {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
            for path, name in scoped for data in (path.read_bytes(),)}

def save(name, value):
    (args.output / name).write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')

before = manifest()
save('sources-before.json', before)
environment = os.environ.copy()
environment['PYTHONDONTWRITEBYTECODE'] = '1'
environment.pop('IMAGE_GENERATION_AUTHORITY_SANITIZE', None)
if args.sanitize:
    environment['IMAGE_GENERATION_AUTHORITY_SANITIZE'] = '1'
    environment['FILESYSTEM_AUTHORITY_SANITIZE'] = '1'
    environment['ASAN_OPTIONS'] = 'detect_leaks=0:halt_on_error=1'
    environment['UBSAN_OPTIONS'] = 'halt_on_error=1:print_stacktrace=1'
command = ['python3', '-I', '-B', str(root / 'tests/image-generation-authority.py'),
           '--server-root', str(args.server), *args.tests]
if args.driver:
    command = ['sh', str(args.server / 'tests' / args.driver), str(args.server)]
compiler = environment.get('CXX', 'c++')
metadata = {'argv': command, 'cwd': str(root), 'server': str(args.server),
            'root_head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip(),
            'server_head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=args.server, text=True).strip(),
            'environment': {key: environment.get(key) for key in
                            ('PATH', 'CXX', 'CC', 'LD_LIBRARY_PATH', 'LIBRARY_PATH', 'CPATH',
                             'CPLUS_INCLUDE_PATH', 'PYTHONPATH', 'PYTHONDONTWRITEBYTECODE',
                             'IMAGE_GENERATION_AUTHORITY_SANITIZE', 'FILESYSTEM_AUTHORITY_SANITIZE',
                             'ASAN_OPTIONS', 'UBSAN_OPTIONS')},
            'compiler_version': subprocess.check_output([compiler, '--version'], text=True),
            'python_version': subprocess.check_output(['python3', '--version'], text=True),
            'start_utc': datetime.datetime.now(datetime.timezone.utc).isoformat()}
save('execution-start.json', metadata)
start = time.monotonic()
with (args.output / 'output.log').open('wb') as log:
    result = subprocess.run(command, cwd=root, env=environment, stdout=log,
                            stderr=subprocess.STDOUT, timeout=240)
after = manifest()
save('sources-after.json', after)
metadata.update(exit_code=result.returncode, elapsed_seconds=time.monotonic() - start,
                finish_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                source_stable=before == after,
                output_sha256=hashlib.sha256((args.output / 'output.log').read_bytes()).hexdigest())
save('execution.json', metadata)
if result.returncode or before != after:
    for path, name in scoped:
        destination = args.output / 'source' / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, destination)
print(json.dumps(metadata, indent=2))
print((args.output / 'output.log').read_text()[-4000:])
raise SystemExit(result.returncode or (0 if before == after else 1))
