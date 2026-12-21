#!/usr/bin/env python3
"""Real Linux fork/ptrace/socket controls with explicit synthetic guest records.

These never execute Darling, change native credentials or qualify a guest gate.
"""
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import stat
import struct
import subprocess
import tempfile
import time
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

import controller
import run as producer

ROOT = Path(__file__).resolve().parent


class ProtocolAndSources(unittest.TestCase):
    def record(self, **changes):
        values = [controller.MAGIC, controller.VERSION, controller.CHILD, 0,
                  123, 123, 1001, 0, 1001, 0, 2, 0, 0, 1001] + [0] * 30
        names = {"kind": 2, "error": 3, "pid": 4, "tid": 5,
                 "ruid": 6, "euid": 7, "rgid": 8, "egid": 9, "count": 10, "detail": 11}
        for key, value in changes.items():
            values[names[key]] = value
        return struct.pack(f"!{controller.WORDS}I", *values) + b"a" * 64

    def test_fixed_records_reject_truncation_and_wrong_nonce(self):
        value = self.record()
        self.assertEqual(controller.decode(value, "a" * 64)["groups"], [0, 1001])
        for damaged, nonce in ((value[:-1], "a" * 64), (value, "b" * 64), (value + b"x", "a" * 64)):
            with self.assertRaises(controller.Failure):
                controller.decode(damaged, nonce)
        for invalid in (-1, 0, 1, 0x80000000, os.getpid(), 123):
            with self.assertRaises(controller.Failure):
                controller.checked_newborn(invalid, 123)

    def test_group_record_bounds_are_not_truncated_into_success(self):
        with self.assertRaises(controller.Failure):
            controller.decode(self.record(count=33), "a" * 64)
        with self.assertRaises(controller.Failure):
            controller.decode(self.record(count=0), "a" * 64)

    def test_fixture_entry_rejection_is_not_a_connection_failure(self):
        channel = mock.Mock()
        channel.recv.return_value = self.record(kind=controller.ERROR, error=22, detail=1)
        instance = controller.Controller(mock.Mock(), "a" * 64, {}, {}, {}, [])
        with mock.patch.object(controller.select, "select", return_value=([channel], [], [])):
            with self.assertRaises(controller.Failure) as failure:
                instance.receive(channel)
        self.assertEqual(failure.exception.status, "not_reached")
        self.assertEqual(instance.report["stage"], "fixture-entry-rejected")
        self.assertEqual(instance.report["observations"]["fixture_error"]["detail"], 1)
        self.assertEqual(instance.report["events"][-1]["event"], "fixture-entry-rejected")
        self.assertFalse(instance.traced)
        report = dict(instance.report, status=failure.exception.status,
                      error=str(failure.exception), source_sha="a" * 40,
                      elapsed_seconds=0, full_transition_qualified=False)
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            with (work / "result.json").open("wb") as a, (work / "result.xml").open("wb") as b:
                producer.write_results(a, b, report)
            suite = ET.parse(work / "result.xml").getroot()
            self.assertEqual(suite.attrib["failures"], "1")
            self.assertIn("fixture-entry-rejected", suite.find("testcase/failure").text)

    def test_fixture_mutation_rejection_retains_failed_status(self):
        channel = mock.Mock()
        channel.recv.return_value = self.record(kind=controller.ERROR, error=1, detail=6)
        instance = controller.Controller(mock.Mock(), "a" * 64, {}, {}, {}, [])
        instance.traced.add(123)
        with mock.patch.object(controller.select, "select", return_value=([channel], [], [])):
            with self.assertRaises(controller.Failure) as failure:
                instance.receive(channel)
        self.assertEqual(failure.exception.status, "failed")
        self.assertEqual(instance.report["stage"], "fixture-mutation-rejected")
        self.assertEqual(instance.report["observations"]["fixture_error"]["detail"], 6)

    def test_cleanup_exits_do_not_replace_execution_failure_stage(self):
        instance = controller.Controller(mock.Mock(), "a" * 64, {}, {}, {}, [])
        launcher = mock.Mock(pid=999)
        def reject():
            instance.traced.update((123, 124))
            instance.event("fixture-mutation-rejected")
            raise controller.Failure("synthetic mutation rejection")
        with mock.patch.object(instance, "accept", side_effect=reject), \
                mock.patch.object(controller.os, "kill"), \
                mock.patch.object(controller.os, "waitpid",
                                  side_effect=lambda pid, flags: (pid, signal.SIGKILL)):
            report = instance.execute(launcher)
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["error"], "synthetic mutation rejection")
        self.assertEqual(report["stage"], "fixture-mutation-rejected")
        self.assertTrue(report["cleanup"]["completed"])
        self.assertEqual(report["native_exits"], {"123": -signal.SIGKILL, "124": -signal.SIGKILL})
        self.assertEqual([event["event"] for event in report["events"]],
                         ["fixture-mutation-rejected", "native-exit", "native-exit"])

    def test_invalid_fixture_error_stage_does_not_claim_known_rejection(self):
        for stage, error in ((0, 22), (9, 22), (1, 0)):
            with self.subTest(stage=stage, error=error):
                with self.assertRaises(controller.Failure):
                    controller.decode(self.record(kind=controller.ERROR, error=error, detail=stage), "a" * 64)

    def test_inherited_and_changed_states_are_distinct(self):
        value = controller.decode(self.record(), "a" * 64)
        controller.expect_state(value, 1001, 1001, False)
        with self.assertRaises(controller.Failure):
            controller.expect_state(value, 1001, 1001, True)
        for name in ("ruid", "euid", "rgid", "egid"):
            damaged = dict(value, **{name: 70000})
            with self.assertRaises(controller.Failure):
                controller.expect_state(damaged, 1001, 1001, False)

    def test_new_output_is_readable_only_by_original_caller(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory).resolve()
            with producer.output_file(work / "new.json", work, os.getuid(), os.getgid()) as stream:
                value = os.fstat(stream.fileno())
                self.assertEqual((value.st_uid, value.st_gid), (os.getuid(), os.getgid()))
                self.assertEqual(stat.S_IMODE(value.st_mode), 0o600)
                stream.write(b"retained")
            self.assertEqual((work / "new.json").read_bytes(), b"retained")

    def test_existing_output_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory).resolve()
            path = work / "existing"
            path.write_bytes(b"existing")
            with self.assertRaises(FileExistsError):
                producer.output_file(path, work, os.getuid(), os.getgid())
            self.assertEqual(path.read_bytes(), b"existing")

    def test_symlink_parent_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory).resolve()
            (work / "real").mkdir()
            (work / "alias").symlink_to(work / "real", target_is_directory=True)
            with self.assertRaises(ValueError):
                producer.output_file(work / "alias/new", work, os.getuid(), os.getgid())
            self.assertFalse((work / "real/new").exists())

    def test_partial_success_cannot_emit_the_exec_case(self):
        self.check_junit("passed", 0)

    def test_inconclusive_is_a_failed_case_never_skipped(self):
        self.check_junit("inconclusive", 1)

    def check_junit(self, status, failures):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory).resolve()
            report = {"source_sha": "a" * 40, "status": status, "elapsed_seconds": 0,
                      "full_transition_qualified": False}
            with (work / "result.json").open("wb") as a, (work / "result.xml").open("wb") as b:
                producer.write_results(a, b, report)
            suite = ET.parse(work / "result.xml").getroot()
            self.assertEqual(suite.attrib["tests"], "1")
            self.assertEqual(suite.attrib["failures"], str(failures))
            self.assertEqual(suite.attrib["skipped"], "0")
            self.assertEqual([x.attrib["name"] for x in suite.findall("testcase")], [producer.TEST_NAME])
            output = json.loads(suite.find("testcase/system-out").text)
            self.assertFalse(output["full_transition_qualified"])

    def test_actual_guest_sources_have_native_c_syntax_and_strict_groups(self):
        # Declaration-only syntax control. This does not replace the real
        # source-SDK compile or execute Darwin APIs on Linux.
        with tempfile.TemporaryDirectory() as directory:
            header = Path(directory) / "darwin-declarations.h"
            header.write_text("#include <pthread.h>\n#include <stdint.h>\n"
                "int pthread_main_np(void);\nint pthread_threadid_np(pthread_t, uint64_t *);\n")
            command = [os.environ.get("CC_FOR_BUILD", "cc"), "-std=c11",
                       "-Wall", "-Wextra", "-Werror", "-fsyntax-only"]
            # Only the Darwin main source needs these native declarations.
            # Pre-including pthread.h in the strict group TU would select host
            # feature macros before that source can establish its own contract.
            for name, extra in (("fork-boundary.c", ["-D_DEFAULT_SOURCE", "-include", str(header)]),
                                ("installed-groups.c", [])):
                compiled = subprocess.run(command + extra + [str(ROOT / name)],
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                self.assertEqual(compiled.returncode, 0, compiled.stderr.decode())
            for macro in ("_DARWIN_C_SOURCE", "_DARWIN_UNLIMITED_GETGROUPS"):
                with self.subTest(macro=macro):
                    rejected = subprocess.run(command + [f"-D{macro}=1", str(ROOT / "installed-groups.c")],
                                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    self.assertNotEqual(rejected.returncode, 0)
                    self.assertIn(b"installed groups", rejected.stderr)

    def test_shared_installed_group_reader_is_read_only(self):
        # Build the adapter separately from a Darwin-extension consumer. The
        # host has no Darwin directory-membership extension; it independently
        # checks the adapter's count and complete list without changing groups.
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            source = work / "consumer.c"
            source.write_text("""#define _DARWIN_C_SOURCE 1
#include "installed-groups.h"
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
int main(void) {
    int count = darling_installed_groups(0, NULL);
    if (count < 0) return 1;
    gid_t *groups = calloc(count ? (size_t)count : 1, sizeof(*groups));
    if (!groups) return 2;
    if (darling_installed_groups(count, groups) != count) {
        free(groups);
        return 3;
    }
    printf("%d\\n", count);
    for (int i = 0; i < count; ++i)
        printf("%ju\\n", (uintmax_t)groups[i]);
    free(groups);
    return 0;
}
""")
            command = [os.environ.get("CC_FOR_BUILD", "cc"), "-std=c11",
                       "-Wall", "-Wextra", "-Werror"]
            adapter = work / "installed-groups.o"
            executable = work / "consumer"
            subprocess.run(command + ["-c", str(ROOT / "installed-groups.c"), "-o", str(adapter)],
                           check=True)
            subprocess.run(command + ["-I", str(ROOT), str(source), str(adapter), "-o", str(executable)],
                           check=True)
            before = os.getgroups()
            output = subprocess.check_output([str(executable)], text=True).splitlines()
            self.assertEqual(int(output[0]), len(before))
            self.assertEqual(sorted(map(int, output[1:])), sorted(before))
            self.assertEqual(os.getgroups(), before)


class NativeController(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = tempfile.TemporaryDirectory(prefix="fork-controller-build-")
        cls.executable = Path(cls.build.name) / "native-fixture"
        subprocess.run([os.environ.get("CC_FOR_BUILD", "cc"), "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-pthread", "-I", str(ROOT), str(ROOT / "tests/native-fixture.c"),
                        "-o", str(cls.executable)], check=True)
        cls.image = controller.file_identity(cls.executable)

    @classmethod
    def tearDownClass(cls):
        cls.build.cleanup()

    def experiment(self, mode="good", change_timeout=0.15, timeout=2, image=None,
                   native=None, expect_survival=False):
        with tempfile.TemporaryDirectory(prefix="fork-control-") as directory:
            endpoint = Path(directory) / "s"
            nonce = "0123456789abcdef" * 4
            listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            listener.bind(str(endpoint)); listener.listen(3)
            os.chmod(endpoint, 0o600)
            uid, gid = os.getuid(), os.getgid()
            argv = [str(self.executable), str(endpoint), nonce, str(uid), str(gid), mode]
            expected = native or {"uid": uid, "gid": gid, "groups": sorted(os.getgroups())}
            instance = controller.Controller(listener, nonce, expected,
                image or self.image, self.image, argv, timeout=timeout, change_timeout=change_timeout)
            process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL)
            started = time.monotonic()
            try:
                result = instance.execute(process)
                elapsed = time.monotonic() - started
                if expect_survival:
                    self.assertIsNone(process.poll(), "Invalid peer must not be signalled")
                    self.assertEqual(controller.process(process.pid)["tracer_pid"], 0)
                    self.assertEqual(instance.bound, {}, "Unvalidated peer is not a cleanup signal target")
                self.assertLess(elapsed, timeout + 1.5)
                for pid in instance.traced:
                    self.fail(f"Controller retained a tracee: {pid}")
                return result
            finally:
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=3)
                listener.close()

    def assert_failure(self, mode, **kwargs):
        result = self.experiment(mode, **kwargs)
        self.assertNotEqual(result["status"], "passed", result)
        self.assertTrue(result["cleanup"]["completed"], result)
        return result

    def test_real_fork_is_held_until_parent_change(self):
        result = self.experiment()
        self.assertEqual(result["status"], "passed", result)
        events = [x["event"] for x in result["events"]]
        order = ["forker-seized", "newborn-held", "native-parent-resumed",
                 "parent-change-requested", "parent-change-completed-while-child-held",
                 "newborn-released", "child-inherited-prefork-state",
                 "parent-state-independent-and-child-reaped", "completed"]
        positions = [events.index(name) for name in order]
        self.assertEqual(positions, sorted(positions))
        self.assertEqual(sorted(result["native_exits"].values()), [0, 0])
        self.assertTrue(result["cleanup"]["completed"])

    def test_actual_mapped_inode_can_differ_from_staged_inode(self):
        with tempfile.TemporaryDirectory() as directory:
            staged = Path(directory) / "staged"
            shutil.copyfile(self.executable, staged)
            image = controller.file_identity(staged)
            self.assertNotEqual(image["inode"], self.image["inode"])
            result = self.experiment(image=image)
            self.assertEqual(result["status"], "passed", result)
            self.assertEqual(result["parent_identity"]["mapped_image"]["inode"], self.image["inode"])

    def test_bad_tid_peer_survives_without_trace_or_signal(self):
        self.assert_failure("bad-tid", expect_survival=True)

    def test_bad_nonce_peer_survives_without_trace_or_signal(self):
        self.assert_failure("bad-nonce", expect_survival=True)

    def test_bad_version_peer_survives_without_trace_or_signal(self):
        self.assert_failure("bad-version", expect_survival=True)

    def test_wrong_complete_image_peer_survives(self):
        changed = dict(self.image, sha256="0" * 64)
        self.assert_failure("linger", image=changed, expect_survival=True)

    def test_native_peer_credentials_are_checked(self):
        wrong = {"uid": os.getuid() + 1, "gid": os.getgid(), "groups": sorted(os.getgroups())}
        self.assert_failure("linger", native=wrong, expect_survival=True)

    def test_main_cannot_impersonate_existing_worker(self):
        self.assert_failure("worker-is-main")

    def test_wrong_process_same_worker_tid_is_rejected(self):
        self.assert_failure("changed-pid-worker")

    def test_child_pid_is_bound_to_kernel_newborn(self):
        self.assert_failure("wrong-child-pid")

    def test_late_parent_snapshot_is_rejected(self):
        result = self.assert_failure("wrong-snapshot")
        self.assertIn("pre-fork", result["error"])

    def test_parent_state_must_remain_independent(self):
        self.assert_failure("parent-drift")

    def test_parent_setter_failure_cleans_up_held_child(self):
        result = self.assert_failure("change-fails")
        self.assertEqual(result["stage"], "fixture-mutation-rejected")
        self.assertIn("child_identity", result)
        self.assertEqual(len(result["native_exits"]), 2)

    def test_newborn_pidfd_failure_still_sends_real_fatal_signal(self):
        original = os.pidfd_open
        calls = []
        def open_descriptor(pid, flags):
            calls.append(pid)
            if len(calls) == 2:
                raise OSError(24, "synthetic descriptor exhaustion")
            return original(pid, flags)
        with mock.patch.object(controller.os, "pidfd_open", side_effect=open_descriptor):
            result = self.assert_failure("good")
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(result["native_exits"]), 2)

    def test_blocked_setter_is_inconclusive_and_child_is_reaped(self):
        result = self.assert_failure("change-blocks")
        self.assertEqual(result["status"], "inconclusive", result)
        self.assertNotIn("newborn-released", [x["event"] for x in result["events"]])
        self.assertEqual(len(result["native_exits"]), 2)

    def test_expired_native_fork_deadline_has_bounded_cleanup(self):
        self.assert_failure("no-fork", timeout=0.2)

    def test_signalled_child_does_not_qualify(self):
        self.assert_failure("signal-child")

    def test_entry_error_is_prompt_and_never_attached(self):
        result = self.assert_failure("entry-error")
        self.assertEqual(result["status"], "not_reached")
        self.assertEqual(result["stage"], "fixture-entry-rejected")
        self.assertNotIn("forker-seized", [x["event"] for x in result["events"]])

    def test_exit_before_endpoint_is_prompt(self):
        result = self.assert_failure("early-exit")
        self.assertEqual(result["status"], "not_reached")


if __name__ == "__main__":
    unittest.main(verbosity=2)
