#!/usr/bin/env python3
"""Build and exercise the C++ libblkid candidate, without root or mounts."""
import argparse
import os
from pathlib import Path
import runpy
import shlex
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
fixtures = runpy.run_path(str(HERE / "qualify-partitions.py"))
gpt, apm = fixtures["gpt"], fixtures["apm"]
HFS, APFS = fixtures["HFS"], fixtures["APFS"]
check = fixtures["check"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dmg-source", type=Path, required=True,
                        help="directory of the pinned darling-dmg source with the candidate patch applied")
    parser.add_argument("--cflags", default=None)
    parser.add_argument("--libs", default=None)
    args = parser.parse_args()
    src = args.dmg_source.resolve() / "src"
    def flags(value, kind):
        if value is not None:
            return shlex.split(value)
        return shlex.split(subprocess.check_output(
            ["pkg-config", kind, "blkid"], text=True))
    with tempfile.TemporaryDirectory(prefix="native-partition-test-") as temp:
        work = Path(temp)
        binary = work / "probe"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-Wall",
                        "-Wextra", "-Werror", *flags(args.cflags, "--cflags"),
                        "-I", src, src / "native-partitions.cpp", HERE / "test-native-partitions.cpp",
                        "-o", binary, *flags(args.libs, "--libs")], check=True)

        def read(path, *, offset=0, length=None, sector=512, unlink=False, reject=False):
            command = [binary, path, str(offset),
                       str(path.stat().st_size - offset if length is None else length),
                       str(sector), "unlink" if unlink else "keep"]
            result = subprocess.run(command, capture_output=True, text=True)
            if reject:
                check(result.returncode == 1, f"expected rejection: {result.stdout}")
                return
            check(result.returncode == 0, f"probe failed: {result.stderr}")
            scheme, *lines = result.stdout.splitlines()
            rows = []
            for line in lines:
                number, begin, size, typ, name = line.split("\t")
                rows.append((int(number), int(begin), int(size),
                             bytes.fromhex(typ).decode(), bytes.fromhex(name).decode()))
            return scheme, rows

        entries = [(0, 64, 256, HFS, "Café"), (4, 512, 512, APFS, "Data")]
        def expected(sector):
            return ("gpt", [(slot+1, at*sector, count*sector, kind, label)
                            for slot, at, count, kind, label in entries])
        for name, options in [
            ("gpt", {}), ("relocated", {"primary_table": 4}),
            ("backup", {"corrupt": True, "primary_only": True}),
            ("4k", {"sector_size": 4096}),
        ]:
            path = work / name
            gpt(path, entries, **options)
            sector = options.get("sector_size", 512)
            check(read(path, sector=sector) == expected(sector), f"{name} mismatch")
            print(f"PASS {name}")
        path = work / "embedded"
        payload = (work / "gpt").read_bytes()
        path.write_bytes(bytes(4096) + payload + bytes(4096))
        check(read(path, offset=4096, length=len(payload), unlink=True) == expected(512),
              "bounded descriptor mismatch")
        check(not path.exists(), "test did not unlink the image")
        print("PASS bounded, unlinked image and unchanged caller file position")

        path = work / "bad-gpt"
        gpt(path, entries, corrupt=True)
        check(read(path) == ("none", []), "invalid GPT accepted")
        print("PASS invalid GPT")
        for block in (512, 2048):
            path = work / f"apm-{block}"
            apm(path, block_size=block)
            scheme, rows = read(path)
            check(scheme == "mac" and rows == [
                (1, block, 63*block, "Apple_partition_map", "Apple"),
                (2, 64*block, 1024*block, "Apple_HFS", "Classic"),
                (3, 1088*block, (4096-1088)*block, "Apple_Free", "Free")],
                f"APM mismatch: {rows}")
            print(f"PASS APM {block}-byte blocks")
        path = work / "out-of-range"
        gpt(path, [(0, 64, 4096, HFS, "Invalid")])
        check(read(path) == ("gpt", []), "out-of-range extent exposed")
        print("PASS out-of-range GPT extent not exposed (libblkid omits it)")
        path = work / "empty"
        path.write_bytes(bytes(512))
        check(read(path) == ("none", []), "empty image unexpectedly recognized")
        print("PASS empty")
        for size, offset, sector in [(0, 0, 512), (1024, 0, 512),
                                      (512, 1, 512), (512, 0, 2048),
                                      (512, 512, 512), (2**64-1, 0, 512)]:
            read(path, length=size, offset=offset, sector=sector, reject=True)
        print("PASS six invalid geometry cases")
        print("Native candidate qualification passed.")


if __name__ == "__main__":
    main()
