#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compose an unadmitted ordinary guest image from a clean CLI and a signed system stage."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
import delivery

spec = importlib.util.spec_from_file_location('envelope', HERE.parents[2] / 'install/complete-image-envelope.py')
envelope = importlib.util.module_from_spec(spec)
spec.loader.exec_module(envelope)
contract = envelope.contract
require = contract.require


def extend_catalog(metadata, declarations, additions, tree):
    parser = contract.producer()
    cli = metadata / 'cli.json'
    catalog = contract.json_input(cli.read_bytes())
    extra = parser.parse_declarations([('cli.json', additions.read_bytes())])
    rows = {row['path']: row for row in catalog['entries']}
    require(rows.get('usr/bin/sudo') == extra['usr/bin/sudo'] and
            extra['usr/bin/sudo']['mode'] == '0755', 'expected the ordinary CLI entry point')
    require(all(not int(row['mode'], 8) & 0o6000 for row in extra.values()), 'set-ID declaration')
    require(rows.keys() & extra.keys() == {'usr/bin/sudo'}, 'unexpected CLI declaration collision')
    rows.update(extra)
    catalog['entries'] = list(rows.values())
    seal_catalog(metadata, declarations, catalog, tree)
    return extra


def seal_catalog(metadata, declarations, catalog, tree):
    parser = contract.producer()
    cli = metadata / 'cli.json'
    cli.write_text(json.dumps(catalog, separators=(',', ':')) + '\n', encoding='ascii')
    generation = metadata / 'generation.manifest'
    hashes = parser.manifest_entries(generation.read_bytes())
    hashes['cli.json'] = delivery.digest(cli)
    generation.write_text('darling-guest-metadata-generation 1\n' +
                          ''.join(f'{digest} {name}\n' for name, digest in hashes.items()), encoding='ascii')
    declarations['declarations_sha256'] = delivery.digest(generation)
    parser.produce(tree, metadata, declarations['declarations_sha256'])


def restore_owner_execute(tree, rows):
    # Envelope storage is private (0600). Expose only the authored owner
    # execute bit to the dependency inspector on this verified copy.
    for row in rows:
        if row['type'] == 'file' and int(row['mode'], 8) & 0o100:
            (tree / row['path']).chmod(0o700, follow_symlinks=False)


def compose(prefix, plan, stage, build, output):
    require(os.getuid() != 0 and os.geteuid() == os.getuid(), 'ordinary builder required')
    require(os.statvfs(output.parent).f_flag & os.ST_NOSUID, 'use a private nosuid workspace')
    require(not os.path.lexists(output), 'output must be new')
    with tempfile.TemporaryDirectory(dir=output.parent) as name:
        work = Path(name)
        # Check every original byte before replacing the single shim in our private copy.
        base = work / 'base'
        base.mkdir(mode=0o700)
        authored = plan.read_bytes()
        envelope.complete(base, plan, secrets.token_hex(16), from_prefix=prefix)
        require(plan.read_bytes() == authored, 'base declarations changed')
        rows = (row for catalog in (base / 'metadata').glob('*.json')
                for row in contract.json_input(catalog.read_bytes())['entries'])
        restore_owner_execute(base / 'tree', rows)
        inspected = delivery.inspect(stage, base / 'tree', build, ['sudo'])
        require(not inspected['blockers'], str(inspected['blockers']))
        subprocess.run(['cmake', '-S', HERE, '-B', work / 'catalog'], check=True, stdout=subprocess.DEVNULL)
        tree = work / 'usr/libexec/darling'
        metadata = work / 'usr/share/darling/guest-metadata'
        for source, target in [('tree', tree), ('metadata', metadata)]:
            target.parent.mkdir(parents=True)
            (base / source).rename(target)
        ordinary = work / 'ordinary'
        shutil.copytree(stage, ordinary, symlinks=True)
        require(delivery.inventory(ordinary) == inspected['files'], 'staged bytes changed')
        (ordinary / 'usr/bin/sudo').chmod(0o755)
        change = delivery.apply_files(ordinary, tree, work / 'backup')
        require(change['cli'] and {p for p, v in change['files'].items() if v['existed']} == {'usr/bin/sudo'},
                'the only replaceable file is the shim')
        declarations = contract.json_input(authored)
        extra = extend_catalog(metadata, declarations, work / 'catalog/guest-metadata/cli.json', tree)
        require(extra.keys() == change['files'].keys() | change['directories'].keys(),
                'system stage and authored inventory differ')
        for path, info in delivery.inventory(ordinary).items():
            if info['kind'] != 'directory':
                require(not info['mode'] & 0o6000 and delivery.entry(tree / delivery.cli_path(path)) == info,
                        'system payload mismatch: ' + path)
        updated = work / 'declarations.json'
        updated.write_text(json.dumps(declarations) + '\n', encoding='ascii')
        output.mkdir(mode=0o700)
        return envelope.complete(output, updated, secrets.token_hex(16), from_prefix=work / 'usr')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('prefix', 'plan', 'stage', 'build', 'output'):
        parser.add_argument('--' + option, required=True, type=Path)
    os.umask(0o077)
    compose(**vars(parser.parse_args()))
