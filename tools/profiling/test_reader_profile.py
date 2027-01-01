# SPDX-License-Identifier: GPL-3.0-or-later
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("reader-profile.py")
spec = importlib.util.spec_from_file_location("reader_profile", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ReaderProfileTest(unittest.TestCase):
    def test_parse_rejects_missing_duplicate_and_zero(self):
        valid = "select 1 ns/op\nthin 2.5 ns/op\nuniversal 3 ns/op\n"
        self.assertEqual(module.parse(valid)["thin"], 2.5)
        for bad in (valid + "thin 1 ns/op", valid.replace("thin 2.5", "thin 0"), "select 1 ns/op"):
            with self.assertRaises(ValueError):
                module.parse(bad)

    def test_pairing_and_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("darling", "burdettie"):
                repo = root / name
                subprocess.run(["git", "init", "-q", str(repo)], check=True)
                subprocess.run(["git", "-C", str(repo), "-c", "user.name=Test", "-c",
                                "user.email=test@example.invalid", "commit", "--allow-empty", "-qm", "test"], check=True)
            for suffix, value in (("", 10), ("_rust", 8)):
                binary = root / f"mldr_segment_mapping{suffix}_test"
                binary.write_text(f"#!/bin/sh\n[ \"$1\" = --benchmark ] || exit 0\nprintf 'select {value} ns/op\\nthin {value} ns/op\\nuniversal {value} ns/op\\n'\n")
                binary.chmod(0o755)
            out = root / "report.json"
            cmd = [sys.executable, str(SCRIPT), "--build", str(root), "--darling", str(root/"darling"),
                   "--burdettie", str(root/"burdettie"), "--output", str(out), "--rounds", "2"]
            subprocess.run(cmd, check=True, capture_output=True)
            result = json.loads(out.read_text())
            self.assertEqual(len(result["samples"]), 8)
            self.assertEqual([s["variant"] for s in result["samples"]], ["c","rust","rust","c","rust","c","c","rust"])
            self.assertEqual(result["summary"]["select"]["paired_rust_over_c"]["median"], 0.8)
            out.unlink()
            binary.write_text("#!/bin/sh\nexit 1\n")
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
