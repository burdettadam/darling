#!/usr/bin/env python3
"""Lossless, bounded ASCII JSON evidence transport for post-run publication.

This helper neither validates native build evidence nor changes its receipts.
Its index binds exact bytes; an independently retained digest binds their origin.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys


CHUNK_BYTES = 65536
MAX_FILE_BYTES = 16 * 1024 * 1024
MAX_INDEX_BYTES = 65536
INDEX_NAME = 'index.json'
KIND = 'darling-composefs-ascii-json-chunks'


class PackingError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise PackingError(message)


def reference(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'duplicate JSON object key')
        result[key] = value
    return result


def reject_constant(value):
    raise PackingError('non-JSON numeric constant: ' + value)


def ascii_json(raw):
    require(raw and all(byte in (9, 10, 13) or 32 <= byte <= 126 for byte in raw),
            'evidence must contain only tab, LF, CR and printable ASCII bytes')
    try:
        value = json.loads(raw.decode('ascii'), object_pairs_hook=unique_object,
                           parse_constant=reject_constant)
    except (ValueError, RecursionError) as error:
        raise PackingError('invalid or unsupported JSON: ' + str(error)) from error
    require(type(value) is dict, 'evidence must be a JSON object')
    return value


def exact_keys(value, keys, label):
    require(type(value) is dict and set(value) == set(keys),
            label + ' has unexpected fields')


def file_reference(value, limit, label):
    exact_keys(value, ('bytes', 'sha256'), label)
    require(type(value['bytes']) is int and 0 < value['bytes'] <= limit,
            label + ' byte count is out of bounds')
    require(type(value['sha256']) is str and
            re.fullmatch('[0-9a-f]{64}', value['sha256']) is not None,
            label + ' SHA-256 is invalid')


def read_regular(path, limit, *, directory_fd=None):
    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK
    try:
        descriptor = os.open(path, flags, dir_fd=directory_fd)
        with os.fdopen(descriptor, 'rb') as stream:
            before = os.fstat(stream.fileno())
            require(stat.S_ISREG(before.st_mode), 'evidence input is not a regular file')
            require(0 < before.st_size <= limit, 'evidence input exceeds its byte bound or is empty')
            raw = stream.read(limit + 1)
            after = os.fstat(stream.fileno())
            identity = lambda row: (row.st_dev, row.st_ino, row.st_size,
                                    row.st_mtime_ns, row.st_ctime_ns)
            require(identity(before) == identity(after) and len(raw) == before.st_size,
                    'evidence input changed during reading')
            require(len(raw) <= limit, 'evidence input exceeds its byte bound')
            return raw
    except OSError as error:
        raise PackingError('cannot read regular evidence file: ' + str(error)) from error


def open_directory(path):
    try:
        return os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    except OSError as error:
        raise PackingError('cannot open evidence directory: ' + str(error)) from error


def write_fresh(path, raw, *, directory_fd=None):
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC
    try:
        descriptor = os.open(path, flags, 0o644, dir_fd=directory_fd)
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    except OSError as error:
        raise PackingError('cannot create fresh evidence file: ' + str(error)) from error


def chunk_name(number):
    return 'part-{:04d}.txt'.format(number)


def validate_index(index):
    exact_keys(index, ('format', 'kind', 'encoding', 'chunk_bytes', 'file', 'chunks'), 'index')
    require(type(index['format']) is int and index['format'] == 1, 'unsupported index format')
    require(index['kind'] == KIND and index['encoding'] == 'ascii-json',
            'unsupported index kind or encoding')
    require(type(index['chunk_bytes']) is int and index['chunk_bytes'] == CHUNK_BYTES,
            'unsupported chunk byte count')
    file_reference(index['file'], MAX_FILE_BYTES, 'whole file')
    total = index['file']['bytes']
    count = (total + CHUNK_BYTES - 1) // CHUNK_BYTES
    require(type(index['chunks']) is list and len(index['chunks']) == count,
            'wrong number of chunks')
    for number, row in enumerate(index['chunks']):
        exact_keys(row, ('file', 'offset', 'bytes', 'sha256'), 'chunk')
        require(row['file'] == chunk_name(number), 'unsafe, duplicate or reordered chunk name')
        require(type(row['offset']) is int and row['offset'] == number * CHUNK_BYTES,
                'noncontiguous or reordered chunk offset')
        file_reference({key: row[key] for key in ('bytes', 'sha256')}, CHUNK_BYTES, 'chunk')
        require(row['bytes'] == min(CHUNK_BYTES, total - row['offset']),
                'chunk length does not match its ordered position')
    return index


def directory_names(descriptor, maximum):
    names = set()
    with os.scandir(descriptor) as entries:
        for entry in entries:
            names.add(entry.name)
            require(len(names) <= maximum, 'extra evidence directory entries')
    return names


def read_verified(directory, expected=None):
    if expected is not None:
        file_reference(expected, MAX_FILE_BYTES, 'independent whole-file reference')
    descriptor = open_directory(directory)
    try:
        index = validate_index(ascii_json(read_regular(INDEX_NAME, MAX_INDEX_BYTES,
                                                       directory_fd=descriptor)))
        if expected is not None:
            require(index['file'] == expected, 'whole-file reference differs from the independent binding')
        names = {INDEX_NAME, *(row['file'] for row in index['chunks'])}
        require(directory_names(descriptor, len(names)) == names,
                'missing or extra evidence directory entries')
        chunks = []
        for row in index['chunks']:
            raw = read_regular(row['file'], CHUNK_BYTES, directory_fd=descriptor)
            require(reference(raw) == {key: row[key] for key in ('bytes', 'sha256')},
                    'chunk byte count or SHA-256 differs')
            chunks.append(raw)
        require(directory_names(descriptor, len(names)) == names,
                'evidence directory entries changed during reading')
        raw = b''.join(chunks)
        require(reference(raw) == index['file'], 'whole-file byte count or SHA-256 differs')
        ascii_json(raw)
        return index, raw
    finally:
        os.close(descriptor)


def pack(source, directory):
    raw = read_regular(source, MAX_FILE_BYTES)
    ascii_json(raw)
    chunks = [raw[offset:offset + CHUNK_BYTES] for offset in range(0, len(raw), CHUNK_BYTES)]
    index = {'format': 1, 'kind': KIND, 'encoding': 'ascii-json', 'chunk_bytes': CHUNK_BYTES,
             'file': reference(raw),
             'chunks': [{'file': chunk_name(number), 'offset': number * CHUNK_BYTES,
                         **reference(chunk)} for number, chunk in enumerate(chunks)]}
    index_raw = (json.dumps(index, ensure_ascii=True, sort_keys=True, indent=2) + '\n').encode('ascii')
    require(len(index_raw) <= MAX_INDEX_BYTES, 'index exceeds its byte bound')
    try:
        os.mkdir(directory)
    except OSError as error:
        raise PackingError('packing requires a fresh directory: ' + str(error)) from error
    descriptor = open_directory(directory)
    try:
        for row, chunk in zip(index['chunks'], chunks):
            write_fresh(row['file'], chunk, directory_fd=descriptor)
        # The index is written last. An incomplete directory never verifies.
        write_fresh(INDEX_NAME, index_raw, directory_fd=descriptor)
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    verified, _ = read_verified(directory, expected=index['file'])
    return verified


def verify(directory, expected=None):
    index, _ = read_verified(directory, expected)
    return index


def reassemble(directory, destination, expected=None):
    index, raw = read_verified(directory, expected)
    require(not os.path.samefile(directory, Path(destination).parent),
            'reassembled output must be outside the verified chunk directory')
    # Validation is complete before the fresh output path is opened.
    write_fresh(destination, raw)
    return index


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    packing = commands.add_parser('pack', help='write exact ASCII JSON bytes into a fresh chunk directory')
    packing.add_argument('source', type=Path)
    packing.add_argument('directory', type=Path)
    for name in ('verify', 'reassemble'):
        command = commands.add_parser(name, help='verify the entire chunk directory' if name == 'verify'
                                      else 'verify and reconstruct the exact bytes to a fresh file')
        command.add_argument('directory', type=Path)
        if name == 'reassemble':
            command.add_argument('destination', type=Path)
        command.add_argument('--expected-bytes', type=int)
        command.add_argument('--expected-sha256')
    args = parser.parse_args()
    try:
        expected = None
        if args.command == 'pack':
            index = pack(args.source, args.directory)
        else:
            require((args.expected_bytes is None) == (args.expected_sha256 is None),
                    'supply both --expected-bytes and --expected-sha256')
            if args.expected_bytes is not None:
                expected = {'bytes': args.expected_bytes, 'sha256': args.expected_sha256}
            index = (verify(args.directory, expected) if args.command == 'verify' else
                     reassemble(args.directory, args.destination, expected))
        print(json.dumps({'format': 1, 'action': args.command, 'file': index['file'],
                          'chunks': len(index['chunks']),
                          'independent_reference_matched': expected is not None}, sort_keys=True))
        return 0
    except (PackingError, OSError) as error:
        print('inventory packing refused: ' + str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
