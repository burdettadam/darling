#!/usr/bin/env python3
"""Exercise explicit library policy against actual private CMake installations."""
import importlib.util
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import stat
import sys
import unittest


sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
# A test-only source selector permits an exact archived predecessor comparison.
# The installation harness and API controls still use the current modules.
SOURCE_ROOT = Path(os.environ.get('DARLING_LIBRARY_INSTALL_SOURCE_ROOT', ROOT)).resolve()
SOURCE_BUILD = (SOURCE_ROOT / 'src/CMakeLists.txt').read_text()
# The selected root now replaces the local shim with the public Bonjour client.
# Archived predecessor comparisons retain their actual local shim producer.
DNSSD_PRODUCER = ('external/mDNSResponder' if re.search(
    r'(?m)^darling_add_unit\(core external/mDNSResponder\)', SOURCE_BUILD)
    else 'lib/system/dnssd')
DNSSD_SOURCE = Path(os.environ.get('DARLING_DNSSD_SOURCE_ROOT',
                                 SOURCE_ROOT / 'src' / DNSSD_PRODUCER)).resolve()
# Archived predecessors lack the optional producer. The fixture selects its
# discovery result explicitly instead of depending on the test host's libtasn1.
HAS_TASN1_PRODUCER = 'wrap_elf(entitlements_tasn1 ' in (
    SOURCE_ROOT / 'src/native/CMakeLists.txt').read_text()
TASN1_PATH = 'usr/lib/native/libentitlements_tasn1.dylib'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


declarations = load('installed_library_fixture', ROOT / 'tests/guest-metadata-declarations.py')
envelope = load('installed_library_envelope', ROOT / 'tools/install/complete-image-envelope.py')
literal = declarations.literal

# Public project policy expected independently of the native install census.
# Fields: source directory, selected component, target, installed filename, directory.
LIBRARIES = (
    ('duct/src', 'core', 'system_duct', 'libsystem_duct.dylib', 'usr/lib/system'),
    ('launchd/liblaunch', 'core', 'launch', 'liblaunch.dylib', 'usr/lib/system'),
    ('lib/libdiskunlock', 'core', 'DiskUnlock', 'libDiskUnlock.dylib', 'usr/lib'),
    (DNSSD_PRODUCER, 'core', 'system_dnssd', 'libsystem_dnssd.dylib', 'usr/lib/system'),
    ('libcache', 'core', 'libcache', 'libcache.dylib', 'usr/lib/system'),
    ('libgcc', 'core', 'gcc_s', 'libgcc_s.1.dylib', 'usr/lib'),
    ('libm', 'core', 'system_m', 'libsystem_m.dylib', 'usr/lib/system'),
    ('libsystem_coreservices', 'core', 'system_coreservices', 'libsystem_coreservices.dylib', 'usr/lib/system'),
    ('libsystem_featureflags', 'core', 'system_featureflags', 'libsystem_featureflags.dylib', 'usr/lib/system'),
    ('networkextension', 'core', 'system_networkextension', 'libsystem_networkextension.dylib', 'usr/lib/system'),
    ('quarantine', 'core', 'system_quarantine', 'libquarantine.dylib', 'usr/lib/system'),
    ('sandbox', 'core', 'system_sandbox', 'libsystem_sandbox.dylib', 'usr/lib/system'),
    ('libScreenReader', 'cli', 'ScreenReader', 'libScreenReader.dylib', 'usr/lib'),
    ('libquit', 'cli', 'quit', 'libquit.dylib', 'usr/lib'),
    ('libsysmon', 'cli', 'sysmon', 'libsysmon.dylib', 'usr/lib'),
    ('xcselect', 'cli', 'xcselect', 'libxcselect.dylib', 'usr/lib'),
    ('xtrace', 'cli', 'xtracelib', 'libxtrace.dylib', 'usr/lib/darling'),
    ('libDiagnosticMessagesClient', 'cli_gui_common', 'DiagnosticMessagesClient', 'libDiagnosticMessagesClient.dylib', 'usr/lib'),
    ('libIOReport', 'cli_gui_common', 'IOReport', 'libIOReport.dylib', 'usr/lib'),
    ('libLaunchServicesSupport', 'cli_gui_common', 'LaunchServicesSupport', 'libLaunchServicesSupport.dylib', 'usr/lib'),
    ('libMobileGestalt', 'cli_gui_common', 'MobileGestalt', 'libMobileGestalt.dylib', 'usr/lib'),
    ('libcompression', 'cli_gui_common', 'compression', 'libcompression.dylib', 'usr/lib'),
    ('libpmenergy', 'cli_gui_common', 'pmenergy', 'libpmenergy.dylib', 'usr/lib'),
    ('libpmenergy', 'cli_gui_common', 'pmsample', 'libpmsample.dylib', 'usr/lib'),
    ('libsandbox', 'cli_gui_common', 'sandbox_not_system', 'libsandbox.1.dylib', 'usr/lib'),
    ('libsystemstats', 'cli_gui_common', 'systemstats', 'libsystemstats.dylib', 'usr/lib'),
)
ALIASES = {
    'core': ('usr/lib/libgcc_s.dylib', 'libgcc_s.1.dylib'),
    'cli_gui_common': ('usr/lib/libsandbox.dylib', 'libsandbox.1.dylib'),
}


def commands(source, name):
    """Read complete literal source commands, including their actual arguments."""
    result = []
    for match in re.finditer(r'(?m)^[ \t]*' + re.escape(name) + r'\s*\(', source):
        start = source.index('(', match.start())
        depth, quoted, escaped = 1, False, False
        end = start + 1
        while depth:
            char = source[end]
            if escaped:
                escaped = False
            elif char == '\\' and quoted:
                escaped = True
            elif char == '"':
                quoted = not quoted
            elif not quoted:
                if char == '(':
                    depth += 1
                elif char == ')':
                    depth -= 1
            end += 1
        result.append(source[match.start():end].strip())
    return result


class InstalledLibraryMetadata(unittest.TestCase):
    def setUp(self):
        self.fixture = declarations.GuestMetadataDeclarations()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def prelude(self):
        # Substitute only the Mach-O compile/link graph. Actual target installs,
        # producer OUTPUT_NAME assignments, aliases and catalogs remain in use.
        return ('enable_language(C)\n'
                'set(CMAKE_MODULE_PATH ' + literal(ROOT / 'cmake') + ')\n'
                'include(darling_install_library)\ninclude(InstallSymlink)\n'
                'file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/fixture.c" "int fixture_library(void) { return 7; }\\n")\n'
                'function(add_darling_library target)\n'
                'set(sources ${ARGN})\nlist(REMOVE_ITEM sources SHARED)\n'
                'if(NOT sources)\nset(sources "${CMAKE_CURRENT_BINARY_DIR}/fixture.c")\nendif()\n'
                'add_library(${target} SHARED ${sources})\n'
                'set_target_properties(${target} PROPERTIES PREFIX lib SUFFIX .dylib NO_SONAME TRUE)\n'
                'endfunction()\nfunction(make_fat)\nendfunction()\n')

    def configure(self, body, **options):
        return self.fixture.configure(self.prelude() + body, minimum='3.14', **options)

    def declaration(self, path, kind='directory', component='core', target=None):
        return declarations.call(declarations.record(path, kind, component=component,
                                                     mode='0777' if target is not None else '0755', target=target))

    def install_call(self, target='sample', name='libsample.dylib', directory='usr/lib', component='core'):
        return ('darling_install_guest_dylib(TARGET ' + literal(target) + ' NAME ' + literal(name)
                + ' DESTINATION ' + literal(directory) + ' COMPONENT ' + literal(component) + ')\n')

    def install_failure(self, project, message):
        stage = self.fixture.root / ('failed-install-' + str(self.fixture.installs))
        self.fixture.installs += 1
        environment = dict(os.environ, DESTDIR=str(stage))
        result = self.fixture.command(declarations.CMAKE, '-P', project.build / 'cmake_install.cmake', env=environment)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(message, ' '.join(result.stdout.split()))
        destination = stage / project.prefix.relative_to('/')
        self.assertFalse((destination / 'share/darling/guest-metadata/payloads.manifest').exists())
        return destination

    def root_layout(self):
        source = (SOURCE_ROOT / 'CMakeLists.txt').read_text()
        start = source.index('install(DIRECTORY DESTINATION libexec/darling/private)\n')
        end = source.index('\nadd_subdirectory(src)', start)
        return 'set(DARLING_ANDROID_HOST FALSE)\n' + source[start:end] + '\n'

    def directory_setup(self):
        # Exercise the root's actual integration lines. The archived predecessor
        # has no directory-owner include or invocation here. Architecture
        # admission and the optional PPC build graph are separate producers.
        source = (SOURCE_ROOT / 'CMakeLists.txt').read_text()
        start = re.search(r'(?m)^generate_architecture\(\)\n', source).end()
        hook = re.match(r'include\(darling_library_directories\)\n'
                        r'darling_install_guest_library_directories\(\)\n', source[start:])
        if hook is not None:
            return hook.group() + '\n'
        self.assertNotIn('darling_install_guest_library_directories()', source,
                         'the actual directory integration moved beyond the fixture boundary')
        return '\n'

    def dnssd_hook(self):
        start = SOURCE_BUILD.index('darling_add_unit(core external/mDNSResponder)\n')
        start += len('darling_add_unit(core external/mDNSResponder)\n')
        end = SOURCE_BUILD.index('darling_add_unit(core external/libsystem)\n', start)
        return SOURCE_BUILD[start:end] + '\n'

    def wrapper_prelude(self):
        # Keep wrap_elf's actual generated-source command. A tiny native wrapgen
        # writes compilable C instead of inspecting a host ELF library.
        generator = ('#include <stdio.h>\nint main(int argc, char **argv) {\n'
                     'if (argc < 3) return 2; FILE *f = fopen(argv[2], "w");\n'
                     'if (!f) return 3; fputs("int fixture_wrapper(void) { return 9; }\\n", f);\n'
                     'return fclose(f) ? 4 : 0; }\n')
        return ('include(' + literal(SOURCE_ROOT / 'cmake/wrap_elf.cmake') + ')\n'
                + self.prelude()  # Restore native build stand-ins after darling_lib is included.
                + 'file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/wrapgen.c" ' + literal(generator) + ')\n'
                'add_executable(wrapgen "${CMAKE_CURRENT_BINARY_DIR}/wrapgen.c")\n'
                'set_target_properties(wrapgen PROPERTIES RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/src/libelfloader/wrapgen")\n'
                'add_library(system INTERFACE)\n')

    def composition(self, *, cli=True, x86=True, macho=True, tasn1=True):
        body = (self.wrapper_prelude()
                + 'set(DARLING_BUILD_MACHO ' + ('ON' if macho else 'OFF') + ')\n'
                'set(TARGET_x86_64 ' + ('TRUE' if x86 else 'FALSE') + ')\n'
                'set(DARLING_ARCHS ' + ('x86_64' if x86 else 'arm64') + ')\n'
                'include(darling_parse_components)\n'
                'darling_parse_components(' + ('cli' if cli else 'core') + ')\n'
                + self.directory_setup() + self.root_layout())
        for producer in dict.fromkeys(row[0] for row in LIBRARIES):
            selected = [row for row in LIBRARIES if row[0] == producer]
            component = selected[0][1]
            if not macho or (component != 'core' and not cli):
                continue
            source = DNSSD_SOURCE if producer == DNSSD_PRODUCER else SOURCE_ROOT / 'src' / producer
            text = (source / 'CMakeLists.txt').read_text()
            targets = {row[2] for row in selected}
            body += 'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME ' + component + ')\n'
            if producer == 'xtrace':
                condition = re.search(r'(?m)^if\s*\((TARGET_x86_64|xtrace_archs)\)', text)
                self.assertIsNotNone(condition)
                if condition.group(1) == 'xtrace_archs':
                    selectors = commands(text, 'darling_archs')
                    self.assertEqual(len(selectors), 1)
                    body += ('include(' + literal(SOURCE_ROOT / 'cmake/architecture.cmake') + ')\n'
                             + selectors[0] + '\n')
                body += condition.group() + '\n'
            for target in sorted(targets):
                body += 'add_darling_library(' + target + ')\n'
            for command in commands(text, 'set_target_properties'):
                if 'OUTPUT_NAME' in command and any(re.search(r'\(\s*' + re.escape(t) + r'\s', command) for t in targets):
                    body += command + '\n'
            found = set()
            for command in commands(text, 'darling_install_guest_dylib'):
                target = re.search(r'\(\s*TARGET\s+(\S+)', command).group(1)
                self.assertIn(target, targets)
                found.add(target)
                body += command + '\n'
            for command in commands(text, 'install'):
                legacy = re.match(r'install\(TARGETS\s+(.+?)\s+DESTINATION\s+libexec/darling/usr/lib(?:[ /)]|$)', command)
                if legacy:
                    installed = set(legacy.group(1).split())
                    if producer == 'external/mDNSResponder' and installed == {'mdns'}:
                        # The private client belongs to the runtime library policy.
                        # Only system_dnssd is installed by this fixture.
                        self.assertEqual(command, 'install(TARGETS mdns DESTINATION libexec/darling/usr/lib)')
                        policy = (ROOT / 'cmake/darling_runtime_library_metadata.cmake').read_text()
                        self.assertIn('_darling_library(core external/mDNSResponder mdns libmdns.dylib)', policy)
                        continue
                    self.assertTrue(installed <= targets, command)
                    found |= installed
                    body += command + '\n'
            self.assertEqual(found, targets)
            if producer == 'external/mDNSResponder':
                # Its unchanged native TARGETS install remains the producer;
                # exercise the actual root policy hook after that install.
                body += self.dnssd_hook()
            # Only these two producers' aliases belong to the selected library
            # family. xcselect's neighboring compiler-shim aliases are separate
            # outputs, just like its neighboring programs and xtrace's script.
            if producer in ('libgcc', 'libsandbox'):
                for name in ('InstallSymlink', 'darling_declare_guest_metadata'):
                    for command in commands(text, name):
                        body += command + '\n'
            if producer == 'xtrace':
                body += 'endif()\n'
        if macho:
            native = (SOURCE_ROOT / 'src/native/CMakeLists.txt').read_text()
            # Keep the actual component selection and install owner. Extracting
            # just the call hid a missing core wrapper from this fixture.
            start = native.index('# libdbus ')
            end = native.index('if (COMPONENT_gui)', start)
            # The test wrapgen deliberately ignores the host ELF input. A
            # preselected absolute path exercises the actual CMake producer
            # deterministically; an empty defined variable suppresses discovery.
            if HAS_TASN1_PRODUCER:
                value = '/fixture/libtasn1.so.6' if tasn1 else ''
                body += 'set(ENTITLEMENTS_TASN1_LIBRARY ' + literal(value) + ')\n'
            body += native[start:end] + '\n'
        # An intermediate/library-only build target must not acquire a declaration.
        body += 'add_darling_library(uninstalled_firstpass)\n'
        return body

    def expected_libraries(self):
        result = {component: {} for component in ('core', 'cli', 'cli_gui_common')}
        for _, component, _, name, directory in LIBRARIES:
            path = directory + '/' + name
            result[component][path] = {'path': path, 'type': 'file', 'uid': 0, 'gid': 0, 'mode': '0755'}
        path = 'usr/lib/native/libdbus.dylib'
        result['core'][path] = {'path': path, 'type': 'file', 'uid': 0, 'gid': 0, 'mode': '0755'}
        if HAS_TASN1_PRODUCER:
            result['cli'][TASN1_PATH] = {'path': TASN1_PATH, 'type': 'file',
                                        'uid': 0, 'gid': 0, 'mode': '0755'}
        for component, (path, target) in ALIASES.items():
            result[component][path] = {'path': path, 'type': 'symlink', 'uid': 0, 'gid': 0,
                                       'mode': '0777', 'target': target}
        for path in ('usr/lib', 'usr/lib/system', 'usr/lib/darling', 'usr/lib/native'):
            result['core'][path] = {'path': path, 'type': 'directory', 'uid': 0, 'gid': 0, 'mode': '0755'}
        return result

    def test_actual_producer_installs_preserve_payloads_components_and_explicit_policy(self):
        self.assertNotEqual(os.geteuid(), 0, 'this fixture requires an ordinary native installer')
        project = self.configure(self.composition())
        self.fixture.build(project)
        self.assertTrue((project.build / 'dbus.c').is_file())
        expected = self.expected_libraries()
        file_bytes = {}
        for rows in expected.values():
            for path, entry in rows.items():
                if entry['type'] == 'file':
                    source = project.build / Path(path).name
                    file_bytes[path] = source.read_bytes()
                    source.chmod(0o600)  # Never a guest-mode input.
        for component in (None, 'core', 'cli', 'cli_gui_common'):
            with self.subTest(component=component):
                destination = self.fixture.install(project, component)
                lower = destination / 'libexec/darling'
                selected = set(expected) if component is None else {component}
                # First prove predecessor/current installation behavior itself.
                for owner, rows in expected.items():
                    for path, entry in rows.items():
                        native_path = lower / path
                        if owner not in selected:
                            if entry['type'] in ('file', 'symlink'):
                                self.assertFalse(native_path.exists() or native_path.is_symlink())
                            continue
                        observed = native_path.lstat()
                        # The external Bonjour producer uses CMake's ordinary
                        # shared-library install permissions, unlike the old
                        # explicit-mode shim helper. Guest mode 0755 remains authored
                        # independently and is checked against the catalog below.
                        native_mode = (0o644 if DNSSD_PRODUCER == 'external/mDNSResponder'
                                       and path == 'usr/lib/system/libsystem_dnssd.dylib'
                                       else int(entry['mode'], 8))
                        self.assertEqual(stat.S_IMODE(observed.st_mode), native_mode, path)
                        self.assertEqual((observed.st_uid, observed.st_gid), (os.getuid(), os.getgid()))
                        if entry['type'] == 'file':
                            self.assertTrue(stat.S_ISREG(observed.st_mode))
                            self.assertEqual(native_path.read_bytes(), file_bytes[path])
                        elif entry['type'] == 'symlink':
                            self.assertTrue(stat.S_ISLNK(observed.st_mode))
                            self.assertEqual(os.readlink(native_path), entry['target'])
                        else:
                            self.assertTrue(stat.S_ISDIR(observed.st_mode))
                metadata = destination / 'share/darling/guest-metadata'
                self.assertEqual({p.stem for p in metadata.glob('*.json')}, selected)
                counts = {'core': 60, 'cli': 5 + int(HAS_TASN1_PRODUCER), 'cli_gui_common': 10}
                for owner in selected:
                    entries = self.fixture.catalog(destination, owner, installed=True)
                    self.assertEqual(len(entries), counts[owner])
                    for path, entry in expected[owner].items():
                        self.assertEqual(entries.get(path), entry, path)
                    self.assertFalse(any('firstpass' in path for path in entries))
                self.assertEqual((metadata / 'generation.manifest').exists(), component is None)
                self.assertFalse((metadata / 'payloads.manifest').exists())
                self.assertFalse((lower / 'usr/lib/libuninstalled_firstpass.dylib').exists())
                self.assertFalse((lower / 'usr/bin/xtrace').exists())  # Adjacent script is outside this fixture.
                self.assertFalse((lower / 'usr/bin/cc').is_symlink())
                self.assertFalse((lower / 'usr/bin/c++').is_symlink())

    def test_configuration_and_late_output_name_changes_fail_before_installation(self):
        for before in (True, False):
            with self.subTest(before=before):
                change = 'set_target_properties(sample PROPERTIES OUTPUT_NAME changed)\n'
                body = 'add_darling_library(sample)\n' + (change if before else '') + self.install_call() + ('' if before else change)
                project = self.configure(body)
                self.fixture.build(project)
                destination = self.install_failure(project, 'final filename differs from explicit NAME')
                self.assertFalse((destination / 'libexec/darling/usr/lib').exists())
        for config, success in (('Release', True), ('Debug', False)):
            with self.subTest(config=config):
                body = ('set(CMAKE_BUILD_TYPE ' + config + ')\nadd_darling_library(sample)\n'
                        + self.install_call() + 'set_target_properties(sample PROPERTIES DEBUG_POSTFIX _debug)\n')
                project = self.configure(body)
                self.fixture.build(project)
                if success:
                    destination = self.fixture.install(project, 'core')
                    self.assertTrue((destination / 'libexec/darling/usr/lib/libsample.dylib').is_file())
                else:
                    destination = self.install_failure(project, 'final filename differs from explicit NAME')
                    self.assertFalse((destination / 'libexec/darling/usr/lib').exists())

    def test_version_chains_are_rejected_initially_and_after_the_call(self):
        for property_name in ('VERSION', 'SOVERSION'):
            for value in ('1.2', '0'):
                with self.subTest(property=property_name, value=value):
                    self.configure('add_darling_library(sample)\nset_target_properties(sample PROPERTIES '
                                   + property_name + ' ' + value + ')\n' + self.install_call(), expect=False,
                                   error_prefix='Guest library installation:')
            with self.subTest(late=property_name):
                project = self.configure('add_darling_library(sample)\n' + self.install_call()
                                         + 'set_target_properties(sample PROPERTIES ' + property_name + ' 1)\n')
                self.fixture.build(project)
                destination = self.install_failure(project, 'needs a separately authored installation')
                self.assertFalse((destination / 'libexec/darling/usr/lib').exists())

    def test_attached_files_and_bundle_or_excluded_targets_are_rejected(self):
        for property_name in ('PUBLIC_HEADER', 'PRIVATE_HEADER', 'RESOURCE', 'FRAMEWORK', 'BUNDLE', 'EXCLUDE_FROM_ALL'):
            with self.subTest(property=property_name):
                value = 'TRUE' if property_name in ('FRAMEWORK', 'BUNDLE', 'EXCLUDE_FROM_ALL') else '${CMAKE_CURRENT_BINARY_DIR}/extra.h'
                self.configure('add_darling_library(sample)\n'
                               'file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/extra.h" "extra")\n'
                               'set_target_properties(sample PROPERTIES ' + property_name + ' "' + value + '")\n'
                               + self.install_call(), expect=False, error_prefix='Guest library installation:')
        for property_name in ('PUBLIC_HEADER', 'PRIVATE_HEADER', 'RESOURCE'):
            with self.subTest(late=property_name):
                project = self.configure('add_darling_library(sample)\n' + self.install_call()
                                         + 'file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/extra.h" "extra")\n'
                                         'set_target_properties(sample PROPERTIES ' + property_name
                                         + ' "${CMAKE_CURRENT_BINARY_DIR}/extra.h")\n')
                self.fixture.build(project)
                destination = self.install_failure(project, 'final ' + property_name)
                self.assertFalse((destination / 'libexec/darling').exists())
                self.assertFalse((destination / 'include').exists())

    def test_only_real_shared_targets_are_accepted(self):
        for setup, target in (
                ('', 'absent'),
                ('add_library(sample STATIC "${CMAKE_CURRENT_BINARY_DIR}/fixture.c")\n', 'sample'),
                ('add_library(sample MODULE "${CMAKE_CURRENT_BINARY_DIR}/fixture.c")\n', 'sample'),
                ('add_library(sample SHARED IMPORTED)\n', 'sample'),
                ('add_darling_library(original)\nadd_library(sample ALIAS original)\n', 'sample')):
            with self.subTest(setup=setup):
                self.configure(setup + self.install_call(target=target), expect=False,
                               error_prefix='Guest library installation:')

    def test_explicit_argument_parser_and_shared_path_component_validation(self):
        invalid = (
            'TARGET sample NAME libsample.dylib DESTINATION usr/lib',
            'TARGET sample NAME libsample.dylib DESTINATION usr/lib COMPONENT',
            'TARGET sample NAME libsample.dylib DESTINATION usr/lib COMPONENT core COMPONENT cli',
            'TARGET sample NAME libsample.dylib DESTINATION usr/lib COMPONENT core OPTIONAL TRUE',
            'TARGET sample NAME "lib$<CONFIG>.dylib" DESTINATION usr/lib COMPONENT core',
            'TARGET sample NAME "libbad;name.dylib" DESTINATION usr/lib COMPONENT core',
            'TARGET sample NAME "nested/libsample.dylib" DESTINATION usr/lib COMPONENT core',
            'TARGET sample NAME libsample.dylib DESTINATION /usr/lib COMPONENT core',
            'TARGET sample NAME libsample.dylib DESTINATION "usr/lib/../lib" COMPONENT core',
            'TARGET sample NAME libsample.dylib DESTINATION usr/lib/ COMPONENT core',
            'TARGET sample NAME libsample.dylib DESTINATION usr/lib COMPONENT OFF',
        )
        for arguments in invalid:
            with self.subTest(arguments=arguments):
                self.configure('add_darling_library(sample)\ndarling_install_guest_dylib(' + arguments + ')\n',
                               expect=False, error_prefix='Guest ')

    def test_global_duplicates_and_non_directory_ancestors_remain_errors(self):
        first = self.install_call()
        for body in (first + first,
                     first + self.install_call(component='cli'),
                     self.declaration('usr/lib', 'symlink', target='elsewhere') + first,
                     first + self.declaration('usr/lib', 'symlink', target='elsewhere'),
                     self.declaration('usr/lib/libsample.dylib', component='cli') + first,
                     first + self.declaration('usr/lib/libsample.dylib', component='cli')):
            with self.subTest(body=body):
                self.configure('add_darling_library(sample)\n' + body, expect=False)

    def test_explicit_component_is_independent_of_ambient_default(self):
        body = ('set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME ambient)\nadd_darling_library(sample)\n'
                + self.install_call(component='chosen'))
        project = self.configure(body)
        self.fixture.build(project)
        selected = self.fixture.install(project, 'chosen')
        entries = self.fixture.catalog(selected, 'chosen', installed=True)
        self.assertEqual(set(entries), {'usr/lib/libsample.dylib'})
        self.assertTrue((selected / 'libexec/darling/usr/lib/libsample.dylib').is_file())
        unselected = self.fixture.install(project, 'ambient')
        self.assertFalse(unselected.exists())

    def test_library_subdirectory_with_313_policies_evaluates_final_guards(self):
        # Real producers still call cmake_minimum_required(VERSION 3.13).
        # The generated guards must work even when CMP0087 is unset there.
        self.fixture.root = self.fixture.root / 'build fixtures with spaces'
        self.fixture.root.mkdir()
        for minimum, reset in (('3.13', False), ('3.14', True)):
            for mismatch in (False, True):
                with self.subTest(minimum=minimum, reset=reset, mismatch=mismatch):
                    body = self.prelude() + 'add_darling_library(sample)\n' + self.install_call()
                    if reset:
                        body += 'cmake_minimum_required(VERSION 3.13)\n'
                    if mismatch:
                        body += 'set_target_properties(sample PROPERTIES OUTPUT_NAME changed)\n'
                    project = self.fixture.configure(body, minimum=minimum)
                    self.fixture.build(project)
                    if mismatch:
                        destination = self.install_failure(project, 'final filename differs from explicit NAME')
                        self.assertFalse((destination / 'libexec/darling').exists())
                    else:
                        destination = self.fixture.install(project, 'core')
                        self.assertTrue((destination / 'libexec/darling/usr/lib/libsample.dylib').is_file())
                        self.assertEqual(set(self.fixture.catalog(destination, 'core', installed=True)), {'usr/lib/libsample.dylib'})

    def test_unknown_or_path_like_install_configurations_refuse_before_copying(self):
        project = self.configure('set(CMAKE_BUILD_TYPE Release)\nadd_darling_library(sample)\n'
                                 + self.install_call())
        self.fixture.build(project)
        for configuration in ('Unknown', '../Release', 'Release;Debug', 'Release"quoted'):
            with self.subTest(configuration=configuration):
                self.fixture.installs += 1
                stage = self.fixture.root / ('unknown-config-' + str(self.fixture.installs))
                result = self.fixture.command(declarations.CMAKE, '-DCMAKE_INSTALL_CONFIG_NAME=' + configuration,
                                              '-P', project.build / 'cmake_install.cmake',
                                              env=dict(os.environ, DESTDIR=str(stage)))
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn('selected configuration has no authored guard', ' '.join(result.stdout.split()))
                self.assertFalse((stage / project.prefix.relative_to('/') / 'libexec/darling').exists())

    def test_directory_selection_uses_one_explicit_core_and_native_owner(self):
        for component, macho in (('core', True), ('cli', True), ('gui', True), ('iokitd', True), ('cli', False)):
            with self.subTest(component=component, macho=macho):
                body = ('set(DARLING_BUILD_MACHO ' + ('ON' if macho else 'OFF') + ')\n'
                        'include(darling_parse_components)\ndarling_parse_components(' + component + ')\n'
                        'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME ambient)\n' + self.directory_setup())
                project = self.configure(body)
                destination = self.fixture.install(project)
                catalogs = {p.stem for p in (destination / 'share/darling/guest-metadata').glob('*.json')}
                expected = {'core'} if macho else set()
                self.assertEqual(catalogs, expected)
                if macho:
                    core = self.fixture.catalog(destination, 'core', installed=True)
                    self.assertEqual(set(core), {'usr/lib', 'usr/lib/system', 'usr/lib/darling', 'usr/lib/native'})
                    for owner in catalogs:
                        for path, entry in self.fixture.catalog(destination, owner, installed=True).items():
                            self.assertEqual((entry['uid'], entry['gid'], entry['mode']), (0, 0, '0755'))
                            self.assertEqual(stat.S_IMODE((destination / 'libexec/darling' / path).stat().st_mode), 0o755)

    def test_directory_producer_does_not_deduplicate_foreign_or_repeated_owners(self):
        setup = ('set(DARLING_BUILD_MACHO ON)\ninclude(darling_library_directories)\n')
        call = 'darling_install_guest_library_directories()\n'
        foreign = self.declaration('usr/lib', component='foreign')
        for body in (call + call, foreign + call, call + foreign):
            with self.subTest(body=body):
                self.configure(setup + body, expect=False)

    def test_actual_macho_cli_and_xtrace_selection_leave_no_unselected_entries(self):
        for cli, x86, macho, count in ((False, True, True, 60), (True, False, True, 74), (True, True, False, 42)):
            with self.subTest(cli=cli, x86=x86, macho=macho):
                project = self.configure(self.composition(cli=cli, x86=x86, macho=macho))
                all_entries = {}
                for catalog in (project.build / 'guest-metadata').glob('*.json'):
                    all_entries.update(self.fixture.catalog(project.build, catalog.stem))
                self.assertEqual(len(all_entries), count + int(HAS_TASN1_PRODUCER and cli and macho))
                self.assertEqual('usr/lib/darling/libxtrace.dylib' in all_entries, cli and x86 and macho)
                self.assertEqual('usr/lib/native/libdbus.dylib' in all_entries, macho)
                self.assertEqual(TASN1_PATH in all_entries, HAS_TASN1_PRODUCER and cli and macho)
                if macho and not cli:
                    self.fixture.build(project)
                    destination = self.fixture.install(project, 'core')
                    self.assertTrue((destination / 'libexec/darling/usr/lib/native/libdbus.dylib').is_file())

    def test_missing_optional_tasn1_does_not_install_or_declare_a_wrapper(self):
        if not HAS_TASN1_PRODUCER:
            self.skipTest('archived predecessor has no optional libtasn1 producer')
        project = self.configure(self.composition(tasn1=False))
        self.fixture.build(project)
        destination = self.fixture.install(project)
        self.assertFalse((destination / 'libexec/darling' / TASN1_PATH).exists())
        self.assertFalse((project.build / 'entitlements_tasn1.c').exists())
        self.assertNotIn(TASN1_PATH, self.fixture.catalog(destination, 'cli', installed=True))
        self.assertEqual(len(self.fixture.catalog(destination, 'cli', installed=True)), 5)

    def test_runtime_declarations_follow_installing_units(self):
        source = (ROOT / 'src/CMakeLists.txt').read_text()
        hook = ('include(darling_runtime_file_metadata)\n'
                'darling_declare_runtime_file_metadata()\n')
        self.assertIn('darling_add_unit(libdispatch external/libdispatch)\n' + hook, source)
        # The external producers install the native files. Supply only their
        # target names here to exercise the actual component declaration hook.
        core_targets = ('system_loader system coretls bsm.0 edit icucore ncurses objc resolv-darwin z '
                   'commonCrypto compiler_rt system_copyfile corecrypto system_dyld keymgr '
                   'removefile system_asl system_blocks system_c system_configuration '
                   'system_coretls system_darwin system_eligibility system_info system_kernel '
                   'system_malloc system_notify platform system_pthread system_trace unwind xpc')
        base = 'set(DARLING_BUILD_MACHO ON)\nset(DARLING_CROSS_BUILD ON)\n'
        project = self.configure(base + 'foreach(t IN ITEMS ' + core_targets +
                                 ' cxxabi cxx libdispatch_shared)\nadd_custom_target(${t})\nendforeach()\n' + hook)
        entries = self.fixture.catalog(project.build)
        self.assertEqual(len(entries), 36)
        self.assertTrue({'usr/lib/dyld', 'usr/lib/libSystem.B.dylib', 'usr/lib/libcoretls.dylib',
                         'usr/lib/system/libsystem_kernel.dylib'} <= entries.keys())
        for path, entry in entries.items():
            self.assertEqual(entry, {'path': path, 'type': 'file', 'uid': 0, 'gid': 0, 'mode': '0755'})
        partial = self.configure(base + 'set(DARLING_SKIP_UNITS core libcxx)\n'
                                 'set(DARLING_PREBUILT_UNITS libcxxabi)\n'
                                 'add_custom_target(libdispatch_shared)\n' + hook)
        self.assertEqual(set(self.fixture.catalog(partial.build)), {'usr/lib/system/libdispatch.dylib'})
        # Cross-check ordinary target names against the four pinned installers.
        # Renamed programs, scripts and literal aliases are separate contracts.
        programs = {
            'shell_cmds': {'bin/test'},
            'text_cmds': set(),
            'file_cmds': {'usr/bin/install', 'bin/zdiff', 'bin/zmore', 'bin/znew',
                          'bin/zforce', 'bin/gzexe', 'usr/bin/base64', 'bin/shar'},
            'misc_cmds': set(),
        }
        targets = {'test-bin', 'install-bin'}
        for unit, paths in programs.items():
            producer = (ROOT / 'src/external' / unit / 'CMakeLists.txt').read_text()
            for call in commands(producer, 'install'):
                if not call.startswith('install(TARGETS '):
                    continue
                names, destination = call[len('install(TARGETS '):-1].split('DESTINATION', 1)
                directory = destination.split()[0]
                self.assertTrue(directory.startswith('libexec/darling/'))
                targets.update(names.split())
                paths.update(directory[len('libexec/darling/'):] + '/' + name for name in names.split())
        shell_links = {'usr/bin/od': 'hexdump', 'usr/bin/groups': 'id', 'usr/bin/whoami': 'id'}
        file_links = {'usr/bin/chgrp': '../sbin/chown', 'bin/unlink': 'rm', 'bin/readlink': 'stat',
                      'usr/bin/stat': '../../bin/stat', 'usr/bin/gunzip': 'gzip', 'usr/bin/gzcat': 'gzip',
                      'usr/bin/zcat': 'gzip', 'usr/bin/zcmp': 'zdiff', 'usr/bin/zmore': 'zless'}
        readonly = ('akm env group krb5 launchd localauthentication mount nologin ntlm '
                    'opendirectory rootok sacl self smartcard tid uwtmp').split()
        modules = {'pam_' + name: '0444' for name in readonly}
        modules.update(pam_deny='0644', pam_permit='0644')
        shared = {'energytrace': 'libenergytrace', 'libkxld': 'system/libkxld',
                  'sqlite3': 'libsqlite3.0', 'xar': 'libxar.1', 'xml2': 'libxml2.2', 'pam.2': 'libpam.2'}
        common_targets = ('foreach(t IN ITEMS ' + ' '.join([*shared, *modules]) + ')\n'
                          'add_custom_target(${t})\nendforeach()\n')
        components = (common_targets + 'set(COMPONENT_system ON)\nset(COMPONENT_cli ON)\n'
                      'set(DARLING_SKIP_UNITS core libcxx libcxxabi libdispatch)\n'
                      'foreach(t IN ITEMS bash util crypto46 ssl48 bz2 lzma ' + ' '.join(sorted(targets)) + ')\n'
                      'add_custom_target(${t})\nendforeach()\n')
        # The native linker is declared beside the ld64 producer, outside
        # the Mach-O runtime hook. Exercise its actual target guard as well.
        start = source.index('if (NOT TARGET "${APPLE_TARGET_TRIPLET_PRIMARY}-ld")')
        linker = source[start:source.index('add_subdirectory(external/cctools-port/cctools/ar)', start)]
        selected = self.configure(base + components + 'set(DARLING_CROSS_BUILD OFF)\n'
                                  'set(APPLE_TARGET_TRIPLET_PRIMARY fixture)\nadd_custom_target(fixture-ld)\n' + hook + linker)
        self.assertEqual(set(self.fixture.catalog(selected.build, 'core_native')),
                         {'Library/Developer/DarlingCLT/usr/bin/ld'})
        system = self.fixture.catalog(selected.build, 'system')
        cli = self.fixture.catalog(selected.build, 'cli')
        system_libs = {'usr/lib/libcrypto.46.dylib', 'usr/lib/libssl.48.dylib',
                       'usr/lib/libbz2.1.0.dylib', 'usr/lib/liblzma.5.dylib'}
        self.assertEqual(set(system), system_libs | {'bin/bash', 'bin/sh'})
        files = {'usr/lib/libutil1.0.dylib'}.union(*programs.values())
        self.assertEqual(set(cli), files.union(shell_links, file_links))
        for path in files:
            self.assertEqual(cli[path], {'path': path, 'type': 'file', 'uid': 0, 'gid': 0, 'mode': '0755'})
        for path, target in {**shell_links, **file_links}.items():
            self.assertEqual(cli[path], {'path': path, 'type': 'symlink', 'target': target,
                                         'uid': 0, 'gid': 0, 'mode': '0777'})
        self.assertEqual(system['bin/sh']['target'], 'bash')
        self.assertEqual(cli['usr/bin/stat']['target'], '../../bin/stat')
        common = self.fixture.catalog(selected.build, 'cli_gui_common')
        libraries = {'usr/lib/' + name + '.dylib' for name in shared.values()}
        plugins = {'usr/lib/pam/' + name + '.so.2': mode for name, mode in modules.items()}
        self.assertEqual(set(common), libraries | set(plugins) | {'usr/lib/pam'})
        for path, entry in common.items():
            self.assertEqual(entry, {'type': 'directory' if path == 'usr/lib/pam' else 'file',
                                     'path': path, 'uid': 0, 'gid': 0, 'mode': plugins.get(path, '0755')})
        imported = self.configure(base + components + 'set(DARLING_PREBUILT_UNITS bash file_cmds security)\n' + hook)
        self.assertEqual(set(self.fixture.catalog(imported.build, 'system')), system_libs)
        self.assertEqual(set(self.fixture.catalog(imported.build, 'cli_gui_common')),
                         libraries - {'usr/lib/libpam.2.dylib'})
        self.assertEqual(set(self.fixture.catalog(imported.build, 'cli')),
                         (files - programs['file_cmds']).union(shell_links))
        skipped = self.configure(base + components + 'list(APPEND DARLING_SKIP_UNITS shell_cmds text_cmds misc_cmds)\n'
                                 + hook)
        self.assertEqual(set(self.fixture.catalog(skipped.build, 'cli')),
                         programs['file_cmds'].union(file_links, {'usr/lib/libutil1.0.dylib'}))
        gui = self.configure(base + common_targets + 'set(DARLING_SKIP_UNITS libcxx libcxxabi libdispatch)\n'
                             'set(COMPONENT_dev_gui_common ON)\nforeach(t IN ITEMS coretls_cfhelpers ' + core_targets + ')\n'
                             'add_custom_target(${t})\nendforeach()\n' + hook)
        self.assertEqual(set(self.fixture.catalog(gui.build, 'cli_gui_common')),
                         set(common) | {'usr/lib/libcoretls_cfhelpers.dylib'})
        self.configure(base + hook, expect=False, error_prefix='missing selected target system_loader')
        native = self.configure('set(DARLING_BUILD_MACHO OFF)\n' + hook)
        self.assertFalse(list((native.build / 'guest-metadata').glob('*.json')))

    def test_external_programs_require_the_selected_installer_and_target(self):
        hook = 'darling_declare_external_program_metadata()\n'
        self.assertIn(hook, (ROOT / 'src/CMakeLists.txt').read_text())
        body = ('include(darling_runtime_file_metadata)\n'
                'foreach(module IN ITEMS basic_cmds awk bc sqlite bzip2)\n'
                'file(MAKE_DIRECTORY external/${module})\n'
                'file(WRITE external/${module}/CMakeLists.txt "")\n'
                'add_subdirectory(external/${module})\nendforeach()\n'
                'foreach(t IN ITEMS mesg bc write awkexe)\n'
                'add_custom_target(${t})\nendforeach()\n'
                # A target exported by a prebuilt unit has no local installer.
                'add_executable(nc IMPORTED)\n')
        enabled = self.configure(body + 'add_custom_target(sqlite)\nadd_custom_target(bzip2)\n' + hook)
        cli = self.fixture.catalog(enabled.build, 'cli')
        self.assertEqual(set(cli), {'usr/bin/awk', 'usr/bin/mesg', 'usr/bin/bc',
                                    'usr/bin/dc', 'usr/bin/write'})
        self.assertEqual(cli['usr/bin/dc'], dict(path='usr/bin/dc', type='symlink', target='bc',
                                                 uid=0, gid=0, mode='0777'))
        groups = ROOT / 'src/external/files/System/Library/DirectoryServices/DefaultLocalDB/Default/groups'
        tty = plistlib.loads((groups / 'tty.plist').read_bytes())
        self.assertIn('tty', tty['name'])
        self.assertEqual(tty['gid'], ['4'])
        self.assertEqual(cli['usr/bin/write'], {'path': 'usr/bin/write', 'type': 'file',
                                               'uid': 0, 'gid': 4, 'mode': '2755'})
        for path, entry in cli.items():
            if path not in ('usr/bin/write', 'usr/bin/dc'):
                self.assertEqual((entry['type'], entry['uid'], entry['gid'], entry['mode']),
                                 ('file', 0, 0, '0755'))
        self.configure(body.replace('mesg bc write', 'mesg write') + hook,
                       expect=False, error_prefix='missing selected target bc')
        self.configure(body.replace('bc write awkexe', 'bc awkexe') + hook,
                       expect=False, error_prefix='missing selected target write')
        for component, path in [('system', 'bin/bzip2'), ('cli_gui_common', 'usr/bin/sqlite3')]:
            self.assertEqual(self.fixture.catalog(enabled.build, component), {
                path: {'path': path, 'uid': 0, 'gid': 0, 'type': 'file', 'mode': '0755'}})
        partial = self.configure(body + 'set(DARLING_NO_EXECUTABLES ON)\n' + hook)
        self.assertEqual(self.fixture.catalog(partial.build, 'cli'), cli)
        for component in ('system', 'cli_gui_common'):
            self.assertFalse((partial.build / 'guest-metadata' / (component + '.json')).exists())
        self.configure(body + 'add_custom_target(bzip2)\n' + hook, expect=False,
                       error_prefix='missing selected target sqlite')

    def test_shared_cli_libraries_follow_their_selected_producers(self):
        hook = 'include(darling_runtime_library_metadata)\ndarling_declare_runtime_library_metadata()\n'
        producers = (('libhvf', 'hvf'), ('libmis', 'mis'), ('libsysdiagnose', 'sysdiagnose'),
                     ('libarchive-xar', 'darling_xar_archive'))
        body = ''
        for directory, target in producers:
            body += (f'file(MAKE_DIRECTORY {directory})\n'
                     f'file(WRITE {directory}/CMakeLists.txt "")\n'
                     f'add_subdirectory({directory})\n')
            self.configure(body + hook, expect=False, error_prefix='missing selected target ' + target)
            body += f'add_custom_target({target})\n'
        result = self.configure(body + hook)
        common = self.fixture.catalog(result.build, 'cli_gui_common')
        for _, target in producers:
            path = 'usr/lib/lib' + target + '.dylib'
            self.assertEqual(common[path], dict(path=path, type='file', uid=0, gid=0, mode='0755'))
        self.assertFalse((result.build / 'guest-metadata/system.json').exists())

    def test_selected_runtime_libraries_keep_physical_paths_and_literal_links(self):
        hook = ('darling_declare_runtime_data_metadata()\ninclude(darling_runtime_library_metadata)\n'
                'darling_declare_runtime_library_metadata()\n'
                'include(darling_manual_metadata)\ndarling_declare_manual_metadata()\n')
        self.assertIn(hook, (ROOT / 'src/CMakeLists.txt').read_text())
        body = ('include(darling_runtime_file_metadata)\n'
                'foreach(module IN ITEMS libsystem bzip2 libiconv tcsh icu/darling)\n'
                'file(MAKE_DIRECTORY external/${module})\n'
                'file(WRITE external/${module}/CMakeLists.txt "")\n'
                'add_subdirectory(external/${module})\nendforeach()\n'
                'add_custom_target(iconv)\nadd_custom_target(iconv_tool)\n'
                'foreach(module IN ITEMS BIG5 DECHanyu DECKanji EUC EUCTW GBK2K HZ ISO2022 JOHAB MSKanji '
                'UES UTF1632 UTF7 UTF8 UTF8MAC VIQR ZW iconv_none iconv_std mapper_646 '
                'mapper_none mapper_serial mapper_parallel mapper_std mapper_zone)\n'
                'add_custom_target(libiconv_module_${module})\nendforeach()\n')
        self.configure(body + hook, expect=False, error_prefix='missing selected target system_containermanager')
        body += 'add_custom_target(system_containermanager)\n'
        self.configure(body + hook, expect=False, error_prefix='missing selected target charset')
        body += 'add_custom_target(charset)\n'
        selected = self.configure(body + hook)
        core = self.fixture.catalog(selected.build)
        system = self.fixture.catalog(selected.build, 'system')
        container = 'usr/lib/system/libsystem_containermanager.dylib'
        self.assertEqual(core[container], dict(path=container, type='file', uid=0, gid=0, mode='0755'))
        self.assertEqual(core['usr/lib/libc.dylib']['target'], 'libSystem.dylib')
        self.assertEqual(core['usr/lib/libSystem.dylib']['target'], 'libSystem.B.dylib')
        self.assertEqual(system['usr/bin/bzcat']['target'], '../../bin/bzip2')
        self.assertEqual(system['usr/lib/libiconv.dylib']['target'], 'libiconv.2.dylib')
        self.assertEqual(system['usr/lib/libiconv.2.dylib']['mode'], '0755')
        self.assertNotIn('usr/lib/charset.alias', system)
        for page in ('man1/mkcsmapper.1', 'man1/mkesdb.1', 'man3/iconv.3'):
            self.assertEqual(system['usr/share/man/' + page]['mode'], '0644')
        self.assertEqual(system['usr/bin/iconv']['mode'], '0755')
        tables = [v for k, v in system.items() if k.startswith('usr/share/i18n/') and v['type'] == 'file']
        self.assertEqual(len(tables), 700)
        self.assertTrue(all((v['uid'], v['gid'], v['mode']) == (0, 0, '0644') for v in tables))
        for name in ('esdb/esdb.dir.db', 'csmapper/mapper.dir', 'csmapper/APPLE/ARABIC%UCS.mps'):
            self.assertIn('usr/share/i18n/' + name, system)
        modules = [v for k, v in system.items() if k.startswith('usr/lib/i18n/')]
        self.assertEqual(len(modules), 25)
        self.assertTrue(all(v['mode'] == '0755' for v in modules))
        self.assertIn('usr/lib/i18n/libUTF8MAC.dylib', system)
        self.assertEqual(system['usr/share/local/ru_UA/LC_MESSAGES/tcsh.cat']['mode'], '0644')
        self.assertEqual(core['usr/share/icu/icudt78l.dat']['mode'], '0644')
        self.assertNotIn('usr/share/icu/icudt78b.dat', core)
        self.assertNotIn('usr/lib/swift', system)
        partial = self.configure(body + 'set(DARLING_NO_EXECUTABLES ON)\n' + hook)
        self.assertEqual(core.keys() - self.fixture.catalog(partial.build).keys(),
                         {'usr/share/icu', 'usr/share/icu/icudt78l.dat'})
        self.assertEqual(system.keys() - self.fixture.catalog(partial.build, 'system').keys(),
                         {'usr/bin/bzip2', 'usr/bin/bzcat', 'usr/bin/bunzip2'})

    def test_component_installers_preserve_commands_and_loadable_modules(self):
        # Leave install rules and plugin output names intact. Only the compiled
        # Mach-O payloads are replaced with small native files for this fixture.
        external = ROOT / 'src/external'
        body = ('set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME cli)\n'
                'file(WRITE "${CMAKE_BINARY_DIR}/main.c" "int main(void) { return 0; }\\n")\n')
        for unit, name in (('network_cmds', 'netstat'), ('network_cmds', 'ping'),
                           ('system_cmds', 'trace'), ('system_cmds', 'vifs')):
            source = (external / unit / (name + '.tproj') / 'CMakeLists.txt').read_text()
            body += 'add_executable(' + name + ' "${CMAKE_BINARY_DIR}/main.c")\n'
            body += ''.join(call + '\n' for call in commands(source, 'install') if 'TARGETS' in call)
        producer = (external / 'passwordserver_sasl/CMakeLists.txt').read_text()
        start = producer.index('function(add_sasl_plugin ')
        plugin_rules = producer[start:producer.index('endfunction()', start) + len('endfunction()')]
        plugin_rules += '\n' + '\n'.join(commands(producer, 'add_sasl_plugin')) + '\n'
        plugin_rules += '\n'.join(call for call in commands(producer, 'InstallSymlink')
                                  if '/usr/lib/sasl2/' in call)
        body += ('add_library(system INTERFACE)\nadd_custom_target(sasl)\n'
                 'function(add_darling_bundle target)\n'
                 'add_library(${target} SHARED "${CMAKE_BINARY_DIR}/fixture.c")\nendfunction()\n'
                 'file(MAKE_DIRECTORY external/passwordserver_sasl)\n'
                 'file(WRITE external/passwordserver_sasl/CMakeLists.txt ' + literal(plugin_rules) + ')\n'
                 'add_subdirectory(external/passwordserver_sasl)\n'
                 'include(darling_runtime_library_metadata)\ndarling_declare_runtime_library_metadata()\n')
        project = self.configure(body)
        self.fixture.build(project)
        stage = self.fixture.install(project, 'cli')
        tree = stage / 'libexec/darling'
        for path in ('sbin/ping', 'usr/sbin/netstat', 'usr/sbin/vifs', 'usr/bin/trace'):
            self.assertTrue((tree / path).is_file(), path)
        for path in ('sbin/netstat', 'usr/sbin/trace'):
            self.assertFalse(os.path.lexists(tree / path), path)
        plugins = tree / 'usr/lib/sasl2'
        catalog = self.fixture.catalog(stage, 'cli', installed=True)
        declared = {key for key in catalog if key.startswith('usr/lib/sasl2/')}
        self.assertEqual({str(p.relative_to(tree)) for p in plugins.iterdir()}, declared)
        for key in declared:
            entry = catalog[key]
            self.assertTrue((tree / key).is_file(), key)
            self.assertEqual((tree / key).is_symlink(), entry['type'] == 'symlink', key)
        alias = plugins / 'libgssapiv2.2.so'
        self.assertEqual(os.readlink(alias), 'libgssapiv2.2.0.18.so')
        self.assertTrue(alias.samefile(plugins / 'libgssapiv2.2.0.18.so'))
        self.assertFalse((plugins / 'libcrammd5.2.so').is_symlink())

    def test_shared_user_template_matches_installed_tree(self):
        self.assertIn('darling_declare_system_file_metadata()', SOURCE_BUILD)
        producer = SOURCE_ROOT / 'src/external/usertemplate'
        self.assertIn('chown -R root:admin', (producer / 'makefile').read_text())
        admin = (SOURCE_ROOT / 'src/external/files/System/Library/DirectoryServices'
                 / 'DefaultLocalDB/Default/groups/admin.plist')
        self.assertEqual(plistlib.loads(admin.read_bytes())['gid'], ['80'])
        project = self.configure(
            'file(COPY ' + literal(producer / 'CMakeLists.txt') + ' ' + literal(producer / 'Non_localized') +
            ' DESTINATION "${CMAKE_CURRENT_SOURCE_DIR}/external/usertemplate")\n'
            'add_subdirectory(external/usertemplate)\n'
            'include(darling_system_file_metadata)\ndarling_declare_system_file_metadata()\n')
        stage = self.fixture.install(project, 'core')
        catalog = self.fixture.catalog(stage, 'core', installed=True)
        tree = stage / 'libexec/darling'
        template = tree / 'System/Library/User Template'
        installed = [template, *template.rglob('*')]
        self.assertEqual(len(installed), 53)
        self.assertEqual(set(catalog), {str(p.relative_to(tree)) for p in installed})
        for path in installed:
            entry = catalog[str(path.relative_to(tree))]
            self.assertFalse(path.is_symlink())
            self.assertEqual((entry['uid'], entry['gid']), (0, 80))
            if path.is_dir():
                self.assertEqual((entry['type'], entry['mode']), ('directory', '0755'))
            else:
                self.assertEqual((entry['type'], entry['mode']), ('file', '0644'))
                original = producer / 'Non_localized' / path.relative_to(template)
                self.assertEqual(path.read_bytes(), original.read_bytes())

    def test_desktop_install_uses_only_desktop_var_trees(self):
        producer = SOURCE_ROOT / 'src/external/files'
        desktop = set()
        for name in ('hierarchy', 'hierarchy.not_sim', 'hierarchy.osx'):
            for line in (producer / name).read_text().splitlines():
                fields = line.split('\t')
                if len(fields) == 4:
                    desktop.add(fields[-1].rstrip('/'))
        project = self.configure(
            'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME system)\n'
            'add_subdirectory(' + literal(producer) + ' files)\n'
            'include(darling_guest_metadata)\n' + self.declaration('private', component='system'))
        tree = self.fixture.install(project, 'system') / 'libexec/darling'
        for name in ('private/var/mobile', 'private/var/frontrow', 'private/var/db/sysdiagnose'):
            self.assertTrue((producer / name / 'Makefile').is_file())
            self.assertFalse(any(p == name or p.startswith(name + '/') for p in desktop))
            self.assertFalse(os.path.lexists(tree / name), name)
        for name in ('private/var/root', 'private/var/db/appinstalld', 'private/var/db/diskimagesiod',
                     'private/var/db/installcoordinationd', 'private/var/db/CVMS'):
            self.assertIn(name, desktop)
            self.assertTrue((tree / name).is_dir(), name)
        for name in ('private/var/root/.forward', 'private/var/root/Library/.localized'):
            self.assertEqual((tree / name).read_bytes(), (producer / name).read_bytes())

    def test_system_files_follow_selected_producers_and_desktop_hierarchy(self):
        project = self.configure(
            'foreach(unit IN ITEMS files libtrace openpam system_cmds openssh crontabs)\n'
            'file(MAKE_DIRECTORY external/${unit})\n'
            'file(WRITE external/${unit}/CMakeLists.txt "")\n'
            'add_subdirectory(external/${unit})\nendforeach()\n'
            'file(MAKE_DIRECTORY external/man frameworks/DiskArbitration)\n'
            'file(WRITE frameworks/CMakeLists.txt "")\nadd_subdirectory(frameworks)\n'
            'include(darling_system_file_metadata)\ndarling_declare_system_file_metadata()\n')
        core, system, common, cli = (self.fixture.catalog(project.build, component)
                                     for component in ('core', 'system', 'cli_gui_common', 'cli'))
        self.assertIn('private/etc/asl', core)
        self.assertIn('private/etc/asl/com.apple.install', system)
        self.assertIn('private/etc/pam.d', common)
        self.assertIn('private/etc/pam.d/login', cli)
        self.assertIn('private/etc/pam.d/sshd', cli)
        self.assertEqual(cli['usr/bin/pagesize']['mode'], '0755')
        self.assertEqual(system['usr/sbin/periodic']['mode'], '0644')
        self.assertNotIn('usr/bin/apropos', cli)
        self.assertNotIn('usr/libexec/diskarbitrationd', common)
        self.assertNotIn('usr/bin/write', cli)
        self.assertNotIn('private/var/db/sysdiagnose', system)
        self.assertFalse(any(p.startswith(('private/var/mobile', 'private/var/frontrow')) for p in system))
        files = SOURCE_ROOT / 'src/external/files'
        hierarchy = {}
        for name in ('hierarchy.osx', 'hierarchy.not_sim'):
            for line in (files / name).read_text().splitlines():
                fields = line.split()
                if len(fields) == 4:
                    hierarchy[fields[3]] = fields[:3]
        for path in ('private/var/db/appinstalld', 'private/var/db/installcoordinationd',
                     'private/var/db/diskimagesiod', 'private/var/root/Library',
                     'private/var/root/Library/Preferences'):
            mode, user, group = hierarchy[path]
            entry = system[path]
            self.assertEqual((entry['type'], entry['mode'], entry['uid'], entry['gid']),
                             ('directory', mode, 0 if user == 'root' else int(user),
                              0 if group == 'wheel' else int(group)))

    def test_zsh_module_targets_and_swift_prebuilt_alias(self):
        source = (ROOT / 'src/external/zsh/CMakeLists.txt').read_text()
        modules = set()
        for call in commands(source, 'install'):
            if '${ZSH_MODULE_DIR}' in call:
                modules.update(re.findall(r'\bzmod_\w+', call))
        self.assertEqual(len(modules), 36)
        body = ('include(darling_runtime_library_metadata)\n'
                'foreach(module IN ITEMS swift zsh)\n'
                'file(MAKE_DIRECTORY external/${module})\n'
                'file(WRITE external/${module}/CMakeLists.txt "")\n'
                'add_subdirectory(external/${module})\nendforeach()\n'
                'foreach(t IN ITEMS swift_errno swiftWebKit ' + ' '.join(sorted(modules)) + ')\n'
                'add_custom_target(${t})\nendforeach()\ndarling_declare_runtime_library_metadata()\n')
        system = self.fixture.catalog(self.configure(body).build, 'system')
        overlays = ('Accelerate', 'QuartzCore', 'simd')
        self.assertEqual(len(system), 41 + 43 - len(overlays))
        for name in overlays:
            self.assertNotIn('usr/lib/swift/libswift' + name + '.dylib', system)
        # Check the full prebuilt set independently against the pinned producer.
        prebuilt = {p.name for p in (ROOT / 'src/external/swift').glob('*.dylib')}
        declared = {Path(p).name for p in system if p.startswith('usr/lib/swift/')}
        self.assertEqual(declared, prebuilt | {'libswift_errno.dylib', 'libswiftWebKit.dylib'})
        selected = ''.join('add_custom_target(swift' + name + ')\n' for name in overlays)
        enabled = self.fixture.catalog(self.configure(selected + body).build, 'system')
        self.assertEqual(set(enabled) - set(system),
                         {'usr/lib/swift/libswift' + name + '.dylib' for name in overlays})
        self.assertEqual(len(enabled), 41 + 43)
        for path in set(enabled) - set(system):
            self.assertEqual(enabled[path]['mode'], '0755')
        for subpath in ('param/private.so', 'net/tcp.so', 'net/socket.so', 'watch.so', 'zle.so'):
            self.assertEqual(system['usr/lib/zsh/5.9/zsh/' + subpath]['mode'], '0644')
        self.assertEqual(system['usr/lib/swift/libswiftCompatibilitySpan.dylib']['target'], 'libswiftCore.dylib')
        self.assertEqual(system['usr/lib/swift/libswiftCore.dylib']['type'], 'file')
        self.assertEqual(system['usr/lib/swift/libswiftWebKit.dylib']['mode'], '0755')

    def test_imported_core_does_not_declare_an_uninstalled_dnssd_client(self):
        if DNSSD_PRODUCER != 'external/mDNSResponder':
            self.skipTest('archived predecessor has no imported Bonjour producer')
        for selection in ('DARLING_PREBUILT_UNITS', 'DARLING_SKIP_UNITS'):
            with self.subTest(selection=selection):
                body = 'set(' + selection + ' core)\n' + self.dnssd_hook()
                project = self.configure(body)
                self.assertFalse(list((project.build / 'guest-metadata').glob('*.json')))

    def test_wrapper_ignores_static_archive_in_earlier_search_directory(self):
        body = self.wrapper_prelude() + """
set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME custom)
set(first "${CMAKE_CURRENT_BINARY_DIR}/static")
set(second "${CMAKE_CURRENT_BINARY_DIR}/shared")
file(WRITE "${first}/libwrapfixture.a" "")
file(WRITE "${second}/libwrapfixture.so" "")
set(CMAKE_LIBRARY_PATH "${first}" "${second}")
set(_WRAP_ELF_cached_PATH "${first}/libwrapfixture.a" CACHE FILEPATH "")
foreach(name IN ITEMS fresh cached)
    wrap_elf(${name} libwrapfixture.so)
    if(NOT _WRAP_ELF_${name}_PATH STREQUAL "${second}/libwrapfixture.so")
        message(FATAL_ERROR "Expected shared library, got ${_WRAP_ELF_${name}_PATH}")
    endif()
endforeach()
"""
        self.configure(body)

    def test_wrapper_custom_destination_and_generated_source_keep_component(self):
        body = (self.wrapper_prelude() + 'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME custom)\n'
                'wrap_elf(guest-wrapper unused.so "System/Library/Frameworks/Example.framework/Versions/A/Libraries")\n')
        project = self.configure(body)
        self.fixture.build(project)
        destination = self.fixture.install(project, 'custom')
        entries = self.fixture.catalog(destination, 'custom', installed=True)
        path = 'System/Library/Frameworks/Example.framework/Versions/A/Libraries/libguest-wrapper.dylib'
        self.assertEqual(entries[path], {'path': path, 'type': 'file', 'uid': 0, 'gid': 0, 'mode': '0755'})
        self.assertEqual((destination / 'libexec/darling' / path).read_bytes(),
                         (project.build / 'libguest-wrapper.dylib').read_bytes())
        self.assertTrue((project.build / 'guest-wrapper.c').is_file())

    def test_same_target_at_two_distinct_paths_does_not_infer_a_hard_link(self):
        body = ('add_darling_library(sample)\n' + self.install_call()
                + self.install_call(directory='usr/alternate'))
        project = self.configure(body)
        self.fixture.build(project)
        destination = self.fixture.install(project, 'core')
        lower = destination / 'libexec/darling'
        entries = self.fixture.catalog(destination, 'core', installed=True)
        self.assertEqual(set(entries), {'usr/lib/libsample.dylib', 'usr/alternate/libsample.dylib'})
        one, two = (lower / path for path in sorted(entries))
        self.assertEqual(one.read_bytes(), two.read_bytes())
        self.assertNotEqual((one.stat().st_dev, one.stat().st_ino), (two.stat().st_dev, two.stat().st_ino))

    def test_complete_private_library_fixture_requires_exact_namespace(self):
        body = (self.composition() + 'include(darling_complete_image)\n'
                'darling_install_guest_metadata_declarations()\n'
                'darling_generate_guest_image_declarations(ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755 '
                'COMPONENT core COMPONENT cli COMPONENT cli_gui_common)\n'
                'darling_install_guest_metadata_payloads()\n')
        project = self.configure(body, finalize=False)
        self.fixture.build(project)
        destination = self.fixture.install(project)

        def stage(name):
            path = self.fixture.root / name
            path.mkdir(mode=0o700)
            shutil.copytree(destination / 'libexec/darling', path / 'tree', symlinks=True)
            shutil.copytree(destination / 'share/darling/guest-metadata', path / 'metadata', symlinks=True)
            (path / 'tree').chmod(0o700)
            (path / 'metadata').chmod(0o700)
            return path

        declaration_path = project.build / 'guest-image/declarations.json'
        plan = json.loads(declaration_path.read_bytes())
        self.assertEqual(plan['components'], ['cli', 'cli_gui_common', 'core'])
        self.assertEqual(plan['regular_aliases'], [])
        positive = stage('complete-libraries')
        receipt = envelope.complete(positive, declaration_path, '1' * 32)
        self.assertTrue(receipt['completed'])
        self.assertEqual((receipt['entry_count'], receipt['declared_regular_files']),
                         (75 + int(HAS_TASN1_PRODUCER), 27 + int(HAS_TASN1_PRODUCER)))
        self.assertFalse(receipt['native_root_protection_observed'])
        for flag in envelope.contract.FALSE_QUALIFICATIONS:
            self.assertIs(receipt[flag], False)
        unknown = stage('unknown-library')
        (unknown / 'tree/usr/lib/extra.dylib').write_bytes(b'undeclared library')
        with self.assertRaisesRegex(envelope.EnvelopeError, 'exactly covered'):
            envelope.complete(unknown, declaration_path, '2' * 32)
        self.assertFalse((unknown / 'image.json').exists())
        changed = stage('changed-library-alias')
        link = changed / 'tree/usr/lib/libgcc_s.dylib'
        link.unlink()
        link.symlink_to('./libgcc_s.1.dylib')
        with self.assertRaisesRegex(envelope.EnvelopeError, 'symlink'):
            envelope.complete(changed, declaration_path, '3' * 32)
        self.assertFalse((changed / 'image.json').exists())

    def test_complete_child_selection_requires_its_core_directory_owners(self):
        body = (self.composition() + 'include(darling_complete_image)\n'
                'darling_install_guest_metadata_declarations()\n'
                'darling_generate_guest_image_declarations(ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755 COMPONENT cli)\n')
        project = self.configure(body, expect=False, finalize=False, error_prefix='Complete image declarations:')
        self.assertIn('selected path lacks an explicit selected directory ancestor', ' '.join(project.result.stdout.split()))


if __name__ == '__main__':
    unittest.main()
