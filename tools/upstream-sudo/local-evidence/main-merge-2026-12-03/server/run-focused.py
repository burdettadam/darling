import json
import os
from pathlib import Path
import subprocess
import sys
import time

root = Path('/workspace/scratch/79e0bb195ad2/server-main-merge')
evidence = Path(__file__).resolve().parent
env = dict(os.environ, CXX='/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/clang++', CC='/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/clang', SANITIZE='undefined -fsanitize-trap=all')
test = sys.argv[1]
command = ['sh', 'tests/run-host.sh', test]
if test == 'blocking_offload_multi':
    command[-1] = 'blocking_offload'
    env['SINGLE_THREADED'] = '0'
if test == 'exec_attempts':
    command = ['sh', 'tests/run-exec-attempts.sh']
started = time.monotonic()
result = subprocess.run(command, cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
(evidence / (test + '.stdout.txt')).write_text(result.stdout)
receipt = dict(test=test, command=command, cwd=str(root), env={key: env[key] for key in ('CXX', 'CC', 'SINGLE_THREADED', 'SANITIZE') if key in env}, exit=result.returncode, seconds=round(time.monotonic()-started, 3))
(evidence / (test + '.receipt.json')).write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps(receipt))
print(result.stdout[-2200:])
raise SystemExit(result.returncode)
