#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Stage only the checked inert catalog for the detached direct observer."""

import argparse
from contextlib import ExitStack
import fcntl
import importlib.util
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile


CHECKOUT = Path(__file__).resolve().parents[3]
AUTHOR = 'tools/upstream-sudo/pam-contracts/publish-writable-fixture.py'
NATIVE = 'tools/upstream-sudo/image-generation-native/native.py'
SPEC = 'tools/upstream-sudo/image-generation-native/spec.py'
STOPPED = 'tools/upstream-sudo/runtime-stopped.py'
PUBLISHER = 'tools/install/publish-image-generation.py'
PROGRAMS = (AUTHOR, PUBLISHER, 'tools/install/complete-image-envelope.py', 'cmake/guest-metadata-payloads.py')
SOURCES = (*PROGRAMS, NATIVE, SPEC, STOPPED, str(Path(__file__).resolve().relative_to(CHECKOUT)))
CATALOG = 'writable-catalog'
RECEIPT = 'writable-observation'
METADATA = ('writable.json', 'generation.manifest', 'payloads.manifest')
DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
READ = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
MAX_SOURCE = 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def checked_source(source):
    git = ['/usr/bin/git', '-c', 'safe.directory=' + str(CHECKOUT), '-C', str(CHECKOUT)]
    options = {'timeout': 10, 'stderr': subprocess.DEVNULL,
               'env': {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C',
                       'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_CONFIG_NOSYSTEM': '1'}}
    require(subprocess.check_output([*git, 'rev-parse', 'HEAD'], **options).strip() == source.encode('ascii'),
            'staging checkout does not match the selected source')
    programs = {}
    for name in SOURCES:
        fd = os.open(CHECKOUT / name, READ)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            require(stat.S_ISREG(info.st_mode) and info.st_size <= MAX_SOURCE,
                    'staging recipe is not a bounded regular file')
            raw = stream.read(MAX_SOURCE + 1)
            require(len(raw) == info.st_size, 'staging recipe changed while reading')
        require(raw == subprocess.check_output([*git, 'show', source + ':' + name], **options),
                'staging recipe differs from committed source')
        programs[name] = raw
    return programs


def open_scoped(stack, path, flags, *, parent=None):
    descriptor = os.open(path, flags, dir_fd=parent)
    stack.callback(os.close, descriptor)
    return descriptor


def check_directory(fd, uid, gid, mode):
    info = os.fstat(fd)
    require((info.st_uid, info.st_gid, info.st_mode) == (uid, gid, stat.S_IFDIR | mode),
            'directory ownership or protection differs from the selected scope')
    return info


def check_root_file(fd, mode, maximum):
    info = os.fstat(fd)
    require(info.st_uid == info.st_gid == 0 and info.st_nlink == 1 and
            info.st_mode == (stat.S_IFREG | mode) and 0 < info.st_size <= maximum,
            'protected input is not a bounded root-owned regular file')
    return info


def identity(info):
    return info.st_dev, info.st_ino


def check_runtime_stopped(program):
    subprocess.run([sys.executable, '-I', '-B', program, '/usr/libexec/darling', '/usr/bin/darling'],
                   check=True, timeout=15, stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def check_stopped_input(prefix, fixture, source, run, uid, gid):
    with ExitStack() as held:
        directory = open_scoped(held, prefix, DIRECTORY)
        info = os.fstat(directory)
        require((info.st_uid, info.st_gid) == (uid, gid) and not info.st_mode & 0o022,
                'native direct prefix differs from the ordinary caller scope')
        inert = open_scoped(held, fixture, DIRECTORY, parent=directory)
        check_directory(inert, uid, gid, 0o700)
        parent = open_scoped(held, '..', DIRECTORY, parent=directory)
        journal = open_scoped(held, 'account-transaction', DIRECTORY, parent=parent)
        check_directory(journal, 0, 0, 0o700)
        receipt = open_scoped(held, 'mount-observation', READ, parent=journal)
        record = check_root_file(receipt, 0o600, 512)
        raw = os.pread(receipt, record.st_size + 1, 0)
        lines = raw.decode('ascii').splitlines()
        require(len(raw) == record.st_size and len(lines) == 8 and
                raw == ('\n'.join(lines) + '\n').encode('ascii') and lines[:5] ==
                ['darling-pam-mount-observation 2', source, run, str(info.st_dev), str(info.st_ino)] and
                all(re.fullmatch(r'[0-9a-f]{64}', item) for item in lines[5:]),
                'stopped direct mount receipt differs from the requested prefix and run')
        return identity(info)


def make_projection(native, code, observer_fd, uid, gid):
    root = Path(tempfile.mkdtemp(prefix='darling-image-control-', dir='/root'))
    pin = os.open(root, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        author = load_module('staged_writable_author', code / AUTHOR)
        work = root / 'publication'
        work.mkdir(mode=0o700)
        result = author.publish_fixture(work, uid, gid)
        generation = Path(result['generation_path'])
        require(result['status'] == 'published-unselected' and result['selected'] is False and
                result['runtime_admitted'] is False and result['development_untrusted'] is False and
                result['native_root_protection_observed'] is True and
                generation.parent == work / 'generations',
                'inert catalog publication is outside the protected unselected scope')
        # Use the held observer directory, not a second lookup of its pathname.
        destination = Path('/proc/self/fd') / str(observer_fd) / CATALOG
        native.project_writable_catalog(code / PUBLISHER, generation, result, destination)
        return result
    finally:
        try:
            native.cleanup_owned(root, pin)
        finally:
            os.close(pin)


def remove_projection(observer_fd):
    try:
        fd = os.open(CATALOG, DIRECTORY, dir_fd=observer_fd)
    except FileNotFoundError:
        return
    try:
        info = os.fstat(fd)
        names = os.listdir(fd)
        require(info.st_uid == info.st_gid == 0 and stat.S_IMODE(info.st_mode) in (0o700, 0o555) and
                set(names).issubset(METADATA), 'staged projection cleanup scope changed')
        with ExitStack() as held:
            for name in names:
                child = open_scoped(held, name, READ, parent=fd)
                item = os.fstat(child)
                require(stat.S_ISREG(item.st_mode) and item.st_nlink == 1 and item.st_uid == item.st_gid == 0,
                        'staged projection cleanup member changed')
        for name in names:
            os.unlink(name, dir_fd=fd)
    finally:
        os.close(fd)
    os.rmdir(CATALOG, dir_fd=observer_fd)


def stage(args):
    require(sys.flags.isolated and sys.dont_write_bytecode, 'invoke with python3 -I -B')
    require(os.getresuid() == (0, 0, 0) and os.getresgid() == (0, 0, 0), 'staging requires native root')
    observer = args.observer_directory
    prefix = args.prefix
    require(observer.parent == Path('/tmp') and observer.resolve(strict=True) == observer and
            re.fullmatch(r'darling-pam-observer\.[A-Za-z0-9]{8}', observer.name),
            'expected the exact direct observer directory')
    require(prefix.is_absolute() and prefix.resolve(strict=True) == prefix and
            prefix.parts[-2:] == ('direct-contracts', 'prefix') and len(str(prefix)) < 4096,
            'expected the canonical direct prefix')
    require(re.fullmatch(r'[0-9a-f]{40}', args.source) and re.fullmatch(r'[0-9]{1,20}:[0-9]{1,20}', args.run) and
            re.fullmatch(r'\.darling-backing\.[A-Za-z0-9]{8}', args.fixture) and
            all(0 < value < 2**32 - 1 for value in (args.uid, args.gid)),
            'invalid source, run, fixture or ordinary actor')
    programs = checked_source(args.source)
    with tempfile.TemporaryDirectory(prefix='darling-writable-code-', dir='/root') as directory:
        code = Path(directory)
        for name in (*PROGRAMS, NATIVE, SPEC, STOPPED):
            path = code / name
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with path.open('xb') as stream:
                stream.write(programs[name])
        stage_checked(args, observer, prefix, code)


def stage_checked(args, observer, prefix, code):
    check_runtime_stopped(code / STOPPED)
    prefix_identity = check_stopped_input(prefix, args.fixture, args.source, args.run, args.uid, args.gid)
    native = load_module('direct_pam_writable_native_projection', code / NATIVE)

    with ExitStack() as held:
        observer_fd = open_scoped(held, observer, DIRECTORY)
        observed = check_directory(observer_fd, 0, 0, 0o700)
        fcntl.flock(observer_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(os.listdir(observer_fd) == ['observe'], 'observer directory has unexpected staging entries')
        executable = open_scoped(held, 'observe', READ, parent=observer_fd)
        check_root_file(executable, 0o500, 4 * 1024 * 1024)
        receipt_created = False
        try:
            result = make_projection(native, code, observer_fd, args.uid, args.gid)
            digests = result['metadata_sha256']
            projection = open_scoped(held, CATALOG, DIRECTORY, parent=observer_fd)
            native.observe_writable_projection(projection, digests)
            projected = check_directory(projection, 0, 0, 0o555)
            check_runtime_stopped(code / STOPPED)
            require(check_stopped_input(prefix, args.fixture, args.source, args.run, args.uid, args.gid) ==
                    prefix_identity and identity(observer.lstat()) == identity(observed),
                    'direct prefix or staged observer changed before the handoff receipt')
            values = ('darling-pam-writable-observation 1', args.source, args.run, args.fixture,
                      str(args.uid), str(args.gid), *(str(value) for value in prefix_identity),
                      str(projected.st_dev), str(projected.st_ino), digests['generation.manifest'],
                      digests['payloads.manifest'], digests['writable.json'], result['generation_id'],
                      result['manifest_sha256'])
            fd = os.open(RECEIPT, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                         0o600, dir_fd=observer_fd)
            receipt_created = True
            with os.fdopen(fd, 'wb') as stream:
                os.fchmod(stream.fileno(), 0o600)
                stream.write(('\n'.join(values) + '\n').encode('ascii'))
                stream.flush()
                os.fsync(stream.fileno())
            os.fsync(observer_fd)
        except BaseException:
            if receipt_created:
                os.unlink(RECEIPT, dir_fd=observer_fd)
            remove_projection(observer_fd)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observer-directory', type=Path, required=True)
    parser.add_argument('--prefix', type=Path, required=True)
    parser.add_argument('--source', required=True)
    parser.add_argument('--run', required=True)
    parser.add_argument('--fixture', required=True)
    parser.add_argument('--uid', type=int, required=True)
    parser.add_argument('--gid', type=int, required=True)
    try:
        stage(parser.parse_args())
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print('Writable catalog staging failed: ' + str(error)[:240], file=sys.stderr)
        return 1
    print('Protected writable catalog staged. Publication scratch removed.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
