#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ordinary real-file controls for explicit Composefs selection publication.

The positive writer uses its permanent development kind. No root precondition,
verity measurement, mount, helper execution or guest admission is fabricated.
"""

import errno
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
PROGRAM = ROOT / 'tools/install/select-composefs-installation.py'
SPEC = importlib.util.spec_from_file_location('composefs_selection', PROGRAM)
selection = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(selection)
contract = selection.contract


class SelectionPublication(unittest.TestCase):
    def setUp(self):
        if os.getuid() == 0 or os.getgid() == 0:
            self.skipTest('these controls require a fully ordinary native account')
        self.temporary = tempfile.TemporaryDirectory(prefix='darling-composefs-selection-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        for name in ('code', 'generation', 'mount', 'repo', 'repo/objects', 'repo/images', 'repo/objects/cc'):
            (self.root / name).mkdir(mode=0o700)
        self.helper = self.root / 'code/darling-composefs-mount'
        self.helper.write_bytes(b'ordinary hashing fixture; never executed or claimed as a static helper\n')
        self.helper.chmod(0o700)
        self.manifest = {
            'format': 1, 'kind': 'darling-development-image-generation', 'generation_id': 'a' * 32,
            'native_root_protection_observed': False, 'development_untrusted': True,
            'runtime_admitted': False, 'root': {'uid': 2345, 'gid': 6789, 'mode': '0750'},
        }
        self.manifest_path = self.root / 'generation/generation.json'
        self.manifest_path.write_bytes(contract.encoded(self.manifest))
        self.manifest_path.chmod(0o600)
        (self.root / 'repo/meta.json').write_bytes(b'{"fixture":"ordinary-unmounted"}\n')
        (self.root / 'repo/meta.json').chmod(0o600)
        self.image = self.root / 'repo/objects/cc' / ('c' * 62)
        self.image.write_bytes(b'ordinary image-path fixture without verity\n')
        self.image.chmod(0o600)
        self.registration = self.root / 'repo/images' / ('c' * 64)
        self.registration.symlink_to('../objects/cc/' + 'c' * 62)
        self.choice = selection.authored('a' * 32, contract.digest(self.manifest_path.read_bytes()),
                                        'c' * 64, 'd' * 32, contract.digest(self.helper.read_bytes()), 4201, 4202)

    def test_writable_inventory_binds_exact_selector_and_empty_mount(self):
        # Byte-format controls only. No native publication or admission.
        directory = dict(path='private/var/run/state', type='directory', uid=0, gid=0, mode='0711')
        manifest = contract.encoded(dict(self.manifest, kind='darling-installed-image-generation',
                                         native_root_protection_observed=True, development_untrusted=False,
                                         entries=[directory]))
        choice = dict(self.choice, format=2, manifest_sha256=contract.digest(manifest),
                      guest_device=101, guest_stat_source='backing-observation',
                      guest_stat_flags=0, guest_stat_generation=0)
        raw = contract.encoded(choice)
        args = dict(mount=directory['path'], volume_id='e' * 32, generation='f' * 64,
                    guest_device=102, guest_stat_source='backing-observation',
                    guest_stat_flags=0, guest_stat_generation=0)
        seed = contract.json_input(selection.writable_inventory(raw, manifest, **args))
        self.assertEqual(seed['seed'], [directory])
        self.assertEqual(seed['selection_sha256'], contract.digest(raw))
        self.assertIs(seed['guest_activation'], False)
        names = [args['mount'], args['mount'] + '/entry']
        resume = contract.json_input(selection.writable_inventory(raw, manifest, resume=names, **args))
        self.assertEqual(resume['resume'], names)
        self.assertNotIn('seed', resume)
        committed = contract.json_input(selection.writable_inventory(raw, manifest, resume='committed', **args))
        self.assertEqual(committed['resume'], 'committed')
        self.assertNotIn('seed', committed)
        with self.assertRaises(ValueError):
            selection.writable_inventory(raw, manifest, resume='unknown', **args)
        for change in (dict(guest_device=101), dict(volume_id=choice['volume_id']),
                       dict(resume=names * 2), dict(resume=names + ['outside']),
                       dict(mount='private/var'), dict(generation='0' * 64)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                selection.writable_inventory(raw, manifest, **dict(args, **change))
        with self.assertRaises(ValueError):
            selection.writable_inventory(raw, manifest + b' ', **args)

    def publish(self, **arguments):
        return selection.publish_development_component(self.root, self.choice, **arguments)

    def refused(self, **arguments):
        with self.assertRaises(selection.SelectionError) as caught:
            self.publish(**arguments)
        receipt = caught.exception.receipt
        self.assertEqual(receipt['status'], 'failed')
        for field in contract.FALSE_QUALIFICATIONS:
            self.assertIs(receipt[field], False)
        return receipt

    def test_actual_production_cli_refuses_ordinary_identity_before_path_access(self):
        absent = self.root / 'must-not-exist'
        command = [sys.executable, '-I', '-B', str(PROGRAM), '--installation', str(absent)]
        for name in ('generation_id', 'manifest_sha256', 'image_fsverity_sha256', 'volume_id',
                     'helper_sha256', 'launcher_uid', 'launcher_gid'):
            command += ['--' + name.replace('_', '-'), str(self.choice[name])]
        result = subprocess.run(command, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 2, result.stderr)
        receipt = json.loads(result.stdout)
        self.assertEqual(receipt['status'], 'blocked')
        self.assertIn('native UID and GID zero', receipt['reason'])
        self.assertFalse(receipt['selection_published'])
        self.assertFalse(absent.exists())

    def test_real_publication_preserves_explicit_policy_and_permanent_development_kind(self):
        before = self.manifest_path.read_bytes()
        receipt = self.publish()
        destination = self.root / 'selection.json'
        raw = destination.read_bytes()
        result = json.loads(raw)
        self.assertEqual(receipt['status'], 'development-selection-published')
        self.assertTrue(receipt['selection_published'])
        self.assertFalse(receipt['image_fsverity_measured'])
        self.assertFalse(receipt['native_root_protection_observed'])
        self.assertTrue(receipt['development_untrusted'])
        self.assertEqual(result, {**self.choice, 'kind': selection.DEVELOPMENT_KIND})
        self.assertLessEqual(len(raw), 4096)
        self.assertEqual(receipt['selection_sha256'], contract.digest(raw))
        observed = destination.stat()
        self.assertEqual((observed.st_uid, observed.st_gid, stat.S_IMODE(observed.st_mode), observed.st_nlink),
                         (os.getuid(), os.getgid(), 0o600, 1))
        self.assertEqual(before, self.manifest_path.read_bytes())
        self.assertEqual(self.manifest['root'], {'uid': 2345, 'gid': 6789, 'mode': '0750'})
        self.assertEqual(sorted(path.name for path in self.root.iterdir()),
                         ['code', 'generation', 'mount', 'repo', 'selection.json'])
        for field in contract.FALSE_QUALIFICATIONS:
            self.assertIs(receipt[field], False)

    def test_noncanonical_choices_and_activation_cannot_write(self):
        cases = [('generation_id', 'A' * 32), ('generation_id', '../x'), ('manifest_sha256', '0' * 64),
                 ('image_fsverity_sha256', 'C' * 64), ('volume_id', '0' * 32),
                 ('helper_sha256', 'short'), ('launcher_uid', True), ('launcher_uid', 0),
                 ('launcher_gid', 4294967295), ('format', True), ('guest_activation', True),
                 ('kind', selection.DEVELOPMENT_KIND), ('unknown', 'value')]
        original = self.choice.copy()
        for field, value in cases:
            with self.subTest(field=field, value=value):
                self.choice = {**original, field: value}
                receipt = self.refused()
                self.assertFalse(receipt['publication_attempted'])
                self.assertFalse((self.root / 'selection.json').exists())
        self.choice = original

    def test_format_two_publication_preserves_complete_reporting_selection(self):
        self.choice = {**self.choice, 'format': 2, 'guest_device': 301,
                       'guest_stat_source': 'backing-observation', 'guest_stat_flags': 0,
                       'guest_stat_generation': 57}
        receipt = self.publish()
        self.assertEqual(receipt['status'], 'development-selection-published')
        raw = (self.root / 'selection.json').read_bytes()
        self.assertEqual(json.loads(raw), {**self.choice, 'kind': selection.DEVELOPMENT_KIND})
        self.assertFalse(receipt['trusted_selection_qualified'])
        self.assertFalse(receipt['runtime_admitted'])
        self.assertEqual(receipt['selection_sha256'], contract.digest(raw))

    def test_format_two_refuses_missing_or_invalid_reporting_values(self):
        original = {**self.choice, 'format': 2, 'guest_device': 301,
                    'guest_stat_source': 'backing-observation', 'guest_stat_flags': 0,
                    'guest_stat_generation': 57}
        for field, value in (
                ('guest_device', 0), ('guest_device', -1), ('guest_device', 2147483648),
                ('guest_device', True), ('guest_stat_source', 'invented'),
                ('guest_stat_flags', -1), ('guest_stat_flags', 4294967296),
                ('guest_stat_generation', True), ('guest_stat_generation', None),
                ('format', 1), ('guest_activation', True)):
            with self.subTest(field=field, value=value):
                self.choice = {**original, field: value}
                self.assertFalse(self.refused()['publication_attempted'])
        for field in ('guest_device', 'guest_stat_source', 'guest_stat_flags', 'guest_stat_generation'):
            self.choice = {name: value for name, value in original.items() if name != field}
            self.assertFalse(self.refused()['publication_attempted'])
        self.assertFalse((self.root / 'selection.json').exists())
        self.choice = original

    def test_mismatched_explicit_manifest_or_helper_refuses_before_publication(self):
        original = self.choice.copy()
        for field, value in (('generation_id', 'b' * 32), ('manifest_sha256', 'b' * 64),
                             ('helper_sha256', 'b' * 64)):
            with self.subTest(field=field):
                self.choice = {**original, field: value}
                receipt = self.refused()
                self.assertEqual(receipt['pending_cleanup'], 'not-created')
        self.choice = original
        self.manifest_path.write_bytes(contract.encoded({**self.manifest, 'kind': 'darling-installed-image-generation'}))
        self.choice['manifest_sha256'] = contract.digest(self.manifest_path.read_bytes())
        self.assertIn('provenance', self.refused()['reason'])

    def test_symlink_hardlink_or_writable_helper_cannot_supply_selected_code(self):
        contents = self.helper.read_bytes()
        other = self.root / 'code/other'
        self.helper.rename(other)
        self.helper.symlink_to('other')
        self.refused()
        self.helper.unlink()
        os.link(other, self.helper)
        self.refused()
        self.helper.unlink()
        self.helper.write_bytes(contents)
        self.helper.chmod(0o722)
        self.refused()
        self.assertFalse((self.root / 'selection.json').exists())

    def test_selected_repository_registration_and_empty_target_are_required(self):
        self.registration.unlink()
        self.registration.symlink_to('../objects/cc/wrong')
        self.assertIn('registered image', self.refused()['reason'])
        self.registration.unlink()
        self.registration.symlink_to('../objects/cc/' + 'c' * 62)
        (self.root / 'mount/occupied').write_bytes(b'preserve this')
        self.assertIn('mount target', self.refused()['reason'])
        self.assertEqual((self.root / 'mount/occupied').read_bytes(), b'preserve this')

    def test_existing_record_and_strict_generation_store_are_never_replaced(self):
        self.publish()
        destination = self.root / 'selection.json'
        original = destination.read_bytes(), destination.stat().st_ino
        self.refused()
        self.assertEqual((destination.read_bytes(), destination.stat().st_ino), original)
        store = self.root / 'store'
        store.mkdir(mode=0o700)
        (store / ('generation-' + 'a' * 32)).mkdir(mode=0o700)
        with self.assertRaises(selection.SelectionError):
            selection.publish_development_component(store, self.choice)
        self.assertEqual([path.name for path in store.iterdir()], ['generation-' + 'a' * 32])

    def test_input_change_before_rename_refuses_and_removes_only_owned_pending(self):
        def change(point):
            if point == 'before-publication':
                self.helper.write_bytes(b'changed selected helper')
        receipt = self.refused(fault=change)
        self.assertFalse(receipt['publication_attempted'])
        self.assertEqual(receipt['pending_cleanup'], 'removed-owned')
        self.assertFalse((self.root / receipt['pending_name']).exists())
        self.assertFalse((self.root / 'selection.json').exists())

    def test_pending_name_substitution_is_retained_without_deleting_foreign_object(self):
        def substitute(point):
            if point == 'before-publication':
                pending, = self.root.glob('.selection-pending-*')
                pending.rename(self.root / 'held-original')
                pending.write_bytes(b'foreign replacement must survive')
        receipt = self.refused(fault=substitute)
        self.assertEqual(receipt['pending_cleanup'], 'retained-unverified')
        self.assertEqual((self.root / receipt['pending_name']).read_bytes(), b'foreign replacement must survive')
        self.assertTrue((self.root / 'held-original').exists())

    def test_postrename_sync_failure_retains_published_record_and_reports_failure(self):
        def fail(point):
            if point == 'published':
                raise OSError(errno.EIO, 'injected before directory synchronization')
        receipt = self.refused(fault=fail)
        self.assertTrue(receipt['publication_attempted'])
        self.assertIs(receipt['selection_published'], True)
        self.assertEqual(receipt['pending_cleanup'], 'published-retained')
        self.assertEqual(json.loads((self.root / 'selection.json').read_bytes())['kind'], selection.DEVELOPMENT_KIND)

    def test_postrename_mode_change_retains_record_without_success(self):
        def change(point):
            if point == 'published':
                (self.root / 'selection.json').chmod(0o644)
        receipt = self.refused(fault=change)
        self.assertIs(receipt['selection_published'], True)
        self.assertIn('published selection metadata', receipt['reason'])
        self.assertEqual(stat.S_IMODE((self.root / 'selection.json').stat().st_mode), 0o644)

    def test_installation_root_remains_private_through_publication(self):
        def change(point):
            if point == 'published':
                self.root.chmod(0o755)
        receipt = self.refused(fault=change)
        self.assertIs(receipt['selection_published'], True)
        self.assertIn('installation root must remain private', receipt['reason'])
        self.assertTrue((self.root / 'selection.json').is_file())

    def test_kernel_no_replace_collision_preserves_competing_record(self):
        rename = contract.rename_no_replace
        def compete(*arguments):
            (self.root / 'selection.json').write_bytes(b'competing installer record')
            rename(*arguments)
        with mock.patch.object(contract, 'rename_no_replace', side_effect=compete):
            receipt = self.refused()
        self.assertTrue(receipt['publication_attempted'])
        self.assertEqual((self.root / 'selection.json').read_bytes(), b'competing installer record')
        self.assertTrue((self.root / receipt['pending_name']).is_file())

    def test_ambiguous_rename_result_retains_actual_output(self):
        rename = contract.rename_no_replace
        def ambiguous(*arguments):
            rename(*arguments)
            raise OSError(errno.EIO, 'injected loss of rename acknowledgment')
        with mock.patch.object(contract, 'rename_no_replace', side_effect=ambiguous):
            receipt = self.refused()
        self.assertTrue(receipt['publication_attempted'])
        self.assertIsNone(receipt['selection_published'])
        self.assertTrue((self.root / 'selection.json').is_file())

    def test_nonblocking_installer_lock_refuses_second_writer(self):
        with contract.opened(str(self.root), contract.DIRECTORY) as held:
            selection.fcntl.flock(held, selection.fcntl.LOCK_EX | selection.fcntl.LOCK_NB)
            receipt = self.refused()
        self.assertEqual(receipt['pending_cleanup'], 'not-created')
        self.assertFalse((self.root / 'selection.json').exists())

    def test_public_verity_abi_and_actual_nonverity_refusal(self):
        compiler = shutil.which('cc')
        self.assertIsNotNone(compiler, 'public ABI control requires a C compiler')
        source = self.root / 'public-verity.c'
        binary = self.root / 'public-verity'
        source.write_text('#include <stdio.h>\n#include <sys/ioctl.h>\n#include <linux/fsverity.h>\n'
                          'int main(void) { printf("%lu %zu %u\\n", (unsigned long)FS_IOC_MEASURE_VERITY, '
                          'sizeof(struct fsverity_digest), FS_VERITY_HASH_ALG_SHA256); return 0; }\n')
        subprocess.run([compiler, '-Wall', '-Wextra', '-Werror', str(source), '-o', str(binary)],
                       check=True, capture_output=True, timeout=15)
        result = subprocess.run([str(binary)], check=True, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.stdout, f'{selection.MEASURE_VERITY} 4 1\n')
        with contract.opened(str(self.image), contract.READ) as descriptor:
            with self.assertRaises(OSError) as caught:
                selection.measure_verity(descriptor)
        self.assertIn(caught.exception.errno, (errno.ENODATA, errno.EOPNOTSUPP, errno.ENOTTY))


if __name__ == '__main__':
    unittest.main()
