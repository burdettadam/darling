#!/usr/bin/env python3
"""Host controls for the real CLI package seam; no package/runtime acceptance."""
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True
RECIPE = Path(__file__).resolve().parents[1]
ROOT = RECIPE.parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from debian_staging import check_core_support, copy_core_support
sys.path.insert(0, str(RECIPE))
import package_producer as producer
import delivery

CMAKE = sys.argv[1] if len(sys.argv) == 2 else shutil.which('cmake')


class Producer(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='sudo-package-producer-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.work, self.source, self.destdir = [self.root / name for name in ('work', 'source', 'package')]
        for path in (self.work, self.source, self.destdir):
            path.mkdir()
        self.stage = self.work / 'sudo-system-stage'
        for name, content, mode in (('usr/bin/sudo', b'signed synthetic sudo', 0o4755),
                                    ('usr/libexec/sudo/sudoers.so', b'signed synthetic plugin', 0o755),
                                    ('etc/sudoers', b'root ALL=(ALL:ALL) ALL\n', 0o440),
                                    ('etc/pam.d/sudo', b'production policy fixture\n', 0o644)):
            path = self.stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            path.chmod(mode)
        (self.stage / 'usr/bin/sudoedit').symlink_to('sudo')
        state = self.stage / 'var/db/sudo'
        state.mkdir(parents=True)
        state.chmod(0o700)
        inventory = {'files': delivery.inventory(self.stage),
                     'dependencies': {'/usr/bin/sudo': {'source': 'stage'},
                                      '/usr/lib/pam/example.so': {'source': 'runtime', 'sha256': '1' * 64}},
                     'startup_dependencies': {'/usr/lib/dyld': {'source': 'runtime', 'sha256': '2' * 64}}}
        self.qualify = mock.patch.object(producer, 'qualified_inventory',
                                         return_value=(inventory, 'a' * 64, 'b' * 64))
        self.qualify.start()
        self.addCleanup(self.qualify.stop)
        self.arguments = (self.work, self.source, self.source, 'd' * 40, 'fixture:1')
        self.selected = producer.selection(*self.arguments)
        self.assertEqual(self.selected['runtime_dependencies'], {
            'libexec/darling/usr/lib/pam/example.so': '1' * 64, 'libexec/darling/usr/lib/dyld': '2' * 64})
        self.receipt = self.root / 'selection.json'
        self.receipt.write_text(json.dumps(self.selected))

    def install(self):
        return producer.install_package(self.receipt, self.destdir)

    def test_single_cli_payload_has_exact_bytes_modes_links_and_private_config_paths(self):
        result = self.install()
        self.assertEqual(result['package'], 'darling-cli')
        self.assertFalse(result['package_manager_qualified'])
        self.assertEqual((self.destdir / 'usr/libexec/darling/usr/bin/sudo').stat().st_mode & 0o7777, 0o4755)
        self.assertEqual(os.readlink(self.destdir / 'usr/libexec/darling/usr/bin/sudoedit'), 'sudo')
        self.assertFalse((self.destdir / 'usr/libexec/darling/etc').exists())
        producer.verify_payload(self.selected, self.destdir)
        self.install()  # Exact repeated staging is safe; different producers are not.

    def test_different_existing_producer_blocks_before_any_file_copy(self):
        sudo = self.destdir / 'usr/libexec/darling/usr/bin/sudo'
        sudo.parent.mkdir(parents=True)
        sudo.write_bytes(b'old shim from another producer')
        before = delivery.inventory(self.destdir)
        with self.assertRaises(ValueError):
            self.install()
        self.assertEqual(delivery.inventory(self.destdir), before)

    def test_destination_alias_does_not_escape_the_package_tree(self):
        outside = self.root / 'outside'
        outside.mkdir()
        (self.destdir / 'usr').symlink_to(outside)
        with self.assertRaises(ValueError):
            self.install()
        self.assertEqual(list(outside.iterdir()), [])

    def test_active_or_source_root_cannot_be_used_as_package_destdir(self):
        for path in (Path('/'), Path('/usr'), self.work, self.source, self.root,
                     self.stage, self.stage / 'usr'):
            with self.subTest(path=path), self.assertRaises(ValueError):
                producer.package_root(path, self.selected)

    def test_package_destdir_still_requires_an_existing_canonical_absolute_directory(self):
        alias = self.root / 'alias'
        alias.symlink_to(self.destdir)
        for path in (Path('package'), self.root / 'missing', alias):
            with self.subTest(path=path), self.assertRaises(ValueError):
                producer.package_root(path, self.selected)

    def test_selection_drift_is_rejected_before_installation(self):
        changed = dict(self.selected, system_inventory_sha256='c' * 64)
        self.receipt.write_text(json.dumps(changed))
        with self.assertRaises(ValueError):
            self.install()
        self.assertEqual(list(self.destdir.iterdir()), [])

    def test_stage_drift_is_never_emitted_as_a_matching_package_payload(self):
        (self.stage / 'usr/bin/sudo').write_bytes(b'changed after qualification')
        with self.assertRaises(ValueError):
            self.install()

    def test_permissions_are_restored_only_after_every_payload_content_matches(self):
        self.install()
        sudo = self.destdir / 'usr/libexec/darling/usr/bin/sudo'
        policy = self.destdir / 'usr/libexec/darling/private/etc/sudoers'
        state = self.destdir / 'usr/libexec/darling/private/var/db/sudo'
        sudo.chmod(0o755)
        policy.chmod(0o644)
        state.chmod(0o755)
        producer.restore_permissions(self.receipt, self.destdir)
        producer.verify_payload(self.selected, self.destdir)
        sudo.chmod(0o755)
        policy.chmod(0o644)
        policy.write_bytes(b'intervening content change')
        with self.assertRaises(ValueError):
            producer.restore_permissions(self.receipt, self.destdir)
        self.assertEqual(sudo.stat().st_mode & 0o7777, 0o755)

    def test_debian_and_rpm_metadata_cover_actual_guest_configuration(self):
        self.install()
        previous = self.root / 'conffiles'
        previous.write_text('/etc/existing-host-setting\n')
        result = producer.package_metadata(self.receipt, self.destdir, 'deb-conffiles', previous)
        self.assertEqual(set(result.splitlines()), {'/etc/existing-host-setting', *self.selected['conffiles']})
        previous.write_text(result)
        self.assertEqual(producer.package_metadata(self.receipt, self.destdir, 'deb-conffiles', previous), result)
        file_list = self.root / 'files.cli.txt'
        file_list.write_text(''.join('"/' + value + '"\n' for value in self.selected['destinations'].values()))
        result = producer.package_metadata(self.receipt, self.destdir, 'rpm-file-list', file_list)
        for name in self.selected['conffiles']:
            self.assertIn('%config(noreplace) "' + name + '"\n', result)
        file_list.write_text('"/missing-configuration"\n')
        with self.assertRaises(ValueError):
            producer.package_metadata(self.receipt, self.destdir, 'rpm-file-list', file_list)

    def test_package_metadata_rejects_mode_or_byte_drift(self):
        self.install()
        path = self.destdir / 'usr/libexec/darling/usr/bin/sudo'
        path.chmod(0o755)
        with self.assertRaises(ValueError):
            producer.package_metadata(self.receipt, self.destdir, 'deb-conffiles')
        path.chmod(0o4755)
        path.write_bytes(b'rewritten signed image')
        with self.assertRaises(ValueError):
            producer.package_metadata(self.receipt, self.destdir, 'deb-conffiles')

    def test_unexpected_or_escaping_payload_paths_are_rejected(self):
        for name in ('/usr/bin/sudo', '../outside', 'opt/sudo/bin/sudo', 'usr/../etc', 'usr/a\nb', 'usr/a"b'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                producer.package_path(name)


class Prerequisites(unittest.TestCase):
    def test_every_gate_except_the_package_operation_itself_is_required(self):
        with tempfile.TemporaryDirectory(prefix='sudo-package-prerequisites-') as temporary:
            root = Path(temporary)
            report = {'receipt': {'status': 'passed', 'sha256': 'b' * 64},
                      'gates': [{'gate': row[0], 'status': 'passed'} for row in producer.acceptance.REQUIREMENTS]}
            for row in report['gates']:
                if row['gate'] == producer.PACKAGE_GATE:
                    row['status'] = 'not_run'
            arguments = (root, root, root, 'd' * 40, 'fixture:1')
            with mock.patch.object(producer.acceptance, 'collect', return_value=report), \
                    mock.patch.object(producer, 'verify_sources') as sources, \
                    mock.patch.object(producer.transaction, 'verified_system_inventory', return_value=({}, 'a' * 64)) as inventory:
                self.assertEqual(producer.qualified_inventory(*arguments), ({}, 'a' * 64, 'b' * 64))
                for row in report['gates']:
                    if row['gate'] == producer.PACKAGE_GATE:
                        continue
                    with self.subTest(gate=row['gate']):
                        row['status'] = 'not_run'
                        sources.reset_mock()
                        inventory.reset_mock()
                        with self.assertRaises(ValueError):
                            producer.qualified_inventory(*arguments)
                        sources.assert_not_called()
                        inventory.assert_not_called()
                        row['status'] = 'passed'
                report['receipt']['status'] = 'failed'
                with self.assertRaises(ValueError):
                    producer.qualified_inventory(*arguments)

    def test_copied_source_requires_exact_tracked_files_and_symlinks(self):
        with tempfile.TemporaryDirectory(prefix='sudo-package-source-') as temporary:
            root = Path(temporary)
            checkout, archive = root / 'checkout', root / 'archive'
            checkout.mkdir()
            (checkout / 'module').mkdir()
            (checkout / 'module/source').write_bytes(b'public source fixture\n')
            (checkout / 'link').symlink_to('module/source')
            subprocess.run(['git', 'init', '-q', str(checkout)], check=True)
            subprocess.run(['git', '-C', str(checkout), 'add', '.'], check=True)
            subprocess.run(['git', '-C', str(checkout), '-c', 'user.name=Fixture', '-c',
                            'user.email=fixture@example.invalid', 'commit', '-qm', 'fixture'], check=True)
            shutil.copytree(checkout, archive, symlinks=True, ignore=shutil.ignore_patterns('.git'))
            producer.verify_source_copy(checkout, archive, {})
            (archive / 'module/source').write_bytes(b'other source')
            with self.assertRaises(ValueError):
                producer.verify_source_copy(checkout, archive, {})
            (archive / 'module/source').write_bytes(b'public source fixture\n')
            (archive / 'link').unlink()
            (archive / 'link').symlink_to('/outside')
            with self.assertRaises(ValueError):
                producer.verify_source_copy(checkout, archive, {})


class DebianHooks(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='sudo-package-debian-hooks-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / 'bin').mkdir()
        (self.root / 'tools/upstream-sudo').mkdir(parents=True)
        (self.root / 'tools/debian').mkdir(parents=True)
        (self.root / 'tools/debian/restore-guest-modes.py').write_text('import sys\n')
        self.debian = self.root / 'debian/darling-cli/DEBIAN'
        self.debian.mkdir(parents=True)
        (self.debian / 'conffiles').write_text('/etc/existing-setting\n')
        for name in ('dh_fixperms', 'dh_installdeb'):
            path = self.root / 'bin' / name
            path.write_text('#!/bin/sh\nexit 0\n')
            path.chmod(0o755)
        listing = self.root / 'bin/dh_listpackages'
        listing.write_text('#!/bin/sh\n[ "${FIXTURE_LIST_FAILURE:-0}" = 0 ] || exit 9\n'
                           'printf "%s\\n" "$FIXTURE_PACKAGES"\n')
        listing.chmod(0o755)
        # Only native packaging glue is isolated here. The real producer's
        # qualification and metadata behavior are exercised by the other cases.
        (self.root / 'tools/upstream-sudo/package_producer.py').write_text(
            'import os, pathlib, sys\n'
            'root=pathlib.Path(__file__).resolve().parents[2]\n'
            'with (root/"calls").open("a") as out: out.write(sys.argv[1]+"\\n")\n'
            'if os.environ.get("FIXTURE_PRODUCER_FAILURE"): sys.exit(13)\n'
            'if sys.argv[1]=="metadata":\n'
            ' path=pathlib.Path(sys.argv[sys.argv.index("--file-list")+1])\n'
            ' print(path.read_text()+"/usr/libexec/darling/private/etc/sudoers\\n",end="")\n')
        self.env = dict(os.environ, PATH=str(self.root / 'bin') + os.pathsep + os.environ['PATH'],
                        FIXTURE_PACKAGES='darling-cli\ndarling-core-native')

    def make(self, target, provider):
        return subprocess.run(['make', '-f', str(ROOT / 'debian/rules'), target,
                               'DARLING_SUDO_PROVIDER=' + provider], cwd=self.root, env=self.env,
                               text=True, capture_output=True)

    def test_default_and_native_only_package_builds_do_not_run_selected_payload_hooks(self):
        for provider, packages in (('shim', 'darling-cli'), ('qualified-stage', 'darling-core-native')):
            self.env['FIXTURE_PACKAGES'] = packages
            for target in ('override_dh_fixperms', 'override_dh_installdeb'):
                result = self.make(target, provider)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertFalse((self.root / 'calls').exists())

    def test_selected_cli_package_runs_mode_and_conffile_hooks(self):
        for target in ('override_dh_fixperms', 'override_dh_installdeb'):
            result = self.make(target, 'qualified-stage')
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.root / 'calls').read_text(), 'restore-permissions\nmetadata\n')
        self.assertEqual((self.debian / 'conffiles').read_text(),
                         '/etc/existing-setting\n/usr/libexec/darling/private/etc/sudoers\n')

    def test_package_listing_and_producer_failures_stop_the_native_rule(self):
        for variable in ('FIXTURE_LIST_FAILURE', 'FIXTURE_PRODUCER_FAILURE'):
            self.env[variable] = '1'
            for target in ('override_dh_fixperms', 'override_dh_installdeb'):
                result = self.make(target, 'qualified-stage')
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual((self.debian / 'conffiles').read_text(), '/etc/existing-setting\n')
            del self.env[variable]


@unittest.skipUnless(CMAKE, 'CMake is required for the actual native install-loop controls')
class NativeInstallLoops(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='sudo-package-install-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / 'source tree'
        self.root.mkdir()
        for name in ('bin', 'build', 'debbuild', 'debbuild-native', 'buildroot', 'work', 'verified'):
            (self.root / name).mkdir()
        (self.root / 'bin/cmake').symlink_to(Path(CMAKE).resolve())
        # Exercise the real destination validator at the install boundary. This
        # small payload replaces the expensive build, never qualification.
        checker = self.root / 'check-install.py'
        checker.write_text(
            'import json, os, pathlib, sys\n'
            f'sys.path.insert(0, {str(RECIPE)!r})\n'
            'import package_producer\n'
            'root=pathlib.Path(__file__).resolve().parent\n'
            'destination=package_producer.package_root(pathlib.Path(os.environ["DESTDIR"]),\n'
            ' {"work":str(root/"work"), "verified_checkout":str(root/"verified"), "source":str(root)})\n'
            'component=sys.argv[1]\n'
            'with (root/"installs.jsonl").open("a") as out:\n'
            ' out.write(json.dumps({"component":component,"destdir":str(destination)})+"\\n")\n'
            'if os.environ.get("FIXTURE_FAIL_COMPONENT")==component: sys.exit(17)\n'
            'payload=destination/"usr/share/install-fixture"/component\n'
            'payload.parent.mkdir(parents=True,exist_ok=True)\n'
            'payload.write_text(component+"\\n")\n')
        installer = (
            'cmake_minimum_required(VERSION 3.13)\n'
            f'execute_process(COMMAND [=[{sys.executable}]=] [=[{checker}]=] "${{COMPONENT}}"\n'
            ' RESULT_VARIABLE install_result)\n'
            'if(NOT install_result EQUAL 0)\n'
            ' message(FATAL_ERROR "Fixture component installation failed: ${install_result}")\n'
            'endif()\n')
        for name in ('build', 'debbuild', 'debbuild-native'):
            (self.root / name / 'cmake_install.cmake').write_text(installer)
        self.env = dict(os.environ, PATH=str(self.root / 'bin') + os.pathsep + os.environ['PATH'])

    def calls(self):
        path = self.root / 'installs.jsonl'
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def debian_install(self, target='indep'):
        if target == 'indep':
            copy_core_support(ROOT, self.root)
        return subprocess.run(['make', '-f', str(ROOT / 'debian/rules'),
                               'override_dh_auto_install-' + target],
                              cwd=self.root, env=self.env, text=True, capture_output=True)

    @staticmethod
    def component_list(text, name, debian=False):
        if debian:
            body = re.search(r'^' + name + r' = \\\n((?:\t.*\n)+)', text, re.M).group(1)
            return body.replace('\\', ' ').split()
        body = re.search(r'^' + name + r'=\(\n(.*?)^\)', text, re.M | re.S).group(1)
        return [line.strip() for line in body.splitlines() if not line.startswith('%')]

    def rpm_install(self):
        text = (ROOT / 'rpm/SPECS/darling.spec').read_text()
        # Execute the spec's actual component loop, expanding only its literal
        # CMake/buildroot macros and printf escape. This is not an rpmbuild run.
        loop = re.search(r'^pushd build\n\tfor index .*?^\tdone\n', text, re.M | re.S).group(0)
        loop = loop.replace('%{__cmake}', shlex.quote(str(CMAKE)))
        loop = loop.replace('%{?buildroot}', str(self.root / 'buildroot')).replace('%%', '%')
        arrays = ''.join(name + '=(' + ' '.join(map(shlex.quote, self.component_list(text, name))) + ')\n'
                         for name in ('DARLING_COMPONENTS', 'PACKAGE_SUFFIXES'))
        return subprocess.run(['bash', '-e', '-c', arrays + loop],
                              cwd=self.root, env=self.env, text=True, capture_output=True)

    def assert_destinations(self, components, suffixes, parent):
        self.assertEqual(self.calls(), [{'component': component, 'destdir': str(parent / suffix)}
                                       for component, suffix in zip(components, suffixes)])
        for component, suffix in zip(components, suffixes):
            self.assertEqual((parent / suffix / 'usr/share/install-fixture' / component).read_text(),
                             component + '\n')

    def test_debian_install_targets_create_and_pass_their_absolute_staging_directories(self):
        text = (ROOT / 'debian/rules').read_text()
        self.assertFalse((self.root / 'debian/tmp').exists())
        result = self.debian_install()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        components = self.component_list(text, 'DARLING_COMPONENTS', debian=True)
        suffixes = self.component_list(text, 'PACKAGE_SUFFIXES', debian=True)
        self.assert_destinations(components, suffixes, self.root / 'debian/tmp')
        check_core_support(self, ROOT, self.root / 'debian/tmp/core-support')
        result = self.debian_install('arch')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assert_destinations(components + ['core_native'], suffixes + ['core-native'],
                                 self.root / 'debian/tmp')

    def test_rpm_install_loop_creates_and_passes_its_absolute_staging_directories(self):
        text = (ROOT / 'rpm/SPECS/darling.spec').read_text()
        self.assertFalse((self.root / 'build/tmp').exists())
        result = self.rpm_install()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        components = self.component_list(text, 'DARLING_COMPONENTS')
        suffixes = self.component_list(text, 'PACKAGE_SUFFIXES')
        self.assert_destinations(components, suffixes, self.root / 'build/tmp')
        for component, suffix in zip(components, suffixes):
            self.assertEqual((self.root / 'buildroot/usr/share/install-fixture' / component).read_text(),
                             component + '\n')
            self.assertEqual((self.root / 'build' / ('files.' + suffix + '.txt')).read_text(),
                             '"/usr/share/install-fixture/' + component + '"\n')

    def test_native_install_loops_propagate_a_failed_cli_component(self):
        self.env['FIXTURE_FAIL_COMPONENT'] = 'cli'
        for install in (self.debian_install, self.rpm_install):
            with self.subTest(install=install.__name__):
                result = install()
                self.assertNotEqual(result.returncode, 0)
                calls = self.calls()
                self.assertTrue(calls, result.stdout + result.stderr)
                self.assertEqual(calls[-1]['component'], 'cli')
                self.assertNotIn('ffi', [call['component'] for call in calls])
                (self.root / 'installs.jsonl').unlink()


@unittest.skipUnless(CMAKE, 'CMake is required for the actual producer graph controls')
class CMakeProvider(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='sudo-package-cmake-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source, self.build = self.root / 'source', self.root / 'build'
        for name in ('cmake', 'src/tools', 'tools/upstream-sudo'):
            (self.source / name).mkdir(parents=True)
        for name in ('cmake/darling_sudo_provider.cmake', 'cmake/darling_guest_metadata.cmake',
                     'cmake/darling_runtime_file_metadata.cmake',
                     'src/tools/CMakeLists.txt',
                     'tools/upstream-sudo/install-package.cmake.in'):
            shutil.copyfile(ROOT / name, self.source / name)
        # This host fixture isolates CMake's producer choice and exit propagation.
        # Real qualification and byte/mode checks are tested separately above.
        (self.source / 'tools/upstream-sudo/package_producer.py').write_text(
            'import json, pathlib, sys\n'
            'root=pathlib.Path(__file__).resolve().parents[3]\n'
            '(root/"calls").write_text(json.dumps(sys.argv[1:]))\n'
            'sys.exit(1 if (root/"reject").exists() else 0)\n')
        (self.source / 'CMakeLists.txt').write_text(
            'cmake_minimum_required(VERSION 3.13)\nproject(provider C)\n'
            'set(CMAKE_MODULE_PATH "${CMAKE_SOURCE_DIR}/cmake")\n'
            'include("${CMAKE_SOURCE_DIR}/cmake/darling_guest_metadata.cmake")\n'
            'set(COMPONENT_cli ON)\nset(COMPONENT_gui OFF)\n'
            'set(DARLING_ARCHS x86_64 CACHE STRING "Fixture architecture")\n'
            'add_library(CoreFoundation INTERFACE)\n'
            'function(add_darling_executable name)\n'
            'file(WRITE "${CMAKE_BINARY_DIR}/${name}.c" "int main(void) { return 0; }\\n")\n'
            'add_executable(${name} "${CMAKE_BINARY_DIR}/${name}.c")\nendfunction()\n'
            'add_subdirectory(src/tools)\n'
            'darling_install_guest_metadata_declarations()\n'
            'if(TARGET sudo)\nfile(WRITE "${CMAKE_BINARY_DIR}/producer" "shim")\n'
            'else()\nfile(WRITE "${CMAKE_BINARY_DIR}/producer" "qualified-stage")\nendif()\n')

    def configure(self, *extra):
        return subprocess.run([CMAKE, '-S', str(self.source), '-B', str(self.build),
            '-DCMAKE_INSTALL_PREFIX=/usr', '-DDARLING_SUDO_WORK=' + str(self.root),
            '-DDARLING_SUDO_SOURCE_SHA=' + 'd' * 40, '-DDARLING_SUDO_RUN_ID=fixture:1', *extra],
            text=True, capture_output=True)

    def catalog(self):
        data = json.loads((self.build / 'guest-metadata/cli.json').read_text())
        self.assertEqual(data['coverage'], 'partial')
        self.assertIs(data['runtime_admitted'], False)
        return {entry['path']: entry for entry in data['entries']}

    def test_default_keeps_the_shim_without_invoking_qualification(self):
        result = self.configure()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.build / 'producer').read_text(), 'shim')
        self.assertFalse((self.root / 'calls').exists())
        entries = self.catalog()
        self.assertEqual(entries['usr/bin/sudo']['mode'], '0755')
        self.assertEqual(len(entries), 9)
        self.assertFalse(any(p.startswith(('usr/share/', 'usr/include/')) for p in entries))

    def test_full_installation_composes_only_the_selected_provider_ownership(self):
        # Compose the installation as src does, after the ordinary tools.
        project = self.source / 'CMakeLists.txt'
        project.write_text(project.read_text().replace(
            'darling_install_guest_metadata_declarations()',
            'include(darling_runtime_file_metadata)\n'
            'darling_declare_sudo_installation_metadata(src/tools)\n'
            'darling_install_guest_metadata_declarations()'))
        result = self.configure('-DDARLING_SUDO_PROVIDER=qualified-stage')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        entries = self.catalog()
        expected = {
            'usr/bin/sudo': ('file', '4755'), 'usr/bin/sudoedit': ('symlink', '0777'),
            'private/etc/pam.d/sudo': ('file', '0644'),
            'private/etc/sudo.conf': ('file', '0644'),
            'private/etc/sudo_logsrvd.conf': ('file', '0644'),
            'private/etc/sudoers': ('file', '0440'),
            'private/etc/sudoers.dist': ('file', '0440'),
            'private/etc/sudoers.d': ('directory', '0750'),
            'private/var/db/sudo': ('directory', '0711'),
            'private/var/db/sudo/lectured': ('directory', '0700'),
            'private/var/run/sudo': ('directory', '0711'),
        }
        self.assertEqual(len(entries), 8 + 54 + len(expected))
        self.assertEqual(entries['usr/bin/sudoedit']['target'], 'sudo')
        for path, (kind, mode) in expected.items():
            entry = entries[path]
            self.assertEqual((entry['type'], entry['mode'], entry['uid'], entry['gid']),
                             (kind, mode, 0, 0), path)
        result = self.configure('-DDARLING_SUDO_PROVIDER=shim')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        entries = self.catalog()
        self.assertEqual(set(entries) & set(expected), {'usr/bin/sudo'})
        self.assertEqual(entries['usr/bin/sudo']['mode'], '0755')
        self.assertEqual(len(entries), 9)

    def test_selected_package_declares_ordinary_tools_libraries_and_public_resources(self):
        result = self.configure('-DDARLING_SUDO_PROVIDER=qualified-stage')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        entries = self.catalog()
        for name in ('sw_vers', 'codesign', 'dsmemberutil', 'darpath', 'derq'):
            entries.pop('usr/bin/' + name)
        for name in ('softwareupdate', 'spctl', 'system_profiler'):
            entries.pop('usr/sbin/' + name)
        self.assertNotIn('usr/bin/sudo', entries)
        self.assertNotIn('usr/bin/sudoedit', entries)
        self.assertFalse(any(path.startswith('private/') for path in entries))
        libdir = 'usr/libexec/sudo'
        expected = {libdir: ('directory', '0755'),
                    libdir + '/libsudo_util.dylib': ('symlink', '0777'),
                    libdir + '/libsudo_util.la': ('file', '0644')}
        for path in ('usr/bin/cvtsudoers', 'usr/bin/sudoreplay', 'usr/sbin/visudo',
                     'usr/sbin/sudo_logsrvd', 'usr/sbin/sudo_sendlog', libdir + '/libsudo_util.0.dylib'):
            expected[path] = ('file', '0755')
        for module in ('audit_json', 'group_file', 'sudo_intercept', 'sudo_noexec', 'sudoers', 'system_group'):
            for suffix in ('.la', '.so'):
                expected[libdir + '/' + module + suffix] = ('file', '0644')
        self.assertEqual(entries.keys() & expected.keys(), expected.keys())
        self.assertEqual(entries[libdir + '/libsudo_util.dylib']['target'], 'libsudo_util.0.dylib')
        for path, (kind, mode) in expected.items():
            entry = entries.pop(path)
            self.assertEqual((entry['type'], entry['mode'], entry['uid'], entry['gid']),
                             (kind, mode, 0, 0), path)
        self.assertEqual(len(entries), 33)
        self.assertEqual({p for p, e in entries.items() if e['type'] == 'directory'},
                         {'usr/share/doc/sudo', 'usr/share/examples', 'usr/share/examples/sudo'})
        link = 'usr/share/man/man8/sudoedit.8'
        self.assertEqual(entries[link]['target'], 'sudo.8')
        self.assertEqual(entries['usr/share/man/man8/sudo.8']['type'], 'file')
        self.assertEqual(entries['usr/include/sudo_plugin.h']['type'], 'file')
        self.assertEqual(entries['usr/share/examples/sudo/sudoers']['type'], 'file')
        for path, entry in entries.items():
            if entry['type'] != 'directory':
                self.assertTrue(path.startswith(('usr/share/doc/sudo/', 'usr/share/examples/sudo/', 'usr/share/man/'))
                                or path == 'usr/include/sudo_plugin.h', path)
            self.assertEqual((entry['uid'], entry['gid']), (0, 0))
            self.assertEqual(entry['mode'], {'directory': '0755', 'file': '0644', 'symlink': '0777'}[entry['type']])
            if entry['type'] == 'symlink':
                self.assertEqual(path, link)

    def test_qualified_selection_removes_shim_and_installs_through_same_cli_component(self):
        result = self.configure('-DDARLING_SUDO_PROVIDER=qualified-stage')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.build / 'producer').read_text(), 'qualified-stage')
        self.assertEqual(json.loads((self.root / 'calls').read_text())[0], 'select')
        script = self.build / 'src/tools/install-sudo-package.cmake'
        destination = self.root / 'package'
        destination.mkdir()
        result = subprocess.run([CMAKE, '-DCMAKE_INSTALL_PREFIX=/usr', '-P', str(script)],
                                env=dict(os.environ, DESTDIR=str(destination)), text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(json.loads((self.root / 'calls').read_text())[0], 'install')
        result = subprocess.run([CMAKE, '-DCMAKE_INSTALL_PREFIX=/usr', '-P', str(script)],
                                env={key: value for key, value in os.environ.items() if key != 'DESTDIR'},
                                text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)

    def test_failed_qualification_cannot_fall_back_to_a_successful_stage(self):
        (self.root / 'reject').touch()
        result = self.configure('-DDARLING_SUDO_PROVIDER=qualified-stage')
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.build / 'producer').exists())

    def test_unknown_provider_and_unqualified_architecture_are_rejected(self):
        for flags in (('-DDARLING_SUDO_PROVIDER=anything',),
                      ('-DDARLING_SUDO_PROVIDER=qualified-stage', '-DDARLING_ARCHS=x86_64;arm64')):
            with self.subTest(flags=flags):
                result = self.configure(*flags)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.root / 'calls').exists())


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
