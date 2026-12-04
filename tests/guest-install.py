#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the real CMake guest-install helpers and native libarchive backend.

Private ordinary-user builds compare producer selection across the generated
plan, compatibility catalog, independently read pax headers and native install.
No archive payload is executed and no runtime admission is implied.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import tarfile
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    'guest_install_declarations', ROOT / 'tests/guest-metadata-declarations.py')
declarations = importlib.util.module_from_spec(spec)
spec.loader.exec_module(declarations)
literal = declarations.literal
CMAKE = declarations.CMAKE


def call(command, **fields):
    return command + '(' + ' '.join(key + ' ' + literal(value)
                                    for key, value in fields.items()) + ')\n'


def directory(archive, path, component='system', **policy):
    fields = dict(ARCHIVE=archive, PATH=path, GUEST_UID=0, GUEST_GID=0,
                  GUEST_MODE='0755', COMPONENT=component)
    fields.update(policy)
    return call('darling_install_guest_directory', **fields)


def files(archive, source, destination, component='system', **policy):
    fields = dict(ARCHIVE=archive, FILES=source, DESTINATION=destination,
                  GUEST_UID=0, GUEST_GID=0, GUEST_MODE='0644', COMPONENT=component)
    fields.update(policy)
    return call('darling_install_guest_files', **fields)


def source(name, contents):
    return ('set(fixture_source ' + literal(name) + ')\n'
            'file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/${fixture_source}" '
            + literal(contents) + ')\n')


def record(path, kind, uid=0, gid=0, mode='0755', target=None):
    result = dict(path=path, type=kind, uid=uid, gid=gid, mode=mode)
    if target is not None:
        result['target'] = target
    return result


class GuestInstall(unittest.TestCase):
    def setUp(self):
        self.assertNotEqual(os.geteuid(), 0, 'run this fixture as an ordinary native user')
        self.fixture = declarations.GuestMetadataDeclarations()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def configure(self, body, **options):
        prelude = ('set(CMAKE_MODULE_PATH ' + literal(ROOT / 'cmake') + ')\n'
                   'include(darling_install_guest)\n')
        return self.fixture.configure(prelude + body, minimum='3.14', **options)

    def archive_directory(self, project, name):
        return project.build / 'CMakeFiles/guest-archives' / name

    def only_archive(self, project, name):
        archives = list(self.archive_directory(project, name).glob('*.tar'))
        self.assertEqual(len(archives), 1, archives)
        self.assertTrue(Path(str(archives[0]) + '.sha256').is_file())
        return archives[0]

    def archive_records(self, archive):
        records, contents = {}, {}
        # Read the actual standard archive through a different implementation.
        with tarfile.open(archive, mode='r:') as stream:
            for entry in stream:
                if entry.isdir():
                    kind, name = 'directory', entry.name.rstrip('/')
                elif entry.isfile():
                    kind, name = 'file', entry.name
                    contents[name] = stream.extractfile(entry).read()
                elif entry.issym():
                    kind, name = 'symlink', entry.name
                else:
                    self.fail('unexpected archive member kind: ' + entry.name)
                self.assertNotIn(name, records, 'duplicate archive member')
                self.assertFalse(entry.uname, 'guest owner must be numeric')
                self.assertFalse(entry.gname, 'guest group must be numeric')
                records[name] = record(name, kind, entry.uid, entry.gid,
                                       format(entry.mode, '04o'),
                                       entry.linkname if kind == 'symlink' else None)
        return records, contents

    def assert_selected_entries(self, project, name, expected, contents):
        plan = json.loads((self.archive_directory(project, name) / 'plan.json').read_text())
        actual = {}
        for entry in plan['entries']:
            self.assertNotIn(entry['path'], actual)
            actual[entry['path']] = {key: value for key, value in entry.items()
                                     if key not in ('source', 'native_mode')}
        self.assertEqual(actual, expected)
        self.assertEqual(self.fixture.catalog(project.build, plan['component']), expected)
        archived, payloads = self.archive_records(self.only_archive(project, name))
        self.assertEqual(archived, expected)
        self.assertEqual(payloads, contents)
        return plan

    def assert_native(self, destination, expected, contents, modes):
        lower = destination / 'libexec/darling'
        self.assertEqual({entry.relative_to(lower).as_posix() for entry in lower.rglob('*')},
                         set(expected))
        for name, declaration in expected.items():
            with self.subTest(path=name):
                entry = lower / name
                observed = entry.lstat()
                self.assertEqual((observed.st_uid, observed.st_gid), (os.geteuid(), os.getegid()))
                self.assertEqual(stat.S_IMODE(observed.st_mode), int(modes[name], 8))
                if declaration['type'] == 'file':
                    self.assertTrue(stat.S_ISREG(observed.st_mode))
                    self.assertEqual(entry.read_bytes(), contents[name])
                elif declaration['type'] == 'directory':
                    self.assertTrue(stat.S_ISDIR(observed.st_mode))
                else:
                    self.assertTrue(stat.S_ISLNK(observed.st_mode))
                    self.assertEqual(os.readlink(entry), declaration['target'])

    def test_selection_preserves_guest_policy_and_independent_native_modes(self):
        body = source('input.bin', 'selected payload\n')
        body += directory('selection', 'share', GUEST_MODE='1777', NATIVE_MODE='0750')
        body += files('selection', 'input.bin', 'share', RENAME='privileged',
                      GUEST_UID=42, GUEST_GID=43, GUEST_MODE='6755', NATIVE_MODE='0644')
        body += files('selection', 'input.bin', 'share', RENAME='guest-inaccessible',
                      GUEST_UID=71, GUEST_GID=72, GUEST_MODE='0000', NATIVE_MODE='0755')
        body += call('darling_install_guest_archive', ARCHIVE='selection')
        project = self.configure(body)
        (project.source / 'input.bin').chmod(0o600)
        self.fixture.build(project)
        expected = {
            'share': record('share', 'directory', mode='1777'),
            'share/privileged': record('share/privileged', 'file', 42, 43, '6755'),
            'share/guest-inaccessible': record('share/guest-inaccessible', 'file', 71, 72, '0000'),
        }
        contents = {name: b'selected payload\n' for name in expected if name != 'share'}
        plan = self.assert_selected_entries(project, 'selection', expected, contents)
        self.assertEqual({entry['source'] for entry in plan['entries'] if entry['type'] == 'file'},
                         {str(project.source / 'input.bin')})
        destination = self.fixture.install(project, 'system')
        self.assertEqual(self.fixture.catalog(destination, 'system', installed=True), expected)
        self.assert_native(destination, expected, contents, {
            'share': '0750', 'share/privileged': '0644', 'share/guest-inaccessible': '0755'})

    def test_literal_names_links_and_cmake_install_manifest(self):
        selected = 'source $cash [brackets] "quote" #tag.data'
        basename = 'installed\\backslash $cash [brackets] "quote" #tag.data'
        linkname = 'share/link $cash [brackets] "quote"\\tail'
        target = '../outside; $cash [brackets] "quote"\\literal'
        body = source(selected, 'literal payload\n') + directory('literal', 'share')
        body += files('literal', selected, 'share', RENAME=basename)
        body += call('darling_install_guest_symlink', ARCHIVE='literal', PATH=linkname,
                     TARGET=target, GUEST_UID=9, GUEST_GID=8, GUEST_MODE='0777', COMPONENT='system')
        body += call('darling_install_guest_archive', ARCHIVE='literal')
        project = self.configure(body)
        self.fixture.build(project)
        filename = 'share/' + basename
        expected = {'share': record('share', 'directory'),
                    filename: record(filename, 'file', mode='0644'),
                    linkname: record(linkname, 'symlink', 9, 8, '0777', target)}
        contents = {filename: b'literal payload\n'}
        plan = self.assert_selected_entries(project, 'literal', expected, contents)
        self.assertEqual(next(entry['source'] for entry in plan['entries'] if entry['type'] == 'file'),
                         str(project.source / selected))
        destination = self.fixture.install(project, 'system')
        self.assert_native(destination, expected, contents,
                           {'share': '0755', filename: '0644', linkname: '0777'})
        self.assertEqual(self.fixture.catalog(destination, 'system', installed=True), expected)
        installed = (project.build / 'install_manifest_system.txt').read_text().splitlines()
        payloads = {str(project.prefix / 'libexec/darling' / name) for name in (filename, linkname)}
        self.assertEqual(set(installed), payloads | {
            str(project.prefix / 'share/darling/guest-metadata/system.json')})
        self.assertEqual(len(installed), 3)

    def test_unsupported_cmake_names_refuse_at_configuration(self):
        for selected in ('source;name.data', 'source$<IF:1,x,y>.data'):
            with self.subTest(source=selected):
                body = source(selected, 'unsupported dependency name\n')
                body += directory('unsupported', 'share')
                body += files('unsupported', selected, 'share', RENAME='plain.data')
                body += call('darling_install_guest_archive', ARCHIVE='unsupported')
                self.configure(body, expect=False, error_prefix='Guest archive: source path cannot be represented')
        invalid_entries = {
            'rename': files('unsupported', 'input.data', 'share', RENAME='file;name.data'),
            'directory': directory('unsupported', 'share/directory;name'),
            'symlink': call('darling_install_guest_symlink', ARCHIVE='unsupported',
                            PATH='share/link;name', TARGET='literal;target', GUEST_UID=0,
                            GUEST_GID=0, GUEST_MODE='0777', COMPONENT='system'),
        }
        for kind, entry in invalid_entries.items():
            with self.subTest(installed_kind=kind):
                body = source('input.data', 'unsupported installed name\n')
                body += directory('unsupported', 'share') + entry
                body += call('darling_install_guest_archive', ARCHIVE='unsupported')
                self.configure(body, expect=False, error_prefix='Guest archive: installed path cannot contain a semicolon')

    def test_install_manifest_preserves_list_sensitive_filenames(self):
        for basename in ('open[.txt', 'close].txt', 'trailing\\'):
            with self.subTest(basename=basename):
                body = source('input.txt', 'manifest payload\n') + directory('manifest', 'share')
                body += files('manifest', 'input.txt', 'share', RENAME=basename)
                body += files('manifest', 'input.txt', 'share', RENAME='z-final.txt')
                body += call('darling_install_guest_archive', ARCHIVE='manifest')
                body += directory('directories', 'empty')
                body += call('darling_install_guest_archive', ARCHIVE='directories')
                project = self.configure(body)
                self.fixture.build(project)
                destination = self.fixture.install(project, 'system')
                for name in (basename, 'z-final.txt'):
                    self.assertEqual((destination / 'libexec/darling/share' / name).read_bytes(),
                                     b'manifest payload\n')
                installed = (project.build / 'install_manifest_system.txt').read_text().splitlines()
                expected = [str(project.prefix / 'libexec/darling/share' / name)
                            for name in (basename, 'z-final.txt')]
                expected.append(str(project.prefix / 'share/darling/guest-metadata/system.json'))
                self.assertEqual(installed, expected)

    def test_component_install_uses_built_snapshot_and_skips_unselected_archive(self):
        body = ''
        for component in ('alpha', 'beta'):
            body += source(component + '.txt', component + ' original\n')
            body += directory(component, component, component=component)
            body += files(component, component + '.txt', component, component=component)
            body += call('darling_install_guest_archive', ARCHIVE=component)
        project = self.configure(body)
        result = self.fixture.command(CMAKE, '--build', project.build, '--target', 'guest-archive-alpha')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertFalse(list(self.archive_directory(project, 'beta').glob('*.tar')))
        (project.source / 'alpha.txt').write_text('changed after archive build\n')
        (project.source / 'beta.txt').unlink()
        destination = self.fixture.install(project, 'alpha')
        self.assertEqual((destination / 'libexec/darling/alpha/alpha.txt').read_bytes(), b'alpha original\n')
        self.assertFalse((destination / 'libexec/darling/beta').exists())
        self.assertFalse((destination / 'share/darling/guest-metadata/beta.json').exists())
        self.assertEqual(set(self.fixture.catalog(destination, 'alpha', installed=True)),
                         {'alpha', 'alpha/alpha.txt'})
        unrelated = self.fixture.install(project, 'unrelated')
        self.assertFalse((unrelated / 'libexec/darling').exists())
        self.assertFalse((unrelated / 'share/darling/guest-metadata').exists())

    def test_changed_plan_requires_a_new_archive_before_install(self):
        body = source('input.txt', 'plan payload\n') + directory('changing', 'share')
        body += files('changing', 'input.txt', 'share')
        body += call('darling_install_guest_archive', ARCHIVE='changing')
        project = self.configure(body)
        self.fixture.build(project)
        before = self.only_archive(project, 'changing')
        original = before.read_bytes()
        cmakelists = project.source / 'CMakeLists.txt'
        text = cmakelists.read_text()
        self.assertEqual(text.count('GUEST_MODE ' + literal('0644')), 1)
        cmakelists.write_text(text.replace('GUEST_MODE ' + literal('0644'),
                                          'GUEST_MODE ' + literal('0600')))
        result = self.fixture.command(CMAKE, '-S', project.source, '-B', project.build)
        self.assertEqual(result.returncode, 0, result.stdout)
        stage = self.fixture.root / 'unbuilt changed selection'
        environment = dict(os.environ, DESTDIR=str(stage))
        result = self.fixture.command(CMAKE, '-DCOMPONENT=system', '-P',
                                      project.build / 'cmake_install.cmake', env=environment)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn('Guest archive installation failed:', result.stdout)
        self.assertFalse((stage / project.prefix.relative_to('/') /
                          'share/darling/guest-metadata/generation.manifest').exists())
        self.fixture.build(project)
        archives = set(self.archive_directory(project, 'changing').glob('*.tar'))
        self.assertEqual(len(archives), 2)
        self.assertIn(before, archives)
        self.assertEqual(before.read_bytes(), original)
        current = (archives - {before}).pop()
        entries, unused = self.archive_records(current)
        self.assertEqual(entries['share/input.txt']['mode'], '0600')
        destination = self.fixture.install(project, 'system')
        self.assertEqual(self.fixture.catalog(destination, 'system', installed=True)['share/input.txt']['mode'], '0600')
        self.assertEqual(stat.S_IMODE((destination / 'libexec/darling/share/input.txt').stat().st_mode), 0o644)

    def test_normal_build_rebuilds_static_and_generated_selected_sources(self):
        body = source('input.txt', 'static first\n') + source('seed.txt', 'generated first\n')
        body += ('add_custom_command(OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/generated.txt"\n'
                 ' COMMAND "${CMAKE_COMMAND}" -E copy "${CMAKE_CURRENT_SOURCE_DIR}/seed.txt"\n'
                 ' "${CMAKE_CURRENT_BINARY_DIR}/generated.txt"\n'
                 ' DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/seed.txt" VERBATIM)\n'
                 'add_custom_target(fixture-generator DEPENDS "${CMAKE_CURRENT_BINARY_DIR}/generated.txt")\n')
        body += directory('rebuild', 'share') + files('rebuild', 'input.txt', 'share')
        body += ('darling_install_guest_files(ARCHIVE rebuild FILES "${CMAKE_CURRENT_BINARY_DIR}/generated.txt"\n'
                 ' DESTINATION share GUEST_UID 0 GUEST_GID 0 GUEST_MODE 0644 COMPONENT system)\n')
        body += call('darling_install_guest_archive', ARCHIVE='rebuild', DEPENDS='fixture-generator')
        project = self.configure(body)
        self.fixture.build(project)
        archive = self.only_archive(project, 'rebuild')
        old_digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        plan = (self.archive_directory(project, 'rebuild') / 'plan.json').read_bytes()
        old_install = self.fixture.install(project, 'system')
        (project.source / 'input.txt').write_text('static second\n')
        (project.source / 'seed.txt').write_text('generated second\n')
        self.fixture.build(project)
        self.assertEqual(self.only_archive(project, 'rebuild'), archive)
        self.assertEqual((self.archive_directory(project, 'rebuild') / 'plan.json').read_bytes(), plan)
        self.assertNotEqual(hashlib.sha256(archive.read_bytes()).hexdigest(), old_digest)
        unused, contents = self.archive_records(archive)
        self.assertEqual(contents, {'share/input.txt': b'static second\n',
                                    'share/generated.txt': b'generated second\n'})
        current = self.fixture.install(project, 'system')
        self.assertEqual((current / 'libexec/darling/share/generated.txt').read_bytes(), b'generated second\n')
        self.assertEqual((current / 'libexec/darling/share/input.txt').read_bytes(), b'static second\n')
        self.assertEqual((old_install / 'libexec/darling/share/generated.txt').read_bytes(), b'generated first\n')


if __name__ == '__main__':
    # Do not collect the imported fixture's historical declaration test suite.
    unittest.main(defaultTest='GuestInstall')
