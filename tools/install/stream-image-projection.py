#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Stream a completed ordinary CLI stage to an offline filesystem image builder."""
import argparse
import fcntl
import importlib.util
import os
from pathlib import Path
import sys
import tarfile


SPEC = importlib.util.spec_from_file_location('darling_projection',
                                             Path(__file__).with_name('verify-image-projection.py'))
projection = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(projection)
contract = projection.contract


def stream(stage_path, expected, output):
    owner = projection.ordinary_owner()
    with contract.BoundDirectory(stage_path, private=True) as stage:
        fcntl.flock(stage.fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        # Finish the archive only after rechecking the complete input. No tree
        # extraction, activation, installer publication or guest IDs here.
        with tarfile.open(fileobj=output, mode='w|', format=tarfile.GNU_FORMAT) as archive:
            with projection.checked_stage(stage, owner, expected) as (source, bundle, rows):
                for name, row in sorted(rows.items()):
                    entry = tarfile.TarInfo(name or '.')
                    entry.uid, entry.gid = owner
                    entry.mode = projection.backing_mode(bundle, name, row)
                    if row['type'] == 'directory':
                        entry.type = tarfile.DIRTYPE
                    elif row['type'] == 'symlink':
                        entry.type, entry.linkname = tarfile.SYMTYPE, row['target']
                    else:
                        first = bundle['aliases'].get(name, (name,))[0]
                        if first == name:
                            add_file(archive, entry, source, row)
                            continue
                        entry.type, entry.linkname = tarfile.LNKTYPE, first
                    archive.addfile(entry)


def add_file(archive, entry, source, row):
    with contract.parent_of(source, entry.name) as (parent, name):
        with contract.opened(name, contract.READ, parent) as fd:
            before = os.fstat(fd)
            contract.require(contract.observation(before) == row['native'] and
                             contract.mount_id(fd) == row['mount_id'], 'staged file changed before streaming')
            entry.size = before.st_size
            with os.fdopen(fd, 'rb', closefd=False) as data:
                archive.addfile(entry, data)
            contract.same_named(parent, name, fd, before)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', required=True)
    parser.add_argument('--image-sha256', required=True, help='image_sha256 from the completed envelope receipt')
    args = parser.parse_args()
    if not sys.flags.isolated or not sys.dont_write_bytecode or sys.stdout.isatty():
        parser.error('invoke with python3 -I -B and pipe stdout to the image builder')
    try:
        stream(args.staging, args.image_sha256, sys.stdout.buffer)
    except (ValueError, OSError, tarfile.TarError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
