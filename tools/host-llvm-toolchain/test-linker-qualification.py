#!/usr/bin/env python3
"""Controls for qualification reporting; no Mach-O tooling is mocked as a pass."""
import importlib.util
import pathlib
import sys
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location(
    "qualification", pathlib.Path(__file__).with_name("qualify-linker.py"))
GATE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GATE)


class GateControls(unittest.TestCase):
    def complete(self):
        return [dict(backend=backend, arch=arch, case=case, passed=True)
                for backend in ("ld64", "lld")
                for arch in GATE.ARCHES for case in GATE.CASES]

    def test_complete_pass(self):
        self.assertEqual(GATE.summarize(self.complete()), 0)

    def test_candidate_failure(self):
        results = self.complete()
        next(row for row in results if row["backend"] == "lld")["passed"] = False
        self.assertEqual(GATE.summarize(results), 2)

    def test_baseline_failure_is_not_candidate_evidence(self):
        results = self.complete()
        next(row for row in results if row["backend"] == "ld64")["passed"] = False
        self.assertEqual(GATE.summarize(results), 1)

    def test_empty_missing_and_duplicated_receipts_rejected(self):
        results = self.complete()
        for partial in ([], results[:-1], results + [results[-1]]):
            with self.subTest(count=len(partial)):
                self.assertEqual(GATE.summarize(partial), 1)

    def test_expected_error_requires_error_status_not_signal_or_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixture = GATE.Fixture(None, pathlib.Path(tmp) / "fixture", "x86_64", None)
            fixture.command(sys.executable, "-c", "raise SystemExit(7)", fails=True)
            with self.assertRaises(GATE.QualificationFailure):
                fixture.command(sys.executable, "-c", "pass", fails=True)
            with self.assertRaises(GATE.QualificationFailure):
                fixture.command(sys.executable, "-c",
                                "import os, signal; os.kill(os.getpid(), signal.SIGTERM)",
                                fails=True)
            with self.assertRaises(GATE.QualificationFailure):
                fixture.command(sys.executable, "-c", "raise SystemExit(7)")

    def test_error_requires_intended_missing_symbol(self):
        pattern = r"(?is)undefined symbols?.*?\b_missing_value\b"
        with tempfile.TemporaryDirectory() as tmp:
            fixture = GATE.Fixture(None, pathlib.Path(tmp) / "fixture", "i386", None)
            fixture.command(sys.executable, "-c",
                            "import sys; sys.exit('Undefined symbols for i386: _missing_value')",
                            fails=True, error_pattern=pattern)
            for failure in ("missing or unsupported -arch i386",
                            "undefined symbol: _wrong_value"):
                with self.subTest(failure=failure), self.assertRaises(GATE.QualificationFailure):
                    fixture.command(sys.executable, "-c", f"import sys; sys.exit({failure!r})",
                                    fails=True, error_pattern=pattern)


if __name__ == "__main__":
    unittest.main(verbosity=2)
