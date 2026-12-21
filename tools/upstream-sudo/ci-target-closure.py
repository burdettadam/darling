"""Development-only CMake target and timing reports, not runtime/install closure."""
import argparse
from collections import defaultdict
import importlib.util
import json
import re
import shlex
import sys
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
        header = stream.readline().strip()
        if header not in ('# ninja log v5', '# ninja log v6', '# ninja log v7'):
            raise ValueError('unsupported Ninja timing log: ' + repr(header[:80]))
        for line in stream:
            fields = line.rstrip('\n').split('\t')
            if len(fields) != 5:
                raise ValueError('malformed Ninja timing row')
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


FEEDBACK_TARGETS = {'loader': 'mldr', 'server': 'darlingserver', 'pam': 'pam.2',
                    'installer': 'installer'}


def feedback_target(records, profile):
    """Build only an exact configured CMake target and let Ninja/Make resolve its dependencies."""
    name = FEEDBACK_TARGETS[profile]
    matches = [record for record in records.values() if record['name'] == name]
    if len(matches) != 1:
        raise ValueError('development target absent or ambiguous: ' + name)
    return name


def sudo_candidate_targets(records, details, paths):
    """Return a conservative development compile candidate set, never a qualification closure."""
    required = ('mldr', 'adhoc-sign', 'darlingserver', 'pam.2')
    # The CLI codemodel calls the executable producer system_loader, not dyld.
    # Resolve its installed basename from the actual codemodel instead of guessing.
    loader_ids = artifact_candidates(details, ('usr/lib/dyld',))['usr/lib/dyld']
    if len(loader_ids) != 1:
        raise ValueError('required sudo development dyld artifact absent or ambiguous')
    required += (records[next(iter(loader_ids))]['name'],)
    by_name = defaultdict(list)
    for identifier, record in records.items():
        by_name[record['name']].append(identifier)
    for name in required:
        if len(by_name[name]) != 1:
            raise ValueError('required sudo development target absent or ambiguous: ' + name)
    candidates = artifact_candidates(details, paths)
    names = set(required)
    for path, ids in sorted(candidates.items()):
        if not ids:
            print('Unresolved install/runtime candidate: ' + path, file=sys.stderr)
        for identifier in ids:
            name = records[identifier]['name']
            if len(by_name[name]) != 1 or not re.fullmatch(r'[A-Za-z0-9_.+-]+', name) or name.startswith('-'):
                print('Ambiguous or non-addressable candidate: ' + name, file=sys.stderr)
                continue
            names.add(name)
    return sorted(names)


def install_target_candidates(model, reply, records, details, build):
    """Discover explicit full-install producers; never infer runtime qualification."""
    configuration = model['configurations'][0]
    by_name = defaultdict(list)
    by_artifact = defaultdict(set)
    for identifier, record in records.items():
        by_name[record['name']].append(identifier)
        for item in details[identifier].get('artifacts', []):
            path = Path(item['path'])
            path = path if path.is_absolute() else build / path
            by_artifact[path].add(identifier)
    selected, unknown = set(), 0
    for directory in configuration.get('directories', []):
        data = json.loads((reply / directory['jsonFile']).read_text())
        for rule in data.get('installers', []):
            if rule.get('isExcludeFromAll') or rule.get('isOptional'):
                continue
            kind = rule.get('type')
            if kind == 'target':
                identifier = rule.get('targetId')
                index = rule.get('targetIndex')
                targets = configuration['targets']
                if identifier in records and type(index) is int and 0 <= index < len(targets) and targets[index]['id'] == identifier:
                    selected.add(identifier)
                else:
                    unknown += 1
            elif kind == 'file':
                # install(FILES/PROGRAMS) may refer to build artifacts by
                # absolute path. Do not interpret source-relative aliases.
                for item in rule.get('paths', []):
                    path = Path(item if isinstance(item, str) else item['from'])
                    if path.is_absolute() and path.is_relative_to(build):
                        selected.update(by_artifact[path])
                        if not by_artifact[path]:
                            unknown += 1
            elif kind in ('script', 'code', 'directory', 'runtimeDependencySet',
                          'importedRuntimeArtifacts', 'fileSet'):
                unknown += 1
    names = {records[i]['name'] for i in selected
             if len(by_name[records[i]['name']]) == 1
             and re.fullmatch(r'[A-Za-z0-9_.+-]+', records[i]['name'])
             and not records[i]['name'].startswith('-')}
    print(f'Explicit install producers: {len(names)}; unresolved or dynamic rules: {unknown}', file=sys.stderr)
    return names


def verify_icu_tuning(commands, level):
    """Check the effective optimization flag for compiled ICU C/C++ sources."""
    observed = []
    for row in commands:
        words = row.get('arguments') or shlex.split(row['command'])
        output = row.get('output', '') or ' '.join(words)
        if ('CMakeFiles/icucore.dir/' not in output or
                Path(row['file']).suffix not in ('.c', '.cc', '.cpp', '.cxx', '.C')):
            continue
        flags = [word for word in words if re.fullmatch(r'-O(?:[0-3sgz]|fast)?', word)]
        if not flags or flags[-1] != '-O' + level:
            raise ValueError('ICU C/C++ optimization flag differs: ' + row['file'])
        observed.append(row['file'])
    if not observed:
        raise ValueError('No ICU C/C++ compile commands matched')
    return len(observed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--ninja-timings', action='store_true')
    mode.add_argument('--verify-icu-tuning', choices=('1', '2'))
    mode.add_argument('--feedback-target', choices=(*FEEDBACK_TARGETS, 'sudo-closure', 'sudo-install-closure'))
    args = parser.parse_args()
    if args.verify_icu_tuning:
        count = verify_icu_tuning(json.loads((args.build / 'compile_commands.json').read_text()), args.verify_icu_tuning)
        print(f'ICU tuning verified: {count} C/C++ compile commands at -O{args.verify_icu_tuning}')
        return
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
    if args.feedback_target is not None:
        if args.feedback_target in ('sudo-closure', 'sudo-install-closure'):
            names = set(sudo_candidate_targets(records, details, load_manifest_paths()))
            if args.feedback_target == 'sudo-install-closure':
                names.update(install_target_candidates(model, reply, records, details, args.build.resolve()))
            print('\n'.join(sorted(names)))
        else:
            print(feedback_target(records, args.feedback_target))
        return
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
