#!/usr/bin/env python3
"""Exercise the actual ordinary-install declaration API with private CMake projects."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import stat
import subprocess
import tempfile
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / 'cmake/darling_guest_metadata.cmake'
CMAKE = os.environ.get('CMAKE', 'cmake')
ANCESTOR_DIRECTORIES = {
    'Library', 'System', 'System/Library', 'System/Library/LaunchDaemons', 'System/Volumes',
    'bin', 'private/var/db', 'private/var/db/timezone', 'sbin',
    'usr/bin', 'usr/libexec', 'usr/libexec/darling', 'usr/sbin', 'usr/share',
}
DAEMON_RESOURCE_PRODUCERS = (
    ('prefsd', 'darling-prefsd', 'org.darlinghq.prefsd.plist', 'core'),
    ('runningboardd', 'runningboardd', 'com.apple.runningboard.plist', 'cli_gui_common'),
    ('usernoted', 'usernoted', 'com.apple.usernoted.plist', 'cli_gui_common'),
    ('mediaremoted', 'mediaremoted', 'com.apple.mediaremoted.plist', 'cli_gui_common'),
)
CLI_TOOL_FILES = (
    ('diskutil', 'diskutil', 'usr/sbin/diskutil', 'script'),
    ('ditto', 'ditto', 'usr/bin/ditto', 'target'),
    ('unxip', 'unxip', 'usr/bin/unxip', 'script'),
    ('unxip', 'xip_extract_cpio', 'usr/libexec/xip_extract_cpio', 'target'),
    ('xtrace', 'xtrace', 'usr/bin/xtrace', 'script'),
)


def literal(value):
    value = str(value)
    equals = ''
    while (']' + equals + ']') in (value + (']' + equals)):
        equals += '='
    return '[' + equals + '[' + value + ']' + equals + ']'


def call(fields):
    return 'darling_declare_guest_metadata(' + ' '.join(
        key + ' ' + literal(value) for key, value in fields) + ')\n'


def record(path='private/example', kind='directory', uid='0', gid='0',
           mode='0755', component='core', target=None):
    fields = [('PATH', path), ('TYPE', kind), ('UID', uid), ('GID', gid),
              ('MODE', mode), ('COMPONENT', component)]
    if target is not None:
        fields.append(('TARGET', target))
    return fields


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON field: ' + key)
        result[key] = value
    return result


class GuestMetadataDeclarations(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='darling-guest-metadata-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.projects = 0
        self.installs = 0

    def configure(self, body, *, finalize=True, expect=True, error_prefix='Guest metadata declarations:', minimum='3.13'):
        self.projects += 1
        base = self.root / ('project-' + str(self.projects))
        source = base / 'source'
        source.mkdir(parents=True)
        build = base / 'build'
        prefix = base / 'prefix with spaces'
        header = ('cmake_minimum_required(VERSION ' + minimum + ')\n'
                  'project(guest_metadata_fixture NONE)\n'
                  'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME core)\n'
                  'include(' + literal(MODULE) + ')\n')
        (source / 'CMakeLists.txt').write_text(header + body + (
            'darling_install_guest_metadata_declarations()\n' if finalize else ''))
        # An explicit hosted comparison exercises the same producer variant
        # in every fixture using this helper. The flag is a CMake argument,
        # not an environment variable in sanitized child subprocesses.
        metadata_options = []
        if os.environ.get('DARLING_CI_TEST_METADATA_GROUPING') == '1':
            metadata_options.append('-DDARLING_CI_METADATA_SINGLE_PASS=ON')
        result = self.command(CMAKE, '-S', source, '-B', build,
                              '-DCMAKE_INSTALL_PREFIX=' + str(prefix),
                              *metadata_options)
        project = SimpleNamespace(source=source, build=build, prefix=prefix, result=result)
        if expect:
            self.assertEqual(result.returncode, 0, result.stdout)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn(error_prefix, result.stdout)
        return project

    def command(self, *arguments, env=None):
        environment = dict(os.environ) if env is None else dict(env)
        environment.pop('DESTDIR', None)
        if env is not None and 'DESTDIR' in env:
            environment['DESTDIR'] = env['DESTDIR']
        return subprocess.run([str(value) for value in arguments], cwd=self.root,
                              env=environment, text=True, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=25)

    def install(self, project, component=None, *, staged=True, strip=False):
        self.installs += 1
        environment = dict(os.environ)
        environment.pop('DESTDIR', None)
        destination = project.prefix
        if staged:
            stage = self.root / ('stage with spaces-' + str(self.installs))
            environment['DESTDIR'] = str(stage)
            destination = stage / project.prefix.relative_to('/')
        arguments = [CMAKE]
        if strip:
            arguments.append('-DCMAKE_INSTALL_DO_STRIP=1')
        if component is not None:
            arguments.append('-DCOMPONENT=' + component)
        arguments += ['-P', project.build / 'cmake_install.cmake']
        result = self.command(*arguments, env=environment)
        self.assertEqual(result.returncode, 0, result.stdout)
        if staged:
            self.assertFalse(project.prefix.exists(), 'DESTDIR installation wrote to the host prefix')
        return destination

    def build(self, project):
        result = self.command(CMAKE, '--build', project.build, '--parallel', '2')
        self.assertEqual(result.returncode, 0, result.stdout)

    def framework_prelude(self):
        # Keep the real framework install helper. Substitute only its Mach-O
        # compilation graph, so the fixture builds tiny native artifacts and
        # exercises actual CMake target/resource/link installs and catalogs.
        return ('enable_language(C)\n'
                'set(CMAKE_MODULE_PATH ' + literal(ROOT / 'cmake') + ')\n'
                'include(darling_framework)\n'
                'file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/fixture.c" "int fixture(void) { return 1; }\\n")\n'
                'function(add_darling_library target)\n'
                'add_library(${target} SHARED "${CMAKE_CURRENT_BINARY_DIR}/fixture.c")\n'
                'endfunction()\n'
                'function(add_circular target)\n'
                'add_darling_library(${target})\n'
                'endfunction()\n'
                'function(add_darling_object_library target)\n'
                'add_library(${target} OBJECT "${CMAKE_CURRENT_BINARY_DIR}/fixture.c")\n'
                'endfunction()\n'
                'function(make_fat)\nendfunction()\n'
                'function(add_swift_dylib_map)\nendfunction()\n'
                'function(darling_lipo target)\n'
                'file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/${target}" "stand-in universal artifact\\n")\n'
                'add_library(${target} SHARED IMPORTED)\n'
                'set_target_properties(${target} PROPERTIES IMPORTED_LOCATION "${CMAKE_CURRENT_BINARY_DIR}/${target}")\n'
                'endfunction()\n'
                'set(DARLING_ARCHS x86_64)\n')

    def assert_declared_objects(self, destination, component):
        entries = self.catalog(destination, component, installed=True)
        lower = destination / 'libexec/darling'
        for path, entry in entries.items():
            with self.subTest(path=path):
                observed = (lower / path).lstat()
                self.assertEqual((entry['uid'], entry['gid']), (0, 0))
                if entry['type'] == 'directory':
                    self.assertTrue(stat.S_ISDIR(observed.st_mode))
                    self.assertEqual(entry['mode'], '0755')
                elif entry['type'] == 'symlink':
                    self.assertTrue(stat.S_ISLNK(observed.st_mode))
                    self.assertEqual(entry['mode'], '0777')
                    self.assertEqual(os.readlink(lower / path), entry['target'])
                else:
                    self.assertTrue(stat.S_ISREG(observed.st_mode))
        return entries

    def program_prelude(self):
        return ('enable_language(C)\n'
                'file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/program.c" "int main(void) { return 0; }\\n")\n'
                'function(add_darling_executable target)\n'
                'add_executable(${target} "${CMAKE_CURRENT_BINARY_DIR}/program.c")\n'
                'endfunction()\n')

    def catalog(self, directory, component='core', *, installed=False):
        path = directory / ('share/darling/guest-metadata' if installed else 'guest-metadata') / (component + '.json')
        result = json.loads(path.read_text(), object_pairs_hook=unique_pairs)
        self.assertEqual(set(result), {'format', 'kind', 'component', 'coverage', 'runtime_admitted', 'entries'})
        self.assertEqual(result['format'], 1)
        self.assertEqual(result['kind'], 'darling-guest-metadata-declarations')
        self.assertEqual(result['component'], component)
        self.assertEqual(result['coverage'], 'partial')
        self.assertIs(result['runtime_admitted'], False)
        paths = [entry['path'] for entry in result['entries']]
        self.assertEqual(len(paths), len(set(paths)))
        for entry in result['entries']:
            expected = {'path', 'type', 'uid', 'gid', 'mode'}
            if entry['type'] == 'symlink':
                expected.add('target')
            self.assertEqual(set(entry), expected)
        return {entry['path']: entry for entry in result['entries']}

    def core_layout(self):
        source = (ROOT / 'CMakeLists.txt').read_text()
        start = source.index('install(DIRECTORY DESTINATION libexec/darling/private)\n')
        end = source.index('\nadd_subdirectory(src)', start)
        return ('include(' + literal(ROOT / 'cmake/InstallSymlink.cmake') + ')\n'
                'set(DARLING_ANDROID_HOST FALSE)\n' + source[start:end] + '\n')

    def test_actual_core_layout_installs_42_partial_declarations(self):
        body = self.core_layout() + 'darling_install_guest_metadata_declarations()\n'
        project = self.configure(body, finalize=False)
        destination = self.install(project, 'core')
        entries = self.catalog(destination, installed=True)
        original_paths = {
            'private', 'private/etc', 'private/var', 'Volumes', 'Volumes/SystemRoot', 'proc',
            'private/var/root', 'private/var/run', 'usr', 'usr/local', 'usr/local/share',
            'Library/Preferences', 'private/tmp', 'private/var/tmp', 'etc', 'var', 'tmp', 'dev',
            'private/etc/resolv.conf', 'private/etc/machine-id', 'private/etc/nsswitch.conf',
            'System/Volumes/Data', 'Volumes/DarlingEmulatedDrive', 'private/var/run/syslog',
            'private/etc/mtab', 'private/etc/localtime', 'usr/share/zoneinfo',
            'private/var/db/timezone/zoneinfo',
        }
        self.assertEqual(set(entries), original_paths | ANCESTOR_DIRECTORIES)
        self.assertEqual(len(entries), 42)
        self.assertEqual(sum(entry['type'] == 'directory' for entry in entries.values()), 28)
        self.assertEqual(sum(entry['type'] == 'symlink' for entry in entries.values()), 14)
        lower = destination / 'libexec/darling'
        for path, entry in entries.items():
            with self.subTest(path=path):
                observed = (lower / path).lstat()
                self.assertEqual((entry['uid'], entry['gid']), (0, 0))
                if entry['type'] == 'directory':
                    self.assertTrue(stat.S_ISDIR(observed.st_mode))
                    self.assertEqual((observed.st_uid, observed.st_gid), (os.getuid(), os.getgid()))
                    wanted = '1777' if path in ('private/tmp', 'private/var/tmp') else '0755'
                    self.assertEqual(entry['mode'], wanted)
                    self.assertEqual(stat.S_IMODE(observed.st_mode), int(wanted, 8))
                else:
                    self.assertTrue(stat.S_ISLNK(observed.st_mode))
                    self.assertEqual(entry['mode'], '0777')
                    self.assertEqual(os.readlink(lower / path), entry['target'])
        self.assertEqual(entries['var']['target'], 'private/var')
        self.assertIn('private/var/root', entries)
        self.assertIn('private/var/run', entries)
        self.assertNotIn('var/root', entries)
        self.assertNotIn('var/run', entries)
        for path in ANCESTOR_DIRECTORIES:
            self.assertEqual(entries[path], {'path': path, 'type': 'directory', 'uid': 0, 'gid': 0, 'mode': '0755'})
        self.assertNotIn('System/Library/Frameworks', entries)  # Other producers' undeclared parents remain partial.
        self.assertNotIn('usr/bin/sudo', entries)
        self.assertEqual(entries['dev']['target'], '/Volumes/SystemRoot/dev')
        self.assertFalse((self.install(project, 'core_native') / 'share/darling/guest-metadata').exists())

    def native_loader_install(self):
        source = (ROOT / 'src/startup/mldr/CMakeLists.txt').read_text()
        self.assertNotIn('mldr32', source)
        start = source.index('foreach(mldr_dir IN ITEMS')
        return source[start:source.index('\nconfigure_file(', start)]

    def ancestor_composition(self):
        # Use the real base/tools/loader install and declaration bodies. Only
        # compilation/linking is replaced by tiny native C executables; none is
        # a guest qualification artifact or executed by this control.
        native_loader = self.native_loader_install()
        return (self.core_layout() + self.program_prelude()
                + 'file(MAKE_DIRECTORY "${CMAKE_SOURCE_DIR}/cmake")\n'
                'configure_file(' + literal(ROOT / 'cmake/darling_sudo_provider.cmake')
                + ' "${CMAKE_SOURCE_DIR}/cmake/darling_sudo_provider.cmake" COPYONLY)\n'
                'function(target_link_libraries)\nendfunction()\n'
                'set(COMPONENT_cli TRUE)\nset(COMPONENT_gui TRUE)\n'
                'include(' + literal(ROOT / 'src/tools/CMakeLists.txt') + ')\n'
                'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME core_native)\n'
                'add_darling_executable(mldr)\n' + native_loader + '\n')

    def test_shared_ancestor_composition_preserves_component_selection(self):
        project = self.configure(self.ancestor_composition())
        self.build(project)
        expected = {'core': 42, 'cli': 9, 'gui': 1, 'core_native': 2}
        catalogs = {component: self.catalog(project.build, component) for component in expected}
        self.assertEqual({name: len(rows) for name, rows in catalogs.items()}, expected)
        seen = set()
        for component, entries in catalogs.items():
            self.assertFalse(seen & entries.keys(), 'a shared ancestor was declared by two components')
            seen.update(entries)
            self.assertEqual(ANCESTOR_DIRECTORIES & entries.keys(), ANCESTOR_DIRECTORIES if component == 'core' else set())
        for component in (None, 'core', 'cli', 'gui', 'core_native'):
            with self.subTest(component=component):
                destination = self.install(project, component)
                metadata = destination / 'share/darling/guest-metadata'
                selected = set(expected) if component is None else {component}
                self.assertEqual({path.stem for path in metadata.glob('*.json')}, selected)
                for name in selected:
                    self.assertEqual(self.catalog(destination, name, installed=True), catalogs[name])
                self.assertEqual((metadata / 'generation.manifest').exists(), component is None)
                self.assertFalse((metadata / 'payloads.manifest').exists())
                self.assertFalse((destination / 'image.json').exists())
                if component in ('cli', 'gui', 'core_native'):
                    self.assertFalse((metadata / 'core.json').exists())
                    for path in ('usr/bin',) if component != 'core_native' else ('bin', 'usr/libexec/darling'):
                        self.assertTrue((destination / 'libexec/darling' / path).is_dir())

    def test_shared_ancestor_uniqueness_and_guest_alias_traversal_refuse(self):
        for fields in (record('usr/bin', component='cli'),
                       record('usr/bin', uid='7', mode='0700', component='gui'),
                       record('usr/bin', kind='symlink', component='core_native', target='elsewhere')):
            with self.subTest(fields=fields):
                project = self.configure(self.core_layout() + call(fields), expect=False)
                self.assertIn('duplicate physical PATH usr/bin', ' '.join(project.result.stdout.split()))
        for path in ('var/db', 'System/Volumes/Data/usr/bin'):
            with self.subTest(path=path):
                project = self.configure(self.core_layout() + call(record(path)), expect=False)
                self.assertIn('non-directory ancestor', ' '.join(project.result.stdout.split()))

    def complete_ancestor_fixture(self, components):
        return ('include(' + literal(ROOT / 'cmake/darling_complete_image.cmake') + ')\n'
                + self.ancestor_composition() + 'darling_install_guest_metadata_declarations()\n'
                'darling_generate_guest_image_declarations(ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755 '
                + ' '.join('COMPONENT ' + component for component in components) + ')\n'
                'darling_install_guest_metadata_payloads()\n')

    def test_complete_ancestor_fixture_finishes_without_promoting_unknown_paths(self):
        self.assertNotEqual(os.geteuid(), 0, 'this control requires an ordinary installer, not native root')
        project = self.configure(self.complete_ancestor_fixture(('core', 'cli', 'gui', 'core_native')),
                                 finalize=False, minimum='3.14')
        self.build(project)
        destination = self.install(project)
        module_spec = importlib.util.spec_from_file_location('actual_ancestor_envelope', ROOT / 'tools/install/complete-image-envelope.py')
        envelope = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(envelope)

        def staged(name):
            stage = self.root / name
            stage.mkdir(mode=0o700)
            copied = {}
            def independent_copy(source, target):
                observed = os.stat(source, follow_symlinks=False)
                identity = observed.st_dev, observed.st_ino
                if identity in copied:
                    os.link(copied[identity], target)
                    return target
                result = shutil.copy2(source, target, follow_symlinks=False)
                copied[identity] = target
                return result
            shutil.copytree(destination / 'libexec/darling', stage / 'tree', symlinks=True, copy_function=independent_copy)
            shutil.copytree(destination / 'share/darling/guest-metadata', stage / 'metadata', symlinks=True)
            for path in (stage / 'tree', stage / 'metadata'):
                path.chmod(0o700)
            return stage

        declarations = project.build / 'guest-image/declarations.json'
        plan = json.loads(declarations.read_bytes())
        self.assertEqual(plan['components'], ['cli', 'core', 'core_native', 'gui'])
        self.assertEqual(plan['regular_aliases'], [])
        self.assertFalse(plan['installation_complete'])
        positive = staged('complete-ancestor-fixture')
        receipt = envelope.complete(positive, declarations, 'c' * 32)
        self.assertTrue(receipt['completed'])
        self.assertEqual((receipt['entry_count'], receipt['declared_regular_files']), (54, 12))
        self.assertFalse(receipt['native_root_protection_observed'])
        for flag in envelope.contract.FALSE_QUALIFICATIONS:
            self.assertIs(receipt[flag], False)
        core = json.loads((positive / 'metadata/core.json').read_bytes())
        self.assertEqual(core['coverage'], 'partial')
        self.assertFalse(core['runtime_admitted'])
        for entry in core['entries']:
            if entry['path'] in ANCESTOR_DIRECTORIES:
                observed = (positive / 'tree' / entry['path']).stat()
                self.assertEqual(observed.st_uid, os.geteuid())
                self.assertEqual(entry['uid'], 0)
                self.assertNotEqual(observed.st_uid, entry['uid'])
        unknown = staged('unknown-path-fixture')
        (unknown / 'tree/unknown-payload').write_bytes(b'not declared by the selected producers')
        with self.assertRaisesRegex(envelope.EnvelopeError, 'exactly covered'):
            envelope.complete(unknown, declarations, 'd' * 32)
        self.assertFalse((unknown / 'image.json').exists())

    def test_complete_child_component_selection_requires_explicit_core_ancestors(self):
        for component in ('cli', 'gui', 'core_native'):
            with self.subTest(component=component):
                project = self.configure(self.complete_ancestor_fixture((component,)), finalize=False,
                                         expect=False, error_prefix='Complete image declarations:', minimum='3.14')
                self.assertIn('explicit selected directory ancestor', ' '.join(project.result.stdout.split()))

    def test_explicit_values_are_independent_of_native_ownership_and_modes(self):
        body = ('file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/payload" "ordinary data")\n'
                'install(FILES "${CMAKE_CURRENT_BINARY_DIR}/payload" DESTINATION libexec/darling/share COMPONENT core)\n'
                + call(record('share/payload', 'file', '12345', '23456', '0701')))
        project = self.configure(body)
        destination = self.install(project, 'core')
        entry = self.catalog(destination, installed=True)['share/payload']
        self.assertEqual((entry['uid'], entry['gid'], entry['mode']), (12345, 23456, '0701'))
        native = (destination / 'libexec/darling/share/payload').stat()
        self.assertEqual((native.st_uid, native.st_gid), (os.getuid(), os.getgid()))
        self.assertEqual(stat.S_IMODE(native.st_mode), 0o644)
        self.assertNotEqual(entry['mode'], format(stat.S_IMODE(native.st_mode), '04o'))

    def test_framework_helper_installs_declared_binary_resources_and_aliases(self):
        body = (self.framework_prelude()
                + 'file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/resource with spaces" "resource data\\n")\n'
                'add_framework(Example CURRENT_VERSION FAT VERSION A IOSSUPPORT_ALIAS\n'
                'RESOURCES Info.plist "${CMAKE_CURRENT_BINARY_DIR}/resource with spaces"\n'
                'nested/data.txt "${CMAKE_CURRENT_BINARY_DIR}/resource with spaces")\n')
        project = self.configure(body)
        self.build(project)
        destination = self.install(project, 'core')
        entries = self.assert_declared_objects(destination, 'core')
        root = 'System/Library/Frameworks/Example.framework'
        self.assertEqual(len(entries), 12)
        self.assertEqual(entries[root + '/Versions/A/Example']['mode'], '0755')
        self.assertEqual(entries[root + '/Versions/A/Resources/Info.plist']['mode'], '0644')
        self.assertEqual(entries[root + '/Versions/A/Resources/nested/data.txt']['mode'], '0644')
        self.assertEqual(entries[root + '/Versions/Current']['target'], 'A')
        self.assertEqual(entries[root + '/Resources']['target'], 'Versions/Current/Resources')
        alias = 'System/iOSSupport/System/Library/Frameworks/Example.framework'
        self.assertEqual(entries[alias]['target'], '../../../../Library/Frameworks/Example.framework')
        self.assertNotIn('System/Library/Frameworks', entries)
        nested = root + '/Versions/A/Resources/nested'
        self.assertEqual(entries[nested], {'path': nested, 'type': 'directory', 'uid': 0, 'gid': 0, 'mode': '0755'})
        self.assertEqual((destination / 'libexec/darling' / root / 'Resources/Info.plist').read_text(), 'resource data\n')
        self.assertFalse((self.install(project, 'gui') / 'share/darling/guest-metadata').exists())

    def test_framework_components_versions_custom_root_and_excluded_payloads(self):
        body = (self.framework_prelude()
                + 'add_framework(Versioned VERSION A)\n'
                'add_framework(Versioned CURRENT_VERSION VERSION B)\n'
                'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME gui)\n'
                'add_framework(Mobile CURRENT_VERSION VERSION A PRIVATE IOSSUPPORT)\n'
                'add_framework(Custom CURRENT_VERSION VERSION C PARENT_DIR /Library/Developer/PrivateFrameworks)\n'
                'add_framework(Excluded CURRENT_VERSION VERSION A NO_INSTALL IOSSUPPORT_ALIAS)\n')
        project = self.configure(body)
        self.build(project)
        destination = self.install(project)
        core = self.assert_declared_objects(destination, 'core')
        gui = self.assert_declared_objects(destination, 'gui')
        self.assertEqual(len(core), 8)
        self.assertEqual(len(gui), 12)
        self.assertIn('System/Library/Frameworks/Versioned.framework/Versions/A/Versioned', core)
        self.assertIn('System/Library/Frameworks/Versioned.framework/Versions/B/Versioned', core)
        self.assertIn('System/iOSSupport/System/Library/PrivateFrameworks/Mobile.framework/Versions/A/Mobile', gui)
        self.assertIn('Library/Developer/PrivateFrameworks/Custom.framework/Versions/C/Custom', gui)
        self.assertFalse(any('Excluded.framework' in path for path in core | gui))
        self.assertFalse((destination / 'libexec/darling/System/Library/Frameworks/Excluded.framework').exists())
        # An explicit component install includes CMake's excluded targets, but
        # those targets remain intentionally outside the partial catalog.
        selected = self.install(project, 'gui')
        self.assertTrue((selected / 'libexec/darling/System/Library/Frameworks/Excluded.framework/Excluded').is_file())
        self.assertFalse((selected / 'share/darling/guest-metadata/core.json').exists())
        self.assertEqual(self.catalog(selected, 'gui', installed=True), gui)

    def test_nested_framework_declares_physical_version_and_parent_component_is_separate(self):
        body = (self.framework_prelude()
                + 'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME gui)\n'
                'add_framework(Child CURRENT_VERSION VERSION A PARENT Container PARENT_VERSION C PARENT_COMPONENT core)\n'
                'add_framework(Sibling CURRENT_VERSION VERSION A PARENT Container PARENT_VERSION C PARENT_COMPONENT core)\n')
        project = self.configure(body)
        self.build(project)
        destination = self.install(project)
        entries = self.assert_declared_objects(destination, 'gui')
        root = 'System/Library/Frameworks/Container.framework'
        self.assertEqual(len(entries), 12)
        self.assertIn(root + '/Versions/C/Frameworks/Child.framework/Versions/A/Child', entries)
        self.assertIn(root + '/Versions/C/Frameworks/Sibling.framework/Versions/A/Sibling', entries)
        self.assertNotIn(root + '/Frameworks', entries)
        core_only = self.install(project, 'core')
        self.assertTrue((core_only / 'libexec/darling' / root / 'Frameworks').is_symlink())
        self.assertFalse((core_only / 'share/darling/guest-metadata').exists())

    def test_separated_framework_uses_explicit_guest_mode_independent_of_native_file_mode(self):
        body = (self.framework_prelude()
                + 'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME cli_gui_common)\n'
                'file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/Info.plist" "plist\\n")\n'
                'add_separated_framework(Split CURRENT_VERSION VERSION A PRIVATE\n'
                'RESOURCES Info.plist "${CMAKE_CURRENT_BINARY_DIR}/Info.plist")\n')
        project = self.configure(body)
        self.build(project)
        destination = self.install(project, 'cli_gui_common')
        binary = 'System/Library/PrivateFrameworks/Split.framework/Versions/A/Split'
        installed = destination / 'libexec/darling' / binary
        # The native install now explicitly preserves loader access. Verify it,
        # then perturb only the fixture to exercise independent guest metadata.
        self.assertEqual(stat.S_IMODE(installed.stat().st_mode), 0o755)
        installed.chmod(0o644)
        entries = self.assert_declared_objects(destination, 'cli_gui_common')
        self.assertEqual(len(entries), 9)
        self.assertEqual(entries[binary]['mode'], '0755')
        self.assertEqual(stat.S_IMODE(installed.stat().st_mode), 0o644)
        self.assertEqual(installed.read_text(), 'stand-in universal artifact\n')

    def test_separated_noncurrent_install_block_declares_actual_versioned_basename(self):
        source = (ROOT / 'cmake/darling_framework.cmake').read_text()
        start = source.index('function(add_separated_framework name)')
        layout = source[start:source.index('\n\tset(DYLIB_INSTALL_NAME ', start)]
        start = source.index('\n\tinstall(FILES ${CMAKE_CURRENT_BINARY_DIR}/${my_name}', start)
        install = source[start:]
        # Execute actual argument/layout and install blocks. The pre-existing
        # non-current compilation graph tries to alias an already-created slice
        # target; this control intentionally substitutes that graph, and does
        # not claim the complete non-current build works.
        body = (self.framework_prelude() + layout
                + '\nfile(WRITE "${CMAKE_CURRENT_BINARY_DIR}/${my_name}" "older-version artifact\\n")\n'
                + install + '\nadd_separated_framework(Older VERSION B PRIVATE IOSSUPPORT)\n')
        project = self.configure(body)
        destination = self.install(project, 'core')
        entries = self.assert_declared_objects(destination, 'core')
        root = 'System/iOSSupport/System/Library/PrivateFrameworks/Older.framework'
        self.assertEqual(set(entries), {root + '/Versions/B', root + '/Versions/B/Older_B'})
        self.assertEqual(entries[root + '/Versions/B/Older_B']['mode'], '0755')
        self.assertFalse((destination / 'libexec/darling' / root / 'Versions/B/Older').exists())
        self.assertFalse((destination / 'libexec/darling' / root / 'Versions/Current').exists())

    def test_framework_source_symlink_resources_remain_outside_partial_catalog(self):
        # Keep the historical method name for the retained cohort. The helper
        # now authors each source link's exact text instead of omitting it.
        body = (self.framework_prelude()
                + 'file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/regular-resource" "resource\\n")\n'
                'execute_process(COMMAND "${CMAKE_COMMAND}" -E create_symlink "../literal-target"\n'
                '"${CMAKE_CURRENT_SOURCE_DIR}/source-link" RESULT_VARIABLE link_status)\n'
                'if(NOT link_status EQUAL 0)\nmessage(FATAL_ERROR "fixture symlink creation failed")\nendif()\n'
                'add_framework(Linked CURRENT_VERSION VERSION A RESOURCES\n'
                'regular.txt "${CMAKE_CURRENT_BINARY_DIR}/regular-resource" link.txt source-link)\n'
                'add_separated_framework(SplitLinked CURRENT_VERSION VERSION A RESOURCES\n'
                'link.txt "${CMAKE_CURRENT_SOURCE_DIR}/source-link")\n')
        project = self.configure(body)
        self.build(project)
        destination = self.install(project, 'core')
        entries = self.assert_declared_objects(destination, 'core')
        for framework in ('Linked', 'SplitLinked'):
            path = 'System/Library/Frameworks/' + framework + '.framework/Versions/A/Resources/link.txt'
            self.assertEqual(entries[path], {'path': path, 'type': 'symlink', 'uid': 0, 'gid': 0,
                                             'mode': '0777', 'target': '../literal-target'})
            self.assertTrue((destination / 'libexec/darling' / path).is_symlink())
            self.assertEqual(os.readlink(destination / 'libexec/darling' / path), '../literal-target')
        self.assertEqual(entries['System/Library/Frameworks/Linked.framework/Versions/A/Resources/regular.txt']['mode'], '0644')

    def test_framework_component_without_explicit_cmake_default_matches_native_unspecified(self):
        body = (self.framework_prelude()
                + 'unset(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME)\n'
                'add_framework(UnspecifiedFramework CURRENT_VERSION VERSION A)\n')
        project = self.configure(body)
        self.build(project)
        destination = self.install(project, 'Unspecified')
        self.assertEqual(len(self.assert_declared_objects(destination, 'Unspecified')), 6)

    def test_framework_conflicting_destination_and_invalid_resource_path_are_rejected(self):
        for suffix in (
                'add_framework(Repeated CURRENT_VERSION VERSION A TARGET_NAME One)\n'
                'add_framework(Repeated CURRENT_VERSION VERSION A TARGET_NAME Two)\n',
                'file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/resource" "data")\n'
                'add_framework(Escape CURRENT_VERSION VERSION A RESOURCES ../outside "${CMAKE_CURRENT_BINARY_DIR}/resource")\n'):
            with self.subTest(suffix=suffix):
                self.configure(self.framework_prelude() + suffix, expect=False)

    def test_actual_cli_gui_program_install_rules_preserve_components_and_shim_mode(self):
        body = (self.program_prelude()
                + 'file(MAKE_DIRECTORY "${CMAKE_SOURCE_DIR}/cmake")\n'
                'configure_file(' + literal(ROOT / 'cmake/darling_sudo_provider.cmake')
                + ' "${CMAKE_SOURCE_DIR}/cmake/darling_sudo_provider.cmake" COPYONLY)\n'
                'function(target_link_libraries)\nendfunction()\n'
                'set(COMPONENT_cli TRUE)\nset(COMPONENT_gui TRUE)\n'
                'include(' + literal(ROOT / 'src/tools/CMakeLists.txt') + ')\n')
        project = self.configure(body)
        self.build(project)
        destination = self.install(project)
        cli = self.assert_declared_objects(destination, 'cli')
        gui = self.assert_declared_objects(destination, 'gui')
        expected_cli = {'usr/bin/' + name for name in ('sudo', 'sw_vers', 'codesign', 'dsmemberutil', 'darpath', 'derq')}
        expected_cli |= {'usr/sbin/' + name for name in ('softwareupdate', 'spctl', 'system_profiler')}
        self.assertEqual(set(cli), expected_cli)
        self.assertEqual(set(gui), {'usr/bin/open'})
        for path, entry in (cli | gui).items():
            self.assertEqual(entry['mode'], '0755')
            self.assertEqual(stat.S_IMODE((destination / 'libexec/darling' / path).stat().st_mode), 0o755)
        gui_only = self.install(project, 'gui')
        self.assertTrue((gui_only / 'libexec/darling/usr/bin/open').is_file())
        self.assertFalse((gui_only / 'libexec/darling/usr/bin/sudo').exists())
        self.assertFalse((gui_only / 'share/darling/guest-metadata/cli.json').exists())

    def test_actual_core_program_install_blocks_and_shellspawn_resource(self):
        body = (self.program_prelude()
                + 'foreach(program IN ITEMS launchd launchctl launchproxy shellspawn vchroot)\n'
                'add_darling_executable(${program})\nendforeach()\n'
                'configure_file(' + literal(ROOT / 'src/shellspawn/org.darlinghq.shellspawn.plist')
                + ' "${CMAKE_CURRENT_SOURCE_DIR}/org.darlinghq.shellspawn.plist" COPYONLY)\n')
        for source, start in (
                ('src/launchd/src/CMakeLists.txt', 'install(TARGETS launchd'),
                ('src/launchd/support/CMakeLists.txt', 'install(TARGETS launchctl'),
                ('src/shellspawn/CMakeLists.txt', 'install(TARGETS shellspawn'),
                ('src/vchroot/CMakeLists.txt', 'install(TARGETS vchroot')):
            text = (ROOT / source).read_text()
            body += text[text.index(start):] + '\n'
        project = self.configure(body)
        self.build(project)
        destination = self.install(project, 'core')
        entries = self.assert_declared_objects(destination, 'core')
        resource = 'System/Library/LaunchDaemons/org.darlinghq.shellspawn.plist'
        self.assertEqual(set(entries), {'sbin/launchd', 'bin/launchctl', 'usr/libexec/launchproxy',
                                        'usr/libexec/shellspawn', 'usr/libexec/darling/vchroot', resource})
        for path, entry in entries.items():
            self.assertEqual(entry['mode'], '0644' if path == resource else '0755')
        self.assertEqual((destination / 'libexec/darling' / resource).read_bytes(),
                         (ROOT / 'src/shellspawn/org.darlinghq.shellspawn.plist').read_bytes())
        self.assertFalse((self.install(project, 'core_native') / 'share/darling/guest-metadata').exists())

    def test_actual_native_loader_install_blocks_keep_native_component_without_obsolete_32bit_output(self):
        native_loader = self.native_loader_install()
        for enabled in (False, True):
            with self.subTest(enabled=enabled):
                body = (self.program_prelude()
                        + 'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME core_native)\n'
                        'set(BUILD_TARGET_32BIT ' + ('TRUE' if enabled else 'FALSE') + ')\n'
                        'add_darling_executable(mldr)\n' + native_loader + '\n')
                project = self.configure(body)
                self.build(project)
                destination = self.install(project, 'core_native')
                entries = self.assert_declared_objects(destination, 'core_native')
                expected = {'bin/mldr', 'usr/libexec/darling/mldr'}
                self.assertEqual(set(entries), expected)
                stripped = self.install(project, 'core_native', strip=True)
                for prefix in (destination, stripped):
                    runtime = prefix / 'libexec/darling'
                    self.assertEqual((runtime / 'bin/mldr').read_bytes(),
                                     (runtime / 'usr/libexec/darling/mldr').read_bytes())
                for path in ('bin/mldr32', 'usr/libexec/darling/mldr32'):
                    self.assertFalse((destination / 'libexec/darling' / path).exists())
                for path, entry in entries.items():
                    self.assertEqual(entry['mode'], '0755')
                    self.assertEqual(stat.S_IMODE((destination / 'libexec/darling' / path).stat().st_mode), 0o755)
                self.assertFalse((self.install(project, 'core') / 'share/darling/guest-metadata').exists())

    def direct_install_composition(self, *, plistbuddy=True, eventmonitor=True):
        # Keep the selected producers' actual installation/declaration blocks.
        # Only their executable build graph is replaced with native stand-ins;
        # the actual manual pages, launch plist and host binfmt template are used.
        body = (self.core_layout() + self.program_prelude()
                + 'file(MAKE_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/binfmt" "${CMAKE_CURRENT_SOURCE_DIR}/man")\n')
        for source, target in (
                ('src/startup/binfmt/darling-host.conf.in', 'binfmt/darling-host.conf.in'),
                ('src/launchd/man/launchctl.1', 'man/launchctl.1'),
                ('src/launchd/man/launchd.8', 'man/launchd.8'),
                ('src/PlistBuddy/PlistBuddy.8', 'PlistBuddy.8'),
                ('src/eventmonitor/org.darlinghq.eventmonitor.plist', 'org.darlinghq.eventmonitor.plist')):
            body += ('configure_file(' + literal(ROOT / source) + ' "${CMAKE_CURRENT_SOURCE_DIR}/'
                     + target + '" COPYONLY)\n')
        startup = (ROOT / 'src/startup/CMakeLists.txt').read_text()
        start = startup.index('install(TARGETS darling-binfmt DESTINATION')
        end = startup.index('\n# The same helper compiled', start)
        host_start = startup.index('install(TARGETS darpath_host DESTINATION')
        host_install = startup[host_start:startup.index('\n', host_start)]
        body += ('set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME core_native)\n'
                 'add_darling_executable(darling-binfmt)\n'
                 'add_darling_executable(darpath_host)\n'
                 'set_target_properties(darpath_host PROPERTIES OUTPUT_NAME darpath)\n'
                 + startup[start:end] + '\n' + host_install + '\n')
        for enabled, source, component, target, start in (
                (True, 'src/launchd/CMakeLists.txt', 'core', None, 'install(FILES man/launchctl.1'),
                (plistbuddy, 'src/PlistBuddy/CMakeLists.txt', 'cli', 'PlistBuddy', 'install(TARGETS PlistBuddy'),
                (eventmonitor, 'src/eventmonitor/CMakeLists.txt', 'cli_gui_common', 'eventmonitor', 'install(TARGETS eventmonitor')):
            if not enabled:
                continue
            body += 'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME ' + component + ')\n'
            if target:
                body += 'add_darling_executable(' + target + ')\n'
            text = (ROOT / source).read_text()
            body += text[text.index(start):] + '\n'
        return body

    def direct_install_entries(self):
        # These explicit expected records are the authored project policy, not
        # a scan or classification of the fixture's installed native objects.
        return {
            'core': {
                'usr/share/doc': ('directory', '0755'),
                'usr/share/man': ('directory', '0755'),
                'usr/share/man/man1': ('directory', '0755'),
                'usr/share/man/man3': ('directory', '0755'),
                'usr/share/man/man5': ('directory', '0755'),
                'usr/share/man/man6': ('directory', '0755'),
                'usr/share/man/man7': ('directory', '0755'),
                'usr/share/man/man8': ('directory', '0755'),
                'Library/LaunchDaemons': ('directory', '0755'),
                'Library/LaunchAgents': ('directory', '0755'),
                'usr/share/man/man1/launchctl.1': ('file', '0644'),
                'usr/share/man/man8/launchd.8': ('file', '0644'),
            },
            'core_native': {'bin/darling-binfmt': ('file', '0755')},
            'cli': {
                'usr/libexec/PlistBuddy': ('file', '0755'),
                'usr/share/man/man8/PlistBuddy.8': ('file', '0644'),
            },
            'cli_gui_common': {
                'usr/libexec/eventmonitor': ('file', '0755'),
                'System/Library/LaunchDaemons/org.darlinghq.eventmonitor.plist': ('file', '0644'),
            },
        }

    def test_direct_producer_install_rules_preserve_payloads_components_and_host_boundary(self):
        self.assertNotEqual(os.geteuid(), 0, 'this control requires an ordinary native installer')
        project = self.configure(self.direct_install_composition())
        self.build(project)
        # The actual FILES rules choose installation permissions. Source modes
        # and native ownership are not inputs to intended guest metadata.
        for resource in ('man/launchctl.1', 'man/launchd.8', 'PlistBuddy.8', 'org.darlinghq.eventmonitor.plist'):
            (project.source / resource).chmod(0o600)
        expected = self.direct_install_entries()
        self.assertEqual({path.stem for path in (project.build / 'guest-metadata').glob('*.json')}, set(expected))
        catalogs = {component: self.catalog(project.build, component) for component in expected}
        self.assertEqual({name: len(rows) for name, rows in catalogs.items()},
                         {'core': 54, 'core_native': 1, 'cli': 2, 'cli_gui_common': 2})
        all_paths = set()
        for component, entries in catalogs.items():
            self.assertFalse(all_paths & entries.keys())
            all_paths.update(entries)
            for path, (kind, mode) in expected[component].items():
                self.assertEqual(entries[path], {'path': path, 'type': kind, 'uid': 0, 'gid': 0, 'mode': mode})
            if component != 'core':
                self.assertEqual(set(entries), set(expected[component]))
        self.assertEqual(len(all_paths), 59)
        for component in (None, 'core', 'core_native', 'cli', 'cli_gui_common'):
            with self.subTest(component=component):
                destination = self.install(project, component)
                lower = destination / 'libexec/darling'
                metadata = destination / 'share/darling/guest-metadata'
                selected = set(expected) if component is None else {component}
                self.assertEqual({path.stem for path in metadata.glob('*.json')}, selected)
                for name in selected:
                    self.assertEqual(self.catalog(destination, name, installed=True), catalogs[name])
                    for path, (kind, mode) in expected[name].items():
                        observed = (lower / path).lstat()
                        self.assertEqual(stat.S_IMODE(observed.st_mode), int(mode, 8))
                        self.assertEqual((observed.st_uid, observed.st_gid), (os.getuid(), os.getgid()))
                        self.assertNotEqual(observed.st_uid, catalogs[name][path]['uid'])
                        self.assertTrue(stat.S_ISDIR(observed.st_mode) if kind == 'directory' else stat.S_ISREG(observed.st_mode))
                for name in set(expected) - selected:
                    for path, (kind, _) in expected[name].items():
                        if kind == 'file':
                            self.assertFalse((lower / path).exists())
                self.assertEqual((metadata / 'generation.manifest').exists(), component is None)
                self.assertFalse((metadata / 'payloads.manifest').exists())
                self.assertFalse((destination / 'image.json').exists())
                if 'core_native' in selected:
                    self.assertTrue((destination / 'bin/darpath').is_file())
                    self.assertTrue((destination / 'share/darling/binfmt/darling.conf').is_file())
                self.assertNotIn('bin/darpath', all_paths)
                self.assertNotIn('share/darling/binfmt/darling.conf', all_paths)
                for source, target, owner in (
                        ('src/launchd/man/launchctl.1', 'usr/share/man/man1/launchctl.1', 'core'),
                        ('src/launchd/man/launchd.8', 'usr/share/man/man8/launchd.8', 'core'),
                        ('src/PlistBuddy/PlistBuddy.8', 'usr/share/man/man8/PlistBuddy.8', 'cli'),
                        ('src/eventmonitor/org.darlinghq.eventmonitor.plist', 'System/Library/LaunchDaemons/org.darlinghq.eventmonitor.plist', 'cli_gui_common')):
                    if owner in selected:
                        self.assertEqual((lower / target).read_bytes(), (ROOT / source).read_bytes())

    def test_optional_direct_producers_leave_no_unselected_declarations(self):
        for plistbuddy, eventmonitor in ((False, False), (True, False), (False, True)):
            with self.subTest(plistbuddy=plistbuddy, eventmonitor=eventmonitor):
                project = self.configure(self.direct_install_composition(plistbuddy=plistbuddy, eventmonitor=eventmonitor))
                self.build(project)
                destination = self.install(project)
                expected = {'core', 'core_native'} | ({'cli'} if plistbuddy else set()) | ({'cli_gui_common'} if eventmonitor else set())
                metadata = destination / 'share/darling/guest-metadata'
                self.assertEqual({path.stem for path in metadata.glob('*.json')}, expected)
                self.assertEqual(len(self.catalog(destination, 'core', installed=True)), 54)
                self.assertEqual((destination / 'libexec/darling/usr/libexec/PlistBuddy').exists(), plistbuddy)
                self.assertEqual((destination / 'libexec/darling/usr/libexec/eventmonitor').exists(), eventmonitor)

    def test_direct_producer_shared_directories_refuse_duplicate_authoring(self):
        for path, component in (('usr/share/man/man8', 'cli'), ('Library/LaunchAgents', 'cli_gui_common')):
            with self.subTest(path=path, component=component):
                project = self.configure(self.direct_install_composition() + call(record(path, component=component)), expect=False)
                self.assertIn('duplicate physical PATH ' + path, ' '.join(project.result.stdout.split()))

    def complete_direct_install_fixture(self, components):
        return ('include(' + literal(ROOT / 'cmake/darling_complete_image.cmake') + ')\n'
                + self.direct_install_composition() + 'darling_install_guest_metadata_declarations()\n'
                'darling_generate_guest_image_declarations(ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755 '
                + ' '.join('COMPONENT ' + component for component in components) + ')\n'
                'darling_install_guest_metadata_payloads()\n')

    def test_direct_producer_complete_fixture_requires_exact_declared_namespace(self):
        project = self.configure(self.complete_direct_install_fixture(('core', 'core_native', 'cli', 'cli_gui_common')),
                                 finalize=False, minimum='3.14')
        self.build(project)
        destination = self.install(project)
        module_spec = importlib.util.spec_from_file_location('direct_install_envelope', ROOT / 'tools/install/complete-image-envelope.py')
        envelope = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(envelope)

        def staged(name):
            stage = self.root / name
            stage.mkdir(mode=0o700)
            copied = {}
            def independent_copy(source, target):
                observed = os.stat(source, follow_symlinks=False)
                identity = observed.st_dev, observed.st_ino
                if identity in copied:
                    os.link(copied[identity], target)
                    return target
                result = shutil.copy2(source, target, follow_symlinks=False)
                copied[identity] = target
                return result
            shutil.copytree(destination / 'libexec/darling', stage / 'tree', symlinks=True, copy_function=independent_copy)
            shutil.copytree(destination / 'share/darling/guest-metadata', stage / 'metadata', symlinks=True)
            for path in (stage / 'tree', stage / 'metadata'):
                path.chmod(0o700)
            return stage

        declarations = project.build / 'guest-image/declarations.json'
        plan = json.loads(declarations.read_bytes())
        self.assertEqual(plan['components'], ['cli', 'cli_gui_common', 'core', 'core_native'])
        self.assertEqual(plan['regular_aliases'], [])
        positive = staged('complete-direct-producers')
        receipt = envelope.complete(positive, declarations, 'e' * 32)
        self.assertTrue(receipt['completed'])
        self.assertEqual((receipt['entry_count'], receipt['declared_regular_files']), (59, 7))
        self.assertFalse(receipt['native_root_protection_observed'])
        for flag in envelope.contract.FALSE_QUALIFICATIONS:
            self.assertIs(receipt[flag], False)
        unknown = staged('unknown-direct-producer-output')
        (unknown / 'tree/usr/libexec/undeclared-helper').write_bytes(b'unlisted helper')
        with self.assertRaisesRegex(envelope.EnvelopeError, 'exactly covered'):
            envelope.complete(unknown, declarations, 'f' * 32)
        self.assertFalse((unknown / 'image.json').exists())

    def test_direct_producer_complete_child_selection_requires_core_directories(self):
        for component in ('cli', 'cli_gui_common', 'core_native'):
            with self.subTest(component=component):
                project = self.configure(self.complete_direct_install_fixture((component,)), finalize=False,
                                         expect=False, error_prefix='Complete image declarations:', minimum='3.14')
                self.assertIn('explicit selected directory ancestor', ' '.join(project.result.stdout.split()))

    def daemon_install_composition(self, *, common=True):
        # Use the actual install/declaration tails and actual launch resources.
        # Only the Mach-O build graph becomes tiny native executables; no daemon
        # is executed. The common=False control models an unselected CLI/GUI family.
        body = self.core_layout() + self.program_prelude()
        for directory, target, resource, component in DAEMON_RESOURCE_PRODUCERS:
            if component == 'cli_gui_common' and not common:
                continue
            body += ('set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME ' + component + ')\n'
                     'add_darling_executable(' + target + ')\n'
                     'configure_file(' + literal(ROOT / 'src' / directory / resource)
                     + ' "${CMAKE_CURRENT_SOURCE_DIR}/' + resource + '" COPYONLY)\n')
            source = (ROOT / 'src' / directory / 'CMakeLists.txt').read_text()
            body += source[source.index('install(TARGETS ' + target + ' DESTINATION'):] + '\n'
        return body

    def daemon_install_entries(self):
        # Explicit project policy, never inferred from installed native files.
        return {
            'core': {
                'usr/libexec/darling-prefsd': '0755',
                'System/Library/LaunchDaemons/org.darlinghq.prefsd.plist': '0644',
            },
            'cli_gui_common': {
                'usr/libexec/runningboardd': '0755',
                'System/Library/LaunchDaemons/com.apple.runningboard.plist': '0644',
                'usr/libexec/usernoted': '0755',
                'System/Library/LaunchDaemons/com.apple.usernoted.plist': '0644',
                'usr/libexec/mediaremoted': '0755',
                'System/Library/LaunchDaemons/com.apple.mediaremoted.plist': '0644',
            },
        }

    def test_daemon_resource_install_rules_preserve_components_bytes_and_modes(self):
        self.assertNotEqual(os.geteuid(), 0, 'this control requires an ordinary native installer')
        project = self.configure(self.daemon_install_composition())
        self.build(project)
        for _, target, resource, _ in DAEMON_RESOURCE_PRODUCERS:
            (project.build / target).chmod(0o600)
            (project.source / resource).chmod(0o600)
        expected = self.daemon_install_entries()
        self.assertEqual({path.stem for path in (project.build / 'guest-metadata').glob('*.json')}, set(expected))
        catalogs = {component: self.catalog(project.build, component) for component in expected}
        self.assertEqual({component: len(entries) for component, entries in catalogs.items()},
                         {'core': 44, 'cli_gui_common': 6})
        self.assertFalse(catalogs['core'].keys() & catalogs['cli_gui_common'].keys())
        self.assertEqual(set(catalogs['cli_gui_common']), set(expected['cli_gui_common']))
        self.assertTrue(ANCESTOR_DIRECTORIES <= catalogs['core'].keys())
        for component, entries in expected.items():
            for path, mode in entries.items():
                self.assertEqual(catalogs[component][path],
                                 {'path': path, 'type': 'file', 'uid': 0, 'gid': 0, 'mode': mode})
        for component in (None, 'core', 'cli_gui_common', 'cli', 'core_native'):
            with self.subTest(component=component):
                destination = self.install(project, component)
                lower = destination / 'libexec/darling'
                metadata = destination / 'share/darling/guest-metadata'
                selected = set(expected) if component is None else set(expected) & {component}
                self.assertEqual({path.stem for path in metadata.glob('*.json')}, selected)
                for owner in selected:
                    self.assertEqual(self.catalog(destination, owner, installed=True), catalogs[owner])
                for directory, target, resource, owner in DAEMON_RESOURCE_PRODUCERS:
                    binary = lower / 'usr/libexec' / target
                    plist = lower / 'System/Library/LaunchDaemons' / resource
                    if owner not in selected:
                        self.assertFalse(binary.exists())
                        self.assertFalse(plist.exists())
                        continue
                    for path, mode in ((binary, 0o755), (plist, 0o644)):
                        observed = path.lstat()
                        self.assertTrue(stat.S_ISREG(observed.st_mode))
                        self.assertEqual(stat.S_IMODE(observed.st_mode), mode)
                        self.assertEqual((observed.st_uid, observed.st_gid), (os.getuid(), os.getgid()))
                        self.assertNotEqual(observed.st_uid, 0)
                    self.assertEqual(binary.read_bytes(), (project.build / target).read_bytes())
                    self.assertEqual(plist.read_bytes(), (ROOT / 'src' / directory / resource).read_bytes())
                    launch = plistlib.loads(plist.read_bytes())
                    program = launch['Program'] if 'Program' in launch else launch['ProgramArguments'][0]
                    self.assertEqual(program, '/usr/libexec/' + target)
                self.assertEqual((metadata / 'generation.manifest').exists(), component is None)
                self.assertFalse((metadata / 'payloads.manifest').exists())
                self.assertFalse((destination / 'image.json').exists())

    def test_daemon_resource_selection_omits_unselected_common_producers(self):
        project = self.configure(self.daemon_install_composition(common=False))
        self.build(project)
        destination = self.install(project)
        metadata = destination / 'share/darling/guest-metadata'
        self.assertEqual({path.stem for path in metadata.glob('*.json')}, {'core'})
        self.assertEqual(len(self.catalog(destination, installed=True)), 44)
        for _, target, resource, component in DAEMON_RESOURCE_PRODUCERS:
            self.assertEqual((destination / 'libexec/darling/usr/libexec' / target).exists(), component == 'core')
            self.assertEqual((destination / 'libexec/darling/System/Library/LaunchDaemons' / resource).exists(),
                             component == 'core')

    def test_daemon_resource_duplicate_files_and_ancestors_refuse(self):
        for fields in (record('usr/libexec/darling-prefsd', kind='file', component='cli_gui_common'),
                       record('System/Library/LaunchDaemons', component='cli_gui_common')):
            with self.subTest(fields=fields):
                project = self.configure(self.daemon_install_composition() + call(fields), expect=False)
                self.assertIn('duplicate physical PATH ' + dict(fields)['PATH'],
                              ' '.join(project.result.stdout.split()))

    def complete_daemon_install_fixture(self, components):
        return ('include(' + literal(ROOT / 'cmake/darling_complete_image.cmake') + ')\n'
                + self.daemon_install_composition() + 'darling_install_guest_metadata_declarations()\n'
                'darling_generate_guest_image_declarations(ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755 '
                + ' '.join('COMPONENT ' + component for component in components) + ')\n'
                'darling_install_guest_metadata_payloads()\n')

    def test_daemon_resource_complete_fixture_rejects_unknown_and_changed_payloads(self):
        project = self.configure(self.complete_daemon_install_fixture(('core', 'cli_gui_common')),
                                 finalize=False, minimum='3.14')
        self.build(project)
        destination = self.install(project)
        module_spec = importlib.util.spec_from_file_location('daemon_install_envelope', ROOT / 'tools/install/complete-image-envelope.py')
        envelope = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(envelope)

        def staged(name):
            stage = self.root / name
            stage.mkdir(mode=0o700)
            # Each native executable and plist is an independent regular file;
            # aliases in the base layout remain literal links, never followed.
            shutil.copytree(destination / 'libexec/darling', stage / 'tree', symlinks=True)
            shutil.copytree(destination / 'share/darling/guest-metadata', stage / 'metadata', symlinks=True)
            for path in (stage / 'tree', stage / 'metadata'):
                path.chmod(0o700)
            return stage

        declarations = project.build / 'guest-image/declarations.json'
        plan = json.loads(declarations.read_bytes())
        self.assertEqual(plan['components'], ['cli_gui_common', 'core'])
        self.assertEqual(plan['regular_aliases'], [])
        self.assertFalse(plan['installation_complete'])
        positive = staged('complete-daemon-producers')
        receipt = envelope.complete(positive, declarations, '7' * 32)
        self.assertTrue(receipt['completed'])
        self.assertEqual((receipt['entry_count'], receipt['declared_regular_files']), (50, 8))
        self.assertFalse(receipt['native_root_protection_observed'])
        for flag in envelope.contract.FALSE_QUALIFICATIONS:
            self.assertIs(receipt[flag], False)
        unknown = staged('unknown-daemon-output')
        (unknown / 'tree/usr/libexec/undeclared-daemon').write_bytes(b'unlisted daemon')
        with self.assertRaisesRegex(envelope.EnvelopeError, 'exactly covered'):
            envelope.complete(unknown, declarations, '8' * 32)
        self.assertFalse((unknown / 'image.json').exists())
        changed = staged('changed-daemon-resource')
        plist = changed / 'tree/System/Library/LaunchDaemons/com.apple.usernoted.plist'
        plist.write_bytes(plist.read_bytes() + b'\n<!-- changed after payload recording -->\n')
        with self.assertRaisesRegex(envelope.EnvelopeError, 'content binding'):
            envelope.complete(changed, declarations, '9' * 32)
        self.assertFalse((changed / 'image.json').exists())

    def test_daemon_resource_complete_common_selection_requires_core_ancestors(self):
        project = self.configure(self.complete_daemon_install_fixture(('cli_gui_common',)), finalize=False,
                                 expect=False, error_prefix='Complete image declarations:', minimum='3.14')
        self.assertIn('explicit selected directory ancestor', ' '.join(project.result.stdout.split()))

    def cli_tool_install_composition(self, *, cli=True, archs=('x86_64',)):
        # Retain the real install clauses, scripts and xtrace architecture guard.
        # Only the two executable compilation graphs become native stand-ins;
        # the already-authored xtrace dylib has its own installation controls.
        body = self.core_layout() + self.program_prelude()
        if not cli:
            return body
        body += 'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME cli)\n'
        for directory, name, _, kind in CLI_TOOL_FILES:
            if kind == 'target':
                body += 'add_darling_executable(' + name + ')\n'
            else:
                source = ROOT / 'src' / directory / name
                self.assertTrue(stat.S_ISREG(source.lstat().st_mode), 'fixture script input must be a regular file')
                body += ('configure_file(' + literal(source) + ' "${CMAKE_CURRENT_SOURCE_DIR}/'
                         + name + '" COPYONLY)\n')
        for directory, start in (('diskutil', 'install(FILES diskutil'),
                                 ('ditto', 'install(TARGETS ditto'),
                                 ('unxip', 'install(TARGETS xip_extract_cpio')):
            source = (ROOT / 'src' / directory / 'CMakeLists.txt').read_text()
            body += source[source.index(start):] + '\n'
        source = (ROOT / 'src/xtrace/CMakeLists.txt').read_text()
        selection = source.index('darling_archs(xtrace_archs FAMILY x86)\n')
        guard = source.index('\nif (xtrace_archs)\n', selection) + 1
        script = source.index('\tinstall(FILES xtrace DESTINATION', guard)
        body += ('include(' + literal(ROOT / 'cmake/architecture.cmake') + ')\n'
                 'set(DARLING_ARCHS ' + literal(';'.join(archs)) + ')\n'
                 + source[selection:source.index('\n', guard) + 1] + source[script:] + '\n')
        return body

    def test_cli_tool_install_rules_preserve_components_bytes_and_executable_policy(self):
        self.assertNotEqual(os.geteuid(), 0, 'this control requires an ordinary native installer')
        project = self.configure(self.cli_tool_install_composition())
        self.build(project)
        for _, name, _, kind in CLI_TOOL_FILES:
            ((project.build if kind == 'target' else project.source) / name).chmod(0o600)
        expected = {path for _, _, path, _ in CLI_TOOL_FILES}
        self.assertEqual({path.stem for path in (project.build / 'guest-metadata').glob('*.json')}, {'core', 'cli'})
        catalogs = {component: self.catalog(project.build, component) for component in ('core', 'cli')}
        self.assertEqual({name: len(entries) for name, entries in catalogs.items()}, {'core': 42, 'cli': 5})
        self.assertEqual(set(catalogs['cli']), expected)
        self.assertFalse(catalogs['core'].keys() & catalogs['cli'].keys())
        self.assertTrue(ANCESTOR_DIRECTORIES <= catalogs['core'].keys())
        for path in expected:
            self.assertEqual(catalogs['cli'][path],
                             {'path': path, 'type': 'file', 'uid': 0, 'gid': 0, 'mode': '0755'})
        for component in (None, 'core', 'cli', 'cli_gui_common', 'core_native'):
            with self.subTest(component=component):
                destination = self.install(project, component)
                metadata = destination / 'share/darling/guest-metadata'
                selected = {'core', 'cli'} if component is None else {'core', 'cli'} & {component}
                self.assertEqual({path.stem for path in metadata.glob('*.json')}, selected)
                for owner in selected:
                    self.assertEqual(self.catalog(destination, owner, installed=True), catalogs[owner])
                for directory, name, path, kind in CLI_TOOL_FILES:
                    installed = destination / 'libexec/darling' / path
                    if 'cli' not in selected:
                        self.assertFalse(installed.exists())
                        continue
                    observed = installed.lstat()
                    self.assertTrue(stat.S_ISREG(observed.st_mode))
                    self.assertEqual(stat.S_IMODE(observed.st_mode), 0o755)
                    self.assertEqual((observed.st_uid, observed.st_gid), (os.getuid(), os.getgid()))
                    self.assertNotEqual(observed.st_uid, 0)
                    source = project.build / name if kind == 'target' else ROOT / 'src' / directory / name
                    self.assertEqual(installed.read_bytes(), source.read_bytes())
                self.assertEqual((metadata / 'generation.manifest').exists(), component is None)
                self.assertFalse((metadata / 'payloads.manifest').exists())
                self.assertFalse((destination / 'image.json').exists())

    def test_cli_tool_selection_and_actual_xtrace_guard_leave_no_unselected_entries(self):
        for cli, archs in ((False, ('x86_64',)), (True, ('arm64',)),
                           (True, ('i386',)), (True, ('arm64', 'x86_64'))):
            with self.subTest(cli=cli, archs=archs):
                project = self.configure(self.cli_tool_install_composition(cli=cli, archs=archs))
                self.build(project)
                destination = self.install(project)
                metadata = destination / 'share/darling/guest-metadata'
                self.assertEqual({path.stem for path in metadata.glob('*.json')}, {'core', 'cli'} if cli else {'core'})
                self.assertEqual(len(self.catalog(destination, installed=True)), 42)
                selected_x86 = bool({'i386', 'x86_64'} & set(archs))
                expected = {path for _, name, path, _ in CLI_TOOL_FILES
                            if cli and (name != 'xtrace' or selected_x86)}
                if cli:
                    self.assertEqual(set(self.catalog(destination, 'cli', installed=True)), expected)
                for _, _, path, _ in CLI_TOOL_FILES:
                    self.assertEqual((destination / 'libexec/darling' / path).exists(), path in expected)

    def test_cli_tool_duplicate_files_and_shared_ancestors_refuse(self):
        for fields in (record('usr/bin/unxip', kind='file', component='gui'),
                       record('usr/sbin', component='cli')):
            with self.subTest(fields=fields):
                project = self.configure(self.cli_tool_install_composition() + call(fields), expect=False)
                self.assertIn('duplicate physical PATH ' + dict(fields)['PATH'],
                              ' '.join(project.result.stdout.split()))

    def complete_cli_tool_fixture(self, components):
        return ('include(' + literal(ROOT / 'cmake/darling_complete_image.cmake') + ')\n'
                + self.cli_tool_install_composition() + 'darling_install_guest_metadata_declarations()\n'
                'darling_generate_guest_image_declarations(ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755 '
                + ' '.join('COMPONENT ' + component for component in components) + ')\n'
                'darling_install_guest_metadata_payloads()\n')

    def test_cli_tool_complete_fixture_rejects_unknown_and_changed_scripts(self):
        project = self.configure(self.complete_cli_tool_fixture(('core', 'cli')), finalize=False, minimum='3.14')
        self.build(project)
        destination = self.install(project)
        module_spec = importlib.util.spec_from_file_location('cli_tool_envelope', ROOT / 'tools/install/complete-image-envelope.py')
        envelope = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(envelope)

        def staged(name):
            stage = self.root / name
            stage.mkdir(mode=0o700)
            shutil.copytree(destination / 'libexec/darling', stage / 'tree', symlinks=True)
            shutil.copytree(destination / 'share/darling/guest-metadata', stage / 'metadata', symlinks=True)
            for path in (stage / 'tree', stage / 'metadata'):
                path.chmod(0o700)
            return stage

        declarations = project.build / 'guest-image/declarations.json'
        plan = json.loads(declarations.read_bytes())
        self.assertEqual(plan['components'], ['cli', 'core'])
        self.assertEqual(plan['regular_aliases'], [])
        self.assertFalse(plan['installation_complete'])
        receipt = envelope.complete(staged('complete-cli-tools'), declarations, 'a' * 32)
        self.assertTrue(receipt['completed'])
        self.assertEqual((receipt['entry_count'], receipt['declared_regular_files']), (47, 5))
        self.assertFalse(receipt['native_root_protection_observed'])
        for flag in envelope.contract.FALSE_QUALIFICATIONS:
            self.assertIs(receipt[flag], False)
        unknown = staged('unknown-cli-tool')
        (unknown / 'tree/usr/sbin/unlisted-tool').write_bytes(b'unlisted tool')
        with self.assertRaisesRegex(envelope.EnvelopeError, 'exactly covered'):
            envelope.complete(unknown, declarations, 'b' * 32)
        self.assertFalse((unknown / 'image.json').exists())
        changed = staged('changed-cli-script')
        script = changed / 'tree/usr/bin/unxip'
        script.write_bytes(script.read_bytes() + b'\n# changed after payload recording\n')
        with self.assertRaisesRegex(envelope.EnvelopeError, 'content binding'):
            envelope.complete(changed, declarations, 'c' * 32)
        self.assertFalse((changed / 'image.json').exists())

    def test_cli_tool_complete_selection_requires_core_ancestors(self):
        project = self.configure(self.complete_cli_tool_fixture(('cli',)), finalize=False, expect=False,
                                 error_prefix='Complete image declarations:', minimum='3.14')
        self.assertIn('explicit selected directory ancestor', ' '.join(project.result.stdout.split()))

    def xcselect_shim_names(self):
        source = (ROOT / 'src/xcselect/CMakeLists.txt').read_text()
        groups = [(kind, names.split()) for kind, names in
                  re.findall(r'(?m)^add_shims\(([01])\s+([^)]*)\)', source)]
        self.assertEqual([(kind, len(names)) for kind, names in groups], [('0', 86), ('1', 14)])
        names = [name for _, group in groups for name in group]
        self.assertEqual(len(set(names)), 100)
        return names

    def xcselect_install_composition(self, *, cli=True):
        body = self.core_layout()
        if not cli:
            return body
        # Keep the actual add_shim function, OUTPUT_NAME settings, both named
        # lists, install clauses and aliases. Replace only compilation/linking
        # with one native object linked into independent executable artifacts.
        body += ('enable_language(C)\n'
                 'file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/xcselect-standin.c" "int main(void) { return 0; }\\n")\n'
                 'add_library(xcselect_install_standin OBJECT "${CMAKE_CURRENT_BINARY_DIR}/xcselect-standin.c")\n'
                 'function(add_darling_executable target)\n'
                 'add_executable(${target} $<TARGET_OBJECTS:xcselect_install_standin>)\n'
                 'endfunction()\n'
                 'function(target_link_libraries)\nendfunction()\n'
                 'add_darling_executable(xcrun)\n'
                 'add_darling_executable(xcode-select)\n'
                 'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME cli)\n')
        installer = ROOT / 'src/xcselect/clt_install.py'
        self.assertTrue(stat.S_ISREG(installer.lstat().st_mode), 'installer fixture input must be a regular file')
        body += 'configure_file(' + literal(installer) + ' "${CMAKE_CURRENT_SOURCE_DIR}/clt_install.py" COPYONLY)\n'
        source = (ROOT / 'src/xcselect/CMakeLists.txt').read_text()
        return body + source[source.index('install(TARGETS xcrun xcode-select DESTINATION'):] + '\n'

    def xcselect_regular_paths(self):
        return ({'usr/bin/' + name for name in self.xcselect_shim_names()}
                | {'usr/bin/xcrun', 'usr/bin/xcode-select', 'usr/libexec/darling/clt_install.py'})

    def test_xcselect_install_rules_preserve_output_names_payloads_components_and_literal_links(self):
        self.assertNotEqual(os.geteuid(), 0, 'this control requires an ordinary native installer')
        project = self.configure(self.xcselect_install_composition())
        self.build(project)
        regular = self.xcselect_regular_paths()
        aliases = {'usr/bin/cc': 'clang', 'usr/bin/c++': 'clang++'}
        for path in regular:
            source = project.source / 'clt_install.py' if path.endswith('/clt_install.py') else project.build / Path(path).name
            source.chmod(0o600)
        self.assertEqual({path.stem for path in (project.build / 'guest-metadata').glob('*.json')}, {'core', 'cli'})
        catalogs = {component: self.catalog(project.build, component) for component in ('core', 'cli')}
        self.assertEqual({name: len(entries) for name, entries in catalogs.items()}, {'core': 42, 'cli': 105})
        self.assertEqual(set(catalogs['cli']), regular | aliases.keys())
        self.assertFalse(catalogs['core'].keys() & catalogs['cli'].keys())
        for path in regular:
            self.assertEqual(catalogs['cli'][path],
                             {'path': path, 'type': 'file', 'uid': 0, 'gid': 0, 'mode': '0755'})
        for path, target in aliases.items():
            self.assertEqual(catalogs['cli'][path],
                             {'path': path, 'type': 'symlink', 'uid': 0, 'gid': 0, 'mode': '0777', 'target': target})
        for component in (None, 'cli', 'core', 'cli_gui_common', 'core_native'):
            with self.subTest(component=component):
                destination = self.install(project, component)
                lower = destination / 'libexec/darling'
                metadata = destination / 'share/darling/guest-metadata'
                selected = {'core', 'cli'} if component is None else {'core', 'cli'} & {component}
                self.assertEqual({path.stem for path in metadata.glob('*.json')}, selected)
                for owner in selected:
                    self.assertEqual(self.catalog(destination, owner, installed=True), catalogs[owner])
                identities = set()
                for path in regular | aliases.keys():
                    installed = lower / path
                    if 'cli' not in selected:
                        self.assertFalse(installed.exists() or installed.is_symlink())
                        continue
                    observed = installed.lstat()
                    self.assertEqual((observed.st_uid, observed.st_gid), (os.getuid(), os.getgid()))
                    self.assertNotEqual(observed.st_uid, 0)
                    if path in aliases:
                        self.assertTrue(stat.S_ISLNK(observed.st_mode))
                        self.assertEqual(stat.S_IMODE(observed.st_mode), 0o777)
                        self.assertEqual(os.readlink(installed), aliases[path])
                    else:
                        self.assertTrue(stat.S_ISREG(observed.st_mode))
                        self.assertEqual(stat.S_IMODE(observed.st_mode), 0o755)
                        identities.add((observed.st_dev, observed.st_ino))
                        source = ROOT / 'src/xcselect/clt_install.py' if path.endswith('/clt_install.py') else project.build / Path(path).name
                        self.assertEqual(installed.read_bytes(), source.read_bytes())
                if 'cli' in selected:
                    self.assertEqual(len(identities), 103, 'equal bytes must not become invented file aliases')
                    for name in self.xcselect_shim_names():
                        self.assertFalse((lower / 'usr/bin' / (name + '_shim')).exists())
                    for name in ('llvm-g++', 'llvm-gcc'):
                        self.assertTrue(stat.S_ISREG((lower / 'usr/bin' / name).lstat().st_mode))
                self.assertEqual((metadata / 'generation.manifest').exists(), component is None)
                self.assertFalse((metadata / 'payloads.manifest').exists())
                self.assertFalse((destination / 'image.json').exists())

    def test_xcselect_unselected_cli_emits_no_tool_or_link_declarations(self):
        project = self.configure(self.xcselect_install_composition(cli=False))
        destination = self.install(project)
        metadata = destination / 'share/darling/guest-metadata'
        self.assertEqual({path.stem for path in metadata.glob('*.json')}, {'core'})
        self.assertEqual(len(self.catalog(destination, installed=True)), 42)
        for path in self.xcselect_regular_paths() | {'usr/bin/cc', 'usr/bin/c++'}:
            installed = destination / 'libexec/darling' / path
            self.assertFalse(installed.exists() or installed.is_symlink())

    def test_xcselect_duplicate_shims_links_and_core_parents_refuse(self):
        for fields in (record('usr/bin/clang', kind='file', component='gui'),
                       record('usr/bin/cc', kind='file', component='core'),
                       record('usr/libexec/darling', component='cli')):
            with self.subTest(fields=fields):
                project = self.configure(self.xcselect_install_composition() + call(fields), expect=False)
                self.assertIn('duplicate physical PATH ' + dict(fields)['PATH'],
                              ' '.join(project.result.stdout.split()))

    def complete_xcselect_fixture(self, components):
        return ('include(' + literal(ROOT / 'cmake/darling_complete_image.cmake') + ')\n'
                + self.xcselect_install_composition() + 'darling_install_guest_metadata_declarations()\n'
                'darling_generate_guest_image_declarations(ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755 '
                + ' '.join('COMPONENT ' + component for component in components) + ')\n'
                'darling_install_guest_metadata_payloads()\n')

    def test_xcselect_complete_fixture_rejects_unknown_payloads_and_equivalent_link_rewrites(self):
        project = self.configure(self.complete_xcselect_fixture(('core', 'cli')), finalize=False, minimum='3.14')
        self.build(project)
        destination = self.install(project)
        module_spec = importlib.util.spec_from_file_location('xcselect_envelope', ROOT / 'tools/install/complete-image-envelope.py')
        envelope = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(envelope)

        def staged(name):
            stage = self.root / name
            stage.mkdir(mode=0o700)
            shutil.copytree(destination / 'libexec/darling', stage / 'tree', symlinks=True)
            shutil.copytree(destination / 'share/darling/guest-metadata', stage / 'metadata', symlinks=True)
            for path in (stage / 'tree', stage / 'metadata'):
                path.chmod(0o700)
            return stage

        declarations = project.build / 'guest-image/declarations.json'
        plan = json.loads(declarations.read_bytes())
        self.assertEqual(plan['components'], ['cli', 'core'])
        self.assertEqual(plan['regular_aliases'], [])
        self.assertFalse(plan['installation_complete'])
        receipt = envelope.complete(staged('complete-xcselect'), declarations, '1' * 32)
        self.assertTrue(receipt['completed'])
        self.assertEqual((receipt['entry_count'], receipt['declared_regular_files']), (147, 103))
        self.assertFalse(receipt['native_root_protection_observed'])
        for flag in envelope.contract.FALSE_QUALIFICATIONS:
            self.assertIs(receipt[flag], False)
        unknown = staged('unknown-xcselect-tool')
        (unknown / 'tree/usr/bin/unlisted-shim').write_bytes(b'unknown shim')
        with self.assertRaisesRegex(envelope.EnvelopeError, 'exactly covered'):
            envelope.complete(unknown, declarations, '2' * 32)
        self.assertFalse((unknown / 'image.json').exists())
        equivalent = staged('equivalent-xcselect-link')
        (equivalent / 'tree/usr/bin/cc').unlink()
        (equivalent / 'tree/usr/bin/cc').symlink_to('./clang')
        with self.assertRaisesRegex(envelope.EnvelopeError, 'symlink text'):
            envelope.complete(equivalent, declarations, '3' * 32)
        self.assertFalse((equivalent / 'image.json').exists())
        changed = staged('changed-xcselect-installer')
        installer = changed / 'tree/usr/libexec/darling/clt_install.py'
        installer.write_bytes(installer.read_bytes() + b'\n# changed after payload recording\n')
        with self.assertRaisesRegex(envelope.EnvelopeError, 'content binding'):
            envelope.complete(changed, declarations, '4' * 32)
        self.assertFalse((changed / 'image.json').exists())

    def test_xcselect_complete_cli_selection_requires_explicit_core_ancestors(self):
        project = self.configure(self.complete_xcselect_fixture(('cli',)), finalize=False, expect=False,
                                 error_prefix='Complete image declarations:', minimum='3.14')
        self.assertIn('explicit selected directory ancestor', ' '.join(project.result.stdout.split()))

    def clt_install_composition(self, *, cli=True, macho=True):
        # Preserve the real Mach-O return, shared-parent call, CLI selection,
        # and complete clt producer. Only xcrun's compilation is a native stub.
        source = (ROOT / 'src/CMakeLists.txt').read_text()
        start = source.index('if (NOT DARLING_BUILD_MACHO)\n')
        parent_end = source.index('darling_install_guest_clt_directories()\n', start)
        selection = source[start:source.index('\n', parent_end) + 1]
        cli_start = source.index('if (COMPONENT_cli)\n')
        cli_end = source.index('\nendif()', cli_start)
        cli_body = source[cli_start:cli_end]
        self.assertIn('\tadd_subdirectory(clt)\n', cli_body)
        component_end = cli_body.index('\tset(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME "cli")\n')
        selection += cli_body[:cli_body.index('\n', component_end) + 1]
        selection += '\tadd_subdirectory(clt)\nendif()\n'
        producer = (ROOT / 'src/clt/CMakeLists.txt').read_text()
        return (self.core_layout()
                + 'set(CMAKE_MODULE_PATH ' + literal(ROOT / 'cmake') + ')\n'
                + 'set(DARLING_BUILD_MACHO ' + ('TRUE' if macho else 'FALSE') + ')\n'
                + 'set(COMPONENT_cli ' + ('TRUE' if cli else 'FALSE') + ')\n'
                + 'enable_language(C)\n'
                'set(CLT_INSTALL_STANDIN "${CMAKE_CURRENT_BINARY_DIR}/clt-standin.c")\n'
                'file(WRITE "${CLT_INSTALL_STANDIN}" "int main(void) { return 0; }\\n")\n'
                'function(add_darling_executable target)\n'
                'add_executable(${target} "${CLT_INSTALL_STANDIN}")\n'
                'endfunction()\n'
                'file(MAKE_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/selection/clt")\n'
                'file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/selection/CMakeLists.txt" ' + literal(selection) + ')\n'
                'file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/selection/clt/CMakeLists.txt" ' + literal(producer) + ')\n'
                'add_subdirectory(selection)\n')

    def clt_parent_paths(self):
        return {'Library/Developer', 'Library/Developer/DarlingCLT',
                'Library/Developer/DarlingCLT/usr', 'Library/Developer/DarlingCLT/usr/bin'}

    def test_clt_shared_parents_and_xcrun_preserve_components_bytes_and_output_name(self):
        self.assertNotEqual(os.geteuid(), 0, 'this control requires an ordinary native installer')
        project = self.configure(self.clt_install_composition())
        self.build(project)
        executable = project.build / 'selection/clt/xcrun'
        executable.chmod(0o600)
        parents = self.clt_parent_paths()
        tool = 'Library/Developer/DarlingCLT/usr/bin/xcrun'
        self.assertEqual({path.stem for path in (project.build / 'guest-metadata').glob('*.json')}, {'core', 'cli'})
        catalogs = {component: self.catalog(project.build, component) for component in ('core', 'cli')}
        self.assertEqual({component: len(entries) for component, entries in catalogs.items()}, {'core': 46, 'cli': 1})
        self.assertEqual(set(catalogs['cli']), {tool})
        self.assertFalse(catalogs['core'].keys() & catalogs['cli'].keys())
        for path in parents:
            self.assertEqual(catalogs['core'][path],
                             {'path': path, 'type': 'directory', 'uid': 0, 'gid': 0, 'mode': '0755'})
        self.assertEqual(catalogs['cli'][tool],
                         {'path': tool, 'type': 'file', 'uid': 0, 'gid': 0, 'mode': '0755'})
        for component in (None, 'core', 'cli', 'core_native', 'cli_gui_common'):
            with self.subTest(component=component):
                destination = self.install(project, component)
                lower = destination / 'libexec/darling'
                metadata = destination / 'share/darling/guest-metadata'
                selected = {'core', 'cli'} if component is None else {'core', 'cli'} & {component}
                self.assertEqual({path.stem for path in metadata.glob('*.json')}, selected)
                for owner in selected:
                    self.assertEqual(self.catalog(destination, owner, installed=True), catalogs[owner])
                for path in parents:
                    native = lower / path
                    if not selected:
                        self.assertFalse(native.exists() or native.is_symlink())
                        continue
                    value = native.lstat()
                    self.assertTrue(stat.S_ISDIR(value.st_mode))
                    self.assertEqual((value.st_uid, value.st_gid), (os.getuid(), os.getgid()))
                    self.assertEqual(stat.S_IMODE(value.st_mode), 0o755)
                native = lower / tool
                if 'cli' in selected:
                    value = native.lstat()
                    self.assertTrue(stat.S_ISREG(value.st_mode))
                    self.assertEqual((value.st_uid, value.st_gid, stat.S_IMODE(value.st_mode)),
                                     (os.getuid(), os.getgid(), 0o755))
                    self.assertEqual(native.read_bytes(), executable.read_bytes())
                else:
                    self.assertFalse(native.exists() or native.is_symlink())
                self.assertFalse((lower / 'Library/Developer/DarlingCLT/usr/bin/xcrun_clt').exists())
                self.assertEqual((metadata / 'generation.manifest').exists(), component is None)
                self.assertFalse((metadata / 'payloads.manifest').exists())
                self.assertFalse((destination / 'image.json').exists())

    def test_clt_core_selection_retains_shared_parents_and_native_selection_omits_them(self):
        for cli, macho in ((False, True), (False, False), (True, False)):
            with self.subTest(cli=cli, macho=macho):
                project = self.configure(self.clt_install_composition(cli=cli, macho=macho))
                destination = self.install(project)
                metadata = destination / 'share/darling/guest-metadata'
                self.assertEqual({path.stem for path in metadata.glob('*.json')}, {'core'})
                core = self.catalog(destination, installed=True)
                self.assertEqual(len(core), 46 if macho else 42)
                for path in self.clt_parent_paths():
                    self.assertEqual(path in core, macho)
                    self.assertEqual((destination / 'libexec/darling' / path).exists(), macho)
                self.assertFalse((destination / 'libexec/darling/Library/Developer/DarlingCLT/usr/bin/xcrun').exists())

    def test_clt_duplicate_parent_and_tool_declarations_refuse(self):
        for fields in (record('Library/Developer/DarlingCLT', component='cli'),
                       record('Library/Developer/DarlingCLT/usr/bin', kind='symlink', target='elsewhere', component='cli'),
                       record('Library/Developer/DarlingCLT/usr/bin/xcrun', kind='file', component='core')):
            with self.subTest(fields=fields):
                project = self.configure(self.clt_install_composition() + call(fields), expect=False)
                self.assertIn('duplicate physical PATH ' + dict(fields)['PATH'],
                              ' '.join(project.result.stdout.split()))

    def complete_clt_fixture(self, components):
        return ('include(' + literal(ROOT / 'cmake/darling_complete_image.cmake') + ')\n'
                + self.clt_install_composition() + 'darling_install_guest_metadata_declarations()\n'
                'darling_generate_guest_image_declarations(ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755 '
                + ' '.join('COMPONENT ' + component for component in components) + ')\n'
                'darling_install_guest_metadata_payloads()\n')

    def test_clt_complete_fixture_rejects_unknown_tool_and_changed_payload(self):
        project = self.configure(self.complete_clt_fixture(('core', 'cli')), finalize=False, minimum='3.14')
        self.build(project)
        destination = self.install(project)
        module_spec = importlib.util.spec_from_file_location('clt_envelope', ROOT / 'tools/install/complete-image-envelope.py')
        envelope = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(envelope)

        def staged(name):
            stage = self.root / name
            stage.mkdir(mode=0o700)
            shutil.copytree(destination / 'libexec/darling', stage / 'tree', symlinks=True)
            shutil.copytree(destination / 'share/darling/guest-metadata', stage / 'metadata', symlinks=True)
            for path in (stage / 'tree', stage / 'metadata'):
                path.chmod(0o700)
            return stage

        declarations = project.build / 'guest-image/declarations.json'
        plan = json.loads(declarations.read_bytes())
        self.assertEqual(plan['components'], ['cli', 'core'])
        self.assertEqual(plan['regular_aliases'], [])
        self.assertFalse(plan['installation_complete'])
        receipt = envelope.complete(staged('complete-clt'), declarations, '5' * 32)
        self.assertTrue(receipt['completed'])
        self.assertEqual((receipt['entry_count'], receipt['declared_regular_files']), (47, 1))
        self.assertFalse(receipt['native_root_protection_observed'])
        for flag in envelope.contract.FALSE_QUALIFICATIONS:
            self.assertIs(receipt[flag], False)
        unknown = staged('unknown-clt-tool')
        (unknown / 'tree/Library/Developer/DarlingCLT/usr/bin/unlisted').write_bytes(b'undeclared tool')
        with self.assertRaisesRegex(envelope.EnvelopeError, 'exactly covered'):
            envelope.complete(unknown, declarations, '6' * 32)
        self.assertFalse((unknown / 'image.json').exists())
        changed = staged('changed-clt-tool')
        tool = changed / 'tree/Library/Developer/DarlingCLT/usr/bin/xcrun'
        tool.write_bytes(tool.read_bytes() + b'changed after payload recording')
        with self.assertRaisesRegex(envelope.EnvelopeError, 'content binding'):
            envelope.complete(changed, declarations, '7' * 32)
        self.assertFalse((changed / 'image.json').exists())

    def test_clt_complete_cli_selection_requires_core_parents(self):
        project = self.configure(self.complete_clt_fixture(('cli',)), finalize=False, expect=False,
                                 error_prefix='Complete image declarations:', minimum='3.14')
        self.assertIn('explicit selected directory ancestor', ' '.join(project.result.stdout.split()))

    def test_component_selection_and_default_install(self):
        body = (call(record('private', component='core'))
                + call(record('usr/bin/tool', 'file', mode='0755', component='cli'))
                + 'file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/unlisted" "unlisted data")\n'
                + 'install(FILES "${CMAKE_CURRENT_BINARY_DIR}/unlisted" DESTINATION libexec/darling/usr/share COMPONENT cli)\n')
        project = self.configure(body)
        for component in ('core', 'cli'):
            with self.subTest(component=component):
                destination = self.install(project, component)
                paths = list((destination / 'share/darling/guest-metadata').iterdir())
                self.assertEqual([path.name for path in paths], [component + '.json'])
                self.catalog(destination, component, installed=True)
        all_destination = self.install(project)
        self.assertEqual({p.name for p in (all_destination / 'share/darling/guest-metadata').iterdir()},
                         {'core.json', 'cli.json', 'generation.manifest'})
        cli = self.catalog(all_destination, 'cli', installed=True)
        self.assertEqual(set(cli), {'usr/bin/tool'})
        self.assertTrue((all_destination / 'libexec/darling/usr/share/unlisted').is_file())
        self.assertNotIn('usr/share/unlisted', cli)
        self.assertFalse((self.install(project, 'core_native') / 'share/darling/guest-metadata').exists())

    def test_direct_private_prefix_install(self):
        project = self.configure(call(record()))
        destination = self.install(project, staged=False)
        self.assertEqual(set(self.catalog(destination, installed=True)), {'private/example'})

    def test_generation_component_guard_is_independent_of_install_script_boolean_policy(self):
        project = self.configure(call(record('core-entry', component='core'))
                                 + call(record('cli-entry', component='cli')))
        version = self.command(CMAKE, '--version')
        self.assertEqual(version.returncode, 0, version.stdout)
        parsed = re.search(r'^cmake version (\d+)\.', version.stdout)
        self.assertIsNotNone(parsed, version.stdout)
        # CMake 4 removed OLD CMP0012; keep exercising both supported caller
        # contexts there, while CMake 3 also executes the old-policy control.
        policies = ('unset', 'OLD', 'NEW') if int(parsed.group(1)) < 4 else ('unset', 'NEW')
        for policy in policies:
            for component in ('core', ''):
                with self.subTest(policy=policy, component=component):
                    # Use the actual generated installation entry point in a
                    # caller whose boolean policy is independent of configure.
                    wrapper = self.root / ('install-' + policy + '-' + (component or 'all') + '.cmake')
                    body = '' if policy == 'unset' else 'cmake_policy(SET CMP0012 ' + policy + ')\n'
                    body += ('set(COMPONENT ' + literal(component) + ')\n'
                             'include(' + literal(project.build / 'cmake_install.cmake') + ')\n')
                    wrapper.write_text(body)
                    stage = self.root / ('policy-stage-' + policy + '-' + (component or 'all'))
                    result = self.command(CMAKE, '-P', wrapper, env=dict(os.environ, DESTDIR=str(stage)))
                    self.assertEqual(result.returncode, 0, result.stdout)
                    metadata = stage / project.prefix.relative_to('/') / 'share/darling/guest-metadata'
                    expected = {'core.json'} if component else {'core.json', 'cli.json', 'generation.manifest'}
                    self.assertEqual({path.name for path in metadata.iterdir()}, expected)
                    if not component:
                        self.assertEqual((metadata / 'generation.manifest').read_bytes(),
                                         (project.build / 'guest-metadata/generation.manifest').read_bytes())
                    self.assertFalse(project.prefix.exists())

    def test_catalog_bytes_do_not_depend_on_prefix_or_declaration_order(self):
        declarations = [record('z-file', 'file', '1', '2', '0640', 'cli'),
                        record('a-dir'), record('a-dir/link', 'symlink', mode='0777', target='../z-file')]
        first = self.configure(''.join(call(value) for value in declarations))
        second = self.configure(''.join(call(value) for value in reversed(declarations)))
        for filename in ('core.json', 'cli.json', 'generation.manifest'):
            self.assertEqual((first.build / 'guest-metadata' / filename).read_bytes(),
                             (second.build / 'guest-metadata' / filename).read_bytes())

    def test_generation_manifest_hashes_exact_bytes_in_filename_order(self):
        # Filename order differs from component order for these prefix names.
        components = ('a', 'a+', 'a-', 'a.json', 'z')
        project = self.configure(''.join(call(record('entry-' + component, component=component))
                                         for component in reversed(components)))
        generated = project.build / 'guest-metadata'
        expected = b'darling-guest-metadata-generation 1\n'
        for filename in sorted(component + '.json' for component in components):
            digest = hashlib.sha256((generated / filename).read_bytes()).hexdigest()
            expected += (digest + ' ' + filename + '\n').encode('ascii')
        self.assertEqual((generated / 'generation.manifest').read_bytes(), expected)
        installed = self.install(project) / 'share/darling/guest-metadata'
        self.assertEqual((installed / 'generation.manifest').read_bytes(), expected)
        self.assertEqual(stat.S_IMODE((installed / 'generation.manifest').stat().st_mode), 0o644)
        for component in components:
            self.assertEqual((installed / (component + '.json')).read_bytes(),
                             (generated / (component + '.json')).read_bytes())

    def test_manifest_uses_runtime_prefix_and_destdir(self):
        project = self.configure(call(record()))
        runtime_prefix = self.root / 'relocated prefix'
        stage = self.root / 'relocated staging'
        environment = dict(os.environ, DESTDIR=str(stage))
        result = self.command(CMAKE, '--install', project.build, '--prefix', runtime_prefix, env=environment)
        self.assertEqual(result.returncode, 0, result.stdout)
        installed = stage / runtime_prefix.relative_to('/') / 'share/darling/guest-metadata'
        self.assertEqual((installed / 'generation.manifest').read_bytes(),
                         (project.build / 'guest-metadata/generation.manifest').read_bytes())
        self.assertFalse(project.prefix.exists())
        self.assertFalse(runtime_prefix.exists())

    def test_component_update_cannot_publish_a_complete_generation(self):
        initial = self.configure(call(record('core-file', 'file', component='core'))
                                 + call(record('cli-file', 'file', component='cli')))
        destination = self.install(initial, staged=False)
        catalog_dir = destination / 'share/darling/guest-metadata'
        old_manifest = (catalog_dir / 'generation.manifest').read_bytes()
        old_cli = (catalog_dir / 'cli.json').read_bytes()
        replacement = self.configure(call(record('core-file', 'file', uid='42', component='core'))
                                     + call(record('cli-file', 'file', uid='43', component='cli')))
        for filename in ('core.json', 'cli.json', 'generation.manifest'):
            observed = (catalog_dir / filename).stat()
            os.utime(replacement.build / 'guest-metadata' / filename,
                     ns=(observed.st_atime_ns, observed.st_mtime_ns))
        result = self.command(CMAKE, '-DCMAKE_INSTALL_PREFIX=' + str(destination), '-DCOMPONENT=core',
                              '-P', replacement.build / 'cmake_install.cmake')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual((catalog_dir / 'generation.manifest').read_bytes(), old_manifest)
        self.assertEqual((catalog_dir / 'cli.json').read_bytes(), old_cli)
        self.assertNotEqual((catalog_dir / 'core.json').read_bytes(),
                            (initial.build / 'guest-metadata/core.json').read_bytes())
        self.assertNotEqual(hashlib.sha256((catalog_dir / 'core.json').read_bytes()).hexdigest(),
                            next(line.split()[0] for line in old_manifest.decode().splitlines()[1:]
                                 if line.endswith(' core.json')))
        result = self.command(CMAKE, '-DCMAKE_INSTALL_PREFIX=' + str(destination),
                              '-P', replacement.build / 'cmake_install.cmake')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual((catalog_dir / 'generation.manifest').read_bytes(),
                         (replacement.build / 'guest-metadata/generation.manifest').read_bytes())
        self.assertEqual((catalog_dir / 'cli.json').read_bytes(),
                         (replacement.build / 'guest-metadata/cli.json').read_bytes())

    def test_full_update_does_not_silently_delete_retired_catalogs(self):
        initial = self.configure(call(record('current', component='core'))
                                 + call(record('retired', component='retired')))
        destination = self.install(initial, staged=False)
        catalog_dir = destination / 'share/darling/guest-metadata'
        stale = (catalog_dir / 'retired.json').read_bytes()
        replacement = self.configure(call(record('current', component='core')))
        observed = (catalog_dir / 'generation.manifest').stat()
        os.utime(replacement.build / 'guest-metadata/generation.manifest',
                 ns=(observed.st_atime_ns, observed.st_mtime_ns))
        result = self.command(CMAKE, '-DCMAKE_INSTALL_PREFIX=' + str(destination),
                              '-P', replacement.build / 'cmake_install.cmake')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual((catalog_dir / 'retired.json').read_bytes(), stale)
        self.assertNotIn(b' retired.json\n', (catalog_dir / 'generation.manifest').read_bytes())
        # The production reader rejects this extra catalog; cleanup/migration
        # is not inferred from a newly installed declaration manifest.

    def test_metadata_copy_settings_are_restored_before_other_install_rules(self):
        body = (call(record()) + 'darling_install_guest_metadata_declarations()\n'
                'install(CODE [==[\n'
                'if(NOT "$ENV{CMAKE_INSTALL_ALWAYS}" STREQUAL "OFF" OR NOT "$ENV{CMAKE_INSTALL_MODE}" STREQUAL "ABS_SYMLINK")\n'
                'message(FATAL_ERROR "metadata install changed caller copy settings")\n'
                'endif()\n]==])\n')
        project = self.configure(body, finalize=False)
        result = self.command(CMAKE, '-P', project.build / 'cmake_install.cmake',
                              env=dict(os.environ, CMAKE_INSTALL_ALWAYS='OFF', CMAKE_INSTALL_MODE='ABS_SYMLINK'))
        self.assertEqual(result.returncode, 0, result.stdout)
        installed = project.prefix / 'share/darling/guest-metadata'
        for filename in ('core.json', 'generation.manifest'):
            self.assertFalse((installed / filename).is_symlink())
            self.assertEqual(stat.S_IMODE((installed / filename).stat().st_mode), 0o644)

    def test_changed_generated_catalog_fails_install_readback(self):
        project = self.configure(call(record()))
        catalog = project.build / 'guest-metadata/core.json'
        catalog.write_bytes(catalog.read_bytes().replace(b'"uid":0', b'"uid":42'))
        result = self.command(CMAKE, '-P', project.build / 'cmake_install.cmake')
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn('does not match its configured bytes', ' '.join(result.stdout.split()))
        self.assertFalse((project.prefix / 'share/darling/guest-metadata/generation.manifest').exists())

    def test_generated_symlinks_cannot_publish_an_installation(self):
        for filename in ('core.json', 'generation.manifest'):
            with self.subTest(filename=filename):
                project = self.configure(call(record()))
                generated = project.build / 'guest-metadata' / filename
                target = project.build / ('identical-' + filename)
                generated.rename(target)
                generated.symlink_to(target)
                result = self.command(CMAKE, '-P', project.build / 'cmake_install.cmake')
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn('is absent, a directory or a symlink', ' '.join(result.stdout.split()))
                self.assertFalse((project.prefix / 'share/darling/guest-metadata/generation.manifest').exists())

    def test_cmake_and_json_metacharacters_remain_literal(self):
        path = 'odd ; " \\ ${not_expanded} @literal@/leaf [x]'
        target = '../raw ; " \\ ${not_expanded} @literal@ [x]'
        project = self.configure(call(record(path, 'symlink', mode='0777', target=target)))
        entry = self.catalog(project.build)[path]
        self.assertEqual(entry['target'], target)
        destination = self.install(project)
        self.assertEqual(self.catalog(destination, installed=True)[path], entry)

    def test_symlink_targets_are_not_resolved_or_classified(self):
        body = ''.join(call(record('links/' + str(index), 'symlink', mode='0777', target=target))
                       for index, target in enumerate(('/', '../../outside', '/Volumes/SystemRoot/etc/passwd', './local//raw')))
        project = self.configure(body)
        entries = self.catalog(project.build)
        self.assertEqual([entries['links/' + str(i)]['target'] for i in range(4)],
                         ['/', '../../outside', '/Volumes/SystemRoot/etc/passwd', './local//raw'])
        self.assertNotIn('links', entries)

    def test_all_fields_are_mandatory(self):
        original = record()
        for missing in ('PATH', 'TYPE', 'UID', 'GID', 'MODE', 'COMPONENT'):
            with self.subTest(missing=missing):
                self.configure(call([pair for pair in original if pair[0] != missing]), expect=False)

    def test_argument_pairs_are_strict(self):
        for fields in (record() + [('EXTRA', 'value')], record() + [('UID', '1')],
                       record() + [('PATH', 'other')], record() + [('TARGET', 'unexpected')]):
            with self.subTest(fields=fields):
                self.configure(call(fields), expect=False)
        self.configure('darling_declare_guest_metadata(PATH)\n', expect=False)

    def test_invalid_paths_are_rejected_without_normalization(self):
        paths = ('', '/', '/absolute', '.', '..', './relative', '../escape', 'a/../b', 'a/./b',
                 'a//b', 'trailing/', 'control\nname', 'control\tname', 'control\x7fname',
                 'nonascii-\N{LATIN SMALL LETTER E WITH ACUTE}', 'p' * 4096, '/'.join(['p'] * 65))
        for path in paths:
            with self.subTest(path=repr(path[:70])):
                self.configure(call(record(path)), expect=False)

    def test_path_and_target_bounds_are_accepted_at_the_boundary(self):
        for path in ('p' * 4095, '/'.join(['p'] * 64)):
            project = self.configure(call(record(path, 'symlink', mode='0777', target='t' * 4095)))
            self.assertEqual(self.catalog(project.build)[path]['target'], 't' * 4095)

    def test_invalid_types_and_targets_are_rejected(self):
        for kind in ('', 'Directory', 'socket', 'hardlink'):
            with self.subTest(kind=kind):
                self.configure(call(record(kind=kind)), expect=False)
        self.configure(call(record(kind='symlink')), expect=False)
        for target in ('', 'line\nbreak', 'tab\ttext', 'delete\x7f', 't' * 4096, '\N{SNOWMAN}'):
            with self.subTest(target=repr(target[:70])):
                self.configure(call(record(kind='symlink', target=target)), expect=False)

    def test_invalid_ids_and_reserved_sentinel_are_rejected(self):
        for identity in ('UID', 'GID'):
            for value in ('', '-1', '+1', '00', '01', ' 1', '1.0', '1e2', '0x10', '4294967295', '4294967296', '10000000000'):
                with self.subTest(identity=identity, value=value):
                    fields = [(key, value if key == identity else old) for key, old in record()]
                    self.configure(call(fields), expect=False)

    def test_non_sentinel_id_endpoints_remain_numeric(self):
        project = self.configure(call(record(uid='4294967294', gid='0')))
        entry = self.catalog(project.build)['private/example']
        self.assertEqual((entry['uid'], entry['gid']), (4294967294, 0))

    def test_modes_are_authored_four_digit_octal_strings(self):
        for invalid in ('', '755', '00000', '0888', '-001', '0o755', ' 755'):
            with self.subTest(invalid=invalid):
                self.configure(call(record(mode=invalid)), expect=False)
        body = ''.join(call(record('m' + mode, 'file', mode=mode)) for mode in ('0000', '0644', '1777', '4755', '7777'))
        entries = self.catalog(self.configure(body).build)
        self.assertEqual({entry['mode'] for entry in entries.values()}, {'0000', '0644', '1777', '4755', '7777'})

    def test_component_names_cannot_escape_or_select_all_components(self):
        invalid = ('', '..', '../core', 'core/cli', 'core;cli', 'core with spaces', 'x' * 65,
                   '0', 'OFF', 'NO', 'FALSE', 'false', 'FaLsE', 'N', 'IGNORE', 'NOTFOUND', 'missing-NOTFOUND')
        for component in invalid:
            with self.subTest(component=component):
                self.configure(call(record(component=component)), expect=False)
        # CMake's boolean constants ignore case, but its -NOTFOUND suffix does
        # not. Preserve these valid producer values in readers of this schema.
        accepted = ('missing-notfound', 'missing-NotFound', '00', 'core')
        project = self.configure(''.join(call(record(path=component, component=component)) for component in accepted))
        for component in accepted:
            destination = self.install(project, component)
            self.assertEqual(set(self.catalog(destination, component, installed=True)), {component})
            self.assertEqual({path.name for path in (destination / 'share/darling/guest-metadata').iterdir()}, {component + '.json'})

    def test_all_duplicate_paths_are_explicit_errors(self):
        first = record('shared', kind='directory')
        cases = (record('shared'), record('shared', uid='1'), record('shared', component='cli'),
                 record('shared', kind='file', component='cli'))
        for other in cases:
            with self.subTest(other=other):
                self.configure(call(first) + call(other), expect=False)

    def test_non_directory_ancestor_conflicts_in_both_orders_and_components(self):
        for kind in ('file', 'symlink'):
            for component in ('core', 'cli'):
                parent = record('parent', kind, component=component, target='elsewhere' if kind == 'symlink' else None)
                child = record('parent/child/grandchild')
                for order in ((parent, child), (child, parent)):
                    with self.subTest(kind=kind, component=component, reverse=order[0] is child):
                        self.configure(''.join(call(fields) for fields in order), expect=False)

    def test_directory_ancestor_and_similar_names_do_not_conflict(self):
        declarations = [record('dir', component='core'), record('dir/file', 'file', component='cli'),
                        record('direct', 'file'), record('dir2', 'symlink', target='elsewhere')]
        for order in (declarations, list(reversed(declarations))):
            project = self.configure(''.join(call(fields) for fields in order))
            self.assertEqual(set(self.catalog(project.build, 'cli')), {'dir/file'})
            self.assertEqual(set(self.catalog(project.build)), {'dir', 'direct', 'dir2'})

    def test_record_count_is_bounded(self):
        body = ('foreach(number RANGE 0 16384)\n'
                'darling_declare_guest_metadata(PATH "entry-${number}" TYPE file UID 0 GID 0 MODE 0644 COMPONENT core)\n'
                'endforeach()\n')
        project = self.configure(body, expect=False)
        self.assertIn('at most 16384 records', project.result.stdout)

    def test_component_count_matches_reader_bound(self):
        body = ('foreach(number RANGE 0 127)\n'
                'darling_declare_guest_metadata(PATH "entry-${number}" TYPE file UID 0 GID 0 MODE 0644 COMPONENT "part-${number}")\n'
                'endforeach()\n')
        project = self.configure(body)
        self.assertEqual(len((project.build / 'guest-metadata/generation.manifest').read_text().splitlines()), 129)
        rejected = self.configure(body + call(record('one-too-many', component='extra')), expect=False)
        self.assertIn('at most 128 component catalogs', rejected.result.stdout)

    def test_finalization_is_once_and_before_no_later_declarations(self):
        self.configure(call(record()) + 'darling_install_guest_metadata_declarations()\n', expect=False)
        self.configure('darling_install_guest_metadata_declarations()\n' + call(record()), finalize=False, expect=False)
        self.configure('darling_install_guest_metadata_declarations(extra)\n', finalize=False, expect=False)

    def test_no_declarations_produces_no_catalog_or_install_rule(self):
        project = self.configure('')
        self.assertFalse((project.build / 'guest-metadata').exists())
        self.assertFalse((self.install(project) / 'share/darling/guest-metadata').exists())


if __name__ == '__main__':
    if not shutil.which(CMAKE):
        print('BLOCKED: a native CMake executable is required', flush=True)
        raise SystemExit(2)
    unittest.main()
