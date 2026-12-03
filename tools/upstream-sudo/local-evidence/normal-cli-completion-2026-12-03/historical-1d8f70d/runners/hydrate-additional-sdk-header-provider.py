#!/usr/bin/env python3
"""Materialize one explicitly selected pinned SDK header provider, preserving a receipt."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('spec', type=Path)
args = parser.parse_args()
spec = json.loads(args.spec.read_text())
base = Path(__file__).resolve().parent
root = base / 'normal-cli-source'
destination = root / spec['path']
evidence = base / spec['evidence_directory']
evidence.mkdir(exist_ok=False)
environment = dict(os.environ, GIT_TERMINAL_PROMPT='0', GIT_LFS_SKIP_SMUDGE='1')
receipt = dict(spec, time_utc=datetime.now(timezone.utc).isoformat(),
               spec_sha256=hashlib.sha256(args.spec.read_bytes()).hexdigest(),
               commands=[], sparse=True, code_changes=False,
               optional_components_enabled=False, lfs_payloads_requested=False,
               system_installation=False, guest_execution=False, completed=False)
started = time.monotonic()


def git(path, *argv):
    return subprocess.check_output(['git', '-C', str(path), *argv], text=True).strip()


try:
    if destination.exists() and any(destination.iterdir()):
        raise ValueError('Refusing a nonempty provider destination')
    if git(root, 'rev-parse', 'HEAD') != spec['root_pin']:
        raise ValueError('Source root does not match the expected pin')
    declared = git(root, 'ls-tree', 'HEAD', '--', spec['path'])
    if declared != '160000 commit ' + spec['pin'] + '\t' + spec['path']:
        raise ValueError('Provider pin is not the declared gitlink')
    with (evidence / 'hydrate.log').open('xb') as log:
        def run(argv):
            receipt['commands'].append(argv)
            subprocess.run(argv, cwd=destination if destination.exists() else root,
                           env=environment, stdout=log, stderr=subprocess.STDOUT,
                           check=True, timeout=180)
        run(['git', 'init', '--quiet', str(destination)])
        run(['git', 'remote', 'add', 'origin', spec['url']])
        run(['git', 'config', 'core.sparseCheckout', 'true'])
        (destination / '.git/info/sparse-checkout').write_text(
            '\n'.join(spec['sparse_patterns']) + '\n')
        run(['git', 'fetch', '--quiet', '--filter=blob:none', '--no-tags', '--depth=1',
             'origin', spec['pin']])
        run(['git', 'checkout', '--quiet', '--detach', spec['pin']])
    receipt.update(head=git(destination, 'rev-parse', 'HEAD'),
                   tree=git(destination, 'rev-parse', 'HEAD^{tree}'),
                   status=git(destination, 'status', '--porcelain=v1'))
    if receipt['head'] != spec['pin'] or receipt['status']:
        raise ValueError('Hydrated provider is not exact and clean')
    tracked = subprocess.check_output(['git', '-C', str(destination), 'ls-files', '-z'])
    materialized = [name.decode() for name in tracked.split(b'\0')
                    if name and (destination / name.decode()).exists()]
    attributes = subprocess.check_output(
        ['git', '-C', str(destination), 'check-attr', '--cached', '--stdin', '-z', 'filter'],
        input=b'\0'.join(name.encode() for name in materialized) + b'\0')
    rows = attributes.decode().split('\0')
    lfs = [rows[index] for index in range(0, len(rows) - 2, 3)
           if rows[index + 2] == 'lfs']
    if lfs:
        raise ValueError('Provider materialized scope requires separate LFS handling')
    links = []
    for relative in spec['sdk_links']:
        link = root / relative
        if not link.is_symlink() or not link.is_file():
            raise ValueError('Required SDK file link is unresolved: ' + relative)
        links.append(dict(link=relative, target=os.readlink(link),
                          resolved=str(link.resolve().relative_to(root)),
                          sha256=hashlib.sha256(link.read_bytes()).hexdigest()))
    receipt.update(materialized_tracked_files=len(materialized),
                   materialized_paths=materialized, lfs_filter_paths=lfs, sdk_links=links,
                   root_head=git(root, 'rev-parse', 'HEAD'),
                   root_status=git(root, 'status', '--porcelain=v1'))
    if receipt['root_status']:
        raise ValueError('Source root is dirty after hydration')
    receipt['completed'] = True
except Exception as error:
    receipt['error'] = str(error)
finally:
    receipt['seconds'] = round(time.monotonic() - started, 3)
    (evidence / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps({key: receipt.get(key) for key in [
    'completed', 'seconds', 'head', 'tree', 'status', 'materialized_tracked_files',
    'lfs_filter_paths', 'root_status', 'error']}, indent=2))
raise SystemExit(0 if receipt['completed'] else 1)
