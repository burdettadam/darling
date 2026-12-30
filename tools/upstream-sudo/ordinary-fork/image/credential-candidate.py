#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a separate, unadmitted guest-only sudo candidate on private nosuid storage."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import runpy
import secrets
import shutil
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
import delivery
from sudo_evidence.inventory import SUDO_COMMIT

projection = runpy.run_path(str(HERE.parents[2] / 'install/verify-image-projection.py'))
compose = runpy.run_path(str(HERE / 'compose.py'))
contract = projection['contract']
require = contract.require
ENTRY = 'usr/bin/sudo'


def verify_stage(stage, build, tree, bundle, inspection_sha256, inspection):
    raw = inspection.read_bytes()
    require(contract.digest(raw) == inspection_sha256, 'inspection digest changed')
    expected = contract.json_input(raw)
    checked = delivery.inspect(stage, tree, build, ['sudo'])
    require(not checked['blockers'] and expected['blockers'] == [], 'system inspection failed')
    require(checked['source_cohort']['sudo'] == {'commit': SUDO_COMMIT}, 'incorrect upstream sudo')
    require(checked == expected, 'system receipt mismatch')
    require(checked['files'][ENTRY]['mode'] == 0o4755, 'unexpected system stage mode')
    for key, record in checked['files'].items():
        path = delivery.cli_path(key)
        row = bundle['entries'][path]
        require(row['type'] == record['kind'] and row['uid'] == row['gid'] == 0, 'identity: ' + path)
        require(int(row['mode'], 8) == (0o755 if path == ENTRY else record['mode']), 'mode: ' + path)
        if record['kind'] == 'file':
            require(delivery.digest(tree / path) == record['sha256'] == bundle['payloads'][path]['sha256'],
                    'payload: ' + path)
        elif record['kind'] == 'symlink':
            require(row['target'] == record['target'], 'link: ' + path)


def candidate(ordinary, image_sha256, stage, build, inspection, inspection_sha256, output):
    owner = projection['ordinary_owner']()
    for path in (ordinary, stage, build):
        require(path.resolve(strict=True) not in output.resolve().parents, 'output beneath an input')
    require(os.statvfs(output.parent).f_flag & os.ST_NOSUID, 'nosuid workspace required')
    require(not os.path.lexists(output), 'output already exists')
    with contract.BoundDirectory(output.parent, private=True) as parent, \
            tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        work = Path(tmp)
        prefix = work / 'usr'
        tree = prefix / 'libexec/darling'
        metadata = prefix / 'share/darling/guest-metadata'
        result = work / 'result'
        with contract.BoundDirectory(ordinary, private=True) as source:
            fcntl.flock(source.fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
            with projection['checked_stage'](source, owner, image_sha256) as (_, original, _):
                image = original['envelope']
                require(not original['aliases'] and image['runtime_admitted'] is False,
                        'requires an unadmitted image without hardlink aliases')
                base = dict(path=ENTRY, type='file', mode='0755', uid=0, gid=0)
                require(original['entries'][ENTRY] == base, 'expected ordinary sudo control')
                shutil.copytree(ordinary / 'tree', tree, symlinks=True)
                shutil.copytree(ordinary / 'metadata', metadata, symlinks=True)
                compose['restore_owner_execute'](tree, original['entries'].values())
                verify_stage(stage, build, tree, original, inspection_sha256, inspection)
                # No native set-ID mode, provider selection or admission is issued here.
                cli = metadata / 'cli.json'
                catalog = contract.json_input(cli.read_bytes())
                entry, = [item for item in catalog['entries'] if item['path'] == ENTRY]
                entry['mode'] = '4755'
                plan = {key: image[key] for key in ('format', 'root', 'components', 'regular_aliases')}
                plan.update(kind='darling-complete-image-declarations', coverage='unverified',
                            installation_complete=False, runtime_admitted=False)
                compose['seal_catalog'](metadata, plan, catalog, tree)
                authored = work / 'declarations.json'
                authored.write_text(json.dumps(plan), encoding='ascii')
                result.mkdir(mode=0o700)
                receipt = compose['envelope'].complete(result, authored, secrets.token_hex(16), from_prefix=prefix)
                require(receipt['status'] == 'completed-unadmitted', 'unexpected completion state')
                digest = delivery.digest(result / 'image.json')
                with contract.BoundDirectory(result, private=True) as out, \
                        projection['checked_stage'](out, owner, digest) as (_, final, rows):
                    require(final['payloads'] == original['payloads'] and
                            final['entries'] == {**original['entries'], ENTRY: dict(base, mode='4755')},
                            'unexpected candidate change')
                    require(not any(row['native'][2] & 0o6000 for row in rows.values()), 'native set-ID')
        parent.revalidate()
        contract.rename_no_replace(parent.fd, result.relative_to(output.parent), output.name)
        return digest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('ordinary', 'stage', 'build', 'inspection', 'output'):
        parser.add_argument('--' + option, required=True, type=Path)
    for option in ('image-sha256', 'inspection-sha256'):
        parser.add_argument('--' + option, required=True)
    os.umask(0o077)
    print(candidate(**vars(parser.parse_args())))
