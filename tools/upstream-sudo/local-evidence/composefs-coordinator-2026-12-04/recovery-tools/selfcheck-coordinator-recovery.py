#!/usr/bin/env python3
"""Ordinary synthetic controls for the offline receipt recovery driver."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

path = Path(__file__).with_name('verify-composefs-coordinator.py')
compile(path.read_text(), str(path), 'exec')
spec = importlib.util.spec_from_file_location('prepared_coordinator_recovery', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
checks = []


def check(name, operation, accepted):
    try:
        operation()
        assert accepted, name
    except ValueError:
        assert not accepted, name
    checks.append({'name': name, 'passed': True})


def log(*, counts=(20, 33, 11, 19), skip=False, first_skip=False, passes=71, total=71,
        reason='strace is unavailable; native VM controls remain mandatory'):
    lines = []
    for index, count in enumerate(counts):
        chosen = (skip and index == 3) or (first_skip and index == 0)
        if chosen:
            lines.append('test_native_tooling ... skipped ' + repr(reason))
        lines += [f'Ran {count} tests in 0.125s', '', 'OK (skipped=1)' if chosen else 'OK', '']
    lines += ['PASS: native coordinator mechanic ' + str(index) for index in range(passes)]
    lines += [str(total) + ' coordinator checks passed', '']
    return ''.join('2026-12-04T12:00:00.0000000Z ' + line + '\n' for line in lines).encode()


for name, raw, accepted in (
    ('complete-ci-summaries', log(), True),
    ('changed-vm-count-refused', log(counts=(22, 33, 11, 19)), False),
    ('optional-host-prerequisite-skip', log(skip=True), True),
    ('required-suite-skip', log(first_skip=True), False),
    ('changed-source-fd-count', log(counts=(20, 33, 11, 18)), False),
    ('missing-coordinator-pass-line', log(passes=70), False),
    ('wrong-host-skip-reason', log(skip=True, reason='test intentionally disabled'), False),
):
    check(name, lambda raw=raw: module.ci_checks(raw, (20, 33, 11, 19)), accepted)

check('explicit-updated-vm-count-accepted',
      lambda: module.ci_checks(log(counts=(22, 33, 11, 19)), (22, 33, 11, 19)), True)
check('verification-requires-explicit-vm-count',
      lambda: module.verify(SimpleNamespace(expected_vm_tests=None,
          expected_startup_tests=33, expected_coordinator_checks=71)), False)


def extract_without_counts():
    original_argv, original_extract = sys.argv, module.extract
    observed = []
    try:
        sys.argv = [str(path), '--stage', 'extract', '--raw-log', '/synthetic/log',
                    '--workflow', '/synthetic/workflow.json', '--checkout', '/synthetic/source',
                    '--work', '/synthetic/work', '--evidence', '/synthetic/evidence',
                    '--root-commit', '1' * 40, '--server-commit', '2' * 40]
        module.extract = lambda args: observed.append((args.expected_vm_tests,
            args.expected_startup_tests, args.expected_coordinator_checks))
        module.main()
        assert observed == [(None, None, None)]
    finally:
        sys.argv, module.extract = original_argv, original_extract


check('extract-stage-does-not-require-final-counts', extract_without_counts, True)

for name, suffix, accepted in (
    ('bounded-evidence-path', 'guest/native.json', True),
    ('absolute-log-path-refused', '/tmp/escaped', False),
    ('parent-log-path-refused', 'guest/../../escaped', False),
):
    check(name, lambda suffix=suffix: module.safe_log_groups(
        ('::group::composefs-authority-linux73/' + suffix + '\n{}\n::endgroup::\n').encode()), accepted)

lifecycle = SimpleNamespace(CASES=module.STARTUP_CASES,
    native=SimpleNamespace(OBJECT_LIMIT=256, TOTAL_LIMIT=64 * 1024**2))
contract = {'mount_helper_sha256': 'c' * 64, 'authority': {'consumer_sha256': 'e' * 64}}
value = {'status': 'failed', 'startup_owner_joined': False, 'startup_coordinator_joined': False,
    'cases': {'capture-failure': {'status': 'completed', 'installed_helper_sha256': 'c' * 64,
        'capture_entered': True, 'independently_selected_digest': 'b' * 64,
        'collection_subject_digest': 'b' * 64, 'collection_subject_generation': 'b', 'preserved_generation': 'a',
        'build': {'images': {'a': {'digest': 'a' * 64}, 'b': {'digest': 'b' * 64}}},
        'fixture': {'path': '/root/darling-image-control-selfcheck', 'identity': [1, 2],
                    'uid': 0, 'gid': 0, 'mode': 0o700, 'object_limit': 256, 'total_byte_limit': 64 * 1024**2},
        'root_fixture_removed': True,
        'retired_gc': {'image_lock': {'digest': 'b' * 64}, 'lock_observations': [{'digest': 'b' * 64}]}}}}
check('capture-failure-gc-tracks-actual-image', lambda: module.startup_summary(value, lifecycle, contract), True)
wrong_subject = copy.deepcopy(value)
wrong_subject['cases']['capture-failure']['collection_subject_digest'] = 'a' * 64
check('capture-failure-wrong-gc-subject-refused',
      lambda: module.startup_summary(wrong_subject, lifecycle, contract), False)
wrong_lock = copy.deepcopy(value)
wrong_lock['cases']['capture-failure']['retired_gc']['image_lock']['digest'] = 'a' * 64
check('gc-lock-digest-substitution-refused',
      lambda: module.startup_summary(wrong_lock, lifecycle, contract), False)

output = path.with_name('verify-composefs-coordinator-selfcheck.json')
output.write_text(json.dumps({'format': 1, 'checks': checks, 'native_execution': False,
    'log_fetch': False, 'end_to_end_future_receipts_verified': False}, indent=2) + '\n')
print(json.dumps({'checks': len(checks), 'all_passed': True, 'syntax_compiled': True, 'output': str(output)}))
