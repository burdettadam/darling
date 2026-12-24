"""Choose one free UID/GID range for a single disposable native probe."""

import subprocess
import sys


FIRST = 200_000
LIMIT = 2_000_000_000
COUNT = 65_536
INVALID_ID = 2**32 - 1


def number(field):
    if not field.isdigit() or len(field) > 10:
        raise ValueError('invalid numeric ID or count')
    return int(field)


def occupied_ranges(subuids, subgids, passwd, group):
    for table in (subuids, subgids):
        for line in table.splitlines():
            if not line.strip() or line.lstrip().startswith(b'#'):
                continue
            fields = line.split(b':')
            if len(fields) != 3 or not fields[0].strip():
                raise ValueError('invalid subordinate ID record')
            start, count = map(number, fields[1:])
            if not count or start + count > INVALID_ID:
                raise ValueError('invalid subordinate ID range')
            yield start, start + count

    # Also reserve primary GIDs with no matching entry in the group database.
    for table, width, columns in ((passwd, 7, (2, 3)), (group, 4, (2,))):
        if not table:
            raise ValueError('empty system account database')
        for line in table.splitlines():
            fields = line.split(b':')
            if len(fields) != width or not fields[0].strip():
                raise ValueError('invalid system account record')
            for column in columns:
                identifier = number(fields[column])
                if identifier >= INVALID_ID:
                    raise ValueError('invalid system account ID')
                yield identifier, identifier + 1


def choose_base(subuids, subgids, passwd, group):
    # Validate all records before returning, even those beyond the first gap.
    start = FIRST
    for low, high in sorted(occupied_ranges(subuids, subgids, passwd, group)):
        if start + COUNT <= low:
            break
        if high > start:
            start += ((high - start + COUNT - 1) // COUNT) * COUNT
    if start >= LIMIT:
        raise ValueError('no free subordinate UID/GID range')
    return start


def main():
    if len(sys.argv) != 1:
        return 2
    try:
        with open('/etc/subuid', 'rb') as uids, open('/etc/subgid', 'rb') as gids:
            base = choose_base(uids.read(), gids.read(),
                               subprocess.check_output(['/usr/bin/getent', 'passwd']),
                               subprocess.check_output(['/usr/bin/getent', 'group']))
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        print(f'Cannot select native probe IDs: {error}', file=sys.stderr)
        return 1
    print(base)
    return 0


if __name__ == '__main__':
    sys.exit(main())
