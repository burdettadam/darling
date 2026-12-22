#!/usr/bin/env python3
"""Controls for the failure-atomicity observer, not Mach-O compatibility."""

import importlib.util
import pathlib
import signal
import tempfile
import unittest

spec = importlib.util.spec_from_file_location(
    "candidate_gate", pathlib.Path(__file__).with_name("qualify-install-name.py")
)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


class FailureObserverTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="editor-qualification-")
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.input = self.root / "input"
        self.input.write_bytes(b"fixture")

    def candidate(self, body):
        command = self.root / "candidate"
        command.write_text("#!/bin/sh\n" + body + "\n")
        command.chmod(0o755)
        return command

    def test_clean_nonzero_error(self):
        editor = self.candidate("exit 1")
        gate.command_failure(editor, self.input)
        self.assertEqual(self.input.read_bytes(), b"fixture")

    def test_partial_write_then_error_is_rejected(self):
        editor = self.candidate('printf changed > "$1"; exit 1')
        with self.assertRaisesRegex(AssertionError, "modified its input"):
            gate.command_failure(editor, self.input)

    def test_success_is_not_a_refusal(self):
        editor = self.candidate("exit 0")
        with self.assertRaisesRegex(AssertionError, "expected a normal nonzero error"):
            gate.command_failure(editor, self.input)

    def test_crash_is_not_a_refusal(self):
        editor = self.candidate(f"kill -{signal.SIGTERM.value} $$")
        with self.assertRaisesRegex(AssertionError, "expected a normal nonzero error"):
            gate.command_failure(editor, self.input)

    def test_required_edit_failure_is_reported_even_if_unchanged(self):
        editor = self.candidate("exit 1")
        with self.assertRaisesRegex(AssertionError, "input unchanged"):
            gate.command_edit(editor, self.input)
        self.assertEqual(self.input.read_bytes(), b"fixture")

    def test_required_edit_failure_with_mutation_is_distinguished(self):
        editor = self.candidate('printf changed > "$1"; exit 1')
        with self.assertRaisesRegex(AssertionError, "changed the input"):
            gate.command_edit(editor, self.input)

    def test_required_edit_crash_is_not_clean_refusal(self):
        editor = self.candidate(f"kill -{signal.SIGTERM.value} $$")
        with self.assertRaisesRegex(AssertionError, "terminated by signal"):
            gate.command_edit(editor, self.input)


if __name__ == "__main__":
    unittest.main(verbosity=2)
