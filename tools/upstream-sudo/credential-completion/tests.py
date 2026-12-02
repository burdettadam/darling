#!/usr/bin/env python3
"""Real host threads/forks/exec with explicit synthetic credential controls.

These controls validate the fixture, not Darling or the host's credential API.
The guest build never includes the model or its preprocessor substitutions.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent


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
        (cls.work / "invalid").write_text("not an executable image\n")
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

    def test_thread_visibility(self):
        self.run_case("concurrent")

    def test_fork_independence(self):
        self.run_case("fork-activation")

    def test_exec_contract(self):
        self.run_case("exec-transitions")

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


if __name__ == "__main__":
    unittest.main()
