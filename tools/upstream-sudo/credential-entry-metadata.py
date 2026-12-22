#!/usr/bin/env python3
"""Observe ordinary guest stat for fixed, disposable credential test images.

This is a diagnostic only. It cannot authorize an image, change ownership, or
satisfy a credential, PAM, or acceptance gate.
"""
import argparse
import json
from pathlib import Path
import re
import stat


FIXTURES = {
    f'/opt/{directory}/{name}': (0, 0, stat.S_IFREG | mode)
    for directory in ('darling-privilege-contracts', 'darling-group-contracts')
    for name, mode in (('normal', 0o755), ('setuid', 0o4755),
                       ('setgid', 0o2755), ('setid', 0o6755))
}


def observe(raw, exit_status):
    rows = {}
    issues = []
    for line in raw.splitlines():
        match = re.fullmatch(r'([0-9]{1,10}):([0-9]{1,10}):([0-7]{1,7}) (\S+)', line)
        if not match:
            issues.append('Unexpected stat output format')
            continue
        uid, gid, mode, path = match.groups()
        if path not in FIXTURES:
            issues.append('Unexpected stat path')
        elif path in rows:
            issues.append(f'Duplicate stat row: {path}')
        else:
            rows[path] = (int(uid), int(gid), int(mode, 8))
    if raw and not raw.endswith('\n'):
        issues.append('Missing final newline')
    observations = []
    for path, expected in FIXTURES.items():
        actual = rows.get(path)
        if actual is None:
            issues.append(f'Missing stat row: {path}')
        differences = [key for key, left, right in zip(
            ('uid', 'gid', 'mode'), expected, actual or (None, None, None))
            if left != right]
        observations.append({'path': path, 'expected': list(expected),
                             'observed': list(actual) if actual is not None else None,
                             'differences': differences})
    return {'scope': 'ordinary guest stat of disposable credential fixtures only',
            'qualifies_credential_entry': False, 'stat_exit_status': exit_status,
            'complete_match': exit_status == 0 and not issues and
            all(not x['differences'] for x in observations),
            'issues': issues, 'observations': observations}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('paths')
    report = sub.add_parser('report')
    report.add_argument('--stat-output', type=Path, required=True)
    report.add_argument('--exit-status', type=int, required=True)
    args = parser.parse_args()
    if args.action == 'paths':
        print('\n'.join(FIXTURES))
        return
    with args.stat_output.open('rb') as stream:
        raw = stream.read(65537)
    if len(raw) > 65536:
        result = observe('', args.exit_status)
        result['issues'].append('Stat output exceeded diagnostic limit')
    else:
        result = observe(raw.decode('utf-8', errors='replace'), args.exit_status)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
