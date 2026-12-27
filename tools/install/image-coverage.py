#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only diagnostic for the actual CLI install's complete-image gap.

Native facts are observations, never guest declarations. A clean report
does not publish a generation, verify payload bytes, or admit guest access.
"""
import argparse
import collections
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys

HERE = Path(__file__).resolve()


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


contract = load('coverage_publisher', HERE.with_name('publish-image-generation.py'))
envelope = load('coverage_envelope', HERE.with_name('complete-image-envelope.py'))
# Diagnostic limit, deliberately separate from the stricter publisher bound.
SCAN_LIMIT = 65536
SAMPLE_LIMIT = 24


def summary(items):
    items = sorted(items)
    return {'count': len(items), 'sample': items[:SAMPLE_LIMIT]}


def by_tree(paths):
    counts = collections.Counter('/'.join(path.split('/')[:2]) for path in paths)
    return [{'path_prefix': path, 'count': count} for path, count in counts.most_common(SAMPLE_LIMIT)]


def public_mode(entry):
    mode = int(entry['mode'], 8)
    if entry['type'] == 'directory':
        return mode & 0o555 == 0o555
    if entry['type'] == 'file':
        return mode & 0o444 == 0o444 and mode & 0o111 in (0, 0o111)
    return mode == 0o777


def native_projection_mode(entry, row):
    observed = stat.S_IMODE(row['native'][2])
    if entry['type'] == 'directory':
        return observed in (0o555, 0o755)
    if entry['type'] == 'symlink':
        return observed == 0o777 and row['native'][5] == 1
    public = 0o555 if int(entry['mode'], 8) & 0o111 else 0o444
    return observed in (public, public | 0o200)


def projection_partition(entries, plan):
    """Describe required private paths, including descendants of private dirs.

    This is only a lexical authoring diagnosis. In particular, no part of this
    result authorizes projecting the rest or opening a private object.
    """
    restricted = set()
    roots = set()
    root_private = plan is not None and not public_mode(dict(plan['root'], type='directory'))
    if root_private:
        roots.add('.')
    # Lexical parent names sort before descendants, even with arbitrary text.
    for path in sorted(entries):
        parent = path.rpartition('/')[0]
        inherited = root_private
        while parent and not inherited:
            inherited = parent in restricted
            parent = parent.rpartition('/')[0]
        private = not public_mode(entries[path])
        if private or inherited:
            restricted.add(path)
            if not inherited:
                roots.add(path)
    crossing = None if plan is None else [
        group for group in plan['regular_aliases']
        if any(path in restricted for path in group) and any(path not in restricted for path in group)
    ]
    return restricted, roots, crossing


def projection_mode_pairs(entries, rows, paths):
    """Group observable mismatches by explicit kind and both permission modes."""
    counts = collections.defaultdict(list)
    for path in sorted(paths):
        entry = entries[path]
        observed = format(stat.S_IMODE(rows[path]['native'][2]), '04o')
        counts[(entry['type'], entry['mode'], observed)].append(path)
    return [{'type': kind, 'authored_mode': mode, 'native_mode': native, **summary(names)}
            for (kind, mode, native), names in sorted(counts.items(), key=lambda item: (-len(item[1]), item[0]))[:SAMPLE_LIMIT]]


def compare(entries, rows, plan, manifest_digest, components):
    paths = set(rows) - {''}
    authored_paths = set(entries)
    common = paths & authored_paths
    wrong_type = {p for p in common if entries[p]['type'] != rows[p]['type']}
    wrong_target = {p for p in common - wrong_type
                    if entries[p]['type'] == 'symlink' and entries[p]['target'] != rows[p]['target']}
    missing_parents = set()
    for path in entries:
        parts = path.split('/')
        for index in range(1, len(parts)):
            parent = '/'.join(parts[:index])
            if entries.get(parent, {}).get('type') != 'directory':
                missing_parents.add(parent)
    groups = collections.defaultdict(list)
    for path in paths:
        if rows[path]['type'] == 'file':
            groups[rows[path]['native'][:2]].append(path)
    observed_aliases = sorted(sorted(group) for group in groups.values() if len(group) > 1)
    external_links = {p for group in groups.values() for p in group
                      if rows[p]['native'][5] != len(group)}
    authored_aliases = None if plan is None else plan['regular_aliases']
    aliases_match = authored_aliases == observed_aliases if plan is not None else False
    source_matches_plan = (plan is not None and plan['declarations_sha256'] == manifest_digest
                           and plan['components'] == components)
    graph = {'unlisted_physical': summary(paths - authored_paths),
             'declared_missing': summary(authored_paths - paths),
             'missing_declared_ancestors': summary(missing_parents),
             'type_mismatch': summary(wrong_type), 'link_target_mismatch': summary(wrong_target),
             'external_regular_links': summary(external_links)}
    # Private native staging and a public runtime projection are distinct.
    # Only an explicitly authored empty sticky leaf can be copied as a
    # private directory without traversing writable native contents.
    authored_empty = envelope.authored_empty_sticky_leaves(entries)
    physical_parents = {p.rsplit('/', 1)[0] for p in paths if '/' in p}
    native_writable = {p for p in paths if rows[p]['type'] != 'symlink' and rows[p]['native'][2] & 0o022}
    isolated_sticky_leaves = {p for p in native_writable & authored_empty
                              if rows[p]['type'] == 'directory' and stat.S_IMODE(rows[p]['native'][2]) == 0o1777
                              and p not in physical_parents}
    native_stage_blockers = native_writable - isolated_sticky_leaves
    if rows['']['native'][2] & 0o022:
        native_stage_blockers.add('.')
    protected_only = {p for p, entry in entries.items() if not public_mode(entry)}
    native_mismatch = {p for p in common - wrong_type if not native_projection_mode(entries[p], rows[p])}
    restricted, restricted_roots, crossing = projection_partition(entries, plan)
    public_native_mismatch = native_mismatch - restricted
    root_projection_mode = (plan is not None and
                            public_mode(dict(plan['root'], type='directory')) and
                            native_projection_mode(dict(plan['root'], type='directory'), rows['']))
    structural = (source_matches_plan and aliases_match and len(paths) <= contract.MAX_ENTRIES
                  and not any(v['count'] for v in graph.values()))
    return {'format': 1, 'kind': 'cli-image-coverage-diagnostic',
            'status': 'observed', 'declared_entries': len(entries), 'observed_entries': len(paths),
            'publisher_entry_bound': contract.MAX_ENTRIES,
            'publisher_entry_bound_exceeded': len(paths) > contract.MAX_ENTRIES,
            'manifest_sha256': manifest_digest, 'components': components,
            'authored_plan_present': plan is not None, 'authored_plan_matches_catalogs': source_matches_plan,
            'observed_alias_groups': len(observed_aliases), 'observed_alias_sample': [summary(group) for group in observed_aliases[:SAMPLE_LIMIT]],
            'authored_aliases_match_observation': aliases_match, 'graph': graph,
            'largest_unlisted_subtrees': by_tree(sorted(paths - authored_paths)),
            'largest_private_subtrees': by_tree(sorted(protected_only)),
            'private_or_partial_execute_declarations': summary(protected_only),
            'native_public_mode_mismatches': summary(native_mismatch),
            'projection_privacy_partition': {
                'restricted_roots': summary(restricted_roots),
                'restricted_paths_including_descendants': summary(restricted),
                'cross_partition_authored_alias_groups': None if crossing is None else
                    {'count': len(crossing), 'sample': [summary(group) for group in crossing[:SAMPLE_LIMIT]]},
                'public_path_native_mode_mismatches': summary(public_native_mismatch),
                'public_path_native_mode_pairs': projection_mode_pairs(entries, rows, public_native_mismatch),
                'runtime_partition_admitted': False,
            },
            'native_stage_writable_blockers': summary(native_stage_blockers),
            'native_stage_empty_sticky_leaves': summary(isolated_sticky_leaves),
            'root_public_mode_candidate': root_projection_mode,
            'structural_candidate_only': structural,
            'public_projection_structural_candidate_only': (structural and root_projection_mode and
                                                            not protected_only and not native_mismatch),
            'payload_bytes_verified': False, 'generation_published': False, 'runtime_admitted': False}


def inspect(prefix, plan_path=None, *, owner=(0, 0)):
    parser = contract.producer()
    with contract.BoundDirectory(prefix / 'share/darling/guest-metadata') as metadata, \
            contract.BoundDirectory(prefix / 'libexec/darling') as tree:
        def catalogs():
            mount = contract.mount_id(metadata.fd)
            raw = contract.read_regular(metadata.fd, 'generation.manifest', contract.MAX_MANIFEST, mount, owner)
            declared = parser.manifest_entries(raw)
            budget = contract.MAX_METADATA
            contents = []
            for name, expected in declared.items():
                data = contract.read_regular(metadata.fd, name, budget, mount, owner)
                contract.require(contract.digest(data) == expected, 'catalog digest mismatch: ' + name)
                budget -= len(data)
                contents.append((name, data))
            return raw, contents
        before = catalogs()
        entries = parser.parse_declarations(before[1])
        rows = contract.inventory(tree.fd, owner, contract.mount_id(tree.fd), limit=SCAN_LIMIT)
        plan = None
        if plan_path is not None:
            with contract.BoundDirectory(plan_path.parent) as directory:
                plan_owner = os.geteuid(), os.getegid()
                raw = contract.read_regular(directory.fd, plan_path.name, contract.MAX_METADATA,
                                            contract.mount_id(directory.fd), plan_owner)
                plan = envelope.authored(raw, parser)
                directory.revalidate()
        contract.require(catalogs() == before, 'catalog selection changed during observation')
        metadata.revalidate()
        tree.revalidate()
        return compare(entries, rows, plan, contract.digest(before[0]), sorted(n[:-5] for n, _ in before[1]))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--prefix', type=Path, required=True)
    cli.add_argument('--plan', type=Path)
    cli.add_argument('--ordinary-prefix', action='store_true',
                     help='inspect a private install owned by the current non-root user and group')
    args = cli.parse_args()
    try:
        if args.ordinary_prefix:
            projection = load('coverage_projection', HERE.with_name('verify-image-projection.py'))
            report = inspect(args.prefix, args.plan, owner=projection.ordinary_owner())
        else:
            report = inspect(args.prefix, args.plan)
    except (OSError, ValueError) as error:
        report = {'format': 1, 'kind': 'cli-image-coverage-diagnostic', 'status': 'unavailable',
                  'problem': str(error), 'payload_bytes_verified': False,
                  'generation_published': False, 'runtime_admitted': False}
    if args.ordinary_prefix:
        report['development_untrusted'] = True
    print(json.dumps(report, sort_keys=True))
    # Coverage is advisory evidence. The full publication/admission gates are
    # separate and must never be inferred from this command's exit status.
    return 0 if report.get('public_projection_structural_candidate_only') else 2


if __name__ == '__main__':
    sys.exit(main())
