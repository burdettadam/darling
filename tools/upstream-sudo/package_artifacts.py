#!/usr/bin/env python3
"""Inspect real Debian archives against a prerequisite-qualified sudo selection.

This reads native dpkg tar streams without extracting or installing anything.
Successful inspection is artifact preparation, never guest/package lifecycle
qualification. The command-line path always revalidates the live selection.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading

sys.dont_write_bytecode = True
import package_producer as producer
import package_candidate as candidate
import delivery
import manifest

DPKG_DEB = '/usr/bin/dpkg-deb'
MAX_MEMBERS = 1000000
MAX_UNPACKED = 16 * 1024 ** 3
MAX_CONTROL = 4 * 1024 ** 2
MAX_GUEST_IMAGE = 64 * 1024 ** 2
GUEST_LIBRARIES = delivery.GUEST_LIBRARIES
CATALOG_PREFIX = 'usr/share/darling/guest-metadata/'
spec = importlib.util.spec_from_file_location('darling_metadata_payloads',
    Path(__file__).resolve().parents[2] / 'cmake/guest-metadata-payloads.py')
metadata = importlib.util.module_from_spec(spec)
spec.loader.exec_module(metadata)


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


def regular(path):
    if (not path.is_absolute() or path.resolve() != path or
            not stat.S_ISREG(path.lstat().st_mode)):
        raise ValueError('Expected a canonical regular file: ' + str(path))
    return path


def member_name(name, *, directory=False):
    if name.startswith('./'):
        name = name[2:]
    if directory:
        name = name.removesuffix('/')
    if directory and name in ('', '.'):
        return ''
    if (not name or name.startswith('/') or any(c in name for c in '\\\n\r\0') or
            any(part in ('', '.', '..') for part in name.split('/')) or
            str(PurePosixPath(name)) != name):
        raise ValueError('Unsafe or noncanonical archive member: ' + repr(name))
    return name


def deb_container(path):
    """Reject ambiguous ar containers before asking dpkg to decode their tar."""
    names = []
    with path.open('rb') as stream:
        if stream.read(8) != b'!<arch>\n':
            raise ValueError('Expected a Debian 2.0 ar archive')
        while True:
            header = stream.read(60)
            if not header:
                break
            if len(header) != 60 or header[58:] != b'`\n':
                raise ValueError('Malformed Debian ar header')
            name = header[:16].decode('ascii').strip().removesuffix('/')
            size_text = header[48:58].decode('ascii').strip()
            if not size_text.isdecimal() or name in names:
                raise ValueError('Duplicate or malformed Debian ar member')
            size = int(size_text)
            names.append(name)
            if name == 'debian-binary':
                if size != 4 or stream.read(size) != b'2.0\n':
                    raise ValueError('Unsupported Debian archive version')
            else:
                if size > path.stat().st_size - stream.tell():
                    raise ValueError('Truncated Debian ar member')
                stream.seek(size, 1)
            if size % 2 and stream.read(1) != b'\n':
                raise ValueError('Malformed Debian ar padding')
    if (len(names) != 3 or names[0] != 'debian-binary' or
            not re.fullmatch(r'control\.tar(?:\.(?:gz|xz|zst))?', names[1]) or
            not re.fullmatch(r'data\.tar(?:\.(?:gz|xz|zst))?', names[2])):
        raise ValueError('Expected one control and one data tar in an unsigned Debian 2.0 archive')


def guest_image(contents, guest):
    info = delivery.runtime_image(contents, guest)
    delivery.check_guest_identity(guest, info)
    loads = set(info['loads'])
    if loads.difference(GUEST_LIBRARIES):
        raise ValueError('Guest library outside the projected runtime: ' + guest)
    delivery.check_startup_loads(guest, loads)
    return dict(info, loads=sorted(loads))


def tar_entries(path, command, *, dpkg=DPKG_DEB, timeout=300, guest_paths=None, catalogs=None):
    entries, contents = {}, {}
    expired = threading.Event()
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen([dpkg, command, str(path)], stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=errors, start_new_session=True)

        def stop():
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

        def deadline():
            expired.set()
            stop()

        timer = threading.Timer(timeout, deadline)
        timer.daemon = True
        timer.start()
        try:
            total = 0
            with tarfile.open(fileobj=process.stdout, mode='r|') as archive:
                for item in archive:
                    name = member_name(item.name, directory=item.isdir())
                    if name in entries or len(entries) >= MAX_MEMBERS:
                        raise ValueError('Duplicate or excessive archive members: ' + name)
                    if item.uid < 0 or item.gid < 0 or not 0 <= item.mode <= 0o7777 or item.size < 0:
                        raise ValueError('Invalid archive ownership, mode or size')
                    if any('xattr' in key.lower() or 'acl' in key.lower() for key in item.pax_headers):
                        raise ValueError('Unreviewed archive ACL or extended attributes')
                    value = {'uid': item.uid, 'gid': item.gid, 'mode': item.mode}
                    catalog = catalogs is not None and name.startswith(CATALOG_PREFIX)
                    if catalog:
                        filename = name[len(CATALOG_PREFIX):]
                        if (not item.isfile() or not filename.endswith('.json') or
                                not metadata.component_valid(filename[:-5])):
                            raise ValueError('Unexpected packaged guest catalog entry: ' + name)
                        if (len(catalogs) >= metadata.MAX_CATALOGS or
                                item.size + sum(map(len, catalogs.values())) > metadata.MAX_METADATA_BYTES):
                            raise ValueError('Packaged guest catalogs exceed installer bounds')
                    if item.isdir():
                        value['kind'] = 'directory'
                    elif item.issym():
                        if not item.linkname or any(c in item.linkname for c in '\0\n\r'):
                            raise ValueError('Invalid archive symlink')
                        value.update(kind='symlink', target=item.linkname)
                    elif item.islnk():
                        value.update(kind='hardlink', target=member_name(item.linkname))
                    elif item.isfile():
                        total += item.size
                        if total > MAX_UNPACKED:
                            raise ValueError('Archive uncompressed size exceeds inspection bound')
                        checksum, count, captured, header = hashlib.sha256(), 0, bytearray(), bytearray()
                        capture = command == '--ctrl-tarfile' and name in ('control', 'conffiles')
                        guest = guest_paths.get(name) if guest_paths else None
                        if guest and item.size > MAX_GUEST_IMAGE:
                            raise ValueError('Guest image exceeds inspection bound: ' + name)
                        if capture and item.size > MAX_CONTROL:
                            raise ValueError('Package control file exceeds inspection bound')
                        stream = archive.extractfile(item)
                        for block in iter(lambda: stream.read(1024 * 1024), b''):
                            checksum.update(block)
                            count += len(block)
                            header.extend(block[:max(0, 64 - len(header))])
                            if capture or guest or catalog:
                                captured.extend(block)
                        if count != item.size:
                            raise ValueError('Truncated archive file: ' + name)
                        value.update(kind='file', size=count, sha256=checksum.hexdigest())
                        if command == '--fsys-tarfile' and (header[:4] == b'\x7fELF' or name in candidate.NATIVE_FILES):
                            value['header64'] = header.hex()
                        if capture:
                            contents[name] = bytes(captured)
                        if catalog:
                            catalogs[str(path), filename] = bytes(captured)
                        if guest:
                            contents[name] = guest_image(bytes(captured), guest)
                    else:
                        raise ValueError('Unsupported special archive member: ' + name)
                    entries[name] = value
                # Consume dpkg's remaining tar padding before waiting for it.
                while process.stdout.read(1024 * 1024):
                    pass
            result = process.wait(timeout=10)
            if expired.is_set() or result != 0:
                errors.seek(0)
                detail = errors.read(4096).decode(errors='replace')
                raise ValueError('Native Debian archive decoding failed: ' + detail)
        finally:
            timer.cancel()
            if process.poll() is None:
                stop()
            process.wait()
            process.stdout.close()
    for name, value in entries.items():
        for parent in PurePosixPath(name).parents:
            if str(parent) in entries and entries[str(parent)]['kind'] != 'directory':
                raise ValueError('Archive member has a non-directory parent: ' + name)
        if value['kind'] == 'hardlink':
            effective_file(entries, name)
    return entries, contents


def effective_file(entries, name):
    visited = set()
    original = entries[name]
    value = original
    while value['kind'] == 'hardlink':
        if name in visited or len(visited) >= 40:
            raise ValueError('Archive hard-link cycle')
        visited.add(name)
        name = value['target']
        if name not in entries:
            raise ValueError('Archive hard-link target is absent')
        value = entries[name]
        if any(original[key] != value[key] for key in ('uid', 'gid', 'mode')):
            raise ValueError('Archive hard-link metadata is inconsistent')
    if value['kind'] != 'file':
        raise ValueError('Archive hard link does not name a regular file')
    return value


def deb_fields(data):
    fields, key, ended = {}, None, False
    for line in data.decode('utf-8').splitlines():
        if not line:
            ended = bool(fields)
            continue
        if ended:
            raise ValueError('Multiple Debian control paragraphs are unsupported')
        if line[0].isspace():
            if key is None:
                raise ValueError('Control continuation has no field')
            fields[key] += '\n' + line[1:]
            continue
        match = re.fullmatch(r'([A-Za-z0-9][A-Za-z0-9-]*):[ \t]*(.*)', line)
        if not match or match[1].lower() in fields:
            raise ValueError('Invalid or duplicate Debian control field')
        key = match[1].lower()
        fields[key] = match[2]
    return fields


def inspect_deb(path, *, dpkg=DPKG_DEB, catalogs=None):
    regular(path)
    checksum, size = digest(path), path.stat().st_size
    deb_container(path)
    control, contents = tar_entries(path, '--ctrl-tarfile', dpkg=dpkg)
    if 'control' not in contents:
        raise ValueError('Debian archive lacks a regular control file')
    fields = deb_fields(contents['control'])
    if (not re.fullmatch(r'[a-z0-9][a-z0-9+.-]+', fields.get('package', '')) or
            not re.fullmatch(r'[0-9][A-Za-z0-9.+:~\-]*', fields.get('version', '')) or
            not re.fullmatch(r'[a-z0-9][a-z0-9-]*', fields.get('architecture', ''))):
        raise ValueError('Debian package identity is missing or malformed')
    configurations = []
    for line in contents.get('conffiles', b'').decode('utf-8').splitlines():
        if not line.startswith('/'):
            raise ValueError('Unsupported Debian conffile declaration')
        name = '/' + member_name(line[1:])
        if name in configurations:
            raise ValueError('Duplicate Debian conffile declaration')
        configurations.append(name)
    payload, unused = tar_entries(path, '--fsys-tarfile', dpkg=dpkg, catalogs=catalogs)
    if digest(path) != checksum or path.stat().st_size != size:
        raise ValueError('Archive changed during native inspection')
    return {'path': str(path), 'sha256': checksum, 'size': size,
            'control': fields, 'control_members': control,
            'conffiles': sorted(configurations), 'members': payload}


def selected_directories(selected, by_package):
    """Check the complete selected directory chain across every archive.

    The package producer creates otherwise implicit parents with mode 0755.
    Explicitly selected directories retain the inspected stage's mode. A
    companion archive cannot change either contract by installing a different
    object at that name, regardless of native package installation order.
    """
    expected = {selected['destinations'][guest]:
                {'kind': 'directory', 'uid': 0, 'gid': 0, 'mode': value['mode']}
                for guest, value in selected['files'].items() if value['kind'] == 'directory'}
    for name in selected['destinations'].values():
        for parent in PurePosixPath(name).parents:
            if str(parent) != '.':
                expected.setdefault(str(parent), {'kind': 'directory', 'uid': 0, 'gid': 0, 'mode': 0o755})
    checked = {}
    for name, metadata in sorted(expected.items()):
        owners = []
        for package, archive in by_package.items():
            actual = archive['members'].get(name)
            if actual is not None:
                if actual != metadata:
                    raise ValueError('Selected directory or ancestor has conflicting package metadata: '
                                     + name + ' in ' + package)
                owners.append(package)
        if 'darling-cli' not in owners:
            raise ValueError('Selected payload has a missing packaged directory ancestor: ' + name)
        checked[name] = dict(metadata, packages=sorted(owners))
    return checked


def inspect_payloads(selected, archives, *, dpkg=DPKG_DEB, catalogs=None):
    """Format/content checks; production callers additionally verify selection."""
    if not archives or len(set(archives)) != len(archives):
        raise ValueError('An explicit unique archive set is required')
    parsed = [inspect_deb(path, dpkg=dpkg, catalogs=catalogs) for path in sorted(archives)]
    by_package = {}
    for archive in parsed:
        name = archive['control']['package']
        if name in by_package:
            raise ValueError('Multiple versions/architectures of one package were supplied: ' + name)
        by_package[name] = archive
    if 'darling-cli' not in by_package or by_package['darling-cli']['control']['architecture'] != 'all':
        raise ValueError('The existing architecture-all darling-cli package is required')
    cli = by_package['darling-cli']
    if any(item['control']['version'] != cli['control']['version'] for item in parsed):
        raise ValueError('Archive set contains different source package versions')
    if selected.get('package') != 'darling-cli' or selected.get('architecture') != 'x86_64':
        raise ValueError('Unsupported selected sudo package/guest architecture')
    owners = {}
    for guest, expected in selected['files'].items():
        name = selected['destinations'][guest]
        found = [package for package, archive in by_package.items() if name in archive['members']]
        if 'darling-cli' not in found or (expected['kind'] != 'directory' and found != ['darling-cli']):
            raise ValueError('Selected payload has absent or competing package ownership: ' + name)
        actual = cli['members'][name]
        if actual['kind'] == 'hardlink':
            actual = effective_file(cli['members'], name)
        comparable = {key: value for key, value in actual.items() if key not in ('uid', 'gid', 'size', 'header64')}
        if comparable != expected or (actual['uid'], actual['gid']) != (0, 0):
            raise ValueError('Archive payload bytes, type, ownership or mode differ: ' + guest)
        owners[name] = sorted(found)
    directories = selected_directories(selected, by_package)
    required = set(selected['conffiles'])
    if not required.issubset(cli['conffiles']):
        raise ValueError('Debian archive omits selected guest configuration declarations')
    for name in cli['conffiles']:
        if name[1:] in selected['destinations'].values() and name not in required:
            raise ValueError('A selected nonconfiguration object is declared a conffile')
        if name[1:] not in cli['members'] or cli['members'][name[1:]]['kind'] != 'file':
            raise ValueError('Declared conffile is not a packaged regular file')
    return {'format': 1, 'kind': 'sudo-debian-artifacts', 'package_manager_qualified': False,
            'guest_execution': False, 'archives': parsed, 'selected_payload_owners': owners,
            'selected_directory_metadata': directories,
            'ownership_scope': 'the explicitly supplied archive set; native package database untested',
            'guest_architecture': 'x86_64', 'package_architecture': 'all'}


def inspect_guest_images(projection, archives, *, dpkg=DPKG_DEB):
    """Revisit only archives owning resolved guest files, including shell aliases."""
    packages = {archive['control']['package']: archive for archive in archives}
    targets = {}
    for guest in (*manifest.STARTUP_LIBRARIES, delivery.DYLD, *GUEST_LIBRARIES):
        item = projection['files']['libexec/darling' + guest]
        if guest in manifest.STARTUP_LIBRARIES and not item['file']['mode'] & 0o111:
            raise ValueError('Packaged guest command has no execute bits: ' + guest)
        paths = targets.setdefault(item['package'], {})
        name = item['resolved_path'].lstrip('/')
        if name in paths:
            raise ValueError('Distinct guest images share a packaged file: ' + name)
        paths[name] = guest
    images = {}
    for owner, paths in targets.items():
        archive = packages[owner]
        members, metadata = tar_entries(regular(Path(archive['path'])), '--fsys-tarfile',
                                        dpkg=dpkg, guest_paths=paths)
        for name, guest in paths.items():
            item = projection['files']['libexec/darling' + guest]
            if (name not in metadata or members[name] != item['file'] or
                    archive['sha256'] != item['archive_sha256']):
                raise ValueError('Packaged guest image changed during inspection: ' + guest)
            images[guest] = metadata[name]
    return images


def inspect_guest_declarations(selected, archives, closure, catalogs):
    """Check explicit guest intent separately from native archive ownership."""
    packages = {item['package'] for item in closure['packages']}
    included = {item['path']: item['control']['package'] for item in archives
                if item['control']['package'] in packages}
    sources = {}
    for (path, filename), data in catalogs.items():
        if path not in included:
            continue
        if filename in sources:
            raise ValueError('Competing packaged guest catalogs: ' + filename)
        if (filename == 'cli.json') != (included[path] == 'darling-cli'):
            raise ValueError('Wrong package for guest catalog: ' + filename)
        sources[filename] = data
    entries = metadata.parse_declarations(sorted(sources.items()))
    # The stage uses guest names, while the CLI owns the physical destinations.
    # Core supplies the links between them. They are intentionally cross-package,
    # unlike loader image aliases, and must match the producer's literal mapping.
    for root in sorted({name.split('/')[0] for name in selected['files']}):
        target = PurePosixPath(producer.package_path(root)).relative_to('usr/libexec/darling')
        if target.as_posix() == root:
            continue
        alias = 'usr/libexec/darling/' + root
        owners = [(included[item['path']], item['members'][alias]) for item in archives
                  if item['path'] in included and alias in item['members']]
        expected_link = dict(kind='symlink', uid=0, gid=0, mode=0o777, target=target.as_posix())
        if owners != [('darling-core', expected_link)]:
            raise ValueError('Missing or conflicting packaged guest alias: ' + root)
        if entries.get(root) != dict(path=root, type='symlink', uid=0, gid=0,
                                      mode='0777', target=target.as_posix()):
            raise ValueError('Missing or mismatched guest declaration for alias: ' + root)
        parent = target.parent.as_posix()
        if entries.get(parent) != dict(path=parent, type='directory', uid=0, gid=0, mode='0755'):
            raise ValueError('Missing or mismatched guest declaration for alias parent: ' + parent)
    for name, item in selected['files'].items():
        path = PurePosixPath(selected['destinations'][name]).relative_to('usr/libexec/darling').as_posix()
        expected = dict(path=path, type=item['kind'], uid=0, gid=0, mode=format(item['mode'], '04o'))
        if item['kind'] == 'symlink':
            expected['target'] = item['target']
        if entries.get(path) != expected:
            raise ValueError('Missing or mismatched selected guest declaration: ' + path)


def inspect_artifacts(selection_path, archives):
    regular(selection_path)
    selected = producer.load_selection(selection_path)
    selection_digest = digest(selection_path)
    try:
        catalogs = {}
        receipt = inspect_payloads(selected, archives, catalogs=catalogs)
        original_path = regular(Path(selected['work']) / 'runtime-inputs.json')
        original_digest = digest(original_path)
        receipt['candidate_set'] = candidate.inspect(selected, receipt['archives'],
            json.loads(original_path.read_text()), original_digest)
        projection = receipt['candidate_set']['runtime_projection']
        inspect_guest_declarations(selected, receipt['archives'], receipt['candidate_set']['cli_closure'], catalogs)
        projection['guest_images'] = inspect_guest_images(projection, receipt['archives'])
        if digest(original_path) != original_digest:
            raise ValueError('Original runtime receipt changed during archive inspection')
    finally:
        # Also recheck after malformed archives/failed candidate inspection.
        # load_selection revalidates live source/runtime and sealed inventory.
        if producer.load_selection(selection_path) != selected or digest(selection_path) != selection_digest:
            raise ValueError('Qualified selection changed during archive inspection')
    for archive in receipt['archives']:
        path = regular(Path(archive['path']))
        if digest(path) != archive['sha256'] or path.stat().st_size != archive['size']:
            raise ValueError('Archive set changed during inspection')
    receipt.update(source_sha=selected['source_sha'], run_id=selected['run_id'],
        selection_sha256=selection_digest, system_inventory_sha256=selected['system_inventory_sha256'],
        runtime_receipt_sha256=selected['runtime_receipt_sha256'],
        support_scope={'intended_startup_mode': 'Root', 'observed_startup_mode': None,
                       'rootless_qualified': False, 'nonroot_qualified': False,
                       'storage_migration': False},
        tool={'path': DPKG_DEB, 'sha256': digest(Path(DPKG_DEB)),
              'version': subprocess.check_output([DPKG_DEB, '--version'], text=True, timeout=10).strip()},
        version_comparison_tool={'path': candidate.DPKG, 'sha256': digest(Path(candidate.DPKG)),
              'version': subprocess.check_output([candidate.DPKG, '--version'], text=True, timeout=10).strip()})
    return receipt


def write_new(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write('\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection', type=Path, required=True)
    parser.add_argument('--archive', type=Path, action='append', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    receipt = inspect_artifacts(args.selection, args.archive)
    write_new(args.output, receipt)
    print('Inspected %d native Debian archives; guest and package lifecycle remain unqualified' % len(receipt['archives']))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, tarfile.TarError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
