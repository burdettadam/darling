#!/usr/bin/env python3
"""Check D-Bus component selection and installs without a Mach-O toolchain.

Uses the real component parser, native CMakeLists and wrap_elf helper. The
generator and library builder produce a host fixture, not a runnable wrapper.
Run with: python3 tests/native-dbus.py
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

CMAKE = os.environ.get('CMAKE') or shutil.which('cmake')
ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(CMAKE, 'cmake is required')
class NativeDBus(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='darling-native-dbus-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / 'source'
        self.source.mkdir()
        self.env = dict(os.environ)
        self.env.pop('DESTDIR', None)
        (self.source / 'darling_lib.cmake').write_text('''
function(add_darling_library name)
    add_library(${name} ${ARGN})
    set_target_properties(${name} PROPERTIES SUFFIX ".dylib")
endfunction()
function(make_fat name)
endfunction()
''')
        (self.source / 'wrapgen.c').write_text('''
#include <stdio.h>
#include <string.h>
int main(int argc, char **argv) {
    /* The real helper must retain OPTIONAL darling_dbus_available. */
    if (argc != 5 || strcmp(argv[4], "darling_dbus_available") != 0)
        return 1;
    FILE *output = fopen(argv[2], "w");
    if (!output) return 1;
    fputs("int darling_dbus_available(void) { return 0; }", output);
    return fclose(output) != 0;
}
''')
        (self.source / 'CMakeLists.txt').write_text('''
cmake_minimum_required(VERSION 3.13)
project(native_dbus_fixture C)
list(APPEND CMAKE_MODULE_PATH "${CMAKE_CURRENT_SOURCE_DIR}" "${DARLING_SOURCE}/cmake")
include(darling_parse_components)
darling_parse_components("${COMPONENTS}")
add_executable(wrapgen wrapgen.c)
set_target_properties(wrapgen PROPERTIES
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/src/libelfloader/wrapgen")
add_library(system INTERFACE)
set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME "fixture_default")
add_subdirectory("${DARLING_SOURCE}/src/native" native)
''')

    def command(self, *args):
        result = subprocess.run(args, cwd=self.root, env=self.env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_core_owns_optional_wrapper(self):
        for selection in ('core', 'cli'):
            with self.subTest(selection=selection):
                build = self.root / selection
                self.command(CMAKE, '-S', str(self.source), '-B', str(build),
                             '-G', 'Unix Makefiles', '-DDARLING_SOURCE=' + str(ROOT),
                             '-DCOMPONENTS=' + selection)
                self.command(CMAKE, '--build', str(build), '--target', 'dbus')
                for component in ('core', 'cli_gui_common'):
                    stage = self.root / (selection + '-' + component)
                    self.command(CMAKE, '-DCMAKE_INSTALL_PREFIX=' + str(stage),
                                 '-DCMAKE_INSTALL_COMPONENT=' + component,
                                 '-P', str(build / 'cmake_install.cmake'))
                    wrapper = stage / 'libexec/darling/usr/lib/native/libdbus.dylib'
                    self.assertEqual(wrapper.is_file(), component == 'core',
                                     f'{selection}: incorrect {component} ownership')


if __name__ == '__main__':
    unittest.main()
