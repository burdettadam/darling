import lzma
import pathlib
import struct
import sys

root = pathlib.Path(sys.argv[1])
def framed(chunks):
    return b"pbzx" + struct.pack(">Q", 1 << 24) + b"".join(
        struct.pack(">QQ", size, len(data)) + data for size, data in chunks)

for fmt in ("odc", "newc"):
    for name in (fmt, fmt + ".link-last"):
        raw = (root / name).read_bytes()
        n = len(raw) // 2
        # Split through an archive header/body boundary; use both chunk types.
        first, second = raw[:n], raw[n:]
        packed = framed([(len(first), first), (len(second), lzma.compress(second))])
        (root / (name + ".pbzx")).write_bytes(packed)
        # Corruption after the CPIO end marker must fail before entry exposure.
        (root / (name + ".bad.pbzx")).write_bytes(
            packed + struct.pack(">QQ", 512, 100) + b"truncated")
