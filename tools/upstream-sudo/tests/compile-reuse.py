import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("reuse", Path(__file__).resolve().parents[1] / "ci-compile-reuse.py")
reuse = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reuse)


class TestReuse(unittest.TestCase):
    def entry(self, target, extra=(), directory="/build", file="/src/a.cpp"):
        return {"directory": directory, "file": file,
                "arguments": ["clang++", "-c", file, "-MD", "-MF", target + ".d",
                              "-MT", target, "-o", target, *extra]}

    def test_identical(self):
        r = reuse.report([self.entry("a.o"), self.entry("b.o"), self.entry("a.o")])
        self.assertEqual(r["potential_redundant_compiles"], 1)

    def test_different_flags(self):
        r = reuse.report([self.entry("a.o"), self.entry("b.o", ["-DTEST=1"]),
                          self.entry("c.o", ["-fPIC"]), self.entry("d.o", ["-fsanitize=address"]),
                          self.entry("e.o", ["-target", "arm64-apple-darwin"])])
        self.assertEqual(r["potential_redundant_compiles"], 0)

    def test_different_directory_or_source(self):
        r = reuse.report([self.entry("a.o"), self.entry("b.o", directory="/other"),
                          self.entry("c.o", file="/src/b.cpp")])
        self.assertEqual(r["potential_redundant_compiles"], 0)

    def test_complex_output(self):
        for flag in ["@flags", "-gsplit-dwarf", "-fprofile-generate", "--coverage"]:
            self.assertIsNone(reuse.candidate(self.entry("a.o", [flag])))

    def test_command_string(self):
        a = self.entry("a.o")
        b = self.entry("b.o")
        b["command"] = " ".join(b.pop("arguments"))
        self.assertEqual(reuse.report([a, b])["potential_redundant_compiles"], 1)


if __name__ == "__main__":
    unittest.main()
