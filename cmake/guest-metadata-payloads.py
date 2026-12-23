#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Record installed regular-file bytes for the explicit declaration set.

This is an ordinary installer, not runtime admission. Installation must be
serialized by its owner. Observations and the final rename do not make the
installed tree immutable or establish a persistent prefix generation.
"""

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
import re
import secrets
import stat
import sys


MAX_CATALOGS = 128
MAX_ENTRIES = 16384
MAX_METADATA_BYTES = 64 * 1024 * 1024
MAX_GENERATION_BYTES = 32 * 1024
MAX_FILE_BYTES = 1024 * 1024 * 1024
MAX_TOTAL_BYTES = 16 * MAX_FILE_BYTES
PAYLOAD_NAME = 'payloads.manifest'
GENERATION_NAME = 'generation.manifest'
HEX = re.compile(r'[0-9a-f]{64}\Z')
COMPONENT = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.+-]{0,63}\Z')
READ_FLAGS = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK
PATH_FLAGS = os.O_PATH | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW


def require(condition, message):
    if not condition:
        raise ValueError(message)


def observation(value):
    # Reading may alter atime. None of these comparisons promises an atomic
    # filesystem snapshot; the digest identifies the bytes actually read.
    return (value.st_dev, value.st_ino, value.st_mode, value.st_uid,
            value.st_gid, value.st_size, value.st_mtime_ns, value.st_ctime_ns)


@contextmanager
def opened(path, flags, *, parent=None, mode=0o600):
    descriptor = os.open(path, flags, mode, dir_fd=parent)
    try:
        yield descriptor
    finally:
        os.close(descriptor)


def read_regular(parent, name, limit):
    with opened(name, READ_FLAGS, parent=parent) as descriptor:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode), name + ' is not a regular file')
        require(0 <= before.st_size <= limit, name + ' exceeds its byte bound')
        pieces = []
        count = 0
        while True:
            piece = os.read(descriptor, min(65536, limit - count + 1))
            if not piece:
                break
            count += len(piece)
            require(count <= limit, name + ' exceeds its byte bound')
            pieces.append(piece)
        require(observation(before) == observation(os.fstat(descriptor)) and
                count == before.st_size, name + ' changed while reading')
        return b''.join(pieces)


def unique_pairs(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, 'duplicate JSON field: ' + key)
        value[key] = item
    return value


def unsigned_integer(value):
    require(re.fullmatch(r'0|[1-9][0-9]*', value), 'noncanonical unsigned JSON integer')
    require(len(value) <= 10, 'JSON integer exceeds the declaration bound')
    return int(value)


def component_valid(value):
    if not isinstance(value, str) or not COMPONENT.fullmatch(value):
        return False
    upper = value.upper()
    return upper not in {'0', 'OFF', 'NO', 'FALSE', 'N', 'IGNORE', 'NOTFOUND'} and not value.endswith('-NOTFOUND')


def path_valid(value):
    return (isinstance(value, str) and 0 < len(value) <= 4095 and
            all(32 <= ord(character) <= 126 for character in value) and
            0 < len(value.split('/')) <= 64 and
            all(part not in ('', '.', '..') for part in value.split('/')))


def manifest_entries(data):
    require(len(data) <= MAX_GENERATION_BYTES, 'generation manifest exceeds its byte bound')
    text = data.decode('ascii')
    lines = text.splitlines(keepends=True)
    require(lines and lines[0] == 'darling-guest-metadata-generation 1\n',
            'unsupported generation manifest header')
    require(1 < len(lines) <= MAX_CATALOGS + 1, 'invalid catalog count')
    result = {}
    for line in lines[1:]:
        require(line.endswith('\n') and len(line) > 70, 'invalid generation manifest record')
        digest, separator, filename = line[:-1].partition(' ')
        require(separator == ' ' and HEX.fullmatch(digest) and filename.endswith('.json') and
                component_valid(filename[:-5]), 'invalid generation manifest record')
        require(filename not in result, 'duplicate generation manifest filename')
        result[filename] = digest
    require(list(result) == sorted(result), 'generation manifest filenames are not sorted')
    return result


def verified_catalogs(catalogs, parent):
    budget = MAX_METADATA_BYTES
    for filename, expected in catalogs.items():
        data = read_regular(parent, filename, budget)
        budget -= len(data)
        require(hashlib.sha256(data).hexdigest() == expected, filename + ' digest mismatch')
        yield filename, data


def declarations(catalogs, parent):
    return parse_declarations(verified_catalogs(catalogs, parent))


def parse_declarations(contents):
    """Parse bounded catalog bytes from the installer or a native package stream."""
    entries = {}
    for filename, data in contents:
        catalog = json.loads(data.decode('ascii'), object_pairs_hook=unique_pairs, parse_int=unsigned_integer)
        require(isinstance(catalog, dict) and set(catalog) == {
            'format', 'kind', 'component', 'coverage', 'runtime_admitted', 'entries'},
            'invalid declaration catalog fields')
        require(type(catalog['format']) is int and catalog['format'] == 1 and
                catalog['kind'] == 'darling-guest-metadata-declarations' and
                catalog['component'] == filename[:-5] and catalog['coverage'] == 'partial' and
                catalog['runtime_admitted'] is False and isinstance(catalog['entries'], list),
                'invalid declaration catalog header')
        for entry in catalog['entries']:
            require(isinstance(entry, dict), 'declaration is not an object')
            kind = entry.get('type')
            fields = {'path', 'type', 'uid', 'gid', 'mode'}
            if kind == 'symlink':
                fields.add('target')
            require(set(entry) == fields and kind in ('file', 'directory', 'symlink'),
                    'invalid declaration fields')
            path = entry['path']
            require(path_valid(path), 'invalid physical declaration path')
            require(path not in entries and len(entries) < MAX_ENTRIES, 'duplicate or too many declarations')
            require(all(type(entry[key]) is int and 0 <= entry[key] <= 4294967294
                        for key in ('uid', 'gid')), 'invalid explicit guest identity')
            require(isinstance(entry['mode'], str) and re.fullmatch('[0-7]{4}', entry['mode']),
                    'invalid explicit guest mode')
            if kind == 'symlink':
                target = entry['target']
                require(isinstance(target, str) and 0 < len(target) <= 4095 and
                        all(32 <= ord(character) <= 126 for character in target),
                        'invalid literal symlink target')
            entries[path] = entry
    for path in entries:
        parts = path.split('/')
        for index in range(1, len(parts)):
            ancestor = entries.get('/'.join(parts[:index]))
            require(ancestor is None or ancestor['type'] == 'directory',
                    'declaration traverses a declared non-directory')
    return entries


@contextmanager
def physical_parent(lower, path, *, check_directory=None):
    # Resolve physical installation names, never guest aliases. Each next
    # directory is opened relative to the previous held directory. Native
    # permissions remain in force; no ownership/mode value is inferred here.
    current = os.dup(lower)
    try:
        parts = path.split('/')
        for part in parts[:-1]:
            next_descriptor = os.open(part, PATH_FLAGS, dir_fd=current)
            os.close(current)
            current = next_descriptor
            if check_directory is not None:
                check_directory(current)
        yield current, parts[-1]
    finally:
        os.close(current)


def payload_record(lower, path, remaining):
    with physical_parent(lower, path) as (parent, leaf):
        with opened(leaf, READ_FLAGS, parent=parent) as descriptor:
            before = os.fstat(descriptor)
            require(stat.S_ISREG(before.st_mode), path + ' is not a regular installed payload')
            limit = min(MAX_FILE_BYTES, remaining)
            require(0 <= before.st_size <= limit, path + ' exceeds the installed payload byte bound')
            digest = hashlib.sha256()
            size = 0
            while True:
                block = os.read(descriptor, min(1024 * 1024, limit - size + 1))
                if not block:
                    break
                size += len(block)
                require(size <= limit, path + ' exceeds the installed payload byte bound')
                digest.update(block)
            require(observation(before) == observation(os.fstat(descriptor)) and size == before.st_size,
                    path + ' changed while hashing')
            # Check the selected physical leaf still identifies the observed
            # file. This is a bounded change check, not a tree transaction.
            require(observation(before) == observation(os.stat(leaf, dir_fd=parent, follow_symlinks=False)),
                    path + ' changed its installed name while hashing')
            return {'path': path, 'size': str(size), 'sha256': digest.hexdigest()}


def catalog_names(parent):
    names = os.listdir(parent)
    require(len(names) <= MAX_CATALOGS + 2, 'too many catalog directory entries')
    return set(names)


def invalidate(parent, filename=PAYLOAD_NAME):
    require(filename in (PAYLOAD_NAME, GENERATION_NAME), 'invalid completion record name')
    try:
        previous = os.stat(filename, dir_fd=parent, follow_symlinks=False)
    except FileNotFoundError:
        return
    require(stat.S_ISREG(previous.st_mode), 'previous ' + filename + ' is not a regular file')
    os.unlink(filename, dir_fd=parent)


def publish(parent, data, filename=PAYLOAD_NAME):
    require(filename in (PAYLOAD_NAME, GENERATION_NAME), 'invalid completion record name')
    limit = MAX_METADATA_BYTES if filename == PAYLOAD_NAME else MAX_GENERATION_BYTES
    require(len(data) <= limit, 'completion record exceeds its byte bound')
    # Keep partial bytes under a new private name. The ordinary reader rejects
    # unknown names during publication; an interrupted installation is not an
    # accepted catalog set. No fsync/power-loss transaction is claimed.
    name = ('.payloads-' if filename == PAYLOAD_NAME else '.generation-') + secrets.token_hex(16)
    descriptor = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC | os.O_NOFOLLOW,
                         0o600, dir_fd=parent)
    pending = True
    try:
        view = memoryview(data)
        while view:
            written = os.write(descriptor, view)
            require(written > 0, 'payload manifest write made no progress')
            view = view[written:]
        os.fchmod(descriptor, 0o644)
        os.replace(name, filename, src_dir_fd=parent, dst_dir_fd=parent)
        pending = False
        require(read_regular(parent, filename, limit) == data,
                'published completion record readback mismatch')
        published = os.fstat(descriptor)
        return published.st_dev, published.st_ino
    except BaseException:
        if not pending:
            # Withdraw our own failed publication, without deleting a different
            # publisher's replacement. Concurrent installers remain unsupported.
            try:
                current = os.stat(filename, dir_fd=parent, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                held = os.fstat(descriptor)
                if (current.st_dev, current.st_ino) == (held.st_dev, held.st_ino):
                    os.unlink(filename, dir_fd=parent)
        raise
    finally:
        os.close(descriptor)
        if pending:
            os.unlink(name, dir_fd=parent)


def record_opened(lower, catalog, expected_generation):
    """Record an already-withdrawn generation through borrowed directory FDs.

    The caller owns and keeps both descriptors open. An existing payload
    completion record is an unexpected directory entry, not an update input.
    """
    require(HEX.fullmatch(expected_generation), 'invalid expected declaration generation')
    require(stat.S_ISDIR(os.fstat(lower).st_mode) and stat.S_ISDIR(os.fstat(catalog).st_mode),
            'payload recording requires held directories')
    generation = read_regular(catalog, GENERATION_NAME, MAX_GENERATION_BYTES)
    require(hashlib.sha256(generation).hexdigest() == expected_generation,
            'installed declaration generation differs from configured generation')
    catalogs = manifest_entries(generation)
    expected_names = set(catalogs) | {GENERATION_NAME}
    require(catalog_names(catalog) == expected_names, 'catalog directory does not match the exact generation')
    entries = declarations(catalogs, catalog)
    files = []
    remaining = MAX_TOTAL_BYTES
    for path in sorted(entries, key=lambda item: hashlib.sha256(item.encode('ascii')).hexdigest()):
        if entries[path]['type'] == 'file':
            record = payload_record(lower, path, remaining)
            remaining -= int(record['size'])
            files.append(record)
    # Check source catalog bytes again after reading payloads. This detects
    # observed input changes; it is neither an epoch nor an update lock.
    require(read_regular(catalog, GENERATION_NAME, MAX_GENERATION_BYTES) == generation,
            'declaration generation changed while hashing payloads')
    require(declarations(catalogs, catalog) == entries, 'declarations changed while hashing payloads')
    require(catalog_names(catalog) == expected_names, 'catalog directory changed while hashing payloads')
    result = {'format': 1, 'kind': 'darling-guest-payloads',
              'declarations': expected_generation, 'files': files}
    data = (json.dumps(result, ensure_ascii=True, separators=(',', ':')) + '\n').encode('ascii')
    require(len(data) <= MAX_METADATA_BYTES, 'payload manifest exceeds its byte bound')
    publish(catalog, data)
    return len(files), hashlib.sha256(data).hexdigest()


def produce(lower_path, catalog_path, expected_generation):
    require(HEX.fullmatch(expected_generation), 'invalid expected declaration generation')
    with opened(catalog_path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW) as catalog:
        # The completion record is withdrawn even if subsequent validation
        # fails. Invalid catalog changes never leave an old payload receipt.
        invalidate(catalog)
        with opened(lower_path, PATH_FLAGS) as lower:
            return record_opened(lower, catalog, expected_generation)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lower', required=True)
    parser.add_argument('--catalog-directory', required=True)
    parser.add_argument('--declarations', required=True)
    args = parser.parse_args()
    try:
        count, digest = produce(args.lower, args.catalog_directory, args.declarations)
    except (OSError, ValueError, UnicodeError, RecursionError) as error:
        print('Guest metadata payloads: ' + str(error), file=sys.stderr)
        return 1
    print('Guest metadata payloads: recorded {} regular files; SHA256 {}'.format(count, digest))
    return 0


if __name__ == '__main__':
    sys.exit(main())
