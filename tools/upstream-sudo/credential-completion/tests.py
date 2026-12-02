#!/usr/bin/env python3
"""Real host threads/forks/exec with explicit synthetic credential controls.

These controls validate the fixture, not Darling or the host's credential API.
The guest build never includes the model or its preprocessor substitutions.
"""
import errno
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent


def write_invalid_image(path):
    # Execute the actual production writer without sourcing the runner's
    # installation/runtime body. There is no production test-mode switch.
    source = (ROOT.parent / "run-privilege-contracts.sh").read_text()
    function = re.search(r"^write_completion_invalid_image\(\) \{\n.*?^\}",
                         source, re.MULTILINE | re.DOTALL)
    if function is None:
        raise ValueError("The credential fixture's invalid-image writer was not found")
    subprocess.run(["bash", "--noprofile", "--norc", "-c",
        function.group() + '\nwrite_completion_invalid_image "$1"\n',
        "invalid-image-control", str(path)], check=True, env={"PATH": os.defpath},
        stdin=subprocess.DEVNULL, capture_output=True, timeout=5)


def require_invalid_binary(data):
    # This fixture invariant deliberately excludes text and all executable
    # signatures below. It is not a model of the guest's exec implementation.
    magic = {bytes.fromhex(value) for value in (
        "feedface", "cefaedfe", "feedfacf", "cffaedfe",
        "cafebabe", "bebafeca", "cafebabf", "bfbafeca", "7f454c46")}
    if len(data) < 4 or data[:4] in magic or data.startswith(b"#!"):
        raise ValueError("Expected at least four bytes with unrecognised binary magic")
    if any(0x20 <= value < 0x7f for value in data[:4]):
        raise ValueError("The invalid fixture must start with four nonprintable bytes")


class InvalidImage(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="credential-invalid-image-")
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "invalid"
        write_invalid_image(self.path)
        self.path.chmod(0o755)

    def test_actual_writer_produces_unrecognised_binary(self):
        require_invalid_binary(self.path.read_bytes())

    def test_former_text_is_not_a_binary_failure_fixture(self):
        # At selected XNU e61ed455..., these printable leading bytes select
        # /bin/sh. Reject the old fixture without treating that behavior as a
        # Darwin contract or reproducing the internal source classifier here.
        with self.assertRaisesRegex(ValueError, "nonprintable"):
            require_invalid_binary(b"Deliberately invalid executable image.\n")

    def test_actual_binary_is_rejected_by_native_exec(self):
        # Native rejection is fixture sanity only, never guest qualification.
        with self.assertRaises(OSError) as error:
            subprocess.run([str(self.path)], check=False, stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=5)
        self.assertEqual(error.exception.errno, errno.ENOEXEC)


class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.work = Path(cls.temporary.name)
        flags = ["cc", "-std=c11", "-D_DEFAULT_SOURCE", "-Wall", "-Wextra", "-Werror", "-pthread"]
        subprocess.run(flags + ["-include", str(ROOT / "tests/control.h"), "-c",
            str(ROOT / "credential-completion.c"), "-o", str(cls.work / "fixture.o")], check=True)
        subprocess.run(flags + [str(cls.work / "fixture.o"), str(ROOT / "tests/control.c"),
            "-o", str(cls.work / "privileged")], check=True)
        shutil.copyfile(cls.work / "privileged", cls.work / "ordinary")
        (cls.work / "ordinary").chmod(0o755)
        write_invalid_image(cls.work / "invalid")
        (cls.work / "invalid").chmod(0o755)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def run_case(self, case, fault=None, passes=True):
        environment = {key: value for key, value in os.environ.items()
            if not key.startswith("CONTROL_") and key != "CREDENTIAL_CONTROL_FAULT"}
        if fault:
            environment["CREDENTIAL_CONTROL_FAULT"] = fault
        result = subprocess.run([str(self.work / "privileged"), case, "101", "202",
            str(self.work / "ordinary"), str(self.work / "privileged"), str(self.work / "invalid")],
            text=True, capture_output=True, env=environment, timeout=15)
        output = result.stdout + result.stderr
        if passes:
            self.assertEqual(result.returncode, 0, output)
            self.assertRegex(output,
                rf"CREDENTIAL_COMPLETION_RESULT case={case} checks=[1-9][0-9]* failures=0")
            self.assertNotIn("FAIL:", output)
        else:
            self.assertNotEqual(result.returncode, 0, output)
            self.assertIn("FAIL:", output)
        return output

    def test_thread_visibility(self):
        self.run_case("concurrent")

    def test_fork_independence(self):
        self.run_case("fork-activation")

    def test_exec_contract(self):
        output = self.run_case("exec-transitions")
        # The model passes argv to the actual native exec. This proves fixture
        # sanity and the returned-error check, not Darling's exec transaction.
        self.assertIn(f"CREDENTIAL_FAILED_EXEC expected_errno={errno.E2BIG} "
                      f"actual_errno={errno.E2BIG} returned=-1", output)
        self.assertIn("CREDENTIAL_EXEC_ARGUMENT_LIMIT bytes=", output)

    def test_reject_stale_thread_cache(self):
        self.run_case("concurrent", "thread-cache", False)

    def test_reject_unrelated_id_authorization(self):
        self.run_case("concurrent", "allow-third", False)

    def test_reject_failed_setter_mutation(self):
        self.run_case("concurrent", "failed-setter-mutates", False)

    def test_reject_incorrect_fork_snapshot(self):
        self.run_case("fork-activation", "fork-state", False)

    def test_reject_saved_id_change_on_failed_exec(self):
        self.run_case("exec-transitions", "failed-exec-saved", False)

    def test_reject_old_saved_ids_after_ordinary_exec(self):
        self.run_case("exec-transitions", "exec-keeps-saved", False)

    def test_reject_saved_id_change_on_oversized_exec(self):
        self.run_case("exec-transitions", "e2big-saved", False)

    def test_reject_effective_id_change_on_oversized_exec(self):
        self.run_case("exec-transitions", "e2big-effective", False)

    def test_reject_wrong_oversized_exec_error(self):
        self.run_case("exec-transitions", "e2big-errno", False)

    def test_reject_unavailable_argument_limit(self):
        self.run_case("exec-transitions", "arg-limit-unavailable", False)

    def test_reject_excessive_argument_limit(self):
        self.run_case("exec-transitions", "arg-limit-unbounded", False)


if __name__ == "__main__":
    unittest.main()
