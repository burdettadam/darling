#!/usr/bin/env python3
"""Bring the remaining three production targets under the final generated Git header."""
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import time

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('focused', HERE / 'run-focused.py')
focused = importlib.util.module_from_spec(spec)
spec.loader.exec_module(focused)
SOURCE, BUILD = focused.SOURCE, focused.BUILD
EVIDENCE = HERE / 'final-generated-config'
previous_path = HERE / 'final-libinfo-link-2/receipt.json'
previous = json.loads(previous_path.read_text())
assert previous['state'] == 'passed'
expected = previous['final_expected']
assert not EVIDENCE.exists()
EVIDENCE.mkdir()
header = BUILD / 'src/include/darling-config.h'
header_text = header.read_text()
revision = re.search(r'^#define\s+GIT_COMMIT_HASH\s+"([0-9a-f]+)"', header_text, re.MULTILINE)
assert revision and len(revision.group(1)) >= 7 and expected['root'].startswith(revision.group(1))
receipt = {'state': 'running', 'scope': 'Incremental darlingserver/mldr/system_kernel build after final configure regenerated the Git revision header. The final system_info/system_dnssd targets already passed under that same configuration. No CTest or configure repetition.',
           'source_reference': str(previous_path), 'expected': expected,
           'generated_header': {'path': str(header), 'sha256': focused.digest(header), 'git_revision': revision.group(1)},
           'jobs': 2, 'reserve_bytes': focused.RESERVE, 'commands': []}
path = EVIDENCE / 'receipt.json'
def save(): path.write_text(json.dumps(receipt, indent=2) + '\n')
try:
    assert focused.source_snapshot(expected) == previous['tested_sources']
    free = shutil.disk_usage(BUILD).free
    assert free >= focused.RESERVE
    cmake = focused.cache_values()['CMAKE_COMMAND']
    argv = [cmake, '--build', str(BUILD), '--parallel', '2', '--target', 'darlingserver', 'mldr', 'system_kernel']
    log = EVIDENCE / '01-final-generated-targets.log'
    command = {'name': '01-final-generated-targets', 'argv': argv, 'cwd': str(BUILD), 'timeout_seconds': 900,
               'stdout_stderr': str(log), 'minimum_free_bytes': free, 'state': 'running'}
    receipt['commands'].append(command); save()
    started = time.monotonic(); next_progress = started + 15; failure = None
    with log.open('xb') as output:
        proc = subprocess.Popen(argv, cwd=BUILD, stdout=output, stderr=subprocess.STDOUT, start_new_session=True)
        while proc.poll() is None:
            free = shutil.disk_usage(BUILD).free
            command['minimum_free_bytes'] = min(command['minimum_free_bytes'], free)
            if free < focused.RESERVE or time.monotonic() - started > 900:
                failure = 'reserve or timeout reached'; os.killpg(proc.pid, signal.SIGTERM)
                try: proc.wait(timeout=10)
                except subprocess.TimeoutExpired: os.killpg(proc.pid, signal.SIGKILL); proc.wait(timeout=10)
                break
            if time.monotonic() >= next_progress:
                print(json.dumps({'stage': command['name'], 'seconds': int(time.monotonic() - started), 'free_bytes': free}), flush=True)
                save(); next_progress = time.monotonic() + 15
            time.sleep(0.25)
    command.update(exit_code=proc.wait(), elapsed_seconds=round(time.monotonic() - started, 3),
                   free_bytes_after=shutil.disk_usage(BUILD).free, log_sha256=focused.digest(log))
    command['minimum_free_bytes'] = min(command['minimum_free_bytes'], command['free_bytes_after'])
    command['state'] = 'passed' if command['exit_code'] == 0 and failure is None and command['minimum_free_bytes'] >= focused.RESERVE else 'failed'
    save(); print(json.dumps({k: command[k] for k in ('name', 'state', 'exit_code', 'elapsed_seconds', 'minimum_free_bytes')}), flush=True)
    assert command['state'] == 'passed', str(log)
    assert focused.source_snapshot(expected) == previous['tested_sources']
    assert focused.digest(header) == receipt['generated_header']['sha256']
    receipt['state'] = 'passed'; save()
    print('PASS all five production targets cover final generated configuration at ' + expected['root'], flush=True)
except BaseException as error:
    receipt['state'] = 'failed'; receipt['failure'] = str(error); save(); raise
