#!/usr/bin/env python3
"""Explicit synthetic fixture controls; no host identity changes or guest qualification."""
import argparse
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

HERE = Path(__file__).resolve().parent
CMAKE = CTEST = None

# Only this transient header redirects public calls. The guest translation unit
# has no runtime control switch, and this build flag changes its final marker.
CONTROL_HEADER = r'''
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/utsname.h>
#include <unistd.h>
#define CREDENTIAL_SAVED_IDS_SYNTHETIC 1
uid_t control_getuid(void); uid_t control_geteuid(void);
gid_t control_getgid(void); gid_t control_getegid(void);
int control_seteuid(uid_t); int control_setegid(gid_t);
int control_setreuid(uid_t, uid_t); int control_setregid(gid_t, gid_t);
int control_issetugid(void); int control_uname(struct utsname *);
int control_fstat(int, struct stat *); int control_lstat(const char *, struct stat *);
ssize_t control_pread(int, void *, size_t, off_t);
pid_t control_fork(void); unsigned control_alarm(unsigned);
#define getuid control_getuid
#define geteuid control_geteuid
#define getgid control_getgid
#define getegid control_getegid
#define seteuid control_seteuid
#define setegid control_setegid
#define setreuid control_setreuid
#define setregid control_setregid
#define issetugid control_issetugid
#define uname control_uname
#define fstat control_fstat
#define lstat control_lstat
#define pread control_pread
#define fork control_fork
#define alarm control_alarm
'''

CONTROL_MODEL = r'''
#include <errno.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/utsname.h>
#include <unistd.h>
static uint32_t ru = 101, eu, su, rg = 202, eg, sg;
static unsigned fork_number;
static bool fault(const char *name) {
    const char *value = getenv("SAVED_IDS_CONTROL_FAULT");
    return value && !strcmp(value, name);
}
static void maybe_hang(void) {
    if (fork_number == 1 && (fault("alarm-hang") || fault("deadline-hang")))
        for (;;) pause();
}
uid_t control_getuid(void) { return fault("initial-ruid") ? 0 : ru; }
uid_t control_geteuid(void) { return fault("initial-euid") ? 101 : eu; }
gid_t control_getgid(void) { return fault("initial-rgid") ? 0 : rg; }
gid_t control_getegid(void) { return fault("initial-egid") ? 202 : eg; }
int control_issetugid(void) { return fault("no-taint") ? 0 : 1; }
static int deny(void) { errno = fault("wrong-denial-errno") ? EINVAL : EPERM; return -1; }
static int set_effective(bool group, uint32_t value) {
    maybe_hang();
    uint32_t *r = group ? &rg : &ru, *e = group ? &eg : &eu, *s = group ? &sg : &su;
    if (eu != 0 && value != *r && value != *e && value != *s && !fault("allow-unrelated"))
        return deny();
    *e = value;
    if (fault("effective-changes-saved")) *s = value;
    if (fault("effective-changes-real")) *r = value;
    if (!group && value != 0 && fault("uid-drop-changes-saved-gid")) sg = rg;
    return 0;
}
int control_seteuid(uid_t value) { return set_effective(false, value); }
int control_setegid(gid_t value) { return set_effective(true, value); }
static int set_pair(bool group, uint32_t first, uint32_t second) {
    uint32_t *r = group ? &rg : &ru, *e = group ? &eg : &eu, *s = group ? &sg : &su;
    bool real_allowed = first == UINT32_MAX || first == *r || first == *e ||
                        (fault("saved-only-real-allowed") && first == *s);
    bool effective_allowed = second == UINT32_MAX || second == *r || second == *e || second == *s;
    if (eu != 0 && (!real_allowed || !effective_allowed)) {
        if (fault("partial-real-update") && real_allowed && first != UINT32_MAX) *r = first;
        if (fault("denial-changes-saved")) *s = *e;
        return deny();
    }
    if (first != UINT32_MAX) *r = first;
    if (second != UINT32_MAX) *e = second;
    if (!(fault("pairs-keep-old-saved") && first == UINT32_MAX) &&
        !(fault("unchanged-keeps-saved") && first == UINT32_MAX && second == UINT32_MAX)) *s = *e;
    return 0;
}
int control_setreuid(uid_t first, uid_t second) { return set_pair(false, first, second); }
int control_setregid(gid_t first, gid_t second) { return set_pair(true, first, second); }
int control_uname(struct utsname *value) {
    int result = uname(value);
    if (result == 0 && !fault("wrong-runtime")) strcpy(value->sysname, "Darwin");
    return result;
}
int saved_ids_synthetic_image_path(char *output, uint32_t *capacity) {
    if (fault("image-path-fails")) return -1;
    ssize_t size = readlink("/proc/self/exe", output, *capacity - 1);
    if (size < 0 || (uint32_t)size >= *capacity - 1) return -1;
    output[size] = 0;
    return 0;
}
uint32_t saved_ids_synthetic_image_magic(void) {
    return fault("wrong-loaded-image") ? UINT32_C(0x464c457f) : UINT32_C(0xfeedfacf);
}
static void image_metadata(struct stat *value) {
    value->st_uid = fault("wrong-owner") ? 101 : 0;
    value->st_gid = fault("wrong-group") ? 202 : 0;
    value->st_mode = S_IFREG | (fault("missing-setid") ? 0755 : fault("writable-image") ? 06777 : 06755);
}
int control_fstat(int fd, struct stat *value) {
    int result = fstat(fd, value);
    if (!result) image_metadata(value);
    return result;
}
int control_lstat(const char *path, struct stat *value) {
    int result = lstat(path, value);
    if (!result) {
        image_metadata(value);
        if (fault("named-image-mismatch")) ++value->st_ino;
        if (fault("named-image-symlink")) value->st_mode = S_IFLNK | 0777;
    }
    return result;
}
ssize_t control_pread(int fd, void *buffer, size_t size, off_t offset) {
    if (fault("wrong-file-image")) return pread(fd, buffer, size, offset);
    if (size != sizeof(uint32_t) || offset) { errno = EINVAL; return -1; }
    uint32_t magic = UINT32_C(0xfeedfacf);
    memcpy(buffer, &magic, sizeof(magic));
    return sizeof(magic);
}
pid_t control_fork(void) {
    ++fork_number;
    if (fault("fork-fails")) { errno = EAGAIN; return -1; }
    pid_t child = fork();
    if (!child && fork_number == 1) {
        if (fault("child-exits-zero")) _exit(0);
        if (fault("child-exits-seven")) _exit(7);
        if (fault("child-signaled")) { kill(getpid(), SIGTERM); _exit(2); }
    }
    if (child > 0 && fault("parent-state-changed")) eu = 61001;
    return child;
}
unsigned control_alarm(unsigned seconds) {
    if (fault("deadline-hang") && fork_number == 1 && seconds == 3) return 0;
    return alarm(seconds);
}
'''


class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.geteuid() == 0:
            raise RuntimeError("Run these explicitly synthetic controls as an ordinary host user")
        cls.native_identity = (os.getuid(), os.geteuid(), os.getgid(), os.getegid())
        cls.temporary = tempfile.TemporaryDirectory(prefix="saved-ids-host-controls-")
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.work = Path(cls.temporary.name)
        (cls.work / "control.h").write_text(CONTROL_HEADER)
        (cls.work / "control.c").write_text(CONTROL_MODEL)
        compiler = shlex.split(os.environ.get("CC_FOR_BUILD", "cc"))
        flags = ["-std=c11", "-D_DEFAULT_SOURCE", "-D_POSIX_C_SOURCE=200809L",
                 "-Wall", "-Wextra", "-Werror", "-O1", "-g"]
        commands = [
            compiler + flags + [str(HERE / "credential-saved-ids.c"), "-o", str(cls.work / "ordinary")],
            compiler + flags + ["-include", str(cls.work / "control.h"), "-c",
                str(HERE / "credential-saved-ids.c"), "-o", str(cls.work / "fixture.o")],
            compiler + flags + [str(cls.work / "fixture.o"), str(cls.work / "control.c"),
                "-o", str(cls.work / "synthetic")],
        ]
        for command in commands:
            subprocess.run(command, check=True, capture_output=True, text=True, timeout=30)
        for name in ("ordinary", "synthetic"):
            (cls.work / name).chmod(0o755)
        cls.configuration = 0

    def tearDown(self):
        self.assertEqual((os.getuid(), os.geteuid(), os.getgid(), os.getegid()), self.native_identity)

    def execute(self, fault=None, success=False, image="synthetic", operands=("101", "202")):
        environment = {key: value for key, value in os.environ.items() if key != "SAVED_IDS_CONTROL_FAULT"}
        if fault:
            environment["SAVED_IDS_CONTROL_FAULT"] = fault
        start = time.monotonic()
        result = subprocess.run([str(self.work / image), *operands], text=True, capture_output=True,
                                env=environment, stdin=subprocess.DEVNULL, timeout=15)
        output = result.stdout + result.stderr
        if success:
            self.assertEqual(result.returncode, 0, output)
            self.assertRegex(output, r"SAVED_IDS_SYNTHETIC_RESULT cases=18 checks=[1-9][0-9]* failures=0 preconditions=verified")
            self.assertNotIn("FAIL:", output)
        else:
            self.assertNotEqual(result.returncode, 0, output)
            self.assertIn("FAIL:", output)
        if image == "synthetic":
            self.assertIn("SAVED_IDS_SYNTHETIC_HOST_CONTROL", output)
            self.assertNotIn("CREDENTIAL_SAVED_IDS_RESULT", output)
        return output, time.monotonic() - start

    def test_01_all_independent_synthetic_cases(self):
        output, _ = self.execute(success=True)
        self.assertEqual(output.count("CREDENTIAL_SAVED_IDS_CASE_RESULT"), 18)
        self.assertEqual(output.count("CREDENTIAL_SAVED_IDS_CHILD"), 18)
        self.assertEqual(output.count("exited=1 exit=0 signal=0 receipt=1"), 18)
        for domain in ("uid", "gid"):
            for ending in ("pair-to-real-rejects-zero", "unchanged-pair-restores-alternate",
                           "unchanged-pair-rejects-zero", "invalid-second-preserves-saved-zero",
                           "saved-only-real-denied-rejects-alternate", "real-zero-temporary-restore"):
                self.assertIn("case=" + domain + "-" + ending, output)
        self.assertEqual(output.count("step=drop-uid-before-group-probe"), 9)
        summary = re.search(r"^SAVED_IDS_SYNTHETIC_RESULT .*", output, re.MULTILINE)
        self.assertIsNotNone(summary)
        print(summary.group() + " host_only=true", flush=True)

    def test_02_unhooked_host_execution_fails_preconditions(self):
        output, _ = self.execute(image="ordinary")
        self.assertIn("preconditions=failed", output)
        self.assertIn("cases=0", output)
        self.assertNotIn("CREDENTIAL_SAVED_IDS_CASE_BEGIN", output)

    def test_03_invalid_id_and_argument_refusals(self):
        for value in ("0", "-1", "+1", "01", "61001", "61002", "4294967295", "4294967296",
                      "99999999999999999999", "1x"):
            for operands in ((value, "202"), ("101", value)):
                with self.subTest(operands=operands):
                    output, _ = self.execute(operands=operands)
                    self.assertNotIn("CREDENTIAL_SAVED_IDS_CASE_BEGIN", output)
        for operands in ((), ("101",), ("101", "202", "extra")):
            self.execute(operands=operands)

    def test_04_installed_image_preconditions(self):
        for fault in ("wrong-owner", "wrong-group", "missing-setid", "writable-image",
                      "named-image-mismatch", "named-image-symlink", "wrong-file-image", "image-path-fails"):
            with self.subTest(fault=fault):
                output, _ = self.execute(fault)
                self.assertIn("cases=0", output)
                self.assertNotIn("CREDENTIAL_SAVED_IDS_CASE_BEGIN", output)

    def test_05_runtime_and_entry_preconditions(self):
        for fault in ("wrong-runtime", "wrong-loaded-image", "no-taint", "initial-ruid", "initial-euid",
                      "initial-rgid", "initial-egid"):
            with self.subTest(fault=fault):
                output, _ = self.execute(fault)
                self.assertIn("cases=0", output)
                self.assertNotIn("CREDENTIAL_SAVED_IDS_CASE_BEGIN", output)

    def test_06_reject_preserving_old_saved_authority(self):
        self.execute("pairs-keep-old-saved")

    def test_07_reject_skipping_all_unchanged_saved_update(self):
        self.execute("unchanged-keeps-saved")

    def test_08_reject_partial_real_update_on_denial(self):
        self.execute("partial-real-update")

    def test_09_reject_hidden_saved_change_on_denial(self):
        self.execute("denial-changes-saved")

    def test_10_reject_saved_only_real_authorization(self):
        self.execute("saved-only-real-allowed")

    def test_11_reject_effective_only_saved_changes(self):
        self.execute("effective-changes-saved")

    def test_12_reject_effective_only_real_changes(self):
        self.execute("effective-changes-real")

    def test_13_reject_unrelated_effective_authority(self):
        self.execute("allow-unrelated")

    def test_14_reject_wrong_denial_errno(self):
        self.execute("wrong-denial-errno")

    def test_15_reject_group_saved_changes_during_uid_drop(self):
        self.execute("uid-drop-changes-saved-gid")

    def test_16_fork_failure_is_not_success(self):
        output, _ = self.execute("fork-fails")
        self.assertIn("FAIL: fork the independent credential case", output)

    def test_17_zero_exit_without_receipt_is_not_success(self):
        output, _ = self.execute("child-exits-zero")
        self.assertIn("exit=0 signal=0 receipt=0", output)

    def test_18_nonzero_child_status_is_preserved(self):
        output, _ = self.execute("child-exits-seven")
        self.assertIn("exit=7 signal=0 receipt=0", output)

    def test_19_child_signal_is_preserved(self):
        output, _ = self.execute("child-signaled")
        self.assertIn(f"signal={signal.SIGTERM} receipt=0", output)

    def test_20_child_alarm_is_enforced(self):
        output, elapsed = self.execute("alarm-hang")
        self.assertIn(f"signal={signal.SIGALRM} receipt=0", output)
        self.assertLess(elapsed, 10)

    def test_21_parent_deadline_reaps_child_without_alarm(self):
        output, elapsed = self.execute("deadline-hang")
        self.assertIn("parent deadline expired", output)
        self.assertIn(f"signal={signal.SIGKILL} receipt=0", output)
        self.assertLess(elapsed, 12)

    def test_22_parent_credential_isolation_is_checked(self):
        output, _ = self.execute("parent-state-changed")
        self.assertIn("FAIL: the parent retains its verified starting IDs", output)

    def configure(self, image="synthetic", overrides=(), succeeds=True):
        self.assertTrue(CMAKE and CTEST, "Supply CMake and CTest paths to run required registration controls")
        type(self).configuration += 1
        build = self.work / ("cmake-" + str(self.configuration))
        command = [CMAKE, "-S", str(HERE), "-B", str(build),
                   "-DGUEST_RUNNER=" + shutil.which("env"),
                   "-DGUEST_SAVED_ID_FIXTURE=" + str(self.work / image),
                   "-DGUEST_REAL_UID=101", "-DGUEST_REAL_GID=202", *overrides]
        result = subprocess.run(command, text=True, capture_output=True, timeout=25)
        if succeeds:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        return build

    def test_23_cmake_discovers_only_the_independent_saved_gate(self):
        build = self.configure()
        result = subprocess.run([CTEST, "--show-only=json-v1"], cwd=build, text=True,
                                capture_output=True, timeout=10, check=True)
        data = json.loads(result.stdout)
        self.assertEqual([row["name"] for row in data["tests"]], ["guest-credentials.saved-ids"])
        self.assertEqual(data["tests"][0]["command"][-3:], [str(self.work / "synthetic"), "101", "202"])
        props = {row["name"]: row["value"] for row in data["tests"][0]["properties"]}
        self.assertEqual(props["TIMEOUT"], 100)
        self.assertTrue(props["RUN_SERIAL"])
        self.assertIn("SAVED_IDS_SYNTHETIC", str(props["FAIL_REGULAR_EXPRESSION"]))

    def test_24_cmake_rejects_missing_or_invalid_inputs(self):
        for value in ("-DGUEST_RUNNER=", "-DGUEST_SAVED_ID_FIXTURE=relative", "-DGUEST_REAL_UID=0",
                      "-DGUEST_REAL_GID=61001", "-DGUEST_REAL_UID=4294967295",
                      "-DGUEST_REAL_GID=99999999999999999999"):
            with self.subTest(value=value):
                self.configure(overrides=(value,), succeeds=False)

    def test_25_ctest_cannot_accept_a_synthetic_all_pass(self):
        build = self.configure()
        result = subprocess.run([CTEST, "--output-on-failure"], cwd=build, text=True,
                                capture_output=True, timeout=15)
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, output)
        self.assertIn("SAVED_IDS_SYNTHETIC_RESULT cases=18", output)
        self.assertIn("0% tests passed", output)

    def test_26_ctest_missing_preconditions_is_execution_failure(self):
        build = self.configure(image="ordinary")
        result = subprocess.run([CTEST, "--output-on-failure"], cwd=build, text=True,
                                capture_output=True, timeout=15)
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, output)
        self.assertIn("preconditions=failed", output)
        self.assertNotIn("CREDENTIAL_SAVED_IDS_CASE_BEGIN", output)
        self.assertIn("0% tests passed", output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cmake", nargs="?", default=os.environ.get("CMAKE_COMMAND") or shutil.which("cmake"))
    parser.add_argument("ctest", nargs="?", default=os.environ.get("CTEST_COMMAND") or shutil.which("ctest"))
    options = parser.parse_args()
    CMAKE, CTEST = options.cmake, options.ctest
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Controls)
    outcome = unittest.TextTestRunner(verbosity=2).run(suite)
    print(f"SAVED_ID_HOST_CONTROL_RESULT tests={outcome.testsRun} failures={len(outcome.failures)} "
          f"errors={len(outcome.errors)} skipped={len(outcome.skipped)} guest_qualified=false", flush=True)
    raise SystemExit(not outcome.wasSuccessful())
