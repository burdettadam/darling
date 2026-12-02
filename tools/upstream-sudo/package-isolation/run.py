#!/usr/bin/env python3
"""Fixed host isolation prerequisite; no package installation or guest result."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import secrets
import shutil
import signal
import stat
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
RECIPE = HERE.parent
sys.path.insert(0, str(RECIPE))
import package_producer as producer
import manifest

inventory_spec = importlib.util.spec_from_file_location('package_isolation_inventory', HERE / 'inventory.py')
inventory_module = importlib.util.module_from_spec(inventory_spec)
inventory_spec.loader.exec_module(inventory_module)

SOURCE_FILES = ('package-isolation/run.py', 'package-isolation/probe.c', 'package-isolation/inventory.py',
                'package_producer.py', 'acceptance.py', 'manifest.py', 'delivery.py', 'delivery-transaction.py',
                'pam_policy.py')
MAX_TOOL_BYTES = 128 * 1024 ** 2
MAX_TOOLS = 32
MAX_LOG_BYTES = 32 * 1024 ** 2
PROTECTED_DIRECTORIES = ('/usr', '/etc', '/var/lib/dpkg')
QUERY_COMMAND = ['/usr/bin/dpkg-query', '--show', '--showformat=${binary:Package}\\n']
UNQUALIFIED = {name: False for name in (
    'general_security_sandbox_qualified', 'guest_execution', 'package_installation',
    'package_manager_qualified', 'runtime_qualified', 'rollback_qualified',
    'original_runtime_restoration_qualified')}


def digest(path):
    checksum = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 ** 2), b''):
            checksum.update(block)
    return checksum.hexdigest()


def write_new(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write('\n')


def identity(path):
    value = path.stat()
    return [value.st_dev, value.st_ino]


def ordinary_environment():
    result = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'LANG': 'C', 'HOME': str(Path.home())}
    return result


def command(argv, path, *, timeout):
    """All callers supply fixed native commands and private output filenames."""
    with path.open('xb') as output:
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
                                   env=ordinary_environment(), start_new_session=True, close_fds=True)
        try:
            status = process.wait(timeout=timeout)
        except BaseException:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                # The privileged fixed commands also have root-owned timeout
                # supervisors; inability to signal one never becomes success.
                pass
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
            raise
    if path.stat().st_size > MAX_LOG_BYTES:
        raise ValueError('Native control output exceeds its inspection bound')
    return {'command': argv, 'status': status, 'timeout_seconds': timeout,
            'log': path.name, 'log_sha256': digest(path)}


def source_identity(checkout, expected):
    producer.canonical(checkout)
    if HERE != checkout / 'tools/upstream-sudo/package-isolation':
        raise ValueError('The producer must run from the matching checkout')
    head = subprocess.check_output(['git', '-C', str(checkout), 'rev-parse', 'HEAD'], text=True, timeout=10).strip()
    if head != expected:
        raise ValueError('The checkout differs from the requested source candidate')
    records = {}
    for relative in SOURCE_FILES:
        path = RECIPE / relative
        if not stat.S_ISREG(path.lstat().st_mode):
            raise ValueError('A producer source is not a regular tracked file')
        committed = subprocess.check_output(['git', '-C', str(checkout), 'show',
                                            expected + ':tools/upstream-sudo/' + relative], timeout=10)
        current = path.read_bytes()
        if current != committed:
            raise ValueError('A producer source differs from the exact source candidate: ' + relative)
        records[relative] = hashlib.sha256(current).hexdigest()
    return {'commit': head, 'files': records}


def context(environment, work):
    if (os.getuid() <= 0 or os.getgid() <= 0 or platform.machine() != 'x86_64' or
            environment.get('GITHUB_ACTIONS') != 'true' or
            environment.get('RUNNER_ENVIRONMENT') != 'github-hosted' or
            environment.get('GITHUB_REPOSITORY') != 'burdettadam/darling'):
        raise ValueError('The actual probe requires the ordinary approved public hosted fork runner')
    release = dict(line.split('=', 1) for line in Path('/etc/os-release').read_text().splitlines()
                   if '=' in line and not line.startswith('#'))
    if release.get('ID', '').strip('"') != 'ubuntu' or release.get('VERSION_ID', '').strip('"') != '26.04':
        raise ValueError('This capability receipt is scoped to the standard Ubuntu 26.04 runner')
    source_sha = environment.get('GITHUB_SHA', '')
    run_id = environment.get('GITHUB_RUN_ID', '') + ':' + environment.get('GITHUB_RUN_ATTEMPT', '')
    if not re.fullmatch('[0-9a-f]{40}', source_sha) or not re.fullmatch('[0-9]+:[0-9]+', run_id):
        raise ValueError('The exact source candidate and run attempt are required')
    checkout = Path(environment['GITHUB_WORKSPACE'])
    temporary = producer.canonical(Path(environment['RUNNER_TEMP']))
    if (not work.is_absolute() or work.parent.resolve() != work.parent or
            work.parent != temporary or os.path.lexists(work)):
        raise ValueError('Use a fresh direct child of the canonical runner temporary directory')
    return {'checkout': str(checkout), 'source_sha': source_sha, 'run_id': run_id,
            'native_uid': os.getuid(), 'native_gid': os.getgid(), 'runner_os': 'ubuntu-26.04',
            'source_identity': source_identity(checkout, source_sha)}


def native_tool(path):
    if not path.is_absolute() or any(part in ('.', '..') for part in path.parts):
        raise ValueError('Native tool path must be absolute and normalized')
    actual = path.resolve(strict=True)
    info = actual.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022 or
            info.st_size > MAX_TOOL_BYTES or not str(actual).startswith(('/usr/', '/lib/', '/lib64/'))):
        raise ValueError('Native tool must be a bounded immutable root-owned system file')
    return {'path': str(path), 'resolved_path': str(actual), 'size': info.st_size,
            'mode': stat.S_IMODE(info.st_mode), 'sha256': digest(actual)}


def library_paths(text):
    paths = []
    for line in text.splitlines():
        line = line.strip()
        if re.fullmatch(r'linux-vdso\.so\.[0-9]+ \(0x[0-9a-f]+\)', line):
            continue
        match = re.fullmatch(r'(?:[A-Za-z0-9_.+-]+ => )?(/[^\s]+) \(0x[0-9a-f]+\)', line)
        if not match:
            raise ValueError('Native loader closure is unresolved or unsupported: ' + line)
        path = Path(match[1])
        if path in paths:
            raise ValueError('Native loader closure has a duplicate path')
        paths.append(path)
    if not paths or len(paths) + 1 > MAX_TOOLS:
        raise ValueError('Native loader closure is missing or exceeds its bound')
    return paths


def stage_root(root, checkout, work, paths):
    producer.package_root(root, {'work': str(work), 'verified_checkout': str(checkout), 'source': str(checkout)})
    for name in ('usr/bin', 'etc', 'var/lib/dpkg', 'proc', '.old-root'):
        path = producer.target_path(root, name)
        producer.create_parents(root, path)
    (root / 'var/lib/dpkg/status').write_bytes(b'')
    (root / 'var/lib/dpkg/status').chmod(0o644)
    staged, total = [], 0
    for path in paths:
        value = native_tool(path)
        total += value['size']
        if total > MAX_TOOL_BYTES or len(staged) >= MAX_TOOLS:
            raise ValueError('Native tool closure exceeds its aggregate bound')
        target = producer.target_path(root, str(path)[1:])
        producer.create_parents(root, target.parent)
        with target.open('xb') as output, Path(value['resolved_path']).open('rb') as incoming:
            shutil.copyfileobj(incoming, output)
        target.chmod(0o755 if value['mode'] & 0o111 else 0o644)
        if digest(target) != value['sha256'] or native_tool(path) != value:
            raise ValueError('A copied native tool changed during preparation')
        staged.append(value)
    return {'files': staged, 'total_bytes': total,
            'root': identity(root), 'usr': identity(root / 'usr'), 'etc': identity(root / 'etc'),
            'database': identity(root / 'var/lib/dpkg'), 'private_status_sha256': digest(root / 'var/lib/dpkg/status')}


def runtime_snapshot(environment, checkout, source_sha):
    value = environment.get('SUDO_DARLING_EXPERIMENT')
    if not value:
        return {'present': False, 'reason': 'early control before source-installed runtime preparation'}
    work = producer.canonical(Path(value))
    receipt = work / 'runtime-inputs.json'
    if not receipt.exists():
        return {'present': False, 'reason': 'source-installed runtime receipt does not yet exist'}
    if receipt.is_symlink() or not receipt.is_file():
        raise ValueError('Original runtime receipt is not a regular file')
    producer.verify_sources(work, checkout, checkout, source_sha)
    original = receipt.read_bytes()
    recorded = json.loads(original)
    actual = manifest.runtime_files(Path('/usr'), recorded['runtime']['files'])
    if actual != recorded['runtime']['files']:
        raise ValueError('Original source-installed runtime differs from its receipt')
    extra = {}
    for path in sorted((work / 'results').glob('*.status')):
        if path.is_symlink() or not path.is_file():
            raise ValueError('Original experiment status is not a regular file')
        extra[str(path.relative_to(work))] = digest(path)
    for relative in ('results/runtime-inputs.sha256', 'logs/delivery-inventory.json',
                     'logs/delivery-files.json', 'sudo-system-build/input-manifest.json',
                     'sudo-system-build/signing-manifest.json'):
        path = work / relative
        if os.path.lexists(path) and (path.is_symlink() or not path.is_file()):
            raise ValueError('Original experiment inventory is not a regular file')
        extra[relative] = digest(path) if path.is_file() else None
    return {'present': True, 'path': str(receipt), 'sha256': hashlib.sha256(original).hexdigest(),
            'runtime_files': actual, 'existing_status_and_inventory': extra}


def outer_snapshot(work, label, token, environment, recorded_context, commands):
    output = work / ('database-' + label + '.json')
    argv = ['/usr/bin/sudo', '-n', '--', '/usr/bin/timeout', '-s', 'KILL', '30',
            '/usr/bin/python3', '-I', '-B', str(HERE / 'inventory.py')]
    event = command(argv, output, timeout=40)
    commands.append(event)
    if event['status'] != 0:
        raise ValueError('Outer native database inventory could not be verified: ' + label)
    database = json.loads(output.read_text())
    if (type(database.get('format')) is not int or database['format'] != 1 or
            database.get('kind') != 'native-package-database-inventory' or
            database.get('root') != '/var/lib/dpkg' or not isinstance(database.get('entries'), dict) or
            database.get('entries_sha256') != inventory_module.digest_record(database['entries']) or
            type(database.get('object_count')) is not int or
            not 1 <= database['object_count'] <= inventory_module.MAX_OBJECTS or
            database.get('object_count') != len(database['entries'])):
        raise ValueError('Outer native database inventory is malformed')
    mountinfo = Path('/proc/self/mountinfo').read_bytes()
    if len(mountinfo) > 4 * 1024 ** 2:
        raise ValueError('Outer mount inventory exceeds its bound')
    marker = '.darling-isolation-' + token
    for directory in PROTECTED_DIRECTORIES:
        if os.path.lexists(Path(directory) / marker):
            raise ValueError('A private isolation marker exists in the outer filesystem')
    return {'mountinfo_sha256': hashlib.sha256(mountinfo).hexdigest(),
            'mount_namespace': identity(Path('/proc/self/ns/mnt')),
            'pid_namespace': identity(Path('/proc/self/ns/pid')),
            'user_namespace': identity(Path('/proc/self/ns/user')),
            'usr': identity(Path('/usr')), 'etc': identity(Path('/etc')), 'database': identity(Path('/var/lib/dpkg')),
            'database_entries_sha256': database['entries_sha256'], 'database_object_count': database['object_count'],
            'outer_canaries_absent': True,
            'source_runtime': runtime_snapshot(environment, Path(recorded_context['checkout']), recorded_context['source_sha'])}


def verify_native(value, event, staged, outer):
    if (not isinstance(value, dict) or type(value.get('format')) is not int or value['format'] != 1 or
            value.get('kind') != 'native-package-isolation-control' or value.get('status') != 'passed' or
            type(event.get('status')) is not int or event['status'] != 0):
        raise ValueError('Actual fixed native isolation control did not pass')
    required = {'child_started': True, 'cleanup_observed': True, 'outer_mount_namespace_unchanged': True,
                'detached_worker_observed': True, 'lifetimes_live_before_teardown': True}
    if any(value.get(key) is not expected for key, expected in required.items()):
        raise ValueError('Native namespace or teardown observations are incomplete')
    for key, expected in (('child_stage', 12), ('child_errno', 0), ('inner_pid', 1), ('private_proc_count', 2),
                          ('inherited_pipe_descriptors', 5), ('query_status', 0), ('query_output_bytes', 0),
                          ('teardown_signal', signal.SIGKILL)):
        if type(value.get(key)) is not int or value[key] != expected:
            raise ValueError('Native isolation detail differs: ' + key)
    for key in ('init_host_pid', 'worker_host_pid', 'worker_inner_pid'):
        if type(value.get(key)) is not int or value[key] <= 1:
            raise ValueError('Native namespace process identity is missing')
    if value['init_host_pid'] == value['worker_host_pid']:
        raise ValueError('The detached child must have a distinct retained lifetime')
    for key in ('root', 'usr', 'etc', 'database', 'mount_namespace', 'pid_namespace', 'user_namespace'):
        pair = value.get(key)
        if (not isinstance(pair, list) or len(pair) != 2 or
                any(type(part) is not int or part < 0 for part in pair) or pair[1] == 0):
            raise ValueError('Native object/namespace identity is malformed')
    if any(value[key] != staged[key] for key in ('root', 'usr', 'etc', 'database')):
        raise ValueError('The native control used another filesystem root')
    if (any(value[key] == outer[key] for key in ('usr', 'etc', 'database', 'mount_namespace', 'pid_namespace')) or
            value['user_namespace'] != outer['user_namespace']):
        raise ValueError('The private root/process boundaries or unchanged user namespace were not observed')


def cleanup_evidence(value, event):
    if (not isinstance(value, dict) or type(value.get('format')) is not int or value['format'] != 1 or
            value.get('kind') != 'native-package-isolation-control' or value.get('cleanup_observed') is not True or
            type(event.get('status')) is not int or
            {'passed': 0, 'failed': 1, 'blocked': 2}.get(value.get('status')) != event['status']):
        return False
    if value.get('child_started') is False:
        return value.get('status') in ('failed', 'blocked') and isinstance(value.get('stage'), str)
    return (value.get('child_started') is True and type(value.get('init_host_pid')) is int and
            value['init_host_pid'] > 1 and value.get('outer_mount_namespace_unchanged') is True)


def run(work, recorded_context, environment):
    work.mkdir(mode=0o700)
    work.chmod(0o700)
    report = {'format': 1, 'kind': 'native-package-isolation-prerequisite', 'status': 'failed',
              'context': recorded_context, 'commands': [], 'problems': [], 'separation_observed': False,
              'private_root_removed': False, **UNQUALIFIED, 'query_command': QUERY_COMMAND,
              'scope': 'fixed host filesystem/process separation and forced-cleanup control only'}
    root, root_identity, before, staged, native = work / 'root', None, None, None, None
    native_event, native_passed = None, False
    token = secrets.token_hex(32)
    report['marker_nonce'] = token
    commands = report['commands']
    try:
        before = outer_snapshot(work, 'before', token, environment, recorded_context, commands)
        report['outer_before'] = before
        event = command(['/usr/bin/ldd', '/usr/bin/dpkg-query'], work / 'loader.log', timeout=10)
        commands.append(event)
        if event['status'] != 0:
            raise ValueError('The installed native query tool loader closure is unavailable')
        root.mkdir(mode=0o700)
        root.chmod(0o700)
        root_identity = identity(root)
        staged = stage_root(root, Path(recorded_context['checkout']), work,
                            [Path('/usr/bin/dpkg-query'), *library_paths((work / 'loader.log').read_text())])
        report['staged_inputs'] = staged
        write_new(work / 'tool-inventory.json', staged)
        binary = work / 'namespace-probe'
        compile_command = ['/usr/bin/cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-O2',
                           str(HERE / 'probe.c'), '-o', str(binary)]
        event = command(compile_command, work / 'build.log', timeout=30)
        commands.append(event)
        if event['status'] != 0:
            raise ValueError('The exact native namespace probe did not build')
        binary.chmod(0o755)
        report['probe_sha256'] = digest(binary)
        argv = ['/usr/bin/sudo', '-n', '--', '/usr/bin/timeout', '-s', 'KILL', '35',
                str(binary), str(root), str(recorded_context['native_uid']), token]
        event = command(argv, work / 'native.log', timeout=45)
        native_event = event
        commands.append(event)
        native = json.loads((work / 'native.log').read_text())
        report['native_observation'] = native
        if native.get('status') == 'blocked' and event['status'] == 2 and native.get('child_started') is False:
            report['status'] = 'blocked'
            raise ValueError('Required native capability is unavailable: ' + str(native.get('stage')))
        verify_native(native, event, staged, before)
        marker = '.darling-isolation-' + token
        for directory in PROTECTED_DIRECTORIES:
            path = root / directory.lstrip('/') / marker
            value = path.lstat()
            if (not stat.S_ISREG(value.st_mode) or value.st_uid != 0 or
                    stat.S_IMODE(value.st_mode) != 0o644 or path.read_text() != marker):
                raise ValueError('A required private filesystem marker is absent or different')
        if (root / 'var/lib/dpkg/status').read_bytes() or list((root / 'proc').iterdir()) or os.path.lexists(root / '.old-root'):
            raise ValueError('The private database, proc mount or old-root detachment state differs')
        if any(native_tool(Path(value['path'])) != value for value in staged['files']):
            raise ValueError('An outer native input changed during the namespace control')
        native_passed = True
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        report['problems'].append(str(error))
    finally:
        if before is not None:
            try:
                after = outer_snapshot(work, 'after', token, environment, recorded_context, commands)
                report['outer_after'] = after
                if after != before:
                    raise ValueError('The outer mount/package/runtime inventory changed during the control')
                if source_identity(Path(recorded_context['checkout']), recorded_context['source_sha']) != recorded_context['source_identity']:
                    raise ValueError('The producer source identity changed during execution')
                report['outer_inputs_unchanged'] = True
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
                report['outer_inputs_unchanged'] = False
                report['status'] = 'failed'
                report['problems'].append(str(error))
        cleanup_safe = native is None and not (work / 'native.log').exists()
        if native_event is not None:
            cleanup_safe = cleanup_evidence(native, native_event)
        if os.path.lexists(root) and cleanup_safe and report.get('outer_inputs_unchanged') is True:
            try:
                if root_identity is None or root.is_symlink() or identity(root) != root_identity:
                    raise ValueError('Private cleanup root identity changed')
                shutil.rmtree(root)
                report['private_root_removed'] = True
            except (OSError, ValueError) as error:
                report['problems'].append('Private root cleanup failed: ' + str(error))
        elif not os.path.lexists(root):
            report['private_root_removed'] = True
        if native_passed and report.get('outer_inputs_unchanged') is True and report['private_root_removed'] and not report['problems']:
            report['status'] = 'passed'
            report['separation_observed'] = True
        elif report['status'] != 'blocked' or not report['private_root_removed']:
            report['status'] = 'failed'
        write_new(work / 'report.json', report)
        print(json.dumps(report, sort_keys=True))
    return 0 if report['status'] == 'passed' else 2 if report['status'] == 'blocked' else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    try:
        recorded = context(os.environ, args.work)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(json.dumps({'format': 1, 'kind': 'native-package-isolation-prerequisite', 'status': 'blocked',
                          'problems': [str(error)], 'separation_observed': False, **UNQUALIFIED}))
        return 2
    return run(args.work, recorded, dict(os.environ))


if __name__ == '__main__':
    raise SystemExit(main())
