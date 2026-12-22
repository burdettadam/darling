"""Guest account fixture expectations only. Native storage owners are independent."""


import re
import stat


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
    user = 'darling-sudo-test-auth'
    if (manifest.get('accounts') != {'valid': user, 'locked': user + '-locked',
            'denied_shell': user + '-shell', 'unknown': user + '-unknown'} or
            manifest.get('first_uid') != 60010 or manifest.get('gid') != 60020 or
            manifest.get('include_sudo_service') is not include_sudo_service):
        raise ValueError('Unexpected guest account fixture selection')
    sources = {'private/etc/' + name for name in ('passwd', 'master.passwd', 'group')}
    required = expectations(manifest, sources, 'private/etc/pam.d/darling-sudo-test')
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
    return [item[0] for item in entries], ''.join(f'{uid}:{gid}:{mode:o}\n' for unused, uid, gid, mode in entries)


def direct_stat_request(manifest):
    entries = guest_rows(manifest, include_sudo_service=True)
    entries.append(('/opt/sudo-upstream/etc/sudo.conf', 0, 0, stat.S_IFREG | 0o644))
    return [entry[0] for entry in entries], ''.join(
        f'{uid}:{gid}:{mode:o} {path}\n' for path, uid, gid, mode in entries)


def metadata_difference(expected, observed):
    """Describe a failed byte comparison without copying guest values into reports."""
    rows = expected.splitlines()
    count = observed.count(b'\n')
    if observed and not observed.endswith(b'\n'):
        count += 1
    if count != len(rows):
        return f'expected {len(rows)} stat rows, received {count}'
    if not observed.endswith(b'\n'):
        return 'stat output lacks its final newline'
    for index, (wanted, actual) in enumerate(zip(rows, observed.split(b'\n')), 1):
        if actual == wanted:
            continue
        wanted_metadata, _, wanted_path = wanted.partition(b' ')
        actual_metadata, _, actual_path = actual.partition(b' ')
        if wanted_path != actual_path:
            return f'path differs in stat row {index}'
        if not re.fullmatch(rb'[0-9]+:[0-9]+:[0-7]+', actual_metadata):
            return f'malformed stat row {index}'
        fields = [name for name, left, right in zip(
            ('UID', 'GID', 'mode'), wanted_metadata.split(b':'), actual_metadata.split(b':')) if left != right]
        return f'stat row {index} differs in ' + ', '.join(fields)
    return 'stat output differs in line formatting'
