#!/usr/bin/env python3
"""Historical baseline controls use synthetic native archives, never installs."""
import contextlib
import copy
import io
import json
from pathlib import Path
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import warnings
import zipfile

sys.dont_write_bytecode = True
RECIPE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RECIPE))
import package_artifacts as artifacts
import package_baseline as baseline
from pam_policy import create_parents


class HistoricalBaseline(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='sudo-baseline-control-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.archive = self.root / 'fixture.zip'
        self.spec_path = self.root / 'fixture-spec.json'
        self.version = '0.1.20260609~noble'
        self.roots, self.archives = {}, {}
        self.expected = copy.deepcopy(baseline.load_spec())
        self.expected['id'] = 'synthetic-host-control-not-a-release'
        self.expected['release'] = {'tag': 'synthetic-host-control'}
        self.expected['source_association']['commit'] = '0' * 40
        self.expected['cli_packages'] = {}
        self.expected['anchors'] = {}
        self.executed = self.root / 'script-was-executed'
        dependencies = {
            'darling-cli': 'libc6 (>= 2.2.5), darling-system, darling-cli-gui-common, darling-cli-python2-common',
            'darling-system': 'darling-core',
            'darling-core': 'libc6 (>= 2.38)',
            'darling-cli-gui-common': 'darling-system',
            'darling-cli-python2-common': 'darling-core',
        }
        header = b'\x7fELF\x02\x01\x01' + b'\0' * 9
        header += struct.pack('<HHIQQQIHHHHHH', 3, 62, 1, 128, 64, 0, 0, 64, 56, 1, 0, 0, 0)
        self.native_image = header + b'\0' * 128
        for name, depends in dependencies.items():
            root = self.root / name
            self.roots[name] = root
            root.mkdir()
            create_parents(root, root / 'DEBIAN')
            (root / 'DEBIAN/control').write_text(
                f'Package: {name}\nVersion: {self.version}\nArchitecture: amd64\nSource: darling\n'
                f'Maintainer: Fixture <test@example.invalid>\nDescription: Synthetic archive control\nDepends: {depends}\n')
            if name == 'darling-cli':
                self.put(root, 'usr/libexec/darling/usr/bin/sudo', b'synthetic shim image', 0o755)
            elif name == 'darling-core':
                for path, mode in (('usr/bin/darling', 0o4755), ('usr/bin/darlingserver', 0o755),
                                   ('usr/libexec/darling/usr/libexec/darling/mldr', 0o755)):
                    self.put(root, path, self.native_image, mode)
                self.put(root, 'usr/lib/darling/shutdown-user.sh', b'#!/bin/sh\nexit 71\n', 0o755)
                self.put(root, 'DEBIAN/postinst',
                         ('#!/bin/sh\nprintf unexpected > ' + str(self.executed) + '\n').encode(), 0o755)
            else:
                self.put(root, 'usr/libexec/darling/fixture/' + name, b'synthetic component', 0o644)
            self.build(name)
            value = artifacts.inspect_deb(self.archives[name])
            self.expected['cli_packages'][name] = {
                'archive_member': 'fixture/' + name + '.deb', 'archive_sha256': value['sha256'],
                'archive_size': value['size'],
                'control_fields': {field: value['control'].get(field) for field in baseline.CONTROL_FIELDS},
                'conffiles': value['conffiles'], 'control_members': value['control_members']}
            for path in ('usr/bin/darling', 'usr/bin/darlingserver',
                         'usr/libexec/darling/usr/libexec/darling/mldr',
                         'usr/libexec/darling/usr/bin/sudo', 'usr/lib/darling/shutdown-user.sh'):
                if path in value['members']:
                    self.expected['anchors'][path] = {'package': name,
                        'file': {key: item for key, item in value['members'][path].items() if key != 'header64'},
                        'native_elf': path in baseline.candidate.NATIVE_FILES}
        self.make_zip()

    @staticmethod
    def put(root, name, contents, mode):
        path = root / name
        create_parents(root, path.parent)
        path.write_bytes(contents)
        path.chmod(mode)

    def build(self, name):
        output = self.root / (name + '.deb')
        subprocess.run([artifacts.DPKG_DEB, '--root-owner-group', '-Znone', '--build',
                        str(self.roots[name]), str(output)], check=True, capture_output=True)
        self.archives[name] = output

    def make_zip(self, *, exclude=(), extra=(), update_selected_hashes=False):
        members = []
        with zipfile.ZipFile(self.archive, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            for name, path in self.archives.items():
                if name in exclude:
                    continue
                member = 'fixture/' + name + '.deb'
                archive.write(path, member)
                members.append({'path': member, 'size': path.stat().st_size,
                                'sha256': artifacts.digest(path), 'kind': 'file'})
                if update_selected_hashes:
                    self.expected['cli_packages'][name].update(archive_sha256=artifacts.digest(path),
                                                              archive_size=path.stat().st_size)
            for name, contents, mode in extra:
                info = zipfile.ZipInfo(name)
                info.external_attr = mode << 16
                archive.writestr(info, contents)
                members.append({'path': name, 'size': len(contents),
                                'sha256': baseline.hashlib.sha256(contents).hexdigest(), 'kind': 'file'})
        self.expected['archive'] = {'size': self.archive.stat().st_size,
                                    'sha256': artifacts.digest(self.archive), 'members': members}
        self.spec_path.write_text(json.dumps(self.expected))

    def inspect(self):
        with mock.patch.object(baseline, 'SPEC', self.spec_path):
            return baseline.inspect_baseline(self.archive)

    def parsed(self):
        return baseline.inspect_release(self.archive, self.expected)

    def test_actual_native_reads_never_execute_scripts_or_qualify_runtime(self):
        popen = subprocess.Popen
        calls = []

        def read_only(command, *args, **kwargs):
            self.assertEqual(command[0], artifacts.DPKG_DEB)
            self.assertIn(command[1], ('--ctrl-tarfile', '--fsys-tarfile'))
            self.assertEqual(len(command), 3)
            calls.append(command)
            return popen(command, *args, **kwargs)

        with mock.patch.object(artifacts.subprocess, 'Popen', side_effect=read_only):
            result = self.inspect()
        self.assertEqual(len(calls), 10)
        self.assertEqual(set(result['packages']), set(self.archives))
        self.assertTrue(result['archive_inspection_passed'])
        self.assertIsNone(result['candidate_version_comparison'])
        for name in ('guest_execution', 'installation_changed', 'package_manager_qualified',
                     'native_dependency_resolution_qualified', 'runtime_qualified', 'rollback_qualified',
                     'original_runtime_restoration_qualified'):
            self.assertIs(result[name], False)
        self.assertIs(result['anchor_projection']['observed_runtime'], False)
        self.assertIs(result['source_association']['independent_source_to_binary_provenance_verified'], False)
        self.assertFalse(self.executed.exists())
        self.assertNotIn('package-lifecycle.status', {path.name for path in self.root.rglob('*')})

    def test_production_pins_reject_synthetic_archive_before_native_decoder(self):
        with mock.patch.object(artifacts, 'inspect_deb', side_effect=AssertionError('unexpected decode')):
            with self.assertRaisesRegex(ValueError, 'pinned release'):
                baseline.inspect_baseline(self.archive)

    def test_changed_or_truncated_zip_is_rejected_before_decoding(self):
        original = self.archive.read_bytes()
        for value in (original[:-1], original[:20] + bytes([original[20] ^ 1]) + original[21:]):
            self.archive.write_bytes(value)
            with self.subTest(size=len(value)), self.assertRaisesRegex(ValueError, 'pinned release'):
                self.inspect()

    def test_inputs_changed_during_inspection_cannot_supply_a_receipt(self):
        inspect_deb = artifacts.inspect_deb
        for target in (self.archive, self.spec_path):
            original = target.read_bytes()
            mutated = False

            def change_input(path):
                nonlocal mutated
                result = inspect_deb(path)
                if not mutated:
                    with target.open('ab') as stream:
                        stream.write(b'\n')
                    mutated = True
                return result

            with self.subTest(target=target.name), mock.patch.object(artifacts, 'inspect_deb', side_effect=change_input):
                with self.assertRaisesRegex(ValueError, 'changed during inspection'):
                    self.inspect()
            target.write_bytes(original)

    def test_symlink_input_does_not_replace_a_canonical_archive(self):
        alias = self.root / 'alias.zip'
        alias.symlink_to(self.archive.name)
        with self.assertRaisesRegex(ValueError, 'canonical regular'):
            baseline.inspect_release(alias, self.expected)

    def test_additional_missing_and_duplicate_zip_members_are_rejected(self):
        expected = copy.deepcopy(self.expected['archive']['members'])
        self.make_zip(exclude=('darling-system',))
        with zipfile.ZipFile(self.archive) as archive, self.assertRaisesRegex(ValueError, 'missing or additional'):
            baseline.check_zip_members(archive, expected)
        self.make_zip(extra=(('unlisted.deb', b'not selected', stat.S_IFREG | 0o644),))
        with zipfile.ZipFile(self.archive) as archive, self.assertRaisesRegex(ValueError, 'missing or additional'):
            baseline.check_zip_members(archive, expected)
        self.make_zip()
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', UserWarning)
            with zipfile.ZipFile(self.archive, 'a') as archive:
                archive.writestr('fixture/darling-cli.deb', b'duplicate')
        expected.append(copy.deepcopy(expected[0]))
        with zipfile.ZipFile(self.archive) as archive, self.assertRaisesRegex(ValueError, 'duplicate'):
            baseline.check_zip_members(archive, expected)

    def test_traversal_and_symlink_zip_entries_are_rejected(self):
        for name, mode in (('../outside.deb', stat.S_IFREG | 0o644),
                           ('/outside.deb', stat.S_IFREG | 0o644),
                           ('fixture/alias.deb', stat.S_IFLNK | 0o777)):
            self.make_zip(extra=((name, b'outside', mode),))
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.inspect()
        self.assertFalse((self.root.parent / 'outside.deb').exists())

    def test_unselected_package_bytes_are_also_verified(self):
        self.make_zip(extra=(('fixture/excluded.deb', b'excluded archive bytes', stat.S_IFREG | 0o644),))
        pins = copy.deepcopy(self.expected['archive']['members'])
        self.make_zip(extra=(('fixture/excluded.deb', b'changed archive bytes!', stat.S_IFREG | 0o644),))
        self.expected['archive']['members'] = pins
        with self.assertRaisesRegex(ValueError, 'bytes differ'):
            baseline.inspect_release(self.archive, self.expected)

    def test_expanded_zip_size_is_bounded(self):
        with zipfile.ZipFile(self.archive) as archive, mock.patch.object(baseline, 'MAX_ZIP_BYTES', 1):
            with self.assertRaisesRegex(ValueError, 'uncompressed size'):
                baseline.check_zip_members(archive, self.expected['archive']['members'])

    def test_native_control_identity_is_compared_to_the_reviewed_pin(self):
        control = self.roots['darling-cli'] / 'DEBIAN/control'
        control.write_text(control.read_text().replace('Architecture: amd64', 'Architecture: all'))
        self.build('darling-cli')
        self.make_zip(update_selected_hashes=True)
        with self.assertRaisesRegex(ValueError, 'native package identity'):
            self.inspect()

    def test_maintainer_script_inventory_is_checked_without_running_it(self):
        self.put(self.roots['darling-core'], 'DEBIAN/prerm', b'#!/bin/sh\nexit 79\n', 0o755)
        self.build('darling-core')
        self.make_zip(update_selected_hashes=True)
        with self.assertRaisesRegex(ValueError, 'control payload differs'):
            self.inspect()
        self.assertFalse(self.executed.exists())

    def test_sudo_bytes_and_mode_remain_bound_to_the_historical_anchor(self):
        path = self.roots['darling-cli'] / 'usr/libexec/darling/usr/bin/sudo'
        for contents, mode in ((b'relabelled current candidate', 0o755), (b'synthetic shim image', 0o4755)):
            path.write_bytes(contents)
            path.chmod(mode)
            self.build('darling-cli')
            self.make_zip(update_selected_hashes=True)
            with self.subTest(mode=mode), self.assertRaisesRegex(ValueError, 'anchor owner, bytes or metadata'):
                self.inspect()

    def test_ambiguous_anchor_owner_is_rejected(self):
        packages = self.parsed()
        path = 'usr/libexec/darling/usr/bin/sudo'
        packages['darling-system']['members'][path] = copy.deepcopy(packages['darling-cli']['members'][path])
        with self.assertRaisesRegex(ValueError, 'Competing'):
            baseline.anchor_projection(packages, self.expected)

    def test_missing_internal_dependency_and_unrelated_packages_fail(self):
        packages = self.parsed()
        missing = copy.deepcopy(packages)
        del missing['darling-core']
        with self.assertRaisesRegex(ValueError, 'missing or unsatisfied'):
            baseline.baseline_closure(missing)
        packages['darling-core-native'] = copy.deepcopy(packages['darling-core'])
        with self.assertRaisesRegex(ValueError, 'unrelated'):
            baseline.baseline_closure(packages)

    def test_mixed_versions_and_external_internal_alternatives_fail(self):
        packages = self.parsed()
        packages['darling-core']['control']['version'] = '9.0'
        with self.assertRaisesRegex(ValueError, 'versions differ'):
            baseline.baseline_closure(packages)
        packages['darling-core']['control']['version'] = self.version
        packages['darling-core']['control']['depends'] = 'libc6 | darling-system'
        with self.assertRaisesRegex(ValueError, 'alternatives need native resolution'):
            baseline.baseline_closure(packages)

    def candidate(self, version, *, package='darling-cli', architecture='all', source='darling'):
        control = self.roots['darling-cli'] / 'DEBIAN/control'
        control.write_text(f'Package: {package}\nVersion: {version}\nArchitecture: {architecture}\n'
                           f'Source: {source}\nMaintainer: Fixture <test@example.invalid>\nDescription: Candidate control\n')
        self.build('darling-cli')
        return self.archives['darling-cli']

    def test_actual_strictly_newer_candidate_version_is_only_a_version_result(self):
        path = self.candidate('0.1.20261202~resolute-1')
        result = baseline.compare_candidate(path, self.version)
        self.assertTrue(result['strictly_older'])
        self.assertEqual(result['candidate']['archive_sha256'], artifacts.digest(path))
        self.assertFalse(result['upgrade_qualified'])
        self.assertFalse(result['candidate_source_or_selected_payload_verified'])

    def test_equal_or_older_candidate_versions_cannot_manufacture_an_upgrade(self):
        for version in (self.version, '0.1.20260222~noble', '0.1.20260609~noble~pre1'):
            path = self.candidate(version)
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, 'not strictly older'):
                baseline.compare_candidate(path, self.version)

    def test_version_comparison_uses_debian_epoch_order(self):
        path = self.candidate('1:0.1~fixture')
        self.assertTrue(baseline.compare_candidate(path, self.version)['strictly_older'])

    def test_wrong_candidate_identity_cannot_supply_version_evidence(self):
        for values in ({'package': 'darling-core'}, {'architecture': 'amd64'}, {'source': 'other-source'}):
            path = self.candidate('0.1.20261202~resolute-1', **values)
            with self.subTest(values=values), self.assertRaisesRegex(ValueError, 'actual current darling-cli'):
                baseline.compare_candidate(path, self.version)

    def test_cli_has_no_user_supplied_provenance_override(self):
        output = self.root / 'receipt.json'
        result = subprocess.run([sys.executable, str(RECIPE / 'package_baseline.py'),
                                 '--archive', str(self.archive), '--output', str(output),
                                 '--spec', str(self.spec_path)], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(output.exists())

    def test_cli_preserves_existing_output(self):
        output = self.root / 'receipt.json'
        output.write_text('earlier evidence\n')
        result = subprocess.run([sys.executable, str(RECIPE / 'package_baseline.py'),
                                 '--archive', str(self.archive), '--output', str(output)], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(output.read_text(), 'earlier evidence\n')

    def test_timeout_cannot_write_a_success_receipt(self):
        output = self.root / 'receipt.json'
        with mock.patch.object(sys, 'argv', ['package_baseline.py', '--archive', str(self.archive),
                                            '--output', str(output)]), \
                mock.patch.object(baseline, 'inspect_baseline', side_effect=TimeoutError('bounded control')), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(baseline.main(), 1)
        self.assertFalse(output.exists())

    def test_specification_cannot_promote_unverified_source_build_provenance(self):
        self.expected['source_association']['independent_source_to_binary_provenance_verified'] = True
        self.spec_path.write_text(json.dumps(self.expected))
        with self.assertRaisesRegex(ValueError, 'provenance claim'):
            self.inspect()


if __name__ == '__main__':
    unittest.main()
