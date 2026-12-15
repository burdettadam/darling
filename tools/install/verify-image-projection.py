#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare an ordinary read-only backing rehearsal with a completed private stage."""
import argparse
import fcntl
import importlib.util
import os
from pathlib import Path
import stat
import sys


SPEC = importlib.util.spec_from_file_location('darling_projection_contract',
                                             Path(__file__).with_name('publish-image-generation.py'))
contract = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(contract)


def verify(stage_path, projection_path, expected):
    uids, gids = os.getresuid(), os.getresgid()
    contract.require(min(uids) > 0 and min(gids) > 0 and len(set(uids)) == len(set(gids)) == 1,
                     'verification requires ordinary native IDs')
    owner = os.geteuid(), os.getegid()
    with contract.BoundDirectory(stage_path, private=True) as stage, contract.BoundDirectory(projection_path) as copy:
        contract.require(stage.pins[-1][0] not in [pin[0] for pin in copy.pins] and
                         copy.pins[-1][0] not in [pin[0] for pin in stage.pins],
                         'projection and staging directories overlap')
        for directory in (stage, copy):
            fcntl.flock(directory.fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        parser = contract.producer()
        bundle = contract.input_bundle(stage.fd, owner, parser)
        contract.require(contract.digest(bundle['envelope_bytes']) == expected, 'image envelope digest differs')
        with contract.opened('tree', contract.DIRECTORY, stage.fd) as source:
            initial = os.fstat(source)
            mount = contract.mount_id(stage.fd)
            contract.require(stat.S_IMODE(initial.st_mode) == 0o700, 'staged tree must be private')

            def observe(fd, mount_id):
                rows = contract.inventory(fd, owner, mount_id, contents=True)
                contract.check_inventory(rows, bundle, owner)
                return rows

            original = observe(source, mount)
            projected = observe(copy.fd, contract.mount_id(copy.fd))
            identities = {row['native'][:2] for row in original.values()}
            for path, row in projected.items():
                contract.require(row['native'][:2] not in identities, 'projection shares a staged inode')
                # Native backing contains no guest set-ID or writable modes.
                # Guest ownership and permissions stay in the original catalogs.
                mode = 0o555
                if row['type'] == 'symlink':
                    mode = 0o777
                elif row['type'] == 'file' and not int(bundle['entries'][path]['mode'], 8) & 0o111:
                    mode = 0o444
                contract.require(stat.S_IMODE(row['native'][2]) == mode, 'projection mode differs: ' + path)

            contract.require(observe(source, mount) == original and
                             observe(copy.fd, contract.mount_id(copy.fd)) == projected and
                             contract.input_bundle(stage.fd, owner, parser) == bundle,
                             'verification inputs changed during comparison')
            contract.same_named(stage.fd, 'tree', source, initial)
            stage.revalidate()
            copy.revalidate()
    return {'status': 'matched', 'image_sha256': expected, 'entries': len(bundle['entries']),
            'regular_files': len(bundle['payloads']), 'payload_bytes': bundle['total_declared_bytes']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', required=True)
    parser.add_argument('--projection', required=True)
    parser.add_argument('--image-sha256', required=True, help='image_sha256 from the completed envelope receipt')
    args = parser.parse_args()
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        parser.error('invoke with python3 -I -B')
    result = {'format': 1, 'kind': 'darling-development-projection-check', 'development_untrusted': True,
              'selected': False, 'published': False, **contract.FALSE_QUALIFICATIONS}
    try:
        result.update(verify(args.staging, args.projection, args.image_sha256))
    except (ValueError, OSError) as error:
        result.update(status='failed', reason=str(error))
    print(contract.encoded(result).decode('ascii'), end='')
    return 0 if result['status'] == 'matched' else 1


if __name__ == '__main__':
    sys.exit(main())
