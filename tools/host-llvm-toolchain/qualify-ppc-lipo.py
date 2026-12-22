#!/usr/bin/env python3
"""Qualify one explicit LLVM PPC merge candidate, without retrying another mode.

Synthetic Mach-O object headers only (no Apple binaries or compiler required).
Run with the real CMake and candidate lipo; success is fixture evidence, not a
qualification of the full PPC guest build. The legacy merge path is unchanged.
"""
import argparse
import pathlib
import struct
import subprocess
import tempfile
import unittest

ARGS = None


def object_with_uuid(cpu, subtype, endian, marker):
    """Public Mach-O MH_OBJECT header and distinct LC_UUID test payload."""
    wide = bool(cpu & 0x1000000)
    command = struct.pack(endian + "II16s", 0x1B, 24, bytes([marker]) * 16)
    header = struct.pack(endian + "7I", 0xFEEDFACF if wide else 0xFEEDFACE,
                         cpu, subtype, 1, 1, len(command), 0)
    return header + (b"\0" * 4 if wide else b"") + command


class MergeQualification(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="darling-ppc-lipo-")
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        self.inputs = {}
        for arch, cpu, subtype, endian in (
            ("i386", 7, 3, "<"),
            ("x86_64", 0x1000007, 3, "<"),
            ("arm64", 0x100000C, 0, "<"),
            ("ppc", 18, 0, ">"),
        ):
            self.inputs[arch] = self.write(arch, object_with_uuid(cpu, subtype, endian, 1))
        self.new_ppc = self.write("replacement-ppc", object_with_uuid(18, 0, ">", 2))
        self.fat = self.root / "combined"

    def write(self, name, content):
        path = self.root / name
        path.write_bytes(content)
        return path

    def call(self, *argv, fail=False):
        result = subprocess.run([str(arg) for arg in argv], cwd=self.root,
                                capture_output=True, timeout=30)
        if fail:
            self.assertNotEqual(result.returncode, 0, (argv, result.stdout, result.stderr))
        else:
            self.assertEqual(result.returncode, 0, (argv, result.stdout, result.stderr))
        return result.stdout

    def lipo(self, *argv):
        return self.call(ARGS.lipo, *argv)

    def create(self, *arches):
        self.lipo("-create", *(self.inputs[arch] for arch in arches),
                  "-output", self.fat)

    def merge(self, incoming, fail=False):
        self.call(ARGS.cmake, f"-DLIPO={ARGS.lipo}", f"-DFAT={self.fat}",
                  f"-DPPC={incoming}", "-DUSE_REPLACE=" + ("ON" if ARGS.mode == "replace" else "OFF"),
                  "-DUSE_REBUILD=" + ("ON" if ARGS.mode == "rebuild" else "OFF"),
                  "-P", ARGS.merge_script,
                  fail=fail)

    def check_slices(self, expected):
        self.assertEqual(set(self.lipo("-archs", self.fat).decode().split()), set(expected))
        for arch, original in expected.items():
            thin = self.root / f"extract-{arch}"
            self.lipo("-thin", arch, self.fat, "-output", thin)
            self.assertEqual(thin.read_bytes(), original.read_bytes(), arch)

    def test_add_then_replace_and_repeat(self):
        self.create("i386", "x86_64", "arm64")
        self.merge(self.inputs["ppc"])
        self.check_slices(self.inputs)
        self.merge(self.new_ppc)
        expected = dict(self.inputs, ppc=self.new_ppc)
        self.check_slices(expected)
        once = self.fat.read_bytes()
        self.merge(self.new_ppc)
        self.check_slices(expected)
        self.assertEqual(self.fat.read_bytes(), once, "repeating the replacement changed bytes")

    def test_add_to_thin_non_ppc(self):
        self.fat.write_bytes(self.inputs["x86_64"].read_bytes())
        self.merge(self.new_ppc)
        self.check_slices({"x86_64": self.inputs["x86_64"], "ppc": self.new_ppc})

    def test_replace_only_ppc(self):
        self.fat.write_bytes(self.inputs["ppc"].read_bytes())
        self.merge(self.new_ppc)
        self.assertEqual(self.fat.read_bytes(), self.new_ppc.read_bytes())

    def test_invalid_replacement_preserves_original(self):
        invalid = self.write("bad-input", b"not Mach-O")
        for arches in (("x86_64",), ("ppc",), ("x86_64", "ppc")):
            with self.subTest(arches=arches):
                if len(arches) == 1:
                    self.fat.write_bytes(self.inputs[arches[0]].read_bytes())
                else:
                    self.create(*arches)
                before = self.fat.read_bytes()
                for incoming in (invalid, self.inputs["arm64"]):
                    self.merge(incoming, fail=True)
                    self.assertEqual(self.fat.read_bytes(), before)

    def test_invalid_original_preserved(self):
        self.fat.write_bytes(b"not Mach-O")
        self.merge(self.new_ppc, fail=True)
        self.assertEqual(self.fat.read_bytes(), b"not Mach-O")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lipo", type=pathlib.Path, required=True)
    parser.add_argument("--cmake", type=pathlib.Path, required=True)
    parser.add_argument("--mode", choices=("replace", "rebuild"), default="replace")
    parser.add_argument("--merge-script", type=pathlib.Path, default=(
        pathlib.Path(__file__).resolve().parents[2] / "cmake/ppc/merge-slice.cmake"))
    ARGS = parser.parse_args()
    # Keep executable symlink names: LLVM tools may select behavior via argv[0].
    ARGS.lipo = ARGS.lipo.absolute()
    ARGS.cmake = ARGS.cmake.absolute()
    ARGS.merge_script = ARGS.merge_script.absolute()
    print(f"PPC lipo candidate: {ARGS.mode}", flush=True)
    unittest.main(argv=[__file__], verbosity=2)
