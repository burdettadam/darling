#!/usr/bin/env python3
"""Source-bound C++ EROFS authority investigation inside the existing Linux VM.

The Python comparison and this component have distinct receipts. Successful
execution here does not admit a backing or qualify Darling guest execution.
"""
import argparse
import ctypes
import hashlib
import importlib.util
import os
from pathlib import Path
import platform
import re
import resource
import stat
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
MODULE = 'tools/upstream-sudo/erofs-backing'
SERVER = 'src/external/darlingserver'
MAX_SOURCE = 2 * 1024**2
MAX_CONSUMER = 16 * 1024**2
MAX_SOURCES = 512
SOURCE_DIRECTORIES = ('internal-include', 'include', 'duct-tape/include',
                      'tests/host/process-filesystem-stubs', 'tests/host/credentials-stubs')
UNITS = ('process-filesystem', 'filesystem-process-state', 'fork-reservation',
         'filesystem-open-description', 'filesystem-path-resolver', 'filesystem-path-context',
         'filesystem-authority', 'filesystem-records', 'utility', 'image-generation',
         'guest-metadata', 'startup-directories', 'protected-installation',
         'filesystem-object', 'readable-object')
SOURCE_FILES = tuple('src/' + unit + '.cpp' for unit in UNITS) + (
    'duct-tape/src/task-credentials.c', 'scripts/generate-rpc-wrappers.py',
    'tests/host/process-filesystem-declarations.py', 'tests/host/erofs_authority_test.cpp',
    'tests/host/immutable_authority_test_support.hpp',
    'tests/build-immutable-authority.sh', 'tests/build-erofs-authority.sh')


def load(name, path):
    description = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(description)
    description.loader.exec_module(module)
    return module


native = load('erofs_authority_native_helpers', HERE / 'native.py')
controller, shared = native.controller, native.shared
require, encoded = native.require, native.encoded


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def read_regular(path, limit=MAX_SOURCE):
    descriptor = os.open(path, native.READ)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and 0 <= before.st_size <= limit,
                'authority input is not a bounded regular file: ' + str(path))
        with os.fdopen(descriptor, 'rb', closefd=False) as stream:
            raw = stream.read(limit + 1)
        after, named = os.fstat(descriptor), path.lstat()
        require(len(raw) == before.st_size and
                native.stable_fields(before) == native.stable_fields(after) == native.stable_fields(named),
                'authority input changed while reading: ' + str(path))
        return raw
    finally:
        os.close(descriptor)


def source_names(checkout, *, files=SOURCE_FILES):
    names = [SERVER + '/' + name for name in files]
    for directory in SOURCE_DIRECTORIES:
        base = checkout / SERVER / directory
        require(base.is_dir() and not base.is_symlink(), 'missing authority include directory: ' + directory)
        for path in sorted(base.rglob('*')):
            require(not path.is_symlink(), 'authority source symlink is not admitted')
            if path.is_file():
                names.append(str(path.relative_to(checkout)))
    require(0 < len(names) <= MAX_SOURCES and len(names) == len(set(names)),
            'authority source membership exceeds its fixed bound')
    return tuple(sorted(names))


def source_files(checkout, *, files=SOURCE_FILES):
    require(checkout.is_absolute() and checkout.resolve(strict=True) == checkout and
            HERE == checkout / MODULE, 'authority checkout is not canonical')
    return {name: sha256(read_regular(checkout / name)) for name in source_names(checkout, files=files)}


def git(checkout, *arguments):
    return subprocess.check_output(['/usr/bin/git', '-C', str(checkout), *arguments], timeout=15)


def source_identity(checkout, *, files=SOURCE_FILES):
    """Bind every compilation input to the exact server gitlink, not root git show."""
    commit = git(checkout, 'rev-parse', 'HEAD').decode('ascii').strip()
    require(re.fullmatch('[0-9a-f]{40}', commit) is not None and commit == os.environ.get('GITHUB_SHA'),
            'authority root checkout differs from the exact workflow commit')
    pin = git(checkout, 'ls-tree', 'HEAD', '--', SERVER).decode('ascii').split()
    require(len(pin) == 4 and pin[:2] == ['160000', 'commit'] and pin[3] == SERVER and
            re.fullmatch('[0-9a-f]{40}', pin[2]) is not None, 'missing exact authority server gitlink')
    server = checkout / SERVER
    require(git(server, 'rev-parse', 'HEAD').decode('ascii').strip() == pin[2],
            'authority server checkout differs from root gitlink')
    observed = source_files(checkout, files=files)
    for name, checksum in observed.items():
        relative = name[len(SERVER) + 1:]
        require(sha256(git(server, 'show', pin[2] + ':' + relative)) == checksum,
                'authority source differs from the server commit: ' + name)
    tracked = git(server, 'ls-tree', '-r', '--name-only', pin[2], '--',
                  *SOURCE_DIRECTORIES, *files).decode('utf-8').splitlines()
    require(set(observed) == {SERVER + '/' + name for name in tracked},
            'authority source inventory omits or adds committed compilation inputs')
    return {'root_commit': commit, 'server_commit': pin[2], 'source_files': observed,
            'source_digest': sha256(encoded(observed))}


def validate_contract(value):
    require(isinstance(value, dict) and set(value) ==
            {'server_commit', 'source_files', 'source_digest', 'consumer_sha256'},
            'authority contract fields differ')
    for name, length in (('server_commit', 40), ('source_digest', 64), ('consumer_sha256', 64)):
        require(isinstance(value[name], str) and re.fullmatch('[0-9a-f]{' + str(length) + '}', value[name]),
                'invalid authority contract field: ' + name)
    sources = value['source_files']
    require(isinstance(sources, dict) and 0 < len(sources) <= MAX_SOURCES and all(
        isinstance(name, str) and name.startswith(SERVER + '/') and
        re.fullmatch('[A-Za-z0-9_./-]+', name) and not any(part in ('', '.', '..') for part in name.split('/')) and
        isinstance(digest, str) and re.fullmatch('[0-9a-f]{64}', digest)
        for name, digest in sources.items()), 'invalid authority source map')
    require(sha256(encoded(sources)) == value['source_digest'], 'authority source digest differs')


def compiler_identity(driver):
    # Preserve the C++ driver spelling; only resolve the file being inventoried.
    resolved = driver.resolve(strict=True)
    return {'path': str(driver), 'resolved_path': str(resolved),
            'sha256': controller.file_digest(resolved),
            'version': subprocess.check_output([str(driver), '--version'], timeout=10).decode('utf-8')}


def proc_identity(expected_pid):
    status = native.host_status()
    observed = {'pid_scope': 'observer proc-visible PID', 'getpid': os.getpid(),
                'proc_pid': int(status['Pid']), 'proc_tgid': int(status['Tgid']),
                'namespace_pids': [int(value) for value in status['NSpid'].split()],
                'self_link': os.readlink('/proc/self'),
                'thread_self_link': os.readlink('/proc/thread-self')}
    require(observed['getpid'] == observed['proc_pid'] == observed['proc_tgid'] == expected_pid and
            observed['namespace_pids'] == [expected_pid] and
            observed['self_link'] == str(expected_pid) and
            observed['thread_self_link'] == str(expected_pid) + '/task/' + str(expected_pid),
            'authority procfs view differs from the current PID namespace')
    return observed


def namespace_run(root, fixture, uid, gid):
    result = {'status': 'failed', 'all_children_reaped': False, 'mount_removed': False,
              'private_proc_verified': False, 'private_proc_removed': False,
              'observer_pid_scope': 'observer proc-visible PID'}
    mounted, image_fd, proc_mounted, inherited_proc = False, None, False, None
    mountpoint = root / 'mounted-erofs'
    try:
        native.checked(native.LIBC.unshare(native.NEWNS), 'private authority mount namespace')
        native.checked(native.LIBC.mount(ctypes.c_void_p(), ctypes.c_char_p(b'/'), ctypes.c_void_p(),
                       ctypes.c_ulong(0x40000 | 16384), ctypes.c_void_p()), 'private authority mount propagation')
        require(os.getpid() == 1, 'authority namespace supervisor is not PID 1')
        # The inherited procfs belongs to the outer PID namespace. Mount a
        # private view after entering this PID namespace; production capture
        # correctly requires thread-self and getpid to agree.
        inherited_proc = os.open('/proc', native.DIRECTORY)
        inherited_mount = native.mount_id(inherited_proc)
        result['proc'] = {'inherited_mount_id': inherited_mount,
                          'inherited_proc_pid': native.host_pid(),
                          'inherited_thread_self': os.readlink('/proc/thread-self')}
        native.checked(native.LIBC.mount(ctypes.c_char_p(b'proc'), ctypes.c_char_p(b'/proc'),
                       ctypes.c_char_p(b'proc'), ctypes.c_ulong(1 | 2 | 4 | 8), ctypes.c_void_p()),
                       'private readonly,nosuid,nodev,noexec procfs mount')
        proc_mounted = True
        current = os.open('/proc', native.DIRECTORY)
        try:
            current_mount = native.mount_id(current)
            flags = os.fstatvfs(current).f_flag
            required = os.ST_RDONLY | os.ST_NOSUID | os.ST_NODEV | os.ST_NOEXEC
            require(current_mount != inherited_mount and flags & required == required,
                    'authority procfs mount identity or security flags differ')
        finally:
            os.close(current)
        result['proc'].update(mount_id=current_mount, mount_flags=flags, observation=proc_identity(1))
        result['private_proc_verified'] = True
        image_fd = os.open(fixture['image_path'], native.READ)
        before = native.stable_fields(os.fstat(image_fd))
        mountpoint.mkdir(mode=0o700)
        native.mount_image(image_fd, mountpoint, fixture['image_sha256'])
        mounted = True
        result['mount'] = {'source': 'FSCONFIG_SET_FD', 'image_sha256': fixture['image_sha256'],
                           'image_identity': list(before[:2]),
                           'kernel_source_relationship_attested_by_cpp': False}
        command = [str(fixture['consumer']), str(fixture['control_tree'].parent), fixture['generation_id'],
                   fixture['generation_manifest_sha256'], str(fixture['image_path']), fixture['image_sha256'],
                   str(mountpoint), str(uid), str(gid)]
        result['command'] = command
        result['actor'] = native.child(
            lambda: os.execve(command[0], command, {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'LANG': 'C'}),
            uid, gid, lambda actor: native.sibling(uid, gid, mountpoint, actor))
        observed = result['actor']['observations']
        require(all(observed.get(name) is True for name in
                    ('descriptors_retired', 'explicit_guest_policy_enforced', 'shared_paths_and_descriptions')) and
                observed.get('idle_backing_descriptors') == 1 and
                type(observed.get('checks')) is int and observed['checks'] > 0 and
                observed.get('runtime_admitted') is False,
                'authority consumer did not report the shared join and descriptor retirement without admission')
        withdrawal = command + ['--confinement-loss']
        result['confinement_loss_actor'] = native.child(
            lambda: os.execve(withdrawal[0], withdrawal, {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'LANG': 'C'}),
            uid, gid, lambda actor: native.sibling(uid, gid, mountpoint, actor))
        lost = result['confinement_loss_actor']['observations']
        require(all(lost.get(name) is True for name in
                    ('confinement_loss_refused', 'sticky_withdrawal', 'descriptors_retired')) and
                lost.get('runtime_admitted') is False,
                'authority did not fail closed and retire after actual confinement loss')
        # native.child reaps the sibling before releasing G. The deliberate
        # dumpability change tests withdrawal, not continuous confidentiality.
        result['confinement_loss_continuous_confidentiality_claimed'] = False
        require(native.stable_fields(os.fstat(image_fd)) == before and
                native.hash_fd(image_fd) == fixture['image_sha256'], 'authority backing image changed')
        result.update(image_unchanged=True, status='passed')
    except (OSError, ValueError, KeyError) as error:
        result.update(status='blocked' if isinstance(error, native.Blocked) else 'failed',
                      error=type(error).__name__ + ': ' + str(error))
        if hasattr(error, 'mount_refusal'):
            result['mount_refusal'] = error.mount_refusal
    finally:
        if image_fd is not None:
            os.close(image_fd)
        if mounted:
            try:
                native.checked(native.LIBC.umount2(ctypes.c_char_p(os.fsencode(mountpoint)), 0),
                               'authority EROFS unmount')
                result['mount_removed'] = True
            except OSError as error:
                result.update(status='failed', cleanup_error=str(error))
        else:
            result['mount_removed'] = True
        try:
            os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            result['all_children_reaped'] = True
        if not result['all_children_reaped']:
            result.update(status='failed', cleanup_error='authority namespace retained an unexpected child')
        if proc_mounted:
            try:
                native.checked(native.LIBC.umount2(ctypes.c_char_p(b'/proc'), 0), 'private authority procfs unmount')
                restored = os.open('/proc', native.DIRECTORY)
                try:
                    require(native.mount_id(restored) == inherited_mount,
                            'authority procfs unmount did not restore its inherited mount')
                finally:
                    os.close(restored)
                result['private_proc_removed'] = True
            except (OSError, ValueError) as error:
                result['status'] = 'failed'
                result.setdefault('cleanup_errors', []).append('private procfs: ' + str(error))
        else:
            result['private_proc_removed'] = True
        if inherited_proc is not None:
            os.close(inherited_proc)
    return result


def run(args):
    result = {'kind': 'darling-erofs-authority-native', 'status': 'blocked', 'nonce': args.nonce,
              'source_digest': args.source_digest, 'authority_source_digest': args.authority_source_digest,
              'server_commit': args.server_commit, 'consumer_sha256': args.consumer_sha256,
              'actor_uid': args.actor_uid, 'actor_gid': args.actor_gid,
              'root_fixture_removed': False, 'all_children_reaped': False, 'outer_mounts_unchanged': False,
              'private_proc_verified': False, 'private_proc_removed': False,
              **controller.UNQUALIFIED}
    root, pin = None, None
    try:
        require(sys.flags.isolated and sys.dont_write_bytecode and platform.machine() == 'x86_64',
                'authority investigation requires isolated Python on x86_64')
        require(shared.credentials('self')['uids'] == [0] * 4 and shared.credentials('self')['gids'] == [0] * 4,
                'authority investigation requires actual root identities')
        require(args.actor_uid == args.actor_gid == 1001 and
                re.fullmatch('[0-9a-f]{32}', args.nonce) and re.fullmatch('[0-9a-f]{40}', args.server_commit) and
                all(re.fullmatch('[0-9a-f]{64}', value) for value in
                    (args.source_digest, args.authority_source_digest, args.consumer_sha256, args.payload_sha256)),
                'invalid fixed authority invocation')
        for kind in ('uid', 'gid'):
            require(Path('/proc/self/' + kind + '_map').read_text().split() == ['0', '0', '4294967295'],
                    'authority native identity map is not complete')
        require(os.stat('/proc/self/ns/user').st_ino == os.stat('/proc/1/ns/user').st_ino,
                'authority user namespace differs from PID 1')
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        before, authority_before = controller.source_files(args.checkout), source_files(args.checkout)
        require(sha256(encoded(before)) == args.source_digest and
                sha256(encoded(authority_before)) == args.authority_source_digest,
                'authority invocation source digest differs')
        payload = read_regular(args.payload, 1024**2)
        consumer = read_regular(args.consumer, MAX_CONSUMER)
        require(sha256(payload) == args.payload_sha256 and sha256(consumer) == args.consumer_sha256,
                'authority invocation binary differs')
        outer = Path('/proc/self/mountinfo').read_bytes()
        dumpability_policy = Path('/proc/sys/fs/suid_dumpable').read_text()
        root = Path(tempfile.mkdtemp(prefix='darling-image-control-', dir='/root'))
        pin = os.open(root, native.DIRECTORY)
        fixture_module = load('erofs_authority_authored_fixture', HERE / 'fixture.py')
        commands = []
        result['commands'] = commands
        fixture = fixture_module.prepare(root, args.checkout, payload, commands, authority=True)
        protected_consumer = root / 'code' / 'erofs-authority-consumer'
        shared.write_new(protected_consumer, consumer, 0o700)
        require(sha256(read_regular(protected_consumer, MAX_CONSUMER)) == args.consumer_sha256,
                'protected authority consumer copy differs')
        fixture['consumer'] = protected_consumer
        initial = native.inventory(root)
        result.update(image_sha256=fixture['image_sha256'], image_uuid=fixture['image_uuid'],
                      generation_manifest_sha256=fixture['generation_manifest_sha256'],
                      generation_id=fixture['generation_id'], policy_digest=fixture['policy_digest'])
        result['authority'] = native.isolated(root, fixture, args.actor_uid, args.actor_gid, operation=namespace_run)
        for name in ('private_proc_verified', 'private_proc_removed'):
            result[name] = result['authority'].get(name) is True
        after = native.inventory(root)
        require({name: row for name, row in after.items() if name != 'mounted-erofs'} == initial and
                set(after) - set(initial) <= {'mounted-erofs'}, 'authority fixture or image changed')
        result['outer_mounts_unchanged'] = Path('/proc/self/mountinfo').read_bytes() == outer
        require(result['outer_mounts_unchanged'] and
                Path('/proc/sys/fs/suid_dumpable').read_text() == dumpability_policy,
                'authority outer mount state or dumpability policy changed')
        require(controller.source_files(args.checkout) == before and source_files(args.checkout) == authority_before and
                sha256(read_regular(args.consumer, MAX_CONSUMER)) == args.consumer_sha256,
                'authority source or consumer changed during execution')
        result['all_children_reaped'] = (result['authority'].get('all_children_reaped') is True and
                                         result['authority'].get('namespace_reaped') is True)
        result['status'] = result['authority']['status']
        require(result['authority'].get('mount_removed') is True, 'authority mount cleanup incomplete')
        require(result['private_proc_verified'] and result['private_proc_removed'],
                'authority private procfs observation or cleanup incomplete')
    except (OSError, ValueError, KeyError) as error:
        result.update(status='blocked' if root is None or isinstance(error, native.Blocked) else 'failed',
                      error=type(error).__name__ + ': ' + str(error))
    finally:
        if root is not None and pin is not None:
            try:
                native.cleanup(root, pin)
                result['root_fixture_removed'] = not root.exists()
            except (OSError, ValueError) as error:
                result.update(status='failed', cleanup_error=type(error).__name__ + ': ' + str(error))
            os.close(pin)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('checkout', 'payload', 'consumer'):
        parser.add_argument('--' + name, type=Path, required=True)
    for name in ('actor-uid', 'actor-gid'):
        parser.add_argument('--' + name, type=int, required=True)
    for name in ('nonce', 'source-digest', 'payload-sha256', 'authority-source-digest',
                 'consumer-sha256', 'server-commit'):
        parser.add_argument('--' + name, required=True)
    result = run(parser.parse_args())
    sys.stdout.buffer.write(encoded(result))
    return 0 if result['status'] == 'passed' else 2


if __name__ == '__main__':
    raise SystemExit(main())
