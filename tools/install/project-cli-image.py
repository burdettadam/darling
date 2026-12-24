#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Qualify a disposable public subset under a private parent. Never mount it."""
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import sys


HERE = Path(__file__).resolve()
SPEC = importlib.util.spec_from_file_location('coverage_rules', HERE.with_name('image-coverage.py'))
coverage = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(coverage)
contract = coverage.contract
require = contract.require


def set_modes(tree, copied, public, builder):
    # Never chmod through a symlink or mutate the staging inodes. One change
    # per regular alias group suffices, since the parser binds identical modes.
    for path, entry in public['entries'].items():
        if entry['type'] == 'symlink' or public['aliases'].get(path, (path,))[0] != path:
            continue
        directory = entry['type'] == 'directory'
        mode = 0o555 if directory or int(entry['mode'], 8) & 0o111 else 0o444
        with contract.parent_of(tree, path) as (parent, name):
            with contract.opened(name, contract.DIRECTORY if directory else contract.READ, parent) as fd:
                require(contract.identity(os.fstat(fd)) == copied[path]['native'][:2] ==
                        builder.owned['tree/' + path][0], 'projection inode changed')
                os.fchmod(fd, mode)
    os.fchmod(tree, 0o555)


def build_view(source, output, bundle, owner):
    destination = os.fstat(output)
    require((destination.st_uid, destination.st_gid) == owner and stat.S_IMODE(destination.st_mode) == 0o700
            and not contract.bounded_names(output, 1), 'projection requires an empty private destination')
    mount = contract.mount_id(source)
    before = contract.inventory(source, owner, mount, contents=True)
    contract.check_inventory(before, bundle, owner)
    source_ids = {row['native'][:2] for row in before.values()}
    require(contract.identity(destination) not in source_ids, 'projection overlaps input')
    restricted, roots, crossing = coverage.projection_partition(bundle['entries'], bundle['envelope'])
    require('.' not in roots and not crossing, 'private root or alias across privacy boundary')
    public = dict(bundle)
    for key in ('entries', 'payloads', 'aliases'):
        public[key] = {p: row for p, row in bundle[key].items() if p not in restricted}
    contract.check_descriptor_capacity(before, bundle['metadata'])
    builder = contract.Builder(output, owner)
    try:
        builder.directory('tree')
        builder.copy_tree(source, before, public)
        with contract.opened('tree', contract.DIRECTORY, output) as tree:
            copied = contract.inventory(tree, owner, builder.mount, contents=True)
            contract.check_inventory(copied, public, owner, projection=True)
            require(not source_ids.intersection(row['native'][:2] for row in copied.values()),
                    'projection shares input inodes')
            set_modes(tree, copied, public, builder)
            after = contract.inventory(tree, owner, builder.mount, contents=True)
            contract.check_inventory(after, public, owner)
            require(stat.S_IMODE(after['']['native'][2]) == 0o555, 'incorrect projection root mode')
            for path, entry in public['entries'].items():
                row = after[path]
                require(row['native'][:2] == copied[path]['native'][:2] and
                        coverage.native_projection_mode(entry, row) and
                        (entry['type'] == 'symlink' or not row['native'][2] & 0o222),
                        'incorrect public projection: ' + path)
            require(contract.inventory(source, owner, mount, contents=True) == before, 'staging tree changed')
    finally:
        builder.close()
    return dict(public_entries=len(public['entries']), restricted_entries=len(restricted),
                restricted_roots=len(roots), runtime_admitted=False)


def main():
    contract.native_context()
    require(len(sys.argv) == 2 and re.fullmatch(r'/root/darling-native-cli\.[A-Za-z0-9]{8}', sys.argv[1]),
            'expected private CLI qualification directory')
    base = Path(sys.argv[1])
    for path in (HERE, coverage.HERE, HERE.with_name('complete-image-envelope.py'), contract.HERE, contract.PRODUCER):
        contract.protected_program(path)
    with contract.BoundDirectory(base / 'stage', True, private=True) as stage, \
            contract.BoundDirectory(base / 'projection', True, private=True) as output:
        for directory in (stage, output):
            fcntl.flock(directory.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        bundle = contract.input_bundle(stage.fd, (0, 0), contract.producer())
        with contract.opened('tree', contract.DIRECTORY, stage.fd) as source:
            require(contract.mount_id(source) == contract.mount_id(stage.fd), 'unexpected staging mount')
            report = build_view(source, output.fd, bundle, (0, 0))
        stage.revalidate()
        output.revalidate()
        print(json.dumps(report, sort_keys=True))


if __name__ == '__main__':
    main()
