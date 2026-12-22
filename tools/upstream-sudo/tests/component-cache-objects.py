import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("component", Path(__file__).resolve().parents[1] / "component-cache-objects.py")
component = importlib.util.module_from_spec(spec)
spec.loader.exec_module(component)


class CacheObjects(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.obj = self.root / "CMakeFiles/icucore.dir/test.o"
        self.obj.parent.mkdir(parents=True)
        self.obj.write_bytes(b"object")

    def database(self, output):
        (self.root / "compile_commands.json").write_text(json.dumps([
            {"directory":str(self.root), "command":"clang -c test.c -o " + str(output)}
        ]))

    def test_exact_object(self):
        self.database(self.obj)
        self.assertEqual(component.outputs(self.root, ["icucore"]), [self.obj])
        self.assertEqual(len(component.inventory(self.root, ["icucore"])), 1)

    def test_symlink_not_followed(self):
        self.obj.unlink()
        self.obj.symlink_to("/etc/passwd")
        self.database(self.obj)
        with self.assertRaises(ValueError):
            component.outputs(self.root, ["icucore"])

    def test_reject_unknown_target(self):
        self.database(self.obj)
        with self.assertRaises(ValueError):
            component.outputs(self.root, ["other"])

    def test_reject_missing_object(self):
        self.obj.unlink()
        self.database(self.obj)
        with self.assertRaises((ValueError, FileNotFoundError)):
            component.outputs(self.root, ["icucore"])


if __name__ == "__main__":
    unittest.main()
