#!/usr/bin/env python3
"""Qualification of LLVM libtool's indexed universal Darwin archives.

Input objects are compiled locally from small original C/assembly fixtures.
Use LLVM's libtool, lipo, and ar for all production-format handling and the
retained Darling ld64 to prove the result is usable through its symbol index.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile
import unittest


ARGS = None
ARCHS = ("x86_64", "arm64")


class ArchiveQualification(unittest.TestCase):
    def setUp(self):
        with_directory = tempfile.TemporaryDirectory(prefix="darling-llvm-archive-")
        self.addCleanup(with_directory.cleanup)
        self.root = Path(with_directory.name)
        self.lipo = ARGS.build / "misc/lipo"
        self.ar = ARGS.build / "llvm-thin-ar/x86_64-apple-darwin-ar"
        self.legacy_ar = ARGS.build / "ar/x86_64-apple-darwin-ar"
        self.legacy_ranlib = ARGS.build / "ar/x86_64-apple-darwin-ranlib"

    def call(self, *argv, success=True):
        result = subprocess.run([str(arg) for arg in argv], cwd=self.root,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=90)
        self.assertGreaterEqual(result.returncode, 0, (argv, result.stdout, result.stderr))
        self.assertEqual(result.returncode == 0, success, (argv, result.stdout, result.stderr))
        return result.stdout

    def source(self, path, content):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return path

    def object(self, arch, name, symbol):
        source = self.source(self.root / arch / (name + ".c"),
                             f"int {symbol}(void) {{ return 42; }}\n")
        obj = source.with_suffix(".o")
        version = "10.13" if arch == "i386" else "10.15"
        self.call(ARGS.clang, "-target", f"{arch}-apple-macos{version}", "-c", source, "-o", obj)
        return obj

    def fat_object(self, directory, member, symbol):
        objects = [self.object(arch, f"{directory}-{member}", symbol) for arch in ARCHS]
        path = self.root / directory / (member + ".o")
        path.parent.mkdir(exist_ok=True)
        self.call(self.lipo, "-create", *objects, "-output", path)
        return path

    def slice_members(self, archive, arch, *, thin=False):
        slice_path = archive if thin else self.root / f"{archive.stem}-{arch}.a"
        if not thin:
            self.call(self.lipo, "-thin", arch, archive, "-output", slice_path)
        members = self.call(self.ar, "t", slice_path).decode().splitlines()
        self.assertIn(b"__.SYMDEF", slice_path.read_bytes()[:128])
        return members

    def link_symbols(self, archive, arch, symbols, *, success=True, label=""):
        version = "10.13" if arch == "i386" else "10.15"
        flags = [piece for symbol in symbols for piece in ("-u", "_" + symbol)]
        self.call(ARGS.linker, "-dylib", "-arch", arch, "-platform_version",
                  "macos", version, version, "-undefined", "error", *flags, archive,
                  "-o", self.root / f"{archive.stem}-{arch}{label}.dylib", success=success)

    def inspect_slice(self, archive, arch, expected, symbols, *, thin=False):
        self.assertEqual(self.slice_members(archive, arch, thin=thin), expected)
        # Force undefined references through the archive index; do not use
        # llvm-lipo -archs on standalone thin archives (LLVM 21 crashes).
        self.link_symbols(archive, arch, symbols)
        if thin:
            other = "arm64" if arch != "arm64" else "x86_64"
            self.link_symbols(archive, other, symbols, success=False, label="-wrong-arch")

    def legacy_archive(self, name, files):
        archive = self.root / name
        self.call(self.legacy_ar, "qc", archive, *files)
        self.call(self.legacy_ranlib, archive)
        return archive

    def test_fat_and_thin_members_are_partitioned_and_indexed(self):
        first = self.fat_object("first", "shared", "first_symbol")
        second = self.fat_object("second", "shared", "second_symbol")
        thin = {arch: self.object(arch, f"only-{arch}", f"only_{arch}") for arch in ARCHS}
        # The retained ar can contain duplicate member basenames from different
        # directories. Preserve both and their order in each archive slice.
        files = [first, thin[ARCHS[0]], second, thin[ARCHS[1]]]
        filelist = self.source(self.root / "object list.txt", "\n".join(map(str, files)) + "\n")
        archive = self.root / "universal.a"
        # This is an extension of the complete-universal input domain. A
        # retained ranlib may reject distinct thin member architectures in
        # one archive (host run #9 did), rather than partitioning them. Do
        # not treat that rejection as a passing legacy compatibility test.
        # Require the exact ordered membership from the explicit inputs and
        # compare to retained output only if the retained tool supports them.
        retained = self.root / "retained-mixed.a"
        self.call(self.legacy_ar, "qc", retained, *files)
        baseline = subprocess.run([str(self.legacy_ranlib), str(retained)], cwd=self.root,
                                  capture_output=True, timeout=90)
        self.assertGreaterEqual(baseline.returncode, 0, baseline.stderr)
        if baseline.returncode:
            self.assertRegex(baseline.stderr, rb"cputype .*does not match previous archive members")
            print("Retained ranlib rejects mixed thin architectures; testing candidate extension only")
        self.call(ARGS.libtool, "-static", "-D", "-filelist", filelist, "-o", archive)
        self.call(self.lipo, archive, "-verify_arch", *ARCHS)
        for arch in ARCHS:
            with self.subTest(arch=arch):
                reference_order = [p.name for p in files if p in (first, second, thin[arch])]
                if baseline.returncode == 0:
                    self.assertEqual(self.slice_members(retained, arch), reference_order)
                self.inspect_slice(archive, arch, reference_order,
                                   ["first_symbol", "second_symbol", f"only_{arch}"])
                # An architecture-local build must not resolve the other slice's
                # architecture-specific symbol.
                other = next(a for a in ARCHS if a != arch)
                self.call(ARGS.linker, "-dylib", "-arch", arch, "-platform_version",
                          "macos", "10.15", "10.15", "-undefined", "error",
                          "-u", f"_only_{other}", archive,
                          "-o", self.root / f"missing-{arch}.dylib", success=False)
        # Make determinism observable rather than assuming -D is honored.
        repeat = self.root / "repeat.a"
        self.call(ARGS.libtool, "-static", "-D", "-filelist", filelist, "-o", repeat)
        self.assertEqual(archive.read_bytes(), repeat.read_bytes())

    def test_complete_universal_input_matches_retained_archiver(self):
        # The constrained CMake route supplies one complete universal object
        # per target member. Qualify it independently if mixed inputs diverge.
        files = [self.fat_object("first", "first", "first_symbol"),
                 self.fat_object("second", "second", "second_symbol")]
        retained = self.legacy_archive("retained-universal.a", files)
        archive = self.root / "complete.a"
        self.call(ARGS.libtool, "-static", "-D", "-o", archive, *files)
        self.call(self.lipo, archive, "-verify_arch", *ARCHS)
        for arch in ARCHS:
            reference_order = self.slice_members(retained, arch)
            self.assertEqual(reference_order, ["first.o", "second.o"])
            self.inspect_slice(archive, arch, reference_order, ["first_symbol", "second_symbol"])

    def test_explicit_architecture_and_nested_archives(self):
        obj = self.fat_object("mixed", "member", "from_mixed")
        sliced = []
        for arch in ARCHS:
            thin_archive = self.root / f"only-{arch}.a"
            self.call(ARGS.libtool, "-static", "-arch_only", arch, "-o", thin_archive, obj)
            self.inspect_slice(thin_archive, arch, ["member.o"], ["from_mixed"], thin=True)
            sliced.append(thin_archive)
        universal = self.root / "recombined.a"
        self.call(ARGS.libtool, "-static", "-o", universal, *sliced)
        for arch in ARCHS:
            self.inspect_slice(universal, arch, ["member.o"], ["from_mixed"])

    def test_i386_thin_and_invalid_input(self):
        obj = self.object("i386", "value", "value_symbol")
        archive = self.root / "i386.a"
        self.call(ARGS.libtool, "-static", "-o", archive, obj)
        self.inspect_slice(archive, "i386", ["value.o"], ["value_symbol"], thin=True)
        invalid = self.source(self.root / "invalid.o", "not an object\n")
        result = self.root / "invalid.a"
        self.call(ARGS.libtool, "-static", "-o", result, obj, invalid, success=False)
        self.assertFalse(result.exists())

    def test_opt_in_cmake_archive_rule(self):
        # The real build-driver model uses Clang's fat -arch compile, then a
        # complete static-library rule. Use a small isolated CMake directory;
        # the Darling production and external target rules remain unchanged.
        module = Path(__file__).resolve().parents[2] / "cmake/darling_llvm_static_archives.cmake"
        self.source(self.root / "src/library.c", "int cmake_value(void) { return 42; }\n")
        self.source(self.root / "src/library.cpp", 'extern "C" int cmake_cpp(void) { return 17; }\n')
        self.source(self.root / "src/assembly.S", ".text\n.p2align 2\n.globl _cmake_asm\n_cmake_asm:\nret\n")
        cmake_source = self.source(self.root / "src/CMakeLists.txt", f'''cmake_minimum_required(VERSION 3.16)
project(archive_qualification C CXX ASM)
include("{module}")
darling_use_llvm_libtool_archives("{ARGS.libtool}")
foreach(lang C CXX ASM)
  string(APPEND CMAKE_${{lang}}_FLAGS " -target x86_64-apple-macos10.15 -arch x86_64 -arch arm64 -B{ARGS.build / 'misc'}")
endforeach()
add_library(mixed STATIC library.c library.cpp assembly.S)
''')
        build = self.root / "cmake-build"
        self.call("cmake", "-S", self.root / "src", "-B", build,
                  "-DCMAKE_C_COMPILER=" + str(ARGS.clang),
                  "-DCMAKE_CXX_COMPILER=" + str(ARGS.clangxx),
                  "-DCMAKE_ASM_COMPILER=" + str(ARGS.clang))
        self.call("cmake", "--build", build, "-j2")
        archive = build / "libmixed.a"
        self.call(self.lipo, archive, "-verify_arch", *ARCHS)
        for arch in ARCHS:
            self.inspect_slice(archive, arch, ["library.c.o", "library.cpp.o", "assembly.S.o"],
                               ["cmake_value", "cmake_cpp", "cmake_asm"])
        # Removing an object from a target must recreate, not append to, the
        # archive. Qualify the incremental build path as well as a clean build.
        cmake_source.write_text(cmake_source.read_text().replace(" library.cpp assembly.S)", " library.cpp)"))
        self.call("cmake", "--build", build, "-j2")
        for arch in ARCHS:
            self.inspect_slice(archive, arch, ["library.c.o", "library.cpp.o"],
                               ["cmake_value", "cmake_cpp"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--clang", type=Path, required=True)
    parser.add_argument("--clangxx", type=Path, required=True)
    parser.add_argument("--libtool", type=Path, required=True)
    parser.add_argument("--linker", type=Path, required=True)
    ARGS = parser.parse_args()
    for name in ("build", "clang", "clangxx", "libtool", "linker"):
        setattr(ARGS, name, getattr(ARGS, name).absolute())
    unittest.main(argv=[__file__], verbosity=2)
