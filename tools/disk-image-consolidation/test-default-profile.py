#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the actual CMake option in fresh, isolated configure trees."""
from pathlib import Path
import subprocess
import tempfile
import unittest

MODULES = Path(__file__).resolve().parents[2] / "cmake"
BASE = dict(CMAKE_SYSTEM_NAME="Linux", CMAKE_HOST_SYSTEM_NAME="Linux",
            CMAKE_SYSTEM_PROCESSOR="x86_64", CMAKE_HOST_SYSTEM_PROCESSOR="x86_64",
            DARLING_ARCHS="x86_64", COMPONENT_cli="ON", DARLING_BUILD_MACHO="ON")


class DefaultProfile(unittest.TestCase):
    def configure(self, expected, **overrides):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            values = BASE | overrides
            (root / "CMakeLists.txt").write_text(
                'cmake_minimum_required(VERSION 3.16)\nproject(profile NONE)\n'
                + ''.join(f'set({key} "{value}" CACHE BOOL "override")\n' if key == "WITH_GUEST_BLKID_SNAPSHOT" else f'set({key} "{value}")\n' for key, value in values.items())
                + f'list(APPEND CMAKE_MODULE_PATH "{MODULES}")\n'
                + 'include(darling_disk_image_snapshot)\n'
            )
            result = subprocess.run(
                ["cmake", "-S", str(root), "-B", str(root / "build")],
                capture_output=True, text=True,
            )
            if expected == "reject":
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("requires a matched", result.stderr)
            else:
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                cache = (root / "build" / "CMakeCache.txt").read_text()
                self.assertIn(f"WITH_GUEST_BLKID_SNAPSHOT:BOOL={expected}\n", cache)

    def test_default(self):
        self.configure("ON")
        self.configure("ON", CMAKE_SYSTEM_PROCESSOR="AMD64")

    def test_opt_out(self):
        self.configure("OFF", WITH_GUEST_BLKID_SNAPSHOT="OFF")

    def test_unsupported_profiles(self):
        for change in (
            dict(DARLING_ARCHS="i386;x86_64"), dict(DARLING_ARCHS="arm64"),
            dict(CMAKE_SYSTEM_PROCESSOR="arm64"), dict(CMAKE_HOST_PROCESSOR="arm64",
                 CMAKE_HOST_SYSTEM_PROCESSOR="arm64"),
            dict(CMAKE_HOST_SYSTEM_NAME="Darwin"), dict(CMAKE_SYSTEM_NAME="Darwin"),
            dict(COMPONENT_cli="OFF"), dict(DARLING_BUILD_MACHO="OFF"),
            dict(DARLING_CROSS_BUILD="ON"), dict(DEBIAN_PACKAGING="ON"),
            dict(DARLING_PREBUILT_UNITS="foo;darling-dmg"),
            dict(DARLING_SKIP_UNITS="darling-dmg"),
        ):
            with self.subTest(change=change):
                self.configure("OFF", **change)
                self.configure("reject", **change, WITH_GUEST_BLKID_SNAPSHOT="ON")


if __name__ == "__main__":
    unittest.main()
