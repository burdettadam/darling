#!/usr/bin/env python3
"""Exercise Debian staging without compiling Darling (requires debhelper)."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'tests'))
from debian_staging import CORE_SUPPORT, check_core_support, copy_core_support


class Packaging(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='darling-debian-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        shutil.copytree(ROOT / 'debian', self.root / 'debian')
        (self.root / 'debbuild').mkdir()
        (self.root / 'debbuild-native').mkdir()
        (self.root / 'debian/changelog').write_text(
            'darling (0.1-1) unstable; urgency=low\n\n  * Test fixture.\n\n'
            ' -- Test <test@example.invalid>  Wed, 30 Sep 2026 00:00:00 +0000\n')
        # The package build runs this test from inside debhelper, which exports DH_INTERNAL_OPTIONS
        # (-a in the -arch targets) and other DH_* variables; they would limit the debhelper commands
        # run here to some of the packages.
        env = {k: v for k, v in os.environ.items() if not k.startswith('DH_')}
        # This ordinary-user staging fixture checks program bytes and modes.
        # Use debhelper's rootless build mode for the temporary control files.
        self.env = dict(env, DEB_HOST_ARCH='amd64', DEB_HOST_ARCH_OS='linux',
                        DEB_RULES_REQUIRES_ROOT='no')

    def run_command(self, *args):
        return subprocess.run(args, cwd=self.root, env=self.env,
                              text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

    def make(self, target):
        return self.run_command('make', '-f', 'debian/rules', target)

    def install_script(self, fail=False, builddir='debbuild'):
        if builddir == 'debbuild':
            copy_core_support(ROOT, self.root)
        (self.root / builddir / 'cmake_install.cmake').write_text(
            'file(APPEND "calls" "${COMPONENT}\\n")\n' +
            ('if(COMPONENT STREQUAL "core")\nmessage(FATAL_ERROR "fixture failure")\nendif()\n'
             if fail else '') +
            'file(MAKE_DIRECTORY "$ENV{DESTDIR}/usr/share/darling-fixture")\n'
            'file(WRITE "$ENV{DESTDIR}/usr/share/darling-fixture/${COMPONENT}" "payload")\n')

    def test_component_install_stops_on_first_failure(self):
        self.install_script(fail=True)
        result = self.make('override_dh_auto_install-indep')
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertEqual((self.root / 'debbuild/calls').read_text(), 'core\n')

    def test_python_common_payload_reaches_binary_package(self):
        self.install_script()
        result = self.make('override_dh_auto_install-indep')
        self.assertEqual(result.returncode, 0, result.stdout)
        result = self.run_command('dh_install', '-pdarling-cli-python2-common',
                                  '--sourcedir=debian/tmp')
        self.assertEqual(result.returncode, 0, result.stdout)
        payload = self.root / ('debian/darling-cli-python2-common/usr/share/'
                               'darling-fixture/cli_python_common')
        self.assertTrue(payload.is_file(), 'dh_install omitted the Python common payload')

    def test_shlibdeps_stops_on_first_failure(self):
        bindir = self.root / 'bin'
        bindir.mkdir()
        stub = bindir / 'dh_makeshlibs'
        stub.write_text('#!/bin/sh\nexit 0\n')
        stub.chmod(0o755)
        self.env['PATH'] = str(bindir) + os.pathsep + self.env['PATH']
        tool = self.root / 'tools/debian/make-shlibdeps'
        tool.parent.mkdir(parents=True)
        tool.write_text('#!/bin/sh\necho "$1" >> calls\n[ "$1" != core ]\n')
        tool.chmod(0o755)
        result = self.make('override_dh_makeshlibs-indep')
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertEqual((self.root / 'calls').read_text(), 'core\n')

    def test_native_payload_reaches_native_package(self):
        # The architecture-specific build installs only core_native, from its own build directory
        self.install_script(builddir='debbuild-native')
        result = self.make('override_dh_auto_install-arch')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual((self.root / 'debbuild-native/calls').read_text(), 'core_native\n')
        result = self.run_command('dh_install', '-pdarling-core-native', '--sourcedir=debian/tmp')
        self.assertEqual(result.returncode, 0, result.stdout)
        payload = self.root / 'debian/darling-core-native/usr/share/darling-fixture/core_native'
        self.assertTrue(payload.is_file(), 'dh_install omitted the native payload')

    def test_normal_core_metadata_programs_and_triggers_reach_package(self):
        # Exercise real debhelper source selection, including the supplemental
        # files outside component staging and the normal maintainer hooks.
        self.install_script()
        result = self.make('override_dh_auto_install-indep')
        self.assertEqual(result.returncode, 0, result.stdout)
        for name in CORE_SUPPORT:
            (self.root / name).unlink()
        result = self.run_command('dh_install', '-pdarling-core', '--sourcedir=debian/tmp')
        self.assertEqual(result.returncode, 0, result.stdout)
        package = self.root / 'debian/darling-core'
        check_core_support(self, ROOT, package / 'usr/lib/darling')
        result = self.run_command('dh_installdeb', '-pdarling-core')
        self.assertEqual(result.returncode, 0, result.stdout)
        for name in ('postinst', 'prerm', 'postrm', 'triggers'):
            self.assertEqual((package / 'DEBIAN' / name).read_bytes(),
                             (ROOT / ('debian/darling-core.' + name)).read_bytes())

    def test_dh_link_preserves_guest_zoneinfo(self):
        package = self.root / 'debian/darling-core'
        zoneinfo = package / 'usr/libexec/darling/private/var/db/timezone/zoneinfo'
        host_link = package / 'usr/lib/host-test-link'
        zoneinfo.parent.mkdir(parents=True)
        host_link.parent.mkdir(parents=True, exist_ok=True)
        zoneinfo.symlink_to('/usr/share/zoneinfo')
        host_link.symlink_to('/usr/share/host-test')

        result = self.make('override_dh_link')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(os.readlink(zoneinfo), '/usr/share/zoneinfo')
        self.assertEqual(os.readlink(host_link), '../share/host-test')

    def test_only_the_native_package_is_architecture_specific(self):
        packages = {}
        for stanza in (self.root / 'debian/control').read_text().split('\n\n'):
            fields = dict(line.split(': ', 1) for line in stanza.splitlines()
                          if ': ' in line and not line.startswith(' '))
            if 'Package' in fields:
                packages[fields['Package']] = fields['Architecture']
        self.assertEqual({name for name, arch in packages.items() if arch != 'all'},
                         {'darling-core-native'})


class Libffi(unittest.TestCase):
    """libffi is a system library of macOS: every root has it, packaged as darling-ffi."""

    def test_built_for_every_component_set(self):
        # the real lines of src/CMakeLists.txt, outside any if(): the unit is at column 0
        text = (ROOT / 'src/CMakeLists.txt').read_text()
        match = re.search(r'^set\(darling_previous_component [^\n]*\n(?:[^\n]*\n)*?darling_add_unit\(libffi [^\n]*\n'
                          r'(?:#[^\n]*\n)*set\([^\n]*darling_previous_component[^\n]*\)$',
                          text, re.M)
        block = match.group(0)
        before = re.sub(r'#[^\n]*', '', text[:match.start()])
        self.assertEqual(len(re.findall(r'^\s*if\s*\(', before, re.M | re.I)),
                         len(re.findall(r'^\s*endif\s*\(', before, re.M | re.I)), 'libffi is inside an if()')

        with tempfile.TemporaryDirectory(prefix='darling-ffi-') as tmp:
            script = Path(tmp) / 'gate.cmake'
            script.write_text(
                'function(darling_add_unit name)\n'
                '  message("built ${name} in ${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}")\nendfunction()\n'
                'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME "previous")\n' + block + '\n'
                'message("after ${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}")\n')
            result = subprocess.run(['cmake', '-P', str(script)], text=True,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('built libffi in ffi\n', result.stdout)
        # later units that set no component, such as vim, keep the one they had
        self.assertIn('after previous\n', result.stdout)

    def test_core_packages_depend_on_ffi(self):
        deb = re.search(r'^Package: darling-core\n(?:[^\n]+\n)*?Depends: ([^\n]*)',
                        (ROOT / 'debian/control').read_text(), re.M).group(1)
        self.assertIn('darling-ffi', deb.split(', '))
        rpm = re.search(r'^%package core\n(?:[^\n]+\n)*?Requires:\s+([^\n]*)',
                        (ROOT / 'rpm/SPECS/darling.spec').read_text(), re.M).group(1)
        self.assertIn('darling-ffi', rpm.split())


if __name__ == '__main__':
    if not (shutil.which('dh_install') and shutil.which('dh_makeshlibs')):
        # ctest reports this exit status as a skipped test
        print('SKIP: needs debhelper')
        sys.exit(77)
    unittest.main()
