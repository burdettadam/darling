#!/usr/bin/env python3
"""Prepared narrow normal integration. No execution without an explicit frozen tuple."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import time

HERE = Path(__file__).resolve().parent
SOURCE = Path('/workspace/scratch/77906fa79d60/normal-cli-source')
BUILD = Path('/workspace/scratch/77906fa79d60/normal-cli-build')
RESERVE = 3 * 1024 ** 3
TESTS = [
    'mldr_exec_policy', 'mldr_exec_transition', 'mldr_xnu_exec_transition',
    'darlingserver_blocking_offload', 'darlingserver_microthread_migration',
    'darlingserver_process_info', 'xnu_process_info_credentials',
    'darlingserver_credential_pairs', 'xnu_credential_pairs_client',
    'darlingserver_exec_attempts', 'darlingserver_exec_protocol_transport',
]
TEST_TARGETS = [
    'mldr_exec_policy_test', 'dserver_blocking_offload_test',
    'dserver_microthread_migration_test', 'dserver_process_info_test',
    'dserver_credential_pairs_test',
]
EXCLUDED_PROVIDERS = {'src/external/' + name for name in ('swift', 'WebKit', 'metal', 'iokitd')}
REQUIRED_PROVIDERS = {'src/external/' + name for name in '''IOKitUser cfnetwork cocotron configd
corecrypto corefoundation darlingserver dyld file_cmds foundation less libc libclosure libdispatch
libnetwork libplatform libpthread libsystem libtrace libunwind libutil libxpc mDNSResponder mail_cmds
objc4 openssl_certificates shell_cmds xnu Libinfo'''.split()}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def git(path, *args):
    return subprocess.check_output(['git', '-C', str(path), *args], text=True).strip()


def digest(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(data)
    return value.hexdigest()


def cache_values():
    result = {}
    for line in (BUILD / 'CMakeCache.txt').read_text().splitlines():
        if ':' in line and '=' in line and not line.startswith(('#', '//')):
            name, rest = line.split(':', 1)
            result[name] = rest.split('=', 1)[1]
    return result


def source_snapshot(expected):
    require(git(SOURCE, 'rev-parse', 'HEAD') == expected['root'], 'Normal root is not the frozen commit')
    require(not git(SOURCE, 'status', '--porcelain', '--untracked-files=normal', '--ignore-submodules=all'),
            'Normal root has tracked or untracked non-provider work')
    result = {'root': {'head': expected['root'], 'tree': git(SOURCE, 'rev-parse', 'HEAD^{tree}')},
              'providers': {}}
    for line in git(SOURCE, 'ls-tree', '-r', 'HEAD').splitlines():
        fields, name = line.split('\t', 1)
        mode, kind, pin = fields.split()
        if mode != '160000':
            continue
        provider = SOURCE / name
        initialized = (provider / '.git').exists()
        item = {'pin': pin, 'initialized': initialized, 'excluded': name in EXCLUDED_PROVIDERS}
        result['providers'][name] = item
        if not initialized:
            require(name not in REQUIRED_PROVIDERS, 'Required provider is uninitialized: ' + name)
            continue
        require(Path(git(provider, 'rev-parse', '--show-toplevel')).resolve() == provider.resolve(),
                'Provider Git toplevel mismatch: ' + name)
        item['head'] = git(provider, 'rev-parse', 'HEAD')
        if item['excluded']:
            continue
        require(item['head'] == pin, 'Initialized selected provider differs from frozen Gitlink: ' + name)
        require(not git(provider, 'status', '--porcelain', '--untracked-files=normal'),
                'Dirty selected provider: ' + name)
        item['tree'] = git(provider, 'rev-parse', 'HEAD^{tree}')
        item['clean'] = True
    for name in REQUIRED_PROVIDERS:
        require(name in result['providers'], 'Required Gitlink missing from frozen root: ' + name)
    for name in ('darlingserver', 'xnu', 'Libinfo'):
        require(result['providers']['src/external/' + name]['head'] == expected[name],
                'Frozen special provider mismatch: ' + name)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true', help='Execute the prepared scope only after tuple synchronization')
    parser.add_argument('--root')
    parser.add_argument('--server')
    parser.add_argument('--xnu', default='70339e50e7926448f75f7591e5b5723b8c06b8e5')
    parser.add_argument('--libinfo', default='52801f36331f16328d8c532684b207933196ff8a')
    parser.add_argument('--evidence', type=Path, default=HERE / 'attempt-1')
    args = parser.parse_args()
    cache = cache_values()
    cmake = Path(cache['CMAKE_COMMAND'])
    ctest = Path(cache.get('CMAKE_CTEST_COMMAND', str(cmake.with_name('ctest'))))
    regex = '^(' + '|'.join(map(re.escape, TESTS)) + ')$'
    commands = [
        ('01-configure', [str(cmake), '-S', str(SOURCE), '-B', str(BUILD),
                          '-DHOST_CC:FILEPATH=' + cache['CMAKE_C_COMPILER']], 600),
        ('02-native-targets', [str(cmake), '--build', str(BUILD), '--parallel', '2', '--target',
                              'darlingserver', 'mldr'], 900),
        ('03-guest-library-targets', [str(cmake), '--build', str(BUILD), '--parallel', '2', '--target',
                                     'system_kernel', 'system_info', 'system_dnssd'], 1500),
        ('04-focused-test-targets', [str(cmake), '--build', str(BUILD), '--parallel', '2', '--target',
                                    *TEST_TARGETS], 600),
        ('05-selected-registration', [str(ctest), '--test-dir', str(BUILD), '--show-only=json-v1', '-R', regex], 30),
        ('06-focused-ctests', [str(ctest), '--test-dir', str(BUILD), '--output-on-failure', '--no-tests=error',
                              '--stop-on-failure', '--timeout', '120', '--parallel', '2', '-R', regex,
                              '--output-junit', str(args.evidence / 'focused-tests.xml')], 450),
    ]
    plan = {'normal_source': str(SOURCE), 'normal_build': str(BUILD), 'jobs': 2,
            'reserve_bytes': RESERVE, 'commands': [{'name': n, 'argv': a, 'timeout_seconds': t} for n, a, t in commands],
            'tests': TESTS, 'test_targets': TEST_TARGETS, 'excluded_providers': sorted(EXCLUDED_PROVIDERS),
            'exclusions': ['No full CLI build or install', 'No guest/hosted runs', 'No broad log validation or old-log audit',
                           'No native StackPool failure handling or held libkqueue receipt validation',
                           'No protected/startup rerun: corresponding actual startup and reader files unchanged in the server merge'],
            'configuration_note': 'Reuse normal CMake cache and compilers; bind HOST_CC explicitly so paired XNU CTests use the same normal Clang.',
            'source_note': 'The runner does not change source checkouts. Every initialized selected provider must exactly match the frozen root Gitlink.'}
    if not args.execute:
        (HERE / 'plan.json').write_text(json.dumps(plan, indent=2) + '\n')
        print(json.dumps({'state': 'prepared-only', 'plan': str(HERE / 'plan.json'),
                          'production_targets': ['darlingserver', 'mldr', 'system_kernel', 'system_info', 'system_dnssd'],
                          'ctest_count': len(TESTS)}))
        return
    expected = {'root': args.root, 'darlingserver': args.server, 'xnu': args.xnu, 'Libinfo': args.libinfo}
    require(all(isinstance(value, str) and re.fullmatch('[0-9a-f]{40}', value) for value in expected.values()),
            'Execution requires exact frozen root and server commits')
    require(not args.evidence.exists(), 'Refusing to overwrite or rerun an existing evidence attempt')
    args.evidence.mkdir(parents=True)
    receipt_path = args.evidence / 'receipt.json'
    receipt = {'kind': 'focused-normal-main-merge-integration', 'state': 'running', 'plan': plan,
               'expected': expected, 'commands': [], 'runner_sha256': digest(Path(__file__)),
               'toolchain': {name: cache.get(name) for name in
                             ('CMAKE_COMMAND', 'CMAKE_C_COMPILER', 'CMAKE_CXX_COMPILER', 'CMAKE_BUILD_TYPE',
                              'CMAKE_MAKE_PROGRAM', 'CMAKE_PREFIX_PATH', 'DARLING_ARCHS', 'COMPONENTS', 'SWIFT_TOOLCHAIN')}}
    def save():
        temporary = receipt_path.with_suffix('.tmp')
        temporary.write_text(json.dumps(receipt, indent=2) + '\n')
        temporary.replace(receipt_path)
    environment = dict(os.environ, CMAKE_BUILD_PARALLEL_LEVEL='2', CC=cache['CMAKE_C_COMPILER'], CXX=cache['CMAKE_CXX_COMPILER'])
    receipt['environment_overrides'] = {name: environment[name] for name in ('CMAKE_BUILD_PARALLEL_LEVEL', 'CC', 'CXX')}
    def stop(proc):
        os.killpg(proc.pid, signal.SIGTERM)
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait(timeout=10)
    def run(name, argv, timeout):
        free = shutil.disk_usage(BUILD).free
        require(free >= RESERVE, '3 GiB reserve unavailable before ' + name)
        record = {'name': name, 'argv': argv, 'cwd': str(BUILD), 'timeout_seconds': timeout,
                  'minimum_free_bytes': free, 'free_bytes_before': free, 'state': 'running'}
        log = args.evidence / (name + '.log')
        record['stdout_stderr'] = str(log)
        receipt['commands'].append(record)
        save()
        started = time.monotonic()
        next_progress = started + 15
        reason = None
        with log.open('xb') as output:
            proc = subprocess.Popen(argv, cwd=BUILD, env=environment, stdout=output,
                                    stderr=subprocess.STDOUT, start_new_session=True)
            while proc.poll() is None:
                free = shutil.disk_usage(BUILD).free
                record['minimum_free_bytes'] = min(record['minimum_free_bytes'], free)
                if free < RESERVE:
                    reason = '3 GiB reserve crossed'
                elif time.monotonic() - started > timeout:
                    reason = 'command timeout reached'
                if reason:
                    stop(proc)
                    break
                if time.monotonic() >= next_progress:
                    print(json.dumps({'stage': name, 'seconds': int(time.monotonic() - started), 'free_bytes': free}), flush=True)
                    save()
                    next_progress = time.monotonic() + 15
                time.sleep(0.5)
        record.update(exit_code=proc.wait(), elapsed_seconds=round(time.monotonic() - started, 3),
                      free_bytes_after=shutil.disk_usage(BUILD).free, log_sha256=digest(log))
        record['minimum_free_bytes'] = min(record['minimum_free_bytes'], record['free_bytes_after'])
        if record['free_bytes_after'] < RESERVE and reason is None:
            reason = '3 GiB reserve crossed at command completion'
        record['state'] = 'passed' if record['exit_code'] == 0 and reason is None else 'failed'
        if reason:
            record['failure'] = reason
        save()
        print(json.dumps({key: record[key] for key in ('name', 'state', 'exit_code', 'elapsed_seconds', 'minimum_free_bytes')}), flush=True)
        require(record['state'] == 'passed', (reason or 'nonzero exit') + ': ' + name + '; see ' + str(log))
        if name == '05-selected-registration':
            actual = sorted(test['name'] for test in json.loads(log.read_text())['tests'])
            require(actual == sorted(TESTS), 'Selected CTest registration differs from the explicit scope')
            receipt['registered_tests'] = actual
            save()
    try:
        receipt['before'] = source_snapshot(expected)
        require(cache.get('COMPONENTS') == 'cli' and cache.get('SWIFT_TOOLCHAIN') == 'OFF', 'Normal selected component profile changed')
        require(cmake.is_file() and ctest.is_file(), 'Configured normal CMake/CTest unavailable')
        save()
        for command in commands:
            run(*command)
        receipt['after'] = source_snapshot(expected)
        require(receipt['after'] == receipt['before'], 'Source tuple changed during integration')
        receipt['state'] = 'passed'
        save()
        print('PASS focused normal merge integration: ' + str(receipt_path), flush=True)
    except BaseException as error:
        receipt['state'] = 'failed'
        receipt['failure'] = str(error)
        save()
        raise


if __name__ == '__main__':
    main()
