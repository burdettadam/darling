#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build and install selected guest resources through native libarchive pax.

The generated plan is build input, not a runtime authority format. The pax
headers carry explicit guest policy; extraction creates fresh entries with
separate native modes and never restores archive ownership, ACLs, xattrs or
flags. Installation is ordinary, serialized installation, not a transaction
or protection against concurrent changes by the build/install owner.

Only opaque libarchive handles cross ctypes. Signatures/constants follow the
public libarchive 3.x headers (BSD-licensed native dependency, not vendored):
https://github.com/libarchive/libarchive/blob/v3.7.4/libarchive/archive.h
https://github.com/libarchive/libarchive/blob/v3.7.4/libarchive/archive_entry.h
"""

import argparse
from contextlib import contextmanager
import ctypes as ct
import ctypes.util
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile


sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location(
    'guest_metadata_payloads', Path(__file__).with_name('guest-metadata-payloads.py'))
policy = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(policy)
require = policy.require
BLOCK = 1024 * 1024
MAX_ARCHIVE_BYTES = policy.MAX_TOTAL_BYTES + policy.MAX_ENTRIES * 32768
KINDS = {'file': stat.S_IFREG, 'directory': stat.S_IFDIR, 'symlink': stat.S_IFLNK}
# Native mode is applied exactly, but privileged bits are forbidden by the plan.
# Do not enable OWNER, TIME, ACL, FFLAGS, XATTR, MAC_METADATA, or UNLINK.
EXTRACT_FLAGS = 0x0002 | 0x0100 | 0x0200 | 0x10000 | 0x40000


class Libarchive:
    def __init__(self):
        require(sys.platform.startswith('linux') and ct.sizeof(ct.c_void_p) == 8,
                'guest archive installation requires a native 64-bit Linux host')
        library = ctypes.util.find_library('archive')
        require(library, 'native libarchive is unavailable; install the host libarchive runtime')
        self.lib = ct.CDLL(library)
        pointer, integer, string = ct.c_void_p, ct.c_int, ct.c_char_p
        bindings = {
            'version_string': (string, []),
            'error_string': (string, [pointer]),
            'read_new': (pointer, []),
            'read_support_format_tar': (integer, [pointer]),
            'read_support_filter_none': (integer, [pointer]),
            'read_set_format_option': (integer, [pointer, string, string, string]),
            'read_open_fd': (integer, [pointer, integer, ct.c_size_t]),
            'read_next_header': (integer, [pointer, ct.POINTER(pointer)]),
            'read_data': (ct.c_ssize_t, [pointer, pointer, ct.c_size_t]),
            'read_close': (integer, [pointer]),
            'read_free': (integer, [pointer]),
            'filter_code': (integer, [pointer, integer]),
            'format': (integer, [pointer]),
            'write_new': (pointer, []),
            'write_set_format_pax': (integer, [pointer]),
            'write_set_bytes_per_block': (integer, [pointer, integer]),
            'write_open_fd': (integer, [pointer, integer]),
            'write_disk_new': (pointer, []),
            'write_disk_set_options': (integer, [pointer, integer]),
            'write_header': (integer, [pointer, pointer]),
            'write_data': (ct.c_ssize_t, [pointer, pointer, ct.c_size_t]),
            'write_finish_entry': (integer, [pointer]),
            'write_close': (integer, [pointer]),
            'write_free': (integer, [pointer]),
            'entry_new': (pointer, []),
            'entry_free': (None, [pointer]),
            'entry_copy_pathname': (None, [pointer, string]),
            'entry_copy_symlink': (None, [pointer, string]),
            'entry_set_filetype': (None, [pointer, ct.c_uint]),
            'entry_set_perm': (None, [pointer, ct.c_uint]),
            'entry_set_uid': (None, [pointer, ct.c_int64]),
            'entry_set_gid': (None, [pointer, ct.c_int64]),
            'entry_set_size': (None, [pointer, ct.c_int64]),
            'entry_set_mtime': (None, [pointer, ct.c_long, ct.c_long]),
            'entry_pathname': (string, [pointer]),
            'entry_symlink': (string, [pointer]),
            'entry_hardlink': (string, [pointer]),
            'entry_uname': (string, [pointer]),
            'entry_gname': (string, [pointer]),
            'entry_filetype': (ct.c_uint, [pointer]),
            'entry_perm': (ct.c_uint, [pointer]),
            'entry_uid': (ct.c_int64, [pointer]),
            'entry_gid': (ct.c_int64, [pointer]),
            'entry_size': (ct.c_int64, [pointer]),
            'entry_acl_types': (integer, [pointer]),
            'entry_xattr_count': (integer, [pointer]),
            'entry_sparse_count': (integer, [pointer]),
            'entry_fflags': (None, [pointer, ct.POINTER(ct.c_ulong), ct.POINTER(ct.c_ulong)]),
        }
        for name, (result, arguments) in bindings.items():
            function = getattr(self.lib, 'archive_' + name)
            function.restype, function.argtypes = result, arguments
            setattr(self, name, function)

    def ok(self, result, handle, operation):
        # Warnings are failures too: silently degraded metadata is not accepted.
        if result != 0:
            detail = self.error_string(handle)
            raise ValueError(operation + ': ' + (detail.decode('utf-8', 'replace') if detail else str(result)))

    @contextmanager
    def handle(self, kind):
        handle = getattr(self, kind + '_new')()
        require(handle, 'libarchive allocation failed')
        try:
            yield handle
        finally:
            getattr(self, ('read' if kind == 'read' else 'write') + '_free')(handle)

    @contextmanager
    def entry(self, record, size=0, native=False):
        entry = self.entry_new()
        require(entry, 'libarchive entry allocation failed')
        try:
            self.entry_copy_pathname(entry, record['path'].encode('ascii'))
            self.entry_set_filetype(entry, KINDS[record['type']])
            self.entry_set_perm(entry, int(record['native_mode' if native else 'mode'], 8))
            self.entry_set_uid(entry, os.geteuid() if native else record['uid'])
            self.entry_set_gid(entry, os.getegid() if native else record['gid'])
            self.entry_set_size(entry, size)
            self.entry_set_mtime(entry, 0, 0)
            if record['type'] == 'symlink':
                self.entry_copy_symlink(entry, record['target'].encode('ascii'))
            yield entry
        finally:
            self.entry_free(entry)


def load_plan(filename):
    data = policy.read_regular(None, filename, policy.MAX_METADATA_BYTES)
    plan = json.loads(data.decode('ascii'), object_pairs_hook=policy.unique_pairs,
                      parse_int=policy.unsigned_integer)
    require(isinstance(plan, dict) and set(plan) == {'format', 'component', 'entries'} and
            type(plan['format']) is int and plan['format'] == 1 and
            policy.component_valid(plan['component']) and isinstance(plan['entries'], list),
            'invalid guest archive plan')
    require(0 < len(plan['entries']) <= policy.MAX_ENTRIES, 'invalid guest archive entry count')
    entries = {}
    for entry in plan['entries']:
        require(isinstance(entry, dict), 'archive entry must be an object')
        kind = entry.get('type')
        fields = {'path', 'type', 'uid', 'gid', 'mode', 'native_mode'}
        fields |= {'source'} if kind == 'file' else {'target'} if kind == 'symlink' else set()
        require(kind in KINDS and set(entry) == fields, 'invalid guest archive entry fields')
        path = entry['path']
        require(policy.path_valid(path) and path not in entries, 'invalid or duplicate archive path')
        require(all(type(entry[key]) is int and 0 <= entry[key] <= 4294967294
                    for key in ('uid', 'gid')), 'invalid explicit guest identity')
        require(all(isinstance(entry[key], str) and re.fullmatch('[0-7]{4}', entry[key])
                    for key in ('mode', 'native_mode')), 'invalid explicit archive mode')
        require(int(entry['native_mode'], 8) <= 0o777, 'native mode cannot contain privileged bits')
        if kind == 'file':
            source = entry['source']
            require(isinstance(source, str) and source.startswith('/') and
                    0 < len(source) <= 16384 and all(32 <= ord(char) <= 126 for char in source),
                    'file source must be an absolute printable path')
        elif kind == 'symlink':
            target = entry['target']
            require(isinstance(target, str) and 0 < len(target) <= 4095 and
                    all(32 <= ord(char) <= 126 for char in target), 'invalid literal symlink target')
            require(entry['native_mode'] == '0777', 'native symlinks require mode 0777')
        entries[path] = entry
    for path in entries:
        parts = path.split('/')
        for index in range(1, len(parts)):
            ancestor = entries.get('/'.join(parts[:index]))
            require(ancestor is None or ancestor['type'] == 'directory',
                    'archive path traverses a declared non-directory')
    return entries


def regular_status(descriptor, limit, label):
    value = os.fstat(descriptor)
    require(stat.S_ISREG(value.st_mode), label + ' is not a regular file')
    require(0 <= value.st_size <= limit, label + ' exceeds its byte bound')
    return value


def unchanged(descriptor, before, label):
    require(policy.observation(before) == policy.observation(os.fstat(descriptor)),
            label + ' changed while reading')


def digest_file(descriptor):
    os.lseek(descriptor, 0, os.SEEK_SET)
    before = regular_status(descriptor, MAX_ARCHIVE_BYTES, 'archive')
    digest = hashlib.sha256()
    count = 0
    while True:
        block = os.read(descriptor, BLOCK)
        if not block:
            break
        count += len(block)
        require(count <= MAX_ARCHIVE_BYTES, 'archive exceeds its byte bound')
        digest.update(block)
    require(count == before.st_size, 'archive changed size while hashing')
    unchanged(descriptor, before, 'archive')
    return digest.hexdigest()


def publish_text(filename, content):
    descriptor, temporary = tempfile.mkstemp(prefix='.guest-archive-', dir=os.path.dirname(filename))
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8', newline='\n') as output:
            output.write(content)
        os.replace(temporary, filename)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def write_bytes(library, writer, block):
    # Python owns the buffer for this synchronous call. No callback or pointer
    # is retained by the adapter; libarchive consumes the bytes before return.
    count = library.write_data(writer, block, len(block))
    require(count == len(block), 'libarchive did not write the complete payload block')


def build(library, entries, filename):
    descriptor, temporary = tempfile.mkstemp(prefix='.guest-archive-', dir=os.path.dirname(filename))
    try:
        total = 0
        with library.handle('write') as writer:
            library.ok(library.write_set_format_pax(writer), writer, 'select pax format')
            library.ok(library.write_set_bytes_per_block(writer, 512), writer, 'select archive blocking')
            library.ok(library.write_open_fd(writer, descriptor), writer, 'open archive output')
            for record in sorted(entries.values(), key=lambda entry: entry['path']):
                if record['type'] == 'file':
                    leaf = os.path.basename(record['source'])
                    with physical_directory(os.path.dirname(record['source'])) as parent, \
                            policy.opened(leaf, policy.READ_FLAGS, parent=parent) as source:
                        before = regular_status(source, min(policy.MAX_FILE_BYTES, policy.MAX_TOTAL_BYTES - total),
                                                record['source'])
                        with library.entry(record, before.st_size) as entry:
                            library.ok(library.write_header(writer, entry), writer, 'write file header')
                            count = 0
                            while True:
                                block = os.read(source, BLOCK)
                                if not block:
                                    break
                                count += len(block)
                                require(count <= before.st_size, 'source grew while archiving')
                                write_bytes(library, writer, block)
                            require(count == before.st_size, 'source changed size while archiving')
                        unchanged(source, before, record['source'])
                        require(policy.observation(before) == policy.observation(os.stat(leaf, dir_fd=parent, follow_symlinks=False)),
                                'source name changed while archiving')
                        total += count
                else:
                    with library.entry(record) as entry:
                        library.ok(library.write_header(writer, entry), writer, 'write metadata header')
                library.ok(library.write_finish_entry(writer), writer, 'finish archive entry')
            library.ok(library.write_close(writer), writer, 'close pax archive')
        digest = digest_file(descriptor)
        os.close(descriptor)
        descriptor = None
        os.replace(temporary, filename)
        publish_text(filename + '.sha256', digest + '\n')
    finally:
        if descriptor is not None:
            os.close(descriptor)
        if os.path.exists(temporary):
            os.unlink(temporary)


def inspect_header(library, header, entries, seen):
    encoded = library.entry_pathname(header)
    require(encoded is not None, 'archive header has no pathname')
    path = encoded.decode('ascii')
    kind = library.entry_filetype(header)
    if kind == stat.S_IFDIR and path.endswith('/'):
        path = path[:-1]  # Standard tar directory spelling; all other bytes stay literal.
    require(policy.path_valid(path) and path in entries and path not in seen,
            'unknown, duplicate or unsafe archive path: ' + path)
    record = entries[path]
    require(kind == KINDS[record['type']] and library.entry_hardlink(header) is None,
            'archive entry kind mismatch: ' + path)
    require(library.entry_uid(header) == record['uid'] and library.entry_gid(header) == record['gid'] and
            library.entry_perm(header) == int(record['mode'], 8), 'archive guest policy mismatch: ' + path)
    require(not library.entry_uname(header) and not library.entry_gname(header),
            'archive must use explicit numeric identities')
    target = library.entry_symlink(header)
    require(target == (record['target'].encode('ascii') if record['type'] == 'symlink' else None),
            'archive literal symlink target mismatch: ' + path)
    flags_set, flags_clear = ct.c_ulong(), ct.c_ulong()
    library.entry_fflags(header, ct.byref(flags_set), ct.byref(flags_clear))
    require(not (library.entry_acl_types(header) or library.entry_xattr_count(header) or
                 library.entry_sparse_count(header) or flags_set.value or flags_clear.value),
            'archive contains unsupported extended metadata')
    size = library.entry_size(header)
    require(0 <= size <= policy.MAX_FILE_BYTES and (record['type'] == 'file' or size == 0),
            'invalid archive payload size')
    seen.add(path)
    return record, size


def consume(library, descriptor, entries, writer=None):
    os.lseek(descriptor, 0, os.SEEK_SET)
    seen, total = set(), 0
    buffer = ct.create_string_buffer(BLOCK)
    with library.handle('read') as reader:
        library.ok(library.read_support_format_tar(reader), reader, 'enable tar reader')
        library.ok(library.read_support_filter_none(reader), reader, 'enable uncompressed archive')
        library.ok(library.read_set_format_option(reader, b'tar', b'read_concatenated_archives', b'1'),
                   reader, 'inspect complete archive stream')
        library.ok(library.read_set_format_option(reader, b'tar', b'mac-ext', None), reader, 'disable Mac metadata')
        library.ok(library.read_open_fd(reader, descriptor, BLOCK), reader, 'open pax archive')
        while True:
            header = ct.c_void_p()
            result = library.read_next_header(reader, ct.byref(header))
            if result == 1:  # ARCHIVE_EOF
                break
            library.ok(result, reader, 'read archive header')
            require(library.filter_code(reader, 0) == 0 and
                    library.format(reader) in (0x30001, 0x30002, 0x30003),
                    'archive must be uncompressed pax/ustar')
            record, size = inspect_header(library, header, entries, seen)
            total += size
            require(total <= policy.MAX_TOTAL_BYTES, 'archive exceeds its payload byte bound')
            if writer is not None:
                # A fresh entry drops every archive attribute except the
                # selected path/type/link/size; native permissions are separate.
                with library.entry(record, size, native=True) as native:
                    library.ok(library.write_header(writer, native), writer, 'install native entry')
            count = 0
            while True:
                amount = library.read_data(reader, buffer, BLOCK)
                require(amount >= 0, 'libarchive could not read archive payload')
                if amount == 0:
                    break
                count += amount
                require(count <= size, 'archive payload exceeds its declared size')
                if writer is not None:
                    written = library.write_data(writer, buffer, amount)
                    require(written == amount, 'libarchive did not install the complete payload block')
            require(count == size, 'archive payload is truncated')
            if writer is not None:
                library.ok(library.write_finish_entry(writer), writer, 'finish native entry')
        require(seen == set(entries), 'archive is missing selected entries')
        library.ok(library.read_close(reader), reader, 'close archive reader')


@contextmanager
def physical_directory(path, create=False):
    require(os.path.isabs(path) and '\n' not in path and '\r' not in path,
            'physical directory must be absolute without line breaks')
    current = os.open('/', policy.PATH_FLAGS)
    try:
        for part in path.split('/')[1:]:
            if not part:
                continue
            require(part not in ('.', '..'), 'physical directory path must be canonical')
            try:
                next_descriptor = os.open(part, policy.PATH_FLAGS, dir_fd=current)
            except FileNotFoundError:
                if not create:
                    raise
                os.mkdir(part, 0o755, dir_fd=current)
                next_descriptor = os.open(part, policy.PATH_FLAGS, dir_fd=current)
            os.close(current)
            current = next_descriptor
        yield current
    finally:
        os.close(current)


def check_destination(lower, entries):
    for path, record in entries.items():
        current = os.dup(lower)
        try:
            parts = path.split('/')
            for index, part in enumerate(parts):
                try:
                    value = os.stat(part, dir_fd=current, follow_symlinks=False)
                except FileNotFoundError:
                    break
                if index == len(parts) - 1:
                    require(stat.S_IFMT(value.st_mode) == KINDS[record['type']],
                            'existing destination kind mismatch: ' + path)
                else:
                    require(stat.S_ISDIR(value.st_mode), 'unsafe destination ancestor: ' + path)
                    next_descriptor = os.open(part, policy.PATH_FLAGS, dir_fd=current)
                    os.close(current)
                    current = next_descriptor
        finally:
            os.close(current)


def install(library, entries, filename, destination, manifest):
    if manifest is not None and os.path.lexists(manifest):
        require(stat.S_ISREG(os.lstat(manifest).st_mode), 'previous install manifest is not a regular file')
        os.unlink(manifest)
    expected = policy.read_regular(None, filename + '.sha256', 65).decode('ascii')
    require(re.fullmatch('[0-9a-f]{64}\n', expected), 'invalid archive digest sidecar')
    with policy.opened(filename, policy.READ_FLAGS) as descriptor:
        before = regular_status(descriptor, MAX_ARCHIVE_BYTES, 'archive')
        require(digest_file(descriptor) + '\n' == expected, 'archive digest mismatch')
        consume(library, descriptor, entries)  # Complete validation precedes destination changes.
        unchanged(descriptor, before, 'archive')
        with physical_directory(destination, create=True) as lower, policy.opened('.', policy.PATH_FLAGS) as previous:
            check_destination(lower, entries)
            original_umask = os.umask(0o022)
            try:
                os.fchdir(lower)
                with library.handle('write_disk') as writer:
                    library.ok(library.write_disk_set_options(writer, EXTRACT_FLAGS), writer, 'set native extraction policy')
                    consume(library, descriptor, entries, writer)
                    library.ok(library.write_close(writer), writer, 'finish native directory permissions')
            finally:
                os.fchdir(previous)
                os.umask(original_umask)
        unchanged(descriptor, before, 'archive')
    if manifest is not None:
        paths = [os.path.join(destination, path) for path in sorted(entries)
                 if entries[path]['type'] != 'directory']
        publish_text(manifest, ''.join(path + '\n' for path in paths))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('check')
    for operation in ('build', 'install'):
        command = commands.add_parser(operation)
        command.add_argument('--plan', required=True)
        command.add_argument('--archive', required=True)
        if operation == 'install':
            command.add_argument('--destination', required=True)
            command.add_argument('--manifest')
    arguments = parser.parse_args()
    try:
        library = Libarchive()
        if arguments.command == 'check':
            print(library.version_string().decode('ascii'))
            return 0
        entries = load_plan(arguments.plan)
        archive = os.path.abspath(arguments.archive)
        if arguments.command == 'build':
            build(library, entries, archive)
        else:
            install(library, entries, archive, arguments.destination,
                    os.path.abspath(arguments.manifest) if arguments.manifest else None)
        print(arguments.command + ': ' + str(len(entries)) + ' explicit guest archive entries')
        return 0
    except (OSError, ValueError, AttributeError) as error:
        print('guest-install-archive: ' + str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
