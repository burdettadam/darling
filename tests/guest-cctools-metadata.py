#!/usr/bin/env python3
"""Verify authored cctools policy against its actual CMake install producers.

Tiny native artifacts replace only Mach-O compilation and linkage. Installed
manuals are the pinned producer's actual bytes; no installed tool is executed.
"""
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
SOURCE_ROOT = Path(os.environ.get('DARLING_CCTOOLS_POLICY_SOURCE_ROOT', ROOT)).resolve()
CCTOOLS = Path(os.environ.get('DARLING_CCTOOLS_SOURCE_ROOT', ROOT / 'src/external/cctools')).resolve()


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


declarations = load('cctools_declarations_fixture', ROOT / 'tests/guest-metadata-declarations.py')
envelope = load('cctools_complete_envelope', ROOT / 'tools/install/complete-image-envelope.py')
literal = declarations.literal
TOOLS = ('bitcode_strip', 'check_dylib', 'checksyms', 'cmpdylib', 'codesign_allocate',
         'ctf_insert', 'indr', 'install_name_tool', 'libtool', 'lipo', 'nm', 'otool',
         'pagestuff', 'redo_prebinding', 'seg_addr_table', 'seg_hack', 'segedit',
         'size', 'strings', 'strip', 'vtool')
MANUALS = ('bitcode_strip', 'check_dylib', 'checksyms', 'cmpdylib', 'codesign_allocate',
           'ctf_insert', 'indr', 'install_name_tool', 'lipo', 'nm', 'otool', 'pagestuff',
           'redo_prebinding', 'seg_addr_table', 'segedit', 'size', 'strings', 'strip')
CLT_BIN = 'Library/Developer/DarlingCLT/usr/bin/'
EXPECTED_FILES = {CLT_BIN + name: '0755' for name in TOOLS}
EXPECTED_FILES.update({'usr/share/man/man1/' + name + '.1': '0644' for name in MANUALS})
EXPECTED_FILES['usr/lib/system/libmacho.dylib'] = '0755'
PARENTS = ('Library', 'usr', 'usr/lib', 'usr/lib/system', 'usr/share',
           'usr/share/man', 'usr/share/man/man1')


class CctoolsMetadata(unittest.TestCase):
    def setUp(self):
        self.fixture = declarations.GuestMetadataDeclarations()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.assertTrue((CCTOOLS / 'misc/CMakeLists.txt').is_file(),
                        'the pinned cctools submodule must be materialized')

    def integration(self):
        # Use the root's actual selected-output hook. The archived predecessor
        # installs the same files but has no hook or cctools declarations.
        source = (SOURCE_ROOT / 'src/CMakeLists.txt').read_text()
        start = source.index('add_subdirectory(cctools-compat)\n')
        start += len('add_subdirectory(cctools-compat)\n')
        return source[start:source.index('\n#', start)] + '\n'

    def body(self, *, complete=False, cli=False, late='', policy=True):
        # Compile one native object for 21 independently linked executables.
        # Retain the actual misc/otool OUTPUT_NAME and install clauses, the
        # complete manual list (including its duplicate), and libmacho install.
        prelude = ('enable_language(C)\nset(DARLING_BUILD_MACHO TRUE)\n'
                   'file(MAKE_DIRECTORY "${CMAKE_BINARY_DIR}/fixture-modules")\n'
                   'file(WRITE "${CMAKE_BINARY_DIR}/fixture-modules/darling_static_lib.cmake" '
                   + literal('function(add_darling_static_library)\nendfunction()\n') + ')\n'
                   'set(CMAKE_MODULE_PATH "${CMAKE_BINARY_DIR}/fixture-modules" '
                   + literal(ROOT / 'cmake') + ')\n'
                   'file(WRITE "${CMAKE_BINARY_DIR}/program.c" "int main(void) { return 0; }\\n")\n'
                   'add_library(cctools_fixture_program OBJECT "${CMAKE_BINARY_DIR}/program.c")\n'
                   'function(add_darling_executable target)\n'
                   'add_executable(${target} $<TARGET_OBJECTS:cctools_fixture_program>)\nendfunction()\n'
                   'function(target_link_libraries)\nendfunction()\n'
                   'function(add_circular target)\n'
                   'set(CMAKE_SHARED_LINKER_FLAGS "" PARENT_SCOPE)\n'
                   'file(WRITE "${CMAKE_BINARY_DIR}/library.c" "int fixture(void) { return 0; }\\n")\n'
                   'add_library(${target} SHARED "${CMAKE_BINARY_DIR}/library.c")\n'
                   'set_target_properties(${target} PROPERTIES PREFIX lib SUFFIX .dylib NO_SONAME TRUE)\n'
                   'endfunction()\n')
        directories = ''.join(
            'install(DIRECTORY DESTINATION ' + literal('libexec/darling/' + name)
            + ' COMPONENT core)\n' + declarations.call(declarations.record(name))
            for name in PARENTS)
        directories += 'include(darling_clt_directories)\ndarling_install_guest_clt_directories()\n'
        # This value is read from the actual pinned top-level producer, not
        # recreated from the expected declarations used by assertions below.
        source = (CCTOOLS / 'CMakeLists.txt').read_text()
        destination = next(line for line in source.splitlines() if line.startswith('set(CCTOOLS_INSTALL_DEST '))
        producers = destination + '\n'
        for directory in ('misc', 'otool', 'man', 'libmacho'):
            producers += 'add_subdirectory(' + literal(CCTOOLS / directory) + ' ' + directory + ')\n'
        # The guest libtool also adds a Mach-O-only helper via target_sources.
        # As for its main source, the host fixture uses the native object above.
        producers += ('set_source_files_properties(' + literal(CCTOOLS / 'darling/make_obj_file.c')
                      + ' TARGET_DIRECTORY libtool_cctools_misc PROPERTIES HEADER_FILE_ONLY TRUE)\n')
        producers += 'add_subdirectory(' + literal(ROOT / 'src/cctools-compat') + ' cctools-compat)\n'
        result = prelude + directories + producers + (self.integration() if policy else '')
        if cli:
            result += ('set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME cli)\nadd_subdirectory('
                       + literal(ROOT / 'src/clt') + ' clt)\n')
        result += late
        if complete:
            result += ('include(darling_complete_image)\ndarling_install_guest_metadata_declarations()\n'
                       'darling_generate_guest_image_declarations(ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755 COMPONENT core'
                       + (' COMPONENT cli' if cli else '') + ')\ndarling_install_guest_metadata_payloads()\n')
        return result

    def configure(self, **options):
        complete = options.get('complete', False)
        return self.fixture.configure(self.body(**options), minimum='3.14', finalize=not complete)

    def stage(self, destination, name):
        stage = self.fixture.root / name
        stage.mkdir(mode=0o700)
        shutil.copytree(destination / 'libexec/darling', stage / 'tree', symlinks=True)
        shutil.copytree(destination / 'share/darling/guest-metadata', stage / 'metadata', symlinks=True)
        (stage / 'tree').chmod(0o700)
        (stage / 'metadata').chmod(0o700)
        return stage

    def test_actual_producers_author_all_40_files_with_native_policy_unchanged(self):
        self.assertNotEqual(os.geteuid(), 0, 'this control requires an ordinary native installer')
        baseline = self.configure(policy=False)
        self.fixture.build(baseline)
        previous = self.fixture.install(baseline) / 'libexec/darling'
        # Compare the unchanged actual producer before declaration attachment.
        # Native CMake's shared-library mode is platform-dependent and need
        # not equal the separately authored guest mode.
        native_modes = {path: stat.S_IMODE((previous / path).stat().st_mode) for path in EXPECTED_FILES}
        project = self.configure(cli=True)
        self.fixture.build(project)
        expected_bytes = {}
        for path in EXPECTED_FILES:
            name = Path(path).name
            folder = 'man' if path.endswith('.1') else 'libmacho' if name.endswith('.dylib') else 'otool' if name == 'otool' else 'misc'
            source = CCTOOLS / folder / name if folder == 'man' else project.build / folder / name
            if name.split('.')[0] in ('checksyms', 'indr', 'cmpdylib', 'pagestuff', 'redo_prebinding',
                                       'seg_addr_table', 'check_dylib', 'seg_hack'):
                source = (ROOT / 'src/external/cctools-port/cctools/man' / name if folder == 'man'
                          else project.build / 'cctools-compat' / name)
            expected_bytes[path] = source.read_bytes()
            if folder != 'man':
                source.chmod(0o600)  # Native source modes must not author guest modes.
        for component in (None, 'core', 'cli'):
            with self.subTest(component=component):
                destination = self.fixture.install(project, component)
                lower = destination / 'libexec/darling'
                if component == 'cli':
                    for path in EXPECTED_FILES:
                        self.assertFalse((lower / path).exists())
                    self.assertEqual(set(self.fixture.catalog(destination, 'cli', installed=True)), {CLT_BIN + 'xcrun'})
                    continue
                records = self.fixture.catalog(destination, 'core', installed=True)
                regular = {path: entry for path, entry in records.items() if entry['type'] == 'file'}
                self.assertEqual(set(regular), set(EXPECTED_FILES))
                self.assertEqual(len(regular), 40)
                identities = set()
                for path, mode in EXPECTED_FILES.items():
                    entry = records[path]
                    self.assertEqual(entry, dict(path=path, type='file', uid=0, gid=0, mode=mode))
                    installed = lower / path
                    value = installed.stat()
                    self.assertEqual(stat.S_IMODE(value.st_mode), native_modes[path], path)
                    self.assertEqual((value.st_uid, value.st_gid), (os.getuid(), os.getgid()))
                    self.assertEqual(installed.read_bytes(), expected_bytes[path])
                    identities.add((value.st_dev, value.st_ino))
                self.assertEqual(len(identities), 40)
                manifest = destination / 'share/darling/guest-metadata/generation.manifest'
                self.assertEqual(manifest.exists(), component is None)

    def test_complete_fixture_checks_namespace_and_recorded_payload_bytes(self):
        project = self.configure(complete=True, cli=True)
        self.fixture.build(project)
        destination = self.fixture.install(project)
        plan = project.build / 'guest-image/declarations.json'
        receipt = envelope.complete(self.stage(destination, 'complete'), plan, 'a' * 32)
        self.assertTrue(receipt['completed'])
        self.assertEqual((receipt['entry_count'], receipt['declared_regular_files']), (52, 41))
        for flag in envelope.contract.FALSE_QUALIFICATIONS:
            self.assertIs(receipt[flag], False)
        extra = self.stage(destination, 'extra')
        (extra / 'tree' / CLT_BIN / 'unlisted').write_bytes(b'unknown output')
        with self.assertRaisesRegex(envelope.EnvelopeError, 'exactly covered'):
            envelope.complete(extra, plan, 'b' * 32)
        changed = self.stage(destination, 'changed')
        manual = changed / 'tree/usr/share/man/man1/otool.1'
        manual.write_bytes(manual.read_bytes() + b'changed after payload recording')
        with self.assertRaisesRegex(envelope.EnvelopeError, 'content binding'):
            envelope.complete(changed, plan, 'c' * 32)
        self.assertFalse((extra / 'image.json').exists())
        self.assertFalse((changed / 'image.json').exists())

    def test_duplicate_declaration_and_missing_target_are_not_silently_accepted(self):
        body = self.body() + 'darling_declare_guest_cctools_metadata()\n'
        self.fixture.configure(body, expect=False)
        body = ('set(CMAKE_MODULE_PATH ' + literal(ROOT / 'cmake') + ')\n'
                'set(DARLING_BUILD_MACHO TRUE)\ninclude(' + literal(ROOT / 'cmake/darling_cctools_metadata.cmake')
                + ')\ndarling_declare_guest_cctools_metadata()\n')
        self.fixture.configure(body, expect=False, error_prefix='Guest cctools metadata:')

    def test_no_macho_configuration_does_not_declare_guest_outputs(self):
        body = ('set(CMAKE_MODULE_PATH ' + literal(ROOT / 'cmake') + ')\n'
                'set(DARLING_BUILD_MACHO FALSE)\ninclude(' + literal(ROOT / 'cmake/darling_cctools_metadata.cmake')
                + ')\ndarling_declare_guest_cctools_metadata()\n')
        project = self.fixture.configure(body)
        self.assertFalse((project.build / 'guest-metadata/core.json').exists())

    def test_changed_producer_output_cannot_complete_using_old_authored_name(self):
        project = self.configure(complete=True, late='set_target_properties(otool PROPERTIES OUTPUT_NAME changed_otool)\n')
        self.fixture.build(project)
        stage = self.fixture.root / 'renamed-stage'
        result = self.fixture.command(declarations.CMAKE, '-P', project.build / 'cmake_install.cmake',
                                      env=dict(os.environ, DESTDIR=str(stage)))
        self.assertNotEqual(result.returncode, 0, result.stdout)
        metadata = stage / project.prefix.relative_to('/') / 'share/darling/guest-metadata'
        self.assertFalse((metadata / 'payloads.manifest').exists())


if __name__ == '__main__':
    unittest.main()
