#!/usr/bin/env python3
"""Wraps a static i386 ELF executable into an i386 Mach-O executable that mldr's loader can map.

    make-i386-macho.py IN.elf OUT.macho

Every PT_LOAD of the ELF becomes a segment at the same address (4 KiB aligned, so each starts on a page of the
file), and a first read-only segment maps the Mach header and load commands (file offset 0) at HEADER_ADDRESS.
The entry point is an LC_UNIXTHREAD with the i386 thread state. This is a test tool: the ELF is a freestanding
program (no dynamic linker, no libc), so the result needs no dyld.
"""
from io import BytesIO
from pathlib import Path
import struct
import sys

try:
    from elftools.common.exceptions import ELFError
    from elftools.elf.elffile import ELFFile
    from elftools.elf.constants import P_FLAGS
except ImportError:
    sys.exit("make-i386-macho.py requires pyelftools (Debian: python3-pyelftools)")

PAGE = 0x1000
HEADER_ADDRESS = 0x300000
MH_MAGIC = 0xFEEDFACE
CPU_TYPE_X86 = 7
CPU_SUBTYPE_I386_ALL = 3
MH_EXECUTE = 2
MH_NOUNDEFS = 1
LC_SEGMENT = 1
LC_UNIXTHREAD = 5
I386_THREAD_STATE = 1
I386_THREAD_STATE_COUNT = 16
VM_PROT_READ, VM_PROT_WRITE, VM_PROT_EXECUTE = 1, 2, 4


def die(message):
    print(f"make-i386-macho.py: {message}", file=sys.stderr)
    sys.exit(1)


def round_up(value):
    return (value + PAGE - 1) & ~(PAGE - 1)


def segment_command(name, vmaddr, vmsize, fileoff, filesize, prot):
    return struct.pack("<II16sIIIIiiII", LC_SEGMENT, 56, name.encode().ljust(16, b"\0"), vmaddr, vmsize, fileoff,
                       filesize, prot, prot, 0, 0)


def unix_thread(eip):
    regs = [0] * I386_THREAD_STATE_COUNT
    regs[10] = eip  # eax ebx ecx edx edi esi ebp esp ss eflags eip ...
    return struct.pack("<IIII16I", LC_UNIXTHREAD, 16 + 4 * I386_THREAD_STATE_COUNT, I386_THREAD_STATE,
                       I386_THREAD_STATE_COUNT, *regs)


def main():
    if len(sys.argv) != 3:
        die("usage: make-i386-macho.py IN.elf OUT.macho")
    raw = Path(sys.argv[1]).read_bytes()
    image = ELFFile(BytesIO(raw))
    if image.elfclass != 32 or not image.little_endian:
        die("not a little-endian ELF32")
    if image["e_type"] != "ET_EXEC" or image["e_machine"] != "EM_386":
        die("not an i386 ET_EXEC")

    segments = []
    for segment in image.iter_segments():
        if segment["p_type"] != "PT_LOAD":
            continue
        addr, offset = segment["p_vaddr"], segment["p_offset"]
        size, memory, flags = segment["p_filesz"], segment["p_memsz"], segment["p_flags"]
        lead = addr & (PAGE - 1)
        if offset < lead or offset + size > len(raw) or size > memory:
            die("invalid PT_LOAD extent")
        prot = ((VM_PROT_READ if flags & P_FLAGS.PF_R else 0) |
                (VM_PROT_WRITE if flags & P_FLAGS.PF_W else 0) |
                (VM_PROT_EXECUTE if flags & P_FLAGS.PF_X else 0))
        # The Mach-O mapping includes the bytes preceding an unaligned segment.
        data = raw[offset - lead:offset + size]
        segments.append((addr - lead, round_up(lead + memory), len(data), prot, data))
    if not segments:
        die("no PT_LOAD")
    ranges = sorted((s[0], s[0] + s[1]) for s in segments)
    for (lo1, hi1), (lo2, hi2) in zip(ranges, ranges[1:]):
        if hi1 > lo2:
            die("two segments share a page")
    if any(lo < HEADER_ADDRESS + PAGE and hi > HEADER_ADDRESS for lo, hi in ranges):
        die("a segment overlaps the header at 0x%x" % HEADER_ADDRESS)

    cmds = [segment_command("__TEXT", HEADER_ADDRESS, PAGE, 0, PAGE, VM_PROT_READ)]
    body = b""
    fileoff = PAGE
    for n, (vmaddr, vmsize, filesize, prot, data) in enumerate(segments):
        cmds.append(segment_command("__GUEST%d" % n, vmaddr, vmsize, fileoff, filesize, prot))
        body += data.ljust(round_up(filesize), b"\0")
        fileoff += round_up(filesize)
    cmds.append(unix_thread(image['e_entry']))

    sizeofcmds = sum(len(c) for c in cmds)
    header = struct.pack("<IiiIIII", MH_MAGIC, CPU_TYPE_X86, CPU_SUBTYPE_I386_ALL, MH_EXECUTE, len(cmds), sizeofcmds,
                         MH_NOUNDEFS)
    first_page = (header + b"".join(cmds)).ljust(PAGE, b"\0")
    if len(first_page) != PAGE:
        die("the load commands do not fit in one page")
    with open(sys.argv[2], "wb") as out:
        out.write(first_page + body)


if __name__ == "__main__":
    try:
        main()
    except (ELFError, OSError, ValueError, struct.error) as error:
        die(str(error))
