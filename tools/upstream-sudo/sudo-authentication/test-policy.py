#!/usr/bin/env python3
"""Host-only authenticated-policy preparation and optional pinned-parser controls.

No command is executed with sudo and no host account or policy is changed.
The optional tools must be an ordinary native build of unchanged pinned sudo.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
specification = importlib.util.spec_from_file_location("authenticated_policy", HERE / "prepare-policy.py")
policy = importlib.util.module_from_spec(specification)
specification.loader.exec_module(policy)
PINNED_SUDO = "d1b48c651cec19fe37d1f0d3299d2283fb0f88e4"
NATIVE = None


def account_manifest():
    name = "darling-sudo-test-auth"
    return {"format": 1, "installed": False, "authentication_qualified": False,
        "first_uid": 60010, "gid": 60020, "unknown_uid": 60013,
        "accounts": {"valid": name, "locked": name + "-locked",
            "denied_shell": name + "-shell", "unknown": name + "-unknown"}}


class Fixture(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="sudo-auth-policy-control-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / "account-manifest.json"
        self.output = self.root / "policy-stage"
        self.write_source(account_manifest())

    def write_source(self, value):
        self.source.write_text(json.dumps(value) + "\n")
        self.source.chmod(0o600)


class Preparation(Fixture):
    def test_stage_is_private_deterministic_and_bound_to_unchanged_accounts(self):
        original = self.source.read_bytes()
        result = policy.prepare(self.source, self.output)
        other = self.root / "another-stage"
        policy.prepare(self.source, other)
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(result["account_manifest_sha256"], hashlib.sha256(original).hexdigest())
        self.assertEqual(result["policy"]["sha256"], hashlib.sha256((self.output / "sudoers").read_bytes()).hexdigest())
        self.assertEqual(result, json.loads((self.output / "manifest.json").read_text()))
        for name in ("sudoers", "manifest.json"):
            self.assertEqual((self.output / name).read_bytes(), (other / name).read_bytes())
        for path, mode in ((self.output, 0o700), (self.output / "sudoers", 0o440),
                (self.output / "manifest.json", 0o600)):
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), mode)
        self.assertFalse(result["installed"])
        self.assertFalse(result["authentication_qualified"])

    def test_only_fixture_callers_and_fixed_probe_have_password_required_permission(self):
        result = policy.prepare(self.source, self.output)
        text = (self.output / "sudoers").read_text()
        rules = [line for line in text.splitlines() if line.startswith("#") and " ALL=" in line]
        self.assertEqual(len(rules), 1)
        self.assertEqual(result["allowed_uids"], [60010, 60011])
        self.assertEqual(result["unknown_uid"], 60013)
        self.assertIn("#60010,#60011 ALL=(#0:#0) PASSWD: " + policy.SESSION_PROBE, rules[0])
        for forbidden in ("NOPASSWD", "!authenticate", "!pam_session", "!pam_setcred", "!use_pty",
                "#60012", "#60013", "@include"):
            self.assertNotIn(forbidden, text)
        self.assertIn("pam_session, pam_setcred, use_pty, !set_utmp", text)
        self.assertIn("passwd_tries=1, timestamp_timeout=0, passwd_timeout=1", text)
        self.assertIn("passprompt_override, !rootpw, !runaspw, !targetpw", text)

    def test_identity_only_requires_installed_service_and_one_exact_rule(self):
        with self.assertRaises(ValueError):
            policy.prepare(self.source, self.output, identity_only=True)
        self.assertFalse(self.output.exists())
        result = policy.prepare(self.source, self.output, "sudo", identity_only=True)
        self.assertEqual(result["profile"], "password-required-identity")
        self.assertEqual(result["allowed_uids"], [60010])
        self.assertEqual(result["command"], "/usr/bin/id")
        self.assertEqual(result["arguments"], [])
        self.assertFalse(result["installed"] or result["authentication_qualified"])
        lines = (self.output / "sudoers").read_text().splitlines()
        self.assertIn('Defaults pam_service="sudo"', lines)
        self.assertIn('Defaults passprompt="[sudo] password for %p: "', lines)
        self.assertEqual([line for line in lines if " ALL=" in line],
            ['#60010 ALL=(#0:#0) PASSWD: /usr/bin/id ""'])

    def test_invalid_account_identity_or_shape_does_not_create_output(self):
        changes = ({"first_uid": 0}, {"first_uid": True}, {"first_uid": "60010"},
            {"first_uid": 2**32 - 4}, {"gid": 0}, {"gid": False}, {"gid": 2**32 - 1},
            {"unknown_uid": 60010}, {"unknown_uid": None}, {"accounts": []},
            {"installed": True}, {"authentication_qualified": True}, {"format": 2}, {"format": True})
        for change in changes:
            with self.subTest(change=change):
                value = account_manifest()
                value.update(change)
                self.write_source(value)
                with self.assertRaises(ValueError):
                    policy.prepare(self.source, self.output)
                self.assertFalse(self.output.exists())

    def test_account_names_cannot_inject_policy(self):
        for role in ("valid", "locked", "denied_shell", "unknown"):
            with self.subTest(role=role):
                value = account_manifest()
                value["accounts"][role] = "ALL\nDefaults !authenticate"
                self.write_source(value)
                with self.assertRaises(ValueError):
                    policy.prepare(self.source, self.output)
                self.assertFalse(self.output.exists())

    def test_pam_service_is_literal_and_can_be_explicitly_selected(self):
        for value in ("", "/etc/pam.d/sudo", "../sudo", "sudo, !authenticate", "sudo\nDefaults !authenticate",
                'sudo"', " ", "a" * 65):
            with self.subTest(service=value):
                with self.assertRaises(ValueError):
                    policy.prepare(self.source, self.output, value)
                self.assertFalse(self.output.exists())
        result = policy.prepare(self.source, self.output, "sudo")
        self.assertEqual(result["pam_service"], "sudo")
        self.assertIn('Defaults pam_service="sudo"\n', (self.output / "sudoers").read_text())

    def test_manifest_must_be_private_regular_and_bounded(self):
        self.source.chmod(0o644)
        with self.assertRaises(ValueError):
            policy.prepare(self.source, self.output)
        self.source.unlink()
        self.source.mkdir()
        with self.assertRaises((OSError, ValueError)):
            policy.prepare(self.source, self.output)
        self.source.rmdir()
        os.mkfifo(self.source, 0o600)
        with self.assertRaises(ValueError):
            policy.prepare(self.source, self.output)
        self.source.unlink()
        self.source.write_bytes(b" " * (1024 * 1024 + 1))
        self.source.chmod(0o600)
        with self.assertRaises(ValueError):
            policy.prepare(self.source, self.output)
        self.assertFalse(self.output.exists())

    def test_input_and_output_symlinks_are_rejected_without_following(self):
        real = self.root / "real-manifest.json"
        self.source.rename(real)
        self.source.symlink_to(real)
        with self.assertRaises(OSError):
            policy.prepare(self.source, self.output)
        self.source.unlink()
        real.rename(self.source)
        target = self.root / "untouched"
        self.output.symlink_to(target)
        with self.assertRaises(OSError):
            policy.prepare(self.source, self.output)
        self.assertTrue(self.output.is_symlink())
        self.assertFalse(target.exists())

    def test_existing_stage_is_never_overwritten(self):
        policy.prepare(self.source, self.output)
        before = {path.name: path.read_bytes() for path in self.output.iterdir()}
        with self.assertRaises(FileExistsError):
            policy.prepare(self.source, self.output, "sudo")
        self.assertEqual(before, {path.name: path.read_bytes() for path in self.output.iterdir()})

    def test_partial_new_stage_is_removed_after_write_failure(self):
        original = policy.write_private

        def fail_manifest(path, content, mode):
            if path.name == "manifest.json":
                raise OSError("synthetic fixture write failure")
            original(path, content, mode)

        with mock.patch.object(policy, "write_private", side_effect=fail_manifest):
            with self.assertRaises(OSError):
                policy.prepare(self.source, self.output)
        self.assertFalse(self.output.exists())
        self.assertEqual(json.loads(self.source.read_text()), account_manifest())

    def test_unrelated_private_input_fields_and_policy_body_are_not_logged(self):
        value = account_manifest()
        value["synthetic_private_field"] = "synthetic-secret-not-for-output"
        self.write_source(value)
        result = subprocess.run([sys.executable, str(HERE / "prepare-policy.py"),
            "--account-manifest", str(self.source), "--output", str(self.output)],
            text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        summary = json.loads(result.stdout)
        self.assertFalse(summary["authentication_qualified"])
        combined = result.stdout + result.stderr + "".join(path.read_text() for path in self.output.iterdir())
        self.assertNotIn(value["synthetic_private_field"], combined)
        self.assertNotIn("PASSWD:", result.stdout)


class NativeParser(Fixture):
    def setUp(self):
        if NATIVE is None:
            self.skipTest("Explicit pinned native parser paths were not supplied; no native parser claim")
        super().setUp()
        policy.prepare(self.source, self.output)
        self.text = (self.output / "sudoers").read_text()
        self.passwd, self.group = self.root / "passwd", self.root / "group"
        self.passwd.write_text("root:*:0:0:Fixture root:/root:/bin/sh\n"
            "valid:*:60010:60020:Fixture valid:/tmp:/bin/sh\n"
            "locked:*:60011:60020:Fixture locked:/tmp:/bin/sh\n"
            "other:*:60012:60020:Fixture other:/tmp:/bin/sh\n")
        self.group.write_text("root:*:0:\nfixture:*:60020:valid,locked,other\n")

    def match(self, user, command, arguments=(), runas_user="#0", runas_group="#0", text=None):
        return subprocess.run([str(NATIVE.testsudoers), "-p", str(self.passwd), "-P", str(self.group),
            *(["-u", runas_user, "-g", runas_group] if runas_user is not None else []),
            user, command, *arguments],
            input=self.text if text is None else text, text=True, capture_output=True, timeout=10)

    def require_password_rule(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("\nCommand allowed\n", result.stdout)
        self.assertIn("\nPassword required\n", result.stdout)

    def test_pinned_visudo_accepts_generated_policy_and_rejects_invalid_syntax(self):
        result = subprocess.run([str(NATIVE.visudo), "-c", "-f", str(self.output / "sudoers")],
            text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("parsed OK", result.stdout)
        invalid = self.root / "invalid.sudoers"
        invalid.write_text("root ALL=(ALL\n")
        result = subprocess.run([str(NATIVE.visudo), "-c", "-f", str(invalid)],
            text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("syntax error", result.stderr)

    def test_valid_and_locked_callers_require_password_for_only_the_probe(self):
        for user in ("valid", "locked"):
            for arguments in ((), ("observe", "literal argument", "--", "not-a-shell-command")):
                with self.subTest(user=user, arguments=arguments):
                    self.require_password_rule(self.match(user, policy.SESSION_PROBE, arguments))

    def test_nonfixture_caller_path_and_runas_identity_are_denied(self):
        cases = (("other", policy.SESSION_PROBE, "#0", "#0"),
            ("valid", "/bin/sh", "#0", "#0"),
            ("valid", policy.SESSION_PROBE + "-other", "#0", "#0"),
            ("valid", policy.SESSION_PROBE, "other", "#0"),
            ("valid", policy.SESSION_PROBE, "#0", "fixture"))
        for user, command, runas_user, runas_group in cases:
            with self.subTest(user=user, command=command, runas_user=runas_user, runas_group=runas_group):
                result = self.match(user, command, runas_user=runas_user, runas_group=runas_group)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn("\nCommand unmatched\n", result.stdout)

    def test_identity_rule_matches_default_runas_and_refuses_other_requests(self):
        stage = self.root / "identity"
        policy.prepare(self.source, stage, "sudo", identity_only=True)
        text = (stage / "sudoers").read_text()
        self.require_password_rule(self.match("valid", "/usr/bin/id", runas_user=None, text=text))
        for user, command, args, target, group in (
                ("valid", "/usr/bin/id", ("-u",), None, None),
                ("locked", "/usr/bin/id", (), None, None),
                ("other", "/usr/bin/id", (), None, None),
                ("valid", policy.SESSION_PROBE, (), None, None),
                ("valid", "/usr/bin/id", (), "other", "#0"),
                ("valid", "/usr/bin/id", (), "#0", "fixture")):
            with self.subTest(user=user, command=command, args=args, target=target, group=group):
                result = self.match(user, command, args, target, group, text)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn("\nCommand unmatched\n", result.stdout)

    def test_password_bypass_mutation_cannot_pass_the_parser_control(self):
        bypass = self.text.replace("PASSWD:", "NOPASSWD:")
        result = self.match("valid", policy.SESSION_PROBE, text=bypass)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("\nCommand allowed\n", result.stdout)
        with self.assertRaises(AssertionError):
            self.require_password_rule(result)


def native_arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sudo-source", type=Path)
    parser.add_argument("--visudo", type=Path)
    parser.add_argument("--testsudoers", type=Path)
    args = parser.parse_args()
    values = (args.sudo_source, args.visudo, args.testsudoers)
    if any(value is not None for value in values):
        if not all(value is not None and value.is_absolute() for value in values):
            parser.error("Native controls require all three absolute paths")
        revision = subprocess.check_output(["git", "-C", str(args.sudo_source), "rev-parse", "HEAD"], text=True).strip()
        status = subprocess.check_output(["git", "-C", str(args.sudo_source), "status", "--porcelain",
            "--untracked-files=normal"], text=True).strip()
        if revision != PINNED_SUDO or status:
            parser.error("Native controls require the clean pinned unchanged upstream sudo checkout")
        version = subprocess.check_output([str(args.visudo), "-V"], text=True)
        if version.splitlines()[0] != "visudo version 1.9.17p2":
            parser.error("The native visudo version must match the pinned upstream source")
        return args
    return None


if __name__ == "__main__":
    NATIVE = native_arguments()
    # These cases never authenticate and cannot fill any guest acceptance gate.
    unittest.main(argv=[sys.argv[0]])
