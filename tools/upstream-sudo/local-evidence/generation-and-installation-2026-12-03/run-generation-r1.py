import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

root = Path('/workspace/scratch/8c7f57c41726/darling')
evidence = Path('/workspace/scratch/77906fa79d60/generation-authority-r1')
evidence.mkdir(exist_ok=True)
label, *command = sys.argv[1:]
paths = ['tests/image-generation-authority.py']
server = root / 'src/external/darlingserver'
paths += ['src/external/darlingserver/' + name for name in (
    'src/filesystem-authority.cpp', 'tests/host/image_generation_authority_test.cpp',
    'src/image-generation.cpp', 'tests/image-generation-authority.md')]
def state():
    return {name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in paths}
before = state()
snapshot = evidence / (label + '-source')
for name in paths:
    target = snapshot / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes((root / name).read_bytes())
started = time.monotonic()
result = subprocess.run(command, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        env=dict(os.environ), timeout=180)
log = evidence / (label + '.log')
log.write_bytes(result.stdout)
after = state()
receipt = {'label': label, 'command': command, 'cwd': str(root), 'returncode': result.returncode,
           'seconds': time.monotonic() - started, 'before': before, 'after': after,
           'source_stable': before == after, 'log_sha256': hashlib.sha256(result.stdout).hexdigest(),
           'root_head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip(),
           'server_head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=server, text=True).strip(),
           'environment': {key: os.environ[key] for key in ['IMAGE_GENERATION_AUTHORITY_SANITIZE', 'ASAN_OPTIONS', 'UBSAN_OPTIONS'] if key in os.environ}}
(evidence / (label + '.json')).write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps({key: receipt[key] for key in ['label', 'returncode', 'seconds', 'source_stable', 'log_sha256']}))
print(result.stdout.decode()[-10000:])
sys.exit(0 if before == after else 3)
