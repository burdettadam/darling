#!/usr/bin/env python3
"""Validate one exact target-scoped CMake patch in the recovered normal build."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import time

BASE = Path('/workspace/scratch/77906fa79d60')
SOURCE = BASE / 'normal-cli-source'
SERVER = SOURCE / 'src/external/darlingserver'
BUILD = BASE / 'normal-cli-build'
OUT = Path(__file__).resolve().parent
EVIDENCE = OUT.parent
ROOT_PIN = '520b10261e047e182bbf3ffaa1f8f75a7c6e73c6'
SERVER_PIN = '7bdf81a3d0cbd0938647a30b3c190e592275ce30'
PATCH_SHA256 = 'a43878c9c87d55842173aa4ebfcc924b4728b85c63a8fa05f55172bfd82d7d58'
RESERVE = 3 * 1024 ** 3

def digest(data):
    return hashlib.sha256(data).hexdigest()

def git(path, *arguments):
    return subprocess.check_output(['git', '-C', str(path), *arguments])

def state():
    return {
        'root_head': git(SOURCE, 'rev-parse', 'HEAD').decode().strip(),
        'server_head': git(SERVER, 'rev-parse', 'HEAD').decode().strip(),
        'root_status': git(SOURCE, 'status', '--porcelain=v1').decode(),
        'server_status': git(SERVER, 'status', '--porcelain=v1').decode(),
        'server_patch_sha256': digest(git(SERVER, 'diff', '--binary')),
        'generated_rpc_sha256': digest((BUILD / 'src/external/darlingserver/include/darlingserver/rpc.h').read_bytes()),
    }

before = state()
assert before['root_head'] == ROOT_PIN and before['server_head'] == SERVER_PIN, before
assert before['server_status'] == ' M tests/CMakeLists.txt\n', before
assert before['server_patch_sha256'] == PATCH_SHA256, before
assert git(SOURCE, 'diff', '--name-only').decode().splitlines() == ['src/external/darlingserver']
assert digest((OUT / 'generated-rpc-system-include.patch').read_bytes()) == PATCH_SHA256
configuration = json.loads((EVIDENCE / 'configure-2.json').read_text())
assert configuration['exit_code'] == 0 and configuration['source_head'] == ROOT_PIN
cmake = Path(configuration['argv'][0])
environment = dict(os.environ, **configuration['environment'])
environment['MAKEFLAGS'] = ''
environment['MFLAGS'] = ''
flags = BUILD / 'src/external/darlingserver/tests/CMakeFiles/dserver_process_filesystem_test.dir/flags.make'
new_flags = flags.read_text()
old_flags = (OUT / 'original-target-flags.make').read_text()
generated_include = str(BUILD / 'src/external/darlingserver/include')
assert '-isystem ' + generated_include in new_flags
assert '-I' + generated_include + ' ' not in new_flags
for language in ('C', 'CXX'):
    old = next(line for line in old_flags.splitlines() if line.startswith(language + '_FLAGS ='))
    new = next(line for line in new_flags.splitlines() if line.startswith(language + '_FLAGS ='))
    assert old == new, (old, new)
(OUT / 'corrected-target-flags.make').write_text(new_flags)

def execute(label, command, timeout):
    log = OUT / (label + '.log')
    receipt_path = OUT / (label + '.json')
    assert not log.exists() and not receipt_path.exists()
    started = time.monotonic()
    wall_started = datetime.now(timezone.utc).isoformat()
    capacities = []
    stop = None
    process = None
    with log.open('xb') as output:
        while True:
            capacity = os.statvfs(BASE)
            free = capacity.f_bavail * capacity.f_frsize
            elapsed = time.monotonic() - started
            capacities.append({'elapsed_seconds': round(elapsed, 3), 'available_disk_bytes': free})
            if free < RESERVE:
                stop = 'disk_reserve'
                break
            if elapsed > timeout:
                stop = 'timeout'
                break
            if process is None:
                process = subprocess.Popen(command, env=environment, cwd=BASE, stdout=output,
                                           stderr=subprocess.STDOUT, start_new_session=True)
            if process.poll() is not None:
                break
            time.sleep(1)
        if stop and process and process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
    after = state()
    receipt = {
        'argv': command, 'time_started_utc': wall_started,
        'seconds': round(time.monotonic() - started, 3),
        'exit_code': process.returncode if process else None, 'stop_reason': stop,
        'reserve_bytes': RESERVE, 'timeout_seconds': timeout,
        'source_before': before, 'source_after': after, 'source_unchanged': before == after,
        'patch': 'generated-rpc-system-include.patch', 'patch_sha256': PATCH_SHA256,
        'configure_receipt': str(EVIDENCE / 'configure-2.json'),
        'configure_receipt_sha256': digest((EVIDENCE / 'configure-2.json').read_bytes()),
        'log': log.name, 'log_sha256': digest(log.read_bytes()),
        'initial_capacity': capacities[0], 'final_capacity': capacities[-1],
        'minimum_free_disk_bytes': min(item['available_disk_bytes'] for item in capacities),
        'system_installation': False, 'guest_execution': False,
        'scope': 'Actual normal CMake host target with a recorded uncommitted CMake patch',
    }
    receipt_path.write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({key: receipt[key] for key in ('argv', 'seconds', 'exit_code', 'stop_reason',
                                                 'source_unchanged', 'log', 'log_sha256')}), flush=True)
    if stop or receipt['exit_code'] or not receipt['source_unchanged']:
        print('\n'.join(log.read_text(errors='replace').splitlines()[-60:]), flush=True)
        raise SystemExit(1)

execute('corrected-normal-target-build',
        [str(cmake), '--build', str(BUILD), '--target', 'dserver_process_filesystem_test', '--parallel', '2'], 1200)
execute('corrected-normal-target-ctest',
        [str(cmake.parent / 'ctest'), '--test-dir', str(BUILD / 'src/external/darlingserver/tests'),
         '--verbose', '--output-on-failure', '-R', '^darlingserver_process_filesystem$'], 120)
