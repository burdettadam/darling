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


def record(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_FILE:
        raise ValueError(f'Not a bounded regular file: {path}')
    sha = hashlib.sha256()
    size = 0
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024**2), b''):
            size += len(chunk)
            if size > MAX_FILE:
                raise ValueError(f'File grew during read: {path}')
            sha.update(chunk)
    after = path.lstat()
    if (size != info.st_size or (info.st_dev, info.st_ino, info.st_mtime_ns, info.st_ctime_ns) !=
            (after.st_dev, after.st_ino, after.st_mtime_ns, after.st_ctime_ns)):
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


def git_commit(checkout):
    sha = subprocess.run(['git', '-C', str(checkout), 'rev-parse', 'HEAD'],
                         check=True, capture_output=True, text=True, timeout=20).stdout.strip()
    if not re.fullmatch('[0-9a-f]{40}', sha):
        raise ValueError('Invalid source revision')
    return sha


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runtime-root', required=True, type=Path)
    p.add_argument('--parser', required=True, type=Path)
    p.add_argument('--built-bridge', required=True, type=Path)
    args = p.parse_args()
    root = args.runtime_root.resolve(strict=True)
    checkout = HERE.parents[1]
    guest = inspect_guest(root, args.parser.resolve(strict=True))
    host = inspect_host(root, args.built_bridge.resolve(strict=True), load_native())
    print(json.dumps({
        'format': 1, 'kind': 'disk-image-parser-dependency-inventory',
        'source_sha': git_commit(checkout),
        'disk_source_sha': git_commit(checkout / 'src/external/darling-dmg'),
        'adapter_patch': record(HERE / 'darling-dmg-native.patch'),
        'guest': guest, 'host': host,
        'scope': 'installed CLI dependency inspection',
        'selected_runtime_qualified': False,
    }, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
