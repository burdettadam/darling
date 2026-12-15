#!/usr/bin/env python3
"""Observe exact predecessor native installs without executing a daemon."""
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
    names = json.loads((EVIDENCE / 'source-paths.json').read_text())
    return [{'path': name, 'bytes': (ROOT / name).stat().st_size,
             'sha256': digest((ROOT / name).read_bytes())} for name in names]


def main():
    assert os.getuid() == os.geteuid() != 0
    assert os.getgid() == os.getegid() != 0
    spec = importlib.util.spec_from_file_location('predecessor_daemon_install_fixture', ROOT / 'tests/guest-metadata-declarations.py')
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
    started = time.monotonic()
    try:
        project = fixture.configure(fixture.daemon_install_composition())
        fixture.build(project)
        for _, target, resource, _ in module.DAEMON_RESOURCE_PRODUCERS:
            (project.build / target).chmod(0o600)
            (project.source / resource).chmod(0o600)
        for component in (None, 'core', 'cli_gui_common'):
            destination = fixture.install(project, component)
            lower = destination / 'libexec/darling'
            rows = []
            for directory, target, resource, owner in module.DAEMON_RESOURCE_PRODUCERS:
                selected = component is None or component == owner
                for path, source, expected_mode in (
                        ('usr/libexec/' + target, project.build / target, 0o755),
                        ('System/Library/LaunchDaemons/' + resource, ROOT / 'src' / directory / resource, 0o644)):
                    output = lower / path
                    if not selected:
                        assert not output.exists(), path
                        continue
                    observed = output.lstat()
                    assert stat.S_ISREG(observed.st_mode), path
                    assert stat.S_IMODE(observed.st_mode) == expected_mode, path
                    assert (observed.st_uid, observed.st_gid) == (os.getuid(), os.getgid())
                    assert output.read_bytes() == source.read_bytes(), path
                    rows.append({'path': path, 'mode': format(stat.S_IMODE(observed.st_mode), '04o'),
                                 'uid': observed.st_uid, 'gid': observed.st_gid,
                                 'bytes': observed.st_size, 'sha256': digest(output.read_bytes()),
                                 'source_sha256': digest(source.read_bytes())})
            metadata = destination / 'share/darling/guest-metadata'
            catalogs = {path.stem: fixture.catalog(destination, path.stem, installed=True)
                        for path in metadata.glob('*.json')}
            declared = set().union(*(set(entries) for entries in catalogs.values()))
            physical = set()
            for parent, directories, files in os.walk(lower, followlinks=False):
                physical.update((Path(parent) / name).relative_to(lower).as_posix()
                                for name in directories + files)
            assert not declared.intersection(row['path'] for row in rows)
            assert len(rows) == (8 if component is None else 2 if component == 'core' else 6)
            if component is None:
                assert len(physical) == 50 and len(declared) == 42
                assert physical - declared == {row['path'] for row in rows}
            installs.append({'component': component, 'native_files': rows,
                             'catalog_entry_counts': {name: len(entries) for name, entries in catalogs.items()},
                             'physical_entries': len(physical),
                             'undeclared_files_in_this_unit': sorted(row['path'] for row in rows)})
        after = sources()
        receipt = {'status': 'PASS', 'predecessor': 'a42a3ddc9310b538eb83234e76d61830bbd91387',
                   'source_before': before, 'source_after': after, 'source_stable': before == after,
                   'elapsed_seconds': time.monotonic() - started, 'commands': commands,
                   'installs': installs, 'changed_fixture_input_modes': '0600 for all copied plists and built executable stand-ins before installation',
                   'native_mode_change_required_by_new_unit': False,
                   'intended_guest_ids_in_new_unit': [0, 0], 'observed_native_ids': [os.getuid(), os.getgid()],
                   'qualification': 'Actual private installation of predecessor clauses using native stand-ins and exact repository resources; no daemon execution, native privilege, or full-image admission.'}
        (EVIDENCE / 'predecessor-native.json').write_text(json.dumps(receipt, indent=2) + '\n')
        assert before == after
        print(json.dumps({'status': receipt['status'], 'source_stable': receipt['source_stable'],
                          'elapsed_seconds': receipt['elapsed_seconds'],
                          'full_install_physical_entries': installs[0]['physical_entries'],
                          'full_install_catalog_entries': installs[0]['catalog_entry_counts'],
                          'native_modes': sorted({row['mode'] for row in installs[0]['native_files']})}, indent=2))
    finally:
        fixture.doCleanups()


if __name__ == '__main__':
    main()
