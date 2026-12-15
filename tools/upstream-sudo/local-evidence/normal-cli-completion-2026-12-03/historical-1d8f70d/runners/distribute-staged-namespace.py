#!/usr/bin/env python3
"""Join measured stage paths to existing configured installer provenance."""
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat

base = Path('/workspace/scratch/77906fa79d60')
evidence = Path(__file__).resolve().parent
inventory_path = evidence / 'staged-namespace-1d8f70d.json'
graph_path = base / 'normal-cli-build-evidence/configured-inventory-1d8f70d.json'
inventory = json.loads(inventory_path.read_text())
graph = json.loads(graph_path.read_text())
entries = {row['path']: row for row in inventory['entries']}
undeclared = set(inventory['undeclared_paths'])
explicit = defaultdict(list)
directory_rules = []


def origin(row):
    detail = next((item for item in row.get('origin', []) if 'line' in item), {})
    return dict(component=row['component'], file=detail.get('file'), line=detail.get('line'))


for row in graph['explicit_install_paths']:
    prefix = '/usr/libexec/darling/'
    if row['destination'].startswith(prefix):
        explicit[row['destination'][len(prefix):]].append(dict(
            origin(row), binding='explicit-install-destination', source=row['source']))

for row in graph['installers']:
    if row['type'] != 'directory':
        continue
    destination = row['destination']
    if destination == 'libexec/darling':
        destination = ''
    elif destination.startswith('libexec/darling/'):
        destination = destination[len('libexec/darling/'):]
    else:
        continue
    for item in row.get('paths', []):
        relative = item['from'] if isinstance(item, dict) else item
        source_candidates = [base / 'normal-cli-source' / relative,
                             base / 'normal-cli-build' / relative]
        source = next((path for path in source_candidates if path.is_dir()), None)
        if source is None:
            continue
        suffix = item.get('to', '.') if isinstance(item, dict) else Path(relative).name
        prefix = PurePosixPath(destination, suffix).as_posix()
        if prefix == '.':
            prefix = ''
        directory_rules.append(dict(origin(row), prefix=prefix, source=str(source)))

hashes = {}


def source_matches(path, actual):
    try:
        st = path.lstat()
    except FileNotFoundError:
        return False
    kind = ('directory' if stat.S_ISDIR(st.st_mode) else 'file' if stat.S_ISREG(st.st_mode)
            else 'symlink' if stat.S_ISLNK(st.st_mode) else 'other')
    if kind != actual['type']:
        return False
    if kind == 'symlink':
        return os.readlink(path) == actual['target']
    if kind == 'file':
        key = (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)
        if key not in hashes:
            h = hashlib.sha256()
            with path.open('rb') as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    h.update(block)
            hashes[key] = h.hexdigest()
        return st.st_size == actual['size'] and hashes[key] == actual['sha256']
    return kind == 'directory'


provenance = []
producer_counts = Counter()
producer_types = defaultdict(Counter)
resolution = Counter()
for path in sorted(undeclared):
    actual = entries[path]
    candidates = list(explicit.get(path, []))
    for rule in directory_rules:
        prefix = rule['prefix']
        if prefix and path != prefix and not path.startswith(prefix + '/'):
            continue
        relative = path[len(prefix):].lstrip('/') if prefix else path
        source = Path(rule['source']) / relative
        if source_matches(source, actual):
            candidates.append(dict(component=rule['component'], file=rule['file'],
                                   line=rule['line'], binding='directory-rule-and-matching-payload',
                                   source=str(source)))
    producers = sorted({(row['component'], row['file'], row['line']) for row in candidates})
    state = 'one-producer' if len(producers) == 1 else 'multiple-producers' if producers else 'unresolved'
    resolution[state] += 1
    if len(producers) == 1:
        key = producers[0]
        producer_counts[key] += 1
        producer_types[key][actual['type']] += 1
    provenance.append(dict(path=path, type=actual['type'], resolution=state, candidates=candidates))


def categories(depth, selected):
    counts = Counter('/'.join(path.split('/')[:depth]) for path in selected)
    return [dict(path=path, entries=count) for path, count in counts.most_common()]


summary = dict(
    kind='actual-staged-undeclared-path-distribution',
    source_root='1d8f70db98ef1e72ac9ec40d46254a84f951a5f6',
    inventory_sha256=hashlib.sha256(inventory_path.read_bytes()).hexdigest(),
    configured_graph_sha256=hashlib.sha256(graph_path.read_bytes()).hexdigest(),
    guest_paths=len(entries), undeclared_paths=len(undeclared),
    all_by_top_level=categories(1, entries),
    undeclared_by_top_level=categories(1, undeclared),
    undeclared_by_two_levels=categories(2, undeclared),
    undeclared_by_three_levels=categories(3, undeclared),
    undeclared_types=dict(Counter(entries[path]['type'] for path in undeclared)),
    resolution=dict(resolution),
    one_producer_groups=[dict(component=key[0], file=key[1], line=key[2], entries=count,
                              types=dict(producer_types[key]))
                         for key, count in producer_counts.most_common()],
    mapping_limits=[
        'Explicit installer destinations are attributed to their configured source producer.',
        'Directory rules are matched only when the source path kind and installed regular-file hash or literal symlink target agree; directories have kind/path matching only.',
        'Multiple matching producers remain ambiguous; unresolved install(CODE), generated ancestors and other outputs are not guessed.',
        'Producer and native ownership observations do not author guest policy or establish complete metadata coverage.',
    ], guest_execution=False, production_source_changes=False)
(evidence / 'staged-distribution-1d8f70d-summary.json').write_text(json.dumps(summary, indent=2) + '\n')
(evidence / 'staged-distribution-1d8f70d-provenance.json').write_text(json.dumps(
    dict(summary=summary, undeclared_provenance=provenance), indent=2) + '\n')
print(json.dumps({key: summary[key] for key in ['guest_paths', 'undeclared_paths',
      'undeclared_types', 'undeclared_by_top_level', 'resolution']}, indent=2))
print(json.dumps(summary['one_producer_groups'][:12], indent=2))
