#!/usr/bin/env python3
"""Inventory the actual disk parser's dependencies; do not admit or execute guest code."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
RECIPE = HERE.parent / 'upstream-sudo'
sys.path.insert(0, str(RECIPE))
sys.dont_write_bytecode = True
import delivery


def load_native():
    spec = importlib.util.spec_from_file_location('disk_native_inventory', RECIPE / 'server-startup/build.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PARSER = '/opt/darling-disk-probe/guest-dmg-partitions'
GUEST_IMAGES = ('/usr/lib/darling/libdarling-dmg.dylib',
                '/usr/lib/native/libdarling-dmg-probe.dylib')
HOST_BRIDGE = '/lib/libdarling-dmg-probe.so'
MAX_FILE = 256 * 1024**2


def identity(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def open_regular(path):
    """Open the literal file, not a replacement symlink, device or FIFO."""
    descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_FILE:
            raise ValueError(f'Not a bounded regular file: {path}')
        return os.fdopen(descriptor, 'rb')
    except (OSError, ValueError):
        os.close(descriptor)
        raise


def record(path):
    sha = hashlib.sha256()
    size = 0
    with open_regular(path) as stream:
        info = os.fstat(stream.fileno())
        while size < info.st_size:
            chunk = stream.read(min(info.st_size - size, 1024**2))
            if not chunk:
                raise ValueError(f'File truncated during read: {path}')
            size += len(chunk)
            sha.update(chunk)
        if stream.read(1):
            raise ValueError(f'File grew during read: {path}')
        if identity(info) != identity(os.fstat(stream.fileno())) or identity(info) != identity(path.lstat()):
            raise ValueError(f'File changed: {path}')
    return {'bytes': size, 'sha256': sha.hexdigest()}


def inspect_guest(root, parser):
    """Reuse the installed-runtime resolver and Mach-O inspector."""
    parser_record = record(parser)
    with tempfile.TemporaryDirectory(prefix='dmg-parser-inspection-') as tmp:
        stage = Path(tmp)
        target = stage / PARSER[1:]
        target.parent.mkdir(parents=True)
        shutil.copyfile(parser, target)
        if record(target) != parser_record:
            raise ValueError('Parser changed while preparing inspection')
        info = delivery.runtime_image(target.read_bytes(), PARSER)
        if info['filetype'] != 2 or not set(GUEST_IMAGES) <= set(info['loads']):
            raise ValueError('Expected the actual guest disk parser and wrapper imports')
        roots = [('fixture', stage), ('runtime', root)]
        blockers = []
        records = delivery.inspect_dependencies(roots, [PARSER], blockers)
        aliases = {}
        for name, row in records.items():
            # Bind every resolved library and its guest alias chain. Never
            # follow an absolute guest symlink in the host namespace.
            tree = stage if row['source'] == 'fixture' else root
            path, resolved = delivery.resolve_in_root(tree, name, aliases=aliases)
            observed = record(path)
            if resolved != row['path'] or observed['sha256'] != row['sha256']:
                raise ValueError(f'Guest dependency changed: {name}')
            row['bytes'] = observed['bytes']
        for anchor in GUEST_IMAGES:
            if anchor not in records:
                blockers.append(f'Missing inspected disk parser image: {anchor}')
        return {'parser': parser_record, 'dependencies': records, 'aliases': aliases,
                'unresolved': sorted(set(blockers)), 'complete': not blockers}


def inspect_host(root, built, native):
    host, name = delivery.resolve_in_root(root, HOST_BRIDGE)
    if name != HOST_BRIDGE:
        raise ValueError('Unexpected host bridge alias')
    actual = record(host)
    if actual != record(built):
        raise ValueError('Installed bridge differs from the newly built bridge')
    # ldd (through the existing native inspector) is only used for our own
    # newly built ELF library, never for a disk image or a guest Mach-O file.
    with host.open('rb') as stream:
        header = stream.read(64)
    if (len(header) != 64 or header[:6] != b'\x7fELF\x02\x01' or
            struct.unpack_from('<HH', header, 16) != (3, 62)):
        raise ValueError('Expected a little-endian x86_64 ELF shared library')
    metadata = subprocess.run(['readelf', '-d', str(host)], check=True, capture_output=True,
                              text=True, timeout=20, env=native.ENVIRONMENT).stdout
    imports = re.findall(r'\(NEEDED\).*?Shared library: \[([^\]]+)\]', metadata)
    if not imports or 'libblkid.so.1' not in imports:
        raise ValueError('Host bridge is missing its libblkid dependency')
    closure = native.runtime_inventory({'disk-image-bridge': host})
    if not set(imports) <= set(closure['libraries']):
        raise ValueError('Host bridge dependency resolution is incomplete')
    if record(host) != actual:
        raise ValueError('Installed bridge changed during inspection')
    return {'bridge': actual, 'needed': imports, 'closure': closure}


MAX_GUEST_STAGE = 512 * 1024**2
MAX_HOST_STAGE = 128 * 1024**2


def staged_path(root, name):
    """Only literal absolute guest paths may become paths in the fresh tree."""
    parts = name.split('/')
    if parts[0] != '' or len(parts) < 2 or any(
            part in ('', '.', '..') or '\0' in part for part in parts[1:]):
        raise ValueError(f'Noncanonical payload path: {name}')
    return delivery.target_path(root, '/'.join(parts[1:]))


def checked_copy(source, destination, expected, mode):
    if record(source) != expected:
        raise ValueError(f'Payload input differs from inventory: {source}')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with open_regular(source) as input_file, destination.open('xb') as output_file:
        if os.fstat(input_file.fileno()).st_size != expected['bytes']:
            raise ValueError(f'Payload input size changed: {source}')
        remaining = expected['bytes']
        while remaining:
            chunk = input_file.read(min(remaining, 1024**2))
            if not chunk:
                raise ValueError(f'Payload input truncated: {source}')
            output_file.write(chunk)
            remaining -= len(chunk)
        if input_file.read(1):
            raise ValueError(f'Payload input grew: {source}')
    destination.chmod(mode)
    if record(destination) != expected or record(source) != expected:
        raise ValueError(f'Payload bytes changed during staging: {source}')


def stage_guest(root, parser, observed, destination):
    """Copy only the inspected closure into an isolated, unadmitted guest tree."""
    if not observed['complete'] or observed['unresolved']:
        raise ValueError('Incomplete guest dependency closure')
    files = {PARSER: (parser, observed['parser'], 0o555)}
    for name, row in observed['dependencies'].items():
        expected = {key: row[key] for key in ('bytes', 'sha256')}
        if name == PARSER:
            if row['source'] != 'fixture' or row['path'] != PARSER or expected != observed['parser']:
                raise ValueError('Parser receipt differs')
            continue
        if row['source'] != 'runtime':
            raise ValueError(f'Unexpected dependency source: {name}')
        source, resolved = delivery.resolve_in_root(root, name)
        if resolved != row['path']:
            raise ValueError(f'Guest alias changed: {name}')
        entry = (source, expected, 0o555 if name == '/usr/lib/dyld' else 0o444)
        if resolved in files and files[resolved] != entry:
            raise ValueError(f'Conflicting payload entries: {resolved}')
        files[resolved] = entry
    if sum(entry[1]['bytes'] for entry in files.values()) > MAX_GUEST_STAGE:
        raise ValueError('Guest payload exceeds staging bound')
    destination.mkdir(mode=0o700)
    for name, (source, expected, mode) in sorted(files.items()):
        checked_copy(source, staged_path(destination, name), expected, mode)
    # All real files are written first. No copy operation traverses an alias.
    for name, target in sorted(observed['aliases'].items()):
        path = staged_path(destination, name)
        original = staged_path(root, name)
        if not original.is_symlink() or os.readlink(original) != target:
            raise ValueError(f'Guest symlink changed: {name}')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.symlink_to(target)
    staged = inspect_guest(destination, staged_path(destination, PARSER))
    if staged != observed:
        raise ValueError('Staged guest dependency closure differs')
    return {'files': len(files), 'aliases': len(observed['aliases']),
            'bytes': sum(entry[1]['bytes'] for entry in files.values())}


def stage_host(root, observed, destination):
    """Keep the native bridge and its separately bound ELF dependencies apart."""
    libraries = observed['closure']['libraries']
    if not set(observed['needed']) <= set(libraries) or not libraries:
        raise ValueError('Incomplete native dependency closure')
    if sum(row['bytes'] for row in libraries.values()) + observed['bridge']['bytes'] > MAX_HOST_STAGE:
        raise ValueError('Native payload exceeds staging bound')
    destination.mkdir(mode=0o700)
    bridge, resolved = delivery.resolve_in_root(root, HOST_BRIDGE)
    if resolved != HOST_BRIDGE:
        raise ValueError('Host bridge alias changed')
    checked_copy(bridge, destination / Path(HOST_BRIDGE).name, observed['bridge'], 0o444)
    for name, row in sorted(libraries.items()):
        if not re.fullmatch(r'[A-Za-z0-9_.+-]+', name) or name in ('.', '..'):
            raise ValueError(f'Invalid native library spelling: {name}')
        source = Path(row['source_path'])
        info = source.lstat()
        if (not source.is_absolute() or source.resolve(strict=True) != source or
                info.st_uid != 0 or info.st_mode & 0o022):
            raise ValueError(f'Native library source changed: {name}')
        expected = {key: row[key] for key in ('bytes', 'sha256')}
        checked_copy(source, destination / name, expected,
                     0o555 if name == 'ld-linux-x86-64.so.2' else 0o444)
    return {'files': len(libraries) + 1,
            'bytes': sum(row['bytes'] for row in libraries.values()) + observed['bridge']['bytes']}


def stage_payload(root, parser, guest, host, destination):
    """An isolated staging check; no admission, VM launch or runtime changes."""
    if not guest['complete'] or guest['unresolved']:
        raise ValueError('Incomplete guest dependency closure')
    destination.mkdir(mode=0o700)
    try:
        guest_stage = stage_guest(root, parser, guest, destination / 'guest')
        host_stage = stage_host(root, host, destination / 'native')
    except (OSError, ValueError):
        shutil.rmtree(destination)
        raise
    return {'guest': guest_stage, 'native': host_stage,
            'scope': 'unadmitted dependency staging only',
            'selected_runtime_qualified': False}


def git_commit(checkout):
    sha = subprocess.run(['git', '-C', str(checkout), 'rev-parse', 'HEAD'],
                         check=True, capture_output=True, text=True, timeout=20).stdout.strip()
    if not re.fullmatch('[0-9a-f]{40}', sha):
        raise ValueError('Invalid source revision')
    return sha



def pinned_disk_source(checkout):
    """Require a clean materialized source at the superproject's actual gitlink."""
    path = 'src/external/darling-dmg'
    disk = checkout / path
    def git(directory, *args):
        return subprocess.run(['git', '-C', str(directory), *args], check=True,
                              capture_output=True, text=True, timeout=20).stdout.strip()
    link = git(checkout, 'ls-tree', 'HEAD', '--', path)
    match = re.fullmatch(r'160000 commit ([a-f0-9]{40})\t' + path, link)
    if (not match or Path(git(disk, 'rev-parse', '--show-toplevel')).resolve() != disk.resolve() or
            git_commit(disk) != match.group(1) or
            git(disk, 'status', '--porcelain', '--untracked-files=no', '--ignore-submodules=none')):
        raise ValueError('Disk parser source does not match the clean pinned gitlink')
    tree = git(disk, 'rev-parse', 'HEAD^{tree}')
    if not re.fullmatch('[a-f0-9]{40}', tree):
        raise ValueError('Invalid disk source tree')
    return {'disk_source_sha': match.group(1), 'disk_source_tree': tree}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runtime-root', required=True, type=Path)
    p.add_argument('--parser', required=True, type=Path)
    p.add_argument('--built-bridge', required=True, type=Path)
    p.add_argument('--stage', type=Path, help='stage the complete closure in a fresh private directory')
    args = p.parse_args()
    root = args.runtime_root.resolve(strict=True)
    checkout = HERE.parents[1]
    guest = inspect_guest(root, args.parser.resolve(strict=True))
    host = inspect_host(root, args.built_bridge.resolve(strict=True), load_native())
    receipt = {
        'format': 1, 'kind': 'disk-image-parser-dependency-inventory',
        'source_sha': git_commit(checkout),
        **pinned_disk_source(checkout),
        'guest': guest, 'host': host,
        'scope': 'installed CLI dependency inspection',
        'selected_runtime_qualified': False,
    }
    try:
        if args.stage is not None:
            receipt['staging'] = stage_payload(root, args.parser.resolve(strict=True), guest, host, args.stage)
    finally:
        # Retain inspection evidence even when staging is refused.
        print(json.dumps(receipt, sort_keys=True, indent=2), flush=True)


if __name__ == '__main__':
    main()
