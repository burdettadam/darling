#!/usr/bin/env python3
"""Check only the published Libinfo dependency join after all selected tests passed."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import time

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('focused', HERE / 'run-focused.py')
focused = importlib.util.module_from_spec(spec)
spec.loader.exec_module(focused)
SOURCE, BUILD = focused.SOURCE, focused.BUILD
EVIDENCE = HERE / 'final-libinfo-link-2'
OLD = 'd750c6a7ea0fa76b92c2755592706051ebfa4a07'
NEW = '784cccc30a49f49cb583a809a46abecd651bcb96'
TREE = '14869ff9e975da5e83e3d042e5a1f98908b73c2a'
LIBINFO = '0c1e8376fe41ab49172ae0cc0062e0a5a4abe9e8'
expected = {'root': NEW, 'darlingserver': '04fca0b245fa390097d953e4212bb5284856433d',
            'xnu': '70339e50e7926448f75f7591e5b5723b8c06b8e5', 'Libinfo': LIBINFO}
assert not EVIDENCE.exists()
EVIDENCE.mkdir()
receipt = {'state': 'running', 'scope': 'Final root synchronization, separate configure, and system_info/system_dnssd targets only. No CTest or runtime target repetition.',
           'preserved_delta_preflight_attempt': str(HERE / 'final-libinfo-link/receipt.json'),
           'old_root': OLD, 'final_expected': expected, 'expected_tree': TREE,
           'jobs': 2, 'reserve_bytes': focused.RESERVE, 'commands': [],
           'prior_11_test_receipt': str(HERE / 'attempt-3/receipt.json')}
path = EVIDENCE / 'receipt.json'
def save():
    path.write_text(json.dumps(receipt, indent=2) + '\n')
def run(name, argv, cwd=BUILD, timeout=600):
    free = shutil.disk_usage(BUILD).free
    assert free >= focused.RESERVE
    log = EVIDENCE / (name + '.log')
    command = {'name': name, 'argv': list(map(str, argv)), 'cwd': str(cwd),
               'timeout_seconds': timeout, 'stdout_stderr': str(log),
               'minimum_free_bytes': free, 'state': 'running'}
    receipt['commands'].append(command); save()
    started = time.monotonic()
    next_progress = started + 15
    failure = None
    with log.open('xb') as output:
        proc = subprocess.Popen(command['argv'], cwd=cwd, stdout=output,
                                stderr=subprocess.STDOUT, start_new_session=True)
        while proc.poll() is None:
            free = shutil.disk_usage(BUILD).free
            command['minimum_free_bytes'] = min(command['minimum_free_bytes'], free)
            if free < focused.RESERVE or time.monotonic() - started > timeout:
                failure = 'reserve or bounded timeout reached'
                os.killpg(proc.pid, signal.SIGTERM)
                try: proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL); proc.wait(timeout=10)
                break
            if time.monotonic() >= next_progress:
                print(json.dumps({'stage': name, 'seconds': int(time.monotonic() - started), 'free_bytes': free}), flush=True)
                save(); next_progress = time.monotonic() + 15
            time.sleep(0.25)
    command.update(exit_code=proc.wait(), elapsed_seconds=round(time.monotonic() - started, 3),
                   free_bytes_after=shutil.disk_usage(BUILD).free, log_sha256=focused.digest(log))
    command['minimum_free_bytes'] = min(command['minimum_free_bytes'], command['free_bytes_after'])
    command['state'] = 'passed' if command['exit_code'] == 0 and failure is None and command['minimum_free_bytes'] >= focused.RESERVE else 'failed'
    save(); print(json.dumps({k: command[k] for k in ('name', 'state', 'exit_code', 'elapsed_seconds', 'minimum_free_bytes')}), flush=True)
    assert command['state'] == 'passed', f'{name} failed: {log}'

try:
    assert focused.git(SOURCE, 'rev-parse', 'HEAD') == OLD
    assert not focused.git(SOURCE, 'status', '--porcelain', '--untracked-files=normal', '--ignore-submodules=all')
    checkpoint = 'refs/normal-main-merge/2026-12-04/root-before-published-libinfo'
    existing = subprocess.run(['git', '-C', str(SOURCE), 'rev-parse', '--verify', checkpoint],
                              text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if existing.returncode == 0:
        assert existing.stdout.strip() == OLD
        receipt['existing_shared_checkpoint'] = {'ref': checkpoint, 'commit': OLD}; save()
    else:
        run('01-preserve-tested-root', ['git', 'update-ref', checkpoint, OLD, '0' * 40], SOURCE, 30)
    run('02-fetch-final-root', ['git', 'fetch', '--no-tags', '--no-recurse-submodules',
        '/workspace/scratch/8c7f57c41726/darling', NEW + ':refs/normal-main-merge/2026-12-04/root-final-libinfo'], SOURCE, 120)
    assert focused.git(SOURCE, 'rev-parse', NEW + '^{tree}') == TREE
    receipt['changed_root_paths'] = focused.git(SOURCE, 'diff', '--name-only', OLD, NEW).splitlines()
    nonimplementation = {
        'tools/upstream-sudo/local-evidence/main-merge-2026-12-03/README.md',
        'tools/upstream-sudo/local-evidence/main-merge-2026-12-03/preparation/published-libinfo-sync.json',
        'tools/upstream-sudo/local-evidence/main-merge-2026-12-03/publication/libinfo/browser-merge.json',
    }
    receipt['nonimplementation_delta'] = sorted(set(receipt['changed_root_paths']) & nonimplementation)
    receipt['implementation_delta'] = sorted(set(receipt['changed_root_paths']) - nonimplementation)
    assert receipt['implementation_delta'] == ['src/CMakeLists.txt', 'src/external/Libinfo']
    receipt['ordered_parents'] = focused.git(SOURCE, 'show', '-s', '--format=%P', NEW).split()
    assert focused.git(SOURCE, 'show', '-s', '--format=%P', OLD).split() == receipt['ordered_parents']
    provider = SOURCE / 'src/external/Libinfo'
    assert focused.git(provider, 'rev-parse', 'HEAD') == LIBINFO
    delta = focused.git(provider, 'diff', '--numstat', '52801f36331f16328d8c532684b207933196ff8a', LIBINFO)
    assert delta == '2\t0\tCMakeLists.txt'
    receipt['libinfo_delta'] = {'source_files_changed': False, 'cmake_added_lines': 2, 'cmake_deleted_lines': 0}
    run('03-checkout-final-root', ['git', '-c', 'submodule.recurse=false', 'checkout', '--detach', NEW], SOURCE, 120)
    receipt['tested_sources'] = focused.source_snapshot(expected)
    cache = focused.cache_values()
    cmake = cache['CMAKE_COMMAND']
    receipt['toolchain'] = {k: cache.get(k) for k in ('CMAKE_COMMAND', 'CMAKE_C_COMPILER', 'CMAKE_CXX_COMPILER', 'CMAKE_BUILD_TYPE', 'CMAKE_MAKE_PROGRAM')}
    save()
    run('04-configure-final-libinfo', [cmake, '-S', SOURCE, '-B', BUILD,
        '-DHOST_CC:FILEPATH=' + cache['CMAKE_C_COMPILER']], timeout=600)
    run('05-link-final-libinfo', [cmake, '--build', BUILD, '--parallel', '2', '--target',
        'system_info', 'system_dnssd'], timeout=900)
    receipt['after'] = focused.source_snapshot(expected)
    assert receipt['after'] == receipt['tested_sources']
    receipt['free_bytes_after'] = shutil.disk_usage(BUILD).free
    receipt['state'] = 'passed'; save()
    print('PASS final published Libinfo configure/link join: ' + str(path), flush=True)
except BaseException as error:
    receipt['state'] = 'failed'; receipt['failure'] = str(error); save(); raise
