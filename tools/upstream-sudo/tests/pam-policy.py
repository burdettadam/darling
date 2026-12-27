#!/usr/bin/env python3
"""Production service staging controls; no PAM module or guest execution."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True
RECIPE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RECIPE))
import pam_policy


class Policy(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='sudo-production-pam-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.stage = self.root / 'stage'
        self.stage.mkdir()
        self.config = self.root / 'config.h'
        self.config.write_text('#define HAVE_PAM 1\n/* #undef HAVE_PAM_LOGIN */\n')
        self.receipt = self.root / 'pam-policy.json'

    def test_shared_stage_path_requires_normalized_relative_name(self):
        self.assertEqual(pam_policy.plain_path(self.stage, 'etc/pam.d/sudo'),
                         self.stage / 'etc/pam.d/sudo')
        for name in ('', '.', '/etc/pam.d/sudo', '../stage/file',
                     'etc//pam.d/sudo', 'etc/./pam.d/sudo', 'etc/pam.d/'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                pam_policy.plain_path(self.stage, name)

    def test_shared_stage_path_rejects_invalid_roots_and_links(self):
        missing = self.root / 'missing'
        root_alias = self.root / 'root-alias'
        root_alias.symlink_to(self.stage, target_is_directory=True)
        for root in (missing, self.config, root_alias):
            with self.subTest(root=root), self.assertRaises(ValueError):
                pam_policy.plain_path(root, 'file')
        (self.stage / 'linked').symlink_to(missing)
        with self.assertRaises(ValueError):
            pam_policy.plain_path(self.stage, 'linked/file')

    def test_required_modules_are_unique_and_preserve_reviewed_order(self):
        # Independent contract: do not derive expected paths from STACK.
        self.assertEqual(pam_policy.required_modules(), (
            '/usr/lib/pam/pam_opendirectory.so.2',
            '/usr/lib/pam/pam_deny.so.2',
            '/usr/lib/pam/pam_uwtmp.so.2',
        ))
        receipt = self.prepare()
        self.assertEqual(receipt['modules'], [
            '/usr/lib/pam/pam_deny.so.2',
            '/usr/lib/pam/pam_opendirectory.so.2',
            '/usr/lib/pam/pam_uwtmp.so.2',
        ])

    def prepare(self):
        return pam_policy.stage_policy(self.stage, self.config, self.receipt)

    def verify(self):
        return pam_policy.verify_policy(self.stage, self.config, self.receipt)

    def test_default_build_stages_only_selected_real_service(self):
        result = self.prepare()
        self.assertEqual(result['configured_services'], ['sudo'])
        self.assertFalse((self.stage / 'etc/pam.d/sudo-i').exists())
        self.assertEqual((self.stage / 'etc/pam.d/sudo').read_bytes(), pam_policy.policy_bytes())
        self.assertEqual(self.verify(), result)
        self.assertEqual(result['modules'], sorted({row[2] for row in pam_policy.STACK}))
        self.assertFalse(result['guest_execution'])
        self.assertFalse(result['authentication_qualified'])

    def test_explicit_login_build_stages_and_binds_both_selected_services(self):
        self.config.write_text('#define HAVE_PAM 1\n#define HAVE_PAM_LOGIN 1\n')
        result = self.prepare()
        self.assertEqual(result['configured_services'], ['sudo', 'sudo-i'])
        self.assertEqual((self.stage / 'etc/pam.d/sudo-i').read_bytes(), pam_policy.policy_bytes())
        self.assertEqual(self.verify(), result)

    def test_disabled_or_ambiguous_pam_build_is_rejected_without_staging(self):
        for contents in ('', '#define HAVE_PAM 0\n',
                         '#define HAVE_PAM 1\n#define NO_PAM_SESSION 1\n',
                         '#define HAVE_PAM 1\n#define NO_PAM_SESSION 0\n',
                         '#define HAVE_PAM 1\n#define HAVE_PAM_LOGIN 0\n',
                         '#define HAVE_PAM 1\n#define HAVE_PAM 1\n'):
            self.config.write_text(contents)
            with self.subTest(contents=contents), self.assertRaises(ValueError):
                self.prepare()
            self.assertEqual(list(self.stage.iterdir()), [])
            self.assertFalse(self.receipt.exists())

    def test_existing_profile_or_receipt_is_preserved(self):
        for path in (self.stage / 'etc/pam.d/sudo', self.receipt):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'existing administrator content\n')
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.prepare()
            self.assertEqual(path.read_bytes(), b'existing administrator content\n')
            path.unlink()

    def test_parent_aliases_cannot_redirect_stage_writes(self):
        outside = self.root / 'outside'
        outside.mkdir()
        (self.stage / 'etc').symlink_to(outside)
        with self.assertRaises(ValueError):
            self.prepare()
        self.assertEqual(list(outside.iterdir()), [])

    def test_service_bytes_mode_and_alias_drift_are_rejected(self):
        self.prepare()
        path = self.stage / 'etc/pam.d/sudo'
        path.chmod(0o666)
        with self.assertRaises(ValueError):
            self.verify()
        path.chmod(0o644)
        path.write_bytes(b'auth required /usr/lib/pam/pam_permit.so.2\n')
        with self.assertRaises(ValueError):
            self.verify()
        path.unlink()
        path.symlink_to(pam_policy.POLICY)
        with self.assertRaises(ValueError):
            self.verify()

    def test_coherently_rewritten_receipt_cannot_substitute_a_fixture_policy(self):
        self.prepare()
        path = self.stage / 'etc/pam.d/sudo'
        contents = b'auth required fixture.so\naccount required fixture.so\nsession required fixture.so\n'
        path.write_bytes(contents)
        result = json.loads(self.receipt.read_text())
        result['source']['sha256'] = pam_policy.checksum(contents)
        result['services']['etc/pam.d/sudo']['sha256'] = pam_policy.checksum(contents)
        self.receipt.write_text(json.dumps(result))
        with self.assertRaises(ValueError):
            self.verify()

    def test_changed_configuration_cannot_reuse_existing_service_receipt(self):
        self.prepare()
        self.config.write_text('#define HAVE_PAM 1\n#define HAVE_PAM_LOGIN 1\n')
        with self.assertRaises(ValueError):
            self.verify()

    def test_source_policy_cannot_add_permit_or_skip_required_account_checks(self):
        policy = self.root / 'alternate-policy'
        original = pam_policy.policy_bytes()
        for changed in (original.replace(b'pam_opendirectory', b'pam_permit'),
                        original.replace(b'auth required', b'auth sufficient'),
                        original.replace(b'account required', b'account optional'),
                        original.replace(b'password required', b'password optional'),
                        original.replace(b'pam_opendirectory.so.2\n', b'pam_opendirectory.so.2 nullok\n')):
            policy.write_bytes(changed)
            with mock.patch.object(pam_policy, 'POLICY', policy), self.assertRaises(ValueError):
                self.prepare()

    def test_existing_service_directory_keeps_its_mode(self):
        directory = self.stage / 'etc/pam.d'
        directory.mkdir(parents=True)
        directory.chmod(0o750)
        self.prepare()
        self.assertEqual(directory.stat().st_mode & 0o7777, 0o750)

    def test_cli_stage_and_verify_supply_no_runtime_claim(self):
        command = [sys.executable, str(RECIPE / 'pam_policy.py'), 'stage',
                   '--stage', str(self.stage), '--config', str(self.config), '--receipt', str(self.receipt)]
        for action in ('stage', 'verify'):
            command[2] = action
            result = subprocess.run(command, text=True, capture_output=True, umask=0o077)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(json.loads(result.stdout)['authentication_qualified'])
        for name in ('etc', 'etc/pam.d'):
            self.assertEqual((self.stage / name).stat().st_mode & 0o7777, 0o755, name)


if __name__ == '__main__':
    unittest.main()
