#!/usr/bin/env python3
"""Stopped-prefix backing-file controls; these do not assert guest ownership."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat
import sys


LOWER = b'Darling copy-up lower payload.\n'
CHANGED = b'Darling copy-up modified payload.\n'


def contained_path(root, guest):
    name = PurePosixPath(guest)
    if not name.is_absolute() or '..' in name.parts or str(name) != guest:
        raise ValueError('An absolute normalized guest path is required')
    root = Path(root).absolute()
    if root.resolve(strict=True) != root:
        raise ValueError('Backing root must be canonical')
    for part in (root, *root.parents):
        if part.is_symlink():
            raise ValueError('Backing root has a symlink component')
    path = root.joinpath(*name.parts[1:])
    for part in (path, *path.parents):
        if part == root:
            break
        if part.is_symlink():
            raise ValueError('Backing path has a symlink component')
    return path


def named_file(root, guest):
    path = contained_path(root, guest)
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError('Backing object is not a regular file')
    return path


def metadata(path):
    before = path.stat()
    value = path.read_bytes()
    after = path.stat()
    fields = ('st_dev', 'st_ino', 'st_uid', 'st_gid', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns')
    if any(getattr(before, key) != getattr(after, key) for key in fields):
        raise ValueError('Backing object changed during inspection')
    return {**{key: getattr(after, key) for key in fields},
            'sha256': hashlib.sha256(value).hexdigest()}


def snapshot(runtime, guest, *, expected_owner=(0, 0)):
    # The CLI always requires 0:0. Native host controls can supply their own
    # native ownership expectation through this Python interface only.
    path = named_file(runtime, guest)
    info = metadata(path)
    if path.read_bytes() != LOWER or (info['st_uid'], info['st_gid'],
            stat.S_IMODE(info['st_mode'])) != (*expected_owner, 0o666):
        raise ValueError('Lower fixture must contain the recorded payload at native 0:0:0666')
    return {'format': 1, 'runtime': str(Path(runtime).absolute()),
            'guest': guest, 'lower': info, 'guest_ownership_qualified': False}


def select_mode(runtime, prefix, guest, recorded, *, expected_owner=(0, 0)):
    """Select the existing prefix mode only at the runner's stopped boundary."""
    if snapshot(runtime, guest, expected_owner=expected_owner) != recorded:
        raise ValueError('The lower runtime object changed before preparation')
    upper = contained_path(prefix, guest)
    if upper.exists():
        raise ValueError('Copy-up requires an absent upper object before guest preparation')
    mode_file = contained_path(prefix, '/.darling-fsmode')
    if mode_file.exists():
        mode = named_file(prefix, '/.darling-fsmode').read_text().strip()
        if mode not in ('overlayfs', 'fuse-overlayfs'):
            raise ValueError('An existing non-overlay prefix mode cannot qualify copy-up')
    else:
        mode = 'overlayfs'
        with mode_file.open('x') as stream:
            stream.write(mode + '\n')
        mode_file.chmod(0o600)
    return {'format': 1, 'guest': guest, 'prefix': str(Path(prefix).absolute()), 'selected_mode': mode,
            'upper_absent_before_preparation': True,
            'lower_snapshot_sha256': hashlib.sha256(json.dumps(recorded, sort_keys=True).encode()).hexdigest(),
            'guest_ownership_qualified': False}


def verify(runtime, prefix, guest, recorded, selection, *, expected_owner=(0, 0)):
    if (recorded.get('format') != 1 or recorded.get('runtime') != str(Path(runtime).absolute()) or
            recorded.get('guest') != guest or recorded.get('guest_ownership_qualified') is not False):
        raise ValueError('Backing receipt belongs to another fixture')
    if snapshot(runtime, guest, expected_owner=expected_owner) != recorded:
        raise ValueError('The lower runtime object changed during guest execution')
    expected_selection = {'format': 1, 'guest': guest, 'prefix': str(Path(prefix).absolute()),
        'selected_mode': selection.get('selected_mode'),
        'upper_absent_before_preparation': True,
        'lower_snapshot_sha256': hashlib.sha256(json.dumps(recorded, sort_keys=True).encode()).hexdigest(),
        'guest_ownership_qualified': False}
    if selection != expected_selection or selection.get('selected_mode') not in ('overlayfs', 'fuse-overlayfs'):
        raise ValueError('Missing matching explicit overlay selection and initial upper absence')
    mode_file = named_file(prefix, '/.darling-fsmode')
    mode = mode_file.read_text().strip()
    if mode != selection['selected_mode']:
        raise ValueError('The prefix filesystem selection changed during execution')
    upper = named_file(prefix, guest)
    info = metadata(upper)
    if (info['st_dev'], info['st_ino']) == (recorded['lower']['st_dev'], recorded['lower']['st_ino']):
        raise ValueError('Upper fixture aliases the lower object')
    if upper.read_bytes() != CHANGED:
        raise ValueError('No independently changed upper fixture is present')
    return {'format': 1, 'filesystem_mode': mode, 'guest': guest,
            'selection_sha256': hashlib.sha256(json.dumps(selection, sort_keys=True).encode()).hexdigest(),
            'lower_unchanged': True, 'distinct_upper_present': True,
            'upper_sha256': info['sha256'], 'guest_ownership_qualified': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('snapshot', 'select-mode', 'verify'))
    parser.add_argument('--runtime-root', type=Path, required=True)
    parser.add_argument('--guest-file', required=True)
    parser.add_argument('--prefix', type=Path)
    parser.add_argument('--receipt', type=Path)
    parser.add_argument('--selection', type=Path)
    args = parser.parse_args()
    if args.operation == 'snapshot':
        result = snapshot(args.runtime_root, args.guest_file)
    else:
        if args.prefix is None or args.receipt is None:
            parser.error('select-mode/verify require --prefix and --receipt')
        recorded = json.loads(args.receipt.read_text())
        if args.operation == 'select-mode':
            result = select_mode(args.runtime_root, args.prefix, args.guest_file, recorded)
        else:
            if args.selection is None:
                parser.error('verify requires --selection')
            result = verify(args.runtime_root, args.prefix, args.guest_file, recorded,
                            json.loads(args.selection.read_text()))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(str(error))
