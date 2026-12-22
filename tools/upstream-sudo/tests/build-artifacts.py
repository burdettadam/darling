import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("artifact", Path(__file__).resolve().parents[1] / "ci-build-artifacts.py")
artifact = importlib.util.module_from_spec(spec)
spec.loader.exec_module(artifact)


class BuildArtifacts(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.file = self.root / "helper"
        self.file.write_bytes(b"ELF")
        self.file.chmod(0o755)
        self.binding = artifact.validate_binding("a"*40, "1:2", "native-test", "b"*64)

    def test_content_and_mode_change(self):
        first = artifact.receipt(self.root, ["helper"], self.binding)
        self.file.write_bytes(b"modified")
        self.assertNotEqual(first, artifact.receipt(self.root, ["helper"], self.binding))
        self.file.chmod(0o4755)
        with self.assertRaises(ValueError):
            artifact.receipt(self.root, ["helper"], self.binding)

    def test_missing_extra_symlink_and_hardlink(self):
        (self.root / "other").write_bytes(b"extra")
        with self.assertRaises(ValueError):
            artifact.receipt(self.root, ["helper"], self.binding)
        (self.root / "other").unlink()
        (self.root / "other").symlink_to(self.file)
        with self.assertRaises(ValueError):
            artifact.receipt(self.root, ["helper", "other"], self.binding)
        (self.root / "other").unlink()
        (self.root / "other").hardlink_to(self.file)
        with self.assertRaises(ValueError):
            artifact.receipt(self.root, ["helper", "other"], self.binding)

    def test_binding_differs(self):
        first = artifact.receipt(self.root, ["helper"], self.binding)
        other = artifact.validate_binding("a"*40, "1:3", "native-test", "b"*64)
        self.assertNotEqual(first, artifact.receipt(self.root, ["helper"], other))

    def test_reject_bad_path_and_binding(self):
        with self.assertRaises(ValueError):
            artifact.record(self.root, "../helper")
        with self.assertRaises(ValueError):
            artifact.validate_binding("HEAD", "1:2", "native-test", "b"*64)


if __name__ == "__main__":
    unittest.main()
