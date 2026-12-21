"""Independent PBZX qualification fixtures based on public framing and Darling's XIP fixture.

No PBZX decoder is implemented here. Python's stdlib XZ writer generates
compressed chunks and the manifest records the original uncompressed bytes.
"""
import io
import lzma
import pathlib
import struct
import sys
import tarfile

root = pathlib.Path(sys.argv[1])
root.mkdir(parents=True, exist_ok=True)

def framed(chunks, block_size=1 << 24, magic=b"pbzx"):
    return magic + struct.pack(">Q", block_size) + b"".join(
        struct.pack(">QQ", declared, len(stored)) + stored
        for declared, stored in chunks
    )

a, b = b"A" * 4096, b"B" * 4096
xa, xb = lzma.compress(a), lzma.compress(b)
# Explicit raw and compressed chunks in both orders; stored chunks have
# matching compressed and decompressed sizes.
cases = {
    "raw": (framed([(len(a), a)]), a),
    "xz": (framed([(len(a), xa)]), a),
    "xz-xz": (framed([(len(a), xa), (len(b), xb)]), a+b),
    "raw-xz": (framed([(len(a), a), (len(b), xb)]), a+b),
    "xz-raw": (framed([(len(a), xa), (len(b), b)]), a+b),
    # Darling's existing synthetic XIP fixture has a legacy flags-style
    # header with the final chunk's first field set to zero.
    "legacy-xip": (framed([(0, xa)]), a),
}
for name, (enc, expected) in cases.items():
    (root / (name + ".pbzx")).write_bytes(enc)
    (root / (name + ".expected")).write_bytes(expected)

invalid = {
    "truncated": cases["xz"][0][:-3],
    "wrong-size": framed([(len(a)+1, xa)]),
    "wrong-size-multi": framed([(len(a), xa), (len(b)+1, xb)]),
    "trailing-header": cases["xz"][0] + b"\0",
    "short-output": framed([(len(a)-1, xa)]),
    "xz-trailing": framed([(len(a), xa+b"junk")]),
    "missing-chunk": framed([]),
    "zero-stored": framed([(len(a), b"")]),
    "oversized": framed([(1 << 25, xa)]),
    "legacy-trailing": framed([(0, xa), (len(b), xb)]),
    "not-xz": framed([(len(a), b"garbage")]),
}
for name, enc in invalid.items():
    (root / (name + ".bad")).write_bytes(enc)

(root / "unsupported-pbzz.unclaimed").write_bytes(
    framed([(len(a), xa)], magic=b"pbzz"))
# A full-size modern chunk followed by a short chunk, and a legacy final flag.
full = b"C" * (1 << 24)
for name, tail in [("full-modern", len(b)), ("full-legacy", 0)]:
    (root / (name + ".pbzx")).write_bytes(
        framed([(len(full), lzma.compress(full)), (tail, xb)]))
    (root / (name + ".expected")).write_bytes(full+b)

# Tar is not PBZX merely because its first filename starts with the magic.
with tarfile.open(root / "magic-collision.tar", "w", format=tarfile.USTAR_FORMAT) as archive:
    entry = tarfile.TarInfo("pbzx.c")
    entry.size = 3
    archive.addfile(entry, io.BytesIO(b"abc"))
