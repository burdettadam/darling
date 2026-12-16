#!/usr/bin/env python3
"""Host-only transaction controls; no guest lifecycle or authentication proof."""
import importlib.util
import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock


sys.dont_write_bytecode = True
RECIPE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RECIPE))
spec = importlib.util.spec_from_file_location('transaction', RECIPE / 'delivery-transaction.py')
transaction = importlib.util.module_from_spec(spec)
spec.loader.exec_module(transaction)
spec = importlib.util.spec_from_file_location('delivery_fixtures', RECIPE / 'tests/delivery.py')
delivery_fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(delivery_fixtures)
CMAKE, CTEST = (sys.argv[1:3] if len(sys.argv) == 3 else (None, None))


class Transaction(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='sudo-transaction-control-')
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.stage, self.runtime, self.journal = [self.base / name for name in ('stage', 'runtime', 'journal')]
        for path in (self.stage, self.runtime, self.journal):
            path.mkdir()
        for name in transaction.delivery.REQUIRED_FILES:
            path = self.stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('new fixture: ' + name)
        (self.stage / 'usr/bin/sudo').chmod(0o4755)
        (self.stage / 'etc/sudoers').chmod(0o440)
        old = self.runtime / 'usr/bin/sudo'
        old.parent.mkdir(parents=True)
        old.write_text('original shim fixture')
        old.chmod(0o755)
        (self.runtime / 'private/etc').mkdir(parents=True)
        (self.runtime / 'etc').symlink_to('/private/etc')
        self.config = self.runtime / 'private/etc/sudoers'
        self.config.write_text('preserve existing policy')
        self.config.chmod(0o440)

    def plan(self):
        return transaction.make_plan(self.stage, self.runtime, (os.getuid(), os.getgid()))

    def test_apply_and_restore_keep_original_object_identity_and_configuration(self):
        original = transaction.object_receipt(self.runtime / 'usr/bin/sudo')
        config = transaction.object_receipt(self.config)
        plan = self.plan()
        state = transaction.apply_plan(plan, self.journal)
        self.assertEqual(state['status'], 'installed')
        installed = self.runtime / 'usr/bin/sudo'
        self.assertEqual(installed.read_bytes(), (self.stage / 'usr/bin/sudo').read_bytes())
        self.assertEqual(installed.stat().st_mode & 0o7777, 0o4755)
        self.assertEqual(transaction.object_receipt(self.config), config)
        state = transaction.restore_plan(plan, self.journal)
        self.assertEqual(state['status'], 'restored')
        self.assertEqual(transaction.object_receipt(installed), original)
        self.assertEqual(transaction.object_receipt(self.config), config)
        self.assertFalse((self.runtime / 'usr/sbin/visudo').exists())

    def test_hardlink_alias_and_xattrs_survive_original_object_restore(self):
        original = self.runtime / 'usr/bin/sudo'
        alias = self.runtime / 'old-alias'
        os.link(original, alias)
        os.setxattr(original, 'user.delivery-fixture', b'original metadata')
        before = transaction.object_receipt(original)
        plan = self.plan()
        transaction.apply_plan(plan, self.journal)
        self.assertEqual(alias.read_text(), 'original shim fixture')
        transaction.restore_plan(plan, self.journal)
        self.assertEqual(transaction.object_receipt(original), before)
        self.assertEqual(original.stat().st_ino, alias.stat().st_ino)
        self.assertEqual(os.getxattr(original, 'user.delivery-fixture'), b'original metadata')

    def test_stage_or_runtime_changes_refuse_before_any_installation(self):
        plan = self.plan()
        original = (self.runtime / 'usr/bin/sudo').read_bytes()
        (self.stage / 'usr/sbin/visudo').write_text('changed stage')
        with self.assertRaises(ValueError):
            transaction.apply_plan(plan, self.journal)
        self.assertEqual((self.runtime / 'usr/bin/sudo').read_bytes(), original)
        self.assertFalse((self.journal / 'state.json').exists())

    def test_mtime_only_stage_change_is_rejected_before_moving_original(self):
        plan = self.plan()
        original = transaction.object_receipt(self.runtime / 'usr/bin/sudo')
        staged = self.stage / 'usr/bin/sudo'
        before = staged.stat()
        os.utime(staged, ns=(before.st_atime_ns, before.st_mtime_ns + 1000000000))
        with self.assertRaises(ValueError):
            transaction.apply_plan(plan, self.journal)
        self.assertEqual(transaction.object_receipt(self.runtime / 'usr/bin/sudo'), original)
        self.assertFalse((self.journal / 'objects').exists())

    def test_incorrect_temporary_copy_is_rejected_and_original_is_restorable(self):
        original = transaction.object_receipt(self.runtime / 'usr/bin/sudo')
        plan = self.plan()
        real_copy = transaction.copy_payload

        def incorrect_copy(source, temporary, owner):
            real_copy(source, temporary, owner)
            if source.name == 'sudo':
                temporary.chmod(0o644)

        with mock.patch.object(transaction, 'copy_payload', side_effect=incorrect_copy):
            with self.assertRaises(ValueError):
                transaction.apply_plan(plan, self.journal)
        transaction.restore_plan(plan, self.journal)
        self.assertEqual(transaction.object_receipt(self.runtime / 'usr/bin/sudo'), original)

    def test_intervening_image_or_config_edit_refuses_all_restore(self):
        plan = self.plan()
        transaction.apply_plan(plan, self.journal)
        installed = self.runtime / 'usr/sbin/visudo'
        before = transaction.object_receipt(installed)
        self.config.chmod(0o640)
        with self.assertRaises(ValueError):
            transaction.restore_plan(plan, self.journal)
        self.assertEqual(transaction.object_receipt(installed), before)
        self.config.chmod(0o440)
        (self.runtime / 'usr/bin/sudo').write_text('intervening binary edit')
        with self.assertRaises(ValueError):
            transaction.restore_plan(plan, self.journal)
        self.assertEqual(transaction.object_receipt(installed), before)

    def test_failed_copy_can_restore_moved_original(self):
        before = transaction.object_receipt(self.runtime / 'usr/bin/sudo')
        plan = self.plan()
        real_copy = transaction.copy_payload

        def fail_sudo(source, temporary, owner):
            if source.name == 'sudo':
                temporary.write_bytes(b'partial fixture')
                raise OSError('injected copy failure')
            return real_copy(source, temporary, owner)

        with mock.patch.object(transaction, 'copy_payload', side_effect=fail_sudo):
            with self.assertRaises(OSError):
                transaction.apply_plan(plan, self.journal)
        transaction.restore_plan(plan, self.journal)
        self.assertEqual(transaction.object_receipt(self.runtime / 'usr/bin/sudo'), before)
        self.assertFalse(any(self.runtime.rglob('.sudo-delivery-*')))

    def test_new_runtime_state_is_preserved_during_rollback(self):
        state = self.stage / 'var/db/sudo'
        state.mkdir(parents=True)
        plan = self.plan()
        transaction.apply_plan(plan, self.journal)
        marker = self.runtime / 'var/db/sudo/runtime-state'
        marker.write_text('guest-created state fixture')
        result = transaction.restore_plan(plan, self.journal)
        self.assertEqual(marker.read_text(), 'guest-created state fixture')
        self.assertIn('var/db/sudo', result['retained_state_directories'])

    def test_guest_directory_links_cannot_escape_the_runtime(self):
        (self.runtime / 'etc').unlink()
        (self.runtime / 'etc').symlink_to('/../../host-etc')
        with self.assertRaises(ValueError):
            self.plan()

    def test_all_prerequisites_required_and_delivery_target_is_not_circular(self):
        report = {'receipt': {'status': 'passed', 'sha256': 'c' * 64}, 'gates': [
            {'gate': 'Real PAM and account/session', 'status': 'not_run'},
            {'gate': 'Normal-path fresh/upgrade/persistence/rollback', 'status': 'not_run'},
            {'gate': 'Package-manager install, upgrade and removal', 'status': 'not_run'}]}
        with mock.patch.object(transaction.acceptance, 'collect', return_value=report), \
                mock.patch.object(transaction, 'verify_live_sources', return_value='c' * 64) as verifier:
            with self.assertRaises(ValueError):
                transaction.prerequisite_report(self.base, 'a' * 40, '1:1')
            verifier.assert_not_called()
            report['gates'][0]['status'] = 'passed'
            self.assertEqual(transaction.prerequisite_report(self.base, 'a' * 40, '1:1'), report)
            verifier.assert_called_once_with(self.base, 'a' * 40)
            verifier.side_effect = ValueError('actual installed image changed')
            with self.assertRaises(ValueError):
                transaction.prerequisite_report(self.base, 'a' * 40, '1:1')

    def test_live_verification_uses_existing_manifest_and_drops_native_root(self):
        receipt = self.base / 'runtime-inputs.json'
        receipt.write_text('{}')
        checksum = transaction.acceptance.digest(receipt)
        environment = {'DARLING_SRC': str(self.base / 'darling'), 'SUDO_SRC': str(self.base / 'sudo'),
                       'DARLING_PREFIX': '/usr', 'INPUT_MANIFEST': str(receipt),
                       'SUDO_UID': '1001', 'SUDO_GID': '1002'}
        with mock.patch.dict(os.environ, environment), \
                mock.patch.object(transaction.acceptance, 'source_receipt',
                                  return_value={'status': 'passed', 'sha256': checksum}), \
                mock.patch.object(transaction.pwd, 'getpwuid', return_value=SimpleNamespace(pw_dir='/home/runner')), \
                mock.patch.object(transaction.subprocess, 'run',
                                  return_value=subprocess.CompletedProcess([], 0, '', '')) as invoke:
            self.assertEqual(transaction.verify_live_sources(self.base, 'a' * 40), checksum)
            self.assertIn(str(RECIPE / 'manifest.py'), invoke.call_args.args[0])
            self.assertEqual(invoke.call_args.kwargs['user'], 1001)
            self.assertEqual(invoke.call_args.kwargs['group'], 1002)
            self.assertEqual(invoke.call_args.kwargs['extra_groups'], [])
            self.assertEqual(invoke.call_args.kwargs['env']['HOME'], '/home/runner')
            self.assertEqual(invoke.call_args.kwargs['env'].get('GIT_CONFIG_GLOBAL'), os.environ.get('GIT_CONFIG_GLOBAL'))
            invoke.return_value = subprocess.CompletedProcess([], 1, '', 'changed image')
            with self.assertRaises(ValueError):
                transaction.verify_live_sources(self.base, 'a' * 40)

    def test_cli_cannot_apply_outside_the_public_hosted_runner(self):
        environment = dict(os.environ)
        environment.pop('GITHUB_ACTIONS', None)
        result = subprocess.run([sys.executable, str(RECIPE / 'delivery-transaction.py'), 'prepare',
            '--work', str(self.base), '--transaction', str(self.base / 'new-journal'),
            '--source-sha', 'a' * 40, '--run-id', '1:1', '--stage', str(self.stage),
            '--build', str(self.base / 'build'), '--runtime-root', str(self.runtime)],
            env=environment, text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.base / 'new-journal').exists())

    def configure(self, scenario='fresh', extra=()):
        build = self.base / ('ctest-' + scenario)
        result = subprocess.run([CMAKE, '-S', str(RECIPE / 'delivery-runtime'), '-B', str(build),
            '-DDELIVERY_SCENARIO=' + scenario, '-DGUEST_RUNNER=/bin/false',
            '-DGUEST_REAL_UID=1001', '-DGUEST_REAL_GID=1001',
            '-DCOMMAND_CONTRACT_GUEST_BINARY=/opt/fixture/driver',
            '-DCOMMAND_PROBE_GUEST_BINARY=/opt/fixture/probe',
            '-DPAM_GUEST_BINARY=/opt/fixture/pam', '-DPAM_FIXTURE_USER=darling-sudo-test-fixture',
            '-DPAM_SERVICE=sudo',
            '-DSUDO_AUTH_GUEST_BINARY=/opt/fixture/sudo-auth',
            '-DSUDO_AUTH_PROBE_GUEST_BINARY=/opt/fixture/session-probe',
            '-DPAM_FIXTURE_UID=60010', '-DPAM_FIXTURE_GID=60020', '-DPAM_UNKNOWN_UID=60013',
            '-DPAM_CORRECT_PASSWORD_FILE=/opt/fixture/correct',
            '-DPAM_WRONG_PASSWORD_FILE=/opt/fixture/wrong', *extra], text=True, capture_output=True)
        return result, build

    @unittest.skipUnless(CMAKE and CTEST, 'CMake/CTest paths supplied by registered recipe test')
    def test_normal_path_project_reuses_all_twenty_four_cases_in_each_scenario(self):
        for scenario in ('fresh', 'existing', 'restarted'):
            result, build = self.configure(scenario)
            self.assertEqual(result.returncode, 0, result.stderr)
            discovery = subprocess.run([CTEST, '-N'], cwd=build, text=True, capture_output=True)
            self.assertEqual(discovery.returncode, 0, discovery.stderr)
            self.assertIn('Total Tests: 24', discovery.stdout)
            self.assertIn('guest-sudo-policy.direct-root', discovery.stdout)
            self.assertIn('guest-sudo-command.signal-pty', discovery.stdout)
            self.assertIn('guest-pam.password-lifecycle', discovery.stdout)
            for name in ('correct-password', 'wrong-password', 'unknown-account', 'locked-account', 'session-close'):
                self.assertIn('guest-sudo-auth.' + name, discovery.stdout)
            files = '\n'.join(path.read_text() for path in build.rglob('CTestTestfile.cmake'))
            self.assertIn('/usr/bin/sudo', files)
            self.assertIn('/usr/sbin/visudo', files)
            self.assertNotIn('/opt/sudo-upstream/bin/sudo', files)

    @unittest.skipUnless(CMAKE and CTEST, 'CMake/CTest paths supplied by registered recipe test')
    def test_delivery_project_refuses_isolated_sudo_and_unknown_lifecycle(self):
        result, unused = self.configure(extra=('-DGUEST_SUDO=/opt/sudo-upstream/bin/sudo',))
        self.assertNotEqual(result.returncode, 0)
        result, unused = self.configure(scenario='unknown')
        self.assertNotEqual(result.returncode, 0)

    @unittest.skipUnless(CMAKE and CTEST, 'CMake/CTest paths supplied by registered recipe test')
    def test_delivery_project_requires_the_production_pam_service(self):
        result, unused = self.configure(extra=('-DPAM_SERVICE=darling-sudo-test',))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('PAM_SERVICE must be sudo', result.stderr)


class SystemInventoryBinding(unittest.TestCase):
    """Synthetic system phase evidence; these controls never qualify a guest."""

    def setUp(self):
        self.fixture = delivery_fixtures.Delivery('test_records_exact_images_and_transitive_pam_dependencies')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.work, self.runtime = self.fixture.root, self.fixture.runtime
        self.stage, self.build = self.work / 'sudo-system-stage', self.work / 'sudo-system-build'
        self.fixture.stage.rename(self.stage)
        self.fixture.build.rename(self.build)
        self.fixture.stage, self.fixture.build = self.stage, self.build
        self.journal = self.work / 'transaction'
        self.source, self.run_id = 'd' * 40, '1:1'
        self.runtime_digest = transaction.delivery.digest(self.build / 'input-manifest.json')
        self.inventory = self.fixture.inspect()
        self.assertEqual(self.inventory['blockers'], [])
        transaction.save(self.work / 'inventory-control.json', self.inventory)
        (self.work / 'logs').mkdir()
        (self.work / 'inventory-control.json').rename(self.work / 'logs/delivery-inventory.json')
        (self.work / 'results/phases').mkdir(parents=True)
        identity = {'format': 1, 'phase': 'system', 'source': self.source, 'run_id': self.run_id,
            'invocation': 'a' * 32, 'runtime_before': self.runtime_digest,
            'verified_runtime_before': self.runtime_digest, 'command_sha256': 'b' * 64}
        started = self.work / transaction.acceptance.phase_record_path('system', started=True)
        transaction.save(started, identity)
        outputs = {name: transaction.acceptance.output_digest(self.work, name)
                   for name in transaction.acceptance.expected_outputs('system')}
        seal = dict(identity, completed=True, command_status=0, runtime_after=self.runtime_digest,
                    verified_runtime_after=self.runtime_digest, problems=[], outputs=outputs,
                    started_sha256=transaction.delivery.digest(started))
        transaction.save(self.work / transaction.acceptance.phase_record_path('system'), seal)
        phase = transaction.acceptance.inspect_phase(self.work, 'system', self.source, self.run_id,
                                                    self.runtime_digest)
        self.assertEqual(phase['status'], 'passed')
        self.report = {'source': self.source, 'run_id': self.run_id,
            'receipt': {'status': 'passed', 'sha256': self.runtime_digest}, 'phases': {'system': phase}}

    def verify(self, stage=None, build=None):
        return transaction.verified_system_inventory(self.work, stage or self.stage, self.runtime,
                                                     build or self.build, self.report)

    def invoke(self, command, stage=None, build=None):
        arguments = [str(RECIPE / 'delivery-transaction.py'), command,
            '--work', str(self.work), '--transaction', str(self.journal),
            '--source-sha', self.source, '--run-id', self.run_id,
            '--runtime-root', str(self.runtime)]
        if command == 'prepare':
            arguments += ['--stage', str(stage or self.stage), '--build', str(build or self.build)]
        prerequisites = mock.Mock(return_value=self.report)
        if command == 'restore':
            prerequisites.side_effect = AssertionError('restore must not require passing prerequisites')
        # Only the public-runner/preexisting-prerequisite boundary is mocked.
        # Inventory checks and the temporary-tree transaction remain real.
        with mock.patch.object(sys, 'argv', arguments), \
                mock.patch.object(transaction, 'check_runner'), \
                mock.patch.object(transaction, 'prerequisite_report', prerequisites), \
                contextlib.redirect_stdout(io.StringIO()):
            return transaction.main()

    def test_exact_inventory_is_bound_during_preparation(self):
        inspection, checksum = self.verify()
        self.assertEqual(inspection, self.inventory)
        self.assertEqual(checksum, transaction.delivery.digest(self.work / 'logs/delivery-inventory.json'))
        self.assertEqual(self.invoke('prepare'), 0)
        plan = json.loads((self.journal / 'plan.json').read_text())
        self.assertEqual(plan['inventory_sha256'], checksum)
        self.assertEqual(plan['stage_inventory'], self.inventory['files'])
        self.assertEqual(json.loads((self.journal / 'state.json').read_text())['status'], 'prepared')
        self.assertFalse((self.runtime / 'usr/bin/sudo').exists())

    def test_coherent_image_configuration_and_signing_rewrite_is_not_a_new_qualification(self):
        (self.stage / 'usr/bin/sudo').write_bytes(delivery_fixtures.image('/usr/lib/libSystem.B.dylib') + b'changed')
        (self.stage / 'usr/bin/sudo').chmod(0o4755)
        (self.build / 'config.h').write_text('#define HAVE_PAM 1\n#define OTHER_BUILD_SETTING 1\n')
        self.fixture.receipt()
        # Ordinary inspection accepts this internally consistent new build.
        # It must still fail against the actual previously sealed inventory.
        self.assertEqual(self.fixture.inspect()['blockers'], [])
        with self.assertRaises(ValueError):
            self.invoke('prepare')
        self.assertFalse(self.journal.exists())
        self.assertFalse((self.runtime / 'usr/bin/sudo').exists())

    def test_unsigned_staged_policy_changes_cannot_reuse_old_inventory(self):
        policy = self.stage / 'etc/sudoers'
        policy.chmod(0o640)
        policy.write_text('different synthetically valid policy\n')
        policy.chmod(0o440)
        self.assertIn('Staged /etc/sudoers differs from its build receipt', self.fixture.inspect()['blockers'])
        with self.assertRaises(ValueError):
            self.invoke('prepare')
        self.assertFalse(self.journal.exists())

        # Even a consistent new distribution and build receipt cannot
        # replace the inventory sealed by the earlier system phase.
        copy = self.stage / 'etc/sudoers.dist'
        copy.chmod(0o640)
        copy.write_bytes(policy.read_bytes())
        copy.chmod(0o440)
        self.fixture.receipt()
        self.assertEqual(self.fixture.inspect()['blockers'], [])
        with self.assertRaises(ValueError):
            self.invoke('prepare')
        self.assertFalse(self.journal.exists())

    def test_alternate_or_aliased_inputs_cannot_leave_canonical_receipts_untouched(self):
        alternate_stage, alternate_build = self.work / 'other-stage', self.work / 'other-build'
        shutil.copytree(self.stage, alternate_stage)
        shutil.copytree(self.build, alternate_build)
        for stage, build in ((alternate_stage, self.build), (self.stage, alternate_build),
                             (alternate_stage, alternate_build)):
            with self.subTest(stage=stage.name, build=build.name):
                with self.assertRaises(ValueError):
                    self.invoke('prepare', stage, build)
                self.assertFalse(self.journal.exists())
        self.stage.rename(self.work / 'moved-stage')
        self.stage.symlink_to(self.work / 'moved-stage')
        with self.assertRaises(ValueError):
            self.invoke('prepare')

    def test_inventory_file_cannot_be_replaced_after_its_phase_is_sealed(self):
        value = dict(self.inventory, extra='unsealed addition')
        transaction.save(self.work / 'logs/delivery-inventory.json', value)
        with self.assertRaises(ValueError):
            self.invoke('prepare')
        self.assertFalse(self.journal.exists())

    def test_configuration_only_drift_is_rejected_at_apply_and_prepared_restore_is_available(self):
        self.invoke('prepare')
        (self.build / 'config.h').write_text('#define HAVE_PAM 1\n#define OTHER_BUILD_SETTING 1\n')
        self.fixture.receipt()
        self.assertEqual(self.fixture.inspect()['blockers'], [])
        with mock.patch.object(transaction, 'apply_plan') as apply:
            with self.assertRaises(ValueError):
                self.invoke('apply')
            apply.assert_not_called()
        (self.work / 'logs/delivery-inventory.json').unlink()
        self.assertEqual(self.invoke('restore'), 0)
        state = json.loads((self.journal / 'state.json').read_text())
        self.assertEqual(state['status'], 'restored')
        self.assertTrue(state['no_effects'])
        self.assertFalse((self.runtime / 'usr/bin/sudo').exists())

    def test_guest_startup_changes_invalidate_the_sealed_inventory(self):
        for name in ('usr/bin/id', 'bin/bash', 'usr/lib/libncurses.5.4.dylib'):
            with self.subTest(name=name):
                path = self.runtime / name
                before = path.read_bytes()
                try:
                    path.write_bytes(before + b'changed build')
                    self.assertEqual(self.fixture.inspect()['blockers'], [])
                    with self.assertRaisesRegex(ValueError, 'sealed delivery inventory'):
                        self.verify()
                finally:
                    path.write_bytes(before)

    def test_dependency_drift_after_prepare_is_rejected_before_any_apply(self):
        self.invoke('prepare')
        dependency = self.runtime / 'usr/lib/pam/pam_opendirectory.so.2'
        dependency.write_bytes(dependency.read_bytes() + b'changed dependency')
        self.assertEqual(self.fixture.inspect()['blockers'], [])
        with mock.patch.object(transaction, 'apply_plan') as apply:
            with self.assertRaises(ValueError):
                self.invoke('apply')
            apply.assert_not_called()
        self.assertEqual(json.loads((self.journal / 'state.json').read_text())['status'], 'prepared')
        self.assertEqual(self.invoke('restore'), 0)

    def test_applied_original_can_be_restored_after_build_and_dependency_evidence_is_lost(self):
        original = self.fixture.write(self.runtime, 'usr/bin/sudo', b'original temporary fixture', 0o755)
        before = transaction.object_receipt(original)
        self.invoke('prepare')
        plan = json.loads((self.journal / 'plan.json').read_text())
        # Native ownership for this low-level host tree only; no CLI override.
        owner = [os.getuid(), os.getgid()]
        plan['native_owner'] = owner
        for item in plan['files']:
            item['installed'].update(uid=owner[0], gid=owner[1])
        for item in plan['directories']:
            item['native_owner'] = owner
        transaction.save(self.journal / 'plan.json', plan)
        transaction.save(self.journal / 'plan.sha256.json',
                         {'sha256': transaction.delivery.digest(self.journal / 'plan.json')})
        transaction.apply_plan(plan, self.journal)
        (self.build / 'signing-manifest.json').unlink()
        (self.work / 'logs/delivery-inventory.json').unlink()
        dependency = self.runtime / 'usr/lib/pam/fixture.so.2'
        dependency.write_bytes(b'changed temporary dependency')
        with mock.patch.object(transaction, 'verified_system_inventory',
                               side_effect=AssertionError('restore must not requalify inputs')):
            self.assertEqual(self.invoke('restore'), 0)
        self.assertEqual(transaction.object_receipt(original), before)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
