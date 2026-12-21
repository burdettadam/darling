#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the real XZ resource producer with private native installations.

Only unrelated library/executable construction is suppressed. Public headers,
reference data and literal manual aliases use the actual producer recipe.
No installed code is executed and no guest qualification is implied.
"""
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import shutil
import sys
import tarfile
import time
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(os.environ.get('DARLING_LZMA_SOURCE_ROOT', ROOT / 'src/external/liblzma')).resolve()
CMAKE = os.environ.get('CMAKE', 'cmake')


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


resources = load('lzma_resource_fixture', ROOT / 'tests/guest-resource-metadata.py')
declarations = resources.declarations
literal = declarations.literal
PARENTS = ('Library', 'usr', 'usr/share') + resources.SHARED_DIRECTORIES
REUSED_SOURCE_DIRECTORIES = {'usr/share', 'usr/share/doc', 'usr/share/man', 'usr/share/man/man1'}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class LzmaArchive(unittest.TestCase):
    def setUp(self):
        self.fixture = resources.RecordedFixture()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.provider = self.fixture.root / 'provider with spaces'
        self.provider.mkdir()
        shutil.copy2(SOURCE / 'CMakeLists.txt', self.provider / 'CMakeLists.txt')
        shutil.copytree(SOURCE / 'usr', self.provider / 'usr', symlinks=True)

    def configure(self, *, system=True, macho=True, no_executables=False,
                  complete=False, expect=True, error_prefix='XZ resource root'):
        parent = (ROOT / 'src/CMakeLists.txt').read_text()
        block = re.search(r'if \(COMPONENT_system\)\n\s*set\(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME "system"\)'
                          r'(?P<body>.*?)\nendif\(\)', parent, re.S)
        self.assertIsNotNone(block)
        self.assertIn('darling_add_unit(liblzma external/liblzma)', block['body'])
        self.assertNotIn('DARLING_NO_EXECUTABLES', block['body'])
        self.assertIn('if (NOT DARLING_BUILD_MACHO)\n\treturn()\nendif()', parent)
        body = ('set(CMAKE_MODULE_PATH ' + literal(ROOT / 'cmake') + ')\n'
                'set(DARLING_BUILD_MACHO ' + ('TRUE' if macho else 'FALSE') + ')\n'
                'set(DARLING_NO_EXECUTABLES ' + ('TRUE' if no_executables else 'FALSE') + ')\n')
        for command in ('project', 'enable_language', 'add_darling_library', 'make_fat',
                        'add_darling_executable', 'target_link_libraries', 'set_target_properties',
                        'darling_archs', 'darling_xarch_flags', 'InstallSymlink'):
            body += 'function(' + command + ')\nendfunction()\n'
        body += ('function(install)\nif(ARGV0 STREQUAL "TARGETS")\nreturn()\nendif()\n'
                 '_install(${ARGV})\nendfunction()\n')
        for name in ('Library', 'usr', 'usr/share'):
            body += ('install(DIRECTORY DESTINATION ' + literal('libexec/darling/' + name)
                     + ' COMPONENT core)\n' + declarations.call(declarations.record(name)))
        # Use the production shared owner, including usr/share/doc. A system
        # resource cannot rely on groff's optional CLI installation for it.
        owner = (ROOT / 'src/launchd/CMakeLists.txt').read_text()
        begin = owner.index('foreach(guest_directory IN ITEMS\n')
        end = owner.index('endforeach()', begin) + len('endforeach()')
        body += owner[begin:end] + '\n'
        if system and macho:
            body += ('set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME system)\n'
                     'include(darling_unit)\n'
                     'darling_add_unit(liblzma ' + literal(self.provider) + ' xz)\n')
        if complete:
            body += ('include(darling_complete_image)\n'
                     'darling_install_guest_metadata_declarations()\n'
                     'darling_generate_guest_image_declarations(ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755 '
                     'COMPONENT core COMPONENT system)\n'
                     'darling_install_guest_metadata_payloads()\n')
        return self.fixture.configure(body, minimum='3.14', finalize=not complete,
                                      expect=expect, error_prefix=error_prefix)

    def build(self, project, *, expect=True):
        result = self.fixture.command(CMAKE, '--build', project.build, '--parallel', '2')
        self.assertEqual(result.returncode == 0, expect, result.stdout)
        return result

    def expected(self):
        records = {}
        for relative, (kind, unused_mode, payload) in resources.native_snapshot(self.provider / 'usr').items():
            name = 'usr/' + relative
            if name not in REUSED_SOURCE_DIRECTORIES:
                records[name] = (kind, 0o755 if kind == 'directory' else 0o777 if kind == 'symlink' else 0o644,
                                 payload)
        return records

    def assert_package(self, project, destination, expected):
        native = resources.native_snapshot(destination / 'libexec/darling')
        self.assertEqual(native, {**{name: ('directory', 0o755, None) for name in PARENTS}, **expected})
        self.assertTrue((destination / 'share/darling/guest-metadata/system.json').is_file(),
                        'selected XZ resources lack authored system metadata')
        catalog = self.fixture.catalog(destination, 'system', installed=True)
        self.assertEqual(set(catalog), set(expected))
        core = self.fixture.catalog(destination, 'core', installed=True)
        self.assertEqual(set(core), set(PARENTS))
        for name, (kind, mode, payload) in expected.items():
            record = dict(path=name, type=kind, uid=0, gid=0, mode=format(mode, '04o'))
            if kind == 'symlink':
                record['target'] = payload
            self.assertEqual(catalog[name], record)
            self.assertEqual((destination / 'libexec/darling' / name).lstat().st_uid, os.getuid())
        plan, = project.build.rglob('plan.json')
        archive_path = plan.parent / ('xz-resources-' + digest(plan) + '.tar')
        with tarfile.open(archive_path, 'r:') as archive:
            members = archive.getmembers()
            self.assertEqual(len(members), len(expected))
            self.assertEqual({m.name.rstrip('/') for m in members}, set(expected))
            for member in members:
                name = member.name.rstrip('/')
                kind, mode, payload = expected[name]
                self.assertEqual((member.uid, member.gid, member.mode), (0, 0, mode))
                self.assertEqual(kind, 'directory' if member.isdir() else 'symlink' if member.issym()
                                 else 'file' if member.isfile() else 'unsupported')
                if kind == 'file':
                    self.assertEqual(hashlib.sha256(archive.extractfile(member).read()).hexdigest(), payload)
                elif kind == 'symlink':
                    self.assertEqual(member.linkname, payload)
        return native

    def test_actual_resources_have_62_explicit_records_and_independent_native_modes(self):
        self.assertNotEqual(os.geteuid(), 0)
        (self.provider / 'usr/include/lzma.h').chmod(0o600)
        (self.provider / 'usr/share/doc/xz/examples/Makefile').chmod(0o755)
        project = self.configure()
        self.build(project)
        expected = self.expected()
        self.assertEqual(len(expected), 62)
        self.assertEqual(sum(value[0] == 'file' for value in expected.values()), 41)
        self.assertEqual(sum(value[0] == 'symlink' for value in expected.values()), 16)
        self.assert_package(project, self.fixture.install(project), expected)

    def test_built_snapshot_stays_fixed_and_source_and_selection_changes_rebuild(self):
        project = self.configure()
        self.build(project)
        expected = self.expected()
        installed = self.assert_package(project, self.fixture.install(project), expected)
        source = self.provider / 'usr/include/lzma.h'
        source.write_bytes(source.read_bytes() + b'\n')
        changed = max(time.time_ns(), source.stat().st_mtime_ns + 1_000_000)
        os.utime(source, ns=(changed, changed))
        again = self.fixture.install(project)
        self.assertEqual(resources.native_snapshot(again / 'libexec/darling'), installed)
        self.build(project)
        self.assert_package(project, self.fixture.install(project), self.expected())
        added = self.provider / 'usr/share/doc/xz/new-reference.txt'
        added.write_text('new selected reference\n')
        self.build(project)
        expected = self.expected()
        self.assertEqual(len(expected), 63)
        self.assert_package(project, self.fixture.install(project), expected)

    def test_literal_link_replacement_reconfigures_even_with_an_old_target(self):
        project = self.configure()
        self.build(project)
        alias = self.provider / 'usr/share/man/man1/lzcat.1'
        old_target = alias.with_name('xzdec.1')
        os.utime(old_target, ns=(1_000_000_000, 1_000_000_000))
        alias.unlink()
        alias.symlink_to('xzdec.1')
        changed = max(time.time_ns(), (project.build / 'CMakeCache.txt').stat().st_mtime_ns + 1_000_000)
        os.utime(alias.parent, ns=(changed, changed))
        self.build(project)
        expected = self.expected()
        self.assertEqual(expected['usr/share/man/man1/lzcat.1'][2], 'xzdec.1')
        self.assert_package(project, self.fixture.install(project), expected)

    def test_components_and_no_executable_selection_preserve_shared_parent_ownership(self):
        for no_executables in (False, True):
            with self.subTest(no_executables=no_executables):
                project = self.configure(no_executables=no_executables)
                self.build(project)
                self.assert_package(project, self.fixture.install(project), self.expected())
                core = self.fixture.install(project, 'core')
                self.assertEqual(set(self.fixture.catalog(core, 'core', installed=True)), set(PARENTS))
                self.assertFalse((core / 'libexec/darling/usr/include/lzma.h').exists())
                system = self.fixture.install(project, 'system')
                self.assertEqual(set(self.fixture.catalog(system, 'system', installed=True)), set(self.expected()))
                self.assertFalse((system / 'share/darling/guest-metadata/core.json').exists())
        for options in ({'system': False}, {'macho': False}):
            with self.subTest(**options):
                project = self.configure(**options)
                self.build(project)
                self.assertFalse(list(project.build.rglob('plan.json')))
                destination = self.fixture.install(project)
                self.assertFalse((destination / 'share/darling/guest-metadata/system.json').exists())

    def test_special_source_refuses_and_symlinked_selection_root_refuses(self):
        fifo = self.provider / 'usr/share/doc/xz/special'
        os.mkfifo(fifo)
        project = self.configure()
        result = self.build(project, expect=False)
        self.assertIn('regular', result.stdout)
        fifo.unlink()
        unexpected = self.provider / 'usr/bin'
        unexpected.mkdir()
        self.configure(expect=False, error_prefix='XZ resource has no authored public-data policy:')
        unexpected.rmdir()
        moved = self.provider / 'real-usr'
        (self.provider / 'usr').rename(moved)
        (self.provider / 'usr').symlink_to(moved, target_is_directory=True)
        self.configure(expect=False)

    def test_complete_resource_image_refuses_extra_paths_modified_bytes_and_aliases(self):
        project = self.configure(complete=True)
        self.build(project)
        destination = self.fixture.install(project)
        self.assert_package(project, destination, self.expected())
        plan = project.build / 'guest-image/declarations.json'
        for case in ('complete', 'extra', 'bytes', 'link'):
            with self.subTest(case=case):
                stage = self.fixture.root / case
                stage.mkdir(mode=0o700)
                shutil.copytree(destination / 'libexec/darling', stage / 'tree', symlinks=True)
                shutil.copytree(destination / 'share/darling/guest-metadata', stage / 'metadata', symlinks=True)
                (stage / 'tree').chmod(0o700)
                (stage / 'metadata').chmod(0o700)
                if case == 'complete':
                    report = resources.envelope.complete(stage, plan, 'a' * 32)
                    self.assertEqual((report['entry_count'], report['declared_regular_files']), (75, 41))
                    for flag in resources.envelope.contract.FALSE_QUALIFICATIONS:
                        self.assertIs(report[flag], False)
                    continue
                if case == 'extra':
                    (stage / 'tree/usr/share/doc/xz/extra').write_bytes(b'extra\n')
                elif case == 'bytes':
                    (stage / 'tree/usr/include/lzma.h').write_bytes(b'changed\n')
                else:
                    alias = stage / 'tree/usr/share/man/man1/lzcat.1'
                    alias.unlink()
                    alias.symlink_to('xzdec.1')
                reason = {'extra': 'exactly covered', 'bytes': 'content binding', 'link': 'symlink text'}[case]
                with self.assertRaisesRegex(resources.envelope.EnvelopeError, reason):
                    resources.envelope.complete(stage, plan, 'b' * 32)
                self.assertFalse((stage / 'image.json').exists())


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(LzmaArchive)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)
