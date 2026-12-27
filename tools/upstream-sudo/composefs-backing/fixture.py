#!/usr/bin/env python3
"""Authored two-generation inputs for the bounded Composefs comparison.

Guest policy is a separate fixture input. Native projections contain readable,
root-owned bytes; neither image metadata nor CAS ownership supplies guest policy.
This module creates no content store, reference manager, or garbage collector.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import time
import uuid


HERE = Path(__file__).resolve().parent
ROOT_POLICY = {'uid': 0, 'gid': 0, 'mode': '0755'}
A_ONLY = 'data/a-only'
B_ONLY = 'data/b-only'
SHARED = 'data/partial'
READ_WITNESS = 'data/read-witness'
READ_WITNESS_SIZE = 128 * 1024 + 17
ENUMERATION_ROOT = 'data/enumeration'
ENUMERATION_FILES = 96
ENUMERATION_NAME_LENGTH = 255
ALIASES = [['bin/task', 'bin/task-alias']]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


erofs = load('composefs_authored_erofs_helpers', HERE.parent / 'erofs-backing/fixture.py')
native = load('composefs_authored_native_helpers', HERE.parent / 'erofs-backing/native.py')
shared = native.shared
require, encoded = native.require, native.encoded


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def enumeration_name(index):
    require(type(index) is int and 0 <= index < ENUMERATION_FILES, 'unknown enumeration member')
    prefix = f'item-{index:03d}-'
    return prefix + 'x' * (ENUMERATION_NAME_LENGTH - len(prefix))


def enumeration_inputs(catalogs, contents, expected):
    """One immutable directory large enough for several libc-sized refills."""
    entries = [shared.spec.entry(ENUMERATION_ROOT + suffix, 'directory', 0, 0, '0755')
               for suffix in ('', '/empty', '/nested')]
    entries += [shared.spec.entry(ENUMERATION_ROOT + '/' + name, 'symlink', 501, 502, '0777', target=target)
                for name, target in (('nested-link', 'nested'), ('leaf-link', 'nested/leaf'))]
    for name in [enumeration_name(index) for index in range(ENUMERATION_FILES)] + ['nested/leaf']:
        path = ENUMERATION_ROOT + '/' + name
        entries.append(shared.spec.entry(path, uid=124, gid=457, mode='0644'))
        # Reuse an existing content object while retaining separately authored
        # file identities; additional bytes are unrelated to enumeration.
        contents[path] = contents['bin/task']
    for entry in entries:
        path, kind = entry['path'], entry['type']
        row = {'type': kind, 'guest_uid': entry['uid'], 'guest_gid': entry['gid'],
               'guest_mode': entry['mode'],
               'native_mode': '0555' if kind == 'directory' else '0777' if kind == 'symlink' else '0444'}
        if kind == 'file':
            raw = contents[path]
            row.update(size=len(raw), sha256=sha256(raw), sample_reads=erofs.samples(raw))
        elif kind == 'symlink':
            row['target'] = entry['target']
        expected[path] = row
    catalogs['core'].extend(entries)


def path_query_inputs(catalogs, expected):
    """Reuse enumeration objects for explicit real/effective permission checks."""
    permissions = {
        ENUMERATION_ROOT + '/' + enumeration_name(index): (uid, gid, mode)
        for index, uid, gid, mode in ((0, 501, 999, '0400'), (1, 502, 999, '0400'),
            (2, 999, 504, '0040'), (3, 999, 505, '0040'), (4, 999, 503, '0040'))}
    permissions.update({ENUMERATION_ROOT + '/nested': (501, 999, '0100'),
                        ENUMERATION_ROOT + '/empty': (502, 999, '0100')})
    for entry in catalogs['core']:
        if entry['path'] in permissions:
            uid, gid, mode = permissions[entry['path']]
            entry.update(uid=uid, gid=gid, mode=mode)
            expected[entry['path']].update(guest_uid=uid, guest_gid=gid, guest_mode=mode)
    target = 'data/path-query-absent'
    catalogs['core'].append(shared.spec.entry('path-query-dangling', 'symlink', 501, 502, '0777', target=target))
    expected['path-query-dangling'] = {'type': 'symlink', 'guest_uid': 501, 'guest_gid': 502,
        'guest_mode': '0777', 'native_mode': '0777', 'target': target}


def ordinary_account():
    # This image skips prefix creation. Use the public formats from
    # src/startup/darling.c (formatPasswd and formatGroup) for the dropped
    # caller only. No host accounts, master database or additional memberships.
    for name, raw in (('passwd', b'guest:*:503:504:Guest User:/Users/guest:/bin/zsh\n'),
                      ('group', b'guest:*:504:guest\n')):
        yield [shared.spec.entry('private/etc/' + name, 'file', 0, 0, '0644')], raw


def pam_stat_inputs(manifest, catalogs, contents, expected):
    """Author only the metadata of the direct fixture inside an inert subtree."""
    metadata = load('selected_pam_fixture_metadata', HERE.parent / 'pam_fixture_metadata.py')
    rows = {}
    for name, uid, gid, mode in metadata.direct_stat_rows(manifest):
        relative = metadata.PAM_STAT_ROOT + name
        kind = 'directory' if stat.S_ISDIR(mode) else 'file'
        rows[relative] = (kind, uid, gid, f'{stat.S_IMODE(mode):04o}')
    require(not (set(rows) & expected.keys()), 'PAM stat fixture collides with an existing object')
    for name in tuple(rows):
        for parent in Path(name).parents:
            if parent == Path('.'):
                break
            rows.setdefault(parent.as_posix(), ('directory', 0, 0, '0755'))
    for name, (kind, uid, gid, mode) in sorted(rows.items()):
        require(name not in expected, 'PAM stat fixture parent collides with an existing object')
        catalogs['core'].append(shared.spec.entry(name, kind, uid, gid, mode))
        expected[name] = {'type': kind, 'guest_uid': uid, 'guest_gid': gid, 'guest_mode': mode,
                          'native_mode': '0555' if kind == 'directory' else '0444'}
        if kind == 'file':
            # No source payload, password, service or executable is copied.
            raw = b'Darling stat fixture\n'
            contents[name] = raw
            expected[name].update(size=len(raw), sha256=sha256(raw), sample_reads=erofs.samples(raw))


def authored(payload, generation, *, authority=False, regular_file_read=False, directory_enumeration=False,
             path_queries=False, replacement_image=None, installed_library=None, installed_config=None,
             installed_policy=None, visudo_parser=False, sudo_version=False, disk_image_parser=False,
             pam_stat_manifest=None):
    require(generation in ('a', 'b'), 'unknown authored generation')
    require(type(regular_file_read) is bool and (not regular_file_read or authority),
            'regular-file witness requires its selected authority profile')
    require(type(directory_enumeration) is bool and (not directory_enumeration or (authority and regular_file_read)),
            'directory enumeration requires the selected authority and regular-file profile')
    require(type(path_queries) is bool and (not path_queries or directory_enumeration),
            'path queries require the selected enumeration profile')
    require(replacement_image is None or (path_queries and isinstance(replacement_image, bytes) and
            32 < len(replacement_image) <= 64 * 1024**2),
            'ordinary replacement requires a bounded image and the composed path-query profile')
    require(type(disk_image_parser) is bool and (not disk_image_parser or
            (authority and regular_file_read and path_queries and replacement_image is None)),
            'disk parser fixture requires the selected read-only path profile')
    require(pam_stat_manifest is None or (authority and regular_file_read and directory_enumeration and
            replacement_image is None and not disk_image_parser),
            'PAM stat fixture requires the isolated read-only directory profile')
    catalogs, contents, expected = erofs.authored_inputs(payload, shared.spec, authority=authority)
    # Incompressible deterministic inputs keep the comparison about shared
    # content. Plain EROFS and the CAS both receive these exact bytes.
    contents[SHARED] = hashlib.shake_256(b'darling-composefs-shared-v1').digest(
        64 * 1024 if authority else 4 * 1024**2)
    special = A_ONLY if generation == 'a' else B_ONLY
    size = (4096 if generation == 'a' else 8192) if authority else (
        3 * 1024**2 + 4096 if generation == 'a' else 128 * 1024)
    contents[special] = hashlib.shake_256(('darling-composefs-' + generation + '-only-v1').encode('ascii')).digest(size)
    catalogs['core'].append(shared.spec.entry(special, uid=124, gid=457, mode='0644'))
    if regular_file_read:
        contents[READ_WITNESS] = bytes((index * 17 + 3) % 251 for index in range(READ_WITNESS_SIZE))
        catalogs['core'].append(shared.spec.entry(READ_WITNESS, uid=124, gid=457, mode='0644'))
    if directory_enumeration:
        enumeration_inputs(catalogs, contents, expected)
    if path_queries:
        path_query_inputs(catalogs, expected)
        # Match the installed Darling guest's /tmp -> /private/tmp layout.
        # The selected fork probe needs an ordinary writable guest file.
        catalogs['core'].extend((shared.spec.entry('private/tmp', 'directory', 0, 0, '1777'),
                                 shared.spec.entry('tmp', 'symlink', 0, 0, '0777', target='private/tmp')))
        expected['private/tmp'] = {'type': 'directory', 'guest_uid': 0, 'guest_gid': 0,
                                   'guest_mode': '1777', 'native_mode': '0555'}
        expected['tmp'] = {'type': 'symlink', 'guest_uid': 0, 'guest_gid': 0,
                           'guest_mode': '0777', 'native_mode': '0777', 'target': 'private/tmp'}
    require(type(visudo_parser) is bool and type(sudo_version) is bool and not (visudo_parser and sudo_version),
            'select only one upstream program')
    upstream = visudo_parser or sudo_version
    require(not upstream or
            (replacement_image is not None and installed_library is not None and installed_config is not None),
            'upstream program needs the bound executable, installation records and inert example')
    if replacement_image is not None:
        name = 'usr/bin/sudo' if sudo_version else 'usr/sbin/visudo' if visudo_parser else 'bin/replacement'
        catalogs['core'].append(shared.spec.entry(name, uid=501, gid=502, mode='0755'))
        contents[name] = replacement_image
        expected[name] = {'type': 'file', 'guest_uid': 501, 'guest_gid': 502, 'guest_mode': '0755',
                         'native_mode': '0555', 'size': len(replacement_image),
                         'sha256': sha256(replacement_image), 'sample_reads': erofs.samples(replacement_image)}
    require(upstream is (installed_policy is not None), 'unexpected or missing policy distribution input')
    extras = list(ordinary_account()) if upstream else []
    if visudo_parser:
        # Inert alias outside the active policy and its include directory.
        extras.append(([shared.spec.entry('private/etc/parser-check', 'file', 0, 0, '0644')],
                       b'User_Alias BUILDERS = guest\n'))
        extras.append(([shared.spec.entry('private/etc/parser-local', 'file', 0, 0, '0644')],
                       b'Runas_Alias RUN_TARGET = guest\n'))
        extras.append(([shared.spec.entry('private/etc/parser.d', 'directory', 0, 0, '0755'),
                        shared.spec.entry('private/etc/parser.d/commands', 'file', 0, 0, '0644')],
                       b'Cmnd_Alias CHECK_ID = /usr/bin/id\n'))
        # A hidden editor file must never reach the parser.
        extras.append(([shared.spec.entry('private/etc/parser.d/.draft', 'file', 0, 0, '0644')],
                       b'root ALL=(ALL\n'))
    for installed in (installed_library, installed_config, installed_policy, *extras):
        if installed is None:
            continue
        require(replacement_image is not None, 'installed file requires the replacement profile')
        rows, payload = installed
        files = [row['path'] for row in rows if row['type'] == 'file']
        if upstream and installed is installed_library:
            require(isinstance(payload, dict) and set(payload) == set(files) and
                    all(isinstance(raw, bytes) and raw for raw in payload.values()),
                    'installed startup images differ from their declarations')
            data = payload
        else:
            require(len(files) == 1 and isinstance(payload, bytes), 'expected a single installed file')
            data = {files[0]: payload}
        catalogs['core'].extend(rows)
        for entry in rows:
            name = entry['path']
            require(name not in expected, 'installed entry collides with an authored fixture')
            mode = {'directory': '0555', 'symlink': '0777', 'file': '0444'}[entry['type']]
            expected[name] = {'type': entry['type'], 'guest_uid': entry['uid'], 'guest_gid': entry['gid'],
                              'guest_mode': entry['mode'], 'native_mode': mode}
            if entry['type'] == 'symlink':
                expected[name]['target'] = entry['target']
            elif entry['type'] == 'file':
                raw = data[name]
                contents[name] = raw
                expected[name].update(size=len(raw), sha256=sha256(raw), sample_reads=erofs.samples(raw))
    if disk_image_parser:
        fixtures = load('selected_disk_corpus', HERE.parents[1] / 'disk-image-consolidation/selected-corpus.py')
        for name, (raw, _) in fixtures.cases(generation).items():
            require(name not in expected and name not in contents, 'selected disk path collision')
            catalogs['core'].append(shared.spec.entry(name, uid=124, gid=457, mode='0444'))
            contents[name] = raw
            expected[name] = {'type': 'file', 'guest_uid': 124, 'guest_gid': 457,
                              'guest_mode': '0444', 'native_mode': '0444', 'size': len(raw),
                              'sha256': sha256(raw), 'sample_reads': erofs.samples(raw)}
    if pam_stat_manifest is not None:
        pam_stat_inputs(pam_stat_manifest, catalogs, contents, expected)
    if generation == 'b':
        # Equal readable native bytes can carry a different authored guest
        # owner. No mount metadata is consulted to derive this declaration.
        for catalog in catalogs.values():
            for entry in catalog:
                if entry['path'] == 'private/config':
                    entry.update(uid=1000, gid=889)
        expected['private/config'].update(guest_uid=1000, guest_gid=889)
    entries = sorted((entry for group in catalogs.values() for entry in group), key=lambda item: item['path'])
    for name in (SHARED, special) + ((READ_WITNESS,) if regular_file_read else ()):
        raw = contents[name]
        expected[name] = {'type': 'file', 'guest_uid': 124, 'guest_gid': 457, 'guest_mode': '0644',
                          'native_mode': '0444', 'size': len(raw), 'sha256': sha256(raw),
                          'sample_reads': erofs.samples(raw)}
    policy = {'format': 1, 'kind': 'darling-composefs-investigation-guest-policy',
              'fixture_generation': generation, 'runtime_admitted': False,
              'root': ROOT_POLICY, 'entries': entries, 'regular_aliases': ALIASES}
    return policy, contents, expected


def project(tree, contents, expected):
    tree.mkdir(mode=0o700)
    for name in sorted((name for name in expected if name), key=lambda name: (name.count('/'), name)):
        target, row = tree / name, expected[name]
        if row['type'] == 'directory':
            target.mkdir(mode=0o700)
        elif row['type'] == 'symlink':
            os.symlink(row['target'], target)
        elif name != ALIASES[0][1]:
            shared.write_new(target, contents[name], int(row['native_mode'], 8))
    os.link(tree / ALIASES[0][0], tree / ALIASES[0][1], follow_symlinks=False)
    for name, row in expected.items():
        target = tree / name
        if row['type'] == 'directory':
            os.chmod(target, 0o555)
        os.utime(target, ns=(0, 0), follow_symlinks=False)
    actual = native.inventory(tree)
    require(set(actual) == set(expected), 'authored projection membership differs')
    for name, wanted in expected.items():
        row = actual[name]
        require(row['kind'] == wanted['type'] and row['uid'] == row['gid'] == 0 and
                row['mode'] == int(wanted['native_mode'], 8), 'authored native projection differs: ' + name)
        if wanted['type'] == 'file':
            require(row['sha256'] == wanted['sha256'] and row['size'] == wanted['size'],
                    'authored payload bytes differ: ' + name)
        elif wanted['type'] == 'symlink':
            require(row['target'] == wanted['target'], 'authored symlink differs')
    require(actual['bin/task']['identity'] == actual['bin/task-alias']['identity'] and
            actual['bin/task']['identity'] != actual['bin/task-independent']['identity'] and
            actual['bin/task']['links'] == actual['bin/task-alias']['links'] == 2 and
            actual['bin/task-independent']['links'] == 1,
            'authored hardlinks or independent equal bytes differ')
    return actual


def measure(paths):
    """Measure whole-image files, with allocated bytes counted once per inode."""
    seen, logical, allocated = set(), 0, 0
    for path in paths:
        value = path.lstat()
        require(stat.S_ISREG(value.st_mode), 'plain image is not regular')
        logical += value.st_size
        identity = value.st_dev, value.st_ino
        if identity not in seen:
            allocated += value.st_blocks * 512
            seen.add(identity)
    return {'logical_bytes': logical, 'allocated_bytes': allocated, 'files': len(paths)}


def prepare(root, payload, commands):
    require(root.is_absolute() and root.resolve(strict=True) == root and root.parent == Path('/root'),
            'Composefs fixture requires a canonical private /root child')
    value = root.lstat()
    require(value.st_uid == value.st_gid == 0 and stat.S_IMODE(value.st_mode) == 0o700,
            'Composefs fixture root is not private native-root storage')
    result = {'generations': {}, 'a_only_path': A_ONLY, 'b_only_path': B_ONLY, 'shared_path': SHARED,
              'guest_policy_is_independent_input': True, 'guest_policy_authority_joined': False}
    help_result = erofs.tool(['/usr/bin/mkfs.erofs', '--help'], commands, 'erofs-formatter-help', shared)
    for generation in ('a', 'b'):
        policy, contents, expected = authored(payload, generation)
        base = root / generation
        base.mkdir(mode=0o700)
        tree = base / 'tree'
        observed = project(tree, contents, expected)
        policy_bytes = encoded(policy)
        shared.write_new(base / 'guest-policy.json', policy_bytes, 0o600)
        image = base / 'plain.erofs'
        image_uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, 'darling-composefs-control:' + sha256(policy_bytes)))
        options = ['/usr/bin/mkfs.erofs', '-b', '4096', '-T', '0', '-U', image_uuid, '-x', '-1',
                   '--force-uid=0', '--force-gid=0']
        if '--workers=' in help_result['stdout'] + help_result['stderr']:
            options.append('--workers=1')
        build_start = time.monotonic()
        erofs.tool(options + [str(image), str(tree)], commands, 'plain-erofs-' + generation, shared)
        build_elapsed_ms = round((time.monotonic() - build_start) * 1000, 3)
        os.chmod(image, 0o600)
        image_bytes = erofs.read_regular(image, 16 * 1024**2)
        erofs.tool(['/usr/bin/fsck.erofs', '--extract', str(image)], commands, 'check-plain-erofs-' + generation, shared)
        require(native.inventory(tree) == observed, 'plain image build changed its authored projection')
        result['generations'][generation] = {'tree': tree, 'policy_path': base / 'guest-policy.json',
            'policy_sha256': sha256(policy_bytes), 'expected': expected, 'projection': observed,
            'plain_image': image, 'plain_image_sha256': sha256(image_bytes),
            'plain_image_storage': measure([image]), 'plain_image_uuid': image_uuid,
            'plain_build_elapsed_ms': build_elapsed_ms}
    a, b = (result['generations'][name] for name in ('a', 'b'))
    result['plain_storage_after_a'] = measure([a['plain_image']])
    result['plain_storage_after_b'] = measure([a['plain_image'], b['plain_image']])
    require(a['expected'][SHARED]['sha256'] == b['expected'][SHARED]['sha256'] and
            A_ONLY not in b['expected'] and B_ONLY not in a['expected'], 'two-generation fixture partition differs')
    return result
