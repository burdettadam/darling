#!/usr/bin/env python3
"""Actual, isolated Linux backing comparison; never constructs a production reader."""
import argparse
import ctypes
import errno
import fcntl
import hashlib
import importlib.util
import json
import mmap
import os
from pathlib import Path
import platform
import re
import resource
import select
import signal
import stat
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def load(name, path):
    description = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(description)
    description.loader.exec_module(module)
    return module


shared = load('erofs_shared_native', HERE.parent / 'image-generation-native/native.py')
controller = load('erofs_controller_contract', HERE / 'run.py')
require, encoded = shared.require, controller.encoded
LIBC = shared.LIBC
LIBC.syscall.restype = ctypes.c_long
DIRECTORY, READ = shared.DIRECTORY, shared.READ
FILE_LIMIT, TOTAL_LIMIT, OBJECT_LIMIT = 16 * 1024 * 1024, 64 * 1024 * 1024, 256
NEWNS, NEWPID = 0x20000, 0x20000000
PREPARED_CAPS = (1 << 2) | (1 << 21)  # DAC_READ_SEARCH and SYS_ADMIN; never retained after drop.
UNSUPPORTED = {errno.ENOSYS, errno.EOPNOTSUPP, errno.ENODEV, errno.EINVAL, errno.EPERM}


class Blocked(OSError):
    pass


def checked(value, operation):
    if value < 0:
        raise OSError(ctypes.get_errno(), operation)
    return value


def syscall(number, *arguments):
    return checked(LIBC.syscall(ctypes.c_long(number), *arguments), 'native syscall ' + str(number))


def prctl(option, value=0):
    return checked(LIBC.prctl(option, value, 0, 0, 0), 'prctl ' + str(option))


def descriptor_set():
    result = set()
    for name in os.listdir('/proc/self/fd'):
        try:
            fcntl.fcntl(int(name), fcntl.F_GETFD)
            result.add(int(name))
        except OSError as error:
            if error.errno != errno.EBADF:
                raise
    return result


def close_except(keep):
    for descriptor in descriptor_set() - set(keep):
        os.close(descriptor)


def host_status(pid='self'):
    text = Path('/proc/' + str(pid) + '/status').read_text()
    require(len(text) <= 65536, 'proc status exceeds bound')
    return dict(line.split(':', 1) for line in text.splitlines() if ':' in line)


def host_pid():
    return int(host_status()['Pid'])


def observe_identity(uid, gid):
    observed = shared.credentials('self')
    require(observed['uids'] == [uid] * 4 and observed['gids'] == [gid] * 4 and
            observed['groups'] == [gid] and not any(observed['capabilities'].values()) and
            observed['no_new_privileges'] == 1 and prctl(3) == 0 and prctl(27) == 0,
            'actual ordinary identity or confinement differs')
    observed.update(dumpable=prctl(3), securebits=prctl(27),
                    bounding_capabilities=int(host_status()['CapBnd'], 16))
    return observed


def capabilities(mask):
    class Header(ctypes.Structure):
        _fields_ = [('version', ctypes.c_uint32), ('pid', ctypes.c_int)]
    class Bits(ctypes.Structure):
        _fields_ = [('effective', ctypes.c_uint32), ('permitted', ctypes.c_uint32),
                    ('inheritable', ctypes.c_uint32)]
    header = Header(0x20080522, 0)
    data = (Bits * 2)(Bits(mask & 0xffffffff, mask & 0xffffffff, 0),
                      Bits(mask >> 32, mask >> 32, 0))
    syscall(126, ctypes.byref(header), ctypes.byref(data))


def prepare_ids(uid, gid):
    """Change effective/fs IDs before acquiring any protected read capability."""
    require(len(os.listdir('/proc/self/task')) == 1 and prctl(27) == 0,
            'native actor must be single-threaded with zero securebits')
    original = signal.pthread_sigmask(signal.SIG_BLOCK,
        signal.valid_signals() - {signal.SIGKILL, signal.SIGSTOP})
    prctl(38, 1)
    prctl(8, 0)
    checked(LIBC.prctl(47, 4, 0, 0, 0), 'clear ambient capabilities')
    os.setgroups([gid])
    os.setresgid(gid, gid, gid)
    os.setresuid(0, uid, 0)
    capabilities(PREPARED_CAPS)
    prctl(4, 0)
    actual = shared.credentials('self')
    require(actual['uids'] == [0, uid, 0, uid] and actual['gids'] == [gid] * 4 and
            actual['groups'] == [gid] and actual['capabilities'] ==
            {'CapInh': 0, 'CapPrm': PREPARED_CAPS, 'CapEff': PREPARED_CAPS, 'CapAmb': 0} and
            prctl(3) == 0, 'prepared native identity differs before capture')
    return original


def finish_ids(uid, gid, original):
    # Neither effective nor filesystem UID changes while descriptors are held.
    os.setresuid(uid, uid, uid)
    capabilities(0)
    shared.bind_parent_lifetime(1)
    observe_identity(uid, gid)
    signal.pthread_sigmask(signal.SIG_SETMASK, original)


def stable_fields(value):
    return tuple(getattr(value, key) for key in ('st_dev', 'st_ino', 'st_mode', 'st_uid',
        'st_gid', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))


def hash_fd(descriptor):
    before = os.fstat(descriptor)
    require(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= FILE_LIMIT,
            'file exceeds this fixed investigation bound')
    digest, offset = hashlib.sha256(), 0
    while offset < before.st_size:
        block = os.pread(descriptor, min(65536, before.st_size - offset), offset)
        require(block, 'file shortened during hashing')
        digest.update(block)
        offset += len(block)
    require(stable_fields(os.fstat(descriptor)) == stable_fields(before), 'file changed during hashing')
    return digest.hexdigest()


def mount_id(descriptor):
    text = Path('/proc/self/fdinfo/' + str(descriptor)).read_text()
    values = [int(line.split(':', 1)[1]) for line in text.splitlines() if line.startswith('mnt_id:')]
    require(len(text) <= 65536 and len(values) == 1 and values[0] > 0, 'missing descriptor mount identity')
    return values[0]


def inventory(root, *, object_limit=OBJECT_LIMIT):
    """Profile-local bounds; the older publication helper's 1 MiB limit stays intact."""
    require(type(object_limit) is int and object_limit > 0, 'invalid fixture object limit')
    result, total, root_mount = {}, 0, None
    def visit(fd, prefix):
        nonlocal total
        require(mount_id(fd) == root_mount and prefix.count('/') <= 8, 'inventory crosses mount or depth boundary')
        value = os.fstat(fd)
        result[prefix] = {'identity': [value.st_dev, value.st_ino], 'uid': value.st_uid,
                         'gid': value.st_gid, 'mode': stat.S_IMODE(value.st_mode), 'kind': 'directory'}
        for name in sorted(os.listdir(fd)):
            require(len(result) < object_limit, 'fixture object bound exceeded')
            path = prefix + '/' + name if prefix else name
            state = os.stat(name, dir_fd=fd, follow_symlinks=False)
            require(state.st_uid == state.st_gid == 0, 'foreign native owner in fixture')
            if stat.S_ISDIR(state.st_mode):
                child = os.open(name, DIRECTORY, dir_fd=fd)
                try:
                    require(shared.identity(os.fstat(child)) == shared.identity(state), 'directory identity changed')
                    visit(child, path)
                finally:
                    os.close(child)
            else:
                row = {'identity': [state.st_dev, state.st_ino], 'uid': state.st_uid, 'gid': state.st_gid,
                       'mode': stat.S_IMODE(state.st_mode), 'links': state.st_nlink}
                if stat.S_ISLNK(state.st_mode):
                    row.update(kind='symlink', target=os.readlink(name, dir_fd=fd))
                else:
                    require(stat.S_ISREG(state.st_mode), 'unexpected fixture object')
                    child = os.open(name, READ, dir_fd=fd)
                    try:
                        require(shared.identity(os.fstat(child)) == shared.identity(state), 'file identity changed')
                        require(mount_id(child) == root_mount, 'inventory file crosses mount boundary')
                        row.update(kind='file', sha256=hash_fd(child), size=state.st_size)
                    finally:
                        os.close(child)
                    total += state.st_size
                    require(total <= TOTAL_LIMIT, 'fixture byte bound exceeded')
                result[path] = row
    fd = os.open(root, DIRECTORY)
    try:
        root_mount = mount_id(fd)
        visit(fd, '')
    finally:
        os.close(fd)
    return result


def cleanup(root, pin, *, object_limit=OBJECT_LIMIT):
    value = os.fstat(pin)
    require(root.parent == Path('/root') and re.fullmatch('darling-image-control-[a-z0-9_]+', root.name) and
            shared.identity(root.lstat()) == shared.identity(value) and value.st_uid == value.st_gid == 0 and
            stat.S_IMODE(value.st_mode) == 0o700, 'cleanup root protection or identity changed')
    root_mount = mount_id(pin)
    rows = inventory(root, object_limit=object_limit)
    def remove(fd, prefix):
        require(mount_id(fd) == root_mount, 'cleanup directory crosses mount boundary')
        names = sorted(name.rsplit('/', 1)[-1] for name in rows if name and
                       (name.rsplit('/', 1)[0] if '/' in name else '') == prefix)
        require(sorted(os.listdir(fd)) == names, 'cleanup membership changed')
        for name in names:
            path = prefix + '/' + name if prefix else name
            before = os.stat(name, dir_fd=fd, follow_symlinks=False)
            require(list(shared.identity(before)) == rows[path]['identity'], 'cleanup object replaced')
            witnessed = os.open(name, os.O_PATH | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
            try:
                require(shared.identity(os.fstat(witnessed)) == shared.identity(before) and
                        mount_id(witnessed) == root_mount, 'cleanup object identity or mount changed')
            finally:
                os.close(witnessed)
            if rows[path]['kind'] == 'directory':
                child = os.open(name, DIRECTORY, dir_fd=fd)
                try:
                    require(shared.identity(os.fstat(child)) == shared.identity(before), 'cleanup directory replaced')
                    remove(child, path)
                finally:
                    os.close(child)
                os.rmdir(name, dir_fd=fd)
            else:
                os.unlink(name, dir_fd=fd)
    remove(pin, '')
    require(shared.identity(root.lstat()) == shared.identity(value), 'cleanup root replaced')
    root.rmdir()


def fid(fd):
    class Handle(ctypes.Structure):
        _fields_ = [('length', ctypes.c_uint), ('kind', ctypes.c_int), ('data', ctypes.c_ubyte * 128)]
    value, mount_id = Handle(), ctypes.c_int()
    value.length = 128
    ctypes.set_errno(0)
    answer = LIBC.name_to_handle_at(fd, ctypes.c_char_p(b''), ctypes.byref(value),
                                    ctypes.byref(mount_id), 4608)
    error = ctypes.get_errno() if answer else 0
    if not error and not 0 < value.length <= 128:
        error = errno.EOVERFLOW
    return {'flags': 4608, 'requested_bytes': 128, 'reported_bytes': value.length, 'errno': error,
            'type': value.kind if not error else None, 'mount_id': mount_id.value,
            'bytes': bytes(value.data[:value.length]).hex() if not error else None}


def ready(value):
    send(1, {'ready': True, 'host_pid': host_pid(), **value})
    require(select.select([0], [], [], 15)[0] and os.read(0, 1) == b'G', 'actor release deadline expired')


def send(descriptor, value):
    data = memoryview(encoded(value))
    require(len(data) <= 262144, 'native protocol output exceeds bound')
    while data:
        count = os.write(descriptor, data)
        require(count > 0, 'native protocol write made no progress')
        data = data[count:]


def namespace_failure_frame(error):
    """A bounded diagnostic from the child, never a qualifying receipt."""
    raw = (type(error).__name__ + ': ' + str(error)).encode('ascii', 'backslashreplace')
    return {'format': 1, 'scope': 'namespace-child-exception', 'status': 'failed',
            'error': raw[:1024].decode('ascii'), 'truncated': len(raw) > 1024}


def checked_namespace_result(result, exit_code):
    """Reject any failure frame, regardless of result data and exit status."""
    require(type(exit_code) is int, 'namespace exit code is not an integer')
    if exit_code:
        if (isinstance(result, dict) and set(result) ==
                {'format', 'scope', 'status', 'error', 'truncated'} and
                type(result['format']) is int and result['format'] == 1 and
                result['scope'] == 'namespace-child-exception' and
                result['status'] == 'failed' and isinstance(result['error'], str) and
                0 < len(result['error']) <= 1024 and result['error'].isascii() and
                type(result['truncated']) is bool):
            raise ValueError('namespace supervisor failed (exit ' + str(exit_code) +
                             '): ' + result['error'])
        raise ValueError('namespace supervisor failed (exit ' + str(exit_code) + ')')
    require(isinstance(result, dict) and result.get('scope') != 'namespace-child-exception',
            'namespace failure frame cannot qualify')
    return result


def terminate(pid, pidfd):
    if not select.select([pidfd], [], [], 0)[0]:
        try:
            signal.pidfd_send_signal(pidfd, signal.SIGKILL)
        except ProcessLookupError:
            pass  # Exact pidfd target exited between observation and signal.
    require(select.select([pidfd], [], [], 5)[0], 'child failed to terminate')
    return os.waitpid(pid, 0)[1]


def child(function, uid, gid, observer=None):
    incoming, release = os.pipe()
    output, outgoing = os.pipe()
    pid = os.fork()
    if pid == 0:
        try:
            os.dup2(incoming, 0)
            os.dup2(outgoing, 1)
            close_except({0, 1, 2})
            os.chdir('/')
            shared.bind_parent_lifetime(1)
            result = function()
            send(1, {'passed': True, 'observations': result})
            os._exit(0)
        except BaseException as error:
            send(1, {'passed': False, 'error': type(error).__name__ + ': ' + str(error)})
            os._exit(1)
    os.close(incoming)
    os.close(outgoing)
    descriptor, reaped = None, False
    try:
        descriptor = os.pidfd_open(pid)
        initial = shared.receive(output)
        require(initial.get('ready') is True, 'child did not reach measured ordinary state: ' + str(initial))
        status = host_status(initial['host_pid'])
        require(int(status['PPid']) == host_pid() and int(status['NSpid'].split()[-1]) == pid,
                'reported host PID is not this exact namespace child')
        independent = shared.credentials(initial['host_pid'])
        require(independent['uids'] == [uid] * 4 and independent['gids'] == [gid] * 4 and
                independent['groups'] == [gid] and not any(independent['capabilities'].values()) and
                independent['no_new_privileges'] == 1, 'independent ordinary credential observation differs')
        observed = observer(initial) if observer else None
        os.write(release, b'G')
        result = shared.receive(output, limit=262144)
        require(select.select([descriptor], [], [], 15)[0], 'child completion deadline expired')
        status = os.waitpid(pid, 0)[1]
        reaped = True
        require(os.waitstatus_to_exitcode(status) == 0 and result.get('passed') is True,
                'native actor failed: ' + str(result))
        return {'independent_credentials': independent, 'initial': initial,
                'sibling': observed, 'observations': result['observations'], 'reaped': True}
    finally:
        try:
            if not reaped:
                if descriptor is None:
                    os.kill(pid, signal.SIGKILL)
                    descriptor = os.pidfd_open(pid)
                terminate(pid, descriptor)
        finally:
            if descriptor is not None:
                os.close(descriptor)
            os.close(output)
            os.close(release)


def sibling(uid, gid, tree, actor):
    def body():
        original = prepare_ids(uid, gid)
        finish_ids(uid, gid, original)
        ready({})
        failures = {}
        paths = {'direct_tree': str(tree), 'direct_payload': str(tree / 'bin/task'),
                 'broker_root_fd': '/proc/' + str(actor['host_pid']) + '/fd/' + str(actor['root_fd']),
                 'broker_proc_root': '/proc/' + str(actor['host_pid']) + '/root' + str(tree)}
        for name, path in paths.items():
            try:
                descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC)
            except OSError as error:
                failures[name] = error.errno
            else:
                os.close(descriptor)
                failures[name] = 0
        require(all(value == errno.EACCES for value in failures.values()), 'same-UID sibling obtained protected access')
        return {'denials': failures, 'identity': observe_identity(uid, gid)}
    return child(body, uid, gid)


def execute(fd):
    incoming, outgoing = os.pipe()
    parent, pid = os.getpid(), os.fork()
    if pid == 0:
        try:
            os.dup2(outgoing, 1)
            close_except({0, 1, 2, fd})
            os.chdir('/')
            require(fcntl.fcntl(fd, fcntl.F_GETFD) & fcntl.FD_CLOEXEC, 'executable FD is not close-on-exec')
            shared.bind_parent_lifetime(parent)
            os.execve(fd, ['darling-erofs-native-payload'], {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'})
        except BaseException:
            os._exit(127)
    os.close(outgoing)
    descriptor, reaped = None, False
    try:
        descriptor = os.pidfd_open(pid)
        require(select.select([incoming], [], [], 5)[0], 'native exec output deadline expired')
        value = os.read(incoming, 1024)
        require(select.select([descriptor], [], [], 5)[0], 'native exec completion deadline expired')
        status = os.waitpid(pid, 0)[1]
        reaped = True
        require(os.waitstatus_to_exitcode(status) == 0 and value == b'darling-erofs-native-exec-ok\n' and
                os.read(incoming, 1024) == b'', 'inert native execution or descriptor closure failed')
        return {'exit_status': 0, 'payload_confirmed_no_descriptors_above_stdio': True}
    finally:
        try:
            if not reaped:
                if descriptor is None:
                    os.kill(pid, signal.SIGKILL)
                    descriptor = os.pidfd_open(pid)
                terminate(pid, descriptor)
        finally:
            if descriptor is not None:
                os.close(descriptor)
            os.close(incoming)


def probe(kind, tree, expected, uid, gid, identity_only=False):
    baseline = descriptor_set()
    original = prepare_ids(uid, gid)
    root_fd = os.open(tree, DIRECTORY)
    root_state = os.fstat(root_fd)
    require(root_state.st_uid == root_state.st_gid == 0 and
            stat.S_IMODE(root_state.st_mode) == (0o700 if kind == 'private' else 0o555),
            'retained root has the wrong native projection')
    retained_file = os.open('bin/task', READ, dir_fd=root_fd) if kind == 'private' else None
    held = {root_fd} | ({retained_file} if retained_file is not None else set())
    require(descriptor_set() == baseline | held and all(fcntl.fcntl(fd, fcntl.F_GETFD) & fcntl.FD_CLOEXEC for fd in held),
            'capture retained an unexpected descriptor')
    finish_ids(uid, gid, original)
    ready({'root_fd': root_fd, 'retained_descriptors': len(held), 'dumpable': prctl(3)})
    result = {'kind': kind, 'identity': observe_identity(uid, gid), 'retained_descriptors': len(held),
              'root_mount_id': mount_id(root_fd), 'read_only_backing': bool(os.fstatvfs(root_fd).f_flag & os.ST_RDONLY)}
    require(not kind.startswith('erofs') or result['read_only_backing'], 'EROFS actor did not retain a read-only mount')
    if kind == 'private':
        try:
            unexpected = os.open('bin/task', READ, dir_fd=root_fd)
        except OSError as error:
            require(error.errno == errno.EACCES, 'strict private lazy-open failed for another reason')
            result['lazy_open_errno'] = error.errno
        else:
            os.close(unexpected)
            raise ValueError('strict private root descriptor unexpectedly granted lazy file access')
        require(hash_fd(retained_file) == expected['bin/task']['sha256'], 'preopened private file read differs')
        result['preopened_file_read'] = True
    else:
        rows = {}
        for path, wanted in sorted(expected.items()):
            flags = os.O_PATH | os.O_NOFOLLOW | os.O_CLOEXEC if wanted['type'] == 'symlink' else READ
            if wanted['type'] == 'directory':
                flags |= os.O_DIRECTORY
            descriptor = os.open(path or '.', flags, dir_fd=root_fd)
            try:
                value = os.fstat(descriptor)
                actual_kind = ('directory' if stat.S_ISDIR(value.st_mode) else
                               'file' if stat.S_ISREG(value.st_mode) else
                               'symlink' if stat.S_ISLNK(value.st_mode) else 'unsupported')
                require(value.st_uid == value.st_gid == 0 and stat.S_IMODE(value.st_mode) == int(wanted['native_mode'], 8),
                        'native projection differs: ' + path)
                require(actual_kind == wanted['type'], 'native object kind differs: ' + path)
                row = {'uid': value.st_uid, 'gid': value.st_gid, 'mode': format(stat.S_IMODE(value.st_mode), '04o'),
                       'links': value.st_nlink, 'fid': fid(descriptor),
                       'guest_policy': {key: wanted['guest_' + key] for key in ('uid', 'gid', 'mode')}}
                if wanted['type'] == 'file':
                    require(value.st_size == wanted['size'], 'file size differs: ' + path)
                    row['partial_reads'] = []
                    for sample in (() if identity_only else wanted['sample_reads']):
                        require(0 <= sample['size'] <= 65536 and sample['offset'] >= 0, 'invalid partial read request')
                        data = os.pread(descriptor, sample['size'], sample['offset'])
                        require(data.hex() == sample['hex'], 'partial read differs: ' + path)
                        row['partial_reads'].append({'offset': sample['offset'], 'requested': sample['size'], 'returned': len(data)})
                    if not identity_only and path in ('data/partial', 'bin/task'):
                        protection = mmap.PROT_READ | (mmap.PROT_EXEC if path == 'bin/task' else 0)
                        with mmap.mmap(descriptor, min(value.st_size, 65536), flags=mmap.MAP_PRIVATE, prot=protection) as mapping:
                            require(mapping[:16] == os.pread(descriptor, 16, 0), 'mapped bytes differ')
                        row['mapping'] = 'read-execute' if path == 'bin/task' else 'read-only'
                    if not identity_only and path == 'bin/task':
                        row['native_execution'] = execute(descriptor)
                elif wanted['type'] == 'symlink':
                    require(os.readlink(path, dir_fd=root_fd) == wanted['target'], 'literal symlink differs')
                    row['target'] = wanted['target']
                rows[path] = row
            finally:
                os.close(descriptor)
            reopened = os.open(path or '.', flags, dir_fd=root_fd)
            try:
                rows[path]['fid_after_reopen'] = fid(reopened)
            finally:
                os.close(reopened)
            require(descriptor_set() == baseline | held, 'lazy operation retained extra descriptors')
        successful = all(row[name]['errno'] == 0 for row in rows.values() for name in ('fid', 'fid_after_reopen'))
        if successful:
            key = lambda path: (rows[path]['fid']['type'], rows[path]['fid']['bytes'])
            actual_groups = {}
            for path, row in rows.items():
                require(key(path) == (row['fid_after_reopen']['type'], row['fid_after_reopen']['bytes']),
                        'FID changed across lazy close/reopen: ' + path)
                actual_groups.setdefault(key(path), []).append(path)
            expected_groups = [['bin/task', 'bin/task-alias']] + [[path] for path in sorted(expected)
                if path not in ('bin/task', 'bin/task-alias')]
            require(sorted(sorted(group) for group in actual_groups.values()) == sorted(expected_groups),
                    'complete FID alias partition differs')
            require(rows['bin/task']['links'] == rows['bin/task-alias']['links'] == 2 and
                    rows['bin/task-independent']['links'] == 1, 'native alias topology differs')
        result.update(objects=rows, lazy_reads=not identity_only, identity_only_fids_complete=successful,
                      per_read_full_file_hashes=0, only_retained_directory_between_operations=True)
    for operation in (lambda: os.setresuid(0, 0, 0), lambda: os.setresgid(0, 0, 0)):
        try:
            operation()
        except OSError as error:
            require(error.errno == errno.EPERM, 'root reacquisition failed for another reason')
        else:
            raise ValueError('native root was reacquired')
    for descriptor in held:
        os.close(descriptor)
    require(descriptor_set() == baseline, 'captured descriptors were not retired')
    result.update(descriptors_retired=True, native_root_reacquisition_refused=True,
                  final_identity=observe_identity(uid, gid))
    return result


def fscontext_diagnostics(context):
    # The context error queue is evidence only. Its availability must not
    # replace the errno from the mount operation that actually failed.
    result = {'attempted': context is not None, 'messages': [],
              'max_reads': 8, 'bytes_per_read': 1024, 'limit_reached': False}
    if context is None:
        result['stop'] = 'no_context'
        return result
    try:
        os.set_blocking(context, False)
        for _ in range(result['max_reads']):
            try:
                message = os.read(context, result['bytes_per_read'])
            except OSError as error:
                result.update(stop='empty' if error.errno in
                              (errno.ENODATA, errno.EAGAIN, errno.EWOULDBLOCK) else 'read_error',
                              diagnostic_errno=error.errno, diagnostic_error=str(error))
                break
            if not message:
                result['stop'] = 'eof'
                break
            result['messages'].append(message.decode('utf-8', errors='replace'))
        else:
            result.update(stop='read_limit', limit_reached=True)
    except OSError as error:
        result.update(stop='nonblocking_setup_error', diagnostic_errno=error.errno,
                      diagnostic_error=str(error))
    return result


def mount_image(image_fd, mountpoint, expected_digest):
    # This same gate serves the negative control and actual mount. The mounted
    # source is this descriptor, never a reopened pathname after hashing.
    require(hash_fd(image_fd) == expected_digest, 'selected image digest differs before mount')
    handles, context = [], None
    stage = 'fsopen-erofs'
    try:
        context = syscall(430, ctypes.c_char_p(b'erofs'), ctypes.c_uint(1))
        handles.append(context)
        stage = 'fsconfig-set-source-fd'
        syscall(431, context, 5, ctypes.c_char_p(b'source'), ctypes.c_void_p(), image_fd)
        stage = 'fsconfig-create'
        syscall(431, context, 6, ctypes.c_void_p(), ctypes.c_void_p(), 0)
        stage = 'fsmount-readonly-nosuid-nodev'
        mounted = syscall(432, context, 1, 7)  # CLOEXEC; readonly, nosuid, nodev. Executable mappings are tested.
        handles.append(mounted)
        stage = 'open-mount-target'
        target = os.open(mountpoint, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        handles.append(target)
        stage = 'move-mount'
        syscall(429, mounted, ctypes.c_char_p(b''), target, ctypes.c_char_p(b''), 0x44)
    except OSError as error:
        failure_type = Blocked if error.errno in UNSUPPORTED else OSError
        failure = failure_type(error.errno,
            'fixed FD-backed EROFS mount failed at ' + stage + ': ' + str(error))
        failure.mount_refusal = {'stage': stage, 'errno': error.errno,
                                 'errno_name': errno.errorcode.get(error.errno, 'UNKNOWN'),
                                 'operation_error': str(error),
                                 'fs_context': fscontext_diagnostics(context)}
        raise failure from error
    finally:
        for descriptor in reversed(handles):
            os.close(descriptor)


def namespace_run(root, fixture, uid, gid):
    result = {'status': 'failed', 'cases': {}, 'all_children_reaped': False, 'mount_removed': False}
    mounted, image_fd = False, None
    mountpoint = root / 'mounted-erofs'
    try:
        checked(LIBC.unshare(NEWNS), 'private mount namespace')
        checked(LIBC.mount(ctypes.c_void_p(), ctypes.c_char_p(b'/'), ctypes.c_void_p(),
                           ctypes.c_ulong(0x40000 | 16384), ctypes.c_void_p()), 'private mount propagation')
        result['namespace'] = {'pid': os.getpid(), 'mount': os.readlink('/proc/self/ns/mnt'),
                               'user': os.readlink('/proc/self/ns/user')}
        require(os.getpid() == 1, 'namespace supervisor is not PID 1')
        for name, tree in (('private', fixture['control_tree']), ('projection', fixture['projection_tree'])):
            result['cases'][name] = child(lambda name=name, tree=tree: probe(name, tree, fixture['expected'], uid, gid),
                uid, gid, lambda actor, tree=tree: sibling(uid, gid, tree, actor))
        image_fd = os.open(fixture['image_path'], READ)
        image_before = stable_fields(os.fstat(image_fd))
        mountpoint.mkdir(mode=0o700)
        wrong = ('0' if fixture['image_sha256'][0] != '0' else '1') + fixture['image_sha256'][1:]
        mounts_before_refusal = Path('/proc/self/mountinfo').read_bytes()
        try:
            mount_image(image_fd, mountpoint, wrong)
            mounted = True
        except ValueError as error:
            require(str(error) == 'selected image digest differs before mount' and
                    Path('/proc/self/mountinfo').read_bytes() == mounts_before_refusal,
                    'wrong digest did not refuse at the common mount gate without side effects')
            result['wrong_digest_refused_before_mount'] = True
        else:
            raise ValueError('wrong image digest was accepted')
        mount_image(image_fd, mountpoint, fixture['image_sha256'])
        mounted = True
        descriptor = os.open(mountpoint, DIRECTORY)
        try:
            buffer = ctypes.create_string_buffer(512)
            checked(LIBC.fstatfs(descriptor, ctypes.byref(buffer)), 'mounted filesystem observation')
            magic = ctypes.c_long.from_buffer(buffer).value
            require(magic == 0xe0f5e1e2 and os.fstatvfs(descriptor).f_flag & os.ST_RDONLY,
                    'candidate is not an actual read-only EROFS filesystem')
            info = Path('/proc/self/fdinfo/' + str(descriptor)).read_text()
            mount_id = next(line.split(':', 1)[1].strip() for line in info.splitlines() if line.startswith('mnt_id:'))
            records = [line for line in Path('/proc/self/mountinfo').read_text().splitlines() if line.split()[0] == mount_id]
            require(len(records) == 1, 'candidate mount record is ambiguous')
            result['mount'] = {'magic': magic, 'mount_id': mount_id, 'record': records[0],
                               'source': 'FSCONFIG_SET_FD', 'image_sha256': fixture['image_sha256'],
                               'image_identity': list(image_before[:2])}
            try:
                writable = os.open('bin/task', os.O_WRONLY | os.O_CLOEXEC, dir_fd=descriptor)
            except OSError as error:
                require(error.errno == errno.EROFS, 'root write refusal did not demonstrate EROFS')
                result['root_write_errno'] = error.errno
            else:
                os.close(writable)
                raise ValueError('root obtained a writable EROFS file')
        finally:
            os.close(descriptor)
        result['cases']['erofs'] = child(lambda: probe('erofs', mountpoint, fixture['expected'], uid, gid),
            uid, gid, lambda actor: sibling(uid, gid, mountpoint, actor))
        checked(LIBC.umount2(ctypes.c_char_p(os.fsencode(mountpoint)), 0), 'first EROFS unmount')
        mounted = False
        mount_image(image_fd, mountpoint, fixture['image_sha256'])
        mounted = True
        result['cases']['erofs_remount'] = child(
            lambda: probe('erofs_remount', mountpoint, fixture['expected'], uid, gid, identity_only=True), uid, gid)
        first = result['cases']['erofs']['observations']
        second = result['cases']['erofs_remount']['observations']
        if first['identity_only_fids_complete'] and second['identity_only_fids_complete']:
            require(all((first['objects'][path]['fid']['type'], first['objects'][path]['fid']['bytes']) ==
                        (second['objects'][path]['fid']['type'], second['objects'][path]['fid']['bytes'])
                        for path in fixture['expected']), 'same held image FID changed after normal remount')
            result['same_image_remount_identity'] = True
        require(stable_fields(os.fstat(image_fd)) == image_before and hash_fd(image_fd) == fixture['image_sha256'],
                'held mounted image changed')
        result['image_unchanged'] = True
        try:
            os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            result['all_children_reaped'] = True
        require(result['all_children_reaped'], 'namespace has an unexpected child')
        complete = all(result['cases'][name]['observations']['identity_only_fids_complete']
                       for name in ('projection', 'erofs', 'erofs_remount'))
        result['status'] = 'passed' if complete else 'blocked'
        if not complete:
            result['reason'] = 'identity-only FID capture unavailable; no substitute identity was used'
    except (OSError, ValueError, KeyError) as error:
        result.update(status='blocked' if isinstance(error, Blocked) else 'failed', error=type(error).__name__ + ': ' + str(error))
        if hasattr(error, 'mount_refusal'):
            result['mount_refusal'] = error.mount_refusal
    finally:
        if image_fd is not None:
            os.close(image_fd)
        if mounted:
            try:
                checked(LIBC.umount2(ctypes.c_char_p(os.fsencode(mountpoint)), 0), 'EROFS unmount')
                result['mount_removed'] = True
            except OSError as error:
                result.update(status='failed', cleanup_error=str(error))
        else:
            result['mount_removed'] = True
        try:
            os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            result['all_children_reaped'] = True
    return result


def isolated(root, fixture, uid, gid, *, operation=None, observation_seconds=95, observation_limit_seconds=900):
    require(type(observation_limit_seconds) is int and observation_limit_seconds in (900, 1140, 1380) and
            type(observation_seconds) is int and 1 <= observation_seconds <= observation_limit_seconds,
            'invalid bounded namespace observation timeout')
    original_namespace = os.open('/proc/self/ns/pid', os.O_RDONLY | os.O_CLOEXEC)
    parent_lifetime = os.pidfd_open(os.getpid())
    reader, writer = os.pipe()
    pid, descriptor, reaped, changed = None, None, False, False
    try:
        try:
            checked(LIBC.unshare(NEWPID), 'private PID namespace')
            changed = True
        except OSError as error:
            raise Blocked(error.errno, str(error)) from error
        pid = os.fork()
        if pid == 0:
            try:
                os.close(reader)
                shared.bind_parent_lifetime(0)
                if select.select([parent_lifetime], [], [], 0)[0]:
                    os._exit(125)
                os.close(parent_lifetime)
                os.close(original_namespace)
                value = (namespace_run if operation is None else operation)(root, fixture, uid, gid)
                send(writer, value)
                os.close(writer)
                os._exit(0)
            except BaseException as error:
                # An exception must not pass qualification. Preserve one bounded
                # failure record; a killed child cannot construct this record.
                try:
                    send(writer, namespace_failure_frame(error))
                except BaseException:
                    pass
                os._exit(1)
        os.close(writer)
        writer = None
        descriptor = os.pidfd_open(pid)
        require(select.select([reader], [], [], observation_seconds)[0], 'namespace observation deadline expired')
        try:
            result = shared.receive(reader, limit=262144)
        except (OSError, ValueError) as error:
            # Keep exact exit status if the child died before its JSON record.
            if select.select([descriptor], [], [], 10)[0]:
                waited, status = os.waitpid(pid, 0)
                reaped = waited == pid
                require(reaped, 'namespace supervisor not reaped after transport loss')
                raise ValueError('namespace protocol ended after child exit ' +
                                 str(os.waitstatus_to_exitcode(status)) + ': ' + str(error)) from error
            raise
        require(select.select([descriptor], [], [], 10)[0], 'namespace completion deadline expired')
        waited, status = os.waitpid(pid, 0)
        reaped = waited == pid
        require(reaped, 'namespace supervisor not reaped after its record')
        result = checked_namespace_result(result, os.waitstatus_to_exitcode(status))
        result['namespace_reaped'] = True
        return result
    finally:
        try:
            if pid is not None and pid > 0 and not reaped:
                if descriptor is None:
                    os.kill(pid, signal.SIGKILL)
                    descriptor = os.pidfd_open(pid)
                terminate(pid, descriptor)
        finally:
            if descriptor is not None:
                os.close(descriptor)
            if writer is not None:
                os.close(writer)
            os.close(reader)
            os.close(parent_lifetime)
            try:
                if changed:
                    checked(LIBC.setns(original_namespace, NEWPID), 'restore supervisor child PID namespace')
            finally:
                os.close(original_namespace)


def run(args):
    result = {'kind': 'darling-erofs-backing-native', 'status': 'blocked', 'nonce': args.nonce,
              'source_digest': args.source_digest, 'actor_uid': args.actor_uid, 'actor_gid': args.actor_gid,
              'root_fixture_removed': False, 'all_children_reaped': False, 'outer_mounts_unchanged': False,
              **controller.UNQUALIFIED}
    root, pin = None, None
    try:
        require(sys.flags.isolated and sys.dont_write_bytecode and platform.machine() == 'x86_64',
                'native comparison requires isolated Python on x86_64')
        require(shared.credentials('self')['uids'] == [0] * 4 and shared.credentials('self')['gids'] == [0] * 4,
                'native comparison requires actual root identities')
        require(0 < args.actor_uid < 2**32 - 1 and 0 < args.actor_gid < 2**32 - 1 and
                re.fullmatch('[0-9a-f]{32}', args.nonce) and re.fullmatch('[0-9a-f]{64}', args.source_digest) and
                re.fullmatch('[0-9a-f]{64}', args.payload_sha256), 'invalid fixed invocation')
        for kind in ('uid', 'gid'):
            require(Path('/proc/self/' + kind + '_map').read_text().split() == ['0', '0', '4294967295'],
                    'native identity map is not complete')
        require(os.stat('/proc/self/ns/user').st_ino == os.stat('/proc/1/ns/user').st_ino,
                'native user namespace differs from PID 1')
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        before = controller.source_files(args.checkout)
        require(hashlib.sha256(encoded(before)).hexdigest() == args.source_digest, 'source digest differs')
        payload_fd = os.open(args.payload, READ)
        try:
            require(hash_fd(payload_fd) == args.payload_sha256 and os.fstat(payload_fd).st_size <= 1024 * 1024,
                    'payload identity or size differs')
            payload = os.pread(payload_fd, os.fstat(payload_fd).st_size, 0)
            require(hashlib.sha256(payload).hexdigest() == args.payload_sha256, 'copied payload bytes differ')
        finally:
            os.close(payload_fd)
        outer = Path('/proc/self/mountinfo').read_bytes()
        dumpability_policy = Path('/proc/sys/fs/suid_dumpable').read_text()
        root = Path(tempfile.mkdtemp(prefix='darling-image-control-', dir='/root'))
        pin = os.open(root, DIRECTORY)
        fixture_module = load('erofs_authored_fixture', HERE / 'fixture.py')
        commands = []
        result['commands'] = commands
        fixture = fixture_module.prepare(root, args.checkout, payload, commands)
        initial = inventory(root)
        result.update(image_sha256=fixture['image_sha256'], image_uuid=fixture['image_uuid'],
                      generation_manifest_sha256=fixture['generation_manifest_sha256'],
                      generation_id=fixture['generation_id'], policy_digest=fixture['policy_digest'])
        result['comparison'] = isolated(root, fixture, args.actor_uid, args.actor_gid)
        after = inventory(root)
        require({name: row for name, row in after.items() if name != 'mounted-erofs'} == initial and
                set(after) - set(initial) <= {'mounted-erofs'}, 'authored fixture or image changed')
        result['outer_mounts_unchanged'] = Path('/proc/self/mountinfo').read_bytes() == outer
        require(result['outer_mounts_unchanged'], 'outer mount state changed')
        require(Path('/proc/sys/fs/suid_dumpable').read_text() == dumpability_policy,
                'native dumpability policy changed')
        require(controller.source_files(args.checkout) == before, 'bound source changed during native execution')
        result['all_children_reaped'] = (result['comparison'].get('all_children_reaped') is True and
            result['comparison'].get('namespace_reaped') is True)
        result['status'] = result['comparison']['status']
        require(result['comparison'].get('mount_removed') is True, 'candidate mount cleanup incomplete')
    except (OSError, ValueError, KeyError) as error:
        result.update(status='blocked' if root is None or isinstance(error, Blocked) else 'failed',
                      error=type(error).__name__ + ': ' + str(error))
    finally:
        if root is not None and pin is not None:
            try:
                cleanup(root, pin)
                result['root_fixture_removed'] = not root.exists()
            except (OSError, ValueError) as error:
                result.update(status='failed', cleanup_error=type(error).__name__ + ': ' + str(error))
            os.close(pin)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkout', type=Path, required=True)
    parser.add_argument('--actor-uid', type=int, required=True)
    parser.add_argument('--actor-gid', type=int, required=True)
    parser.add_argument('--nonce', required=True)
    parser.add_argument('--source-digest', required=True)
    parser.add_argument('--payload', type=Path, required=True)
    parser.add_argument('--payload-sha256', required=True)
    value = run(parser.parse_args())
    sys.stdout.buffer.write(encoded(value))
    return 0 if value['status'] == 'passed' else 2


if __name__ == '__main__':
    raise SystemExit(main())
