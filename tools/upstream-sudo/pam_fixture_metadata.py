"""Guest account fixture expectations only. Native storage owners are independent."""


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
