#!/usr/bin/env python3
"""Synthetic host receipt controls; no image execution or guest qualification."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
RECIPE = HERE.parent


def module(name, path):
    specification = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(value)
    return value


inputs = module("pam_inputs", HERE / "inputs.py")
# Reuse the existing host-only public Mach-O load-command fixture builder.
image = module("delivery_host_fixtures", RECIPE / "tests/delivery.py").image
runtime_manifest = module("runtime_manifest", RECIPE / "manifest.py")


class Inputs(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="pam-input-control-")
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.stage, self.prefix, self.runtime, self.build = [self.work / name
            for name in ("stage", "prefix", "runtime", "sudo-build")]
        for path in (self.stage, self.prefix, self.runtime, self.build):
            path.mkdir(mode=0o700)
        self.source_sha = "a" * 40
        self.arguments = (self.work, self.stage, self.prefix, self.runtime, self.source_sha, self.build)
        self.receipt = self.work / "before.json"
        self.system = "/usr/lib/libSystem.B.dylib"
        self.directory = "/System/Library/Frameworks/OpenDirectory.framework/Versions/A/OpenDirectory"
        files = {}
        for name in runtime_manifest.RUNTIME_FILES:
            data = image() if name.startswith("libexec/darling/") else b"synthetic host fixture"
            if name.startswith("libexec/darling/"):
                self.write(self.runtime, name[len("libexec/darling/"):], data)
            files[name] = hashlib.sha256(data).hexdigest()
        self.write(self.runtime, self.directory[1:], image(self.system))
        for name in inputs.MODULES:
            self.write(self.runtime, name[1:], image(self.directory, self.system))
        receipt = {"format": 1, "darling": {"commit": self.source_sha,
            "submodules": {name: "b" * 40 for name in ("src/external/darlingserver",
                "src/external/xnu", "src/external/libc", "src/external/libutil")}},
            "sudo": {"commit": inputs.acceptance.SUDO_COMMIT}, "runtime": {"files": files}}
        data = (json.dumps(receipt, sort_keys=True) + "\n").encode()
        self.write(self.work, "runtime-inputs.json", data)
        self.write(self.work, "results/runtime-inputs.sha256", (hashlib.sha256(data).hexdigest() + "\n").encode())
        self.write(self.build, "input-manifest.json", data)
        self.write(self.build, "config.h", b"#define HAVE_PAM 1\n")
        signed = []
        for name in ("opt/sudo-upstream/bin/sudo", "opt/sudo-upstream/sbin/visudo",
                "opt/sudo-upstream/libexec/sudo/sudoers.so"):
            path = self.write(self.runtime, name, image("/usr/lib/libpam.2.dylib"))
            signed.append({"path": name, "sha256": inputs.delivery.digest(path)})
        self.write(self.build, "signing-manifest.json", json.dumps({"images": signed}).encode())
        self.build_configuration()
        name = "darling-sudo-test-auth"
        accounts = {"valid": name, "locked": name + "-locked",
            "denied_shell": name + "-shell", "unknown": name + "-unknown"}
        profile = ("auth required pam_opendirectory.so.2\naccount required pam_opendirectory.so.2\n"
            "password required pam_deny.so.2\nsession required pam_uwtmp.so.2\n").encode()
        staged = {"private/etc/" + name: (b"private synthetic contents: " + name.encode(),
            0o600 if name == "master.passwd" else 0o644) for name in ("passwd", "master.passwd", "group")}
        staged.update({"private/etc/pam.d/" + name: (profile, 0o644) for name in (inputs.SERVICE, "sudo")})
        staged.update({"opt/darling-pam-contracts/" + name: (b"synthetic password: " + name.encode(), 0o600)
            for name in ("correct-password", "wrong-password")})
        payloads = []
        for name, (data, mode) in staged.items():
            self.write(self.stage / "stage", name, data, mode)
            self.write(self.prefix, name, data, mode)
            payloads.append({"path": name, "mode": format(mode, "04o"), "guest_uid": 0,
                "guest_gid": 0, "sha256": hashlib.sha256(data).hexdigest()})
        for offset, role in enumerate(("valid", "locked", "denied_shell")):
            name = "Users/" + accounts[role]
            for root in (self.stage / "stage", self.prefix):
                path = root / name
                path.mkdir(parents=True, mode=0o700)
            payloads.append({"path": name, "kind": "directory", "mode": "0700",
                "guest_uid": 60010 + offset, "guest_gid": 60020})
        # Real installed topology: the alias lives in the runtime, while
        # accounts and service profiles live only in the writable prefix.
        (self.runtime / "etc").symlink_to("private/etc")
        self.account = {"format": 1, "installed": False, "authentication_qualified": False,
            "prefix": str(self.prefix), "service": inputs.SERVICE, "include_sudo_service": True,
            "accounts": accounts, "first_uid": 60010, "unknown_uid": 60013, "gid": 60020,
            "files": payloads, "modules": list(inputs.MODULES)}
        self.account_manifest()

    def write(self, root, name, data, mode=0o644):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        path.chmod(mode)
        return path

    def account_manifest(self):
        self.write(self.stage, "manifest.json", (json.dumps(self.account, sort_keys=True) + "\n").encode(), 0o600)

    def build_configuration(self):
        receipt = {"format": 1, "layout": "isolated"}
        for key, name in (("inputs_sha256", "input-manifest.json"),
                ("config_sha256", "config.h"), ("signing_sha256", "signing-manifest.json")):
            receipt[key] = inputs.delivery.digest(self.build / name)
        self.write(self.build, "build-configuration.json", json.dumps(receipt).encode())

    def snapshot(self, images=()):
        result = inputs.snapshot(*self.arguments, images=images)
        self.receipt.write_text(json.dumps(result, sort_keys=True) + "\n")
        return result

    def test_exact_public_receipt_covers_profiles_signed_plugins_and_transitive_frameworks(self):
        result = self.snapshot()
        self.assertEqual(inputs.verify(*self.arguments, self.receipt), result)
        self.assertEqual(set(result["services"]), {"/etc/pam.d/sudo", "/etc/pam.d/" + inputs.SERVICE})
        self.assertIn(self.directory, result["modules"])
        self.assertIn("/opt/sudo-upstream/libexec/sudo/sudoers.so", result["modules"])
        self.assertEqual(result["runtime_inputs_sha256"], inputs.delivery.digest(self.work / "runtime-inputs.json"))
        self.assertEqual(result["account_stage_manifest_sha256"], inputs.delivery.digest(self.stage / "manifest.json"))
        text = json.dumps(result)
        for item in self.account["files"]:
            if item.get("kind", "file") == "file" and not item["path"].startswith("private/etc/pam.d/"):
                self.assertNotIn(item["sha256"], text)
                self.assertNotIn((self.stage / "stage" / item["path"]).read_text(), text)
        self.assertNotIn(self.account["accounts"]["valid"], text)
        self.assertFalse(result["guest_ownership_qualified"])
        self.assertFalse(result["authentication_qualified"])

    def test_runtime_etc_alias_reaches_prefix_accounts_and_service_profiles(self):
        self.assertFalse((self.prefix / "etc").exists())
        self.assertEqual((self.runtime / "etc").readlink(), Path("private/etc"))
        self.assertFalse((self.runtime / "private/etc/passwd").exists())
        result = self.snapshot()
        self.assertEqual(inputs.verify(*self.arguments, self.receipt), result)
        for name, record in result["services"].items():
            self.assertEqual(record["source"], "prefix")
            self.assertEqual(record["path"], "/private" + name)
        roots = [("prefix", self.prefix), ("runtime", self.runtime)]
        self.assertEqual(inputs.visible_file(roots, "/etc/passwd"),
            ("prefix", self.prefix / "private/etc/passwd", "/private/etc/passwd"))
        self.write(self.runtime, "private/etc/passwd", b"hidden lower account file")
        self.assertEqual(inputs.verify(*self.arguments, self.receipt), result)

    def test_prefix_alias_can_reach_runtime_target_but_never_original_name(self):
        name = inputs.MODULES[0]
        alias = self.prefix / name[1:]
        alias.parent.mkdir(parents=True)
        alias.symlink_to("/usr/lib/pam/selected-module.dylib")
        target = self.write(self.runtime, "usr/lib/pam/selected-module.dylib", image(self.system))
        record = self.snapshot()["modules"][name]
        self.assertEqual((record["source"], record["path"]),
            ("runtime", "/usr/lib/pam/selected-module.dylib"))
        target.unlink()
        self.assertTrue((self.runtime / name[1:]).is_file())
        with self.assertRaises(ValueError):
            self.snapshot()

    def test_runtime_leaf_alias_can_select_a_prefix_target(self):
        name = inputs.MODULES[0]
        alias = self.runtime / name[1:]
        alias.unlink()
        alias.symlink_to("../selected-module.dylib")
        self.write(self.prefix, "usr/lib/selected-module.dylib", image(self.system))
        record = self.snapshot()["modules"][name]
        self.assertEqual((record["source"], record["path"]),
            ("prefix", "/usr/lib/selected-module.dylib"))

    def test_directory_overlay_does_not_follow_a_hidden_lower_native_alias(self):
        roots = [("prefix", self.prefix), ("runtime", self.runtime)]
        outside = self.write(self.work, "outside/secret", b"outside native file")
        (self.prefix / "merged").mkdir()
        (self.runtime / "merged").symlink_to(outside.parent)
        with self.assertRaises(FileNotFoundError):
            inputs.visible_file(roots, "/merged/secret")

    def test_guest_aliases_reject_native_escape_loops_and_non_directories(self):
        roots = [("prefix", self.prefix), ("runtime", self.runtime)]
        outside = self.write(self.work, "outside/secret", b"outside native file")
        self.write(self.prefix, "regular", b"not a directory")
        alias = self.prefix / "alias"
        for target in (str(outside), "../outside/secret", "/alias", "/regular/child"):
            with self.subTest(target=target):
                alias.symlink_to(target)
                with self.assertRaises(ValueError):
                    inputs.visible_file(roots, "/alias")
                alias.unlink()

    def test_installed_private_data_or_mode_changes_fail_without_disclosing_values(self):
        self.snapshot()
        path = self.prefix / "private/etc/master.passwd"
        original = path.read_bytes()
        path.write_bytes(b"changed-private-password-hash")
        with self.assertRaises(ValueError) as result:
            inputs.verify(*self.arguments, self.receipt)
        self.assertNotIn("changed-private-password-hash", str(result.exception))
        self.assertNotIn(hashlib.sha256(original).hexdigest(), str(result.exception))
        path.write_bytes(original)
        path.chmod(0o644)
        with self.assertRaises(ValueError):
            inputs.verify(*self.arguments, self.receipt)

    def test_missing_module_and_transitive_image_are_failures(self):
        for name in (inputs.MODULES[0], self.directory):
            with self.subTest(name=name):
                path = self.runtime / name[1:]
                data = path.read_bytes()
                path.unlink()
                with self.assertRaises((FileNotFoundError, ValueError)):
                    self.snapshot()
                path.write_bytes(data)

    def test_module_or_framework_drift_is_rejected_after_the_run(self):
        self.snapshot()
        for name in (inputs.MODULES[0], self.directory):
            with self.subTest(name=name):
                path = self.runtime / name[1:]
                data = path.read_bytes()
                path.write_bytes(data + b"changed synthetic image")
                with self.assertRaises(ValueError):
                    inputs.verify(*self.arguments, self.receipt)
                path.write_bytes(data)

    def test_prefix_overlay_is_recorded_and_an_unresolved_alias_cannot_fall_back(self):
        name = inputs.MODULES[0]
        path = self.write(self.prefix, name[1:], (self.runtime / name[1:]).read_bytes())
        self.assertEqual(self.snapshot()["modules"][name]["source"], "prefix")
        path.unlink()
        with self.assertRaises(ValueError):
            inputs.verify(*self.arguments, self.receipt)
        path.symlink_to("/missing/override")
        with self.assertRaises(ValueError):
            self.snapshot()

    def test_a_covered_runtime_image_cannot_be_overridden_by_different_prefix_bytes(self):
        self.write(self.prefix, "usr/lib/libpam.2.dylib", image() + b"other image")
        with self.assertRaises(ValueError):
            self.snapshot()

    def test_loader_relative_dependencies_work_and_unresolved_context_is_rejected(self):
        path = self.runtime / inputs.MODULES[0][1:]
        path.write_bytes(image("@loader_path/helpers/fixture.dylib"))
        self.write(self.runtime, "usr/lib/pam/helpers/fixture.dylib", image())
        self.assertIn("/usr/lib/pam/helpers/fixture.dylib", self.snapshot()["modules"])
        for data in (image("@rpath/unreviewed.dylib"), b"not a Mach-O image"):
            path.write_bytes(data)
            with self.assertRaises(ValueError):
                self.snapshot()

    def test_profile_stage_drift_missing_payload_and_unsafe_alias_are_rejected(self):
        path = self.prefix / "private/etc/pam.d/sudo"
        data = path.read_bytes()
        path.write_bytes(b"auth required pam_permit.so.2\n")
        with self.assertRaises(ValueError):
            self.snapshot()
        path.unlink()
        path.symlink_to("/etc/pam.d/other")
        with self.assertRaises(ValueError):
            self.snapshot()
        path.unlink()
        path.write_bytes(data)
        self.account["files"].pop()
        self.account_manifest()
        with self.assertRaises(ValueError):
            self.snapshot()

    def test_profile_includes_need_an_explicit_reviewed_closure(self):
        name = "private/etc/pam.d/sudo"
        data = b"auth include unreviewed\naccount required pam_opendirectory.so.2\nsession required pam_uwtmp.so.2\n"
        for root in (self.prefix, self.stage / "stage"):
            self.write(root, name, data)
        next(item for item in self.account["files"] if item["path"] == name)["sha256"] = hashlib.sha256(data).hexdigest()
        self.account_manifest()
        with self.assertRaises(ValueError):
            self.snapshot()

    def test_wrong_source_build_receipt_and_signed_plugin_drift_are_rejected(self):
        with self.assertRaises(ValueError):
            inputs.snapshot(self.work, self.stage, self.prefix, self.runtime, "c" * 40, self.build)
        for path in (self.build / "config.h", self.build / "signing-manifest.json",
                self.build / "input-manifest.json", self.runtime / "opt/sudo-upstream/libexec/sudo/sudoers.so"):
            with self.subTest(path=path.name):
                data = path.read_bytes()
                path.write_bytes(data + b"drift")
                with self.assertRaises(ValueError):
                    self.snapshot()
                path.write_bytes(data)
        self.write(self.build, "config.h", b"#define HAVE_PAM 1\n#define NO_PAM_SESSION 1\n")
        self.build_configuration()
        with self.assertRaises(ValueError):
            self.snapshot()

    def test_additional_invoked_images_are_required_and_bound_before_after(self):
        name = "/opt/darling-sudo-auth/session-probe"
        with self.assertRaises(FileNotFoundError):
            self.snapshot(images=(name,))
        path = self.write(self.runtime, name[1:], image(self.system))
        result = self.snapshot(images=(name,))
        self.assertEqual(result["entry_images"], [name])
        self.assertEqual(inputs.verify(*self.arguments, self.receipt, images=(name,)), result)
        with self.assertRaises(ValueError):
            inputs.verify(*self.arguments, self.receipt)
        path.write_bytes(image(self.system) + b"changed probe")
        with self.assertRaises(ValueError):
            inputs.verify(*self.arguments, self.receipt, images=(name,))

    def test_a_matching_signing_receipt_cannot_omit_the_dynamic_policy_plugin(self):
        signed_path = self.build / "signing-manifest.json"
        signed = json.loads(signed_path.read_text())
        signed["images"] = [item for item in signed["images"] if not item["path"].endswith("/sudoers.so")]
        signed_path.write_text(json.dumps(signed))
        self.build_configuration()
        (self.runtime / "opt/sudo-upstream/libexec/sudo/sudoers.so").write_bytes(b"unrecorded changed plugin")
        with self.assertRaises(ValueError):
            self.snapshot()

    def test_cli_emits_only_public_json_and_rejects_changed_inputs(self):
        command = [sys.executable, str(HERE / "inputs.py"), "snapshot", "--work", str(self.work),
            "--stage", str(self.stage), "--prefix", str(self.prefix), "--runtime-root", str(self.runtime),
            "--source-sha", self.source_sha, "--sudo-build", str(self.build)]
        result = subprocess.run(command, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.receipt.write_text(result.stdout)
        command[2] = "verify"
        result = subprocess.run(command + ["--receipt", str(self.receipt)], capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, self.receipt.read_text())
        (self.prefix / "opt/darling-pam-contracts/correct-password").write_bytes(b"private changed value")
        result = subprocess.run(command + ["--receipt", str(self.receipt)], capture_output=True, text=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertNotIn("private changed value", result.stderr)


if __name__ == "__main__":
    unittest.main()
