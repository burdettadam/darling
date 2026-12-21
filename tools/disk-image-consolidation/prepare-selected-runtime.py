#!/usr/bin/env python3
"""Join the freshly built parser and selected loader's unadmitted payloads.

Use the existing initial-Mach-O packager and runtime manifest rather than
creating a new loader, search path, or admission policy. This only prepares
and measures a same-build layout. It does not run a Mach-O program or
establish managed authority.
"""
import argparse
import contextlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


inspector = load('disk_payload_inspector', HERE / 'inspect-parser-runtime.py')
builder = load('selected_loader_builder', HERE.parent / 'upstream-sudo/initial-macho/build.py')
contract = builder.contract
MAX_NATIVE_FILES = 32
MAX_NATIVE_BYTES = 128 * 1024**2


def installation_prefix(runtime_root):
    if runtime_root.parts[-3:] != ('usr', 'libexec', 'darling'):
        raise ValueError('Expected the actual CLI installation root')
    return runtime_root.parents[2]


def join_native_closures(loader, bridge, bridge_bytes):
    """Union the original inspection records; differing shared names refuse."""
    if type(bridge_bytes) is not int or not 0 < bridge_bytes <= 32 * 1024**2:
        raise ValueError('Invalid native bridge size')
    libraries, inspections = {}, {}
    for purpose, inventory in (('mldr', loader), ('disk-image-bridge', bridge)):
        if (inventory.get('format') != 1 or
                set(inventory.get('ldd_output_sha256', {})) != {purpose} or
                not inventory.get('libraries') or
                not re.fullmatch('[0-9a-f]{64}', inventory['ldd_output_sha256'][purpose])):
            raise ValueError('Unexpected native runtime inventory: ' + purpose)
        inspections.update(inventory['ldd_output_sha256'])
        for name, row in inventory['libraries'].items():
            if (not re.fullmatch('[A-Za-z0-9_.+-]+', name) or
                    name in ('.', '..', Path(inspector.HOST_BRIDGE).name) or
                    set(row) != {'source_path', 'bytes', 'sha256'} or
                    not Path(row['source_path']).is_absolute()):
                raise ValueError('Invalid native runtime entry: ' + name)
            contract.validate_reference({k: row[k] for k in ('bytes', 'sha256')}, 32 * 1024**2)
            if row['bytes'] == 0:
                raise ValueError('Empty native runtime entry: ' + name)
            if name in libraries and libraries[name] != row:
                raise ValueError('Conflicting loader and bridge library: ' + name)
            libraries[name] = row
    if ('ld-linux-x86-64.so.2' not in libraries or 'libblkid.so.1' not in libraries or
            len(libraries) + 1 > MAX_NATIVE_FILES or
            sum(row['bytes'] for row in libraries.values()) + bridge_bytes > MAX_NATIVE_BYTES):
        raise ValueError('Joined native payload is incomplete or exceeds selected VM bounds')
    return {'format': 1, 'libraries': libraries, 'ldd_output_sha256': inspections}


def assemble(runtime_root, build_root, stage, patchelf, *, parser=None):
    prefix = installation_prefix(runtime_root)
    parser = parser if parser is not None else build_root / 'src/external/darling-dmg/guest-dmg-partitions'
    bridge = build_root / 'src/disk-image-probe/libdarling-dmg-probe.so'
    built_loader = build_root / 'src/startup/mldr/mldr'
    installed_loader = runtime_root / contract.MLDR
    loader = inspector.record(built_loader)
    if inspector.record(installed_loader) != loader:
        raise ValueError('Installed loader differs from the fresh CLI build')
    guest = inspector.inspect_guest(runtime_root, parser)
    host = inspector.inspect_host(runtime_root, bridge, builder.native)
    stage.mkdir(mode=0o700)
    try:
        guest_root = stage / 'guest'
        inspector.stage_guest(runtime_root, parser, guest, guest_root)
        copy = guest_root / contract.MLDR
        inspector.checked_copy(built_loader, copy, loader, 0o755)
        logs = stage / 'loader-commands'
        logs.mkdir(mode=0o700)
        commands = builder.Commands(logs)
        with contextlib.redirect_stdout(sys.stderr):
            loader_inventory, loader_stages, packaging = builder.package_loader(
                build_root, prefix, guest_root, stage, str(patchelf), commands)
        if loader_stages['built'] != loader or loader_stages['installed'] != loader:
            raise ValueError('Loader packaging source changed')
        joined = join_native_closures(loader_inventory, host['closure'], host['bridge']['bytes'])
        inspector.stage_host(runtime_root, dict(host, closure=joined), stage / 'native')
        # The interpreter, RPATH and native filenames are the existing selected
        # VM conventions, not a new alternate native search path.
        if packaging['interpreter'] != builder.INTERPRETER or packaging['rpath'] != builder.LIBRARY_PATH:
            raise ValueError('Selected loader packaging convention changed')
        manifest = contract.tree_manifest(guest_root)
        if manifest['entries'][contract.MLDR]['sha256'] != loader_stages['packaged']['sha256']:
            raise ValueError('Manifest did not retain the packaged loader')
        if inspector.inspect_guest(guest_root, guest_root / inspector.PARSER[1:]) != guest:
            raise ValueError('Selected-shaped guest closure differs after loader packaging')
        for name, observed in joined['libraries'].items():
            if inspector.record(stage / 'native' / name) != {k: observed[k] for k in ('bytes', 'sha256')}:
                raise ValueError('Joined native runtime changed after staging')
        if inspector.record(stage / 'native' / Path(inspector.HOST_BRIDGE).name) != host['bridge']:
            raise ValueError('Joined native bridge changed after staging')
        if inspector.record(built_loader) != loader or inspector.record(bridge) != host['bridge']:
            raise ValueError('Build inputs changed while packaging')
        packed = contract.encoded(manifest)
        native = contract.encoded(joined)
        (stage / 'runtime-manifest.json').write_bytes(packed)
        (stage / 'native-runtime.json').write_bytes(native)
        return {'format': 1, 'kind': 'disk-image-selected-runtime-preflight',
                'scope': 'same-build unadmitted selected-shaped payload',
                'runtime_manifest': contract.reference(packed),
                'native_runtime': contract.reference(native),
                'parser': guest['parser'], 'bridge': host['bridge'],
                'loader': loader_stages, 'loader_packaging': packaging,
                'guest_files': len(manifest['entries']), 'guest_bytes': manifest['bytes'],
                'native_files': len(joined['libraries']) + 1,
                'native_bytes': sum(row['bytes'] for row in joined['libraries'].values()) + host['bridge']['bytes'],
                'selected_runtime_qualified': False}
    except (OSError, ValueError, subprocess.SubprocessError):
        shutil.rmtree(stage)
        raise


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runtime-root', type=Path, required=True)
    p.add_argument('--build-root', type=Path, required=True)
    p.add_argument('--stage', type=Path, required=True)
    p.add_argument('--parser', type=Path, help='Inspect an explicitly built parser caller instead of the standalone test executable')
    args = p.parse_args()
    patchelf = shutil.which('patchelf')
    if not patchelf:
        raise ValueError('Selected loader packager requires patchelf')
    receipt = assemble(args.runtime_root.resolve(strict=True),
                       args.build_root.resolve(strict=True), args.stage, Path(patchelf),
                       parser=args.parser.resolve(strict=True) if args.parser else None)
    checkout = HERE.parents[1]
    receipt.update(source_sha=inspector.git_commit(checkout),
                   **inspector.pinned_disk_source(checkout))
    print(json.dumps(receipt, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
