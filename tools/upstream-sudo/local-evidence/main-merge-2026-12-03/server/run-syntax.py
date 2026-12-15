import json
from pathlib import Path
import shlex
import subprocess
import sys
import time

evidence = Path(__file__).resolve().parent
build = Path('/workspace/scratch/77906fa79d60/normal-cli-build')
source = Path('/workspace/scratch/79e0bb195ad2/server-main-merge')
old = '/workspace/scratch/77906fa79d60/normal-cli-source/src/external/darlingserver'
compiler = '/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/clang++'
values = {}
for line in (build / 'src/external/darlingserver/CMakeFiles/darlingserver.dir/flags.make').read_text().splitlines():
    if ' = ' in line:
        key, value = line.split(' = ', 1)
        values[key] = shlex.split(value.replace(old, str(source)))
flags = sum((values[key] for key in ('CXX_DEFINES', 'CXX_INCLUDES', 'CXX_FLAGS')), [])
name = sys.argv[1]
command = [compiler, *flags, '-fsyntax-only', str(source / 'src' / name)]
started = time.monotonic()
result = subprocess.run(command, cwd=build, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=90)
(evidence / (name + '.syntax.stdout.txt')).write_text(result.stdout)
receipt = dict(command=command, cwd=str(build), exit=result.returncode, seconds=round(time.monotonic()-started, 3))
(evidence / (name + '.syntax.receipt.json')).write_text(json.dumps(receipt, indent=2) + '\n')
print(f'{name}: exit={result.returncode} elapsed={receipt["seconds"]}s')
print(result.stdout[-3000:])
raise SystemExit(result.returncode)
