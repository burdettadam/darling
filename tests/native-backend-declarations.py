#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check native ELF adapter install rules and exact component declarations.

The actual target/install CMake is used. Tiny native C++ inputs and an inert
pkg-config stand-in isolate packaging policy from backend functionality.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CMAKE = os.environ.get("CMAKE", "cmake")
ADAPTERS = {
    "src/startup/mldr/host-accelerate": "libdarling-accelerate.so",
    "src/disk-image-probe": "libdarling-dmg-probe.so",
}


def cmake(*args):
    env = dict(os.environ)
    env.pop("DESTDIR", None)
    completed = subprocess.run([CMAKE, *map(str, args)], stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, env=env, timeout=45)
    if completed.returncode:
        raise AssertionError(completed.stdout)


class NativeBackendDeclarations(unittest.TestCase):
    def exercise(self, active, catalogs=True):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            src, build, install = work / "src", work / "build", work / "install"
            src.mkdir()
            modules = src / "modules"
            modules.mkdir()
            # The production disk-image probe calls find_package(PkgConfig).
            # Only its external dependency graph is replaced in this fixture.
            (modules / "FindPkgConfig.cmake").write_text(
                "function(pkg_check_modules prefix)\n"
                "add_library(PkgConfig::DMG_BLKID INTERFACE IMPORTED)\n"
                'set(root "${CMAKE_SOURCE_DIR}/host/include")\n'
                'set(${prefix}_INCLUDEDIR "${root}" PARENT_SCOPE)\n'
                'target_include_directories(PkgConfig::DMG_BLKID INTERFACE "${root}/blkid")\n'
                "endfunction()\nset(PkgConfig_FOUND TRUE)\n")
            # CMakeLists are copied unchanged; the target's native fixture
            # sources are only inert stand-ins, not backend qualification.
            for path in active:
                directory = src / path
                directory.mkdir(parents=True)
                shutil.copyfile(ROOT / path / "CMakeLists.txt", directory / "CMakeLists.txt")
                if path.endswith("host-accelerate"):
                    (directory / "backend.cpp").write_text("int accelerate_fixture() { return 7; }\n")
                else:
                    external = src / "src/external/darling-dmg/src"
                    external.mkdir(parents=True)
                    (external / "PartitionSnapshot.cpp").write_text("int snapshot_fixture() { return 7; }\n")
                    headers = src / "host/include/blkid"
                    headers.mkdir(parents=True)
                    (headers / "blkid.h").write_text("#define BLKID_FIXTURE 8\n")
                    (external / "native-partitions.cpp").write_text(
                        "#include <blkid/blkid.h>\nint partition_fixture() { return BLKID_FIXTURE; }\n")
                    (external / "PartitionSnapshot.map").write_text("{ global: *; };\n")
            body = [
                "cmake_minimum_required(VERSION 3.14)",
                "project(native_adapter_install CXX)",
                "set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME core)",
                'list(PREPEND CMAKE_MODULE_PATH "${CMAKE_CURRENT_SOURCE_DIR}/modules")',
            ]
            if catalogs:
                body.append(f'include("{ROOT}/cmake/darling_guest_metadata.cmake")')
            body += [f"add_subdirectory({path})" for path in active]
            if catalogs:
                # Use the production parent rule instead of supplying a missing ancestor here.
                rules = (ROOT / "CMakeLists.txt").read_text()
                start = rules.index("if(TARGET darling-accelerate-elf OR TARGET darling-dmg-probe-elf)",
                                    rules.index("add_subdirectory(src)"))
                end = rules.index("endif()", start) + len("endif()")
                body += [rules[start:end], "darling_install_guest_metadata_declarations()"]
                if active:
                    body.append("darling_install_guest_metadata_payloads()")
            (src / "CMakeLists.txt").write_text("\n".join(body) + "\n")
            cmake("-S", src, "-B", build, "-DCMAKE_BUILD_TYPE=Release",
                  "-DCMAKE_INSTALL_PREFIX=" + str(install))
            cmake("--build", build, "--parallel", "2")
            cmake("--install", build)
            names = {ADAPTERS[path] for path in active}
            tree = install / "libexec/darling/lib"
            if not names:
                self.assertFalse(tree.exists())
                self.assertFalse((install / "share/darling/guest-metadata/core.json").exists())
                return
            self.assertEqual({p.name for p in tree.iterdir()}, names)
            for name in names:
                self.assertEqual(stat.S_IMODE((tree / name).stat().st_mode), 0o644)
                self.assertEqual((tree / name).read_bytes()[:4], b"\x7fELF")
            metadata = install / "share/darling/guest-metadata"
            if catalogs:
                self.assertEqual(json.loads((metadata / "core.json").read_bytes())["entries"],
                                 [dict(path="lib", type="directory", uid=0, gid=0, mode="0755")])
                entries = json.loads((metadata / "core_native.json").read_bytes())["entries"]
                self.assertEqual(sorted(entries, key=lambda entry: entry["path"]),
                                 [dict(path="lib/" + name, type="file", uid=0, gid=0, mode="0644")
                                  for name in sorted(names)])
                receipt = json.loads((metadata / "payloads.manifest").read_bytes())
                files = {entry["path"]: entry for entry in receipt["files"]}
                self.assertEqual(set(files), {"lib/" + name for name in names})
                for name in names:
                    blob = (tree / name).read_bytes()
                    self.assertEqual(files["lib/" + name]["sha256"], hashlib.sha256(blob).hexdigest())
                # Component filtering must not install the adapters into core.
                core = work / "core-only"
                cmake("--install", build, "--prefix", core, "--component", "core")
                self.assertEqual(list((core / "libexec/darling/lib").iterdir()), [])
            else:
                self.assertFalse(metadata.exists())

    def test_both_selected(self):
        self.exercise(list(ADAPTERS))

    def test_neither_selected(self):
        self.exercise([])

    def test_each_selected_independently(self):
        for path in ADAPTERS:
            with self.subTest(path=path):
                self.exercise([path])

    def test_standalone_without_catalogs(self):
        self.exercise(list(ADAPTERS), catalogs=False)


if __name__ == "__main__":
    unittest.main()
