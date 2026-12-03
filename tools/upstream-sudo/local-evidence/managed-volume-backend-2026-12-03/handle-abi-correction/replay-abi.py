#!/usr/bin/env python3
"""Exact predecessor/current production-body ABI seam replay; ordinary user only."""
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import unittest

REPOSITORY = Path('/workspace/scratch/8c7f57c41726/darling')
MODULE = REPOSITORY / 'tools/upstream-sudo/managed-volume-backend'
OUTPUT = Path(__file__).resolve().parent
BASELINE = '9999b56f85bdcaf4bc00bf5ef7a0ad8549bdc8be'
RELATIVE = 'tools/upstream-sudo/managed-volume-backend/'
CONTROL = 'test_capture_handle_obeys_native_abi_request_bound_without_retry'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_new(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write('\n')


def main():
    if (min(os.getresuid()) <= 0 or min(os.getresgid()) <= 0 or
            len(set(os.getresuid())) != 1 or len(set(os.getresgid())) != 1):
        raise SystemExit('BLOCKED: ordinary equal native IDs required')
    source_before = {name: digest(MODULE / name) for name in ('probe.c', 'run.py', 'tests.py', 'README.md')}
    baseline_directory = OUTPUT / 'baseline'
    baseline_directory.mkdir(mode=0o700)
    baseline_probe = subprocess.check_output(
        ['/usr/bin/git', '-C', str(REPOSITORY), 'show', BASELINE + ':' + RELATIVE + 'probe.c'], timeout=10)
    with (baseline_directory / 'probe.c').open('xb') as stream:
        stream.write(baseline_probe)
    baseline_runner = subprocess.check_output(
        ['/usr/bin/git', '-C', str(REPOSITORY), 'show', BASELINE + ':' + RELATIVE + 'run.py'], timeout=10)
    old_nodes, new_nodes = ast.parse(baseline_runner).body, ast.parse((MODULE / 'run.py').read_text()).body
    def guarded_nodes(nodes):
        return [node for node in nodes if
                (isinstance(node, ast.FunctionDef) and node.name == 'verify_native') or
                (isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and
                 target.id == 'FEATURE_NAMES' for target in node.targets))]
    old_guard = ast.dump(ast.Module(body=guarded_nodes(old_nodes), type_ignores=[]), include_attributes=False)
    new_guard = ast.dump(ast.Module(body=guarded_nodes(new_nodes), type_ignores=[]), include_attributes=False)
    assert old_guard == new_guard, 'Required native feature predicates changed'
    results = []
    for label, source in (('baseline', baseline_directory), ('corrected', MODULE)):
        name = 'abi_replay_' + label
        spec = importlib.util.spec_from_file_location(name, MODULE / 'tests.py')
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        module.HERE = source
        case = module.NativeHelperControls
        original = case.invoke
        observed = []
        def recording(self, operation, original=original, observed=observed):
            value = original(self, operation)
            observed.extend(value)
            return value
        case.invoke = recording
        started = time.monotonic()
        with (OUTPUT / (label + '-abi.log')).open('x') as stream:
            result = unittest.TextTestRunner(stream=stream, verbosity=2).run(unittest.TestSuite([case(CONTROL)]))
        value = {'label': label, 'source_sha256': digest(source / 'probe.c'),
                 'control': CONTROL, 'tests': result.testsRun, 'errors': len(result.errors),
                 'failures': len(result.failures), 'skips': len(result.skipped),
                 'elapsed_seconds': round(time.monotonic() - started, 3),
                 'log_sha256': digest(OUTPUT / (label + '-abi.log')), 'observations': observed}
        assert result.testsRun == 1 and not result.errors and not result.skipped, value
        assert len(observed) == 1 and observed[0]['calls'] == 1 and observed[0]['flags'] == 4096, value
        if label == 'baseline':
            assert len(result.failures) == 1 and observed[0]['requested_bytes'] == 256, value
            assert observed[0]['abi_max_handle_bytes'] == 128 and observed[0]['errno'] == 22, value
        else:
            assert not result.failures and observed[0]['errno'] == 0, value
            assert observed[0]['requested_bytes'] == 128 and observed[0]['bytes'] == 4, value
        write_new(OUTPUT / (label + '-abi-observation.json'), value)
        print(json.dumps(value, sort_keys=True))
        results.append(value)
    source_after = {name: digest(MODULE / name) for name in source_before}
    assert source_before == source_after
    preserved = json.loads((OUTPUT / 'first-hosted-preservation-before.json').read_text())
    hosted = Path(preserved['directory'])
    after_files = {str(path.relative_to(hosted)): digest(path) for path in sorted(hosted.rglob('*')) if path.is_file()}
    assert after_files == preserved['files'], 'First hosted evidence changed'
    header = Path('/usr/include/x86_64-linux-gnu/bits/fcntl-linux.h')
    receipt = {'scope': 'Ordinary production-body syscall seam; no mounted or privileged operation',
               'baseline_commit': BASELINE, 'before': source_before, 'after': source_after,
               'source_unchanged': True, 'first_hosted_unchanged': True,
               'first_hosted_preservation_sha256': digest(OUTPUT / 'first-hosted-preservation-before.json'),
               'feature_predicates_unchanged': True, 'feature_predicates_ast_sha256': hashlib.sha256(new_guard.encode()).hexdigest(),
               'driver_sha256': digest(Path(__file__)), 'native_header': str(header), 'native_header_sha256': digest(header),
               'native_uids': list(os.getresuid()), 'native_gids': list(os.getresgid()),
               'results': results}
    write_new(OUTPUT / 'abi-replay-receipt.json', receipt)
    print(json.dumps({'status': 'passed', 'baseline_discriminated': True, 'corrected_passed': True,
                      'source_unchanged': True, 'first_hosted_unchanged': True, 'feature_predicates_unchanged': True}))


if __name__ == '__main__':
    main()
