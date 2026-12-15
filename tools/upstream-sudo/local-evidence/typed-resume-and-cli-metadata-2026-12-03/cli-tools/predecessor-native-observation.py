#!/usr/bin/env python3
"""Observe exact predecessor CLI tool installs without executing the tools."""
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
    spec = importlib.util.spec_from_file_location('predecessor_cli_tool_fixture', ROOT / 'tests/guest-metadata-declarations.py')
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
        for x86_64 in (True, False):
            project = fixture.configure(fixture.cli_tool_install_composition(x86_64=x86_64))
            fixture.build(project)
            for _, name, _, kind in module.CLI_TOOL_FILES:
                ((project.build if kind == 'target' else project.source) / name).chmod(0o600)
            for component in ((None, 'core', 'cli') if x86_64 else (None,)):
                destination = fixture.install(project, component)
                lower = destination / 'libexec/darling'
                rows = []
                for directory, name, path, kind in module.CLI_TOOL_FILES:
                    selected = component in (None, 'cli') and (name != 'xtrace' or x86_64)
                    installed = lower / path
                    if not selected:
                        assert not installed.exists(), path
                        continue
                    observed = installed.lstat()
                    assert stat.S_ISREG(observed.st_mode), path
                    assert stat.S_IMODE(observed.st_mode) == 0o755, path
                    assert (observed.st_uid, observed.st_gid) == (os.getuid(), os.getgid())
                    source = project.build / name if kind == 'target' else ROOT / 'src' / directory / name
                    assert installed.read_bytes() == source.read_bytes(), path
                    rows.append({'path': path, 'mode': format(stat.S_IMODE(observed.st_mode), '04o'),
                                 'uid': observed.st_uid, 'gid': observed.st_gid,
                                 'bytes': observed.st_size, 'sha256': digest(installed.read_bytes()),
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
                assert len(rows) == (0 if component == 'core' else 5 if x86_64 else 4)
                if component is None:
                    assert len(declared) == 42
                    assert len(physical) == (47 if x86_64 else 46)
                    assert physical - declared == {row['path'] for row in rows}
                installs.append({'component': component, 'TARGET_x86_64': x86_64,
                                 'native_files': rows, 'physical_entries': len(physical),
                                 'catalog_entry_counts': {name: len(entries) for name, entries in catalogs.items()},
                                 'undeclared_files_in_this_unit': sorted(row['path'] for row in rows)})
        after = sources()
        receipt = {'status': 'PASS', 'predecessor': '1d8f70db98ef1e72ac9ec40d46254a84f951a5f6',
                   'source_before': before, 'source_after': after, 'source_stable': before == after,
                   'elapsed_seconds': time.monotonic() - start, 'commands': commands,
                   'installs': installs, 'fixture_input_modes': '0600 for copied scripts and built executable stand-ins before installation',
                   'native_mode_change_required_by_new_unit': False,
                   'intended_guest_ids_in_new_unit': [0, 0], 'observed_native_ids': [os.getuid(), os.getgid()],
                   'qualification': 'Actual private installation of predecessor clauses with native stand-ins and exact repository scripts. No tool/script execution, native privilege, full image, or runtime admission.'}
        (EVIDENCE / 'predecessor-native.json').write_text(json.dumps(receipt, indent=2) + '\n')
        assert before == after
        print(json.dumps({'status': receipt['status'], 'source_stable': receipt['source_stable'],
                          'elapsed_seconds': receipt['elapsed_seconds'], 'observed_native_ids': receipt['observed_native_ids'],
                          'full_install_physical_entries': installs[0]['physical_entries'],
                          'full_install_catalog_entries': installs[0]['catalog_entry_counts'],
                          'without_x86_64_physical_entries': installs[-1]['physical_entries'],
                          'native_modes': sorted({row['mode'] for row in installs[0]['native_files']})}, indent=2))
    finally:
        fixture.doCleanups()


if __name__ == '__main__':
    main()
