#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify the offline ordinary VM tree and its systemd loader bind before boot."""
import argparse
import fcntl
import importlib.util
import os
from pathlib import Path
import stat

spec = importlib.util.spec_from_file_location('projection',
    Path(__file__).resolve().parents[3] / 'install/verify-image-projection.py')
projection = importlib.util.module_from_spec(spec)
spec.loader.exec_module(projection)
contract = projection.contract


def verify(stage, digest, root):
    owner = projection.ordinary_owner()
    with contract.BoundDirectory(stage, private=True) as source, \
            contract.BoundDirectory(root / 'usr/libexec/darling') as guest, \
            contract.BoundDirectory(root / 'opt/ordinary') as native:
        fcntl.flock(source.fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        with projection.checked_stage(source, owner, digest) as (_, bundle, _):
            rows = projection.observe(guest.fd, contract.mount_id(guest.fd), owner, bundle)
            for path, row in rows.items():
                declaration = bundle['entries'][path] if path else bundle['envelope']['root']
                mode = int(declaration['mode'], 8) & ~0o6000
                contract.require(stat.S_IMODE(row['native'][2]) == mode, 'incorrect VM mode: ' + path)
            loader = bundle['payloads']['usr/libexec/darling/mldr']
            contract.require(loader['sha256'] == bundle['payloads']['bin/mldr']['sha256'],
                             'installed loader copies differ')
            info = os.stat('mldr', dir_fd=native.fd, follow_symlinks=False)
            contract.require(stat.S_IMODE(info.st_mode) == 0o755 and info.st_size == int(loader['size']),
                             'worker loader mode or size differs')
            data = contract.read_regular(native.fd, 'mldr', int(loader['size']), contract.mount_id(native.fd), owner)
            contract.require(contract.digest(data) == loader['sha256'], 'worker loader does not match guest runtime')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', required=True, type=Path)
    parser.add_argument('--image-sha256', required=True)
    parser.add_argument('--vm-root', required=True, type=Path)
    args = parser.parse_args()
    verify(args.staging, args.image_sha256, args.vm_root)
