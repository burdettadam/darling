#!/usr/bin/env python3
"""Native fixture and producer controls only; never guest lifecycle evidence."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("prefix_lifecycle", HERE / "run.py")
producer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(producer)


class ProducerControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="lifecycle-control-")
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)
        self.base = self.work / "lifecycle"
        (self.base / "logs").mkdir(parents=True)
        (self.base / "results").mkdir()
        self.config = {"base": self.base, "prefix": self.base / "prefix", "recipe": HERE.parent,
                       "root": Path("/usr/libexec/darling"), "launcher": Path("/usr/bin/darling"),
                       "observer": self.work / "privilege-contracts/bin/lifecycle-mode",
                       "uid": 1001, "gid": 1002, "env": {}}
        self.report = {"format": 1, "source_sha": "a" * 40, "run_id": "123:1",
                       "input_manifest_sha256": "b" * 64, "prefix": str(self.base / "prefix"),
                       "prefix_absent_before_start": True, "native_expected": {"uid": 1001, "gid": 1002},
                       "nonce": "c" * 64, "marker": "/private/var/tmp/darling-lifecycle-" + "c" * 64,
                       "fixture_sha256": "d" * 64, "observer_sha256": "e" * 64, "events": []}
        self.failures = {}
        self.outputs = {}
        self.mode = {"format": 1, "launcher_mode": "Root", "server_pid": 4321,
                     "native_uid": 1001, "native_gid": 1002, "observer_userns": [4, 5],
                     "server_userns": [4, 5], "observer_mountns": [4, 6], "server_mountns": [4, 7],
                     "mount_owner_matches_userns": True, "installed_server_matches": True,
                     "prefix_matches": True, "filesystem_magic": 0x794c7630}
        probes = self.work / "privilege-contracts/results/probes.sha256"
        probes.parent.mkdir(parents=True)
        probes.write_text("\n".join(
            f"{self.report[key]}  {self.work / 'privilege-contracts/bin' / name}"
            for name, key in (("lifecycle-probe", "fixture_sha256"), ("lifecycle-mode", "observer_sha256"))) + "\n")

    def execute(self, command, log, env):
        stage = log.stem
        if stage in self.outputs:
            output = self.outputs[stage]
        elif stage in ("fresh", "existing"):
            self.assertEqual(command[:3], [str(HERE.parent / "contracts/run-contract.sh"),
                                          "/usr/bin/darling", producer.GUEST_IMAGE])
            self.assertNotEqual(command[0], "sudo")
            output = f"PASS: guest-lifecycle.{stage} uid=1001 gid=1002 marker={self.report['nonce']}\n"
        elif stage.endswith("-mode"):
            self.assertEqual(command[:6], ["timeout", "-s", "KILL", "30", "sudo", "-n"])
            output = json.dumps(self.mode)
        elif stage.endswith("-stopped"):
            output = "Verified Darling shutdown\n"
        else:
            self.assertEqual(command, ["timeout", "-s", "KILL", "30", "/usr/bin/darling", "shutdown"])
            output = "synthetic shutdown\n"
        with log.open("x") as stream:
            stream.write(output)
        return self.failures.get(stage, 0)

    def run_control(self):
        producer.Lifecycle(self.config, self.report, executor=self.execute).perform()
        return producer.case_results(self.report)

    def verify(self):
        return producer.verify_evidence(self.work, "a" * 40, "123:1", "b" * 64)

    def test_complete_order_and_exact_original_cases(self):
        self.assertTrue(all(self.run_control().values()))
        self.assertEqual([e["stage"] for e in self.report["events"]], list(producer.STAGES))
        self.assertEqual(producer.write_results(self.config, self.report), 0)
        self.assertEqual(len(self.verify()), 11)
        xml = ET.parse(self.base / "results/ctest.xml")
        self.assertEqual([x.attrib["name"] for x in xml.findall("testcase")],
                         ["guest-lifecycle." + x for x in producer.CASES])

    def test_first_failed_shutdown_remains_failed_after_successful_cleanup(self):
        self.failures["fresh-shutdown"] = 17
        result = self.run_control()
        self.assertFalse(result["shutdown"])
        self.assertFalse(result["existing"])
        stages = [e["stage"] for e in self.report["events"]]
        self.assertNotIn("existing", stages)
        self.assertEqual(stages[-2:], ["cleanup-shutdown", "cleanup-stopped"])
        self.assertEqual(self.report["events"][3]["status"], 17)
        self.assertEqual(producer.write_results(self.config, self.report), 1)
        with self.assertRaises(ValueError):
            self.verify()

    def test_survivor_blocks_every_later_start(self):
        self.failures["fresh-stopped"] = 1
        result = self.run_control()
        self.assertFalse(result["no-survivors"])
        self.assertNotIn("existing", [e["stage"] for e in self.report["events"]])

    def test_preexisting_survivor_prevents_first_start(self):
        self.failures["initial-stopped"] = 1
        self.assertFalse(any(self.run_control().values()))
        self.assertEqual(len(self.report["events"]), 1)

    def test_failed_fresh_guest_attempt_is_stopped(self):
        self.failures["fresh"] = 1
        self.assertFalse(any(self.run_control().values()))
        self.assertEqual([e["stage"] for e in self.report["events"]],
                         ["initial-stopped", "fresh", "cleanup-shutdown", "cleanup-stopped"])

    def test_failed_existing_guest_attempt_is_stopped(self):
        self.failures["existing"] = 1
        result = self.run_control()
        self.assertTrue(result["fresh"])
        self.assertFalse(result["existing"])
        self.assertFalse(result["shutdown"])
        self.assertEqual([e["stage"] for e in self.report["events"]][-2:],
                         ["cleanup-shutdown", "cleanup-stopped"])

    def test_cleanup_failure_is_retained(self):
        self.failures.update({"fresh-mode": 1, "cleanup-shutdown": 1, "cleanup-stopped": 1})
        self.assertFalse(any(self.run_control().values()))
        self.assertEqual(self.report["events"][-1]["status"], 1)

    def test_zero_exit_without_guest_assertion_cannot_pass(self):
        self.outputs["fresh"] = ""
        self.assertFalse(any(self.run_control().values()))

    def test_success_marker_for_other_identity_cannot_pass(self):
        self.outputs["fresh"] = f"PASS: guest-lifecycle.fresh uid=0 gid=0 marker={self.report['nonce']}\n"
        self.assertFalse(any(self.run_control().values()))

    def test_overlay_type_does_not_establish_launcher_mode(self):
        self.mode["server_mountns"] = self.mode["observer_mountns"]
        self.assertFalse(any(self.run_control().values()))

    def test_rootless_namespace_cannot_pass_as_root(self):
        self.mode["server_userns"] = [4, 999]
        self.assertFalse(any(self.run_control().values()))

    def test_wrong_prefix_or_server_cannot_pass(self):
        self.mode["prefix_matches"] = False
        self.assertFalse(any(self.run_control().values()))

    def test_native_root_runtime_cannot_pass(self):
        self.mode["native_uid"] = 0
        self.assertFalse(any(self.run_control().values()))

    def test_no_survivor_status_without_observation_cannot_pass(self):
        self.outputs["fresh-stopped"] = "nothing to report\n"
        self.assertFalse(self.run_control()["no-survivors"])

    def test_old_prefix_cannot_fill_fresh_case(self):
        self.report["prefix_absent_before_start"] = False
        self.assertFalse(self.run_control()["fresh"])

    def test_duplicate_event_cannot_fill_coverage(self):
        self.run_control()
        self.report["events"].append(copy.deepcopy(self.report["events"][-1]))
        self.assertFalse(any(producer.case_results(self.report).values()))

    def test_late_failure_cannot_leave_passed_cases(self):
        self.run_control()
        self.report["error"] = "late producer failure"
        self.assertFalse(any(producer.case_results(self.report).values()))

    def test_changed_observation_log_invalidates_recorded_success(self):
        self.run_control()
        producer.write_results(self.config, self.report)
        (self.base / "logs/existing-mode.log").write_text("{}\n")
        with self.assertRaises(ValueError):
            self.verify()

    def test_changed_fixture_inventory_invalidates_recorded_success(self):
        self.run_control()
        producer.write_results(self.config, self.report)
        probes = self.work / "privilege-contracts/results/probes.sha256"
        probes.write_text(probes.read_text().replace("d" * 64, "f" * 64))
        with self.assertRaises(ValueError):
            self.verify()

    def test_substituted_command_cannot_fill_any_successful_stage(self):
        self.run_control()
        producer.write_results(self.config, self.report)
        path = self.base / "results/observations.json"
        for index, event in enumerate(self.report["events"]):
            changed = copy.deepcopy(self.report)
            changed["events"][index]["command"] = ["true"]
            path.write_text(json.dumps(changed))
            with self.subTest(stage=event["stage"]), self.assertRaisesRegex(ValueError, "exact approved command"):
                self.verify()

    def test_commands_reject_other_paths_identities_and_unbounded_execution(self):
        self.run_control()
        producer.write_results(self.config, self.report)
        path = self.base / "results/observations.json"
        changes = (("fresh", 1, "/other/darling"), ("existing", 2, "/bin/true"),
                   ("existing", 3, "fresh"), ("fresh", 4, "/tmp/unbound-marker"),
                   ("fresh", 5, "f" * 64), ("existing", 6, "0"), ("existing", 7, "0"),
                   ("fresh-mode", 6, "/other/observer"), ("fresh-mode", 7, "/other/prefix"),
                   ("fresh-mode", 8, "/other/darlingserver"), ("existing-mode", 9, "0"),
                   ("existing-mode", 10, "0"), ("fresh-shutdown", 3, "0"),
                   ("existing-shutdown", 5, "help"), ("initial-stopped", 7, "/other/check.py"),
                   ("fresh-stopped", 8, "/other/runtime"), ("existing-stopped", 9, "/other/darling"))
        for stage, index, argument in changes:
            changed = copy.deepcopy(self.report)
            event = next(event for event in changed["events"] if event["stage"] == stage)
            event["command"][index] = argument
            path.write_text(json.dumps(changed))
            with self.subTest(stage=stage, index=index), self.assertRaisesRegex(ValueError, "exact approved command"):
                self.verify()
        for stage, command in (("fresh", ["sudo", "-n"] + self.report["events"][1]["command"]),
                               ("existing-shutdown", self.report["events"][7]["command"] + ["ignored"])):
            changed = copy.deepcopy(self.report)
            next(event for event in changed["events"] if event["stage"] == stage)["command"] = command
            path.write_text(json.dumps(changed))
            with self.subTest(stage=stage, command=command), self.assertRaisesRegex(ValueError, "exact approved command"):
                self.verify()

    def test_command_status_requires_integer_exit_code(self):
        self.run_control()
        producer.write_results(self.config, self.report)
        path = self.base / "results/observations.json"
        for status in (False, 0.0):
            changed = copy.deepcopy(self.report)
            changed["events"][1]["status"] = status
            path.write_text(json.dumps(changed))
            with self.subTest(status=status), self.assertRaisesRegex(ValueError, "exact approved command"):
                self.verify()

    def test_source_run_and_runtime_receipt_cannot_be_substituted(self):
        self.run_control()
        producer.write_results(self.config, self.report)
        for source, run, receipt in (("f" * 40, "123:1", "b" * 64),
                                     ("a" * 40, "123:2", "b" * 64),
                                     ("a" * 40, "123:1", "f" * 64)):
            with self.subTest(source=source, run=run, receipt=receipt), self.assertRaises(ValueError):
                producer.verify_evidence(self.work, source, run, receipt)


class NativeFixtureControls(unittest.TestCase):
    def test_guest_fixture_rejects_bad_identity_and_changed_marker(self):
        # Native execution validates only the contract fixture's checks. The
        # actual producer requires its independently signed Mach-O counterpart.
        with tempfile.TemporaryDirectory(prefix="lifecycle-fixture-") as directory:
            root = Path(directory)
            binary = root / "probe"
            subprocess.run(["cc", "-std=c11", "-D_GNU_SOURCE", "-Wall", "-Wextra", "-Werror",
                            str(HERE / "probe.c"), "-o", str(binary)], check=True)
            marker = root / "marker"
            uid, gid = os.getuid(), os.getgid()
            args = [str(marker), "a" * 64, str(uid), str(gid)]
            result = subprocess.run([str(binary), "fresh", *args], capture_output=True, text=True)
            if uid == 0 or gid == 0:
                self.assertNotEqual(result.returncode, 0)
                return
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotEqual(subprocess.run([str(binary), "fresh", *args], capture_output=True).returncode, 0)
            self.assertEqual(subprocess.run([str(binary), "existing", *args], capture_output=True).returncode, 0)
            self.assertNotEqual(subprocess.run([str(binary), "existing", str(marker), "a" * 64,
                                               str(uid + 1), str(gid)], capture_output=True).returncode, 0)
            marker.write_text("changed")
            self.assertNotEqual(subprocess.run([str(binary), "existing", *args], capture_output=True).returncode, 0)

    def test_native_observer_compiles_and_rejects_absent_server(self):
        with tempfile.TemporaryDirectory(prefix="lifecycle-observer-") as directory:
            root = Path(directory)
            binary = root / "observe-mode"
            startup = HERE.parents[2] / "src/startup"
            subprocess.run(["cc", "-std=gnu11", "-D_GNU_SOURCE", "-Wall", "-Wextra", "-Werror",
                            "-I" + str(startup), str(HERE / "observe-mode.c"),
                            str(startup / "launcher-server.c"), "-o", str(binary)], check=True)
            result = subprocess.run([str(binary), str(root), "/nonexistent/server", "1001", "1002"],
                                    capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn('"launcher_mode":"Root"', result.stdout)


class MountObservationControls(unittest.TestCase):
    def test_actual_held_mount_and_bounded_mountinfo_parser(self):
        with tempfile.TemporaryDirectory(prefix="ownership-mount-observer-") as directory:
            root = Path(directory)
            fixture = root / "mount.c"
            fixture.write_text(r'''
#define main original_observer_main
#include "observe-mode.c"
#undef main
int main(void) {
    struct mount_observation data = { .id = 777 };
    char good[] = "15 1 0:12 / /prefix\\040with\\040space rw,nosuid shared:7 - overlay overlay rw,lowerdir=/low,index=off\n";
    if (mount_line(good, 15, &data) != 1 || data.id != 15 ||
        strcmp(data.point, "/prefix with space") || strcmp(data.type, "overlay") ||
        strcmp(data.options, "rw,nosuid") || strcmp(data.super_options, "rw,lowerdir=/low,index=off")) return 1;
    char wrong[] = "16 1 0:12 / /prefix rw - overlay overlay rw,index=off\n";
    if (mount_line(wrong, 15, &data) != 0 || data.id != 15) return 1;
    char broken[] = "15 1 0:12 / /prefix rw overlay overlay rw\n";
    if (mount_line(broken, 15, &data) != -1 || data.id != 15) return 1;
    char small[2];
    if (mount_token(small, sizeof(small), "ab") || mount_token(small, sizeof(small), "\\00") ||
        mount_token(small, sizeof(small), "\\000")) return 1;
    int procfd = open("/proc/self", O_PATH | O_DIRECTORY | O_CLOEXEC);
    int rootfd = open("/", O_PATH | O_DIRECTORY | O_CLOEXEC);
    if (procfd < 0 || rootfd < 0 || !observe_mount(procfd, rootfd, "/", &data)) {
        fprintf(stderr, "BLOCKED: actual held-mount evidence is unavailable\n");
        return 2;
    }
    if (!data.id || !data.type[0] || !data.options[0] || !data.super_options[0] ||
        observe_mount(procfd, rootfd, "/different-prefix", &data)) return 1;
    close(rootfd); close(procfd);
    json_string("quote\" slash\\ tab\t byte\xff"); putchar('\n');
    return 0;
}
''')
            binary = root / "mount"
            startup = HERE.parents[2] / "src/startup"
            subprocess.run(["cc", "-std=gnu11", "-D_GNU_SOURCE", "-Wall", "-Wextra", "-Werror",
                            "-I" + str(HERE), "-I" + str(startup), str(fixture),
                            str(startup / "launcher-server.c"), "-o", str(binary)], check=True)
            result = subprocess.run([str(binary)], text=True, capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(json.loads(result.stdout), 'quote" slash\\ tab\t byteÿ')


if __name__ == "__main__":
    unittest.main()
