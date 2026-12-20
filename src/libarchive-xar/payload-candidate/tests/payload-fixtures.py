"""Generate independent ODC/NEWC fixtures, with no external cpio tool."""
import gzip
import pathlib
import sys

out = pathlib.Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)

def odc(name, mode, data, ino, nlink=1):
    fields = [0, ino, mode, 123, 456, nlink, 0]
    path = name.encode() + b"\0"
    return (b"070707" + b"".join(f"{v:06o}".encode() for v in fields)
            + f"{123456789:011o}{len(path):06o}{len(data):011o}".encode()
            + path + data)

def newc(name, mode, data, ino, nlink=1):
    path = name.encode() + b"\0"
    fields = [ino, mode, 123, 456, nlink, 123456789, len(data),
              0, 0, 0, 0, len(path), 0]
    header = b"070701" + b"".join(f"{v:08x}".encode() for v in fields) + path
    return header + b"\0" * (-len(header) % 4) + data + b"\0" * (-len(data) % 4)

for fmt in [odc, newc]:
    archive = b"".join(fmt(*entry) for entry in [
        ("dir", 0o40755, b"", 1),
        ("dir/file", 0o100640, b"hello", 2),
        ("link", 0o120777, b"dir", 3),
        ("TRAILER!!!", 0, b"", 0),
    ])
    (out / fmt.__name__).write_bytes(archive)
    (out / (fmt.__name__ + ".gz")).write_bytes(gzip.compress(archive, mtime=0))
    (out / (fmt.__name__ + ".cut")).write_bytes(archive[:len(archive)//2])
    packed = bytearray(gzip.compress(archive, mtime=0))
    packed[-8] ^= 1  # CRC corruption must be measured before production migration.
    (out / (fmt.__name__ + ".bad-crc.gz")).write_bytes(packed)

    packed = bytearray(gzip.compress(archive, mtime=0))
    packed[-4] ^= 1
    (out / (fmt.__name__ + ".bad-size.gz")).write_bytes(packed)
    # Split an archive across two independent gzip members.
    midpoint = len(archive) // 2
    first = gzip.compress(archive[:midpoint], mtime=0)
    second = gzip.compress(archive[midpoint:], mtime=0)
    (out / (fmt.__name__ + ".concat.gz")).write_bytes(first + second)
    broken = bytearray(second)
    broken[-8] ^= 1
    (out / (fmt.__name__ + ".concat-bad.gz")).write_bytes(first + broken)
    # The CPIO end marker appears in the first decompressed block.
    # A corrupt gzip trailer must still fail before any entry is exposed.
    padded = bytearray(gzip.compress(archive + b"\0" * 200000, mtime=0))
    padded[-8] ^= 1
    (out / (fmt.__name__ + ".late-bad.gz")).write_bytes(padded)

    # Hardlink groups can put all bytes on the first or last entry, repeat
    # identical bodies, or represent zero-length files. Interleave two inode
    # groups to catch incorrect single-group/spool-offset assumptions.
    for label, first, last in [
        ("first", b"hello", b""),
        ("last", b"", b"hello"),
        ("both", b"hello", b"hello"),
        ("empty", b"", b""),
        ("conflict", b"hello", b"world"),
        ("size-conflict", b"hello", b"longer"),
    ]:
        linked = b"".join(fmt(*entry) for entry in [
            ("first", 0o100640, first, 42, 2),
            ("other", 0o100640, b"xyz", 43, 2),
            ("second", 0o100640, last, 42, 2),
            ("other-link", 0o100640, b"", 43, 2),
            ("TRAILER!!!", 0, b"", 0, 1),
        ])
        filename = fmt.__name__ + ".link-" + label
        (out / filename).write_bytes(linked)
        (out / (filename + ".gz")).write_bytes(gzip.compress(linked, mtime=0))
    mismatch = b"".join(fmt(*entry) for entry in [
        ("first", 0o100640, b"hello", 42, 2),
        ("second", 0o100644, b"", 42, 2),
        ("TRAILER!!!", 0, b"", 0, 1),
    ])
    (out / (fmt.__name__ + ".link-metadata-conflict")).write_bytes(mismatch)
