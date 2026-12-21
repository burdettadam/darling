#!/usr/bin/env python3
"""Compare libblkid partition discovery to the pinned darling-dmg readers.

Creates only temporary regular files. No mounts, root, or loop devices.
"""
import argparse
import ctypes as C
import ctypes.util
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import uuid
import zlib

HERE = Path(__file__).resolve().parent
SECTOR = 512
SECTORS = 4096
HFS = "48465300-0000-11aa-aa11-00306543ecac"
APFS = "7c3457ef-0000-11aa-aa11-00306543ecac"


def gpt_bytes(entries, corrupt=False, primary_table=2, primary_only=False, sector_size=SECTOR, sectors=SECTORS):
    disk = bytearray(sectors * sector_size)
    disk[510:512] = b"\x55\xaa"
    struct.pack_into("<B3xB3xII", disk, 446, 0, 0xee, 1, sectors-1)
    table = bytearray(128 * 128)
    for slot, at, length, typ, name in entries:
        name_bytes = name.encode("utf-16-le")
        struct.pack_into("<16s16sQQQ72s", table, slot * 128,
                         uuid.UUID(typ).bytes_le, uuid.UUID(int=slot+1).bytes_le,
                         at, at+length-1, 0, name_bytes)
    table_crc = zlib.crc32(table)
    table_sectors = len(table) // sector_size
    for current, backup, entry_lba in [(1, sectors-1, primary_table),
                                       (sectors-1, 1, sectors-1-table_sectors)]:
        offset = entry_lba * sector_size
        disk[offset:offset+len(table)] = table
        header = bytearray(sector_size)
        struct.pack_into("<8sIIIIQQQQ16sQIII", header, 0, b"EFI PART",
                         0x10000, 92, 0, 0, current, backup, primary_table+table_sectors, sectors-2-table_sectors,
                         uuid.UUID(int=1000).bytes_le, entry_lba, 128, 128, table_crc)
        struct.pack_into("<I", header, 16, zlib.crc32(header[:92]) ^ int(corrupt and (not primary_only or current == 1)))
        disk[current*sector_size:(current+1)*sector_size] = header
    return bytes(disk)


def gpt(path, entries, **options):
    path.write_bytes(gpt_bytes(entries, **options))


def apm_bytes(block_size=SECTOR, sectors=SECTORS, partitions=None):
    disk = bytearray(sectors * block_size)
    struct.pack_into(">HHI", disk, 0, 0x4552, block_size, sectors)
    if partitions is None:
        partitions = [
            (1, 63, b"Apple", b"Apple_partition_map"),
            (64, 1024, b"Classic", b"Apple_HFS"),
            (1088, sectors-1088, b"Free", b"Apple_Free"),
        ]
    for i, (start, count, name, kind) in enumerate(partitions, 1):
        struct.pack_into(">HHIII32s32sIII", disk, i*block_size, 0x504d, 0,
                         len(partitions), start, count, name, kind, 0, count, 0x33)
    return bytes(disk)


def apm(path, block_size=SECTOR):
    path.write_bytes(apm_bytes(block_size))


class Blkid:
    def __init__(self):
        library = ctypes.util.find_library("blkid")
        if not library:
            raise RuntimeError("libblkid shared library not found")
        self.lib = C.CDLL(library)
        ptr, integer, string = C.c_void_p, C.c_int, C.c_char_p
        for name, result, arguments in [
            ("new_probe", ptr, []),
            ("probe_set_device", integer, [ptr, integer, C.c_longlong, C.c_longlong]),
            ("free_probe", None, [ptr]),
            ("probe_get_partitions", ptr, [ptr]),
            ("partlist_numof_partitions", integer, [ptr]),
            ("partlist_get_partition", ptr, [ptr, integer]),
            ("partlist_get_table", ptr, [ptr]),
            ("parttable_get_type", string, [ptr]),
            ("partition_get_start", C.c_longlong, [ptr]),
            ("partition_get_size", C.c_longlong, [ptr]),
            ("partition_get_name", string, [ptr]),
            ("partition_get_type_string", string, [ptr]),
        ]:
            function = getattr(self.lib, "blkid_" + name)
            function.restype, function.argtypes = result, arguments
            setattr(self, name, function)

    def read(self, path):
        with path.open("rb") as stream:
            return self.read_descriptor(stream.fileno())

    def read_descriptor(self, fd, offset=0, length=0):
        # Do not reopen the pathname: the caller owns an already admitted file.
        probe = self.new_probe()
        if not probe:
            raise RuntimeError("could not allocate libblkid probe")
        try:
            if self.probe_set_device(probe, fd, offset, length) != 0:
                raise RuntimeError("could not bind libblkid probe to descriptor")
            parts = self.probe_get_partitions(probe)
            if not parts:
                return None, []
            table = self.partlist_get_table(parts)
            if not table:
                return None, []
            scheme = self.parttable_get_type(table).decode()
            rows = []
            count = self.partlist_numof_partitions(parts)
            if count < 0:
                raise RuntimeError("libblkid partition enumeration failed")
            for i in range(count):
                entry = self.partlist_get_partition(parts, i)
                if not entry:
                    raise RuntimeError("invalid libblkid partition")
                rows.append(dict(offset=self.partition_get_start(entry)*SECTOR,
                                 size=self.partition_get_size(entry)*SECTOR,
                                 name=(self.partition_get_name(entry) or b"").decode(),
                                 type=(self.partition_get_type_string(entry) or b"").decode()))
            return scheme, rows
        finally:
            self.free_probe(probe)


def read_legacy(binary, path):
    run = subprocess.run([binary, path], capture_output=True, check=False, text=True)
    if run.returncode not in (0, 3):
        raise RuntimeError(run.stderr)
    rows = []
    for line in run.stdout.splitlines():
        offset, length, kind, name = line.split("\t")
        rows.append(dict(offset=int(offset), size=int(length),
                         type=bytes.fromhex(kind).decode("utf-8", "replace"),
                         name=bytes.fromhex(name).decode("utf-8", "replace")))
    return rows


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dmg-source", type=Path,
                        default=HERE.parents[1] / "src/external/darling-dmg")
    args = parser.parse_args()
    src = args.dmg_source.resolve() / "src"
    backend = Blkid()
    with tempfile.TemporaryDirectory(prefix="darling-partitions-") as temp:
        work = Path(temp)
        binary = work / "legacy-partitions"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17",
                        "-D_FILE_OFFSET_BITS=64", "-O2", "-I", src,
                        HERE / "legacy-partitions.cpp",
                        *[src / (name + ".cpp") for name in
                          ("GPTDisk", "AppleDisk", "FileReader", "Reader", "SubReader")],
                        "-o", binary], check=True)
        cases = [
            ("gpt", [(0, 64, 256, HFS, "Installer"),
                     (4, 512, 512, APFS, "Data")]),
            ("gpt-unicode", [(0, 64, 256, HFS, "Café")]),
        ]
        for name, entries in cases:
            path = work / name
            gpt(path, entries)
            scheme, rows = backend.read(path)
            expected = [dict(offset=at*SECTOR, size=size*SECTOR,
                             name=label, type=kind)
                        for _, at, size, kind, label in entries]
            check(scheme == "gpt" and rows == expected, f"GPT mismatch: {scheme}, {rows}")
            legacy = read_legacy(binary, path)
            used = [row for row in legacy if row["offset"] != 0]
            check([(r["offset"], r["size"]) for r in used] ==
                  [(r["offset"], r["size"]) for r in expected], "legacy GPT byte ranges")
            print(json.dumps(dict(case=name, candidate=rows, legacy_used=used,
                                  legacy_empty_slots=len(legacy)-len(used)), ensure_ascii=False))
        # Probe an image from a bounded range of an existing descriptor.
        path = work / "embedded"
        payload = work / "gpt"
        path.write_bytes(bytes(4096) + payload.read_bytes() + bytes(4096))
        with path.open("rb") as stream:
            fd = stream.fileno()
            path.unlink()
            scheme, rows = backend.read_descriptor(fd, 4096, payload.stat().st_size)
            check(scheme == "gpt" and rows == backend.read(payload)[1],
                  "bounded descriptor GPT probe mismatch")
            check(os.fstat(fd).st_size == payload.stat().st_size + 8192,
                  "probe closed caller descriptor")
        print(json.dumps(dict(case="embedded-unlinked", candidate=rows)))
        # The GPT header, not a fixed byte offset, defines the entry table.
        path = work / "relocated-gpt"
        gpt(path, cases[0][1], primary_table=4)
        scheme, rows = backend.read(path)
        check(scheme == "gpt" and rows == backend.read(payload)[1],
              "relocated GPT entry array was not recognized")
        print(json.dumps(dict(case="relocated-gpt", candidate=rows,
                              legacy_used=[r for r in read_legacy(binary, path)
                                           if r["offset"] != 0])))
        path = work / "backup-gpt"
        gpt(path, cases[0][1], corrupt=True, primary_only=True)
        scheme, rows = backend.read(path)
        check(scheme == "gpt" and rows == backend.read(payload)[1],
              "valid backup GPT did not recover invalid primary GPT")
        print(json.dumps(dict(case="backup-gpt", candidate=rows)))
        path = work / "bad-gpt"
        gpt(path, cases[0][1], corrupt=True)
        scheme, rows = backend.read(path)
        check(scheme != "gpt" and not rows, "candidate accepted invalid GPT headers")
        print(json.dumps(dict(case="bad-gpt", candidate_scheme=scheme,
                              legacy_entries=len(read_legacy(binary, path)))))
        path = work / "apm"
        apm(path)
        scheme, rows = backend.read(path)
        legacy = read_legacy(binary, path)
        check(scheme == "mac", f"APM scheme mismatch: {scheme}")
        expected = [
            dict(offset=SECTOR, size=63*SECTOR, name="Apple", type="Apple_partition_map"),
            dict(offset=64*SECTOR, size=1024*SECTOR, name="Classic", type="Apple_HFS"),
            dict(offset=1088*SECTOR, size=(SECTORS-1088)*SECTOR,
                 name="Free", type="Apple_Free"),
        ]
        check(rows == legacy == expected, "APM partition inventory mismatch")
        print(json.dumps(dict(case="apm", candidate=rows, legacy=legacy)))
        path = work / "empty"
        path.write_bytes(bytes(SECTOR))
        scheme, rows = backend.read(path)
        check(scheme is None and not rows and not read_legacy(binary, path),
              "empty image detected as partitioned")
        print(json.dumps(dict(case="empty", candidate_scheme=scheme)))
    print("Partition discovery qualification passed (host regular-file scope).")


if __name__ == "__main__":
    main()
