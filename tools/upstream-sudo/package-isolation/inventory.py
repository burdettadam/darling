#!/usr/bin/env python3
"""Fixed read-only inventory of the outer native package database.

The privileged CLI accepts no path argument and never follows symlinks. Its
output contains metadata and hashes, not package database file contents.
"""
import hashlib
import json
import os
from pathlib import Path
import signal
import stat
import sys

ROOT = Path('/var/lib/dpkg')
MAX_OBJECTS = 100000
MAX_FILE_BYTES = 64 * 1024 ** 2
MAX_TOTAL_BYTES = 512 * 1024 ** 2
MAX_DEPTH = 64
FIELDS = ('st_dev', 'st_ino', 'st_uid', 'st_gid', 'st_mode', 'st_nlink',
          'st_size', 'st_mtime_ns', 'st_ctime_ns')


def digest_record(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def inventory(root):
    """The importable primitive also supports small ordinary-user controls."""
    if not root.is_absolute() or root == Path('/') or root.resolve() != root or not root.is_dir():
        raise ValueError('The inventory root must be an existing canonical directory')
    entries, total = {}, 0

    def unchanged(observed, value):
        if any(getattr(observed, field) != value[field] for field in FIELDS):
            raise ValueError('Native database metadata changed during inspection')

    def visit(parent, name, relative, depth):
        nonlocal total
        before = os.stat(name, dir_fd=parent, follow_symlinks=False)
        if len(entries) >= MAX_OBJECTS:
            raise ValueError('Native database inventory exceeds its object bound')
        if depth > MAX_DEPTH:
            raise ValueError('Native database inventory exceeds its depth bound')
        value = {field: getattr(before, field) for field in FIELDS}
        entries[relative] = value
        if stat.S_ISDIR(before.st_mode):
            value['kind'] = 'directory'
            descriptor = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                                 dir_fd=parent)
            try:
                unchanged(os.fstat(descriptor), value)
                for child in sorted(os.listdir(descriptor)):
                    child_relative = child if relative == '.' else relative + '/' + child
                    visit(descriptor, child, child_relative, depth + 1)
                unchanged(os.fstat(descriptor), value)
            finally:
                os.close(descriptor)
        elif stat.S_ISLNK(before.st_mode):
            value.update(kind='symlink', target=os.readlink(name, dir_fd=parent))
        elif stat.S_ISREG(before.st_mode):
            if before.st_size > MAX_FILE_BYTES:
                raise ValueError('Native database file exceeds its size bound')
            total += before.st_size
            if total > MAX_TOTAL_BYTES:
                raise ValueError('Native database exceeds its aggregate size bound')
            checksum, count = hashlib.sha256(), 0
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent)
            with os.fdopen(fd, 'rb') as stream:
                unchanged(os.fstat(stream.fileno()), value)
                for block in iter(lambda: stream.read(1024 ** 2), b''):
                    count += len(block)
                    if count > before.st_size:
                        raise ValueError('Native database file grew during inspection')
                    checksum.update(block)
                if count != before.st_size:
                    raise ValueError('Native database file size changed during inspection')
                unchanged(os.fstat(stream.fileno()), value)
            value.update(kind='file', sha256=checksum.hexdigest())
        else:
            raise ValueError('Unsupported native database object')
        unchanged(os.stat(name, dir_fd=parent, follow_symlinks=False), value)

    # The fixed canonical root is opened once. All descendants use retained
    # directory descriptors and O_NOFOLLOW, including directory traversal.
    parent = os.open(root.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        visit(parent, root.name, '.', 0)
    finally:
        os.close(parent)
    return {'format': 1, 'kind': 'native-package-database-inventory', 'root': str(root),
            'object_count': len(entries), 'file_bytes': total,
            'entries_sha256': digest_record(entries), 'entries': entries}


def main():
    if len(sys.argv) != 1 or os.geteuid() != 0:
        raise SystemExit('The fixed native database inventory requires read-only sudo and no arguments')

    def expired(unused_signum, unused_frame):
        raise TimeoutError('Native database inventory exceeded its bound')

    signal.signal(signal.SIGALRM, expired)
    signal.alarm(25)
    try:
        print(json.dumps(inventory(ROOT), sort_keys=True))
    finally:
        signal.alarm(0)


if __name__ == '__main__':
    main()
