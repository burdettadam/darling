#!/usr/bin/env python3
"""Exercise framework resource declarations against actual private CMake installs."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import unittest


sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Reuse the existing actual-install harness without inheriting or rerunning its
# unrelated tests. Only the Mach-O compilation graph uses native tiny stubs.
declarations = load('framework_metadata_fixture', ROOT / 'tests/guest-metadata-declarations.py')
envelope = load('framework_metadata_envelope', ROOT / 'tools/install/complete-image-envelope.py')
FRAMEWORK_MODULE = Path(os.environ.get('DARLING_FRAMEWORK_METADATA_MODULE',
                                     ROOT / 'cmake/darling_framework.cmake')).resolve()
literal = declarations.literal


class FrameworkResourceMetadata(unittest.TestCase):
    def setUp(self):
        self.fixture = declarations.GuestMetadataDeclarations()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def prelude(self):
        return self.fixture.framework_prelude().replace(
            'include(darling_framework)\n', 'include(' + literal(FRAMEWORK_MODULE) + ')\n')

    def configure(self, body, **options):
        return self.fixture.configure(self.prelude() + body, minimum='3.14', **options)

    def resources(self):
        return ('file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/data" "ordinary resource data\\n")\n'
                'execute_process(COMMAND chmod 0700 "${CMAKE_CURRENT_BINARY_DIR}/data" RESULT_VARIABLE mode_status)\n'
                'if(NOT mode_status STREQUAL "0")\nmessage(FATAL_ERROR "fixture chmod failed")\nendif()\n')

    def source_link(self, name, target):
        return ('file(CREATE_LINK ' + literal(target) + ' "${CMAKE_CURRENT_SOURCE_DIR}/' + name
                + '" SYMBOLIC RESULT link_status)\n'
                'if(NOT link_status STREQUAL "0")\n'
                'message(FATAL_ERROR "fixture source link creation failed")\nendif()\n')

    def entry(self, entries, path, kind, mode, *, target=None):
        expected = {'path': path, 'type': kind, 'uid': 0, 'gid': 0, 'mode': mode}
        if target is not None:
            expected['target'] = target
        self.assertEqual(entries[path], expected)

    def test_shared_nested_resource_directories_are_declared_and_installed_once(self):
        body = (self.resources()
                + 'add_framework(Nested CURRENT_VERSION VERSION A RESOURCES\n'
                'shared/deep/first.txt "${CMAKE_CURRENT_BINARY_DIR}/data"\n'
                'shared/deep/second.txt "${CMAKE_CURRENT_BINARY_DIR}/data"\n'
                'shared/sibling.txt "${CMAKE_CURRENT_BINARY_DIR}/data")\n'
                'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME gui)\n'
                'add_separated_framework(Split CURRENT_VERSION VERSION B PRIVATE RESOURCES\n'
                'shared/deep/first.txt "${CMAKE_CURRENT_BINARY_DIR}/data"\n'
                'shared/deep/second.txt "${CMAKE_CURRENT_BINARY_DIR}/data")\n')
        project = self.configure(body)
        self.fixture.build(project)
        for component, framework, version, area in (
                ('core', 'Nested', 'A', 'Frameworks'), ('gui', 'Split', 'B', 'PrivateFrameworks')):
            with self.subTest(component=component):
                destination = self.fixture.install(project, component)
                entries = self.fixture.assert_declared_objects(destination, component)
                base = f'System/Library/{area}/{framework}.framework/Versions/{version}/Resources'
                binary = base.rsplit('/', 1)[0] + '/' + framework
                self.entry(entries, binary, 'file', '0755')
                self.assertEqual(stat.S_IMODE((destination / 'libexec/darling' / binary).stat().st_mode), 0o755)
                for suffix in ('shared', 'shared/deep'):
                    self.entry(entries, base + '/' + suffix, 'directory', '0755')
                    native = (destination / 'libexec/darling' / base / suffix).lstat()
                    self.assertEqual(stat.S_IMODE(native.st_mode), 0o755)
                    self.assertEqual((native.st_uid, native.st_gid), (os.getuid(), os.getgid()))
                for suffix in ('first.txt', 'second.txt'):
                    path = base + '/shared/deep/' + suffix
                    self.entry(entries, path, 'file', '0644')
                    self.assertEqual((destination / 'libexec/darling' / path).read_bytes(), b'ordinary resource data\n')
                    self.assertEqual(stat.S_IMODE((destination / 'libexec/darling' / path).stat().st_mode), 0o644)
                self.assertEqual({p.stem for p in (destination / 'share/darling/guest-metadata').glob('*.json')}, {component})
                self.assertFalse((destination / 'share/darling/guest-metadata/generation.manifest').exists())

    def test_existing_source_symlinks_keep_literal_targets_in_both_framework_helpers(self):
        targets = ('../missing target', '/absolute/missing', './raw//../literal', '${unexpanded};"quoted"\\tail',
                   'existing-directory', 'existing-file')
        body = (self.resources()
                + 'file(MAKE_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/existing-directory")\n'
                'file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/existing-file" "must not follow\\n")\n'
                + ''.join(self.source_link('link-' + str(i), target) for i, target in enumerate(targets)))
        pairs = '\n'.join('links/link-' + str(i) + ' link-' + str(i) for i in range(len(targets)))
        body += ('add_framework(Linked CURRENT_VERSION VERSION A RESOURCES ' + pairs + ')\n'
                 'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME gui)\n'
                 'add_separated_framework(SplitLinked CURRENT_VERSION VERSION C RESOURCES ' + pairs + ')\n')
        project = self.configure(body)
        self.fixture.build(project)
        for component, framework, version in (('core', 'Linked', 'A'), ('gui', 'SplitLinked', 'C')):
            destination = self.fixture.install(project, component)
            entries = self.fixture.assert_declared_objects(destination, component)
            base = f'System/Library/Frameworks/{framework}.framework/Versions/{version}/Resources/links'
            self.entry(entries, base, 'directory', '0755')
            for i, target in enumerate(targets):
                with self.subTest(framework=framework, target=target):
                    path = base + '/link-' + str(i)
                    self.entry(entries, path, 'symlink', '0777', target=target)
                    native = destination / 'libexec/darling' / path
                    self.assertTrue(native.is_symlink())
                    self.assertEqual(os.readlink(native), target)
                    self.assertFalse(native.exists(), 'fixture links must remain dangling; no target is copied')

    def test_current_and_noncurrent_versions_own_separate_resource_parents(self):
        body = (self.resources()
                + 'add_framework(Versioned VERSION A RESOURCES nested/data "${CMAKE_CURRENT_BINARY_DIR}/data")\n'
                'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME gui)\n'
                'add_framework(Versioned CURRENT_VERSION VERSION B RESOURCES nested/data "${CMAKE_CURRENT_BINARY_DIR}/data")\n')
        project = self.configure(body)
        self.fixture.build(project)
        destination = self.fixture.install(project)
        root = 'System/Library/Frameworks/Versioned.framework'
        core = self.fixture.assert_declared_objects(destination, 'core')
        gui = self.fixture.assert_declared_objects(destination, 'gui')
        self.entry(core, root + '/Versions/A/Resources/nested', 'directory', '0755')
        self.entry(gui, root + '/Versions/B/Resources/nested', 'directory', '0755')
        self.assertNotIn(root + '/Resources', core)
        self.assertNotIn(root + '/Versions/Current', core)
        self.entry(gui, root + '/Resources', 'symlink', '0777', target='Versions/Current/Resources')
        self.entry(gui, root + '/Versions/Current', 'symlink', '0777', target='B')
        selected = self.fixture.install(project, 'core')
        self.assertFalse((selected / 'libexec/darling' / root / 'Resources').exists())
        self.assertFalse((selected / 'share/darling/guest-metadata/gui.json').exists())

    def test_separated_noncurrent_install_block_preserves_versioned_output_and_resources(self):
        source = FRAMEWORK_MODULE.read_text()
        start = source.index('function(add_separated_framework name)')
        layout = source[start:source.index('\n\tset(DYLIB_INSTALL_NAME ', start)]
        start = source.index('\n\tinstall(FILES ${CMAKE_CURRENT_BINARY_DIR}/${my_name}', start)
        # As in the existing declaration fixture, substitute the unrelated
        # pre-existing noncurrent slice-alias graph. Execute the actual layout
        # and install blocks, without claiming a complete noncurrent build.
        body = (self.resources() + self.source_link('link', '../literal') + layout
                + '\nfile(WRITE "${CMAKE_CURRENT_BINARY_DIR}/${my_name}" "versioned artifact\\n")\n'
                + source[start:]
                + '\nadd_separated_framework(Older VERSION C PRIVATE IOSSUPPORT RESOURCES\n'
                'nested/data "${CMAKE_CURRENT_BINARY_DIR}/data" nested/link link)\n')
        project = self.configure(body)
        destination = self.fixture.install(project, 'core')
        entries = self.fixture.assert_declared_objects(destination, 'core')
        base = 'System/iOSSupport/System/Library/PrivateFrameworks/Older.framework'
        self.assertEqual(len(entries), 6)
        self.entry(entries, base + '/Versions/C/Older_C', 'file', '0755')
        self.assertEqual(stat.S_IMODE((destination / 'libexec/darling' / base / 'Versions/C/Older_C').stat().st_mode), 0o755)
        self.entry(entries, base + '/Versions/C/Resources/nested', 'directory', '0755')
        self.entry(entries, base + '/Versions/C/Resources/nested/data', 'file', '0644')
        self.entry(entries, base + '/Versions/C/Resources/nested/link', 'symlink', '0777', target='../literal')
        self.assertNotIn(base + '/Resources', entries)
        self.assertFalse((destination / 'libexec/darling' / base / 'Versions/Current').exists())

    def test_no_install_resources_stay_excluded_and_undeclared(self):
        body = (self.resources() + self.source_link('dangling', '../missing')
                + 'add_framework(Included CURRENT_VERSION VERSION A)\n'
                'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME gui)\n'
                'add_framework(Excluded CURRENT_VERSION VERSION A NO_INSTALL RESOURCES\n'
                'nested/data "${CMAKE_CURRENT_BINARY_DIR}/data" nested/link dangling)\n')
        project = self.configure(body)
        self.fixture.build(project)
        full = self.fixture.install(project)
        root = 'System/Library/Frameworks/Excluded.framework'
        self.assertFalse((full / 'libexec/darling' / root).exists())
        self.assertFalse((full / 'share/darling/guest-metadata/gui.json').exists())
        selected = self.fixture.install(project, 'gui')
        self.assertEqual((selected / 'libexec/darling' / root / 'Versions/A/Resources/nested/data').read_bytes(), b'ordinary resource data\n')
        self.assertEqual(os.readlink(selected / 'libexec/darling' / root / 'Versions/A/Resources/nested/link'), '../missing')
        self.assertFalse((selected / 'share/darling/guest-metadata').exists())

    def test_child_frameworks_do_not_claim_shared_parent_framework_objects(self):
        body = (self.resources()
                + 'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME gui)\n'
                'add_framework(Child CURRENT_VERSION VERSION A PARENT Container PARENT_VERSION C PARENT_COMPONENT core\n'
                'RESOURCES nested/data "${CMAKE_CURRENT_BINARY_DIR}/data")\n'
                'add_framework(Sibling CURRENT_VERSION VERSION A PARENT Container PARENT_VERSION C PARENT_COMPONENT core\n'
                'RESOURCES nested/data "${CMAKE_CURRENT_BINARY_DIR}/data")\n')
        project = self.configure(body)
        self.fixture.build(project)
        destination = self.fixture.install(project)
        entries = self.fixture.assert_declared_objects(destination, 'gui')
        parent = 'System/Library/Frameworks/Container.framework'
        for name in ('Child', 'Sibling'):
            self.entry(entries, parent + f'/Versions/C/Frameworks/{name}.framework/Versions/A/Resources/nested', 'directory', '0755')
        for suffix in ('', '/Versions', '/Versions/C', '/Versions/C/Frameworks', '/Frameworks'):
            self.assertNotIn(parent + suffix, entries)
        core = self.fixture.install(project, 'core')
        self.assertEqual(os.readlink(core / 'libexec/darling' / parent / 'Frameworks'), 'Versions/Current/Frameworks')
        self.assertFalse((core / 'share/darling/guest-metadata').exists())

    def test_repeated_leaf_and_file_parent_conflicts_are_rejected(self):
        for pairs in (
                'nested/data data nested/data data',
                'nested data nested/child data',
                'nested/child data nested data',
                'nested dangling nested/child data',
                'nested/child data nested dangling'):
            with self.subTest(pairs=pairs):
                body = ('file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/data" "data")\n'
                        + self.source_link('dangling', '../missing')
                        + 'add_framework(Conflict CURRENT_VERSION VERSION A RESOURCES ' + pairs + ')\n')
                self.configure(body, expect=False)

    def test_foreign_parent_declarations_are_not_silently_deduplicated(self):
        path = 'System/Library/Frameworks/Conflict.framework/Versions/A/Resources/nested'
        foreign = declarations.call(declarations.record(path, component='foreign'))
        framework = ('file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/data" "data")\n'
                     'add_framework(Conflict CURRENT_VERSION VERSION A RESOURCES nested/data data)\n')
        for body in (foreign + framework, framework + foreign):
            with self.subTest(order=body.startswith('darling_declare')):
                project = self.configure(body, expect=False)
                self.assertIn('duplicate physical PATH', project.result.stdout)

    def test_invalid_resource_destinations_are_rejected_before_normalization(self):
        for path in ('../outside', '/absolute', 'nested/../outside', 'nested//data', 'nested/./data', 'trailing/'):
            with self.subTest(path=path):
                self.configure(self.resources() + 'add_framework(Invalid CURRENT_VERSION VERSION A RESOURCES '
                               + literal(path) + ' "${CMAKE_CURRENT_BINARY_DIR}/data")\n', expect=False)
        project = self.configure('add_framework(Unpaired CURRENT_VERSION VERSION A RESOURCES only-path)\n', expect=False)
        self.assertIn('destination/source pairs', ' '.join(project.result.stdout.split()))

    def generated(self, *, symlink=False):
        command = ('create_symlink "${CMAKE_CURRENT_SOURCE_DIR}/input"' if symlink
                   else 'copy "${CMAKE_CURRENT_SOURCE_DIR}/input"')
        return ('file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/input" "generated resource\\n")\n'
                'add_custom_command(OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/generated"\n'
                'COMMAND "${CMAKE_COMMAND}" -E ' + command + ' "${CMAKE_CURRENT_BINARY_DIR}/generated"\n'
                'DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/input" VERBATIM)\n'
                'add_custom_target(generate_resource ALL DEPENDS "${CMAKE_CURRENT_BINARY_DIR}/generated")\n'
                'add_framework(Generated CURRENT_VERSION VERSION A RESOURCES nested/generated "${CMAKE_CURRENT_BINARY_DIR}/generated")\n'
                'darling_install_guest_metadata_declarations()\ndarling_install_guest_metadata_payloads()\n')

    def test_build_generated_regular_resource_has_explicit_file_policy_and_actual_payload(self):
        project = self.configure(self.generated(), finalize=False)
        self.assertFalse((project.build / 'generated').exists())
        self.fixture.build(project)
        destination = self.fixture.install(project)
        entries = self.fixture.assert_declared_objects(destination, 'core')
        path = 'System/Library/Frameworks/Generated.framework/Versions/A/Resources/nested/generated'
        self.entry(entries, path, 'file', '0644')
        self.entry(entries, path.rsplit('/', 1)[0], 'directory', '0755')
        self.assertEqual((destination / 'libexec/darling' / path).read_bytes(), b'generated resource\n')
        payloads = json.loads((destination / 'share/darling/guest-metadata/payloads.manifest').read_text())
        self.assertEqual({row['path'] for row in payloads['files']},
                         {path, 'System/Library/Frameworks/Generated.framework/Versions/A/Generated'})

    def test_build_generated_symlink_cannot_satisfy_regular_payload_declaration(self):
        project = self.configure(self.generated(symlink=True), finalize=False)
        self.assertFalse((project.build / 'generated').exists())
        self.fixture.build(project)
        self.assertTrue((project.build / 'generated').is_symlink())
        environment = dict(os.environ, DESTDIR=str(self.fixture.root / 'failed-stage'))
        result = self.fixture.command(declarations.CMAKE, '-P', project.build / 'cmake_install.cmake', env=environment)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Guest metadata payloads:', result.stdout)
        destination = Path(environment['DESTDIR']) / project.prefix.relative_to('/')
        self.assertFalse((destination / 'share/darling/guest-metadata/payloads.manifest').exists())
        self.assertFalse(project.prefix.exists())

    def complete_project(self):
        body = (self.resources() + self.source_link('source-link', '../literal-target')
                + 'include(' + literal(ROOT / 'cmake/darling_complete_image.cmake') + ')\n'
                'install(DIRECTORY DESTINATION libexec/darling/frameworks COMPONENT core)\n'
                + declarations.call(declarations.record('frameworks'))
                + 'add_framework(Complete CURRENT_VERSION VERSION A PARENT_DIR /frameworks RESOURCES\n'
                'nested/data "${CMAKE_CURRENT_BINARY_DIR}/data" nested/link source-link)\n'
                'darling_install_guest_metadata_declarations()\n'
                'darling_generate_guest_image_declarations(ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755 COMPONENT core)\n'
                'darling_install_guest_metadata_payloads()\n')
        project = self.configure(body, finalize=False)
        self.fixture.build(project)
        return project

    def staged(self, project):
        destination = self.fixture.install(project)
        stage = self.fixture.root / 'complete-stage'
        stage.mkdir(mode=0o700)
        shutil.copytree(destination / 'libexec/darling', stage / 'tree', symlinks=True)
        shutil.copytree(destination / 'share/darling/guest-metadata', stage / 'metadata', symlinks=True)
        (stage / 'tree').chmod(0o700)
        (stage / 'metadata').chmod(0o700)
        return stage

    def test_actual_nested_resource_install_completes_only_its_explicit_private_image(self):
        project = self.complete_project()
        stage = self.staged(project)
        receipt = envelope.complete(stage, project.build / 'guest-image/declarations.json', 'a' * 32)
        self.assertTrue(receipt['completed'])
        self.assertEqual((receipt['entry_count'], receipt['declared_regular_files']), (12, 2))
        for key in envelope.contract.FALSE_QUALIFICATIONS:
            self.assertIs(receipt[key], False)
        catalog = json.loads((stage / 'metadata/core.json').read_text())
        self.assertEqual(catalog['coverage'], 'partial')
        self.assertFalse(catalog['runtime_admitted'])

    def test_changed_source_link_target_cannot_complete_its_original_declaration(self):
        project = self.complete_project()
        source = project.source / 'source-link'
        source.unlink()
        source.symlink_to('../changed-target')
        stage = self.staged(project)
        link = stage / 'tree/frameworks/Complete.framework/Versions/A/Resources/nested/link'
        self.assertEqual(os.readlink(link), '../changed-target')
        with self.assertRaisesRegex(envelope.EnvelopeError, 'symlink text'):
            envelope.complete(stage, project.build / 'guest-image/declarations.json', 'b' * 32)
        self.assertFalse((stage / 'image.json').exists())


if __name__ == '__main__':
    unittest.main()

