#!/usr/bin/env python3
"""Host-only stopped-prefix transaction controls; no guest ownership proof."""
import hashlib
import importlib.util
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('install_account', HERE / 'install-account.py')
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)
engine = installer.transaction


class PrefixInstallation(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='pam-prefix-control-')
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.prefix, self.stage, self.journal = [self.work / name for name in ('prefix', 'stage', 'transaction')]
        account = self.prefix / 'private/etc'
        account.mkdir(parents=True)
        for name, text in {'passwd': 'root:*:0:0:System:/var/root:/bin/sh\n',
                           'master.passwd': 'root:*:0:0::0:0:System:/var/root:/bin/sh\n',
                           'group': 'wheel:*:0:root\n'}.items():
            path = account / name
            path.write_text(text)
            path.chmod(0o600 if name == 'master.passwd' else 0o644)
        self.before = {name: engine.object_receipt(account / name)
                       for name in installer.preparation.ACCOUNT_FILES}
        self.manifest = installer.preparation.prepare(self.prefix, self.stage,
            'darling-sudo-test-auth', 60010, 60020, include_sudo_service=True)

    def write_manifest(self):
        (self.stage / 'manifest.json').write_text(json.dumps(self.manifest))

    def plan(self):
        return installer.prepare_transaction(self.stage, self.prefix, self.journal,
                                             'a' * 40, '1:1', 'b' * 64)

    def originals_equal(self):
        for name, receipt in self.before.items():
            self.assertEqual(engine.object_receipt(self.prefix / 'private/etc' / name), receipt)

    def test_direct_private_plan_has_exact_scope(self):
        plan = installer.prepare_transaction(self.stage, self.prefix, self.journal,
                                             'a' * 40, '1:1', 'b' * 64, native_private=True)
        private = set()
        for item in plan['files']:
            target = item['installed']
            owner = [target['uid'], target['gid']]
            if item['guest'] in installer.PRIVATE_INPUTS:
                private.add(item['guest'])
                self.assertEqual((owner, target['mode']), ([0, 0], 0o600))
            else:
                self.assertEqual(owner, plan['native_owner'])
        self.assertEqual(private, installer.PRIVATE_INPUTS)
        self.assertFalse(plan['guest_ownership_qualified'])
        self.assertFalse(plan['authentication_qualified'])
        installer.restore_transaction(plan, self.journal)
        self.originals_equal()

    def test_temporary_copy_starts_private(self):
        temporary = self.work / 'partial'
        previous = os.umask(0)
        try:
            with mock.patch.object(engine.shutil, 'copyfileobj', side_effect=OSError('stop')):
                with self.assertRaises(OSError):
                    engine.copy_payload(self.prefix / 'private/etc/master.passwd', temporary,
                                        (os.getuid(), os.getgid()))
            self.assertEqual(temporary.stat().st_mode & 0o7777, 0o600)
        finally:
            os.umask(previous)

    def test_public_account_source_is_bound_and_excludes_private_files(self):
        plan = self.plan()
        state = installer.apply_transaction(plan, self.journal)
        files = installer.public_account_payloads(plan, state, self.prefix, self.journal)
        self.assertEqual(set(files), {'passwd', 'group'})
        for name, content in files.items():
            self.assertEqual(content, (self.prefix / 'private/etc' / name).read_bytes())
        with mock.patch.object(installer.os, 'pread', return_value=b'changed'):
            with self.assertRaises(ValueError):
                installer.public_account_payloads(plan, state, self.prefix, self.journal)
        installer.restore_transaction(plan, self.journal)
        self.originals_equal()

    def test_native_storage_owners_are_separate_from_required_guest_identities(self):
        plan = self.plan()
        native_owner = [self.prefix.stat().st_uid, self.prefix.stat().st_gid]
        self.assertEqual(plan['native_owner'], native_owner)
        self.assertFalse(plan['guest_ownership_qualified'])
        self.assertFalse(plan['authentication_qualified'])
        self.assertFalse(plan['preserved'])
        for item in plan['files']:
            self.assertEqual([item['installed']['uid'], item['installed']['gid']], native_owner)
        for item in plan['directories']:
            self.assertEqual(item['native_owner'], native_owner)
        homes = {item['guest']: item['native_owner'] for item in plan['directories'] if item['guest'].startswith('Users/')}
        self.assertEqual(homes, {'Users/' + self.manifest['accounts'][role]: native_owner
                                for role in ('valid', 'locked', 'denied_shell')})
        guest_homes = {item['path']: [item['guest_uid'], item['guest_gid']]
                       for item in self.manifest['files'] if item.get('kind') == 'directory'}
        self.assertEqual(guest_homes, {'Users/darling-sudo-test-auth': [60010, 60020],
            'Users/darling-sudo-test-auth-locked': [60011, 60020],
            'Users/darling-sudo-test-auth-shell': [60012, 60020]})
        for item in self.manifest['files']:
            if item.get('kind', 'file') == 'file':
                self.assertEqual((item['guest_uid'], item['guest_gid']), (0, 0))
        self.assertEqual(json.loads((self.stage / 'manifest.json').read_text()), self.manifest)
        self.originals_equal()

    def test_private_catalog_matches_every_staged_object(self):
        plan = self.plan()
        directory = self.journal / 'guest-metadata'
        catalog = json.loads((directory / 'accounts.json').read_text())
        self.assertIs(catalog['runtime_admitted'], False)
        self.assertEqual(catalog['coverage'], 'partial')
        self.assertEqual(len(catalog['entries']), 10)
        self.assertCountEqual(catalog['entries'], [
            dict(path=item['path'], type=item.get('kind', 'file'), mode=item['mode'],
                 uid=item['guest_uid'], gid=item['guest_gid']) for item in self.manifest['files']])
        payloads = json.loads((directory / 'payloads.manifest').read_text())
        self.assertEqual(payloads['declarations'], plan['guest_metadata_sha256']['generation.manifest'])
        self.assertCountEqual([(row['path'], row['sha256']) for row in payloads['files']],
                              [(item['path'], item['sha256']) for item in self.manifest['files']
                               if item.get('kind', 'file') == 'file'])
        installer.apply_transaction(plan, self.journal)
        self.assertFalse((self.prefix / 'guest-metadata').exists())
        (directory / 'accounts.json').unlink()
        installer.restore_transaction(plan, self.journal)
        self.originals_equal()

    def test_mount_observation_binds_exact_stopped_object_identities(self):
        plan = self.plan()
        state = installer.apply_transaction(plan, self.journal)
        installer.verify_installed(plan, state, self.prefix, self.journal)
        installer.seal_mount_observation(plan, state, self.journal)
        receipt = self.journal / 'mount-observation'
        fields = receipt.read_text(encoding='ascii').splitlines()
        self.assertEqual((fields[0], len(fields)), ('darling-pam-mount-observation 2', 8))
        rows = []
        for name in sorted(item['path'] for item in self.manifest['files']):
            info = (self.prefix / name).stat(follow_symlinks=False)
            rows.append(f'{name}\t{info.st_dev}\t{info.st_ino}\n')
        self.assertEqual(fields[-1], hashlib.sha256(''.join(rows).encode('ascii')).hexdigest())

        incomplete = dict(state, installed={})
        with self.assertRaisesRegex(ValueError, 'Incomplete stopped account object identities'):
            installer.seal_mount_observation(plan, incomplete, self.journal)
        with self.assertRaises(FileExistsError):
            installer.seal_mount_observation(plan, state, self.journal)
        installer.restore_transaction(plan, self.journal)
        self.originals_equal()

    def test_stopped_home_scope_requires_complete_pinned_directory(self):
        plan = self.plan()
        state = installer.apply_transaction(plan, self.journal)
        home = self.prefix / 'Users/darling-sudo-test-auth'
        scope = installer.verify_installed(plan, state, self.prefix, self.journal, home_scope=True)
        self.assertEqual(scope['root'], {
            'path': 'Users/darling-sudo-test-auth', 'type': 'directory',
            'mode': '0700', 'uid': 60010, 'gid': 60020,
        })
        self.assertIs(scope['runtime_admitted'], False)
        self.assertEqual(scope['children'], [])
        self.assertEqual((scope['device'], scope['inode']), (home.stat().st_dev, home.stat().st_ino))
        self.assertEqual(scope['declarations_sha256'], plan['guest_metadata_sha256']['generation.manifest'])
        receipt = self.journal / 'stopped-home-scope'
        installer.seal_home_scope(self.journal, scope)
        with self.assertRaises(FileExistsError):
            installer.seal_home_scope(self.journal, scope)
        self.assertEqual(receipt.stat().st_mode & 0o777, 0o600)
        self.assertEqual(receipt.read_text(encoding='ascii').splitlines(), [
            'darling-pam-stopped-home 1', plan['source'], plan['run_id'],
            str(self.prefix.stat().st_dev), str(self.prefix.stat().st_ino),
            scope['declarations_sha256'], scope['root']['path'], '60010', '60020', '0700',
            str(home.stat().st_dev), str(home.stat().st_ino),
        ])
        child = home / '.unexpected'
        child.symlink_to('/private/etc')
        # A nonempty home cannot describe a complete root-only scope. The
        # existing stopped verification still accepts legitimate contents.
        installer.verify_installed(plan, state, self.prefix, self.journal)
        with self.assertRaisesRegex(ValueError, 'home is not empty'):
            installer.verify_installed(plan, state, self.prefix, self.journal, home_scope=True)
        child.unlink()

        contract = installer.publisher_contract()
        scan = contract.bounded_names

        def add_child_after_scan(descriptor, limit):
            observed = scan(descriptor, limit)
            child.touch()
            return observed

        with mock.patch.object(installer, 'publisher_contract', return_value=contract), \
                mock.patch.object(contract, 'bounded_names', side_effect=add_child_after_scan):
            with self.assertRaisesRegex(ValueError, 'Installed account object changed'):
                installer.verify_installed(plan, state, self.prefix, self.journal, home_scope=True)
        child.unlink()
        installer.restore_transaction(plan, self.journal)
        self.originals_equal()

    def test_catalog_changes_prevent_mutation(self):
        plan = self.plan()
        directory = self.journal / 'guest-metadata'
        for name in plan['guest_metadata_sha256']:
            with self.subTest(name=name):
                path = directory / name
                contents = path.read_bytes()
                path.write_bytes(contents + b' ')
                with self.assertRaisesRegex(ValueError, 'catalog changed'):
                    installer.apply_transaction(plan, self.journal)
                path.write_bytes(contents)
                self.originals_equal()
        (directory / 'extra.json').touch()
        with self.assertRaisesRegex(ValueError, 'catalog directory'):
            installer.apply_transaction(plan, self.journal)
        self.originals_equal()

    def test_detached_home_catalog_publishes_one_bound_scope(self):
        plan = self.plan()
        state = installer.apply_transaction(plan, self.journal)
        scope = installer.verify_installed(plan, state, self.prefix, self.journal, home_scope=True)
        installer.seal_home_scope(self.journal, scope)
        artifact = self.journal / 'home-catalog-input'
        seal = self.journal / 'stopped-home-scope'
        seal.chmod(0o644)
        with self.assertRaisesRegex(ValueError, 'seal must be a private regular file'):
            installer.prepare_home_catalog(plan, state, self.prefix, self.journal, mock.Mock())
        seal.chmod(0o600)
        original = seal.read_bytes()
        seal.write_bytes(original.replace(b'60010', b'60011'))
        with self.assertRaisesRegex(ValueError, 'differs from its checked receipt'):
            installer.prepare_home_catalog(plan, state, self.prefix, self.journal, mock.Mock())
        seal.write_bytes(original)

        stopped = mock.Mock(side_effect=ValueError('guest running'))
        with self.assertRaisesRegex(ValueError, 'guest running'):
            installer.prepare_home_catalog(plan, state, self.prefix, self.journal, stopped)
        self.assertFalse(artifact.exists())
        self.assertFalse(list(self.journal.glob('.home-catalog-*')))

        stopped = mock.Mock()
        installer.prepare_home_catalog(plan, state, self.prefix, self.journal, stopped)
        stopped.assert_called_once_with()
        metadata = artifact / 'metadata'
        catalog = json.loads((metadata / 'accounts.json').read_bytes())
        self.assertEqual(catalog['entries'], [scope['root']])
        payloads = json.loads((metadata / 'payloads.manifest').read_bytes())
        self.assertEqual(payloads['files'], [])
        receipt = (artifact / 'receipt.json').read_bytes()
        result = json.loads(receipt)
        self.assertIs(result['runtime_admitted'], False)
        self.assertEqual(result['metadata_sha256'], installer.catalog_receipt(metadata))
        self.assertEqual(result['stopped_scope_sha256'],
                         hashlib.sha256((self.journal / 'stopped-home-scope').read_bytes()).hexdigest())
        with self.assertRaises(FileExistsError):
            installer.prepare_home_catalog(plan, state, self.prefix, self.journal, stopped)
        self.assertFalse(list(self.journal.glob('.home-catalog-*')))
        self.assertEqual((artifact / 'receipt.json').read_bytes(), receipt)
        installer.restore_transaction(plan, self.journal)
        self.originals_equal()

    def test_plan_retains_each_validated_original_native_owner(self):
        # Simulate distinct source owners without chowning to unrelated host
        # IDs. The separate apply/restore control uses actual native metadata.
        owners = {}
        for offset, filename in enumerate(installer.preparation.ACCOUNT_FILES):
            owners[filename] = (os.getuid() + 10000 + offset, os.getgid() + 20000 + offset)
            self.manifest['source_native_metadata'][filename].update(
                uid=owners[filename][0], gid=owners[filename][1])
        self.write_manifest()
        read_contents = installer.preparation.regular_contents

        def source_contents(path):
            contents, metadata = read_contents(path)
            if path.parent == self.prefix / 'private/etc' and path.name in owners:
                metadata.update(uid=owners[path.name][0], gid=owners[path.name][1])
            return contents, metadata

        with mock.patch.object(installer.preparation, 'regular_contents', side_effect=source_contents):
            plan = self.plan()
        for item in plan['files']:
            filename = item['guest'].removeprefix('private/etc/')
            owner = owners.get(filename, tuple(plan['native_owner']))
            self.assertEqual((item['installed']['uid'], item['installed']['gid']), owner)
        self.originals_equal()

    def test_apply_and_restore_preserve_original_native_objects(self):
        original = self.prefix / 'private/etc/passwd'
        alias = self.prefix / 'original-passwd-alias'
        os.link(original, alias)
        os.setxattr(original, 'user.pam-fixture', b'original')
        self.before['passwd'] = engine.object_receipt(original)
        plan = self.plan()
        state = installer.apply_transaction(plan, self.journal)
        self.assertEqual(state['status'], 'installed')
        for filename, receipt in self.before.items():
            current = engine.object_receipt(self.prefix / 'private/etc' / filename)
            self.assertEqual((current['uid'], current['gid']), (receipt['uid'], receipt['gid']))
            self.assertEqual(current['mode'], 0o600 if filename == 'master.passwd' else 0o644)
        self.assertEqual((self.prefix / 'private/etc/pam.d/sudo').read_bytes(), installer.preparation.SERVICE.encode())
        self.assertEqual(alias.stat().st_ino, self.before['passwd']['inode'])
        result = installer.restore_transaction(plan, self.journal)
        self.assertEqual(result['status'], 'restored')
        self.originals_equal()
        self.assertEqual(original.stat().st_ino, alias.stat().st_ino)
        self.assertFalse((self.prefix / 'private/etc/pam.d/sudo').exists())
        self.assertFalse((self.prefix / 'opt/darling-pam-contracts/correct-password').exists())

    def test_private_files_and_homes_remain_accessible_to_native_prefix_owner(self):
        plan = self.plan()
        state = installer.apply_transaction(plan, self.journal)
        private_files = ['private/etc/master.passwd',
                         'opt/darling-pam-contracts/correct-password',
                         'opt/darling-pam-contracts/wrong-password']
        for relative in private_files:
            path = self.prefix / relative
            self.assertEqual(path.stat().st_mode & 0o7777, 0o600)
            with path.open('r+') as stream:
                self.assertTrue(stream.read())
        for role in ('valid', 'locked', 'denied_shell'):
            home = self.prefix / 'Users' / self.manifest['accounts'][role]
            self.assertEqual(home.stat().st_mode & 0o7777, 0o700)
            self.assertEqual((home.stat().st_uid, home.stat().st_gid), tuple(plan['native_owner']))
            marker = home / 'native-access-control'
            marker.write_text('ordinary native prefix owner')
            marker.unlink()
        installer.verify_installed(plan, state, self.prefix, self.journal)
        installer.restore_transaction(plan, self.journal)
        self.originals_equal()

    def test_missing_or_changed_source_refuses_before_journal(self):
        (self.prefix / 'private/etc/group').write_text('wheel:*:0:root\nother:*:5:\n')
        with self.assertRaises(ValueError):
            self.plan()
        self.assertFalse(self.journal.exists())

    def test_changed_source_metadata_refuses_before_journal(self):
        (self.prefix / 'private/etc/passwd').chmod(0o640)
        with self.assertRaises(ValueError):
            self.plan()
        self.assertFalse(self.journal.exists())

    def test_source_snapshot_must_match_and_records_must_be_preserved(self):
        source = self.stage / 'originals/passwd'
        source.write_text('different:*:3:3:Fixture:/:/bin/sh\n')
        with self.assertRaises(ValueError):
            self.plan()
        self.originals_equal()

    def test_absent_destinations_are_rechecked(self):
        path = self.prefix / 'private/etc/pam.d/sudo'
        path.parent.mkdir()
        path.write_text('existing administrator service')
        with self.assertRaises(ValueError):
            self.plan()
        self.assertEqual(path.read_text(), 'existing administrator service')
        self.originals_equal()

    def test_symlink_parents_cannot_redirect_fixture_writes(self):
        target = self.work / 'outside'
        target.mkdir()
        (self.prefix / 'Users').symlink_to(target)
        with self.assertRaises(ValueError):
            self.plan()
        self.assertFalse(any(target.iterdir()))
        self.originals_equal()

    def test_unlisted_payloads_and_alias_inconsistency_are_rejected(self):
        extra = self.stage / 'stage/private/etc/unlisted'
        extra.write_text('extra')
        with self.assertRaises(ValueError):
            self.plan()
        extra.unlink()
        self.manifest['include_sudo_service'] = False
        self.write_manifest()
        with self.assertRaises(ValueError):
            self.plan()
        self.originals_equal()

    def test_manifest_cannot_omit_absence_or_reassign_fixture_owners(self):
        self.manifest['must_be_absent'].remove('private/etc/pam.d/sudo')
        self.write_manifest()
        with self.assertRaises(ValueError):
            self.plan()
        self.manifest['must_be_absent'].append('private/etc/pam.d/sudo')
        self.manifest['files'][-1]['guest_uid'] = 0
        self.write_manifest()
        with self.assertRaises(ValueError):
            self.plan()
        self.originals_equal()

    def test_failed_apply_recovers_exact_originals_and_partial_temporary(self):
        plan = self.plan()
        real_copy = engine.copy_payload

        def broken_copy(source, temporary, owner):
            if source.name == 'master.passwd':
                temporary.write_bytes(b'partial fixture')
                raise OSError('injected copy failure')
            real_copy(source, temporary, owner)

        with mock.patch.object(engine, 'copy_payload', side_effect=broken_copy):
            with self.assertRaises(OSError):
                installer.apply_transaction(plan, self.journal)
        installer.restore_transaction(plan, self.journal)
        self.originals_equal()
        self.assertFalse(any(self.prefix.rglob('.sudo-delivery-*')))

    def test_changed_installed_input_blocks_all_restore(self):
        plan = self.plan()
        installer.apply_transaction(plan, self.journal)
        password = self.prefix / 'opt/darling-pam-contracts/correct-password'
        password.write_text('intervening writer\n')
        before = engine.object_receipt(self.prefix / 'private/etc/passwd')
        with self.assertRaises(ValueError):
            installer.restore_transaction(plan, self.journal)
        self.assertEqual(engine.object_receipt(self.prefix / 'private/etc/passwd'), before)
        self.assertEqual(password.read_text(), 'intervening writer\n')

    def test_new_guest_state_is_retained_without_deleting_home(self):
        plan = self.plan()
        installer.apply_transaction(plan, self.journal)
        marker = self.prefix / 'Users/darling-sudo-test-auth/session-state'
        marker.write_text('created by guest fixture')
        result = installer.restore_transaction(plan, self.journal)
        self.assertIn('Users/darling-sudo-test-auth', result['retained_state_directories'])
        self.assertEqual(marker.read_text(), 'created by guest fixture')
        self.originals_equal()

    def test_replaced_or_changed_empty_home_is_preserved(self):
        plan = self.plan()
        state = installer.apply_transaction(plan, self.journal)
        replaced = self.prefix / 'Users/darling-sudo-test-auth'
        saved = self.prefix / 'saved-home'
        replaced.rename(saved)
        replaced.mkdir(mode=0o700)
        with self.assertRaisesRegex(ValueError, 'account directory changed'):
            installer.verify_installed(plan, state, self.prefix, self.journal)
        changed = self.prefix / 'Users/darling-sudo-test-auth-locked'
        changed.chmod(0o750)
        result = installer.restore_transaction(plan, self.journal)
        self.assertTrue(replaced.is_dir())
        self.assertEqual(changed.stat().st_mode & 0o7777, 0o750)
        self.assertIn('Users/darling-sudo-test-auth', result['retained_state_directories'])
        self.assertIn('Users/darling-sudo-test-auth-locked', result['retained_state_directories'])
        self.originals_equal()

    def test_identical_account_copy_does_not_inherit_installation_identity(self):
        plan = self.plan()
        state = installer.apply_transaction(plan, self.journal)
        path = self.prefix / 'private/etc/group'
        held = self.work / 'installed-group'
        path.rename(held)
        shutil.copy2(held, path)
        self.assertEqual(engine.installed_receipt(path), engine.installed_receipt(held))
        with self.assertRaisesRegex(ValueError, 'account file changed'):
            installer.verify_installed(plan, state, self.prefix, self.journal)
        with self.assertRaisesRegex(ValueError, 'Installed object changed'):
            installer.restore_transaction(plan, self.journal)
        self.assertEqual(engine.object_receipt(self.prefix / 'private/etc/passwd'),
                         state['installed']['private/etc/passwd'])
        held.replace(path)
        installer.restore_transaction(plan, self.journal)
        self.originals_equal()

    def test_installed_batch_retains_original_file_and_rejects_renamed_binding(self):
        plan = self.plan()
        installer.apply_transaction(plan, self.journal)
        path = self.prefix / 'private/etc/group'
        held = self.work / 'installed-group'
        with self.assertRaisesRegex(ValueError, 'Installed account object changed'):
            with installer.installed_objects(self.prefix, plan, installer.publisher_contract()) as objects:
                descriptor, original = objects['private/etc/group']
                descriptors = [fd for fd, unused_info in objects.values()]
                self.assertEqual(original.st_mode & 0o7777, 0o644)
                path.rename(held)
                shutil.copy2(held, path)
                self.assertEqual(os.fstat(descriptor).st_ino, held.stat().st_ino)
                self.assertNotEqual(os.fstat(descriptor).st_ino, path.stat().st_ino)
        for fd in descriptors:
            with self.assertRaises(OSError):
                os.fstat(fd)
        held.replace(path)
        installer.restore_transaction(plan, self.journal)
        self.originals_equal()

    def test_installed_batch_rejects_mount_change_and_closes_open_objects(self):
        plan = self.plan()
        installer.apply_transaction(plan, self.journal)
        contract = installer.publisher_contract()
        mount_id = contract.mount_id
        directory = self.prefix / 'private/etc'
        inode = directory.stat().st_ino
        before = len(os.listdir('/proc/self/fd'))

        def foreign_mount(descriptor):
            actual = mount_id(descriptor)
            return actual + int(os.fstat(descriptor).st_ino == inode)

        with mock.patch.object(contract, 'mount_id', side_effect=foreign_mount):
            with self.assertRaisesRegex(ValueError, 'crosses the stopped prefix mount'):
                with installer.installed_objects(self.prefix, plan, contract):
                    self.fail('Foreign mount was accepted')
        self.assertEqual(len(os.listdir('/proc/self/fd')), before)
        installer.restore_transaction(plan, self.journal)
        self.originals_equal()

    def test_replaced_home_symlink_blocks_restore_before_file_changes(self):
        plan = self.plan()
        installer.apply_transaction(plan, self.journal)
        home = self.prefix / 'Users/darling-sudo-test-auth'
        home.rmdir()
        home.symlink_to('/private/etc')
        before = engine.object_receipt(self.prefix / 'private/etc/passwd')
        with self.assertRaises(ValueError):
            installer.restore_transaction(plan, self.journal)
        self.assertEqual(engine.object_receipt(self.prefix / 'private/etc/passwd'), before)

    def test_prepared_no_effects_restores_without_live_stage(self):
        plan = self.plan()
        (self.stage / 'manifest.json').unlink()
        state = installer.restore_transaction(plan, self.journal)
        self.assertEqual(state['status'], 'restored')
        self.assertTrue(state['no_effects'])
        self.originals_equal()

    def test_changed_native_prefix_owner_refuses_apply_and_keeps_restore_available(self):
        plan = self.plan()
        changed_owner = (plan['native_owner'][0] + 1, plan['native_owner'][1])
        with mock.patch.object(installer, 'native_prefix_owner', return_value=changed_owner):
            with self.assertRaises(ValueError):
                installer.apply_transaction(plan, self.journal)
            state = installer.restore_transaction(plan, self.journal)
        self.assertEqual(state['status'], 'restored')
        self.assertTrue(state['no_effects'])
        self.originals_equal()

    def test_installed_summary_reports_only_public_native_metadata(self):
        plan = self.plan()
        state = installer.apply_transaction(plan, self.journal)
        summary = installer.public_summary(plan, state)
        fields = {'kind', 'uid', 'gid', 'mode'}
        self.assertEqual(summary['original_native_metadata'], {
            'private/etc/' + name: {key: receipt[key] for key in fields}
            for name, receipt in self.before.items()
        })
        installed = summary['installed_native_metadata']
        self.assertTrue({item['path'] for item in self.manifest['files']} <= installed.keys())
        for name, receipt in installed.items():
            actual = engine.object_receipt(self.prefix / name)
            self.assertEqual(receipt, {key: actual[key] for key in fields})
        self.assertFalse(summary['guest_ownership_qualified'])
        self.assertFalse(summary['authentication_qualified'])
        output = json.dumps(summary)
        for item in self.manifest['files']:
            if 'sha256' in item:
                self.assertNotIn(item['sha256'], output)
        for filename in ('correct-password', 'wrong-password'):
            password = (self.stage / 'stage/opt/darling-pam-contracts' / filename).read_text().strip()
            self.assertNotIn(password, output)
        self.assertNotIn('source_sha256', output)
        self.assertNotIn('xattrs_sha256', output)
        self.assertNotIn('inode', output)

    def test_shutdown_verification_keeps_installer_stdout_json_only(self):
        # Run a harmless stand-in child using the real check_runner stream routing.
        probe = self.work / 'runtime-stopped.py'
        probe.write_text('print("Verified Darling shutdown")\n')
        with mock.patch.dict(os.environ, {'GITHUB_ACTIONS': 'true', 'RUNNER_ENVIRONMENT': 'github-hosted',
                'GITHUB_REPOSITORY': 'burdettadam/darling', 'RUNNER_TEMP': str(self.work.parent)}), \
                mock.patch.object(os, 'geteuid', return_value=0), \
                mock.patch.object(engine, '__file__', str(self.work / 'delivery-transaction.py')), \
                (self.work / 'diagnostic').open('w+') as diagnostic, \
                mock.patch.object(sys, 'stderr', diagnostic):
            args = (self.work, Path('/usr/libexec/darling'), Path('/usr/bin/darling'))
            engine.check_runner(*args)
            diagnostic.seek(0)
            self.assertEqual(diagnostic.read(), 'Verified Darling shutdown\n')
            probe.write_text('raise SystemExit(1)\n')
            with self.assertRaises(subprocess.CalledProcessError):
                engine.check_runner(*args)

    def test_guest_owner_mismatch_can_be_reproduced_from_native_install_receipt(self):
        # Reproduce the observed owner projection failure without starting a
        # guest or changing the fixture's ownership.
        metadata = installer.pam_fixture_metadata
        paths, expected = metadata.direct_stat_request(self.manifest)
        rows = expected.encode().splitlines()
        installed = {}
        observed = []
        for path, row in zip(paths, rows):
            ids, name = row.split(b' ', 1)
            mode = ids.split(b':')[2]
            if path == '/opt/sudo-upstream/etc/sudo.conf':
                observed.append(row)
                continue
            installed[path[1:]] = {'uid': 1001, 'gid': 1001}
            observed.append(b'1001:1001:' + mode + b' ' + name)
        summary = {'status': 'installed', 'guest_ownership_qualified': False,
                   'authentication_qualified': False, 'installed_native_metadata': installed}
        raw = b'\n'.join(observed) + b'\n'
        self.assertEqual(metadata.native_owner_correlation(expected.encode(), raw, summary), (10, 10))
        self.assertEqual(len(metadata.metadata_differences(expected.encode(), raw)), 10)
        self.assertEqual(metadata.native_owner_correlation(expected.encode(),
            raw.replace(b'1001:1001:', b'1002:1001:', 1), summary), (10, 9))
        self.assertIsNone(metadata.native_owner_correlation(expected.encode(), raw[:-1], summary))
        self.assertIsNone(metadata.native_owner_correlation(expected.encode(), raw,
            dict(summary, guest_ownership_qualified=True)))
        self.assertIsNone(metadata.native_owner_correlation(expected.encode(),
            raw.replace(b' /private/etc/passwd', b' /wrong', 1), summary))
        spec = importlib.util.spec_from_file_location('pam_receipt_ledger', HERE.parent / 'acceptance.py')
        ledger = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ledger)
        for name, data in (
                ('account-stage/manifest.json', json.dumps(self.manifest).encode()),
                ('results/pam-metadata-paths.txt', ('\n'.join(paths) + '\n').encode()),
                ('results/pam-metadata-expected.txt', expected.encode()),
                ('logs/pam-metadata.log', raw),
                ('logs/pam-account-native-metadata.json', json.dumps(summary).encode())):
            path = self.work / 'direct-contracts' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        with self.assertRaisesRegex(ValueError, '10/10 guest owner mismatches match installed native owners'):
            ledger.guest_stat_evidence(self.work)
        (self.work / 'direct-contracts/logs/pam-metadata.log').write_bytes(expected.encode())
        self.assertEqual(len(ledger.guest_stat_evidence(self.work)), 4)

    def test_scope_requires_overall_work_and_disjoint_plain_paths(self):
        with mock.patch.dict(os.environ, {'SUDO_DARLING_EXPERIMENT': str(self.work),
                                        'SUDO_UID': str(os.getuid()),
                                        'SUDO_GID': str(os.getgid())}):
            installer.owned_paths(self.work, self.prefix, self.journal, self.stage)
            with self.assertRaises(ValueError):
                installer.owned_paths(self.work, self.prefix, self.prefix / 'nested', self.stage)
            with self.assertRaises(ValueError):
                installer.owned_paths(self.work, self.prefix, self.journal, self.prefix)
            with self.assertRaises(ValueError):
                installer.owned_paths(self.work, self.work / '../outside', self.journal, self.stage)
            with mock.patch.dict(os.environ, {'SUDO_DARLING_EXPERIMENT': str(self.prefix)}):
                with self.assertRaises(ValueError):
                    installer.owned_paths(self.work, self.prefix, self.journal, self.stage)

    def test_application_requires_invoking_native_ids_but_restore_does_not_reselect_owners(self):
        with mock.patch.dict(os.environ, {'SUDO_DARLING_EXPERIMENT': str(self.work),
                                        'SUDO_UID': str(os.getuid()),
                                        'SUDO_GID': str(os.getgid())}):
            for owner in ((os.getuid() + 1, os.getgid()), (os.getuid(), os.getgid() + 1)):
                with mock.patch.object(installer, 'native_prefix_owner', return_value=owner):
                    with self.assertRaises(ValueError):
                        installer.owned_paths(self.work, self.prefix, self.journal, self.stage)
                    installer.owned_paths(self.work, self.prefix, self.journal)
        self.assertFalse(self.journal.exists())
        self.originals_equal()

    def test_cli_cannot_mutate_a_local_prefix(self):
        environment = dict(os.environ, SUDO_DARLING_EXPERIMENT=str(self.work),
                           SUDO_UID=str(os.getuid()), SUDO_GID=str(os.getgid()))
        environment.pop('GITHUB_ACTIONS', None)
        result = subprocess.run([sys.executable, str(HERE / 'install-account.py'), 'apply',
            '--work', str(self.work), '--prefix', str(self.prefix), '--transaction', str(self.journal),
            '--stage', str(self.stage), '--source-sha', 'a' * 40, '--run-id', '1:1'],
            env=environment, text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.journal.exists())
        self.originals_equal()


if __name__ == '__main__':
    unittest.main()
