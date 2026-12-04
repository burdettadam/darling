#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify authored resource inventories before emitting guest declarations.

Only explicit inventory records supply guest names, kinds and policy. Source
observations check the selected producer contract without granting policy to
new names. Git modes bind committed objects, independently of native modes and
guest permissions. These build checks do not establish runtime admission.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys


LIMIT = 2 * 1024 * 1024
# The pinned compiled file-magic database is 6,649,560 bytes. Inventories
# stay at 2 MiB; this distinct source-read bound remains finite and is checked
# together with the exact recorded size and hashes before declarations emit.
SOURCE_LIMIT = 8 * 1024 * 1024
ENTRY_LIMIT = 4096
TOTAL_LIMIT = 64 * 1024 * 1024
POLICY = {'directory': {'uid': 0, 'gid': 0, 'mode': '0755'},
          'file': {'uid': 0, 'gid': 0, 'mode': '0644'},
          'symlink': {'uid': 0, 'gid': 0, 'mode': '0777'}}
FAMILIES = {
    'vim': ('https://github.com/darlinghq/darling-vim.git',
            ('runtime/autoload', 'runtime/colors', 'runtime/compiler', 'runtime/doc',
             'runtime/ftplugin', 'runtime/indent', 'runtime/keymap', 'runtime/lang',
             'runtime/macros', 'runtime/plugin', 'runtime/print', 'runtime/spell',
             'runtime/syntax', 'runtime/tutor')),
    'zsh-shared': ('https://github.com/darlinghq/darling-zsh.git',
                   ('gen/install-this/usr/share/zsh/5.7.1/functions', 'zsh/Doc/help')),
    'libc-locales': ('https://github.com/darlinghq/darling-Libc.git',
                     ('darling/assets/locale',)),
    'curl-manuals': ('https://github.com/darlinghq/darling-curl.git',
                     ('curl/docs/libcurl',)),
    'groff-static': ('https://github.com/darlinghq/darling-groff.git',
                     ('gen/usr',)),
    'file-magic': ('https://github.com/darlinghq/darling-file.git',
                   ('file/magic/Magdir',)),
    # The producer lists each manual explicitly; unrelated documentation is
    # not a selected tree and does not become installed guest metadata.
    'pcre-manuals': ('https://github.com/darlinghq/darling-pcre.git', ()),
    'system-resources': ('https://github.com/darlinghq/darling-files.git',
                         ('Library', 'System', 'usr')),
    'certificate-resources': ('https://github.com/darlinghq/darling-openssl_certificates.git',
                              ('certs', 'security-bundle-resources')),
    'shell-manuals': ('https://github.com/darlinghq/darling-shell_cmds.git', ()),
    'file-command-manuals': ('https://github.com/darlinghq/darling-file_cmds.git', ()),
    'text-manuals': ('https://github.com/darlinghq/darling-text_cmds.git', ()),
    'misc-manuals': ('https://github.com/darlinghq/darling-misc_cmds.git', ()),
}
COMMAND_MANUAL_ANCESTORS = {
    'shell-manuals': ['usr/share/man/man8'],
    'file-command-manuals': ['usr/share/man/man7', 'usr/share/man/man8'],
    'text-manuals': ['usr/share/man/man6'],
    'misc-manuals': [],
}
MISC_ALIASES = [{'path': 'usr/share/man/man1/cal.1', 'target': 'ncal.1'}]
# This is explicit guest executable policy for the pinned static-content
# producer. Git and native mode bits never select guest permissions.
GROFF_EXECUTABLES = {
    'usr/bin/afmtodit', 'usr/bin/gdiffmk', 'usr/bin/grog', 'usr/bin/groffer',
    'usr/bin/mmroff', 'usr/bin/neqn', 'usr/bin/nroff',
    'usr/lib/groff/groffer/groffer2.sh',
    'usr/share/groff/1.19.2/font/devdvi/generate/CompileFonts',
    'usr/share/groff/1.19.2/font/devps/generate/afmname',
    'usr/share/groff/1.19.2/font/devps/generate/symbol.sed',
}
GROFF_ALIASES = [
    {'path': 'usr/share/man/man1/pre-grohtml.1', 'target': 'grohtml.1'},
    {'path': 'usr/share/man/man1/post-grohtml.1', 'target': 'grohtml.1'},
    {'path': 'usr/share/man/man7/mdoc.7', 'target': 'groff_mdoc.7'},
]
BASE_ANCESTORS = ['usr', 'usr/share', 'usr/share/man', 'usr/share/man/man1']
MANUAL_ANCESTORS = BASE_ANCESTORS + ['usr/share/man/man3', 'usr/share/man/man5', 'usr/share/man/man7']
SYSTEM_ANCESTORS = ['Library', 'System', 'System/Library', 'usr', 'usr/share',
                    'usr/share/man', 'usr/share/man/man5', 'usr/share/man/man7', 'usr/share/man/man8']
# The bound public hierarchy.osx and Default/Makefile author these restrictive
# template modes. Neither Git modes nor the producer's native copy modes select
# this policy. The private/etc and private/var producer remains outside it.
SYSTEM_DEFAULT_ROOT = 'System/Library/DirectoryServices/DefaultLocalDB/Default'
SYSTEM_DEFAULT_CHILDREN = {SYSTEM_DEFAULT_ROOT + '/' + name
                           for name in ('aliases', 'computers', 'groups', 'networks', 'users')}
CERTIFICATE_DIRECTORY = 'System/Library/OpenSSL/certs'
CERTIFICATE_BUNDLE = 'System/Library/Security/Certificates.bundle'
CERTIFICATE_CONTENTS = CERTIFICATE_BUNDLE + '/Contents'
CERTIFICATE_RESOURCES = CERTIFICATE_CONTENTS + '/Resources'
CERTIFICATE_DIRECTORIES = {
    'System/Library/OpenSSL', CERTIFICATE_DIRECTORY, 'System/Library/Security',
    CERTIFICATE_BUNDLE, CERTIFICATE_CONTENTS, CERTIFICATE_RESOURCES,
}
CERTIFICATE_COPIES = {
    **{CERTIFICATE_RESOURCES + '/' + name: 'security-bundle-resources/' + name
       for name in ('Allowed.plist', 'AppleESCertificates.plist', 'AssetVersion.plist',
                    'Blocked.plist', 'GrayListedKeys.plist')},
    **{CERTIFICATE_CONTENTS + '/' + name: 'security-bundle-resources/' + name
       for name in ('Info.plist', 'version.plist')},
}
CERTIFICATE_GENERATED = {
    CERTIFICATE_RESOURCES + '/certsIndex.data': 'scripts/generate-ca-bundle.py',
    CERTIFICATE_RESOURCES + '/certsTable.data': 'scripts/generate-ca-bundle.py',
    CERTIFICATE_RESOURCES + '/EVRoots.plist': 'security-bundle-resources/EVRoots.json',
}


def authored_mode(family, name, kind):
    if family == 'groff-static' and name in GROFF_EXECUTABLES:
        require(kind == 'file', 'invalid explicit executable policy')
        return '0755'
    if family == 'system-resources':
        if name == SYSTEM_DEFAULT_ROOT or name in SYSTEM_DEFAULT_CHILDREN:
            require(kind == 'directory', 'invalid explicit directory mode policy')
            return '0700'
        if name.rpartition('/')[0] in SYSTEM_DEFAULT_CHILDREN and name.endswith('.plist'):
            require(kind == 'file', 'invalid explicit template mode policy')
            return '0600'
    return None


class InvalidSource(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise InvalidSource(message)


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'duplicate inventory field: ' + key)
        result[key] = value
    return result


def text(value, maximum=4095):
    return isinstance(value, str) and 0 < len(value.encode()) <= maximum and all(32 <= ord(c) <= 126 for c in value)


def path(value, root=False):
    return ((root and value == '') or
            (text(value) and '\\' not in value and len(value.split('/')) <= 64
             and all(part not in ('', '.', '..') for part in value.split('/'))))


def digest(value, count):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{' + str(count) + '}', value) is not None


def component(value):
    return isinstance(value, str) and re.fullmatch('[A-Za-z0-9_.+-]+', value) is not None and len(value) <= 128


def observation(value):
    return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns)


def read_regular(name, directory=None, maximum=LIMIT):
    descriptor = os.open(name, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= maximum,
                'source is not a bounded regular file: ' + str(name))
        chunks, used = [], 0
        while True:
            part = os.read(descriptor, min(65536, maximum - used + 1))
            if not part:
                break
            used += len(part)
            require(used <= maximum, 'source exceeds its byte bound')
            chunks.append(part)
        require(observation(before) == observation(os.fstat(descriptor)) and used == before.st_size,
                'source changed during verification: ' + str(name))
        return b''.join(chunks)
    finally:
        os.close(descriptor)


def source_entry(entry, *, root=False):
    require(isinstance(entry, dict) and entry.get('type') in POLICY, 'unsupported source kind')
    kind = entry['type']
    fields = {'path', 'type'}
    if kind != 'directory':
        fields |= {'git_mode', 'git_blob', 'sha256', 'size'}
    if kind == 'symlink':
        fields.add('target')
    require(set(entry) == fields and path(entry['path'], root=root and kind == 'directory'),
            'invalid source entry fields or path')
    if kind != 'directory':
        require(entry['git_mode'] in (('120000',) if kind == 'symlink' else ('100644', '100755'))
                and digest(entry['git_blob'], 40) and digest(entry['sha256'], 64)
                and type(entry['size']) is int and 0 <= entry['size'] <= SOURCE_LIMIT,
                'invalid source object binding')
    if kind == 'symlink':
        require(text(entry['target']) and len(entry['target'].encode()) == entry['size'], 'invalid literal source link')


def verify_tree_contract(tree):
    require(isinstance(tree, dict) and set(tree) == {'path', 'git_tree', 'entries'}
            and path(tree['path']) and digest(tree['git_tree'], 40)
            and isinstance(tree['entries'], list) and 0 < len(tree['entries']) <= ENTRY_LIMIT,
            'invalid selected tree')
    entries = {}
    for entry in tree['entries']:
        source_entry(entry, root=True)
        require(entry['path'] not in entries, 'duplicate tree source path')
        entries[entry['path']] = entry
    require(entries.get('') == {'path': '', 'type': 'directory'}, 'tree needs its explicit root')
    children = {name: [] for name, entry in entries.items() if entry['type'] == 'directory'}
    for name, entry in entries.items():
        if not name:
            continue
        parent, _, leaf = name.rpartition('/')
        require(parent in children, 'tree lacks a directory ancestor')
        children[parent].append((leaf, name, entry['type']))
    objects = {}
    for directory in sorted(children, key=lambda name: (name.count('/'), len(name)), reverse=True):
        body = bytearray()
        for leaf, name, kind in sorted(children[directory], key=lambda item: (item[0] + ('/' if item[2] == 'directory' else '')).encode()):
            mode = '40000' if kind == 'directory' else entries[name]['git_mode']
            oid = objects[name] if kind == 'directory' else entries[name]['git_blob']
            body.extend(mode.encode() + b' ' + leaf.encode() + b'\0' + bytes.fromhex(oid))
        objects[directory] = hashlib.sha1(b'tree ' + str(len(body)).encode() + b'\0' + body).hexdigest()
    require(objects[''] == tree['git_tree'], 'inventory does not reproduce its committed tree')
    return entries, children


def load_inventory(filename, family):
    value = json.loads(read_regular(filename), object_pairs_hook=unique_pairs)
    fields = {'format', 'kind', 'family', 'source_repository', 'source_commit', 'policy',
              'trees', 'inputs', 'outputs', 'excluded_sources', 'existing_ancestors', 'alias_rule'}
    require(isinstance(value, dict) and set(value) == fields, 'inventory fields differ')
    require(type(value['format']) is int and value['format'] == 1
            and value['kind'] == 'darling-resource-source-inventory' and value['family'] == family
            and family in FAMILIES, 'unsupported inventory family or format')
    repository, roots = FAMILIES[family]
    require(value['source_repository'] == repository and digest(value['source_commit'], 40), 'invalid source provenance')
    require(value['policy'] == POLICY and all(type(value['policy'][kind][key]) is int
            for kind in POLICY for key in ('uid', 'gid')), 'unexpected resource policy')
    require(isinstance(value['trees'], list) and [tree.get('path') for tree in value['trees']] == list(roots),
            'selected source roots differ')
    sources, trees, selected = {}, [], set()
    for tree in value['trees']:
        entries, children = verify_tree_contract(tree)
        trees.append((tree, entries, children))
        for relative, entry in entries.items():
            name = tree['path'] + ('/' + relative if relative else '')
            require(name not in sources, 'overlapping source scopes')
            sources[name] = entry
            if entry['type'] != 'directory':
                selected.add(name)
    require(isinstance(value['inputs'], list), 'invalid bound inputs')
    for entry in value['inputs']:
        source_entry(entry)
        name = entry['path']
        require(entry['type'] == 'file' and name not in sources
                and not any(name == root or name.startswith(root + '/') for root in roots),
                'duplicate or overlapping bound source')
        sources[name] = entry
    require(0 < len(sources) <= ENTRY_LIMIT and sum(entry.get('size', 0) for entry in sources.values()) <= TOTAL_LIMIT,
            'source inventory exceeds its bound')
    exclusions = value['excluded_sources']
    expected_exclusions = ['zsh/Doc/help/.cvsignore', 'zsh/Doc/help/.distfiles'] if family == 'zsh-shared' else []
    if family == 'curl-manuals':
        # The pinned producer selects exactly the two .3 globs. Check their
        # exclusions against the explicitly recorded source tree, not a
        # filesystem walk that could grant metadata to new files.
        expected_exclusions = sorted(name for name in selected if not (
            sources[name]['type'] == 'file' and name.endswith('.3')
            and name.rpartition('/')[0] in ('curl/docs/libcurl', 'curl/docs/libcurl/opts')))
    if family == 'system-resources':
        expected_exclusions = sorted(name for name in selected if
            name.rpartition('/')[2] == 'Makefile' or
            (name.startswith('System/') and name.endswith('.py')) or
            (name.startswith('usr/') and name.rpartition('/')[2] == 'firmlinks'))
    require(exclusions == expected_exclusions and all(name in selected for name in exclusions), 'invalid explicit exclusions')
    ancestors = value['existing_ancestors']
    expected_ancestors = MANUAL_ANCESTORS if family in ('curl-manuals', 'groff-static', 'file-magic', 'pcre-manuals') else BASE_ANCESTORS
    if family == 'groff-static':
        expected_ancestors = expected_ancestors + ['usr/bin', 'usr/lib']
    if family == 'system-resources':
        expected_ancestors = SYSTEM_ANCESTORS
    if family == 'certificate-resources':
        expected_ancestors = ['System', 'System/Library']
    if family in COMMAND_MANUAL_ANCESTORS:
        expected_ancestors = BASE_ANCESTORS + COMMAND_MANUAL_ANCESTORS[family]
    require(ancestors == expected_ancestors, 'unknown shared ancestor policy')
    alias_rule = value['alias_rule']
    expected_alias = {'source': 'zsh/Doc/help.txt', 'destination': 'usr/share/zsh/5.7.1/help'} if family == 'zsh-shared' else None
    if family == 'groff-static':
        # These literal aliases are bound to the exact CMake producer input.
        # The actual-producer test exercises its unchanged InstallSymlink calls.
        expected_alias = {'source': 'CMakeLists.txt', 'aliases': GROFF_ALIASES}
    if family == 'certificate-resources':
        expected_alias = {'source': 'CMakeLists.txt', 'kind': 'openssl-subject-hash-old',
                          'destination': CERTIFICATE_DIRECTORY}
    if family == 'misc-manuals':
        expected_alias = {'source': 'CMakeLists.txt', 'aliases': MISC_ALIASES}
    require(alias_rule == expected_alias, 'unsupported alias producer')
    outputs = value['outputs']
    require(isinstance(outputs, list) and 0 < len(outputs) <= ENTRY_LIMIT, 'output count exceeds its bound')
    names, used = {}, set()
    for entry in outputs:
        require(isinstance(entry, dict) and entry.get('type') in POLICY, 'unsupported output kind')
        kind = entry['type']
        fields = {'path', 'type'} | ({'source'} if kind != 'directory' else set())
        if kind == 'symlink':
            fields.add('target')
        if 'alias' in entry:
            fields.add('alias')
        if 'mode' in entry:
            fields.add('mode')
        if 'generated' in entry:
            fields.add('generated')
            require(family == 'certificate-resources' and entry['generated'] is True
                    and kind == 'file' and 'alias' not in entry, 'invalid generated resource')
        require(set(entry) == fields and path(entry['path']) and entry['path'] not in names
                and entry['path'] not in ancestors, 'invalid or duplicate output path')
        override = authored_mode(family, entry['path'], kind)
        require(('mode' in entry) == (override is not None) and
                (override is None or entry['mode'] == override), 'invalid explicit mode policy')
        names[entry['path']] = entry
        if kind != 'directory':
            require(entry['source'] in sources, 'output lacks a bound source')
            source = sources[entry['source']]
            if 'alias' in entry:
                require(entry['alias'] is True and kind == 'symlink' and alias_rule is not None
                        and (family == 'certificate-resources' or entry['source'] == alias_rule['source'])
                        and source['type'] == 'file'
                        and text(entry['target']), 'invalid generated alias')
            else:
                require(source['type'] == kind, 'output/source kind differs')
                if kind == 'symlink':
                    require(entry['target'] == source['target'], 'literal link mapping differs')
                used.add(entry['source'])
    if family == 'system-resources':
        # DIRECTORY copies retain the selected source names exactly. Bind all
        # copied directories too, while reusing already-authored core parents.
        copied = {name: source for name, source in sources.items()
                  if any(name == root or name.startswith(root + '/') for root in roots)
                  and name not in ancestors and name not in exclusions}
        require(set(names) == set(copied) and all(
                entry['type'] == copied[name]['type'] and
                (entry['type'] == 'directory' or entry['source'] == name)
                for name, entry in names.items()), 'system resource copy mapping differs')
    if family == 'groff-static':
        require(GROFF_EXECUTABLES <= set(names), 'missing explicit executable output')
        actual_aliases = {entry['path']: entry['target'] for entry in outputs if entry.get('alias')}
        require(actual_aliases == {entry['path']: entry['target'] for entry in GROFF_ALIASES},
                'authored aliases differ from the bound producer')
    if family == 'certificate-resources':
        verify_certificate_mapping(value, sources, names)
    if family in COMMAND_MANUAL_ANCESTORS:
        manual_sources = {name for name in sources if re.search(r'\.[1-8]$', name)}
        expected = {}
        for name in manual_sources:
            require(sources[name]['type'] == 'file', 'manual source kind differs')
            destination = 'usr/share/man/man' + name[-1] + '/' + name.rpartition('/')[2]
            require(destination not in expected, 'duplicate manual basename')
            expected[destination] = {'path': destination, 'type': 'file', 'source': name}
        if family == 'misc-manuals':
            expected.update((alias['path'], {'path': alias['path'], 'type': 'symlink',
                            'source': 'CMakeLists.txt', 'target': alias['target'], 'alias': True})
                            for alias in MISC_ALIASES)
        require(manual_sources and names == expected, 'command manual copy mapping differs')
    require(selected == (used & selected) | set(exclusions) and not used.intersection(exclusions),
            'selected source output mapping is incomplete')
    for name in names:
        parent = name.rpartition('/')[0]
        require(parent in ancestors or (parent in names and names[parent]['type'] == 'directory'),
                'output lacks an authored directory ancestor')
    return value, sources, trees


def verify_certificate_mapping(inventory, sources, names):
    """Bind the existing producer's output names without copying its generator."""
    require({entry['path'] for entry in inventory['inputs']} ==
            {'CMakeLists.txt', 'scripts/generate-ca-bundle.py'}, 'certificate producer inputs differ')
    certificates = {name for name in sources if name.startswith('certs/')}
    require(certificates and all(sources[name]['type'] == 'file' and name.count('/') == 1
                                and name.endswith('.crt') for name in certificates),
            'certificate source membership differs')
    copies = {CERTIFICATE_DIRECTORY + '/' + name.split('/')[1]: name for name in certificates}
    copies.update(CERTIFICATE_COPIES)
    expected = {name: {'path': name, 'type': 'directory'} for name in CERTIFICATE_DIRECTORIES}
    expected.update((name, {'path': name, 'type': 'file', 'source': source})
                    for name, source in copies.items())
    expected.update((name, {'path': name, 'type': 'file', 'source': source, 'generated': True})
                    for name, source in CERTIFICATE_GENERATED.items())
    actual = {name: entry for name, entry in names.items() if not entry.get('alias')}
    require(actual == expected, 'certificate resource copy mapping differs')
    aliases = [entry for entry in names.values() if entry.get('alias')]
    require(len(aliases) == len(certificates) and {entry['source'] for entry in aliases} == certificates
            and all(entry['path'].rpartition('/')[0] == CERTIFICATE_DIRECTORY
                    and re.fullmatch('[0-9a-f]{8}\\.[0-9]+', entry['path'].rpartition('/')[2])
                    and entry['target'] == entry['source'].split('/')[1] for entry in aliases),
            'certificate alias mapping differs')


def open_directory(root, name):
    descriptor = os.dup(root)
    try:
        for part in name.split('/') if name else ():
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
        return descriptor
    except BaseException:
        os.close(descriptor)
        raise


def verify_leaf(directory, name, entry):
    if entry['type'] == 'file':
        data = read_regular(name, directory, maximum=entry['size'])
    else:
        before = os.stat(name, dir_fd=directory, follow_symlinks=False)
        require(stat.S_ISLNK(before.st_mode), 'expected a literal source link: ' + name)
        data = os.readlink(name, dir_fd=directory).encode()
        require(observation(before) == observation(os.stat(name, dir_fd=directory, follow_symlinks=False)),
                'source link changed during verification')
        require(data == entry['target'].encode(), 'literal source link differs: ' + name)
    require(len(data) == entry['size'] and hashlib.sha256(data).hexdigest() == entry['sha256'],
            'source bytes differ: ' + name)
    require(hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest() == entry['git_blob'],
            'source blob differs: ' + name)
    return data


def verify(source, inventory, sources, trees):
    root = os.open(source, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW)
    aliases = None
    certificate_hashes = {}
    try:
        for entry in inventory['inputs']:
            parent, _, name = entry['path'].rpartition('/')
            directory = open_directory(root, parent)
            try:
                data = verify_leaf(directory, name, entry)
                if inventory['alias_rule'] and entry['path'] == inventory['alias_rule']['source']:
                    aliases = data
            finally:
                os.close(directory)
        for tree, entries, children in trees:
            base = open_directory(root, tree['path'])
            try:
                def visit(directory, relative):
                    expected = {leaf: (name, kind) for leaf, name, kind in children[relative]}
                    # Reject any unknown child before opening it or recursing.
                    require(set(os.listdir(directory)) == set(expected), 'source tree membership differs: ' + tree['path'] + '/' + relative)
                    for leaf, (name, kind) in expected.items():
                        if kind == 'directory':
                            child = open_directory(directory, leaf)
                            try:
                                visit(child, name)
                            finally:
                                os.close(child)
                        else:
                            data = verify_leaf(directory, leaf, entries[name])
                            if inventory['family'] == 'certificate-resources' and tree['path'] == 'certs':
                                # Use the same public command contract as the
                                # unchanged producer, on already-verified bytes.
                                result = subprocess.run(['openssl', 'x509', '-noout', '-subject_hash_old'],
                                                        input=data, stdout=subprocess.PIPE,
                                                        stderr=subprocess.PIPE, timeout=10)
                                require(result.returncode == 0 and re.fullmatch(b'[0-9a-f]{8}\n', result.stdout),
                                        'certificate subject hash command failed')
                                certificate_hashes['certs/' + name] = result.stdout.decode().strip()
                visit(base, '')
            finally:
                os.close(base)
    finally:
        os.close(root)
    if inventory['family'] == 'zsh-shared':
        require(aliases is not None, 'alias producer is not bound')
        expected = {}
        for row in aliases.decode().splitlines():
            if not row:
                continue
            fields = row.split(' ')
            require(len(fields) == 2 and all(path(field) and '/' not in field for field in fields), 'invalid alias producer row')
            target, name = fields
            guest = inventory['alias_rule']['destination'] + '/' + name
            require(guest not in expected, 'duplicate alias producer row')
            expected[guest] = target
        actual = {entry['path']: entry['target'] for entry in inventory['outputs'] if entry.get('alias')}
        require(actual == expected, 'authored aliases differ from the bound producer')
    if inventory['family'] == 'certificate-resources':
        # CMake GLOB is lexically ordered for the bound producer's minimum
        # version. Collision suffixes follow that existing producer order.
        expected, counts = {}, {}
        for name, subject in sorted(certificate_hashes.items()):
            suffix = counts.get(subject, 0)
            counts[subject] = suffix + 1
            expected[CERTIFICATE_DIRECTORY + '/' + subject + '.' + str(suffix)] = (name, name.split('/')[1])
        actual = {entry['path']: (entry['source'], entry['target']) for entry in inventory['outputs'] if entry.get('alias')}
        require(actual == expected, 'certificate subject hash aliases differ from the bound producer')


def verify_generated(directory, inventory, sources):
    """Check the whole generated namespace before the producer's install.

    Copied plist bytes are source-bound. The three generated data files are
    bounded regular objects whose semantics remain the existing generator's
    responsibility; the complete-image publisher binds their actual payloads.
    No new pathname receives policy from an observed build output.
    """
    require(inventory['family'] == 'certificate-resources', 'unsupported generated resource family')
    expected = {'': {'type': 'directory'}}
    for entry in inventory['outputs']:
        if entry.get('alias'):
            expected[entry['path'].rpartition('/')[2]] = entry
        elif entry['path'] == CERTIFICATE_BUNDLE or entry['path'].startswith(CERTIFICATE_BUNDLE + '/'):
            expected[entry['path'].removeprefix('System/Library/Security/')] = entry
    children = {name: {} for name, entry in expected.items() if entry['type'] == 'directory'}
    for name, entry in expected.items():
        if name:
            parent, _, leaf = name.rpartition('/')
            children[parent][leaf] = (name, entry)
    used = 0
    root = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        def visit(descriptor, relative):
            nonlocal used
            require(set(os.listdir(descriptor)) == set(children[relative]),
                    'generated resource membership differs: ' + relative)
            for leaf, (name, entry) in children[relative].items():
                if entry['type'] == 'directory':
                    child = open_directory(descriptor, leaf)
                    try:
                        visit(child, name)
                    finally:
                        os.close(child)
                elif entry['type'] == 'symlink':
                    value = os.stat(leaf, dir_fd=descriptor, follow_symlinks=False)
                    require(stat.S_ISLNK(value.st_mode)
                            and os.readlink(leaf, dir_fd=descriptor) == entry['target']
                            and observation(value) == observation(os.stat(leaf, dir_fd=descriptor, follow_symlinks=False)),
                            'generated resource alias differs: ' + name)
                else:
                    bound = None if entry.get('generated') else sources[entry['source']]
                    data = read_regular(leaf, descriptor, maximum=SOURCE_LIMIT if bound is None else bound['size'])
                    used += len(data)
                    require(used <= TOTAL_LIMIT, 'generated resources exceed their byte bound')
                    if bound is not None:
                        require(len(data) == bound['size'] and hashlib.sha256(data).hexdigest() == bound['sha256'],
                                'generated resource copy differs: ' + name)
        visit(root, '')
    finally:
        os.close(root)


def literal(value):
    equals = ''
    while (']' + equals + ']') in (value + ']' + equals):
        equals += '='
    return '[' + equals + '[' + value + ']' + equals + ']'


def declarations(inventory, selected_component):
    require(component(selected_component), 'invalid installation component')
    lines = ['# Authored resource policy, emitted only after source verification.']
    for entry in inventory['outputs']:
        policy = inventory['policy'][entry['type']]
        line = ('darling_declare_guest_metadata(PATH ' + literal(entry['path']) + ' TYPE ' + entry['type']
                + ' UID ' + str(policy['uid']) + ' GID ' + str(policy['gid']) + ' MODE ' + entry.get('mode', policy['mode'])
                + ' COMPONENT ' + literal(selected_component))
        if entry['type'] == 'symlink':
            line += ' TARGET ' + literal(entry['target'])
        lines.append(line + ')')
    return '\n'.join(lines) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, required=True)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--family', choices=sorted(FAMILIES), required=True)
    parser.add_argument('--component', required=True)
    parser.add_argument('--emit-cmake', type=Path)
    parser.add_argument('--generated-root', type=Path)
    args = parser.parse_args()
    require(component(args.component), 'invalid installation component')
    inventory, sources, trees = load_inventory(args.inventory, args.family)
    verify(args.source_root, inventory, sources, trees)
    if args.generated_root:
        verify_generated(args.generated_root, inventory, sources)
    if args.emit_cmake:
        args.emit_cmake.write_text(declarations(inventory, args.component))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (InvalidSource, OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError) as error:
        print('Resource source inventory: ' + str(error), file=sys.stderr)
        sys.exit(1)
