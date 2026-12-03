#!/usr/bin/env python3
"""Observe a completed private Darling installation without following links."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import stat


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    receipt = json.loads(args.receipt.read_text())
    stage = args.stage.resolve()
    if receipt.get('status') != 'passed' or receipt.get('stage') != str(stage):
        parser.error('A successful installation receipt for this exact stage is required')
    lower = stage / 'usr/libexec/darling'
    catalogs = stage / 'usr/share/darling/guest-metadata'
    if not lower.is_dir() or lower.is_symlink():
        parser.error('Expected a real private installed guest root')
    if args.output.exists():
        parser.error('Refusing to replace an earlier inventory')

    entries = []
    identities = defaultdict(list)
    file_hashes = {}
    stack = [lower]
    while stack:
        directory = stack.pop()
        with os.scandir(directory) as iterator:
            children = sorted(iterator, key=lambda entry: entry.name)
        for entry in children:
            path = Path(entry.path)
            s = entry.stat(follow_symlinks=False)
            identity = (s.st_dev, s.st_ino)
            kind = ('directory' if stat.S_ISDIR(s.st_mode) else
                    'file' if stat.S_ISREG(s.st_mode) else
                    'symlink' if stat.S_ISLNK(s.st_mode) else 'other')
            row = dict(path=path.relative_to(lower).as_posix(), type=kind,
                       native_uid=s.st_uid, native_gid=s.st_gid,
                       native_mode=f'{stat.S_IMODE(s.st_mode):04o}',
                       size=s.st_size, native_device=s.st_dev,
                       native_inode=s.st_ino, native_nlink=s.st_nlink)
            identities[identity].append(row['path'])
            if kind == 'directory':
                stack.append(path)
            elif kind == 'symlink':
                row['target'] = os.readlink(path)
            elif kind == 'file':
                if identity not in file_hashes:
                    file_hashes[identity] = digest(path)
                    after = path.stat(follow_symlinks=False)
                    if (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns,
                            after.st_ctime_ns) != (s.st_dev, s.st_ino, s.st_size,
                                                  s.st_mtime_ns, s.st_ctime_ns):
                        raise RuntimeError('Installed file changed during inventory: ' + str(path))
                row['sha256'] = file_hashes[identity]
            entries.append(row)
    entries.sort(key=lambda row: row['path'])

    declarations = defaultdict(list)
    catalog_records = []
    for path in sorted(catalogs.glob('*.json')):
        document = json.loads(path.read_text())
        if document.get('kind') != 'darling-guest-metadata-declarations':
            continue
        component = document['component']
        catalog_records.append(dict(name=path.name, component=component,
                                    sha256=digest(path), coverage=document.get('coverage'),
                                    runtime_admitted=document.get('runtime_admitted'),
                                    entries=len(document['entries'])))
        for row in document['entries']:
            declarations[row['path']].append(dict(row, component=component))

    physical = {row['path']: row for row in entries}
    absent = sorted(set(declarations) - set(physical))
    undeclared = sorted(set(physical) - set(declarations))
    duplicate = {path: rows for path, rows in declarations.items() if len(rows) != 1}
    shape_mismatches = []
    for path in sorted(set(physical) & set(declarations)):
        for declared in declarations[path]:
            actual = physical[path]
            if (declared['type'] != actual['type'] or
                    (declared['type'] == 'symlink' and
                     declared['target'] != actual.get('target'))):
                shape_mismatches.append(dict(path=path, declared=declared, actual=actual))
    alias_groups = sorted((sorted(paths) for paths in identities.values() if len(paths) > 1),
                          key=lambda paths: paths[0])
    summary = dict(
        kind='observed-private-installed-namespace', stage=str(stage), lower=str(lower),
        receipt=str(args.receipt.resolve()), receipt_sha256=digest(args.receipt),
        entries=len(entries), types=dict(Counter(row['type'] for row in entries)),
        unique_native_objects_including_root=len(identities) + 1,
        hardlink_alias_groups=len(alias_groups),
        hardlink_alias_savings=sum(len(paths) - 1 for paths in alias_groups),
        regular_file_logical_bytes=sum(row['size'] for row in entries if row['type'] == 'file'),
        unique_regular_file_bytes=sum(next(physical[path]['size'] for path in paths)
                                      for key, paths in identities.items() if key in file_hashes),
        declared_paths=len(declarations), catalogs=catalog_records,
        undeclared_paths=len(undeclared), declarations_absent_from_stage=len(absent),
        duplicate_declarations=len(duplicate), shape_mismatches=len(shape_mismatches),
        image_entry_limit=4096, authority_object_limit=1024,
        fits_image_entry_limit=len(entries) <= 4096,
        fits_authority_object_limit=len(identities) + 1 <= 1024,
        native_ownership_is_guest_policy=False, complete_guest_metadata=False,
        published_generation=False, guest_execution=False, runtime_qualified=False)
    output = dict(summary=summary, entries=entries, hardlink_aliases=alias_groups,
                  undeclared_paths=undeclared, absent_declarations=absent,
                  duplicate_declarations=duplicate, shape_mismatches=shape_mismatches)
    args.output.write_text(json.dumps(output, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
