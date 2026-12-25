"""Independent working-copy validation without a mount or elevated access."""
import os
from pathlib import Path
import shutil
import runpy
import stat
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

    def check(self, expected, *args):
        result = subprocess.run([sys.executable, "-IB", CHECK, self.source, self.target, *args],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, expected, result.stderr)

    def test_fixtures(self):
        (self.target / "opt/sudo-upstream").mkdir()
        self.check(0)
        (self.target / "opt/base").write_bytes(b"changed")
        self.check(1)

    def test_native_directories(self):
        for tree in (self.source, self.target):
            (tree / "private/tmp").mkdir(parents=True)
            (tree / "private/tmp").chmod(0o555)
            (tree / "usr").chmod(0o555)
        installed = self.source.with_name("installed")
        shutil.copytree(self.source, installed, symlinks=True)
        (installed / "private/tmp").chmod(0o1777)
        (installed / "usr").chmod(0o755)
        self.check(0, "--installed", installed, "--prepare")
        self.check(0, "--installed", installed)
        self.assertEqual((self.source / "private/tmp").stat().st_mode & 0o7777, 0o555)
        self.assertEqual((self.target / "private/tmp").stat().st_mode & 0o7777, 0o1777)
        (self.target / "usr").chmod(0o555)
        self.check(1, "--installed", installed)

    def test_fixture_identity(self):
        fixture = runpy.run_path(str(CHECK))["expected_sudo_fixture"]
        key = "opt/sudo-upstream/bin/sudo"
        payload = (key, 1, b"digest")
        expected = {key: (0, 0, stat.S_IFREG | 0o555, payload)}
        fixture(expected)
        self.assertEqual(expected[key], (0, 0, stat.S_IFREG | 0o4755, payload))
        for row in [(1, 0, stat.S_IFREG | 0o555, payload), (0, 0, stat.S_IFLNK | 0o555, payload),
                    (0, 0, stat.S_IFREG | 0o555, (key, 2, b"digest"))]:
            with self.assertRaises(ValueError):
                fixture({key: row})
        self.check(1, "--sudo-fixture", "--prepare")

    def test_forbidden_write(self):
        installed = self.source.with_name("installed")
        shutil.copytree(self.source, installed, symlinks=True)
        (installed / "usr").chmod(0o777)
        self.check(1, "--installed", installed, "--prepare")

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
