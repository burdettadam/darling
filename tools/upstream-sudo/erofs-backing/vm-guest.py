#!/usr/bin/env python3
"""Run the selected source-bound component inside the fixed Linux 7.3 test VM."""
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import stat
import subprocess
import sys


CHECKOUT = Path('/opt/darling-checkout')
INPUT = Path('/opt/erofs-input.json')
PAYLOAD = Path('/opt/native-payload')
CONSUMER = Path('/opt/authority-consumer')
OUTPUT = Path('/var/lib/erofs-results')
MODULE = 'tools/upstream-sudo/erofs-backing'
HERE = Path(__file__).resolve().parent
VM_SOURCE_NAMES = tuple(MODULE + '/' + name for name in (
    'vm-run.py', 'vm-prepare.py', 'vm-guest.py', 'vm-init.sh',
    'vm-kernel.json', 'VM-README.md', 'authority.py',
)) + ('.github/workflows/erofs-backing-vm.yaml',)
MAX_INPUT = 256 * 1024
MAX_SOURCE = 2 * 1024 * 1024
MAX_KERNEL = 128 * 1024 * 1024
FIELDS = ('st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_gid',
          'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')


def load_controller():
    spec = importlib.util.spec_from_file_location('erofs_vm_controller', HERE / 'run.py')
    controller = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(controller)
    return controller


controller = load_controller()
require, encoded = controller.require, controller.encoded


def read_owned_file(path, limit):
    """Read a fixed root-owned input without following its final component."""
    require(path.is_absolute() and path.resolve(strict=True) == path,
            'VM input path must be canonical: ' + str(path))
    for parent in path.parents:
        value = parent.stat()
        require(stat.S_ISDIR(value.st_mode) and value.st_uid == value.st_gid == 0 and
                not value.st_mode & 0o022, 'VM input ancestry is not protected: ' + str(parent))
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_uid == before.st_gid == 0 and
                before.st_nlink == 1 and not before.st_mode & 0o022 and
                0 <= before.st_size <= limit, 'VM input is not a protected bounded file: ' + str(path))
        with os.fdopen(descriptor, 'rb', closefd=False) as stream:
            raw = stream.read(limit + 1)
        after, named = os.fstat(descriptor), path.lstat()
        require(len(raw) == before.st_size and all(
            getattr(before, field) == getattr(after, field) == getattr(named, field)
            for field in FIELDS), 'VM input changed while reading: ' + str(path))
        return raw
    finally:
        os.close(descriptor)


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def source_inventory(names):
    return {name: sha256(read_owned_file(CHECKOUT / name, MAX_SOURCE)) for name in names}


def boot_marker(words, key):
    values = [word[len(key) + 1:] for word in words if word.startswith(key + '=')]
    require(len(values) == 1, 'VM boot requires exactly one ' + key + ' marker')
    return values[0]


def root_filesystem():
    descriptor = os.open('/root', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        value = os.fstat(descriptor)
        require(value.st_uid == value.st_gid == 0 and stat.S_IMODE(value.st_mode) == 0o700,
                'VM root fixture ancestor is not private')
        buffer = ctypes.create_string_buffer(512)
        libc = ctypes.CDLL(None, use_errno=True)
        if libc.fstatfs(descriptor, ctypes.byref(buffer)) != 0:
            raise OSError(ctypes.get_errno(), 'VM backing filesystem observation')
        magic = ctypes.c_long.from_buffer(buffer).value
        require(magic == 0xef53 and not os.fstatvfs(descriptor).f_flag & os.ST_RDONLY,
                'VM fixture requires an actual writable ext4 filesystem')
        mount_ids = [line.split()[1] for line in
                     Path('/proc/self/fdinfo/' + str(descriptor)).read_text().splitlines()
                     if line.startswith('mnt_id:') and len(line.split()) == 2]
        require(len(mount_ids) == 1 and mount_ids[0].isdigit(),
                'VM fixture mount identity is unavailable')
        records = [line for line in Path('/proc/self/mountinfo').read_text().splitlines()
                   if line.split(' ', 1)[0] == mount_ids[0]]
        require(len(records) == 1 and len(records[0].split(' - ')) == 2 and
                records[0].split(' - ')[1].split()[0] == 'ext4',
                'VM fixture mount is not ext4')
        return {'path': '/root', 'magic': magic, 'read_only': False,
                'mount_id': int(mount_ids[0]), 'mountinfo': records[0]}
    finally:
        os.close(descriptor)


def kernel_inventory(contract):
    release = platform.uname().release
    require(re.fullmatch(r'7\.3\.[0-9]+(?:[-+][A-Za-z0-9._+-]+)?', contract['release']) is not None and
            release == contract['release'], 'VM did not boot the selected Linux 7.3 release')
    image = Path('/boot') / ('vmlinuz-' + release)
    config = Path('/boot') / ('config-' + release)
    image_hash = sha256(read_owned_file(image, MAX_KERNEL))
    config_raw = read_owned_file(config, MAX_SOURCE)
    config_hash = sha256(config_raw)
    require(image_hash == contract['image_sha256'] and config_hash == contract['config_sha256'],
            'copied VM kernel artifacts differ from the boot request')
    options = dict(line.split('=', 1) for line in config_raw.decode('ascii').splitlines()
                   if line.startswith('CONFIG_') and '=' in line)
    require(options.get('CONFIG_EROFS_FS') in ('y', 'm') and
            options.get('CONFIG_EROFS_FS_BACKED_BY_FILE') == 'y' and
            options.get('CONFIG_EXT4_FS') in ('y', 'm') and
            all(options.get(name) == 'y' for name in
                ('CONFIG_FHANDLE', 'CONFIG_NAMESPACES', 'CONFIG_PID_NS', 'CONFIG_PROC_FS')),
            'selected kernel configuration lacks required native probe facilities')
    return {'observed_uname': platform.uname()._asdict(), 'image_path': str(image),
            'image_sha256': image_hash, 'config_path': str(config), 'config_sha256': config_hash,
            'config_scope': 'copied build configuration; not running-kernel attestation',
            'erofs_options': {key: value for key, value in options.items() if key.startswith('CONFIG_EROFS_')}}


def write_result(name, value):
    raw = encoded(value)
    require(len(raw) <= controller.MAX_LOG, 'VM receipt exceeds its fixed bound')
    descriptor = os.open(OUTPUT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                         os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def launch_native(command, probe='native'):
    # Initramfs can leave umask 0000; protect the exact receipts at creation.
    inherited_umask = os.umask(0o077)
    try:
        return controller.launch(command, OUTPUT / (probe + '.json'), OUTPUT / (probe + '.stderr'), 190)
    finally:
        os.umask(inherited_umask)


def validate_contract(value):
    authority_mode = isinstance(value, dict) and value.get('mode') == 'authority'
    fields = {'format', 'kind', 'nonce', 'root_commit', 'actor_uid', 'actor_gid',
              'native_source_files', 'source_digest', 'vm_source_files', 'vm_source_digest', 'payload_sha256', 'kernel'}
    require(isinstance(value, dict) and set(value) == fields | ({'mode', 'authority'} if authority_mode else set()) and
            value['format'] == (2 if authority_mode else 1) and value['kind'] == 'darling-erofs-vm-input' and
            value['actor_uid'] == value['actor_gid'] == 1001,
            'VM invocation schema or fixed actor identity differs')
    for key, length in (('nonce', 32), ('root_commit', 40), ('source_digest', 64),
                        ('vm_source_digest', 64), ('payload_sha256', 64)):
        require(isinstance(value[key], str) and re.fullmatch('[0-9a-f]{' + str(length) + '}', value[key]),
                'invalid VM invocation field: ' + key)
    for key, names in (('native_source_files', controller.SOURCE_NAMES), ('vm_source_files', VM_SOURCE_NAMES)):
        require(isinstance(value[key], dict) and set(value[key]) == set(names) and all(
            isinstance(digest, str) and re.fullmatch('[0-9a-f]{64}', digest) for digest in value[key].values()),
            'VM source map differs: ' + key)
    require(isinstance(value['kernel'], dict) and set(value['kernel']) ==
            {'release', 'image_sha256', 'config_sha256'} and
            isinstance(value['kernel']['release'], str) and all(
                isinstance(value['kernel'][key], str) and re.fullmatch('[0-9a-f]{64}', value['kernel'][key])
                for key in ('image_sha256', 'config_sha256')), 'VM kernel artifact contract differs')


def component_tools(authority_mode):
    observed = controller.tool_inventory()
    if authority_mode:
        observed['authority_runtime_packages'] = subprocess.check_output(
            ['/usr/bin/dpkg-query', '-W', '-f=${binary:Package}\t${Version}\n',
             'libstdc++6', 'libssl-dev', 'libc6', 'libgcc-s1'], timeout=10).decode('utf-8')
    return observed


def run():
    report = {'format': 1, 'kind': 'darling-erofs-linux-vm-result', 'status': 'blocked',
              'native_launched': False, 'source_stable': False, 'tools_stable': False,
              'native_process_reaped': False, 'kernel_artifacts_stable': False,
              **controller.UNQUALIFIED}
    output_ready = False
    try:
        require(sys.flags.isolated and sys.dont_write_bytecode and platform.machine() == 'x86_64',
                'VM entrypoint requires isolated Python on x86_64')
        require(os.getresuid() == os.getresgid() == (0, 0, 0), 'VM entrypoint requires actual root identities')
        for kind in ('uid', 'gid'):
            require(Path('/proc/self/' + kind + '_map').read_text().split() == ['0', '0', '4294967295'],
                    'VM identity map is not complete')
        require(os.stat('/proc/self/ns/user').st_ino == os.stat('/proc/1/ns/user').st_ino,
                'VM entrypoint is in a different user namespace from PID 1')
        require(HERE == CHECKOUT / MODULE and CHECKOUT.resolve(strict=True) == CHECKOUT,
                'VM entrypoint is outside its fixed checkout')
        raw = read_owned_file(INPUT, MAX_INPUT)
        value = json.loads(raw)
        validate_contract(value)
        mode = value.get('mode', 'comparison')
        probe = 'authority' if mode == 'authority' else 'native'
        words = Path('/proc/cmdline').read_text().split()
        require(boot_marker(words, 'darling.erofs_vm') == value['nonce'] and
                boot_marker(words, 'darling.erofs_input_sha256') == sha256(raw),
                'VM boot markers differ from the supplied invocation')
        report.update(mode=mode, nonce=value['nonce'], root_commit=value['root_commit'],
                      input_sha256=sha256(raw), source_digest=value['source_digest'],
                      vm_source_digest=value['vm_source_digest'],
                      actor_uid=value['actor_uid'], actor_gid=value['actor_gid'])
        OUTPUT.mkdir(mode=0o700)
        output_ready = True
        report['observed_uname'] = platform.uname()._asdict()
        report['expected_kernel'] = value['kernel']
        report['root_filesystem'] = root_filesystem()
        kernel_before = kernel_inventory(value['kernel'])
        native_before = source_inventory(controller.SOURCE_NAMES)
        vm_before = source_inventory(VM_SOURCE_NAMES)
        require(native_before == value['native_source_files'] == controller.source_files(CHECKOUT) and
                vm_before == value['vm_source_files'] and
                sha256(encoded(native_before)) == value['source_digest'] and
                sha256(encoded(vm_before)) == value['vm_source_digest'], 'VM source binding differs')
        payload_hash = sha256(read_owned_file(PAYLOAD, 1024 * 1024))
        require(payload_hash == value['payload_sha256'], 'VM executable payload differs')
        report.update(kernel=kernel_before, payload_sha256=payload_hash)
        tools_before = component_tools(mode == 'authority')
        sources_before = {'native': native_before, 'vm': vm_before}
        authority = None
        if mode == 'authority':
            # This module is imported only after its protected VM source bytes
            # and all the modules it imports have matched the boot contract.
            description = importlib.util.spec_from_file_location('erofs_vm_authority', HERE / 'authority.py')
            authority = importlib.util.module_from_spec(description)
            description.loader.exec_module(authority)
            authority.validate_contract(value['authority'])
            bound = value['authority']
            files = source_inventory(bound['source_files'])
            require(files == bound['source_files'] == authority.source_files(CHECKOUT) and
                    sha256(encoded(files)) == bound['source_digest'] and
                    sha256(read_owned_file(CONSUMER, authority.MAX_CONSUMER)) == bound['consumer_sha256'],
                    'authority source or executable binding differs')
            sources_before['authority'] = {key: bound[key] for key in ('server_commit', 'source_files', 'source_digest')}
            report['authority'] = bound
        write_result('sources-before.json', sources_before)
        write_result('tools-before.json', tools_before)
        command = ['/usr/bin/timeout', '-s', 'KILL', '180', '/usr/bin/python3', '-I', '-B',
                   str(HERE / ('authority.py' if authority is not None else 'native.py')), '--checkout', str(CHECKOUT),
                   '--actor-uid', str(value['actor_uid']), '--actor-gid', str(value['actor_gid']),
                   '--nonce', value['nonce'], '--source-digest', value['source_digest'],
                   '--payload', str(PAYLOAD), '--payload-sha256', payload_hash]
        if authority is not None:
            command += ['--consumer', str(CONSUMER), '--consumer-sha256', bound['consumer_sha256'],
                        '--server-commit', bound['server_commit'], '--authority-source-digest', bound['source_digest']]
        report.update(command=command, native_launched=True)
        status = launch_native(command, probe)
        report.update(native_exit_code=status, native_process_reaped=True,
                      native_stdout_sha256=controller.file_digest(OUTPUT / (probe + '.json')),
                      native_stderr_sha256=controller.file_digest(OUTPUT / (probe + '.stderr')))
        sources_after = {'native': source_inventory(controller.SOURCE_NAMES),
                         'vm': source_inventory(VM_SOURCE_NAMES)}
        if authority is not None:
            after = source_inventory(bound['source_files'])
            sources_after['authority'] = {'server_commit': bound['server_commit'], 'source_files': after,
                                          'source_digest': sha256(encoded(after))}
            require(sha256(read_owned_file(CONSUMER, authority.MAX_CONSUMER)) == bound['consumer_sha256'],
                    'authority consumer changed during execution')
        tools_after, kernel_after = component_tools(mode == 'authority'), kernel_inventory(value['kernel'])
        write_result('sources-after.json', sources_after)
        write_result('tools-after.json', tools_after)
        report['source_stable'] = sources_before == sources_after
        report['tools_stable'] = tools_before == tools_after
        report['kernel_artifacts_stable'] = kernel_before == kernel_after
        require(report['source_stable'] and report['tools_stable'] and report['kernel_artifacts_stable'] and
                sha256(read_owned_file(INPUT, MAX_INPUT)) == report['input_sha256'] and
                sha256(read_owned_file(PAYLOAD, 1024 * 1024)) == payload_hash,
                'VM invocation inputs changed during the selected component')
        native = json.loads(read_owned_file(OUTPUT / (probe + '.json'), controller.MAX_LOG))
        require(isinstance(native, dict), 'native receipt is not a JSON object')
        report['native_status'] = native.get('status')
        require(native.get('kind') == ('darling-erofs-authority-native' if authority is not None
                                      else 'darling-erofs-backing-native'), 'native component kind differs')
        require(native.get('nonce') == value['nonce'] and native.get('source_digest') == value['source_digest'] and
                native.get('actor_uid') == value['actor_uid'] and native.get('actor_gid') == value['actor_gid'],
                'native receipt is not bound to this VM invocation')
        if authority is not None:
            require(native.get('server_commit') == bound['server_commit'] and
                    native.get('authority_source_digest') == bound['source_digest'] and
                    native.get('consumer_sha256') == bound['consumer_sha256'],
                    'authority receipt is not bound to this compiled source')
            require(all(native.get(name) is True for name in ('private_proc_verified', 'private_proc_removed')),
                    'authority private procfs observation or normal unmount was not verified')
            report.update(private_proc_verified=True, private_proc_removed=True)
        require(all(native.get(key) is False for key in controller.UNQUALIFIED),
                'native receipt promoted a wider qualification')
        require(all(native.get(key) is True for key in
                    ('root_fixture_removed', 'all_children_reaped', 'outer_mounts_unchanged')),
                'native cleanup was not completely observed')
        report.update(native_fixture_removed=True, native_children_reaped=True, native_outer_mounts_unchanged=True)
        require(native.get('status') in ('passed', 'blocked', 'failed') and
                status == (0 if native['status'] == 'passed' else 2), 'native status and process exit differ')
        report['status'] = native['status']
        if report['status'] != 'passed':
            report['reason'] = 'selected native component did not pass; preserve its exact receipt'
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        report.update(status='failed' if report['native_launched'] else 'blocked',
                      error=type(error).__name__ + ': ' + str(error))
    finally:
        if output_ready:
            write_result('guest-report.json', report)
            directory = os.open(OUTPUT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
    print(json.dumps(report, sort_keys=True), flush=True)
    return 0 if report['status'] == 'passed' else 2


if __name__ == '__main__':
    raise SystemExit(run())
