#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Publish a complete, independent installation generation, without activation.

The CLI accepts only a protected native-root installation context. Ordinary
controls may call publish_development_component(), whose on-disk kind and
receipts remain explicitly untrusted. There is no CLI or environment trust
override, selector, importer, migration, or old-generation cleanup operation.
"""

import argparse
from contextlib import contextmanager, ExitStack
import ctypes
import errno
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import resource
import secrets
import stat
import sys


HERE = Path(__file__).resolve()
PRODUCER = HERE.parents[2] / 'cmake' / 'guest-metadata-payloads.py'
MAX_ENTRIES = 16384
MAX_DEPTH = 64
MAX_PATH = 4095
MAX_METADATA = 64 * 1024 * 1024
MAX_MANIFEST = 32 * 1024
MAX_FILE = 1024 * 1024 * 1024
MAX_TOTAL = 16 * MAX_FILE
MAX_STORE_NAMES = 4096
DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW
PIN = os.O_PATH | os.O_NOFOLLOW | os.O_CLOEXEC
READ = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK
HEX = re.compile(r'[0-9a-f]{64}\Z')
ID = re.compile(r'[0-9a-f]{32}\Z')
GENERATION_NAME = re.compile(r'(?:generation-|\.pending-)[0-9a-f]{32}\Z')
NATIVE_ABI = {'statx_size': 256, 'statx_mount_offset': 144, 'statmount_size': 512,
              'statmount_magic_offset': 24, 'statmount_id_offset': 40, 'statmount_attr_offset': 64,
              'mount_request_v0_size': 24, 'statmount_syscall_x86_64': 457,
              'statx_unique_mount_mask': 0x4000, 'statmount_basic_mask': 3,
              'idmap_attribute': 0x100000, 'rename_noreplace': 1}
FALSE_QUALIFICATIONS = {
    'runtime_admitted': False,
    'guest_execution_qualified': False,
    'native_backing_access_qualified': False,
    'indexed_overlay_qualified': False,
    'package_lifecycle_qualified': False,
    'migration_qualified': False,
    'power_loss_recovery_qualified': False,
}


class Unavailable(ValueError):
    """Required native conditions are unavailable; no weaker mode is selected."""


class PublicationError(ValueError):
    def __init__(self, message, receipt):
        super().__init__(message)
        self.receipt = receipt


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':')) + '\n').encode('ascii')


def unique(pairs):
    result = {}
    for name, value in pairs:
        require(name not in result, 'duplicate JSON field: ' + name)
        result[name] = value
    return result


def invalid_number(value):
    raise ValueError('unsupported JSON numeric spelling: ' + value)


def integer(value):
    require(re.fullmatch(r'0|[1-9][0-9]*', value) is not None and len(value) <= 10,
            'noncanonical or oversized JSON integer')
    return int(value)


def json_input(data):
    return json.loads(data.decode('ascii'), object_pairs_hook=unique, parse_int=integer,
                      parse_float=invalid_number, parse_constant=invalid_number)


def identity(value):
    return value.st_dev, value.st_ino


def observation(value):
    # Native fields bind observations; they never supply intended guest values.
    # Our own reads may change atime, so it is deliberately excluded.
    return (value.st_dev, value.st_ino, value.st_mode, value.st_uid, value.st_gid,
            value.st_nlink, value.st_size, value.st_mtime_ns, value.st_ctime_ns)


def kind(value):
    if stat.S_ISREG(value.st_mode):
        return 'file'
    if stat.S_ISDIR(value.st_mode):
        return 'directory'
    if stat.S_ISLNK(value.st_mode):
        return 'symlink'
    raise ValueError('unsupported installation object type')


@contextmanager
def opened(name, flags, parent=None, mode=0o600):
    descriptor = os.open(name, flags, mode, dir_fd=parent)
    try:
        yield descriptor
    finally:
        os.close(descriptor)


def bounded_names(descriptor, limit=MAX_ENTRIES):
    names = []
    with os.scandir(descriptor) as stream:
        for item in stream:
            require(len(names) < limit, 'directory entry bound exceeded')
            names.append(item.name)
    require(len(set(names)) == len(names), 'duplicate directory observation')
    return sorted(names)


def mount_id(descriptor):
    with open('/proc/self/fdinfo/' + str(descriptor), 'rb') as stream:
        data = stream.read(4097)
    require(len(data) <= 4096, 'descriptor mount observation exceeds its bound')
    matches = re.findall(rb'^mnt_id:\s*([1-9][0-9]*)\n', data, re.MULTILINE)
    require(len(matches) == 1, 'missing or duplicate descriptor mount identity')
    return int(matches[0])


def native_mount(descriptor):
    """Read the public Linux x86_64 statx/statmount ABI, without mounting.

    The fixed-size layouts and syscall number come from public Linux UAPI
    headers. Unknown architecture/API/mask support refuses native trust.
    """
    if sys.platform != 'linux' or platform.machine() != 'x86_64' or sys.byteorder != 'little':
        raise Unavailable('native protection observations require Linux x86_64')
    libc = ctypes.CDLL(None, use_errno=True)
    if not hasattr(libc, 'statx') or not hasattr(libc, 'syscall'):
        raise Unavailable('native statx/statmount interfaces are unavailable')
    inode = (ctypes.c_uint64 * (NATIVE_ABI['statx_size'] // 8))()
    libc.statx.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_uint, ctypes.c_void_p]
    libc.statx.restype = ctypes.c_int
    if libc.statx(descriptor, b'', 0x1000 | 0x100, NATIVE_ABI['statx_unique_mount_mask'], ctypes.byref(inode)) != 0:
        raise Unavailable('statx unique mount observation failed: ' + str(ctypes.get_errno()))
    unique_mount = inode[NATIVE_ABI['statx_mount_offset'] // 8]
    if not (inode[0] & NATIVE_ABI['statx_unique_mount_mask']) or not unique_mount:
        raise Unavailable('statx did not return a unique mount identity')

    class Request(ctypes.Structure):
        _fields_ = [('size', ctypes.c_uint32), ('spare', ctypes.c_uint32),
                    ('mount', ctypes.c_uint64), ('mask', ctypes.c_uint64)]
    request = Request(NATIVE_ABI['mount_request_v0_size'], 0, unique_mount, NATIVE_ABI['statmount_basic_mask'])
    result = (ctypes.c_uint64 * (NATIVE_ABI['statmount_size'] // 8))()
    libc.syscall.restype = ctypes.c_long
    status = libc.syscall(ctypes.c_long(NATIVE_ABI['statmount_syscall_x86_64']), ctypes.byref(request), ctypes.byref(result),
                          ctypes.c_size_t(ctypes.sizeof(result)), ctypes.c_uint(0))
    if status != 0:
        raise Unavailable('statmount basic observation failed: ' + str(ctypes.get_errno()))
    wanted = NATIVE_ABI['statmount_basic_mask']
    result_mount = result[NATIVE_ABI['statmount_id_offset'] // 8]
    attributes = result[NATIVE_ABI['statmount_attr_offset'] // 8]
    if result[1] & wanted != wanted or result_mount != unique_mount:
        raise Unavailable('statmount returned incomplete or mismatched observations')
    if attributes & NATIVE_ABI['idmap_attribute']:
        raise Unavailable('ID-mapped mounts cannot establish native-root ownership')
    return {'unique_mount_id': result_mount, 'filesystem_magic': result[NATIVE_ABI['statmount_magic_offset'] // 8],
            'mount_attributes': attributes}


def native_context():
    # Refuse ordinary execution before touching caller-selected source/store.
    if os.getresuid() != (0, 0, 0) or os.getresgid() != (0, 0, 0):
        raise Unavailable('the production publisher requires real/effective/saved native UID and GID zero')
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        raise Unavailable('invoke the production publisher with python3 -I -B')
    libc = ctypes.CDLL(None, use_errno=True)
    for name in ('setfsuid', 'setfsgid'):
        query = getattr(libc, name, None)
        if query is None:
            raise Unavailable('native filesystem identity observation is unavailable')
        query.argtypes = [ctypes.c_uint]
        query.restype = ctypes.c_int
        if query(ctypes.c_uint(0xffffffff)) != 0:
            raise Unavailable('native filesystem IDs differ from root')
    with opened('/proc', DIRECTORY) as proc:
        if native_mount(proc)['filesystem_magic'] != 0x9fa0:
            raise Unavailable('identity observations require actual procfs')
    maps = {}
    for name in ('uid_map', 'gid_map'):
        with open('/proc/self/' + name, 'rb') as stream:
            data = stream.read(257)
        if not re.fullmatch(rb'[ \t]*0[ \t]+0[ \t]+4294967295[ \t]*\n?', data):
            raise Unavailable('only full identity-mapped native IDs are supported')
        maps[name] = digest(data)
    if identity(os.stat('/proc/self/ns/user')) != identity(os.stat('/proc/1/ns/user')):
        raise Unavailable('a different user namespace cannot establish host-root control')
    return {'kind': 'native-root-identity-mapped', 'uid': 0, 'gid': 0,
            'identity_maps_sha256': maps, 'user_namespace': list(identity(os.stat('/proc/self/ns/user')))}


class BoundDirectory:
    """Hold every physical directory and recheck the named chain later."""
    def __init__(self, path, trusted=False, private=False):
        self.path = str(path)
        self.descriptors = []
        self.parts = []
        self.pins = []
        self.trusted = trusted
        try:
            require(os.path.isabs(self.path) and os.path.normpath(self.path) == self.path and
                    len(self.path) <= MAX_PATH and len(self.path.split('/')) <= MAX_DEPTH + 1,
                    'directory input must be a bounded canonical absolute path')
            self.parts = [] if self.path == '/' else self.path[1:].split('/')
            descriptor = os.open('/', DIRECTORY)
            self.descriptors.append(descriptor)
            for part in self.parts:
                self.descriptors.append(os.open(part, DIRECTORY, dir_fd=self.descriptors[-1]))
            self.pins = [(identity(os.fstat(fd)), mount_id(fd)) for fd in self.descriptors]
            if trusted:
                self.protect()
            if private:
                value = os.fstat(self.fd)
                require(stat.S_IMODE(value.st_mode) == 0o700 and value.st_uid == os.geteuid() and
                        value.st_gid == os.getegid(), 'source and store roots must be private 0700 and owned by the publisher')
            self.revalidate()
        except BaseException:
            self.close()
            raise

    @property
    def fd(self):
        return self.descriptors[-1]

    def protect(self):
        for index, fd in enumerate(self.descriptors):
            value = os.fstat(fd)
            component = '/' + '/'.join(self.parts[:index])
            require(value.st_uid == 0 and value.st_gid == 0 and not value.st_mode & 0o022,
                    'native-root directory hierarchy is not protected: ' + repr(component) +
                    ' (uid=%d gid=%d mode=%04o)' %
                    (value.st_uid, value.st_gid, stat.S_IMODE(value.st_mode)))
            if native_mount(fd)['filesystem_magic'] != 0xef53:
                raise Unavailable('native-root protection is scoped to non-ID-mapped ext-family filesystems')

    def revalidate(self):
        for index, fd in enumerate(self.descriptors):
            require((identity(os.fstat(fd)), mount_id(fd)) == self.pins[index], 'held directory identity changed')
            if index:
                current = os.stat(self.parts[index - 1], dir_fd=self.descriptors[index - 1], follow_symlinks=False)
                require(stat.S_ISDIR(current.st_mode) and identity(current) == self.pins[index][0],
                        'a directory input path was substituted')
        if self.trusted:
            self.protect()

    def close(self):
        while self.descriptors:
            os.close(self.descriptors.pop())

    def __enter__(self):
        return self

    def __exit__(self, *unused):
        self.close()


def protected_program(path):
    with BoundDirectory(path.parent, trusted=True) as parent:
        with opened(path.name, READ, parent.fd) as fd:
            value = os.fstat(fd)
            require(stat.S_ISREG(value.st_mode) and value.st_uid == value.st_gid == 0 and
                    not value.st_mode & 0o022 and value.st_nlink == 1,
                    'publisher code and parser must be root-controlled regular files')
            require(native_mount(fd)['filesystem_magic'] == 0xef53, 'unsupported program backing filesystem')


def producer():
    spec = importlib.util.spec_from_file_location('darling_generation_declarations', PRODUCER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@contextmanager
def parent_of(root, path):
    parts = path.split('/')
    current = os.dup(root)
    try:
        for part in parts[:-1]:
            child = os.open(part, DIRECTORY, dir_fd=current)
            os.close(current)
            current = child
        yield current, parts[-1]
    finally:
        os.close(current)


def same_named(parent, name, descriptor, before):
    require(observation(os.fstat(descriptor)) == observation(before) and
            observation(os.stat(name, dir_fd=parent, follow_symlinks=False)) == observation(before),
            'a held input or its named leaf changed')


def read_regular(parent, name, limit, expected_mount, owner):
    with opened(name, READ, parent) as fd:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_uid == owner[0] and before.st_gid == owner[1] and
                before.st_nlink == 1 and not before.st_mode & 0o022 and mount_id(fd) == expected_mount,
                'metadata must be a private-source, single-link regular file')
        require(0 <= before.st_size <= limit, 'metadata byte bound exceeded')
        blocks, count = [], 0
        while True:
            block = os.read(fd, min(65536, limit - count + 1))
            if not block:
                break
            count += len(block)
            require(count <= limit, 'metadata byte bound exceeded')
            blocks.append(block)
        require(count == before.st_size, 'metadata size changed while reading')
        same_named(parent, name, fd, before)
        return b''.join(blocks)


def guest_tuple(value):
    require(isinstance(value, dict) and set(value) == {'uid', 'gid', 'mode'} and
            all(type(value[key]) is int and 0 <= value[key] <= 4294967294 for key in ('uid', 'gid')) and
            isinstance(value['mode'], str) and re.fullmatch(r'[0-7]{4}', value['mode']),
            'an explicit canonical guest UID/GID/mode tuple is required')
    return value


def input_bundle(stage, owner, parser):
    expected_mount = mount_id(stage)
    require(bounded_names(stage, 4) == ['image.json', 'metadata', 'tree'],
            'the private completed input must contain exactly image.json, metadata and tree')
    raw = read_regular(stage, 'image.json', MAX_METADATA, expected_mount, owner)
    envelope = json_input(raw)
    fields = {'format', 'kind', 'coverage', 'installation_complete', 'staging_id', 'root',
              'components', 'declarations_sha256', 'payloads_sha256', 'regular_aliases', 'runtime_admitted'}
    require(isinstance(envelope, dict) and set(envelope) == fields and type(envelope['format']) is int and
            envelope['format'] == 1 and envelope['kind'] == 'darling-complete-image-input' and
            envelope['coverage'] == 'complete' and envelope['installation_complete'] is True and
            envelope['runtime_admitted'] is False and isinstance(envelope['staging_id'], str) and
            ID.fullmatch(envelope['staging_id']), 'invalid complete-image input envelope')
    guest_tuple(envelope['root'])
    for name in ('declarations_sha256', 'payloads_sha256'):
        require(isinstance(envelope[name], str) and HEX.fullmatch(envelope[name]), 'invalid input manifest digest')
    components = envelope['components']
    require(isinstance(components, list) and 1 <= len(components) <= parser.MAX_CATALOGS and
            all(parser.component_valid(name) for name in components) and components == sorted(set(components)),
            'an exact sorted component selection is required')
    with opened('metadata', DIRECTORY, stage) as metadata:
        value = os.fstat(metadata)
        require((value.st_uid, value.st_gid, stat.S_IMODE(value.st_mode)) == (*owner, 0o700) and
                mount_id(metadata) == expected_mount, 'metadata directory is not a private same-mount input')
        names = bounded_names(metadata, parser.MAX_CATALOGS + 3)
        expected = sorted([name + '.json' for name in components] + ['generation.manifest', 'payloads.manifest'])
        require(names == expected, 'metadata filenames differ from the explicit component selection')
        files, budget = {}, MAX_METADATA
        for name in names:
            data = read_regular(metadata, name, min(budget, MAX_MANIFEST) if name == 'generation.manifest' else budget,
                                expected_mount, owner)
            budget -= len(data)
            files[name] = data
        require(digest(files['generation.manifest']) == envelope['declarations_sha256'] and
                digest(files['payloads.manifest']) == envelope['payloads_sha256'], 'bound input manifest digest mismatch')
        catalog_set = parser.manifest_entries(files['generation.manifest'])
        require(set(catalog_set) == {name + '.json' for name in components}, 'declaration manifest component mismatch')
        entries = parser.declarations(catalog_set, metadata)
        require(bounded_names(metadata, parser.MAX_CATALOGS + 3) == names, 'metadata membership changed while parsing')
        for name, data in files.items():
            require(read_regular(metadata, name, len(data), expected_mount, owner) == data, 'metadata bytes changed while parsing')
    require(0 < len(entries) <= MAX_ENTRIES, 'complete image entry count is outside its bound')
    for path in entries:
        parts = path.split('/')
        for index in range(1, len(parts)):
            ancestor = '/'.join(parts[:index])
            require(ancestor in entries and entries[ancestor]['type'] == 'directory',
                    'complete image is missing an explicit directory ancestor: ' + ancestor)
    payload = json_input(files['payloads.manifest'])
    require(isinstance(payload, dict) and set(payload) == {'format', 'kind', 'declarations', 'files'} and
            type(payload['format']) is int and payload['format'] == 1 and payload['kind'] == 'darling-guest-payloads' and
            payload['declarations'] == envelope['declarations_sha256'] and isinstance(payload['files'], list),
            'invalid bound payload manifest')
    records, total = {}, 0
    for record in payload['files']:
        require(isinstance(record, dict) and set(record) == {'path', 'size', 'sha256'} and
                isinstance(record['path'], str) and record['path'] not in records and
                isinstance(record['size'], str) and re.fullmatch(r'0|[1-9][0-9]{0,19}', record['size']) and
                isinstance(record['sha256'], str) and HEX.fullmatch(record['sha256']), 'invalid or duplicate payload record')
        size = int(record['size'])
        require(size <= MAX_FILE, 'regular payload exceeds its byte bound')
        total += size
        require(total <= MAX_TOTAL, 'complete payload byte bound exceeded')
        records[record['path']] = record
    require(set(records) == {path for path, value in entries.items() if value['type'] == 'file'},
            'payload records do not exactly cover declared regular files')
    aliases = envelope['regular_aliases']
    require(isinstance(aliases, list) and len(aliases) <= MAX_ENTRIES, 'invalid regular alias declarations')
    used, canonical = set(), {}
    for group in aliases:
        require(isinstance(group, list) and 2 <= len(group) <= MAX_ENTRIES and
                all(isinstance(path, str) for path in group) and group == sorted(set(group)),
                'regular alias groups must contain sorted distinct physical paths')
        reference = None
        for path in group:
            require(path not in used and path in records, 'overlapping or nonregular alias member')
            used.add(path)
            current = entries[path]
            value = (current['uid'], current['gid'], current['mode'], records[path]['size'], records[path]['sha256'])
            require(reference is None or value == reference, 'conflicting metadata or bytes in a declared alias group')
            reference = value
            canonical[path] = tuple(group)
    require(aliases == sorted(aliases), 'regular alias groups must have deterministic ordering')
    return {'envelope': envelope, 'envelope_bytes': raw, 'metadata': files, 'entries': entries,
            'payloads': records, 'aliases': canonical, 'total_declared_bytes': total}


def hash_descriptor(fd, limit):
    value, size = hashlib.sha256(), 0
    while True:
        block = os.read(fd, min(1024 * 1024, limit - size + 1))
        if not block:
            break
        size += len(block)
        require(size <= limit, 'regular object exceeds its observed byte bound')
        value.update(block)
    return size, value.hexdigest()


def inventory(root, owner, expected_mount, *, contents=False, limit=None, depth_limit=None,
              path_limit=None, protected_source=False, protected_empty_directories=()):
    limit = MAX_ENTRIES if limit is None else limit
    depth_limit = MAX_DEPTH if depth_limit is None else depth_limit
    path_limit = MAX_PATH if path_limit is None else path_limit
    result, directories, total = {}, set(), [0]
    if protected_source:
        require(owner == (0, 0), 'protected installed inventory requires root-owned backing')
    empty = frozenset(protected_empty_directories)
    require(protected_source or not empty, 'protected empty-directory rules require protected source inspection')

    def protected_node(state, relative):
        # Unlike an isolated private stage, a native installed tree may be
        # traversable by ordinary accounts. Refuse mutable native children
        # before opening any data or descending through a directory.
        if protected_source and not stat.S_ISLNK(state.st_mode):
            if not state.st_mode & 0o022:
                return False
            # A root-owned sticky, explicitly authored empty leaf (e.g. a
            # temporary directory) may be copied as a private directory only.
            # Its contents must never be traversed or opened by the root
            # staging process. Any observed child aborts the whole copy.
            require(stat.S_ISDIR(state.st_mode) and relative in empty and relative and
                    stat.S_IMODE(state.st_mode) == 0o1777,
                    'native installed backing is group/other writable: ' + (relative or '.'))
            return True
        return False

    def visit(directory, prefix, depth):
        require(depth <= depth_limit and len(result) <= limit, 'image depth or entry bound exceeded')
        before = os.fstat(directory)
        require(mount_id(directory) == expected_mount and identity(before) not in directories,
                'image traversal crossed a mount or revisited a directory')
        directories.add(identity(before))
        require((before.st_uid, before.st_gid) == owner, 'image source has an unexpected native owner')
        empty_leaf = protected_node(before, prefix)
        result[prefix] = {'type': 'directory', 'native': observation(before), 'mount_id': expected_mount}
        if empty_leaf:
            require(not bounded_names(directory, 1), 'protected sticky leaf is not empty: ' + prefix)
            require(observation(os.fstat(directory)) == observation(before),
                    'protected sticky leaf changed during observation: ' + prefix)
            return
        for name in bounded_names(directory, limit + 1):
            path = prefix + '/' + name if prefix else name
            require(0 < len(path) <= path_limit and all(32 <= ord(c) <= 126 for c in path) and
                    name not in ('', '.', '..') and len(result) < limit + 1, 'image name or entry bound exceeded')
            with opened(name, PIN, directory) as pin:
                state = os.fstat(pin)
                entry_kind = kind(state)
                require(mount_id(pin) == expected_mount and (state.st_uid, state.st_gid) == owner,
                        'image entry crosses a mount or has an unexpected native owner: ' + path)
                protected_node(state, path)
                if entry_kind == 'directory':
                    with opened(name, DIRECTORY, directory) as child:
                        require(observation(os.fstat(child)) == observation(state), 'directory changed while opening')
                        visit(child, path, depth + 1)
                else:
                    row = {'type': entry_kind, 'native': observation(state), 'mount_id': expected_mount}
                    if entry_kind == 'symlink':
                        row['target'] = os.readlink('', dir_fd=pin)
                        require(len(row['target']) <= MAX_PATH, 'symlink text exceeds its bound')
                    elif contents:
                        require(0 <= state.st_size <= MAX_FILE, 'regular object exceeds its byte bound')
                        with opened(name, READ, directory) as data:
                            require(observation(os.fstat(data)) == observation(state), 'regular object changed while opening')
                            size, checksum = hash_descriptor(data, min(MAX_FILE, MAX_TOTAL - total[0]))
                            require(size == state.st_size, 'regular object size changed while hashing')
                            same_named(directory, name, data, state)
                        total[0] += size
                        row.update(size=str(size), sha256=checksum)
                    result[path] = row
                same_named(directory, name, pin, state)
        require(observation(os.fstat(directory)) == observation(before), 'directory changed during complete inventory')

    visit(root, '', 0)
    return result


def check_inventory(rows, bundle, owner, *, projection=False):
    entries = bundle['entries']
    require(set(rows) == set(entries) | {''}, 'physical namespace is not exactly covered by explicit declarations')
    groups = {}
    for path, row in rows.items():
        native = row['native']
        require(native[3:5] == owner, 'native owner differs from the selected construction context')
        if projection:
            mode = 0o700 if row['type'] == 'directory' else 0o600 if row['type'] == 'file' else 0o777
            require(stat.S_IMODE(native[2]) == mode, 'published native mode differs from the private backing projection')
        if not path:
            require(row['type'] == 'directory', 'image root is not a directory')
            continue
        declared = entries[path]
        require(row['type'] == declared['type'], 'physical type differs from explicit declaration: ' + path)
        if row['type'] == 'symlink':
            require(row['target'] == declared['target'] and native[5] == 1,
                    'symlink text or unsupported symlink alias topology differs: ' + path)
        elif row['type'] == 'file':
            require(row['size'] == bundle['payloads'][path]['size'] and row['sha256'] == bundle['payloads'][path]['sha256'],
                    'copied or source payload differs from its explicit content binding: ' + path)
            groups.setdefault(native[:2], []).append(path)
    for paths in groups.values():
        group = tuple(sorted(paths))
        for path in group:
            expected = bundle['aliases'].get(path, (path,))
            require(group == expected and rows[path]['native'][5] == len(expected),
                    'native hard-link topology differs from explicit aliases or reaches outside the input: ' + path)


class Builder:
    """Track exact newly created objects for conservative pre-publication cleanup."""
    def __init__(self, fd, owner):
        # This read-only root reference survives the outer construction scope
        # and is closed only after verification or conservative cleanup ends.
        self.fd = -1
        self.pins = {}
        try:
            self.fd = os.dup(fd)
            self.owner = owner
            self.mount = mount_id(self.fd)
            self.owned = {'': (identity(os.fstat(self.fd)), 'directory')}
            self.pins[''] = self.fd
            self.pinning_failed = False
        except BaseException:
            if self.fd >= 0:
                os.close(self.fd)
            self.pins.clear()
            raise

    def close(self):
        while self.pins:
            _, descriptor = self.pins.popitem()
            os.close(descriptor)

    def remember(self, path, descriptor):
        state = os.fstat(descriptor)
        self.owned[path] = (identity(state), kind(state))
        pin = None
        try:
            # Open a separate O_PATH reference while the creation descriptor
            # is still alive. Never retain a duplicate writable payload FD.
            with parent_of(self.fd, path) as (parent, name):
                pin = os.open(name, PIN, dir_fd=parent)
            require(identity(os.fstat(pin)) == identity(state) and kind(os.fstat(pin)) == kind(state) and
                    mount_id(pin) == mount_id(descriptor) == self.mount and
                    (state.st_uid, state.st_gid) == self.owner,
                    'new output object differs from its private construction context')
            self.pins[path] = pin
            pin = None
        except BaseException:
            self.pinning_failed = True
            raise
        finally:
            if pin is not None:
                os.close(pin)

    def copy_tree(self, source, before, bundle):
        for path, entry in sorted(bundle['entries'].items(), key=lambda item: (item[0].count('/'), item[0])):
            target = 'tree/' + path
            if entry['type'] == 'directory':
                self.directory(target)
            elif entry['type'] == 'symlink':
                self.symlink(target, entry['target'])
            elif bundle['aliases'].get(path, (path,))[0] == path:
                self.copy(source, path, before[path], bundle['payloads'][path])
        for path in sorted(bundle['aliases']):
            first = bundle['aliases'][path][0]
            if first != path:
                self.link('tree/' + first, 'tree/' + path)

    def directory(self, path):
        with parent_of(self.fd, path) as (parent, name):
            os.mkdir(name, 0o700, dir_fd=parent)
            with opened(name, DIRECTORY, parent) as fd:
                self.remember(path, fd)
                os.fchmod(fd, 0o700)

    def bytes(self, path, value):
        with parent_of(self.fd, path) as (parent, name):
            with opened(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | os.O_NOFOLLOW,
                        parent, 0o600) as fd:
                self.remember(path, fd)
                os.fchmod(fd, 0o600)
                write_all(fd, value)
                os.fsync(fd)

    def copy(self, source, path, row, record):
        target = 'tree/' + path
        with parent_of(source, path) as (source_parent, source_name):
            with opened(source_name, READ, source_parent) as src:
                before = os.fstat(src)
                require(observation(before) == row['native'] and mount_id(src) == row['mount_id'],
                        'source payload was substituted before copying')
                with parent_of(self.fd, target) as (target_parent, target_name):
                    with opened(target_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | os.O_NOFOLLOW,
                                target_parent, 0o600) as dst:
                        self.remember(target, dst)
                        os.fchmod(dst, 0o600)
                        require(identity(os.fstat(dst)) != identity(before), 'destination reused its source inode')
                        checksum, count, limit = hashlib.sha256(), 0, int(record['size'])
                        while True:
                            block = os.read(src, min(1024 * 1024, limit - count + 1))
                            if not block:
                                break
                            count += len(block)
                            require(count <= limit, 'source payload grew while copying')
                            checksum.update(block)
                            write_all(dst, block)
                        require(str(count) == record['size'] and checksum.hexdigest() == record['sha256'],
                                'source payload bytes differ from the explicit installation record')
                        same_named(source_parent, source_name, src, before)
                        os.fsync(dst)

    def link(self, source, path):
        with parent_of(self.fd, source) as (src_parent, src_name):
            with opened(src_name, PIN, src_parent) as pin:
                expected = self.owned[source]
                require((identity(os.fstat(pin)), kind(os.fstat(pin))) == expected, 'new alias source was substituted')
                with parent_of(self.fd, path) as (dst_parent, dst_name):
                    os.link(src_name, dst_name, src_dir_fd=src_parent, dst_dir_fd=dst_parent, follow_symlinks=False)
                    with opened(dst_name, PIN, dst_parent) as linked:
                        self.remember(path, linked)
                        require(self.owned[path] == expected, 'new alias did not retain its declared object')

    def symlink(self, path, target):
        with parent_of(self.fd, path) as (parent, name):
            os.symlink(target, name, dir_fd=parent)
            with opened(name, PIN, parent) as fd:
                self.remember(path, fd)
                require(os.readlink('', dir_fd=fd) == target, 'created symlink text changed')

    def verify_owned(self):
        require(not self.pinning_failed and set(self.pins) == set(self.owned),
                'created-object lifetime pins are incomplete; pending output must be retained')
        for name, pin in self.pins.items():
            value = os.fstat(pin)
            require((identity(value), kind(value)) == self.owned[name] and mount_id(pin) == self.mount and
                    fcntl.fcntl(pin, fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY,
                    'created-object lifetime pin changed or is writable')
        rows = inventory(self.fd, self.owner, self.mount, limit=MAX_ENTRIES + 136,
                         depth_limit=MAX_DEPTH + 1, path_limit=MAX_PATH + 16)
        current = {name: (tuple(row['native'][:2]), row['type']) for name, row in rows.items()}
        require(current == self.owned, 'output namespace was substituted or contains unowned objects')

    def synchronize(self):
        self.verify_owned()
        for path, (_, entry_kind) in sorted(self.owned.items(), key=lambda item: (-(item[0].count('/') + 1) if item[0] else 0, item[0])):
            if entry_kind == 'symlink':
                continue  # Its actual parent directory is synchronized below.
            if not path:
                os.fsync(self.fd)
                continue
            with parent_of(self.fd, path) as (parent, name):
                with opened(name, DIRECTORY if entry_kind == 'directory' else READ, parent) as fd:
                    require(identity(os.fstat(fd)) == self.owned[path][0], 'output changed before synchronization')
                    os.fsync(fd)

    def cleanup(self):
        self.verify_owned()  # No deletion occurs before complete ownership checks.
        for path, (_, entry_kind) in sorted(self.owned.items(), key=lambda item: (-item[0].count('/'), item[0]), reverse=False):
            if not path:
                continue
            with parent_of(self.fd, path) as (parent, name):
                current = os.stat(name, dir_fd=parent, follow_symlinks=False)
                require((identity(current), kind(current)) == self.owned[path], 'owned cleanup entry changed')
                if entry_kind == 'directory':
                    os.rmdir(name, dir_fd=parent)
                else:
                    os.unlink(name, dir_fd=parent)


def write_all(fd, value):
    data = memoryview(value)
    while data:
        count = os.write(fd, data)
        require(count > 0, 'output write made no progress')
        data = data[count:]


def rename_no_replace(parent, old, new):
    libc = ctypes.CDLL(None, use_errno=True)
    function = getattr(libc, 'renameat2', None)
    if function is None:
        raise Unavailable('native no-replace directory publication is unavailable')
    function.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    function.restype = ctypes.c_int
    if function(parent, os.fsencode(old), parent, os.fsencode(new), NATIVE_ABI['rename_noreplace']) != 0:
        code = ctypes.get_errno()
        if code in (errno.ENOSYS, errno.EOPNOTSUPP, errno.EINVAL):
            raise Unavailable('native no-replace directory publication is unsupported: ' + str(code))
        raise OSError(code, os.strerror(code), new)


def verify_copied_inputs(output, bundle, expected_mount, owner):
    require(read_regular(output, 'input.json', len(bundle['envelope_bytes']), expected_mount, owner) == bundle['envelope_bytes'],
            'copied complete-image envelope differs from its original bytes')
    with opened('metadata', DIRECTORY, output) as metadata:
        require(bounded_names(metadata, 131) == sorted(bundle['metadata']), 'copied metadata membership differs')
        for name, data in bundle['metadata'].items():
            require(read_regular(metadata, name, len(data), expected_mount, owner) == data,
                    'copied metadata bytes differ from their original binding: ' + name)


def store_inventory(store, owner):
    result = {}
    for name in bounded_names(store, MAX_STORE_NAMES):
        require(GENERATION_NAME.fullmatch(name), 'generation store contains an unknown entry; it is preserved')
        with opened(name, DIRECTORY, store) as fd:
            value = os.fstat(fd)
            require((value.st_uid, value.st_gid, stat.S_IMODE(value.st_mode)) == (*owner, 0o700) and
                    mount_id(fd) == mount_id(store), 'existing store entry is not a private same-mount directory')
            result[name] = observation(value)
    return result


def check_descriptor_capacity(rows, metadata):
    # Builder keeps one pin per name, including aliases. rows includes tree/.
    # Also pin the generation root, metadata/, input.json and generation.json.
    pins = len(rows) + len(metadata) + 4
    # The final recursive inventory holds a pin and directory FD per level,
    # including tree/, plus leaf and mount observations. Copying also needs
    # temporary source, destination and parent descriptors on shallow trees.
    depth = max(path.count('/') + 1 for path, row in rows.items() if row['type'] == 'directory')
    workspace = max(8, 2 * (depth + 1) + 3)
    soft, _ = resource.getrlimit(resource.RLIMIT_NOFILE)
    if soft == resource.RLIM_INFINITY:
        return
    # The scanner's own slot will be reused by the open pending directory.
    # Existing descriptors above a lowered soft limit do not occupy slots below it.
    with os.scandir('/proc/self/fd') as descriptors:
        occupied = sum(int(item.name) < soft for item in descriptors)
    needed = occupied + pins + workspace
    if needed > soft:
        raise Unavailable(f'insufficient descriptor capacity for publication: '
                          f'need {needed} slots including {pins} pins, soft limit {soft}')


def builder_inventory(source, owner, mount, bundle):
    # A valid tree must match every declaration plus its implicit root.
    # Reject insufficient capacity before reading all payloads. Declarations
    # only size the check, never substitute for the physical inventory.
    check_descriptor_capacity({'': {'type': 'directory'}, **bundle['entries']}, bundle['metadata'])
    before = inventory(source, owner, mount, contents=True)
    check_inventory(before, bundle, owner)
    return before


def _publish(stage_path, store_path, native):
    trusted = native['kind'] == 'native-root-identity-mapped'
    owner = os.geteuid(), os.getegid()
    receipt = {'format': 1, 'kind': 'darling-image-generation-publication', 'status': 'failed',
               'native_context': native, 'native_root_protection_observed': False,
               'development_untrusted': not trusted, 'publication_attempted': False,
               'published': False, 'selected': False, 'pending_cleanup': 'not-created', **FALSE_QUALIFICATIONS}
    pending, final, builder = None, None, None
    attempted = False
    try:
        with BoundDirectory(stage_path, trusted, private=True) as stage, BoundDirectory(store_path, trusted, private=True) as store:
            # Physical ancestry is checked in addition to textual names; bind
            # aliases cannot make the store a descendant of its input or vice versa.
            require(identity(os.fstat(stage.fd)) not in [pin[0] for pin in store.pins] and
                    identity(os.fstat(store.fd)) not in [pin[0] for pin in stage.pins],
                    'source and generation store must have independent directory ancestry')
            fcntl.flock(stage.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(store.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            parser = producer()
            bundle = input_bundle(stage.fd, owner, parser)
            old_store = store_inventory(store.fd, owner)
            with opened('tree', DIRECTORY, stage.fd) as source:
                source_state = os.fstat(source)
                require(stat.S_IMODE(source_state.st_mode) == 0o700 and (source_state.st_uid, source_state.st_gid) == owner and
                        mount_id(source) == mount_id(stage.fd), 'source tree is not a private same-mount staging tree')
                before = builder_inventory(source, owner, mount_id(source), bundle)
                receipt['native_root_protection_observed'] = trusted
                source_ids = {tuple(row['native'][:2]) for row in before.values()}
                require(identity(os.fstat(store.fd)) not in source_ids, 'store overlaps the complete input namespace')
                generation_id = secrets.token_hex(16)
                require(ID.fullmatch(generation_id), 'generation identifier is invalid')
                pending, final = '.pending-' + generation_id, 'generation-' + generation_id
                receipt.update(generation_id=generation_id, pending_name=pending, generation_name=final,
                               staging_id=bundle['envelope']['staging_id'])
                try:
                    os.mkdir(pending, 0o700, dir_fd=store.fd)
                    receipt['pending_cleanup'] = 'unverified'
                    with opened(pending, DIRECTORY, store.fd) as output:
                        os.fchmod(output, 0o700)
                        builder = Builder(output, owner)
                        builder.directory('tree')
                        builder.directory('metadata')
                        builder.bytes('input.json', bundle['envelope_bytes'])
                        for name, data in bundle['metadata'].items():
                            builder.bytes('metadata/' + name, data)
                        builder.copy_tree(source, before, bundle)
                        with opened('tree', DIRECTORY, output) as tree:
                            copied = inventory(tree, owner, builder.mount, contents=True)
                            check_inventory(copied, bundle, owner, projection=True)
                            require(not source_ids & {tuple(row['native'][:2]) for row in copied.values()},
                                    'published image shares an inode with its mutable source')
                        require(input_bundle(stage.fd, owner, parser) == bundle, 'complete installation input changed while copying')
                        require(inventory(source, owner, mount_id(source), contents=True) == before,
                                'source namespace, topology or bytes changed while copying')
                        manifest = {'format': 1, 'kind': 'darling-installed-image-generation' if trusted else 'darling-development-image-generation',
                                    'generation_id': generation_id, 'staging_id': bundle['envelope']['staging_id'],
                                    'root': bundle['envelope']['root'], 'entries': [bundle['entries'][name] for name in sorted(bundle['entries'])],
                                    'regular_aliases': bundle['envelope']['regular_aliases'],
                                    'input_sha256': digest(bundle['envelope_bytes']),
                                    'metadata_sha256': {name: digest(data) for name, data in bundle['metadata'].items()},
                                    'native_backing': {'uid': owner[0], 'gid': owner[1], 'directory_mode': '0700',
                                                       'regular_mode': '0600', 'symlink_text': 'literal', 'native_set_id': False},
                                    'native_root_protection_observed': trusted, 'development_untrusted': not trusted,
                                    'publication_protocol': 'independent-inodes-append-only-v1', **FALSE_QUALIFICATIONS}
                        manifest_bytes = encoded(manifest)
                        require(len(manifest_bytes) <= MAX_METADATA, 'finished generation manifest exceeds its bound')
                        builder.bytes('generation.json', manifest_bytes)
                        verify_copied_inputs(output, bundle, builder.mount, owner)
                        builder.synchronize()
                        stage.revalidate()
                        store.revalidate()
                        same_named(stage.fd, 'tree', source, source_state)
                        current_store = store_inventory(store.fd, owner)
                        require(set(current_store) == set(old_store) | {pending} and
                                all(current_store[name] == value for name, value in old_store.items()),
                                'another store entry changed during generation construction')
                        require(identity(os.stat(pending, dir_fd=store.fd, follow_symlinks=False)) == builder.owned[''][0],
                                'pending generation root was substituted')
                        receipt.update(manifest_sha256=digest(manifest_bytes), entries=len(bundle['entries']),
                                       declared_payload_bytes=bundle['total_declared_bytes'])
                        # After the call is attempted, even an ambiguous error
                        # retains any output. A published generation is never withdrawn.
                        attempted = receipt['publication_attempted'] = True
                        receipt['published'] = None  # Unknown if publication itself reports an ambiguous error.
                        rename_no_replace(store.fd, pending, final)
                        receipt['published'] = True
                        receipt['pending_cleanup'] = 'published-retained'
                        os.fsync(store.fd)
                        store.revalidate()
                        require(identity(os.stat(final, dir_fd=store.fd, follow_symlinks=False)) == builder.owned[''][0],
                                'published generation root differs from its retained object')
                        builder.verify_owned()
                        verify_copied_inputs(output, bundle, builder.mount, owner)
                        require(read_regular(output, 'generation.json', len(manifest_bytes), builder.mount, owner) == manifest_bytes,
                                'published generation manifest readback differs')
                        with opened('tree', DIRECTORY, output) as tree:
                            after = inventory(tree, owner, builder.mount, contents=True)
                            check_inventory(after, bundle, owner, projection=True)
                            require(after == copied, 'published image changed after final verification')
                        final_store = store_inventory(store.fd, owner)
                        require(set(final_store) == set(old_store) | {final} and
                                all(final_store[name] == value for name, value in old_store.items()),
                                'publication altered another generation or store entry')
                        receipt.update(status='published-unselected', generation_path=str(Path(store.path) / final),
                                       generation_container_identity=list(builder.owned[''][0]),
                                       image_tree_root_observation={'device': copied['']['native'][0],
                                                                    'inode': copied['']['native'][1], 'mount_id': builder.mount,
                                                                    'scope': 'live observation, never a persistent guest key'},
                                       independent_source_inodes=True)
                except BaseException:
                    if not attempted and builder is not None:
                        try:
                            store.revalidate()
                            with opened(pending, DIRECTORY, store.fd) as remaining:
                                require(identity(os.fstat(remaining)) == builder.owned[''][0] and
                                        mount_id(remaining) == builder.mount, 'pending cleanup root changed')
                                builder.cleanup()
                                os.rmdir(pending, dir_fd=store.fd)
                                os.fsync(store.fd)
                            receipt['pending_cleanup'] = 'removed-owned-pending'
                        except (OSError, ValueError) as cleanup:
                            receipt['pending_cleanup'] = 'retained-unverified'
                            receipt['cleanup_problem'] = str(cleanup)
                    elif attempted:
                        receipt['pending_cleanup'] = 'retained-after-publication-attempt'
                    raise
        return receipt
    except (OSError, ValueError, UnicodeError, RecursionError) as error:
        receipt['status'] = 'blocked' if isinstance(error, Unavailable) else 'failed'
        receipt['problem'] = str(error)
        raise PublicationError(str(error), receipt) from error
    finally:
        if builder is not None:
            builder.close()


def publish_development_component(stage, store):
    """Actual ordinary copy/publication controls, intrinsically untrusted.

    This is not callable through the production CLI and cannot produce the
    production generation kind. It does not simulate native-root protection.
    """
    uids, gids = os.getresuid(), os.getresgid()
    require(min(uids) > 0 and min(gids) > 0 and len(set(uids)) == len(set(gids)) == 1,
            'development component requires fully ordinary native IDs')
    return _publish(stage, store, {'kind': 'development-untrusted', 'uid': uids[0], 'gid': gids[0]})


def publish_native(stage, store):
    native = native_context()
    protected_program(HERE)
    protected_program(PRODUCER)
    return _publish(stage, store, native)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', type=Path, required=True)
    parser.add_argument('--store', type=Path, required=True)
    arguments = parser.parse_args()
    try:
        result = publish_native(arguments.staging, arguments.store)
    except Unavailable as error:
        print(json.dumps({'status': 'blocked', 'reason': str(error), 'published': False, **FALSE_QUALIFICATIONS}, sort_keys=True))
        return 2
    except PublicationError as error:
        print(json.dumps(error.receipt, sort_keys=True))
        return 2 if error.receipt['status'] == 'blocked' else 1
    except (OSError, ValueError) as error:
        print(json.dumps({'status': 'failed', 'reason': str(error), 'published': False, **FALSE_QUALIFICATIONS}, sort_keys=True))
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
