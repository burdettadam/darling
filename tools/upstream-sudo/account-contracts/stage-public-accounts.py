#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Stage locked public accounts for the disposable ordinary supervisor VM.

Run with python3 -IB, an absolute completed stage, its independently pinned
image.json SHA256 and an empty private work directory on a nosuid mount.
Use the returned unadmitted stage for both the image and the VM's Darling
bootstrap tree. Never install these records into the Linux account database.
This fixture cannot authenticate users or provide a privileged account lookup.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import runpy
import secrets
import shutil
import tempfile

INSTALL = Path(__file__).resolve().parents[2] / 'install'
projection = runpy.run_path(str(INSTALL / 'verify-image-projection.py'))
complete = runpy.run_path(str(INSTALL / 'complete-image-envelope.py'))['complete']
contract = projection['contract']
require = contract.require
PUBLIC = {
    'private/etc/passwd': (
        b'root:*:0:0:System Administrator:/var/root:/bin/sh\n'
        b'ordinary:*:1000:1000:Ordinary User:/Users/ordinary:/bin/zsh\n'),
    'private/etc/group': b'wheel:*:0:root\nordinary:*:1000:ordinary\n',
}


def prepare(prefix, source, bundle):
    entries = bundle['entries']
    require(not bundle['aliases'] and not bundle['envelope']['runtime_admitted'],
            'requires an unadmitted stage without aliases')
    require(not (PUBLIC.keys() | {'private/etc/master.passwd'}) & entries.keys(),
            'account database already present')
    require(all(entries[p]['type'] == 'directory' for p in ('private', 'private/etc'))
            and os.readlink(source / 'tree/etc') == 'private/etc', 'unexpected guest layout')
    tree = prefix / 'libexec/darling'
    meta = prefix / 'share/darling/guest-metadata'
    shutil.copytree(source / 'tree', tree, symlinks=True)
    shutil.copytree(source / 'metadata', meta, symlinks=True)
    # Completed stages store regular files privately. Restore only the owner
    # execute bit needed by the installed-prefix importer.
    for path, row in entries.items():
        if row['type'] == 'file' and int(row['mode'], 8) & 0o100:
            (tree / path).chmod(0o700, follow_symlinks=False)
    for path, data in PUBLIC.items():
        with (tree / path).open('xb') as stream:
            stream.write(data)
    added = {p: dict(path=p, type='file', mode='0644', uid=0, gid=0) for p in PUBLIC}
    cli = meta / 'cli.json'
    catalog = contract.json_input(cli.read_bytes())
    catalog['entries'].extend(added.values())
    cli.write_text(json.dumps(catalog, separators=(',', ':')) + '\n')
    parser = contract.producer()
    manifest = meta / 'generation.manifest'
    hashes = parser.manifest_entries(manifest.read_bytes())
    hashes['cli.json'] = contract.digest(cli.read_bytes())
    manifest.write_text('darling-guest-metadata-generation 1\n' +
                        ''.join(f'{h} {p}\n' for p, h in hashes.items()))
    digest = contract.digest(manifest.read_bytes())
    parser.produce(tree, meta, digest)
    plan = {k: bundle['envelope'][k] for k in ('format', 'root', 'components', 'regular_aliases')}
    plan.update(kind='darling-complete-image-declarations', coverage='unverified',
                installation_complete=False, runtime_admitted=False, declarations_sha256=digest)
    return plan, added


def stage(source, expected, work):
    owner = projection['ordinary_owner']()
    require(not (source == work or source in work.parents or work in source.parents),
            'use separate stage and work directories')
    with contract.BoundDirectory(work, private=True) as parent, \
            contract.BoundDirectory(source, private=True) as src:
        fcntl.flock(parent.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(src.fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        require(not os.listdir(parent.fd) and os.fstatvfs(parent.fd).f_flag & os.ST_NOSUID,
                'requires empty private nosuid workspace')
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            root = Path(tmp)
            out = root / 'image'
            with projection['checked_stage'](src, owner, expected) as (_, before, _):
                plan, added = prepare(root / 'usr', source, before)
                (root / 'plan').write_text(json.dumps(plan))
                out.mkdir()
                result = complete(out, root / 'plan', secrets.token_hex(16), from_prefix=root / 'usr')
                require(result['status'] == 'completed-unadmitted', 'unexpected completion state')
                digest = contract.digest((out / 'image.json').read_bytes())
                with contract.BoundDirectory(out, private=True) as candidate, \
                        projection['checked_stage'](candidate, owner, digest) as (_, after, rows):
                    require(after['entries'] == {**before['entries'], **added}, 'guest metadata drift')
                    previous = {p: v for p, v in after['payloads'].items() if p not in PUBLIC}
                    require(previous == before['payloads'], 'guest payload drift')
                    for path, data in PUBLIC.items():
                        require((out / 'tree' / path).read_bytes() == data, 'account mismatch')
                    require(not any(row['native'][2] & 0o6000 for row in rows.values()), 'native set-ID')
            src.revalidate()
            parent.revalidate()
            contract.rename_no_replace(parent.fd, out.relative_to(work), 'image')
            return digest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('sha256')
    parser.add_argument('work', type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    print(stage(args.source, args.sha256, args.work))
