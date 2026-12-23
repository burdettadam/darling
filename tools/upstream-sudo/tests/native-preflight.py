import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("preflight", Path(__file__).resolve().parents[1] / "ci-native-preflight.py")
preflight = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preflight)


class Preflight(unittest.TestCase):
    def test_all_groups_join_on_failure(self):
        with tempfile.TemporaryDirectory() as scratch:
            work = Path(scratch) / "work"
            _, passed = preflight.run_batch({
                "fail": [[sys.executable, "-c", "raise SystemExit(7)"]],
                "other": [[sys.executable, "-c", "print('independent')"]],
            }, 2, work, Path(scratch))
            self.assertFalse(passed)
            self.assertIn("independent", (work / "other.log").read_text())

    def test_existing_work_is_rejected(self):
        with tempfile.TemporaryDirectory() as scratch:
            with self.assertRaises(FileExistsError):
                preflight.run_batch({}, 1, Path(scratch), Path(scratch))

    def test_command_inventory(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            self.assertEqual(sum(map(len, preflight.groups("before", root).values())), 5)
            self.assertEqual(sum(map(len, preflight.groups("after", root).values())), 8)
            self.assertEqual(preflight.groups("before", root)["package-isolation"][1][-1],
                             str(root.with_name(root.name + "-isolation")))

    def test_explicit_isolation_and_output(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            receipt = root / "package-isolation"
            self.assertEqual(preflight.groups("before", root, receipt)["package-isolation"][1][-1], str(receipt))
            output = root / "github-output"
            _, passed = preflight.run_batch({
                "package-isolation": [[sys.executable, "-c", "raise SystemExit(7)"]],
                "boundary": [[sys.executable, "-c", "print('pass')"]],
            }, 2, root / "work", root, output)
            self.assertFalse(passed)
            self.assertEqual(set(output.read_text().splitlines()), {"package_isolation=failure", "boundary=success"})

    def test_after_phase_isolates_failures_and_preserves_workflow_summary(self):
        for failure in ("ledger", "ownership", "direct-runner", "pam-install", None):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as scratch:
                root = Path(scratch)
                groups = preflight.groups("after", root)
                self.assertEqual(groups["direct-runner"][0][-1], "tools/upstream-sudo/tests/direct-runner.py")
                selected = {name: [[sys.executable, "-c", "raise SystemExit(7)" if name == failure
                                    else "pass"]] for name in groups}
                output = root / "results"
                _, passed = preflight.run_batch(selected, 2, root / "work", root, output)
                self.assertEqual(passed, failure is None)
                results = {name.replace("-", "_"): "failure" if name == failure else "success"
                           for name in groups}
                results["acceptance"] = "success" if failure in (None, "ownership") else "failure"
                self.assertEqual(dict(line.split("=") for line in output.read_text().splitlines()), results)

    def test_success(self):
        with tempfile.TemporaryDirectory() as scratch:
            _, passed = preflight.run_batch({"a": [[sys.executable, "-c", "print('a')"]],
                                             "b": [[sys.executable, "-c", "print('b')"]]},
                                            2, Path(scratch) / "work", Path(scratch))
            self.assertTrue(passed)


if __name__ == "__main__":
    unittest.main()
