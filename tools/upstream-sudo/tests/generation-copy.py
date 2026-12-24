"""Independent working-copy validation without a mount or elevated access."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

CHECK = Path(__file__).resolve().parents[1] / "native-ownership/check-generation.py"


class Copy(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.source = Path(temporary.name) / "source"
        self.target = self.source.with_name("copy")
        for tree in (self.source, self.target):
            (tree / "usr").mkdir(parents=True)
            (tree / "usr/a").write_bytes(b"fixture")
            os.link(tree / "usr/a", tree / "usr/b")
            (tree / "link").symlink_to("usr/a")
            (tree / "opt").mkdir()
            (tree / "opt/base").write_bytes(b"base")

    def check(self, expected):
        result = subprocess.run([sys.executable, "-IB", CHECK, self.source, self.target],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, expected, result.stderr)

    def test_fixtures(self):
        (self.target / "opt/sudo-upstream").mkdir()
        self.check(0)
        (self.target / "opt/base").write_bytes(b"changed")
        self.check(1)

    def test_alias(self):
        (self.target / "usr/b").unlink()
        shutil.copy2(self.target / "usr/a", self.target / "usr/b")
        self.check(1)

    def test_link(self):
        (self.target / "link").unlink()
        (self.target / "link").symlink_to("usr/b")
        self.check(1)

    def test_mode(self):
        (self.target / "usr/a").chmod(0o700)
        self.check(1)

    def test_nested_opt(self):
        (self.target / "usr/opt").mkdir()
        self.check(1)


if __name__ == "__main__":
    unittest.main()
