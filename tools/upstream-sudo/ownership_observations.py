#!/usr/bin/env python3
"""Read the installed-metadata probe independently of the guest's ownership authority.

No observation here authorizes a credential or filesystem transition. A refusal
is distinct from metadata agreement, and agreement can coexist with wrong IDs.
"""
import argparse
import json
from pathlib import Path
import re
import sys

META = rb'([0-9]{1,10}):([0-9]{1,10}):([0-7]{1,7})'
ROW = re.compile(rb'INSTALLED_METADATA row=([0-9]{1,2}) result=(matched|open-refused|path-error|open-error|descriptor-error|close-error|mismatch)')
VALUES = re.compile(rb'INSTALLED_METADATA_VALUES row=([0-9]{1,2}) path=(-|[0-9]{1,10}:[0-9]{1,10}:[0-7]{1,7}) descriptor=(-|[0-9]{1,10}:[0-9]{1,10}:[0-7]{1,7})')
SUMMARY = re.compile(rb'INSTALLED_METADATA_RESULT matched=([0-9]{1,2}) refused=([0-9]{1,2}) errors=([0-9]{1,2})')


def metadata(value):
    if value == b'-':
        return None
    match = re.fullmatch(META, value)
    if not match:
        raise ValueError('Malformed ownership metadata')
    uid, gid, mode = match.groups()
    result = int(uid), int(gid), int(mode, 8)
    if max(result[:2]) >= 2**32 - 1 or result[2] > 0o177777:
        raise ValueError('Invalid ownership metadata bounds')
    return result


def compare(expected, observed):
    if not expected.endswith(b'\n'):
        raise ValueError('Expected metadata has no final newline')
    wanted = []
    paths = set()
    for line in expected.splitlines():
        value, sep, path = line.partition(b' ')
        if not sep or not re.fullmatch(rb'/[^\x00\r\n ]+', path) or path in paths:
            raise ValueError('Malformed or duplicate expected fixture path')
        paths.add(path)
        values = metadata(value)
        if values is None:
            raise ValueError('Expected metadata cannot be absent')
        wanted.append(values)
    if not 1 <= len(wanted) <= 32:
        raise ValueError('Unexpected fixture count')
    if not observed.endswith(b'\n'):
        raise ValueError('Observation has no final newline')
    rows, values, summaries = {}, {}, []
    for line in observed.splitlines():
        if not line.startswith(b'INSTALLED_METADATA'):
            continue
        match = ROW.fullmatch(line)
        if match:
            row = int(match[1])
            if row in rows:
                raise ValueError('Duplicate result row')
            rows[row] = match[2]
            continue
        match = VALUES.fullmatch(line)
        if match:
            row = int(match[1])
            if row in values:
                raise ValueError('Duplicate metadata observation')
            values[row] = (metadata(match[2]), metadata(match[3]))
            continue
        match = SUMMARY.fullmatch(line)
        if match:
            summaries.append(tuple(map(int, match.groups())))
            continue
        raise ValueError('Malformed installed metadata observation')
    required = set(range(1, len(wanted) + 1))
    if set(rows) != required or set(values) != required or len(summaries) != 1:
        raise ValueError('Missing, extra or duplicate installed metadata evidence')
    matched = sum(result == b'matched' for result in rows.values())
    refused = sum(result == b'open-refused' for result in rows.values())
    errors = len(rows) - matched - refused
    if summaries[0] != (matched, refused, errors):
        raise ValueError('Installed metadata summary contradicts its rows')
    report = {'format': 1, 'rows': len(wanted), 'matched': matched, 'refused': refused, 'errors': errors,
              'path_mismatch_rows': [], 'descriptor_mismatch_rows': [],
              'path_unavailable_rows': [], 'descriptor_unavailable_rows': [],
              'agree_but_wrong_rows': [], 'guest_ownership_qualified': False}
    for row in sorted(required):
        path, descriptor = values[row]
        result = rows[row]
        if result == b'matched' and (path is None or descriptor is None or path != descriptor):
            raise ValueError('Matched row contradicts its observations')
        if result == b'open-refused' and (path is None or descriptor is not None):
            raise ValueError('Refusal row contradicts its observations')
        if result == b'path-error' and (path is not None or descriptor is not None):
            raise ValueError('Path error contradicts its observations')
        if result in (b'open-error', b'descriptor-error') and (path is None or descriptor is not None):
            raise ValueError('Descriptor error contradicts its observations')
        if result == b'mismatch' and (path is None or descriptor is None):
            raise ValueError('Mismatch lacks an observation')
        if result == b'close-error' and path is None:
            raise ValueError('Close error lacks a pathname observation')
        expected_row = wanted[row - 1]
        for name, actual in (('path', path), ('descriptor', descriptor)):
            if actual is None:
                report[name + '_unavailable_rows'].append(row)
            elif actual != expected_row:
                report[name + '_mismatch_rows'].append(row)
        if result == b'matched' and path != expected_row:
            report['agree_but_wrong_rows'].append(row)
    report['api_agreement_passed'] = matched > 0 and errors == 0
    report['all_expected_metadata_observed'] = not any(report[name] for name in (
        'path_mismatch_rows', 'descriptor_mismatch_rows', 'path_unavailable_rows',
        'descriptor_unavailable_rows')) and errors == 0
    return report


def direct_access_matches(expected, result):
    """Check the ordinary caller separately from privileged descriptor coverage."""
    private = {b'/private/etc/master.passwd', b'/opt/darling-pam-contracts/correct-password',
               b'/opt/darling-pam-contracts/wrong-password'}
    homes = {b'/Users/darling-sudo-test-auth' + suffix for suffix in (b'', b'-locked', b'-shell')}
    denied = []
    for row, line in enumerate(expected.splitlines(), 1):
        value, _, path = line.partition(b' ')
        if path in private:
            if metadata(value) != (0, 0, 0o100600):
                return False
            denied.append(row)
        elif path in homes:
            denied.append(row)
    return (len(denied) == len(private | homes) and result['api_agreement_passed']
            and not result['path_mismatch_rows'] and not result['path_unavailable_rows']
            and not result['descriptor_mismatch_rows'] and result['descriptor_unavailable_rows'] == denied
            and result['refused'] == len(denied))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--direct-access', action='store_true')
    parser.add_argument('expected', type=Path)
    parser.add_argument('observed', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    try:
        expected = args.expected.read_bytes()
        result = compare(expected, args.observed.read_bytes())
        # Do not overwrite an observation from another invocation.
        with args.output.open('x') as stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write('\n')
        print(json.dumps(result, sort_keys=True))
        if args.direct_access:
            if not direct_access_matches(expected, result):
                print('Direct native access did not match the private fixture', file=sys.stderr)
                return 1
            print('PASS: ordinary caller denied all private inputs and homes, public descriptors matched')
        return int(not result['api_agreement_passed'])
    except (OSError, ValueError) as error:
        print('Invalid installed metadata evidence: ' + str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
