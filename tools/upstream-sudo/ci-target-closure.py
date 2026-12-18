"""Development-only CMake target closure report, not a runtime/install closure."""
import argparse
import json
from pathlib import Path


def closures(model, reply, seeds):
    if len(model['configurations']) != 1:
        raise ValueError('expected one configured build configuration')
    targets = model['configurations'][0]['targets']
    records = {target['id']: target for target in targets}
    if len(records) != len(targets):
        raise ValueError('duplicate target ID')
    dependencies = {}
    for identifier, target in records.items():
        detail = json.loads((reply / target['jsonFile']).read_text())
        if detail['id'] != identifier:
            raise ValueError('target ID mismatch')
        dependencies[identifier] = {dep['id'] for dep in detail.get('dependencies', [])}
        if not dependencies[identifier] <= records.keys():
            raise ValueError('unknown dependency ID')
    result = {}
    for seed in seeds:
        stack = [identifier for identifier, target in records.items() if target['name'] == seed]
        seen = set()
        while stack:
            identifier = stack.pop()
            if identifier not in seen:
                seen.add(identifier)
                stack.extend(dependencies[identifier] - seen)
        result[seed] = seen
    return records, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path)
    args = parser.parse_args()
    reply = args.build / '.cmake/api/v1/reply'
    indexes = sorted(reply.glob('index-*.json'))
    if len(indexes) != 1:
        raise ValueError('expected exactly one fresh CMake File API index')
    index = json.loads(indexes[0].read_text())
    model = json.loads((reply / index['reply']['codemodel-v2']['jsonFile']).read_text())
    # Candidate seeds only; runtime dlopen, generated resources, and installation
    # rules are not guaranteed to appear as target dependencies.
    seeds = ('mldr', 'dyld', 'adhoc-sign', 'darlingserver', 'shellspawn',
             'libsystem_kernel', 'pam', 'util', 'crypto', 'ssl', 'OpenDirectory', 'System')
    records, result = closures(model, reply, seeds)
    print(f'Configured targets: {len(records)}')
    for seed, ids in result.items():
        print(f'{seed}: {len(ids)} targets' if ids else f'{seed}: not found')
    union = set().union(*result.values())
    print(f'Candidate union: {len(union)} / {len(records)} configured targets')
    print('Candidate targets (not a verified runtime/install closure):')
    for name in sorted({records[identifier]['name'] for identifier in union}):
        print(name)
    if not result['mldr']:
        raise ValueError('required loader target not found')


if __name__ == '__main__':
    main()
