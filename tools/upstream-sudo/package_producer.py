#!/usr/bin/env python3
"""Select and install a prerequisite-qualified sudo stage into darling-cli.

Only package staging is supported. This never replaces a live runtime, starts a
guest, or qualifies a package-manager operation. The ordinary shim remains the
default CMake producer until this explicit selection succeeds.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import sys
from types import SimpleNamespace

sys.dont_write_bytecode = True
import acceptance
import delivery
import manifest

RECIPE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('package_delivery_transaction', RECIPE / 'delivery-transaction.py')
transaction = importlib.util.module_from_spec(spec)
spec.loader.exec_module(transaction)
PACKAGE_GATE = 'Package-manager install, upgrade and removal'


def canonical(path):
    if not path.is_absolute() or path.resolve() != path or not path.is_dir():
        raise ValueError('Expected an existing canonical absolute directory: ' + str(path))
    return path


def source_entry(root, relative):
    path = root
    parts = PurePosixPath(relative).parts
    for index, part in enumerate(parts):
        if part in ('', '.', '..'):
            raise ValueError('Invalid tracked source path')
        path /= part
        if index < len(parts) - 1 and (path.is_symlink() or not path.is_dir()):
            raise ValueError('Source archive has an aliased or missing parent: ' + relative)
    metadata = path.lstat()
    if stat.S_ISLNK(metadata.st_mode):
        return ('symlink', os.readlink(path))
    if stat.S_ISREG(metadata.st_mode):
        checksum = hashlib.sha256()
        with path.open('rb') as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                checksum.update(block)
        return ('file', stat.S_IMODE(metadata.st_mode) & 0o111, checksum.hexdigest())
    raise ValueError('Unsupported tracked source object: ' + relative)


def verify_source_copy(checkout, source, submodules):
    """Bind source archives to the verified checkout without trusting an SHA file."""
    if source == checkout:
        return
    for prefix in ('', *sorted(submodules)):
        directory = checkout / prefix
        entries = subprocess.check_output(['git', '-C', str(directory), 'ls-tree', '-rz', 'HEAD'])
        for record in filter(None, entries.decode().split('\0')):
            metadata, name = record.split('\t', 1)
            mode, kind, unused = metadata.split()
            if mode == '160000':
                continue  # Recursive component revisions are verified separately.
            if kind != 'blob':
                raise ValueError('Unexpected tracked source object type')
            relative = str(PurePosixPath(prefix) / name)
            if source_entry(checkout, relative) != source_entry(source, relative):
                raise ValueError('Package source differs from the verified candidate: ' + relative)


def verify_sources(work, checkout, source, source_sha):
    receipt_path = work / 'runtime-inputs.json'
    expected = json.loads(receipt_path.read_text())
    if (expected.get('format') != 1 or expected.get('darling', {}).get('commit') != source_sha or
            expected.get('sudo', {}).get('commit') != acceptance.SUDO_COMMIT or
            not set(manifest.RUNTIME_FILES).issubset(expected.get('runtime', {}).get('files', {}))):
        raise ValueError('Package selection needs the complete matching runtime receipt')
    args = SimpleNamespace(darling_source=checkout, sudo_source=work / 'sudo-source', prefix=Path('/usr'))
    actual = manifest.record(args, source_sha, acceptance.SUDO_COMMIT, expected['runtime']['files'])
    if actual != expected:
        raise ValueError('Live source/runtime differs from the package prerequisite receipt')
    verify_source_copy(checkout, source, expected['darling']['submodules'])


def qualified_inventory(work, checkout, source, source_sha, run_id):
    for path in (work, checkout, source):
        canonical(path)
    report = acceptance.collect(work, source_sha, run_id)
    # Package-manager execution needs the archive this producer will make.
    # Every other gate, including normal-path runtime/rollback, must pass first.
    missing = [row['gate'] for row in report['gates']
               if row['gate'] != PACKAGE_GATE and row['status'] != 'passed']
    if report['receipt']['status'] != 'passed' or missing:
        raise ValueError('Package producer prerequisites have not passed: ' + ', '.join(missing))
    verify_sources(work, checkout, source, source_sha)
    inventory, checksum = transaction.verified_system_inventory(
        work, work / 'sudo-system-stage', Path('/usr/libexec/darling'),
        work / 'sudo-system-build', report)
    return inventory, checksum, report['receipt']['sha256']


def package_path(name):
    path = PurePosixPath(name)
    if (not name or path.is_absolute() or '..' in path.parts or str(path) != name or
            any(char in name for char in '\n\r\0"')):
        raise ValueError('Unsupported package payload path: ' + name)
    if path.parts[0] in ('etc', 'var'):
        return str(PurePosixPath('usr/libexec/darling/private') / path)
    if path.parts[0] == 'usr':
        return str(PurePosixPath('usr/libexec/darling') / path)
    raise ValueError('Unexpected top-level path in the system sudo stage: ' + name)


def selection(work, checkout, source, source_sha, run_id):
    inventory, checksum, runtime_checksum = qualified_inventory(work, checkout, source, source_sha, run_id)
    files = inventory['files']
    paths = {name: package_path(name) for name in files}
    if len(set(paths.values())) != len(paths):
        raise ValueError('The selected stage has colliding package destinations')
    configurations = ['/' + paths[name] for name, item in files.items()
                      if name.startswith('etc/') and item['kind'] != 'directory']
    if any(files[name]['kind'] != 'file' for name in files
           if name.startswith('etc/') and files[name]['kind'] != 'directory'):
        raise ValueError('Packaged sudo configuration must consist of regular files')
    return {'format': 1, 'kind': 'sudo-cli-package-selection',
            'package': 'darling-cli', 'component': 'cli', 'architecture': 'x86_64',
            'package_manager_qualified': False,
            'work': str(work), 'verified_checkout': str(checkout), 'source': str(source),
            'source_sha': source_sha, 'run_id': run_id,
            'system_inventory_sha256': checksum, 'runtime_receipt_sha256': runtime_checksum,
            'stage': str(work / 'sudo-system-stage'), 'files': files,
            'destinations': paths, 'conffiles': sorted(configurations)}


def load_selection(path):
    saved = json.loads(path.read_text())
    if (saved.get('format') != 1 or saved.get('kind') != 'sudo-cli-package-selection' or
            saved.get('package') != 'darling-cli' or saved.get('component') != 'cli' or
            saved.get('architecture') != 'x86_64' or saved.get('package_manager_qualified') is not False):
        raise ValueError('Unsupported sudo package selection receipt')
    current = selection(Path(saved['work']), Path(saved['verified_checkout']), Path(saved['source']),
                        saved['source_sha'], saved['run_id'])
    if current != saved:
        raise ValueError('Package selection inputs changed after configuration')
    return saved


def target_path(root, name):
    path = root
    parts = PurePosixPath(name).parts
    for index, part in enumerate(parts):
        path /= part
        if index < len(parts) - 1 and os.path.lexists(path) and (path.is_symlink() or not path.is_dir()):
            raise ValueError('Package staging has an aliased or non-directory parent: ' + name)
    return path


def package_root(root, selected):
    canonical(root)
    roots = [Path(selected[key]) for key in ('work', 'verified_checkout', 'source')]
    protected = [Path('/usr'), *(Path(selected['work']) / name for name in
                               ('sudo-system-stage', 'sudo-system-build', 'sudo-source'))]
    if (root == Path('/') or any(root == path or root in path.parents for path in roots) or
            any(root == path or path in root.parents or root in path.parents for path in protected)):
        raise ValueError('A separate DESTDIR package staging directory is required')
    return root


def create_parents(root, path):
    current = root
    for part in path.relative_to(root).parts:
        current /= part
        if not current.exists():
            current.mkdir()
            current.chmod(0o755)


def verify_payload(selected, root):
    for name, expected in selected['files'].items():
        path = target_path(root, selected['destinations'][name])
        if delivery.entry(path) != expected:
            raise ValueError('Packaged sudo payload differs from the signed system stage: ' + name)


def install_package(receipt_path, root):
    selected = load_selection(receipt_path)
    package_root(root, selected)
    # Check every destination before copying. Another component's existing,
    # different file must never be silently overwritten by this producer.
    for name, expected in selected['files'].items():
        path = target_path(root, selected['destinations'][name])
        if os.path.lexists(path) and delivery.entry(path) != expected:
            raise ValueError('A different package producer already owns: ' + selected['destinations'][name])
    stage = Path(selected['stage'])
    for name, expected in selected['files'].items():
        path = target_path(root, selected['destinations'][name])
        if os.path.lexists(path):
            continue
        create_parents(root, path.parent)
        if expected['kind'] == 'directory':
            path.mkdir()
            path.chmod(expected['mode'])
        elif expected['kind'] == 'symlink':
            path.symlink_to(expected['target'])
        else:
            with path.open('xb') as output, (stage / name).open('rb') as source:
                shutil.copyfileobj(source, output)
            path.chmod(expected['mode'])
    verify_payload(selected, root)
    if load_selection(receipt_path) != selected:
        raise ValueError('Package inputs changed during installation')
    return selected


def restore_permissions(receipt_path, root):
    """Restore qualified modes after debhelper's generic permission pass."""
    selected = load_selection(receipt_path)
    package_root(root, selected)
    targets = []
    for name, expected in selected['files'].items():
        path = target_path(root, selected['destinations'][name])
        current = delivery.entry(path)
        if {key: value for key, value in current.items() if key != 'mode'} != \
                {key: value for key, value in expected.items() if key != 'mode'}:
            raise ValueError('Package contents changed before mode restoration: ' + name)
        targets.append((path, expected))
    for path, expected in targets:
        if expected['kind'] != 'symlink':
            path.chmod(expected['mode'])
    verify_payload(selected, root)
    load_selection(receipt_path)


def package_metadata(receipt_path, root, output_format, file_list=None):
    selected = load_selection(receipt_path)
    package_root(root, selected)
    verify_payload(selected, root)
    if output_format == 'deb-conffiles':
        existing = file_list.read_text().splitlines() if file_list is not None and file_list.exists() else []
        return ''.join(name + '\n' for name in dict.fromkeys([*existing, *selected['conffiles']]))
    if file_list is None:
        raise ValueError('RPM metadata needs the real component file list')
    lines = file_list.read_text().splitlines()
    for name in selected['conffiles']:
        original = '"' + name + '"'
        if lines.count(original) != 1:
            raise ValueError('The RPM component list omits or duplicates configuration: ' + name)
        lines[lines.index(original)] = '%config(noreplace) ' + original
    return ''.join(line + '\n' for line in lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    select = commands.add_parser('select')
    select.add_argument('--work', type=Path, required=True)
    select.add_argument('--verified-checkout', type=Path, required=True)
    select.add_argument('--source', type=Path, required=True)
    select.add_argument('--source-sha', required=True)
    select.add_argument('--run-id', required=True)
    install = commands.add_parser('install')
    permissions = commands.add_parser('restore-permissions')
    metadata = commands.add_parser('metadata')
    for command in (select, install, permissions, metadata):
        command.add_argument('--selection', type=Path, required=True)
        if command != select:
            command.add_argument('--destdir', type=Path, required=True)
            if command == metadata:
                command.add_argument('--format', choices=('deb-conffiles', 'rpm-file-list'), required=True)
                command.add_argument('--file-list', type=Path)
    args = parser.parse_args()
    if args.command == 'select':
        result = selection(args.work, args.verified_checkout, args.source, args.source_sha, args.run_id)
        if args.selection.exists():
            if json.loads(args.selection.read_text()) != result:
                raise ValueError('A different selection already occupies this package build directory')
        else:
            with args.selection.open('x') as stream:
                json.dump(result, stream, indent=2, sort_keys=True)
                stream.write('\n')
        print('Selected the sealed system sudo stage for darling-cli; package lifecycle remains unqualified')
    elif args.command == 'install':
        install_package(args.selection, args.destdir)
        print('Installed the selected sudo payload into the darling-cli package staging directory')
    elif args.command == 'restore-permissions':
        restore_permissions(args.selection, args.destdir)
        print('Restored signed-stage modes after package permission normalization')
    else:
        print(package_metadata(args.selection, args.destdir, args.format, args.file_list), end='')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
