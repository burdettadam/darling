#!/usr/bin/env python3
"""Prepare, or explicitly execute, the frozen remaining-work normal scope.

This runner never changes a checkout, fetches code, installs the CLI, launches a
guest, or validates historical output. Each execution requires a fresh evidence
directory and an exact already-synchronized root/server tuple.
"""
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
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
SOURCE = Path('/workspace/scratch/77906fa79d60/normal-cli-source')
BUILD = Path('/workspace/scratch/77906fa79d60/normal-cli-build')
CLANG = '/workspace/scratch/77906fa79d60/native-prerequisites/root/usr/lib/llvm-19/bin/clang'
RESERVE = 3 * 1024 ** 3
MAX_LOG_BYTES = 16 * 1024 ** 2
SERVER_TESTS = [
    'darlingserver_native_generation_transition',
    'darlingserver_protected_generation',
    'darlingserver_startup_protected_generation',
]
ROOT_TESTS = ['guest_command_manual_metadata', 'guest_hostcerts_metadata']
REGISTER_TESTS = SERVER_TESTS + ROOT_TESTS + ['guest_resource_metadata']
TARGETS = ['darlingserver', 'dserver_protected_generation_test']
EXCLUDED_PROVIDERS = {'src/external/' + name for name in ('swift', 'WebKit', 'metal', 'iokitd')}
REQUIRED_PROVIDERS = {'src/external/' + name for name in '''IOKitUser cfnetwork cocotron configd
corecrypto corefoundation darlingserver dyld file_cmds foundation less libc libclosure libdispatch
libnetwork libplatform libpthread libsystem libtrace libunwind libutil libxpc mDNSResponder mail_cmds
objc4 openssl_certificates shell_cmds text_cmds misc_cmds libressl-3.3.6 files xnu Libinfo'''.split()}
ROOT_INPUTS = [
    'CMakeLists.txt', 'src/CMakeLists.txt', 'src/launchd/CMakeLists.txt',
    'src/hostcerts/CMakeLists.txt', 'cmake/darling_resource_metadata.cmake',
    'cmake/verify-resource-source.py', 'tests/guest-resource-metadata.py',
    'tests/guest-command-manual-metadata.py', 'tests/guest-hostcerts-metadata.py',
] + ['cmake/resource-source-inventories/' + name + '.json' for name in (
    'certificate-resources', 'shell-manuals', 'file-command-manuals', 'text-manuals', 'misc-manuals')]
SERVER_INPUTS = [
    'src/image-generation.cpp', 'tests/CMakeLists.txt',
    'internal-include/darlingserver/image-generation.hpp',
    'internal-include/darlingserver/startup-protected-generation.hpp',
    'internal-include/darlingserver/native-generation-transition.hpp',
    'tests/host/native_generation_transition_test.cpp',
    'tests/host/protected_generation_test.cpp',
    'tests/host/startup_protected_generation_test.cpp',
    'tests/run-native-generation-transition.sh',
    'tests/run-startup-protected-generation.sh', 'tests/protected-generation.py',
]
ARTIFACTS = [
    'src/external/darlingserver/darlingserver',
    'src/external/darlingserver/tests/dserver_protected_generation_test',
    'src/include/darling-config.h',
]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def git(directory, *arguments):
    return subprocess.check_output(['git', '-C', str(directory), *arguments],
                                   text=True, stderr=subprocess.STDOUT).strip()


def digest(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(data)
    return value.hexdigest()


def file_record(path):
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': digest(path)}


def cache_values():
    values = {}
    for line in (BUILD / 'CMakeCache.txt').read_text().splitlines():
        if ':' in line and '=' in line and not line.startswith(('#', '//')):
            name, rest = line.split(':', 1)
            values[name] = rest.split('=', 1)[1]
    return values


def source_snapshot(expected):
    require(git(SOURCE, 'rev-parse', 'HEAD') == expected['root'], 'Normal root is not the frozen commit')
    require(not git(SOURCE, 'status', '--porcelain', '--untracked-files=normal', '--ignore-submodules=all'),
            'Normal root has tracked or untracked non-provider changes')
    result = {'root': {'head': expected['root'], 'tree': git(SOURCE, 'rev-parse', 'HEAD^{tree}')},
              'providers': {}}
    # Restricted providers, including corecrypto, are observed only as opaque
    # Git revisions/status; their source contents are never read by this runner.
    for line in git(SOURCE, 'ls-tree', '-r', 'HEAD').splitlines():
        fields, name = line.split('\t', 1)
        mode, unused_kind, pin = fields.split()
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
                'Provider Git toplevel differs: ' + name)
        item['head'] = git(provider, 'rev-parse', 'HEAD')
        if item['excluded']:
            continue
        require(item['head'] == pin, 'Selected provider differs from the frozen Gitlink: ' + name)
        require(not git(provider, 'status', '--porcelain', '--untracked-files=normal'),
                'Selected provider contains changes: ' + name)
        item.update(tree=git(provider, 'rev-parse', 'HEAD^{tree}'), clean=True)
    for name in REQUIRED_PROVIDERS:
        require(name in result['providers'], 'Required Gitlink is absent: ' + name)
    for name in ('darlingserver', 'xnu', 'Libinfo'):
        require(result['providers']['src/external/' + name]['head'] == expected[name],
                'Frozen provider mismatch: ' + name)
    result['inputs'] = {
        'root': {name: file_record(SOURCE / name) for name in ROOT_INPUTS},
        'server': {name: file_record(SOURCE / 'src/external/darlingserver' / name) for name in SERVER_INPUTS},
    }
    return result


def test_expression(names):
    return '^(' + '|'.join(map(re.escape, names)) + ')$'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--root')
    parser.add_argument('--server')
    parser.add_argument('--xnu', default='70339e50e7926448f75f7591e5b5723b8c06b8e5')
    parser.add_argument('--libinfo', default='0c1e8376fe41ab49172ae0cc0062e0a5a4abe9e8')
    parser.add_argument('--run-root-tests', action='store_true',
                        help='Also execute the two new root tests; otherwise confirm their registration only')
    parser.add_argument('--evidence', type=Path, default=HERE / 'attempt-1')
    args = parser.parse_args()
    args.evidence = args.evidence.resolve()
    cache = cache_values()
    cmake = Path(cache['CMAKE_COMMAND'])
    ctest = Path(cache.get('CMAKE_CTEST_COMMAND', str(cmake.with_name('ctest'))))
    selected_tests = SERVER_TESTS + (ROOT_TESTS if args.run_root_tests else [])
    commands = [
        ('01-configure', [str(cmake), '-S', str(SOURCE), '-B', str(BUILD),
                          '-DHOST_CC:FILEPATH=' + cache['CMAKE_C_COMPILER']], 600),
        ('02-selected-registration', [str(ctest), '--test-dir', str(BUILD), '--show-only=json-v1',
                                      '-R', test_expression(REGISTER_TESTS)], 30),
        ('03-production-and-reader-targets', [str(cmake), '--build', str(BUILD), '--parallel', '2',
                                             '--target', *TARGETS], 900),
        ('04-focused-ctests', [str(ctest), '--test-dir', str(BUILD), '--output-on-failure',
                               '--no-tests=error', '--stop-on-failure', '--timeout', '120',
                               '--parallel', '2', '-R', test_expression(selected_tests),
                               '--output-junit', str(args.evidence / 'focused-tests.xml')], 300),
    ]
    plan = {
        'normal_source': str(SOURCE), 'normal_build': str(BUILD), 'jobs': 2,
        'reserve_bytes': RESERVE, 'log_stop_bytes': MAX_LOG_BYTES,
        'commands': [{'name': name, 'argv': argv, 'timeout_seconds': timeout}
                     for name, argv, timeout in commands],
        'production_targets': TARGETS, 'registered_tests': REGISTER_TESTS, 'executed_tests': selected_tests,
        'excluded_providers': sorted(EXCLUDED_PROVIDERS),
        'scope': 'Explicit normal configure, actual server/reader build, and exactly selected current CTests.',
        'limits': [
            'No source/ref mutation, fetch, automatic retry or existing evidence overwrite.',
            'No full CLI build/install, fresh whole-image census, guest execution, AWS or hosted job.',
            'No historical log validation, held libkqueue receipt or native StackPool failure draft.',
            'Certificate resource test registration only; its already completed focused producer tests are not repeated.',
            'Native transition tests include an explicit state model; they do not qualify native-root capture or activation.',
        ],
        'configuration': 'Reuse existing CLI/x86_64/Release cache, Clang 19, Swift OFF and Metal OFF; HOST_CC bound explicitly.',
        'source': 'Exact clean initialized selected providers must match frozen Gitlinks. Four unselected providers excluded.',
        'provenance': 'Runner follows the prior normal integration source/cache/child-process checks without consuming historical results.',
    }
    if not args.execute:
        HERE.mkdir(parents=True, exist_ok=True)
        output = HERE / 'plan.json'
        output.write_text(json.dumps(plan, indent=2) + '\n')
        print(json.dumps({'state': 'prepared-only', 'plan': str(output),
                          'runner_sha256': digest(Path(__file__)), 'ctest_count': len(selected_tests),
                          'registration_count': len(REGISTER_TESTS)}))
        return

    expected = {'root': args.root, 'darlingserver': args.server, 'xnu': args.xnu, 'Libinfo': args.libinfo}
    require(all(isinstance(value, str) and re.fullmatch('[0-9a-f]{40}', value) for value in expected.values()),
            'Execution requires exact frozen commit SHAs')
    require(not args.evidence.exists(), 'Evidence attempt exists; refusing overwrite or automatic rerun')
    args.evidence.mkdir(parents=True)
    receipt_path = args.evidence / 'receipt.json'
    receipt = {'kind': 'remaining-work-focused-normal-integration', 'state': 'running',
               'expected': expected, 'plan': plan, 'commands': [], 'runner': file_record(Path(__file__)),
               'toolchain': {name: cache.get(name) for name in (
                   'CMAKE_COMMAND', 'CMAKE_CTEST_COMMAND', 'CMAKE_C_COMPILER', 'CMAKE_CXX_COMPILER',
                   'CMAKE_BUILD_TYPE', 'CMAKE_MAKE_PROGRAM', 'CMAKE_PREFIX_PATH', 'DARLING_ARCHS',
                   'COMPONENTS', 'SWIFT_TOOLCHAIN', 'ENABLE_METAL', 'HOST_CC')}}

    def save():
        temporary = receipt_path.with_suffix('.tmp')
        temporary.write_text(json.dumps(receipt, indent=2) + '\n')
        temporary.replace(receipt_path)

    environment = dict(os.environ)
    overrides = {'CMAKE_BUILD_PARALLEL_LEVEL': '2', 'CC': cache['CMAKE_C_COMPILER'],
                 'CXX': cache['CMAKE_CXX_COMPILER'], 'LC_ALL': 'C', 'LANG': 'C',
                 'PYTHONDONTWRITEBYTECODE': '1'}
    environment.update(overrides)
    receipt['environment_overrides'] = overrides

    def stop(process):
        if process.poll() is not None:
            return
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=10)

    def interrupt(signum, unused_frame):
        raise InterruptedError('Runner received signal ' + str(signum))

    signal.signal(signal.SIGTERM, interrupt)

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
        process = None
        try:
            with log.open('xb') as output:
                process = subprocess.Popen(argv, cwd=BUILD, env=environment, stdout=output,
                                           stderr=subprocess.STDOUT, start_new_session=True)
                while process.poll() is None:
                    free = shutil.disk_usage(BUILD).free
                    record['minimum_free_bytes'] = min(record['minimum_free_bytes'], free)
                    if free < RESERVE:
                        reason = '3 GiB reserve crossed'
                    elif time.monotonic() - started > timeout:
                        reason = 'Command timeout reached'
                    elif log.stat().st_size > MAX_LOG_BYTES:
                        reason = 'Current command output exceeded the log stop bound'
                    if reason:
                        stop(process)
                        break
                    if time.monotonic() >= next_progress:
                        print(json.dumps({'stage': name, 'seconds': int(time.monotonic() - started),
                                          'free_bytes': free}), flush=True)
                        save()
                        next_progress = time.monotonic() + 15
                    time.sleep(0.25)
        except BaseException as error:
            reason = str(error) or type(error).__name__
            if process is not None:
                stop(process)
            raise
        finally:
            record.update(elapsed_seconds=round(time.monotonic() - started, 3),
                          exit_code=process.wait() if process is not None else None,
                          free_bytes_after=shutil.disk_usage(BUILD).free)
            record['minimum_free_bytes'] = min(record['minimum_free_bytes'], record['free_bytes_after'])
            if log.exists():
                record.update(log_bytes=log.stat().st_size, log_sha256=digest(log))
                if record['log_bytes'] > MAX_LOG_BYTES and reason is None:
                    reason = 'Current command output exceeded the log stop bound at completion'
            if record['minimum_free_bytes'] < RESERVE and reason is None:
                reason = '3 GiB reserve crossed at command completion'
            record['state'] = 'passed' if record['exit_code'] == 0 and reason is None else 'failed'
            if reason:
                record['failure'] = reason
            save()
            print(json.dumps({key: record[key] for key in (
                'name', 'state', 'exit_code', 'elapsed_seconds', 'minimum_free_bytes')}), flush=True)
        require(record['state'] == 'passed', (reason or 'Nonzero exit') + ': ' + name + '; see ' + str(log))
        if name == '02-selected-registration':
            tests = json.loads(log.read_text())['tests']
            require(sorted(test['name'] for test in tests) == sorted(REGISTER_TESTS),
                    'Selected CTest registration differs from the explicit scope')
            receipt['registered_tests'] = tests
            save()
        if name == '03-production-and-reader-targets':
            receipt['artifacts'] = [file_record(BUILD / name) for name in ARTIFACTS]
            header = (BUILD / 'src/include/darling-config.h').read_text()
            revision = re.search(r'^#define\s+GIT_COMMIT_HASH\s+"([0-9a-f]+)"', header, re.MULTILINE)
            require(revision and len(revision.group(1)) >= 7 and expected['root'].startswith(revision.group(1)),
                    'Generated Git revision does not match the frozen implementation commit')
            receipt['generated_revision'] = revision.group(1)
            save()

    save()
    try:
        require(os.geteuid() != 0, 'This normal lane requires an ordinary native build account')
        require(cache.get('COMPONENTS') == 'cli' and cache.get('DARLING_ARCHS') == 'x86_64'
                and cache.get('CMAKE_BUILD_TYPE') == 'Release' and cache.get('SWIFT_TOOLCHAIN') == 'OFF'
                and cache.get('ENABLE_METAL') == 'OFF', 'Configured normal component profile changed')
        require(cache.get('CMAKE_C_COMPILER') == CLANG and cache.get('CMAKE_CXX_COMPILER') == CLANG + '++',
                'The configured compiler is not the selected normal Clang 19')
        require(cmake.is_file() and ctest.is_file(), 'Normal CMake/CTest unavailable')
        receipt['tools'] = [file_record(path) for path in (cmake, ctest, Path(CLANG), Path(CLANG + '++'))]
        receipt['before'] = source_snapshot(expected)
        save()
        for command in commands:
            run(*command)
        receipt['after'] = source_snapshot(expected)
        require(receipt['after'] == receipt['before'], 'Source tuple changed during focused integration')
        after_artifacts = [file_record(BUILD / name) for name in ARTIFACTS]
        require(after_artifacts == receipt['artifacts'], 'Production/reader artifacts changed during selected tests')
        receipt['state'] = 'passed'
    except BaseException as error:
        receipt['state'] = 'failed'
        receipt['failure'] = str(error) or type(error).__name__
        raise
    finally:
        junit = args.evidence / 'focused-tests.xml'
        if junit.exists():
            receipt['junit'] = file_record(junit)
            try:
                receipt['test_results'] = [
                    {'name': case.get('name'), 'status': case.get('status'), 'seconds': case.get('time'),
                     'failed': case.find('failure') is not None, 'skipped': case.find('skipped') is not None}
                    for case in ET.parse(junit).getroot().iter('testcase')]
            except (ET.ParseError, OSError) as error:
                receipt['junit_readback_error'] = str(error)
        save()
    print('PASS remaining-work focused normal integration: ' + str(receipt_path), flush=True)


if __name__ == '__main__':
    main()
