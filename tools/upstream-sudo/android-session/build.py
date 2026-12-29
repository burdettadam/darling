# SPDX-License-Identifier: GPL-3.0-or-later
"""Assemble the local unsigned trial APK from darling_android_native output."""
import argparse
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import zipfile


def check_program(path):
    with path.open("rb") as file:
        header = file.read(64)
        if (len(header) != 64 or header[:6] != b"\x7fELF\x02\x01"
                or struct.unpack_from("<HH", header, 16) != (3, 183)
                or not int.from_bytes(header[24:32], "little")):
            raise ValueError(f"Expected an ARM64 PIE executable at {path}")
        file.seek(struct.unpack_from("<Q", header, 32)[0])
        layout = struct.Struct("<IIQQQQQQ")
        stride, count = struct.unpack_from("<HH", header, 54)
        if stride != layout.size:
            raise ValueError(f"Unexpected program header size in {path}")
        loaded = False
        for _ in range(count):
            kind, _, offset, address, _, _, _, alignment = layout.unpack(file.read(stride))
            if kind == 1:  # PT_LOAD
                if alignment < 16384 or (offset - address) % 16384:
                    raise ValueError(f"Expected 16 KiB load alignment in {path}")
                loaded = True
        if not loaded:
            raise ValueError(f"No loadable segments in {path}")


def build(sdk, native, output):
    tools = sdk / "build-tools/36.0.0"
    android = sdk / "platforms/android-35/android.jar"
    source = Path(__file__).resolve().parent
    abi = "arm64-v8a"
    programs = ["libdarling.so", "libdarlingserver.so", "libmldr.so"]
    for name in programs:
        check_program(native / abi / name)

    with tempfile.TemporaryDirectory(dir=output.parent) as directory:
        work = Path(directory)
        classes = work / "classes"
        classes.mkdir()
        run = subprocess.check_call
        run(["javac", "-source", "8", "-target", "8", "-bootclasspath",
             os.pathsep.join(map(str, (android, tools / "core-lambda-stubs.jar"))),
             "-d", classes, *sorted(source.glob("*.java"))])
        run(["java", "-cp", tools / "lib/d8.jar", "com.android.tools.r8.D8",
             "--lib", android, "--min-api", "35", "--output", work,
             *sorted(classes.rglob("*.class"))])
        raw = work / "trial.apk"
        run([tools / "aapt2", "link", "-I", android, "--manifest",
             source / "AndroidManifest.xml", "-o", raw])
        with zipfile.ZipFile(raw, "a", compression=zipfile.ZIP_DEFLATED) as apk:
            apk.write(work / "classes.dex", "classes.dex")
            for name in programs:
                apk.write(native / abi / name, f"lib/{abi}/{name}")
        run([tools / "zipalign", "-P", "16", "4", raw, output])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sdk", type=Path)
    parser.add_argument("jniLibs", type=Path)
    parser.add_argument("apk", type=Path)
    args = parser.parse_args()
    build(args.sdk, args.jniLibs, args.apk)
