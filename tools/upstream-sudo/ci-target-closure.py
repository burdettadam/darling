"""Development-only CMake target and timing reports, not runtime/install closure."""
import argparse
from collections import defaultdict
import importlib.util
import json
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent


def load_manifest_paths():
    spec = importlib.util.spec_from_file_location('ci_manifest', HERE / 'manifest.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.RUNTIME_FILES


def target_graph(model, reply):
    if len(model['configurations']) != 1:
        raise ValueError('expected one configured build configuration')
    targets = model['configurations'][0]['targets']
    records = {target['id']: target for target in targets}
    if len(records) != len(targets):
        raise ValueError('duplicate target ID')
    details, dependencies = {}, {}
    for identifier, target in records.items():
        detail = json.loads((reply / target['jsonFile']).read_text())
        if detail['id'] != identifier:
            raise ValueError('target ID mismatch')
        details[identifier] = detail
        dependencies[identifier] = {dep['id'] for dep in detail.get('dependencies', [])}
        if not dependencies[identifier] <= records.keys():
            raise ValueError('unknown dependency ID')
    return records, details, dependencies


def reachable(dependencies, roots):
    stack, seen = list(roots), set()
    while stack:
        identifier = stack.pop()
        if identifier not in seen:
            seen.add(identifier)
            stack.extend(dependencies[identifier] - seen)
    return seen


def closures(model, reply, seeds):
    records, _, dependencies = target_graph(model, reply)
    return records, {seed: reachable(dependencies,
        (identifier for identifier, target in records.items() if target['name'] == seed))
        for seed in seeds}


def artifact_candidates(details, paths):
    # Exact basenames only; include all matches instead of silently picking a
    # potentially wrong architecture or producer. Missing paths may be
    # install-time aliases or generated resources, not proof of absence.
    by_name = defaultdict(set)
    for identifier, target in details.items():
        for artifact in target.get('artifacts', []):
            by_name[PurePosixPath(artifact['path']).name].add(identifier)
    return {path: set(by_name[PurePosixPath(path).name]) for path in paths}


def leaf_candidates(details, units, selected):
    result = {}
    for name, unit in units.items():
        if not unit.get('leaf'):
            continue
        dirs = [PurePosixPath(path) for path in unit.get('dirs', [unit.get('dir')]) if path]
        members = {identifier for identifier, detail in details.items()
                   if any(PurePosixPath(detail.get('paths', {}).get('source', '')).is_relative_to(path)
                          for path in dirs)}
        if members:
            result[name] = (len(members), len(members & selected))
    return result


def ninja_timings(path):
    # Ninja may report several outputs of one rule. Deduplicate by the rule
    # hash and start/end; these are summed edge elapsed times, not wall time.
    totals, seen = defaultdict(lambda: [0, 0]), set()
    with path.open() as stream:
        if stream.readline().strip() not in ('# ninja log v5', '# ninja log v6'):
            raise ValueError('unsupported Ninja timing log')
        for line in stream:
            fields = line.rstrip('\n').split('\t')
            if len(fields) != 5:
                continue
            start, end, _, output, command = fields
            start, end = int(start), int(end)
            if end < start:
                raise ValueError('negative Ninja timing')
            key = (start, end, command)
            if key in seen:
                continue
            seen.add(key)
            parts = PurePosixPath(output).parts
            owners = [part[:-4] for part in parts if part.endswith('.dir')]
            label = owners[-1] if owners else 'other-generated-and-link'
            totals[label][0] += 1
            totals[label][1] += end - start
    return dict(totals)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path)
    parser.add_argument('--ninja-timings', action='store_true')
    args = parser.parse_args()
    if args.ninja_timings:
        totals = ninja_timings(args.build / '.ninja_log')
        print(f'Ninja timing: {sum(row[0] for row in totals.values())} unique timed edges')
        for name, (count, milliseconds) in sorted(totals.items(), key=lambda item: -item[1][1])[:20]:
            print(f'Ninja target {name}: {count} edges, {milliseconds / 1000:.2f} summed elapsed s')
        return
    reply = args.build / '.cmake/api/v1/reply'
    indexes = sorted(reply.glob('index-*.json'))
    if len(indexes) != 1:
        raise ValueError('expected exactly one fresh CMake File API index')
    index = json.loads(indexes[0].read_text())
    model = json.loads((reply / index['reply']['codemodel-v2']['jsonFile']).read_text())
    records, details, dependencies = target_graph(model, reply)
    seeds = ('mldr', 'dyld', 'adhoc-sign', 'darlingserver', 'shellspawn', 'system_kernel',
             'libsystem_kernel', 'pam', 'util', 'crypto', 'ssl', 'OpenDirectory', 'system', 'System')
    result = {seed: reachable(dependencies,
              (identifier for identifier, target in records.items() if target['name'] == seed))
              for seed in seeds}
    print(f'Configured targets: {len(records)}')
    for seed, ids in result.items():
        print(f'{seed}: {len(ids)} targets' if ids else f'{seed}: not found')
    candidates = artifact_candidates(details, load_manifest_paths())
    print('Runtime manifest artifact matches (candidate basenames only):')
    for path, ids in sorted(candidates.items()):
        names = ', '.join(sorted(records[identifier]['name'] for identifier in ids))
        print(f'{path}: {names or "unresolved"}' + (' (ambiguous)' if len(ids) > 1 else ''))
    exact = {identifier for ids in candidates.values() for identifier in ids}
    union = set().union(*result.values(), reachable(dependencies, exact))
    print(f'Candidate union: {len(union)} / {len(records)} configured targets')
    units = json.loads((HERE.parents[0] / 'ci/units.json').read_text())['units']
    for name, (count, included) in sorted(leaf_candidates(details, units, union).items()):
        print(f'Leaf {name}: {count} targets, {included} in candidate union (not a removal proof)')
    print('Candidate targets (not a verified runtime/install closure):')
    for name in sorted({records[identifier]['name'] for identifier in union}):
        print(name)
    if not result['mldr']:
        raise ValueError('required loader target not found')


if __name__ == '__main__':
    main()
