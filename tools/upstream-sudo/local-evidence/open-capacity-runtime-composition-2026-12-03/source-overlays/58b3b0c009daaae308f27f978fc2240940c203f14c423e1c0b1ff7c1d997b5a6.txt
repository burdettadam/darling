#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate the explicitly inventoried, committed ncurses terminfo producer.

The inventory supplies every guest path, kind and policy. Native observations
only verify those expected objects and bytes; unknown source names never gain
metadata. This is ordinary build/install validation, not runtime admission.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys


class InvalidSource(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise InvalidSource(message)


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'duplicate inventory field: ' + key)
        result[key] = value
    return result


def relative_path(value, *, root=False):
    return (isinstance(value, str) and ((root and value == '') or
            (0 < len(value) <= 4095 and all(32 <= ord(c) <= 126 for c in value)
             and '\\' not in value and len(value.split('/')) <= 64
             and all(p not in ('', '.', '..') for p in value.split('/')))))


def load_inventory(path):
    data = path.read_bytes()
    require(len(data) <= 2 * 1024 * 1024, 'inventory exceeds its byte bound')
    value = json.loads(data, object_pairs_hook=unique_pairs)
    require(set(value) == {'format', 'kind', 'source_repository', 'source_commit',
                          'source_tree', 'source_subtree', 'producer', 'guest_root',
                          'component', 'policy', 'entries'}, 'inventory fields differ')
    require(value['format'] == 1 and value['kind'] == 'darling-terminfo-source-inventory',
            'unsupported inventory format')
    require(value['source_repository'] == 'https://github.com/darlinghq/darling-ncurses.git'
            and re.fullmatch('[0-9a-f]{40}', value['source_commit'])
            and re.fullmatch('[0-9a-f]{40}', value['source_tree']), 'invalid source binding')
    require(value['source_subtree'] == 'gen/usr/share/terminfo'
            and value['guest_root'] == 'usr/share/terminfo' and value['component'] == 'core',
            'inventory does not describe the selected terminfo producer')
    producer = value['producer']
    require(isinstance(producer, dict) and set(producer) == {'path', 'sha256'}
            and producer['path'] == 'CMakeLists.txt'
            and re.fullmatch('[0-9a-f]{64}', producer['sha256']), 'invalid install producer binding')
    policy = value['policy']
    require(isinstance(policy, dict) and set(policy) == {'directory', 'file'}, 'unsupported policy kinds')
    for kind, mode in [('directory', '0755'), ('file', '0644')]:
        fields = policy[kind]
        require(isinstance(fields, dict) and set(fields) == {'uid', 'gid', 'mode'}
                and type(fields['uid']) is int and type(fields['gid']) is int
                and fields == {'uid': 0, 'gid': 0, 'mode': mode}, 'unexpected terminfo guest policy')
    require(isinstance(value['entries'], list) and 0 < len(value['entries']) <= 4096,
            'inventory entry count exceeds its bound')
    expected = {}
    for entry in value['entries']:
        require(isinstance(entry, dict) and entry.get('type') in ('directory', 'file'),
                'unsupported inventory source kind')
        fields = {'path', 'type'} | ({'sha256', 'git_blob'} if entry['type'] == 'file' else set())
        require(set(entry) == fields and relative_path(entry['path'], root=entry['type'] == 'directory'),
                'invalid inventory path or fields')
        require(entry['path'] not in expected, 'duplicate source path: ' + entry['path'])
        if entry['type'] == 'file':
            require(re.fullmatch('[0-9a-f]{64}', entry['sha256'])
                    and re.fullmatch('[0-9a-f]{40}', entry['git_blob']), 'invalid file digest')
        expected[entry['path']] = entry
    require(expected.get('') == {'path': '', 'type': 'directory'}, 'inventory needs its explicit root directory')
    for path in expected:
        parent = path.rpartition('/')[0]
        if path:
            require(parent in expected and expected[parent]['type'] == 'directory',
                    'inventory lacks a directory ancestor: ' + path)
    # Verify the inventory's declared Git tree from its explicit blob IDs and
    # directory topology. No git executable or installed worktree metadata is
    # needed, so source archives keep the same exact committed-data contract.
    children = {path: [] for path, entry in expected.items() if entry['type'] == 'directory'}
    for path, entry in expected.items():
        if path:
            parent, _, name = path.rpartition('/')
            children[parent].append((name, path, entry['type']))
    trees = {}
    for directory in sorted(children, key=lambda path: (path.count('/'), len(path)), reverse=True):
        tree = bytearray()
        for name, path, kind in sorted(children[directory], key=lambda item: (item[0] + ('/' if item[2] == 'directory' else '')).encode()):
            mode = b'40000' if kind == 'directory' else b'100644'
            object_id = trees[path] if kind == 'directory' else expected[path]['git_blob']
            tree.extend(mode + b' ' + name.encode() + b'\0' + bytes.fromhex(object_id))
        trees[directory] = hashlib.sha1(b'tree ' + str(len(tree)).encode() + b'\0' + tree).hexdigest()
    require(trees[''] == value['source_tree'], 'inventory does not reproduce its committed source tree')
    return value, expected


def file_bytes(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= 2 * 1024 * 1024,
                'unsupported source file: ' + str(path))
        chunks = []
        used = 0
        while True:
            part = os.read(descriptor, min(65536, 2 * 1024 * 1024 - used + 1))
            if not part:
                break
            used += len(part)
            require(used <= 2 * 1024 * 1024, 'source file exceeds its byte bound')
            chunks.append(part)
        after = os.fstat(descriptor)
        observe = lambda item: (item.st_dev, item.st_ino, item.st_size, item.st_mtime_ns, item.st_ctime_ns)
        require(observe(before) == observe(after) and used == before.st_size,
                'source changed during verification: ' + str(path))
        return b''.join(chunks)
    finally:
        os.close(descriptor)


def verify(source, inventory, expected):
    require(stat.S_ISDIR(source.lstat().st_mode), 'source root is not a real directory')
    producer = file_bytes(source / inventory['producer']['path'])
    require(hashlib.sha256(producer).hexdigest() == inventory['producer']['sha256'],
            'selected ncurses install producer changed')
    base = source
    for part in inventory['source_subtree'].split('/'):
        base /= part
        require(stat.S_ISDIR(base.lstat().st_mode), 'source subtree traverses a non-directory')
    seen = set()
    pending = [('', base)]
    while pending:
        relative, path = pending.pop()
        require(relative in expected, 'unlisted source path: ' + relative)
        entry = expected[relative]
        observed = path.lstat()
        # Kind is an expected producer contract, never a source of guest policy.
        if entry['type'] == 'directory':
            require(stat.S_ISDIR(observed.st_mode), 'expected source directory: ' + relative)
            with os.scandir(path) as directory:
                for child in directory:
                    name = relative + '/' + child.name if relative else child.name
                    require(name in expected, 'unlisted source path: ' + name)
                    pending.append((name, path / child.name))
        else:
            require(stat.S_ISREG(observed.st_mode), 'expected regular source file: ' + relative)
            data = file_bytes(path)
            require(hashlib.sha256(data).hexdigest() == entry['sha256'],
                    'source bytes differ: ' + relative)
            require(hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest() == entry['git_blob'],
                    'source blob differs: ' + relative)
        seen.add(relative)
    require(seen == set(expected), 'inventoried source paths are missing')


def literal(value):
    equals = ''
    while (']' + equals + ']') in (value + ']' + equals):
        equals += '='
    return '[' + equals + '[' + value + ']' + equals + ']'


def declarations(inventory):
    output = ['# Explicit terminfo source inventory; generated only after verification.']
    for entry in inventory['entries']:
        path = inventory['guest_root'] + ('/' + entry['path'] if entry['path'] else '')
        policy = inventory['policy'][entry['type']]
        output.append('darling_declare_guest_metadata(PATH ' + literal(path) + ' TYPE ' + entry['type']
                      + ' UID ' + str(policy['uid']) + ' GID ' + str(policy['gid'])
                      + ' MODE ' + policy['mode'] + ' COMPONENT ' + inventory['component'] + ')')
    return '\n'.join(output) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--emit-cmake', type=Path)
    args = parser.parse_args()
    inventory, expected = load_inventory(args.inventory)
    verify(args.source_root, inventory, expected)
    if args.emit_cmake:
        args.emit_cmake.write_text(declarations(inventory))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (InvalidSource, OSError, ValueError, TypeError, KeyError) as error:
        print('Terminfo source inventory: ' + str(error), file=sys.stderr)
        sys.exit(1)
