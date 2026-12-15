#!/usr/bin/env python3
"""Observe predecessor xcselect installs without running any installed payload."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import time

EVIDENCE = Path(__file__).resolve().parent
ROOT = EVIDENCE / 'predecessor-control-source'
CMAKE = '/workspace/scratch/8c7f57c41726/build-deps/cmake/data/bin/cmake'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sources():
    return [{'path': name, 'bytes': (ROOT / name).stat().st_size,
             'sha256': digest((ROOT / name).read_bytes())}
            for name in json.loads((EVIDENCE / 'source-paths.json').read_text())]


def main():
    assert os.getuid() == os.geteuid() != 0
    assert os.getgid() == os.getegid() != 0
    spec = importlib.util.spec_from_file_location('predecessor_xcselect_fixture', ROOT / 'tests/guest-metadata-declarations.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.CMAKE = CMAKE
    fixture = module.GuestMetadataDeclarations()
    fixture.setUp()
    commands, installs = [], []
    original_command = fixture.command

    def command(*arguments, env=None):
        result = original_command(*arguments, env=env)
        log = EVIDENCE / ('predecessor-native-command-%02d.log' % len(commands))
        log.write_text(result.stdout)
        commands.append({'command': [str(value) for value in arguments],
                         'exit_code': result.returncode, 'log': log.name,
                         'log_sha256': digest(result.stdout.encode())})
        return result

    fixture.command = command
    before = sources()
    start = time.monotonic()
    try:
        project = fixture.configure(fixture.xcselect_install_composition())
        fixture.build(project)
        regular = fixture.xcselect_regular_paths()
        aliases = {'usr/bin/cc': 'clang', 'usr/bin/c++': 'clang++'}
        expected = {entry['path']: entry for entry in json.loads((EVIDENCE / 'expected-xcselect-records.json').read_text())}
        assert regular | aliases.keys() == expected.keys()
        for path in regular:
            source = project.source / 'clt_install.py' if path.endswith('/clt_install.py') else project.build / Path(path).name
            source.chmod(0o600)
        for component in (None, 'cli', 'core'):
            destination = fixture.install(project, component)
            lower = destination / 'libexec/darling'
            rows, identities = [], set()
            for path in sorted(expected):
                installed = lower / path
                if component == 'core':
                    assert not (installed.exists() or installed.is_symlink()), path
                    continue
                observed = installed.lstat()
                assert (observed.st_uid, observed.st_gid) == (os.getuid(), os.getgid())
                row = {'path': path, 'mode': format(stat.S_IMODE(observed.st_mode), '04o'),
                       'uid': observed.st_uid, 'gid': observed.st_gid}
                if path in aliases:
                    assert stat.S_ISLNK(observed.st_mode) and stat.S_IMODE(observed.st_mode) == 0o777
                    assert os.readlink(installed) == aliases[path]
                    row.update(type='symlink', target=os.readlink(installed))
                else:
                    assert stat.S_ISREG(observed.st_mode) and stat.S_IMODE(observed.st_mode) == 0o755
                    source = ROOT / 'src/xcselect/clt_install.py' if path.endswith('/clt_install.py') else project.build / Path(path).name
                    assert installed.read_bytes() == source.read_bytes(), path
                    identities.add((observed.st_dev, observed.st_ino))
                    row.update(type='file', bytes=observed.st_size, sha256=digest(installed.read_bytes()),
                               source_sha256=digest(source.read_bytes()))
                assert row['type'] == expected[path]['type'] and row['mode'] == expected[path]['mode']
                rows.append(row)
            assert len(rows) == (0 if component == 'core' else 105)
            assert len(identities) == (0 if component == 'core' else 103)
            metadata = destination / 'share/darling/guest-metadata'
            catalogs = {path.stem: fixture.catalog(destination, path.stem, installed=True)
                        for path in metadata.glob('*.json')}
            declared = set().union(*(set(entries) for entries in catalogs.values()))
            physical = set()
            for parent, directories, files in os.walk(lower, followlinks=False):
                physical.update((Path(parent) / name).relative_to(lower).as_posix()
                                for name in directories + files)
            assert not declared.intersection(expected)
            if component is None:
                assert len(physical) == 147 and len(declared) == 42
                assert physical - declared == expected.keys()
            installs.append({'component': component, 'native_entries': rows,
                             'distinct_regular_file_identities': len(identities),
                             'physical_entries': len(physical),
                             'catalog_entry_counts': {name: len(entries) for name, entries in catalogs.items()},
                             'undeclared_entries_in_this_unit': sorted(row['path'] for row in rows)})
        after = sources()
        receipt = {'status': 'PASS', 'root_predecessor': '1d8f70db98ef1e72ac9ec40d46254a84f951a5f6',
                   'working_predecessor': 'baseline-source.json',
                   'source_before': before, 'source_after': after, 'source_stable': before == after,
                   'elapsed_seconds': time.monotonic() - start, 'commands': commands, 'installs': installs,
                   'fixture_regular_input_modes': '0600 before installation',
                   'native_mode_change_required_by_new_unit': False,
                   'intended_guest_ids_in_new_unit': [0, 0], 'observed_native_ids': [os.getuid(), os.getgid()],
                   'qualification': 'Actual private predecessor installs with tiny independent native executables, exact installer payload and literal links. No installed payload execution, native privilege, full-image closure or runtime admission.'}
        (EVIDENCE / 'predecessor-native.json').write_text(json.dumps(receipt, indent=2) + '\n')
        assert before == after
        print(json.dumps({'status': receipt['status'], 'source_stable': receipt['source_stable'],
                          'elapsed_seconds': receipt['elapsed_seconds'],
                          'native_ids': receipt['observed_native_ids'], 'full_physical_entries': 147,
                          'full_declared_entries': 42, 'missing_records': 105,
                          'regular_file_identities': installs[0]['distinct_regular_file_identities'],
                          'modes': sorted({row['mode'] for row in installs[0]['native_entries']})}, indent=2))
    finally:
        fixture.doCleanups()


if __name__ == '__main__':
    main()
