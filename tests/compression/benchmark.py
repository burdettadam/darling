#!/usr/bin/env python3
"""Compare the old Darling block codec with the pinned LZ4 backend on this host."""
import argparse
import ctypes
from pathlib import Path
import random
import statistics
import subprocess
import tempfile
import time
import os

ROOT = Path(__file__).resolve().parents[2]
SIZE = 4 * 1024 * 1024

def build(tmp, baseline):
    old = tmp / "old"
    old.mkdir()
    for name in ("lz4.c", "lz4.h"):
        (old / name).write_bytes(subprocess.check_output(
            ["git", "show", f"{baseline}:src/libcompression/src/{name}"], cwd=ROOT))
    src = ROOT / "src/libcompression/src"
    lz4 = ROOT / "src/external/lz4/lib"
    for name, sources, includes in (
        ("before", [old / "lz4.c"], []),
        ("after", [src / "bv4.c", lz4 / "lz4.c"], ["-I", str(lz4)]),
    ):
        path = tmp / f"{name}.so"
        subprocess.run([os.environ.get("CC", "cc"), "-O2", "-shared", "-fPIC",
                        *includes, *map(str, sources), "-o", str(path)], check=True)
        lib = ctypes.CDLL(str(path))
        for fn in (lib.bv4_encode, lib.bv4_decode):
            fn.argtypes = [ctypes.c_void_p, ctypes.c_size_t,
                           ctypes.c_void_p, ctypes.c_size_t]
            fn.restype = ctypes.c_size_t
        yield lib

def measure(op, iterations):
    rates = []
    for _ in range(5):
        start = time.perf_counter()
        for _ in range(iterations):
            op()
        rates.append(iterations * SIZE / (time.perf_counter() - start) / 1024**2)
    return statistics.median(rates)

def run(lib, data, iterations):
    raw = ctypes.create_string_buffer(data)
    packed = ctypes.create_string_buffer(SIZE + SIZE // 65536 * 16 + 4)
    decoded = ctypes.create_string_buffer(SIZE)
    encode = lambda: lib.bv4_encode(packed, len(packed), raw, SIZE)
    n = encode()
    assert n
    decode = lambda: lib.bv4_decode(decoded, SIZE, packed, n)
    assert decode() == SIZE and decoded.raw == data
    return n, measure(encode, iterations), measure(decode, iterations)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", help="Git ref with the pre-migration custom lz4.c")
    parser.add_argument("--iterations", type=int, default=15)
    args = parser.parse_args()
    if args.iterations < 1:
        parser.error("--iterations must be positive")
    rng = random.Random(20261220)
    data = {
        "repetitive": b"0123456789abcdef" * (SIZE // 16),
        "mixed": b"".join(rng.randbytes(8192) + bytes([i % 256]) * 8192
                          for i in range(SIZE // 16384)),
        "random": rng.randbytes(SIZE),
    }
    with tempfile.TemporaryDirectory() as directory:
        before, after = build(Path(directory), args.baseline)
        print("corpus,backend,compressed_bytes,encode_MiB_s,decode_MiB_s")
        for name, corpus in data.items():
            for backend, lib in (("before", before), ("after", after)):
                n, enc, dec = run(lib, corpus, args.iterations)
                print(f"{name},{backend},{n},{enc:.1f},{dec:.1f}")

if __name__ == "__main__":
    main()
