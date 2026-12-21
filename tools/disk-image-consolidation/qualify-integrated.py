#!/usr/bin/env python3
"""Qualify the actual darling-dmg raw constructors with the native adapter."""
import argparse
import os
from pathlib import Path
import runpy
import shlex
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
f = runpy.run_path(str(HERE / "qualify-partitions.py"))
gpt, apm, check = f["gpt"], f["apm"], f["check"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dmg-source", type=Path, required=True)
    p.add_argument("--cflags")
    p.add_argument("--libs")
    args = p.parse_args()
    src = args.dmg_source.resolve() / "src"

    def flags(value, kind):
        return shlex.split(value if value is not None else subprocess.check_output(
            ["pkg-config", kind, "blkid"], text=True))

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        binary = work / "integrated"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-O2",
                        "-D_FILE_OFFSET_BITS=64", "-DDARLING_DMG_NATIVE_BLKID",
                        "-I", src, *flags(args.cflags, "--cflags"),
                        HERE / "test-integrated-partitions.cpp",
                        *[src / (name + ".cpp") for name in
                          ("NativePartitionMap", "native-partitions", "GPTDisk",
                           "AppleDisk", "FileReader", "Reader", "SubReader")],
                        "-o", binary, *flags(args.libs, "--libs")], check=True)

        def read(path, expected=None, reject=False):
            result = subprocess.run([binary, path], capture_output=True, text=True)
            if reject:
                check(result.returncode == 1, f"expected rejection: {result}")
            else:
                check(result.returncode == 0, f"constructor failed: {result}")
                rows = []
                for line in result.stdout.splitlines():
                    offset, size, typ, name = line.split("\t")
                    rows.append((int(offset), int(size), bytes.fromhex(typ).decode(),
                                 bytes.fromhex(name).decode()))
                check(rows == expected, f"unexpected partitions: {rows}")
            print(f"PASS integrated {path.name}")

        entries = [(0, 64, 256, f["HFS"], "Café"), (4, 512, 512, f["APFS"], "Data")]
        for label, options in [("gpt", {}), ("relocated", {"primary_table": 4}),
                               ("backup", {"corrupt": True, "primary_only": True}),
                               ("4k", {"sector_size": 4096})]:
            path = work / label
            gpt(path, entries, **options)
            sector = options.get("sector_size", 512)
            read(path, [(64*sector, 256*sector, "Apple_HFS", "Café"),
                        (512*sector, 512*sector, "Apple_APFS", "Data")])
        path = work / "invalid"
        gpt(path, entries, corrupt=True)
        read(path, reject=True)
        path = work / "out-of-range"
        gpt(path, [(0, 64, 4096, f["HFS"], "Invalid")])
        read(path, [])
        for block in (512, 2048):
            path = work / f"apm-{block}"
            apm(path, block_size=block)
            read(path, [(block, 63*block, "Apple_partition_map", "Apple"),
                        (64*block, 1024*block, "Apple_HFS", "Classic"),
                        (1088*block, (4096-1088)*block, "Apple_Free", "Free")])


if __name__ == "__main__":
    main()
