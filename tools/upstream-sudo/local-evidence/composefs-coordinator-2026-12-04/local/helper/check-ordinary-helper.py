#!/usr/bin/env python3
"""Ordinary-process checks of the actual dedicated helper, without mounting."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--helper', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
helper = args.helper.resolve(strict=True)
records = []

def check(name, arguments, expected_errno, code=None):
    command = [str(helper), *arguments] if code is None else [
        sys.executable, '-I', '-B', '-c', code, str(helper), *arguments]
    run = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, timeout=5,
                         env={'LC_ALL': 'C', 'OPENSSL_CONF': '/dev/null'})
    assert run.returncode == 2 and run.stdout == f'DSCM1 ERR {expected_errno}\n'.encode(), (
        name, run.returncode, run.stdout, run.stderr)
    records.append({'name': name, 'status': 'passed', 'returncode': run.returncode,
        'stdout': run.stdout.decode(), 'stderr': run.stderr.decode(), 'expected_errno': expected_errno})

for name, arguments in [('empty', []), ('profile', ['profile']), ('gc', ['gc']),
        ('mount-command', ['mount', 'a' * 64]), ('uppercase', ['A' * 64]),
        ('extra-path', ['a' * 64, '/tmp/target']), ('short', ['a' * 63]), ('nonhex', ['g' * 64])]:
    check(name, arguments, 22)
check('closed-inherited-repository', ['a' * 64], 9)
launcher = '''import fcntl,os,sys
helper,repo,target,digest=sys.argv[1:]
held=[]
for path in (repo,target):
 fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC)
 held.append(fcntl.fcntl(fd,fcntl.F_DUPFD_CLOEXEC,5));os.close(fd)
os.dup2(held[0],3,inheritable=True);os.dup2(held[1],4,inheritable=True)
for fd in held:os.close(fd)
os.execve(helper,[helper,digest],{'LC_ALL':'C','OPENSSL_CONF':'/dev/null'})
'''
with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    repo, target, regular_file = root / 'repo', root / 'target', root / 'file'
    repo.mkdir()
    target.mkdir()
    regular_file.write_text('fixture')
    check('regular-file-repository', [str(regular_file), str(target), 'a' * 64], 20, launcher)
    check('regular-file-target', [str(repo), str(regular_file), 'a' * 64], 20, launcher)
    # Upstream reports its missing-metadata structural RepositoryOpenError,
    # which has no native errno. The documented structural mapping is EINVAL.
    check('missing-repository-metadata', [str(repo), str(target), 'a' * 64], 22, launcher)
    (target / 'unexpected').write_text('fixture')
    check('nonempty-target', [str(repo), str(target), 'a' * 64], 39, launcher)
value = {'format': 1, 'uid': os.getuid(), 'euid': os.geteuid(),
    'helper_sha256': hashlib.sha256(helper.read_bytes()).hexdigest(), 'checks': records,
    'native_mount_executed': False,
    'initial_test_expectation_correction': {'case': 'missing-repository-metadata',
        'initial_expected_errno': 2, 'observed_returncode': 2, 'observed_stdout': 'DSCM1 ERR 22\n',
        'reason': 'The initial expectation incorrectly treated an upstream structural RepositoryOpenError as a native ENOENT. The documented no-native-errno mapping is EINVAL; no implementation change was made.'}}
args.output.write_text(json.dumps(value, indent=2) + '\n')
print(json.dumps({'checks': len(records), 'all_passed': True, 'uid': os.getuid(),
                  'helper_sha256': value['helper_sha256']}))
