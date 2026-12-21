#!/usr/bin/env python3
"""Host-only compatibility gates. All Mach-O inputs are generated here."""
import argparse
import pathlib
import struct
import subprocess
import tempfile
import unittest

ARGS = None
UUID = bytes(range(16))
UUID_TEXT = b"00010203-0405-0607-0809-0A0B0C0D0E0F"
UUID2 = bytes(range(16, 32))
UUID2_TEXT = b"10111213-1415-1617-1819-1A1B1C1D1E1F"


def thin_uuid(cpu, uuid=None, endian="<"):
    wide = bool(cpu & 0x1000000)
    commands = struct.pack(endian + "II16s", 0x1B, 24, uuid) if uuid else b""
    header = struct.pack(endian + "7I", 0xFEEDFACF if wide else 0xFEEDFACE,
                         cpu, 3 if cpu in (7, 0x1000007) else 0, 1,
                         bool(uuid), len(commands), 0)
    return header + (b"\0" * 4 if wide else b"") + commands


def universal(slices, wide=False):
    entry = ">IIQQII" if wide else ">IIIII"
    header = struct.pack(">II", 0xCAFEBABF if wide else 0xCAFEBABE, len(slices))
    data = bytearray(4096 * (len(slices) + 1))
    for i, (cpu, image) in enumerate(slices, 1):
        offset = 4096 * i
        subtype = 3 if cpu in (7, 0x1000007) else 0
        values = (cpu, subtype, offset, len(image), 12)
        header += struct.pack(entry, *(values + (0,) if wide else values))
        data[offset:offset + len(image)] = image
    data[:len(header)] = header
    return bytes(data)


class Qualification(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="darling-host-llvm-")
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)

    def file(self, name, data):
        path = self.root / name
        path.write_bytes(data)
        return path

    def call(self, *argv, status=0):
        process = subprocess.run([str(a) for a in argv], cwd=self.root,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
        self.assertEqual(process.returncode, status, (argv, process.stdout, process.stderr))
        return process.stdout

    def inspect(self, tool, path, *flags, expected=b"", status=0, legacy=True):
        result = self.call(ARGS.build / tool, *flags, path, status=status)
        self.assertEqual(result, expected)
        if legacy and ARGS.baseline:
            self.assertEqual(self.call(ARGS.baseline / tool, *flags, path, status=status), result)

    def object(self, arch, section=None, payload='"libtest.so"', segment="__TEXT"):
        out = self.root / f"{arch}-{section or 'plain'}.o"
        if section:
            source = self.file(out.stem + ".s", f".section {segment},{section}\n.asciz {payload}\n".encode())
        else:
            source = self.file(out.stem + ".c", b"int value(void) { return 42; }\n")
        self.call(ARGS.clang, "-target", f"{arch}-apple-macos10.15", "-c", source, "-o", out)
        return out

    def tool(self, name):
        return ARGS.build / ("llvm-thin-ar" if name in ("ar", "ranlib") else "misc") / (
            "lipo" if name == "lipo" else "x86_64-apple-darwin-" + name)

    def test_thin_uuid_and_absence(self):
        for cpu in (7, 0x1000007, 0x100000C):
            with self.subTest(cpu=cpu):
                self.inspect("getuuid", self.file("uuid", thin_uuid(cpu, UUID)), expected=UUID_TEXT)
                self.inspect("getuuid", self.file("absent", thin_uuid(cpu)), status=1)
                self.inspect("elfdep", self.file("no-dep", thin_uuid(cpu)))

    def test_fat_uuid_order(self):
        slices = [(0x1000007, thin_uuid(0x1000007, UUID)),
                  (0x100000C, thin_uuid(0x100000C, UUID2))]
        self.inspect("getuuid", self.file("fat", universal(slices)), expected=UUID_TEXT+b";"+UUID2_TEXT)
        self.inspect("getuuid", self.file("fat64", universal(slices, wide=True)),
                     expected=UUID_TEXT+b";"+UUID2_TEXT, legacy=False)
        slices[0] = (0x1000007, thin_uuid(0x1000007))
        self.inspect("getuuid", self.file("partial", universal(slices)), expected=UUID2_TEXT)

    def test_big_endian_uuid(self):
        self.inspect("getuuid", self.file("ppc", thin_uuid(18, UUID, ">")),
                     expected=UUID_TEXT, legacy=False)

    def test_elfdep_sections(self):
        for arch in ("i386", "x86_64", "arm64"):
            with self.subTest(arch=arch):
                for section, kind in (("__elfname", b"required"), ("__elfoptional", b"optional")):
                    path = self.object(arch, section)
                    self.inspect("elfdep", path, expected=b"libtest.so\n")
                    self.inspect("elfdep", path, "--classify", expected=kind+b" libtest.so\n")
                self.inspect("elfdep", self.object(arch, "__elfname", segment="__DATA"))

    def test_fat_elfdep_first_match(self):
        x86 = self.object("x86_64", "__elfoptional", '"libfirst.so"')
        arm = self.object("arm64", "__elfname", '"libsecond.so"')
        path = self.root / "fat.o"
        self.call(self.tool("lipo"), "-create", x86, arm, "-output", path)
        self.inspect("elfdep", path, "--classify", expected=b"optional libfirst.so\n")
        self.call(self.tool("lipo"), "-create", self.object("x86_64"), arm, "-output", path)
        self.inspect("elfdep", path, "--classify", expected=b"required libsecond.so\n")

    def test_bad_inputs_fail_without_partial_output(self):
        invalid = (b"", b"not a Mach-O", b"\xcf\xfa\xed\xfe",
                   thin_uuid(0x1000007, UUID)[:-1],
                   universal([(0x1000007, thin_uuid(0x1000007, UUID)),
                              (0x100000C, b"bad")]))
        for i, data in enumerate(invalid):
            path = self.file(f"invalid-{i}", data)
            for tool in ("getuuid", "elfdep"):
                self.inspect(tool, path, status=1, legacy=False)
        path = self.object("x86_64", "__elfname")
        data = path.read_bytes().replace(b"libtest.so\0", b"libtest.so!")
        self.inspect("elfdep", self.file("unterminated", data), status=1, legacy=False)

    def test_archives_and_index(self):
        archives = []
        for arch in ("x86_64", "arm64", "i386"):
            obj = self.object(arch)
            archive = self.root / f"{arch}.a"
            self.call(self.tool("ar"), "qc", archive, obj)
            self.call(self.tool("ranlib"), archive)
            self.assertEqual(self.call(self.tool("ar"), "t", archive), obj.name.encode()+b"\n")
            self.assertIn(b"__.SYMDEF", archive.read_bytes()[:128])
            self.assertIn(b"_value", archive.read_bytes()[:256])
            archives.append(archive)
        fat = self.root / "fat.a"
        self.call(self.tool("lipo"), "-create", *archives, "-output", fat)
        self.call(self.tool("lipo"), fat, "-verify_arch", "x86_64", "arm64", "i386")
        for archive in archives:
            thin = self.root / ("thin-" + archive.name)
            self.call(self.tool("lipo"), "-thin", archive.stem, fat, "-output", thin)
            self.assertEqual(thin.read_bytes(), archive.read_bytes())

    def test_retained_fat_archive_path(self):
        # The production archiver must continue to split fat object members.
        path = self.root / "fat.o"
        self.call(self.tool("lipo"), "-create", self.object("x86_64"),
                  self.object("arm64"), "-output", path)
        archive = self.root / "legacy.a"
        self.call(ARGS.build / "ar/x86_64-apple-darwin-ar", "qc", archive, path)
        self.call(ARGS.build / "ar/x86_64-apple-darwin-ranlib", archive)
        self.call(self.tool("lipo"), archive, "-verify_arch", "x86_64", "arm64")
        # Link both slices through the archive index, not force_load.
        for arch in ("x86_64", "arm64"):
            self.call(ARGS.linker, "-dylib", "-arch", arch, "-platform_version",
                      "macos", "10.15", "10.15", "-u", "_value", archive,
                      "-o", self.root / f"{arch}.dylib")

    def test_clang_driver_lipo(self):
        source = self.file("driver.c", b"int value(void) { return 42; }\n")
        output = self.root / "driver.o"
        self.call(ARGS.clang, "-target", "x86_64-apple-macos10.15", "-arch", "x86_64",
                  "-arch", "arm64", "-B", ARGS.build / "misc", "-c", source,
                  "-o", output)
        self.call(self.tool("lipo"), output, "-verify_arch", "x86_64", "arm64")

    def test_install_name_and_link_from_archive(self):
        obj = self.object("x86_64")
        archive = self.root / "source.a"
        self.call(self.tool("ar"), "qc", archive, obj)
        self.call(self.tool("ranlib"), archive)
        lib = self.root / "libtest.dylib"
        self.call(ARGS.linker, "-dylib", "-arch", "x86_64", "-platform_version", "macos", "10.15", "10.15",
                  "-headerpad_max_install_names", "-install_name", "@rpath/libtest.dylib",
                  "-u", "_value", archive, "-o", lib)
        inspect = self.tool("otool")
        self.assertIn(b"@rpath/libtest.dylib", self.call(inspect, "-D", lib))
        before = self.call(ARGS.build / "getuuid", lib)
        editor = self.tool("install_name_tool")
        with editor.open("rb") as stream:
            self.assertEqual(stream.read(4), b"\x7fELF", "expected compiled cctools editor")
        self.call(editor, "-id", "/usr/lib/libtest.dylib", lib)
        self.assertIn(b"/usr/lib/libtest.dylib", self.call(inspect, "-D", lib))
        self.assertEqual(self.call(ARGS.build / "getuuid", lib), before)
        self.call(self.tool("install_name_tool"), "-add_rpath", "/usr/lib", lib)
        self.assertIn(b"path /usr/lib ", self.call(inspect, "-l", lib))

    def split_info_payload(self, lib):
        # Independent test observation of the public 64-bit Mach-O header
        # and linkedit_data_command, not a production parser or binary edit.
        data = lib.read_bytes()
        self.assertEqual(struct.unpack_from("<I", data)[0], 0xFEEDFACF)
        count, size = struct.unpack_from("<II", data, 16)
        end = 32 + size
        self.assertLessEqual(end, len(data))
        offset, payloads = 32, []
        for _ in range(count):
            command, command_size = struct.unpack_from("<II", data, offset)
            self.assertGreaterEqual(command_size, 8)
            self.assertLessEqual(offset + command_size, end)
            if command == 0x1E:  # LC_SEGMENT_SPLIT_INFO
                self.assertEqual(command_size, 16)
                start, length = struct.unpack_from("<II", data, offset + 8)
                self.assertGreater(length, 0)
                self.assertLessEqual(start + length, len(data))
                payloads.append(data[start:start + length])
            offset += command_size
        self.assertEqual(offset, end)
        self.assertEqual(len(payloads), 1, "fixture must contain LC_SEGMENT_SPLIT_INFO")
        return payloads[0]

    def test_install_name_preserves_segment_split_info(self):
        dependency = self.root / "libdependency.dylib"
        common = ("-dylib", "-arch", "x86_64", "-platform_version", "macos", "10.15", "10.15")
        dep_source = self.file("dependency.c", b"int shared_value = 42;\n")
        dep_obj = self.root / "dependency.o"
        self.call(ARGS.clang, "-target", "x86_64-apple-macos10.15", "-c", dep_source, "-o", dep_obj)
        self.call(ARGS.linker, *common, "-install_name", "@rpath/libdependency.dylib",
                  dep_obj, "-o", dependency)
        # Use data relocations, not a lazy function stub that would depend on
        # dyld_stub_binder from libSystem in this freestanding fixture.
        source = self.file("split.c", b"extern int shared_value; int *split_pointer = &shared_value;\n"
                                      b"int local_value = 17; int *local_pointer = &local_value;\n")
        obj = self.root / "split.o"
        self.call(ARGS.clang, "-target", "x86_64-apple-macos10.15", "-c", source, "-o", obj)
        lib = self.root / "libsplit.dylib"
        self.call(ARGS.linker, *common, "-add_split_seg_info", "-headerpad_max_install_names",
                  "-install_name", "@rpath/libsplit.dylib", obj, dependency, "-o", lib)
        before = self.split_info_payload(lib)
        inspect = self.tool("otool")
        self.assertIn(b"@rpath/libdependency.dylib", self.call(inspect, "-L", lib))
        uuid = self.call(ARGS.build / "getuuid", lib)
        self.call(self.tool("install_name_tool"), "-id", "/usr/lib/libsplit.dylib",
                  "-change", "@rpath/libdependency.dylib", "/usr/lib/libdependency.dylib", lib)
        self.assertIn(b"/usr/lib/libsplit.dylib", self.call(inspect, "-D", lib))
        dependencies = self.call(inspect, "-L", lib)
        self.assertIn(b"/usr/lib/libdependency.dylib", dependencies)
        self.assertNotIn(b"@rpath/libdependency.dylib", dependencies)
        self.assertEqual(self.split_info_payload(lib), before)
        self.assertEqual(self.call(ARGS.build / "getuuid", lib), uuid)

    def test_host_command_cache_marker(self):
        module = pathlib.Path(__file__).resolve().parents[2] / "cmake/darling_host_llvm.cmake"
        script = self.file("marker.cmake", (
            f'include("{module}")\n'
            'darling_host_commands_marker("${directory}" "${operation}")\n'
        ).encode())

        def marker(operation, enabled, status=0):
            self.call("cmake", f"-Ddirectory={self.root}", f"-Doperation={operation}",
                      f"-DDARLING_LLVM_HOST_COMMANDS={enabled}", "-P", script, status=status)

        marker("verify", "ON", status=1)
        self.file("llvm-host-commands", b"LLVM\n")  # obsolete all-LLVM adapter cache
        marker("verify", "ON", status=1)
        marker("write", "ON")
        marker("verify", "ON")
        self.assertEqual((self.root / "llvm-host-commands").read_bytes(),
                         b"LLVM lipo/otool; cctools install-name-tool\n")
        marker("verify", "OFF", status=1)
        marker("write", "OFF")
        marker("verify", "OFF")
        marker("verify", "ON", status=1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=pathlib.Path, required=True)
    parser.add_argument("--clang", type=pathlib.Path, required=True)
    parser.add_argument("--linker", type=pathlib.Path, required=True)
    parser.add_argument("--baseline", type=pathlib.Path)
    ARGS = parser.parse_args()
    ARGS.build = ARGS.build.resolve()
    if ARGS.baseline:
        ARGS.baseline = ARGS.baseline.resolve()
    unittest.main(argv=[__file__], verbosity=2)
