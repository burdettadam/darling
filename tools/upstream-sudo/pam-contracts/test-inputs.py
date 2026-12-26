#!/usr/bin/env python3
"""Synthetic host receipt controls; no image execution or guest qualification."""
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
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


def embedded_python(path, marker):
    """Run the real producer fragment without the build or guest shell body."""
    parts = path.read_text().split(marker)
    if len(parts) != 2 or "\nPY\n" not in parts[1]:
        raise ValueError("The expected receipt producer boundary changed: " + str(path))
    return parts[1].split("\nPY\n", 1)[0]


inputs = module("pam_inputs", HERE / "inputs.py")
# Reuse the existing host-only public Mach-O load-command fixture builder.
image = module("delivery_host_fixtures", RECIPE / "tests/delivery.py").image
runtime_manifest = module("runtime_manifest", RECIPE / "manifest.py")


class Inputs(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="pam-input-control-")
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.stage, self.prefix, self.runtime, self.build, self.sudo_stage = [self.work / name
            for name in ("stage", "prefix", "runtime", "sudo-build", "sudo-stage")]
        for path in (self.stage, self.prefix, self.runtime, self.build, self.sudo_stage):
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
        self.sudo_configuration = b"# Synthetic default-plugin configuration; no image is executed.\n"
        for root in (self.sudo_stage, self.runtime):
            self.write(root, inputs.SUDO_CONFIGURATION[1:], self.sudo_configuration)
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

    def produce_build_configuration(self):
        script = embedded_python(RECIPE / "build-and-stage.sh",
            'python3 - "$BUILD_DIR" "$SUDO_LAYOUT" "$STAGE_DIR" <<\'PY\'\n')
        return subprocess.run([sys.executable, "-", str(self.build), "isolated", str(self.sudo_stage)],
            input=script, capture_output=True, text=True, timeout=10)

    def build_configuration(self):
        result = self.produce_build_configuration()
        self.assertEqual(result.returncode, 0, result.stderr)

    def snapshot(self, images=()):
        result = inputs.snapshot(*self.arguments, images=images)
        self.receipt.write_text(json.dumps(result, sort_keys=True) + "\n")
        return result

    def stage_protected_images(self):
        library = "opt/sudo-upstream/libexec/sudo/libsudo_util.0.dylib"
        path = self.write(self.runtime, library, image("/usr/lib/libpam.2.dylib"))
        manifest = self.build / "signing-manifest.json"
        signed = json.loads(manifest.read_bytes())
        signed["images"].append({"path": library, "sha256": inputs.delivery.digest(path)})
        manifest.write_text(json.dumps(signed))
        self.build_configuration()
        for item in signed["images"]:
            target = self.sudo_stage / item["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.runtime / item["path"], target)
        for root in self.sudo_stage, self.runtime:
            (root / "opt/sudo-upstream/bin/sudoedit").symlink_to("sudo")
            (root / "opt/sudo-upstream/libexec/sudo/libsudo_util.dylib").symlink_to(path.name)

    def protected_overlay(self):
        prefix = self.work / "guest"
        prefix.mkdir()
        self.stage_protected_images()
        (self.runtime / inputs.SUDO_CONFIGURATION[1:]).chmod(0o444)
        service = "private/etc/pam.d/sudo"
        data = inputs.pam_policy.policy_bytes()
        installed = self.write(self.runtime, service, data, 0o444)
        profile = inputs.isolated_policy
        self.write(self.sudo_stage, profile.POLICY, b"ignored")
        self.write(self.sudo_stage, profile.INCLUDES + "/local", b"ignored")
        args = self.work, self.runtime, self.source_sha, "b" * 32, prefix
        inputs.check_generation_images("stage-overlay", *args)
        return args, installed

    def test_protected_sudo_overlay(self):
        args, _ = self.protected_overlay()
        prefix = self.work / "guest"
        self.assertFalse((prefix / inputs.SUDO_CONFIGURATION[1:]).exists())
        for name in inputs.SUDO_IMAGES:
            self.assertFalse((prefix / name[1:]).exists())
        inputs.check_generation_images("verify-images", *args)
        name = inputs.SUDO_IMAGES[0][1:]
        shutil.copyfile(self.runtime / name, prefix / name)
        with self.assertRaisesRegex(ValueError, "shadowed"):
            inputs.check_generation_images("verify-images", *args)
        (prefix / name).unlink()
        (prefix / name).symlink_to(self.runtime / name)
        with self.assertRaises(ValueError):
            inputs.check_generation_images("verify-images", *args)

    def test_protected_install_links(self):
        args, _ = self.protected_overlay()
        for name, target in inputs.isolated_policy.LINKS.items():
            upper = args[-1] / name
            self.assertFalse(upper.is_symlink())
            upper.symlink_to(target)
            with self.assertRaisesRegex(ValueError, "shadowed"):
                inputs.check_generation_images("verify-images", *args)
            upper.unlink()
        link = self.runtime / "opt/sudo-upstream/bin/sudoedit"
        link.unlink()
        link.symlink_to("../bin/sudo")
        with self.assertRaisesRegex(ValueError, "installation link"):
            inputs.check_generation_images("verify-images", *args)
        replacement = link.with_name("replacement")
        replacement.symlink_to("sudo")
        replacement.replace(link)
        with self.assertRaisesRegex(ValueError, "since first"):
            inputs.check_generation_images("verify-images", *args)

    def test_replaced_protected_service(self):
        args, installed = self.protected_overlay()
        inputs.check_generation_images("verify-images", *args)
        replacement = installed.with_suffix(".new")
        shutil.copy(installed, replacement)
        replacement.replace(installed)
        with self.assertRaisesRegex(ValueError, "since first"):
            inputs.check_generation_images("verify-images", *args)

    def test_protected_distribution(self):
        args, _ = self.protected_overlay()
        profile = inputs.isolated_policy
        for root in (args[-1], self.runtime):
            for name in (profile.POLICY, profile.INCLUDES):
                path = self.write(root, name, b"unexpected")
                with self.assertRaisesRegex(ValueError, "Restricted policy"):
                    inputs.check_generation_images("verify-images", *args)
                path.unlink()

    def test_protected_service_sources(self):
        args, installed = self.protected_overlay()
        prefix = self.work / "guest"
        data = installed.read_bytes()
        upper = self.write(prefix, "private/etc/pam.d/sudo", data, 0o444)
        with self.assertRaisesRegex(ValueError, "shadowed"):
            inputs.check_generation_images("verify-images", *args)
        upper.unlink()
        installed.chmod(0o644)
        installed.write_bytes(data + b"# changed\n")
        installed.chmod(0o444)
        with self.assertRaisesRegex(ValueError, "bytes changed"):
            inputs.generation_images(*args)
        installed.chmod(0o644)
        installed.write_bytes(data)
        with self.assertRaisesRegex(ValueError, "mode"):
            inputs.check_generation_images("verify-images", *args)
        installed.chmod(0o444)
        self.write(self.runtime, "private/etc/pam.d/alias", data, 0o444)
        (prefix / "etc").symlink_to("other")
        (prefix / "other/pam.d").mkdir(parents=True)
        (prefix / "other/pam.d/sudo").symlink_to("/private/etc/pam.d/alias")
        with self.assertRaisesRegex(ValueError, "shadowed"):
            inputs.check_generation_images("verify-images", *args)

    def test_generation_identity_and_replaced_image(self):
        args = (self.work, self.runtime, self.source_sha, "a" * 32)
        inputs.check_generation_images("record-images", *args)
        inputs.check_generation_images("verify-images", *args)
        with self.assertRaises(FileExistsError):
            inputs.check_generation_images("record-images", *args)
        with self.assertRaisesRegex(ValueError, "since first"):
            inputs.check_generation_images("verify-images", *args[:-1], "b" * 32)
        image = self.runtime / "opt/sudo-upstream/bin/sudo"
        replacement = image.with_suffix(".new")
        replacement.write_bytes(image.read_bytes())
        replacement.chmod(image.stat().st_mode)
        replacement.replace(image)
        with self.assertRaisesRegex(ValueError, "since first"):
            inputs.check_generation_images("verify-images", *args)

    def test_generation_plugin_and_config_drift(self):
        args = (self.work, self.runtime, self.source_sha, "a" * 32)
        plugin = self.runtime / "opt/sudo-upstream/libexec/sudo/sudoers.so"
        plugin.chmod(0o666)
        with self.assertRaisesRegex(ValueError, "type or mode"):
            inputs.generation_images(*args)
        plugin.chmod(0o644)
        plugin.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "signed build"):
            inputs.generation_images(*args)

    def test_generation_cli(self):
        def run(command):
            return subprocess.run([sys.executable, "-IB", str(HERE / "inputs.py"), command,
                "--work", str(self.work), "--runtime-root", str(self.runtime),
                "--source-sha", self.source_sha, "--generation", "e" * 32],
                capture_output=True, text=True, timeout=10)
        for command in ("record-images", "verify-images"):
            result = run(command)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("3 signed sudo images", result.stdout)
        (self.runtime / inputs.SUDO_CONFIGURATION[1:]).write_bytes(b"changed")
        self.assertNotEqual(run("verify-images").returncode, 0)

    def test_module_inventory_matches_reviewed_service(self):
        # Keep a literal independent expected set; installed input inspection
        # still resolves and hashes actual modules and their dependencies.
        self.assertEqual(inputs.MODULES, (
            "/usr/lib/pam/pam_opendirectory.so.2",
            "/usr/lib/pam/pam_deny.so.2",
            "/usr/lib/pam/pam_uwtmp.so.2",
        ))

    def test_receipt_rejects_alias_to_identical_staged_private_payload(self):
        self.snapshot()
        directory = self.stage / "stage/private/etc"
        original = self.work / "relocated-payload"
        directory.rename(original)
        directory.symlink_to(original, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "PAM paths must not traverse symbolic links"):
            inputs.verify(*self.arguments, self.receipt)

    def test_exact_public_receipt_covers_profiles_signed_plugins_and_transitive_frameworks(self):
        result = self.snapshot()
        self.assertEqual(inputs.verify(*self.arguments, self.receipt), result)
        self.assertEqual(set(result["services"]), {"/etc/pam.d/sudo", "/etc/pam.d/" + inputs.SERVICE})
        self.assertIn(self.directory, result["modules"])
        self.assertIn("/opt/sudo-upstream/libexec/sudo/sudoers.so", result["modules"])
        self.assertEqual(result["runtime_inputs_sha256"], inputs.delivery.digest(self.work / "runtime-inputs.json"))
        self.assertEqual(result["account_stage_manifest_sha256"], inputs.delivery.digest(self.stage / "manifest.json"))
        expected_configuration = {"path": inputs.SUDO_CONFIGURATION, "mode": 0o644,
            "sha256": hashlib.sha256(self.sudo_configuration).hexdigest()}
        build = json.loads((self.build / "build-configuration.json").read_text())
        self.assertEqual(build["sudo_configuration"], expected_configuration)
        self.assertEqual(result["sudo_configuration"], dict(expected_configuration, source="runtime"))
        text = json.dumps(result)
        for item in self.account["files"]:
            if item.get("kind", "file") == "file" and not item["path"].startswith("private/etc/pam.d/"):
                self.assertNotIn(item["sha256"], text)
                self.assertNotIn((self.stage / "stage" / item["path"]).read_text(), text)
        self.assertNotIn(self.account["accounts"]["valid"], text)
        self.assertFalse(result["guest_ownership_qualified"])
        self.assertFalse(result["authentication_qualified"])

    def test_configuration_overlay_selection_is_recorded_and_must_remain_identical(self):
        path = self.write(self.prefix, inputs.SUDO_CONFIGURATION[1:], self.sudo_configuration)
        result = self.snapshot()
        self.assertEqual(result["sudo_configuration"]["source"], "prefix")
        self.assertEqual(inputs.verify(*self.arguments, self.receipt), result)
        path.unlink()
        with self.assertRaises(ValueError):
            inputs.verify(*self.arguments, self.receipt)
        path.symlink_to("/missing/plugin-configuration")
        with self.assertRaisesRegex(ValueError, "alias cannot be resolved"):
            self.snapshot()

    def test_configuration_overlay_cannot_select_an_alternate_policy_plugin(self):
        self.write(self.prefix, inputs.SUDO_CONFIGURATION[1:],
            b"Plugin sudoers_policy /opt/other/sudoers.so sudoers_file=/etc/sudoers\n")
        with self.assertRaisesRegex(ValueError, "guest-visible sudo.conf differs"):
            self.snapshot()

    def test_configuration_mode_changes_are_rejected_before_and_after_execution(self):
        self.snapshot()
        path = self.runtime / inputs.SUDO_CONFIGURATION[1:]
        for mode in (0o444, 0o600, 0o664, 0o666):
            with self.subTest(mode=mode):
                path.chmod(mode)
                with self.assertRaisesRegex(ValueError, "guest-visible sudo.conf differs"):
                    inputs.snapshot(*self.arguments)
                with self.assertRaises(ValueError):
                    inputs.verify(*self.arguments, self.receipt)

    def test_build_writer_rejects_unsafe_mode_or_aliased_configuration(self):
        path = self.sudo_stage / inputs.SUDO_CONFIGURATION[1:]
        receipt = self.build / "build-configuration.json"
        original = receipt.read_bytes()
        path.chmod(0o666)
        self.assertNotEqual(self.produce_build_configuration().returncode, 0)
        self.assertEqual(receipt.read_bytes(), original)
        path.unlink()
        path.symlink_to(self.runtime / inputs.SUDO_CONFIGURATION[1:])
        self.assertNotEqual(self.produce_build_configuration().returncode, 0)
        self.assertEqual(receipt.read_bytes(), original)

    def test_configuration_binding_cannot_be_omitted_or_reassigned(self):
        path = self.build / "build-configuration.json"
        original = json.loads(path.read_text())
        expected = original["sudo_configuration"]
        for value in (None, {}, dict(expected, path="/etc/sudo.conf"),
                dict(expected, mode=0o666), dict(expected, sha256="not-a-digest")):
            with self.subTest(value=value):
                changed = dict(original)
                if value is None:
                    changed.pop("sudo_configuration")
                else:
                    changed["sudo_configuration"] = value
                path.write_text(json.dumps(changed))
                with self.assertRaisesRegex(ValueError, "must bind its produced sudo.conf"):
                    self.snapshot()

    def test_coherent_stage_and_runtime_rewrite_cannot_replace_the_build_time_binding(self):
        self.snapshot()
        original = (self.build / "build-configuration.json").read_bytes()
        for root in (self.sudo_stage, self.runtime):
            self.write(root, inputs.SUDO_CONFIGURATION[1:],
                b"Plugin sudoers_policy /opt/other/sudoers.so sudoers_file=/etc/sudoers\n")
        with self.assertRaisesRegex(ValueError, "guest-visible sudo.conf differs"):
            inputs.snapshot(*self.arguments)
        with self.assertRaises(ValueError):
            inputs.verify(*self.arguments, self.receipt)
        self.assertEqual((self.build / "build-configuration.json").read_bytes(), original)

    def test_coherent_configuration_receipt_rewrite_invalidates_the_completed_build_seal(self):
        # Reuse the existing synthetic phase runner and its explicitly injected
        # verifier. This exercises receipt anchoring without any guest evidence.
        controls = module("configuration_phase_controls", RECIPE / "tests/acceptance.py")
        control = controls.LedgerControls()
        control.work = self.work
        outputs = {name: (self.work / name).read_text()
            for name in inputs.acceptance.expected_outputs("build") if (self.work / name).exists()}
        for name in outputs:
            (self.work / name).unlink()
        produced = control.run_phase(phase="build", outputs=outputs)
        self.assertEqual(produced.returncode, 0, produced.stderr)
        self.assertEqual(control.phase("build")["status"], "passed")
        self.snapshot()
        for root in (self.sudo_stage, self.runtime):
            self.write(root, inputs.SUDO_CONFIGURATION[1:],
                b"Plugin sudoers_policy /opt/other/sudoers.so sudoers_file=/etc/sudoers\n")
        self.build_configuration()
        with self.assertRaises(ValueError):
            inputs.verify(*self.arguments, self.receipt)
        self.assertEqual(control.phase("build")["status"], "failed")

    def test_direct_guest_metadata_requires_root_owned_configuration_at_mode_0644(self):
        work = self.work / "guest-metadata"
        output = work / "results"
        output.mkdir(parents=True)
        script = embedded_python(RECIPE / "run-direct-contracts.sh",
            'python3 -IB - "$work/account-stage/manifest.json" "$work/results" "$recipe" <<\'PY\'\n')
        result = subprocess.run([sys.executable, "-", str(self.stage / "manifest.json"), str(output), str(RECIPE)],
            input=script, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        paths = (output / "pam-metadata-paths.txt").read_text().splitlines()
        expected = (output / "pam-metadata-expected.txt").read_text().splitlines()
        self.assertEqual(len(paths), len(expected))
        self.assertEqual(paths.count(inputs.SUDO_CONFIGURATION), 1)
        self.assertEqual(expected[paths.index(inputs.SUDO_CONFIGURATION)],
                         "0:0:100644 " + inputs.SUDO_CONFIGURATION)

        # Replay the guest comparison independently of the launcher.
        source = (RECIPE / "run-direct-contracts.sh").read_text()
        self.assertIn('source "$recipe/direct-ownership.sh"', source)
        (work / "logs").mkdir()
        observed = work / "logs/pam-metadata.log"

        def compare_bytes(data, status=0):
            if data is None:
                observed.unlink(missing_ok=True)
            else:
                observed.write_bytes(data)
            result = subprocess.run(["bash", "-eu", "-c",
                'work=$1; pam_metadata_status=$2; recipe=$3\n'
                + 'source "$recipe/direct-ownership.sh"\ncompare_pam_metadata\nexit "$pam_metadata_status"',
                "comparison", str(work), str(status), str(RECIPE)],
                text=True, capture_output=True, timeout=5)
            if data is None:
                self.assertIn("Guest metadata comparison unavailable", result.stderr)
            else:
                self.assertEqual(result.stderr, "")
            return result.returncode, result.stdout

        def compare(rows, status=0):
            return compare_bytes("".join(row + "\n" for row in rows).encode(), status)

        self.assertEqual(compare(expected), (0, ""))
        self.assertEqual(compare(expected, 7), (7, ""))
        changed = expected.copy()
        for index in (0, -1):
            changed[index] = "1001:1001:100644 " + paths[index]
        code, message = compare(changed)
        self.assertEqual(code, 1)
        self.assertEqual(message.count("Guest metadata mismatch:"), 2)
        self.assertIn("stat row 1 differs in UID, GID", message)
        self.assertIn(f"stat row {len(expected)} differs in UID, GID", message)
        self.assertIn("(sudo configuration)", message)
        self.assertNotIn("1001:1001", message)
        self.assertEqual(compare(changed, 124)[0], 124)
        duplicate = expected.copy()
        duplicate[-1] = duplicate[0]
        code, message = compare(duplicate)
        self.assertEqual(code, 1)
        self.assertIn("path differs in stat row", message)
        code, message = compare(changed[1:])
        self.assertEqual(code, 1)
        self.assertIn(f"expected {len(expected)} stat rows, received {len(expected)-1}", message)
        self.assertNotIn("differs in UID", message)

        exact = "".join(row + "\n" for row in expected).encode()
        for data, description in (
                (exact[:-1], "stat output lacks its final newline"),
                (exact.replace(b"\n", b"\r\n"), "malformed stat row 1"),
                (b"malformed\x00\n" + exact.split(b"\n", 1)[1], "malformed stat row 1"),
                (exact.replace(paths[0].encode(), paths[0].encode() + b"\x00", 1), "malformed stat row 1")):
            with self.subTest(description=description):
                code, message = compare_bytes(data)
                self.assertEqual(code, 1)
                self.assertIn(description, message)
        self.assertEqual(compare_bytes(None)[0], 1)
        self.assertEqual(compare_bytes(None, 124)[0], 124)

    def test_snapshot_checks_guest_owners_independently_of_native_modes(self):
        for index, field, value in ((0, "guest_uid", 1001), (0, "guest_gid", False),
                                    (-1, "guest_uid", 60010), (-1, "guest_gid", 1001)):
            with self.subTest(index=index, field=field):
                item = self.account["files"][index]
                original = item[field]
                item[field] = value
                self.account_manifest()
                with self.assertRaisesRegex(ValueError, "fixture metadata"):
                    self.snapshot()
                item[field] = original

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
