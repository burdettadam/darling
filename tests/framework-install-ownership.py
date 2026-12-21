#!/usr/bin/env python3
"""Check explicit framework-parent ownership with actual private CMake installs."""
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import unittest


sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = ROOT
FRAMEWORK_MODULE = ROOT / 'cmake/darling_framework.cmake'
OWNERSHIP_MODULE = ROOT / 'cmake/darling_framework_ownership.cmake'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


declarations = load('framework_ownership_fixture', ROOT / 'tests/guest-metadata-declarations.py')
envelope = load('framework_ownership_envelope', ROOT / 'tools/install/complete-image-envelope.py')
literal = declarations.literal
CHILDREN = ('AE', 'CarbonCore', 'DictionaryServices', 'FSEvents', 'LaunchServices',
            'Metadata', 'OSServices', 'SearchKit', 'SharedFileList')
RESOURCE_CHILDREN = {'CarbonCore', 'DictionaryServices', 'Metadata', 'SearchKit'}


def command_block(source, command):
    """Extract one exact source command; quoted parentheses are not syntax."""
    found = re.search(r'(?m)^' + re.escape(command) + r'\(', source)
    if found is None:
        raise AssertionError('Expected source command is absent: ' + command)
    depth = 0
    quoted = False
    escaped = False
    for index in range(found.start(), len(source)):
        char = source[index]
        if escaped:
            escaped = False
            continue
        if char == '\\':
            escaped = True
        elif char == '"':
            quoted = not quoted
        elif not quoted:
            depth += char == '('
            depth -= char == ')'
            if char == ')' and depth == 0:
                return source[found.start():index + 1] + '\n'
    raise AssertionError('Unterminated source command: ' + command)


class FrameworkInstallOwnership(unittest.TestCase):
    def setUp(self):
        self.fixture = declarations.GuestMetadataDeclarations()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def prelude(self):
        # Real framework helpers and CMake installation are retained. Native
        # tiny libraries replace only the unavailable Mach-O compilation and
        # dependency graph, including when exact calls run in child directories.
        return (self.fixture.framework_prelude()
                .replace('include(darling_framework)\n', 'include(' + literal(FRAMEWORK_MODULE) + ')\n')
                .replace('${CMAKE_CURRENT_BINARY_DIR}/fixture.c', '${CMAKE_BINARY_DIR}/fixture.c')
                + 'include(' + literal(OWNERSHIP_MODULE) + ')\n'
                'include(darling_unit)\n'
                'function(target_link_libraries)\nendfunction()\n')

    def configure(self, body, **options):
        return self.fixture.configure(self.prelude() + body, minimum='3.14', **options)

    def directory(self, path, component='core'):
        return ('install(DIRECTORY DESTINATION ' + literal('libexec/darling/' + path)
                + ' COMPONENT ' + literal(component) + ')\n'
                + declarations.call(declarations.record(path, component=component)))

    def owner(self, *, root='frameworks', parent='Container', version='A',
              component='core', current=True):
        return ('darling_install_framework_children(ROOT ' + literal(root)
                + ' PARENT ' + literal(parent) + ' VERSION ' + literal(version)
                + ' COMPONENT ' + literal(component) + (' CURRENT_VERSION' if current else '') + ')\n')

    def child(self, name='Child', *, root='/frameworks', parent='Container', version='A',
              component='gui', parent_component='core', managed=True, no_install=False):
        return ('set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME ' + literal(component) + ')\n'
                'add_framework(' + name + ' CURRENT_VERSION VERSION A PARENT_DIR ' + literal(root)
                + ' PARENT ' + literal(parent) + ' PARENT_VERSION ' + literal(version)
                + (' PARENT_COMPONENT ' + literal(parent_component) if parent_component is not None else '')
                + (' PARENT_MANAGED' if managed else '') + (' NO_INSTALL' if no_install else '') + ')\n')

    def parent(self, *, version='A', current=True, component='core'):
        return ('set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME ' + literal(component) + ')\n'
                'add_framework(Container VERSION ' + literal(version)
                + ' PARENT_DIR /frameworks' + (' CURRENT_VERSION' if current else '') + ')\n')

    def entry(self, entries, path, kind='directory', mode='0755', target=None):
        expected = dict(path=path, type=kind, uid=0, gid=0, mode=mode)
        if target is not None:
            expected['target'] = target
        self.assertEqual(entries[path], expected)

    def parent_alias_rules(self, project):
        # Count actual generated installation actions for the shared alias.
        # Duplicate native symlink replacements are observable installer work,
        # even when they leave identical final text.
        return sum(path.read_text().count('create_symlink "Versions/Current/Frameworks"')
                   for path in project.build.rglob('cmake_install.cmake'))

    def system_body(self):
        return ('set(COMPONENT_core TRUE)\n'
                'add_subdirectory(' + literal(SOURCE_ROOT / 'src/frameworks') + ' frameworks)\n')

    def core_services_body(self):
        source_dir = SOURCE_ROOT / 'src/frameworks/CoreServices'
        source = (source_dir / 'CMakeLists.txt').read_text()
        version = re.search(r'(?m)^set\(FRAMEWORK_VERSION [^\n]+\)', source)
        self.assertIsNotNone(version)
        body = ('function(ownership_coreservices)\n'
                'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME cli_gui_common)\n'
                + version.group() + '\n'
                + command_block(source, 'darling_install_framework_children'))
        # The nine actual add_framework calls are used unchanged. Source and
        # dependency lists are consumed by the native compilation stand-ins;
        # adjacent daemon, executable and setcap install rules never execute.
        for name in CHILDREN:
            child_dir = source_dir / 'src' / name
            child_source = (child_dir / 'CMakeLists.txt').read_text()
            child_version = re.search(r'(?m)^set\(SUBFRAMEWORK_VERSION [^\n]+\)', child_source)
            self.assertIsNotNone(child_version)
            child_body = child_version.group() + '\n' + command_block(child_source, 'add_framework')
            body += ('file(MAKE_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/children/' + name + '")\n'
                     'file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/children/' + name + '/CMakeLists.txt" '
                     + literal(child_body) + ')\n')
            if name in RESOURCE_CHILDREN:
                body += ('configure_file(' + literal(child_dir / 'Info.plist')
                         + ' "${CMAKE_CURRENT_SOURCE_DIR}/children/' + name + '/Info.plist" COPYONLY)\n')
            body += 'add_subdirectory("${CMAKE_CURRENT_SOURCE_DIR}/children/' + name + '" children/' + name + ')\n'
        body += ('configure_file(' + literal(source_dir / 'Info.plist')
                 + ' "${CMAKE_CURRENT_SOURCE_DIR}/Info.plist" COPYONLY)\n'
                 + command_block(source, 'add_framework'))
        for name in ('SystemVersion.plist.in', 'SystemVersionCompat.plist.in'):
            body += ('configure_file(' + literal(source_dir / name)
                     + ' "${CMAKE_CURRENT_SOURCE_DIR}/' + name + '" COPYONLY)\n')
        body += ('set_property(GLOBAL PROPERTY DARLING_OS_PRODUCT_VERSION 11.0)\n'
                 'set_property(GLOBAL PROPERTY DARLING_OS_BUILD_VERSION 20A2411)\n'
                 + source[source.index('get_property(DARLING_OS_PRODUCT_VERSION GLOBAL PROPERTY'):]
                 + '\nendfunction()\nownership_coreservices()\n')
        return body

    def test_actual_system_framework_and_roots_install_only_core(self):
        project = self.configure(self.system_body())
        destination = self.fixture.install(project, 'core')
        entries = self.fixture.assert_declared_objects(destination, 'core')
        self.assertEqual(len(entries), 11)
        base = 'System/Library/Frameworks/System.framework'
        for path in ('System/Library/Frameworks', 'System/Library/PrivateFrameworks',
                     base, base + '/Versions', base + '/Versions/B', base + '/Versions/B/Resources'):
            self.entry(entries, path)
            native = (destination / 'libexec/darling' / path).stat()
            self.assertEqual((native.st_uid, native.st_gid), (os.getuid(), os.getgid()))
            self.assertEqual(stat.S_IMODE(native.st_mode), 0o755)
        resource = base + '/Versions/B/Resources/Info.plist'
        self.entry(entries, resource, 'file', '0644')
        self.assertEqual((destination / 'libexec/darling' / resource).read_bytes(),
                         (SOURCE_ROOT / 'src/frameworks/System/Info.plist').read_bytes())
        for suffix, target in (
                ('Versions/B/System', '../../../../../../usr/lib/libSystem.B.dylib'),
                ('Versions/Current', 'B'), ('System', 'Versions/Current/System'),
                ('Resources', 'Versions/Current/Resources')):
            self.entry(entries, base + '/' + suffix, 'symlink', '0777', target)
        other = self.fixture.install(project, 'cli_gui_common')
        self.assertFalse((other / 'libexec/darling').exists())
        self.assertFalse((other / 'share/darling/guest-metadata').exists())

    def test_java_framework_units_declare_the_container_and_both_aliases(self):
        frameworks = ROOT / 'src/frameworks'
        source = (frameworks / 'CMakeLists.txt').read_text()
        start = source.index('darling_add_unit(fw-JavaVM JavaVM)')
        last = 'darling_add_unit(fw-JavaRuntimeSupport JavaRuntimeSupport)'
        block = source[start:source.index(last, start) + len(last)] + '\n'
        body = 'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME cli_gui_common)\n'
        for name in ('JavaVM', 'JavaRuntimeSupport'):
            producer = (frameworks / name / 'CMakeLists.txt').read_text()
            contents = producer[producer.index('set(FRAMEWORK_VERSION'):].split('\n', 1)[0] + '\n'
            contents += producer[producer.index('add_framework('):]
            body += ('file(MAKE_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/' + name + '")\n'
                     'file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/' + name + '/CMakeLists.txt" '
                     + literal(contents) + ')\n')
        project = self.configure(body + block)
        self.fixture.build(project)
        dest = self.fixture.install(project, 'cli_gui_common')
        entries = self.fixture.assert_declared_objects(dest, 'cli_gui_common')
        root = 'System/Library/Frameworks/'
        parent = root + 'JavaVM.framework'
        self.entry(entries, parent + '/Versions/A/Frameworks')
        self.entry(entries, parent + '/Frameworks', 'symlink', '0777', 'Versions/Current/Frameworks')
        self.entry(entries, root + 'JavaRuntimeSupport.framework', 'symlink', '0777',
                   'JavaVM.framework/Frameworks/JavaRuntimeSupport.framework')
        self.assertEqual(self.parent_alias_rules(project), 1)
        tree = dest / 'libexec/darling'
        self.assertTrue((tree / root / 'JavaRuntimeSupport.framework/JavaRuntimeSupport').samefile(
            tree / parent / 'Versions/A/Frameworks/JavaRuntimeSupport.framework/Versions/A/JavaRuntimeSupport'))
        skipped = self.configure(body + 'set(DARLING_SKIP_UNITS fw-JavaRuntimeSupport)\n' + block)
        self.assertEqual(self.parent_alias_rules(skipped), 0)
        self.assertNotIn(parent + '/Versions/A/Frameworks', self.fixture.catalog(skipped.build, 'cli_gui_common'))

    def test_exact_coreservices_calls_have_one_parent_owner_and_generated_resources(self):
        project = self.configure(self.core_services_body())
        self.fixture.build(project)
        destination = self.fixture.install(project, 'cli_gui_common')
        entries = self.fixture.assert_declared_objects(destination, 'cli_gui_common')
        self.assertEqual(len(entries), 80)
        base = 'System/Library/Frameworks/CoreServices.framework'
        self.entry(entries, base + '/Versions/A/Frameworks')
        self.entry(entries, base + '/Frameworks', 'symlink', '0777', 'Versions/Current/Frameworks')
        self.assertEqual(self.parent_alias_rules(project), 1)
        for name in CHILDREN:
            child = base + '/Versions/A/Frameworks/' + name + '.framework'
            self.entry(entries, child + '/Versions/A/' + name, 'file')
            self.assertEqual(os.readlink(destination / 'libexec/darling' / child / 'Versions/Current'), 'A')
        self.entry(entries, 'System/Library/CoreServices')
        for name in ('SystemVersion.plist', 'SystemVersionCompat.plist'):
            path = 'System/Library/CoreServices/' + name
            self.entry(entries, path, 'file', '0644')
            self.assertEqual((destination / 'libexec/darling' / path).read_bytes(),
                             (project.build / name).read_bytes())
            self.assertIn(b'20A2411', (project.build / name).read_bytes())
        self.assertFalse((destination / 'share/darling/guest-metadata/core.json').exists())
        self.assertFalse((destination / 'libexec/darling/usr').exists())
        self.assertFalse((self.fixture.install(project, 'core') / 'libexec/darling').exists())

    def test_component_selected_children_do_not_install_or_declare_parent_objects(self):
        body = self.directory('frameworks') + self.owner() + self.parent()
        body += self.child() + self.child('Sibling')
        project = self.configure(body)
        self.fixture.build(project)
        core_stage = self.fixture.install(project, 'core')
        core = self.fixture.assert_declared_objects(core_stage, 'core')
        self.assertEqual(len(core), 9)
        base = 'frameworks/Container.framework'
        self.entry(core, base + '/Versions/A/Frameworks')
        self.entry(core, base + '/Frameworks', 'symlink', '0777', 'Versions/Current/Frameworks')
        self.assertFalse((core_stage / 'libexec/darling' / base / 'Versions/A/Frameworks/Child.framework').exists())
        child_stage = self.fixture.install(project, 'gui')
        children = self.fixture.assert_declared_objects(child_stage, 'gui')
        self.assertEqual(len(children), 12)
        self.assertTrue(core.keys().isdisjoint(children))
        for suffix in ('', '/Versions', '/Versions/A', '/Versions/A/Frameworks', '/Frameworks'):
            self.assertNotIn(base + suffix, children)
        self.assertFalse((child_stage / 'libexec/darling' / base / 'Frameworks').is_symlink())
        self.assertFalse((child_stage / 'share/darling/guest-metadata/core.json').exists())
        self.assertEqual(self.parent_alias_rules(project), 1)

    def test_owner_version_root_name_and_component_must_match(self):
        cases = (
            ('absent', '', self.child()),
            ('version', self.owner(), self.child(version='B')),
            ('root', self.owner(), self.child(root='/other')),
            ('parent', self.owner(), self.child(parent='Different')),
            ('component', self.owner(), self.child(parent_component='other')),
            ('inherited component', self.owner(), self.child(parent_component=None)),
        )
        for name, owner, child in cases:
            with self.subTest(case=name):
                project = self.configure(owner + child, expect=False, error_prefix='Guest framework ownership:')
                self.assertIn('missing matching parent owner', ' '.join(project.result.stdout.split()))
                self.assertFalse((project.build / 'cmake_install.cmake').exists())

    def test_managed_child_requires_explicit_parent(self):
        project = self.configure('add_framework(Child CURRENT_VERSION VERSION A PARENT_MANAGED)\n',
                                 expect=False, error_prefix='Guest framework ownership:')
        self.assertIn('PARENT_MANAGED requires PARENT', ' '.join(project.result.stdout.split()))

    def test_owner_defaults_to_the_child_install_component_only_when_it_matches(self):
        project = self.configure(self.owner(component='gui') + self.child(parent_component=None))
        self.fixture.build(project)
        destination = self.fixture.install(project, 'gui')
        entries = self.fixture.assert_declared_objects(destination, 'gui')
        self.assertEqual(len(entries), 8)
        self.assertEqual(self.parent_alias_rules(project), 1)

    def test_literal_owner_arguments_reject_omissions_duplicates_and_invalid_paths(self):
        valid = 'ROOT frameworks PARENT Container VERSION A COMPONENT core'
        cases = [
            'PARENT Container VERSION A COMPONENT core', 'ROOT frameworks VERSION A COMPONENT core',
            'ROOT frameworks PARENT Container COMPONENT core', 'ROOT frameworks PARENT Container VERSION A',
            valid + ' ROOT elsewhere', valid + ' CURRENT_VERSION CURRENT_VERSION', valid + ' UNKNOWN value',
            'ROOT', valid.replace('ROOT frameworks', 'ROOT /absolute'),
            valid.replace('ROOT frameworks', 'ROOT ../escape'),
            valid.replace('ROOT frameworks', 'ROOT frameworks//nested'),
            valid.replace('ROOT frameworks', 'ROOT frameworks/./nested'),
            valid.replace('PARENT Container', 'PARENT .'),
            valid.replace('PARENT Container', 'PARENT "A/B"'),
            valid.replace('VERSION A', 'VERSION ..'),
            valid.replace('VERSION A', 'VERSION "$<CONFIG>"'),
            valid.replace('COMPONENT core', 'COMPONENT ""'),
            valid.replace('COMPONENT core', 'COMPONENT bad/component'),
        ]
        for arguments in cases:
            with self.subTest(arguments=arguments):
                project = self.configure('darling_install_framework_children(' + arguments + ')\n',
                                         expect=False, error_prefix='Guest ')
                self.assertFalse((project.build / 'cmake_install.cmake').exists())
                self.assertFalse((project.build / 'guest-metadata').exists())

    def test_duplicate_shared_declarations_stay_errors_in_both_orders(self):
        base = 'frameworks/Container.framework'
        foreign_directory = declarations.call(declarations.record(base + '/Versions/A/Frameworks', component='foreign'))
        foreign_alias = declarations.call(declarations.record(base + '/Frameworks', kind='symlink', mode='0777',
                                                              component='foreign', target='Versions/Current/Frameworks'))
        cases = (self.owner() + self.owner(), self.owner() + self.owner(component='foreign'),
                 foreign_directory + self.owner(), self.owner() + foreign_directory,
                 foreign_alias + self.owner(), self.owner() + foreign_alias,
                 self.owner() + self.owner(version='B'))
        for index, body in enumerate(cases):
            with self.subTest(case=index):
                project = self.configure(body, expect=False)
                self.assertIn('duplicate physical PATH', project.result.stdout)
                self.assertFalse((project.build / 'cmake_install.cmake').exists())
                self.assertFalse((project.build / 'guest-metadata').exists())

    def test_multiple_parent_versions_have_one_current_alias_owner(self):
        body = (self.directory('frameworks') + self.owner(current=False) + self.parent(current=False)
                + self.owner(version='B') + self.parent(version='B')
                + self.child('Earlier') + self.child('Later', version='B'))
        project = self.configure(body)
        self.fixture.build(project)
        destination = self.fixture.install(project)
        core = self.fixture.assert_declared_objects(destination, 'core')
        children = self.fixture.assert_declared_objects(destination, 'gui')
        self.assertEqual((len(core), len(children)), (12, 12))
        base = 'frameworks/Container.framework'
        for version in ('A', 'B'):
            self.entry(core, base + '/Versions/' + version + '/Frameworks')
        self.entry(core, base + '/Versions/Current', 'symlink', '0777', 'B')
        self.entry(core, base + '/Frameworks', 'symlink', '0777', 'Versions/Current/Frameworks')
        self.assertEqual(self.parent_alias_rules(project), 1)
        self.assertTrue((destination / 'libexec/darling' / base / 'Frameworks/Later.framework/Later').is_file())

    def test_no_install_child_stays_separate_from_parent_ownership(self):
        project = self.configure(self.directory('frameworks') + self.owner() + self.parent()
                                 + self.child('Excluded', no_install=True))
        self.fixture.build(project)
        full = self.fixture.install(project)
        base = 'frameworks/Container.framework'
        self.assertEqual(len(self.fixture.assert_declared_objects(full, 'core')), 9)
        self.assertFalse((full / 'libexec/darling' / base / 'Versions/A/Frameworks/Excluded.framework').exists())
        self.assertFalse((full / 'share/darling/guest-metadata/gui.json').exists())
        selected = self.fixture.install(project, 'gui')
        self.assertTrue((selected / 'libexec/darling' / base / 'Versions/A/Frameworks/Excluded.framework/Excluded').is_file())
        self.assertFalse((selected / 'libexec/darling' / base / 'Frameworks').is_symlink())
        self.assertFalse((selected / 'share/darling/guest-metadata').exists())
        self.assertEqual(self.parent_alias_rules(project), 1)

    def test_legacy_children_keep_unowned_parent_install_behavior(self):
        project = self.configure(self.child(managed=False) + self.child('Sibling', managed=False))
        self.fixture.build(project)
        full = self.fixture.install(project)
        entries = self.fixture.assert_declared_objects(full, 'gui')
        self.assertEqual(len(entries), 12)
        base = 'frameworks/Container.framework'
        self.assertNotIn(base + '/Frameworks', entries)
        self.assertNotIn(base + '/Versions/A/Frameworks', entries)
        self.assertEqual(os.readlink(full / 'libexec/darling' / base / 'Frameworks'), 'Versions/Current/Frameworks')
        self.assertEqual(self.parent_alias_rules(project), 2)
        parent_only = self.fixture.install(project, 'core')
        self.assertTrue((parent_only / 'libexec/darling' / base / 'Frameworks').is_symlink())
        self.assertFalse((parent_only / 'share/darling/guest-metadata').exists())

    def test_child_only_complete_plan_cannot_borrow_an_unselected_parent(self):
        body = (self.directory('frameworks') + self.owner() + self.parent() + self.child()
                + 'include(' + literal(ROOT / 'cmake/darling_complete_image.cmake') + ')\n'
                'darling_install_guest_metadata_declarations()\n'
                'darling_generate_guest_image_declarations(ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755 COMPONENT gui)\n')
        project = self.configure(body, finalize=False, expect=False, error_prefix='Complete image declarations:')
        self.assertIn('selected directory ancestor', ' '.join(project.result.stdout.split()))
        self.assertFalse((project.build / 'guest-image/declarations.json').exists())

    def complete_project(self):
        body = (self.directory('System') + self.directory('System/Library') + self.system_body()
                + self.core_services_body()
                + 'include(' + literal(ROOT / 'cmake/darling_complete_image.cmake') + ')\n'
                'darling_install_guest_metadata_declarations()\n'
                'darling_generate_guest_image_declarations(ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755\n'
                'COMPONENT core COMPONENT cli_gui_common)\n'
                'darling_install_guest_metadata_payloads()\n')
        project = self.configure(body, finalize=False)
        self.fixture.build(project)
        return project

    def stage(self, project):
        destination = self.fixture.install(project)
        stage = self.fixture.root / 'complete-stage'
        stage.mkdir(mode=0o700)
        shutil.copytree(destination / 'libexec/darling', stage / 'tree', symlinks=True)
        shutil.copytree(destination / 'share/darling/guest-metadata', stage / 'metadata', symlinks=True)
        (stage / 'tree').chmod(0o700)
        (stage / 'metadata').chmod(0o700)
        return stage

    def test_exact_selected_system_and_coreservices_fixture_completes_93_entries(self):
        project = self.complete_project()
        stage = self.stage(project)
        receipt = envelope.complete(stage, project.build / 'guest-image/declarations.json', 'c' * 32)
        self.assertTrue(receipt['completed'])
        self.assertEqual((receipt['entry_count'], receipt['declared_regular_files']), (93, 18))
        for name in envelope.contract.FALSE_QUALIFICATIONS:
            self.assertIs(receipt[name], False)
        for component, count in (('core', 13), ('cli_gui_common', 80)):
            catalog = json.loads((stage / 'metadata' / (component + '.json')).read_text())
            self.assertEqual(len(catalog['entries']), count)
            self.assertEqual(catalog['coverage'], 'partial')
            self.assertFalse(catalog['runtime_admitted'])
        self.assertEqual(self.parent_alias_rules(project), 1)

    def test_changed_parent_alias_target_cannot_complete_the_authored_image(self):
        project = self.complete_project()
        stage = self.stage(project)
        link = stage / 'tree/System/Library/Frameworks/CoreServices.framework/Frameworks'
        link.unlink()
        link.symlink_to('Versions/A/Frameworks')
        with self.assertRaisesRegex(envelope.EnvelopeError, 'symlink text'):
            envelope.complete(stage, project.build / 'guest-image/declarations.json', 'd' * 32)
        self.assertFalse((stage / 'image.json').exists())


if __name__ == '__main__':
    unittest.main()
