"""Guest account fixture expectations only. Native storage owners are independent."""


from pathlib import Path
import re
import stat
import sys


PAM_STAT_ROOT = 'pam-stat-fixture'
ACCOUNT_SOURCES = ('private/etc/passwd', 'private/etc/master.passwd', 'private/etc/group')
SERVICE_PROFILE = 'private/etc/pam.d/darling-sudo-test'


def fixture_selection(include_sudo_service):
    user = 'darling-sudo-test-auth'
    return {'accounts': {'valid': user, 'locked': user + '-locked',
                         'denied_shell': user + '-shell', 'unknown': user + '-unknown'},
            'first_uid': 60010, 'gid': 60020, 'unknown_uid': 60013,
            'include_sudo_service': include_sudo_service}


def expectations(manifest, source_names, profile):
    accounts = manifest['accounts']
    uid, gid = manifest.get('first_uid'), manifest.get('gid')
    if (type(uid) is not int or type(gid) is not int or not 1000 <= uid < 2**32 - 4 or
            not 1000 <= gid < 2**32 - 1 or manifest.get('unknown_uid') != uid + 3):
        raise ValueError('Invalid disposable account identities')
    expected = {name: ('file', 0o600 if name.endswith('master.passwd') else 0o644, 0, 0)
                for name in source_names}
    expected[profile] = ('file', 0o644, 0, 0)
    for filename in ('correct-password', 'wrong-password'):
        expected['opt/darling-pam-contracts/' + filename] = ('file', 0o600, 0, 0)
    if manifest['include_sudo_service']:
        expected['private/etc/pam.d/sudo'] = ('file', 0o644, 0, 0)
    for offset, role in enumerate(('valid', 'locked', 'denied_shell')):
        expected['Users/' + accounts[role]] = ('directory', 0o700, uid + offset, gid)
    return expected


def check_entry(item, name, expected):
    kind, mode, guest_uid, guest_gid = expected[name]
    if (item.get('kind', 'file') != kind or item.get('mode') != format(mode, '04o') or
            type(item.get('guest_uid')) is not int or type(item.get('guest_gid')) is not int or
            item['guest_uid'] != guest_uid or item['guest_gid'] != guest_gid):
        raise ValueError('Requested fixture metadata is inconsistent: ' + name)
    return kind, mode


def guest_rows(manifest, *, include_sudo_service):
    # Both runners request the same accounts. Only the isolated run stages
    # a sudo service alias. Normal delivery must observe the packaged service.
    selection = fixture_selection(include_sudo_service)
    if (any(manifest.get(key) != selection[key] for key in ('accounts', 'first_uid', 'gid')) or
            manifest.get('include_sudo_service') is not include_sudo_service):
        raise ValueError('Unexpected guest account fixture selection')
    required = expectations(manifest, ACCOUNT_SOURCES, SERVICE_PROFILE)
    rows = []
    for item in manifest['files']:
        name = item['path']
        if name not in required:
            raise ValueError('Unexpected or duplicate guest fixture path')
        kind, mode = check_entry(item, name, required)
        _, _, uid, gid = required.pop(name)
        bits = stat.S_IFDIR if kind == 'directory' else stat.S_IFREG
        rows.append(('/' + name, uid, gid, bits | mode))
    if required:
        raise ValueError('Incomplete guest account fixture')
    return rows


def stat_request(entries):
    return [entry[0] for entry in entries], ''.join(
        f'{uid}:{gid}:{mode:o} {path}\n' for path, uid, gid, mode in entries)


def direct_stat_rows(manifest):
    entries = guest_rows(manifest, include_sudo_service=True)
    entries.append(('/opt/sudo-upstream/etc/sudo.conf', 0, 0, stat.S_IFREG | 0o644))
    return entries


def direct_stat_request(manifest):
    return stat_request(direct_stat_rows(manifest))


def stat_probe_manifest():
    """Produce only the isolated stat probe's authored metadata."""
    manifest = fixture_selection(True)
    manifest['files'] = [
        {'path': name, 'kind': kind, 'mode': f'{mode:04o}', 'guest_uid': uid, 'guest_gid': gid}
        for name, (kind, mode, uid, gid) in expectations(manifest, ACCOUNT_SOURCES, SERVICE_PROFILE).items()
    ]
    return manifest


def ownership_rows_header(entries, path_prefix):
    lines = ['static const struct pam_stat_expectation pam_stat_expectations[] = {']
    for name, uid, gid, mode in entries:
        lines.append(f'    {{"{path_prefix}{name[1:]}", {uid}, {gid}, 0{mode:o}}},')
    lines.append('};')
    return ('\n'.join(lines) + '\n').encode('ascii')


def stat_probe_header():
    return ownership_rows_header(direct_stat_rows(stat_probe_manifest()), f'/{PAM_STAT_ROOT}/')


def write_stat_probe_header(path):
    with path.open('xb') as stream:
        stream.write(stat_probe_header())


def metadata_differences(expected, observed):
    """Compare exact bytes; describe differences without echoing guest values."""
    if expected == observed:
        return ()
    rows = expected.splitlines()
    count = observed.count(b'\n')
    if observed and not observed.endswith(b'\n'):
        count += 1
    if count != len(rows):
        return (f'expected {len(rows)} stat rows, received {count}',)
    if not observed.endswith(b'\n'):
        return ('stat output lacks its final newline',)
    differences = []
    for index, (wanted, actual) in enumerate(zip(rows, observed.split(b'\n')), 1):
        if actual == wanted:
            continue
        wanted_metadata, _, wanted_path = wanted.partition(b' ')
        actual_metadata, _, actual_path = actual.partition(b' ')
        if (not re.fullmatch(rb'[0-9]+:[0-9]+:[0-7]+', actual_metadata) or
                not actual_path or b'\r' in actual_path or b'\x00' in actual_path):
            differences.append(f'malformed stat row {index}')
        elif wanted_path != actual_path:
            differences.append(f'path differs in stat row {index}')
        else:
            fields = [name for name, left, right in zip(
                ('UID', 'GID', 'mode'), wanted_metadata.split(b':'), actual_metadata.split(b':')) if left != right]
            # Identify only the expected category, never guest-supplied text or IDs.
            category = 'other'
            for prefix, label in ((b'/Users/', 'home'), (b'/private/etc/pam.d/', 'service'),
                                  (b'/private/etc/', 'account database'),
                                  (b'/opt/darling-pam-contracts/', 'private fixture'),
                                  (b'/opt/sudo-upstream/etc/', 'sudo configuration')):
                if wanted_path.startswith(prefix):
                    category = label
                    break
            differences.append(f'stat row {index} differs in ' + ', '.join(fields) + f' ({category})')
    return tuple(differences) or ('stat output differs in line formatting',)


def metadata_difference(expected, observed):
    """The normal-delivery report retains its first-difference summary."""
    differences = metadata_differences(expected, observed)
    return differences[0] if differences else 'stat output differs in line formatting'


def native_owner_correlation(expected, observed, summary):
    """Read-only diagnostic for an already-failed guest stat comparison.

    Return the number of guest fixture rows with an incorrect owner and how
    many have the installed native UID/GID. No metadata authority is inferred.
    Unavailable or malformed evidence gives no diagnostic.
    """
    if (not isinstance(summary, dict) or summary.get('status') != 'installed' or
            summary.get('guest_ownership_qualified') is not False or
            summary.get('authentication_qualified') is not False):
        return None
    installed = summary.get('installed_native_metadata')
    if not isinstance(installed, dict) or not expected.endswith(b'\n') or not observed.endswith(b'\n'):
        return None

    def rows(data):
        result = {}
        for line in data[:-1].split(b'\n'):
            match = re.fullmatch(rb'([0-9]{1,10}):([0-9]{1,10}):([0-7]{1,7}) (/[^\x00\r\n ]+)', line)
            if not match:
                return None
            uid, gid, mode, path = match.groups()
            name = path.decode('ascii', errors='replace').removeprefix('/')
            ids = (int(uid), int(gid))
            if name in result or max(ids) >= 2**32 - 1:
                return None
            result[name] = (*ids, int(mode, 8))
        return result

    wanted, actual = rows(expected), rows(observed)
    if wanted is None or actual is None or list(wanted) != list(actual):
        return None
    if set(installed) != set(wanted) - {'opt/sudo-upstream/etc/sudo.conf'}:
        return None
    mismatched = matched = 0
    for name, native in installed.items():
        if (not isinstance(native, dict) or any(type(native.get(key)) is not int or
                not 0 <= native[key] < 2**32 - 1 for key in ('uid', 'gid'))):
            return None
        if wanted[name][:2] != actual[name][:2]:
            mismatched += 1
            matched += (native['uid'], native['gid']) == actual[name][:2]
    return mismatched, matched


def main():
    if len(sys.argv) != 3:
        print('Usage: pam_fixture_metadata.py EXPECTED OBSERVED | --write-live-account-header OUTPUT', file=sys.stderr)
        return 2
    try:
        if sys.argv[1] == '--write-live-account-header':
            rows = sorted(guest_rows(stat_probe_manifest(), include_sudo_service=True))
            with Path(sys.argv[2]).open('xb') as stream:
                home = fixture_selection(True)['accounts']['valid']
                stream.write(ownership_rows_header(rows, '') +
                             f'static constexpr char pam_valid_home[] = "Users/{home}";\n'.encode('ascii'))
            return 0
        differences = metadata_differences(Path(sys.argv[1]).read_bytes(), Path(sys.argv[2]).read_bytes())
    except OSError:
        print('Guest metadata comparison unavailable', file=sys.stderr)
        return 2
    for problem in differences:
        print('Guest metadata mismatch: ' + problem)
    return int(bool(differences))


if __name__ == '__main__':
    sys.exit(main())
