#!/usr/bin/env python3
"""Project a real, inspected Debian candidate set without installing it.

Archive-derived expectations are distinct from an observed runtime receipt.
Native dependency resolution, a previous baseline and guest lifecycle evidence
are deliberately not supplied by these format and package-relationship checks.
"""
import re
import struct
import subprocess

import manifest

DPKG = '/usr/bin/dpkg'
NATIVE_FILES = {
    'usr/bin/darling': 0o4755,
    'usr/bin/darlingserver': 0o755,
    **{'usr/' + path: 0o755 for path in manifest.LOADER_PATHS},
    'usr/libexec/darling/Library/Developer/DarlingCLT/usr/bin/ld': 0o755,
}
MAX_LINKS = 40
MAX_COMPONENTS = 256
MAX_PATH_BYTES = 4096


def identity(archive):
    fields = archive['control']
    return {'package': fields['package'], 'version': fields['version'],
            'architecture': fields['architecture'], 'archive_sha256': archive['sha256'],
            'archive_size': archive['size'], 'archive_path': archive['path']}


def relationships(value):
    """Binary relationship grammar; unsupported source-only restrictions fail."""
    if not value.strip():
        return []
    clauses = []
    for text in value.split(','):
        alternatives = []
        for alternative in text.split('|'):
            match = re.fullmatch(r'\s*([a-z0-9][a-z0-9+.-]+)(?::([a-z0-9][a-z0-9-]*))?'
                r'\s*(?:\(\s*(<<|<=|=|>=|>>)\s*([0-9][A-Za-z0-9.+:~\-]*)\s*\))?\s*', alternative)
            if not match:
                raise ValueError('Unsupported binary package relationship: ' + alternative)
            alternatives.append({'package': match[1], 'architecture': match[2],
                                 'operator': match[3], 'version': match[4]})
        clauses.append({'text': text.strip(), 'alternatives': alternatives})
    return clauses


def satisfies(relation, archive):
    fields = archive['control']
    qualifier = relation['architecture']
    # This candidate is a native amd64 build, not a cross/Multi-Arch solver.
    if qualifier not in (None, 'native', 'amd64'):
        raise ValueError('Unsupported candidate architecture qualifier: ' + str(qualifier))
    if fields['architecture'] not in ('all', 'amd64'):
        return False
    if not relation['operator']:
        return True
    result = subprocess.run([DPKG, '--compare-versions', fields['version'],
                             relation['operator'], relation['version']],
                            stdin=subprocess.DEVNULL, capture_output=True, timeout=10)
    if result.returncode not in (0, 1):
        raise ValueError('Native Debian version comparison failed')
    return result.returncode == 0


def cli_closure(packages):
    """Resolve only concrete candidate Depends/Pre-Depends, retaining externals."""
    selected, pending, edges, external = set(), ['darling-cli'], [], []
    while pending:
        name = pending.pop(0)
        if name in selected:
            continue
        if name not in packages:
            raise ValueError('CLI dependency is absent from the candidate set: ' + name)
        selected.add(name)
        fields = packages[name]['control']
        for field in ('pre-depends', 'depends'):
            for clause in relationships(fields.get(field, '')):
                options = clause['alternatives']
                internal = [item for item in options if item['package'] in packages or
                            item['package'] == 'darling' or item['package'].startswith('darling-')]
                if not internal:
                    external.append(dict(clause, package=name, field=field))
                    continue
                if len(internal) != len(options):
                    raise ValueError('Candidate/external dependency alternatives need native resolution: '
                                     + clause['text'])
                matches = [item for item in internal if item['package'] in packages and
                           satisfies(item, packages[item['package']])]
                if len(matches) != 1:
                    raise ValueError('Missing or ambiguous candidate dependency: ' + clause['text'])
                target = matches[0]['package']
                edges.append(dict(clause, package=name, field=field, selected_package=target))
                pending.append(target)
    if not {'darling-core', 'darling-core-native'}.issubset(selected):
        raise ValueError('The CLI closure must include its core and native core packages')
    version = packages['darling-core']['control']['version']
    if not any(edge['package'] == 'darling-core' and edge['selected_package'] == 'darling-core-native'
               and edge['alternatives'] == [{'package': 'darling-core-native', 'architecture': None,
                                             'operator': '=', 'version': version}] for edge in edges):
        raise ValueError('darling-core must require the exact native core source version')
    # The baseline core owns the launcher, server and loader. Match the
    # versioned transfer in debian/control before planning an upgrade.
    native = packages['darling-core-native']['control']
    for field in ('breaks', 'replaces'):
        transfers = [clause['alternatives'] for clause in relationships(native.get(field, ''))
                     if any(item['package'] == 'darling-core' for item in clause['alternatives'])]
        if transfers != [[{'package': 'darling-core', 'architecture': None,
                           'operator': '<<', 'version': version}]]:
            raise ValueError(f'Invalid native core split: expected {field} darling-core (<< {version})')
    conflicts = []
    for name, archive in sorted(packages.items()):
        for field in ('conflicts', 'breaks'):
            for clause in relationships(archive['control'].get(field, '')):
                if len(clause['alternatives']) != 1:
                    raise ValueError('Conflicts/Breaks cannot contain alternatives')
                relation = clause['alternatives'][0]
                target = relation['package']
                if target == name:
                    continue  # Debian permits self-conflicts for providers.
                if target in packages and satisfies(relation, packages[target]):
                    if name in selected and target in selected:
                        raise ValueError('CLI dependency closure has a package conflict: '
                                         + name + ' ' + field + ' ' + target)
                    conflicts.append({'package': name, 'field': field, 'target': target,
                                      'relationship': clause['text'], 'both_selected': False})
    return {'root': 'darling-cli', 'packages': [identity(packages[name]) for name in sorted(selected)],
            'edges': edges, 'external_dependencies': external,
            'excluded_packages': [identity(packages[name]) for name in sorted(set(packages) - selected)],
            'excluded_conflicts': conflicts, 'native_dependency_resolution_qualified': False,
            'scope': 'concrete candidate Depends/Pre-Depends only; external dependencies require the native resolver'}


def normalized_target(parent, target):
    if not target or any(character in target for character in '\\\0\n\r'):
        raise ValueError('Unsafe packaged runtime symlink target')
    parts = [] if target.startswith('/') else parent.split('/')
    named_component = False
    for part in target.split('/'):
        if part in ('', '.'):
            continue
        if part == '..':
            # Do not lexically erase an uninspected intermediate component:
            # missing/../file and alias/../file need actual VFS semantics.
            if named_component:
                raise ValueError('Packaged runtime link has nonleading parent traversal')
            if not parts:
                raise ValueError('Packaged runtime link escapes the package root')
            parts.pop()
        else:
            parts.append(part)
            named_component = True
    path = '/'.join(parts)
    if (not parts or parts[0] != 'usr' or len(parts) > MAX_COMPONENTS or
            len(path.encode()) > MAX_PATH_BYTES):
        raise ValueError('Packaged runtime link escapes or exceeds the /usr projection')
    return path


def resolve_runtime(packages, requested):
    """Resolve entirely in archive inventories; links may not borrow a package."""
    path, links, visited, link_owners = requested, [], set(), set()
    while True:
        if path in visited or len(links) > MAX_LINKS:
            raise ValueError('Packaged runtime link cycle or traversal bound exceeded')
        visited.add(path)
        parts = path.split('/')
        if (parts[0] != 'usr' or any(part in ('', '.', '..') for part in parts) or
                len(parts) > MAX_COMPONENTS or len(path.encode()) > MAX_PATH_BYTES):
            raise ValueError('Invalid packaged runtime path')
        redirected = False
        for index in range(len(parts)):
            name = '/'.join(parts[:index + 1])
            owners = [(package, archive['members'][name]) for package, archive in packages.items()
                      if name in archive['members']]
            if not owners:
                raise ValueError('Missing packaged runtime object or ancestor: ' + name)
            if all(value['kind'] == 'directory' for unused, value in owners):
                expected = {'kind': 'directory', 'uid': 0, 'gid': 0, 'mode': 0o755}
                if index == len(parts) - 1 or any(value != expected for unused, value in owners):
                    raise ValueError('Conflicting packaged runtime directory metadata: ' + name)
                continue
            if len(owners) != 1:
                raise ValueError('Competing packaged runtime owners: ' + name)
            owner, value = owners[0]
            if (value['uid'], value['gid']) != (0, 0):
                raise ValueError('Packaged runtime object is not root-owned: ' + name)
            if value['kind'] in ('symlink', 'hardlink'):
                if value['kind'] == 'hardlink' and index != len(parts) - 1:
                    raise ValueError('Packaged runtime hard link is a non-directory ancestor')
                if value['kind'] == 'symlink' and value['mode'] != 0o777:
                    raise ValueError('Unsupported packaged runtime symlink mode')
                target = (normalized_target('/'.join(parts[:index]), value['target'])
                          if value['kind'] == 'symlink' else value['target'])
                links.append({'path': name, 'kind': value['kind'], 'target': value['target'],
                              'package': owner, 'archive_sha256': packages[owner]['sha256']})
                link_owners.add(owner)
                path = '/'.join([target, *parts[index + 1:]])
                redirected = True
                break
            if value['kind'] != 'file' or index != len(parts) - 1:
                raise ValueError('Packaged runtime object is not a regular file: ' + name)
            if link_owners - {owner}:
                raise ValueError('Packaged runtime link target belongs to another package')
            if value['mode'] & 0o022:
                raise ValueError('Packaged runtime file is group/world writable: ' + name)
            return {'path': '/' + requested, 'resolved_path': '/' + name,
                    'package': owner, 'archive_sha256': packages[owner]['sha256'],
                    'package_version': packages[owner]['control']['version'], 'links': links,
                    'file': value}
        if not redirected:
            raise ValueError('Packaged runtime path has no terminal file')


def native_elf(value):
    """Check the public ELF64 header, not instruction bytes or executability."""
    header = bytes.fromhex(value.get('header64', ''))
    if (len(header) != 64 or header[:7] != b'\x7fELF\x02\x01\x01' or
            header[7] not in (0, 3) or header[8] != 0):
        raise ValueError('Expected an ELF64 little-endian native amd64 image')
    kind, machine, version, entry, phoff, unused, flags, size, phsize, phcount, *_ = \
        struct.unpack('<HHIQQQIHHHHHH', header[16:])
    if (machine != 62 or kind not in (2, 3) or version != 1 or flags != 0 or
            not entry or size != 64 or phsize != 56 or not 0 < phcount < 65535 or
            phoff < 64 or phoff + phsize * phcount > value['size']):
        raise ValueError('Native amd64 ELF architecture, type or header bounds differ')
    return {'class': 'ELF64', 'data': 'little-endian', 'machine': 'EM_X86_64',
            'type': 'ET_EXEC' if kind == 2 else 'ET_DYN', 'entry': entry,
            'program_header_count': phcount, 'execution_qualified': False}


def inspect(selected, archives, original, original_digest):
    packages = {item['control']['package']: item for item in archives}
    if len(packages) != len(archives):
        raise ValueError('Candidate package identities are ambiguous')
    if (original.get('format') != 1 or original.get('darling', {}).get('commit') != selected['source_sha'] or
            original_digest != selected['runtime_receipt_sha256']):
        raise ValueError('Candidate projection must bind the original source/runtime receipt')
    original_files = original.get('runtime', {}).get('files', {})
    if (not isinstance(original_files, dict) or not set(manifest.RUNTIME_FILES).issubset(original_files) or
            any(not re.fullmatch('[a-f0-9]{64}', value) for value in original_files.values())):
        raise ValueError('Original receipt omits or invalidates required runtime files')
    manifest.check_loaders(original_files)
    # The system phase also resolves dynamically selected modules and their
    # imports. Preserve the original receipt and reject conflicting observations.
    expected_files = original_files.copy()
    for path, digest in selected['runtime_dependencies'].items():
        if (not path.startswith('libexec/darling/') or not re.fullmatch('[a-f0-9]{64}', digest)
                or expected_files.setdefault(path, digest) != digest):
            raise ValueError('Invalid or conflicting delivery dependency: ' + path)
    if ('darling-core-native' not in packages or
            packages['darling-core-native']['control']['architecture'] != 'amd64'):
        raise ValueError('The actual amd64 darling-core-native archive is required')
    if 'darling-cli' not in packages:
        raise ValueError('The selected CLI archive is required')
    version = packages['darling-cli']['control']['version']
    for archive in archives:
        fields = archive['control']
        source = re.fullmatch(r'darling(?:\s*\(\s*([^\s()]+)\s*\))?',
                              fields.get('source', fields['package']))
        if (not source or (source[1] is not None and source[1] != version) or
                fields['version'] != version or fields['architecture'] not in ('amd64', 'all')):
            raise ValueError('Candidate archive source, version or native architecture differs')
        if fields.get('provides', '').strip():
            raise ValueError('Candidate virtual package providers require native resolution')
    closure = cli_closure(packages)
    selected_names = {item['package'] for item in closure['packages']}
    runtime_packages = {name: packages[name] for name in selected_names}
    if any(item['control']['architecture'] != 'all' for name, item in runtime_packages.items()
           if name != 'darling-core-native'):
        raise ValueError('The guest CLI closure must use architecture-all component packages')
    files, changed = {}, []
    for relative, original_hash in sorted(expected_files.items()):
        if (not relative or relative.startswith('/') or
                any(part in ('', '.', '..') for part in relative.split('/'))):
            raise ValueError('Invalid original runtime receipt path')
        path = 'usr/' + relative
        value = resolve_runtime(runtime_packages, path)
        if relative == 'libexec/darling' + manifest.SHELLSPAWN_PLIST:
            manifest.check_shellspawn_plist(original_hash, value['file']['sha256'])
        if path in NATIVE_FILES:
            if (value['package'] != 'darling-core-native' or value['file']['mode'] != NATIVE_FILES[path]):
                raise ValueError('Native runtime owner or executable/set-ID mode differs: ' + path)
            value['native_elf'] = native_elf(value['file'])
        value.update(original_sha256=original_hash, matches_original=value['file']['sha256'] == original_hash)
        if relative not in original_files:
            value['system_inventory_sha256'] = selected['system_inventory_sha256']
        if not value['matches_original']:
            changed.append(relative)
        files[relative] = value
    manifest.check_loaders({name: files[name]['file']['sha256'] for name in manifest.LOADER_PATHS})
    return {'format': 1, 'kind': 'darling-debian-candidate-set', 'source_package': 'darling',
            'source_sha': selected['source_sha'], 'version': version, 'native_architecture': 'amd64',
            'native_package': identity(packages['darling-core-native']), 'cli_closure': closure,
            'runtime_projection': {'format': 1, 'kind': 'archive-derived-runtime-expectation',
                'original_receipt_sha256': original_digest, 'files': files, 'differing_paths': changed,
                'all_files_match_original': not changed, 'observed_runtime': False,
                'runtime_qualified': False, 'prior_qualification_inherited': False,
                'ownership_scope': 'the concrete CLI dependency closure; excluded variants are not installed'},
            'baseline_supplied': False, 'package_manager_qualified': False, 'guest_execution': False}
