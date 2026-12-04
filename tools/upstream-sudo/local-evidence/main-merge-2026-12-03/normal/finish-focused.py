#!/usr/bin/env python3
"""Finish only the failed and unstarted CTests after the isolated fixture repair."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import time
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('focused', HERE / 'run-focused.py')
focused = importlib.util.module_from_spec(spec)
spec.loader.exec_module(focused)
SOURCE, BUILD = focused.SOURCE, focused.BUILD
EVIDENCE = HERE / 'attempt-3'
OLD = '9957dfe4971b103d5b8deac6d2ad1c4b7480194e'
NEW = 'd750c6a7ea0fa76b92c2755592706051ebfa4a07'
TREE = '78a15720050441c9520cdcca604930854c7f9135'
FIXTURE = 'tests/mldr/xnu_exec_transition.c'
TESTS = ['mldr_xnu_exec_transition', 'xnu_credential_pairs_client', 'xnu_process_info_credentials']
prior = json.loads((HERE / 'attempt-1/receipt.json').read_text())
assert prior['state'] == 'failed' and prior['commands'][-1]['name'] == '06-focused-ctests'
assert not EVIDENCE.exists()
EVIDENCE.mkdir()
receipt = {'state': 'running', 'prior_attempt': str(HERE / 'attempt-1/receipt.json'),
           'preserved_checkpoint_preflight_attempt': str(HERE / 'attempt-2/receipt.json'),
           'old_root': OLD, 'new_root': NEW, 'new_tree': TREE, 'only_changed_source': FIXTURE,
           'tests': TESTS, 'jobs': 2, 'reserve_bytes': focused.RESERVE, 'commands': [],
           'scope': 'Clean normal root synchronization to fixture-only amended merge, then exactly the one failed and two unstarted CTests. No rebuild or repeat of passing tests.'}
path = EVIDENCE / 'receipt.json'
def save():
    path.write_text(json.dumps(receipt, indent=2) + '\n')
def run(name, argv, cwd=BUILD, timeout=120):
    free = shutil.disk_usage(BUILD).free
    assert free >= focused.RESERVE
    log = EVIDENCE / (name + '.log')
    command = {'name': name, 'argv': list(map(str, argv)), 'cwd': str(cwd),
               'timeout_seconds': timeout, 'stdout_stderr': str(log),
               'minimum_free_bytes': free, 'state': 'running'}
    receipt['commands'].append(command); save()
    started = time.monotonic()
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
            time.sleep(0.25)
    command.update(exit_code=proc.wait(), elapsed_seconds=round(time.monotonic() - started, 3),
                   free_bytes_after=shutil.disk_usage(BUILD).free, log_sha256=focused.digest(log))
    command['minimum_free_bytes'] = min(command['minimum_free_bytes'], command['free_bytes_after'])
    command['state'] = 'passed' if command['exit_code'] == 0 and failure is None and command['minimum_free_bytes'] >= focused.RESERVE else 'failed'
    save(); print(json.dumps({k: command[k] for k in ('name', 'state', 'exit_code', 'elapsed_seconds', 'minimum_free_bytes')}), flush=True)
    assert command['state'] == 'passed', f'{name} failed: {log}'
    return log

try:
    expected = dict(prior['expected'])
    assert expected['root'] == OLD
    receipt['before'] = focused.source_snapshot(expected)
    checkpoint = 'refs/normal-main-merge/2026-12-04/root-pre-fixture'
    existing = subprocess.run(['git', '-C', str(SOURCE), 'rev-parse', '--verify', checkpoint],
                              text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if existing.returncode == 0:
        assert existing.stdout.strip() == OLD, 'Existing checkpoint differs from tested root'
        receipt['existing_shared_checkpoint'] = {'ref': checkpoint, 'commit': OLD}
        save()
    else:
        run('01-preserve-tested-root', ['git', 'update-ref', checkpoint, OLD, '0' * 40], SOURCE)
    run('02-fetch-fixture-amendment', ['git', 'fetch', '--no-tags', '--no-recurse-submodules',
        '/workspace/scratch/8c7f57c41726/darling', NEW + ':refs/normal-main-merge/2026-12-04/root-fixture-fixed'], SOURCE)
    assert focused.git(SOURCE, 'rev-parse', NEW + '^{tree}') == TREE
    assert focused.git(SOURCE, 'diff', '--name-only', OLD, NEW).splitlines() == [FIXTURE]
    assert focused.git(SOURCE, 'show', '-s', '--format=%P', OLD) == focused.git(SOURCE, 'show', '-s', '--format=%P', NEW)
    run('03-checkout-fixture-amendment', ['git', '-c', 'submodule.recurse=false', 'checkout', '--detach', NEW], SOURCE)
    expected['root'] = NEW
    receipt['tested_sources'] = focused.source_snapshot(expected)
    receipt['fixture_sha256'] = focused.digest(SOURCE / FIXTURE)
    cache = focused.cache_values()
    ctest = cache['CMAKE_CTEST_COMMAND']
    regex = '^(' + '|'.join(map(re.escape, TESTS)) + ')$'
    registration = run('04-three-test-registration', [ctest, '--test-dir', BUILD, '--show-only=json-v1', '-R', regex], timeout=30)
    assert sorted(t['name'] for t in json.loads(registration.read_text())['tests']) == sorted(TESTS)
    run('05-three-ctests', [ctest, '--test-dir', BUILD, '--output-on-failure', '--no-tests=error',
        '--stop-on-failure', '--timeout', '120', '--parallel', '2', '-R', regex,
        '--output-junit', EVIDENCE / 'focused-tests.xml'], timeout=240)
    receipt['after'] = focused.source_snapshot(expected)
    assert receipt['after'] == receipt['tested_sources']
    old_xml = ET.parse(HERE / 'attempt-1/focused-tests.xml').getroot()
    new_xml = ET.parse(EVIDENCE / 'focused-tests.xml').getroot()
    old_passes = sorted(t.attrib['name'] for t in old_xml.findall('testcase')
                        if t.find('failure') is None and t.find('skipped') is None)
    new_passes = sorted(t.attrib['name'] for t in new_xml.findall('testcase')
                        if t.find('failure') is None and t.find('skipped') is None)
    assert new_passes == sorted(TESTS)
    assert not set(old_passes) & set(new_passes)
    assert sorted(old_passes + new_passes) == sorted(focused.TESTS)
    receipt['combined_results'] = {'prior_passes': old_passes, 'new_passes': new_passes,
                                   'total_distinct_passed': len(old_passes + new_passes),
                                   'production_sources_and_gitlinks_unchanged_between_roots': True}
    receipt['state'] = 'passed'; save()
    print('PASS all 11 selected CTests across the preserved first attempt and focused repair continuation: ' + str(path), flush=True)
except BaseException as error:
    receipt['state'] = 'failed'; receipt['failure'] = str(error); save(); raise
