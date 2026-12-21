# SPDX-License-Identifier: GPL-3.0-only
"""Validate a position-independent CODE resource before linking."""
import sys

try:
    from elftools.elf.elffile import ELFFile
except ImportError:
    sys.exit("Install pyelftools (Debian: python3-pyelftools) to check CODE objects")


with open(sys.argv[1], "rb") as stream:
    image = ELFFile(stream)
    if (image.elfclass != 32 or image.little_endian or
            image["e_type"] != "ET_REL" or image["e_machine"] != "EM_68K"):
        sys.exit(f"{stream.name} is not a relocatable m68k ELF32 object")
    for section in image.iter_sections():
        kind = section["sh_type"]
        if kind in ("SHT_REL", "SHT_RELA", "SHT_RELR"):
            sys.exit(f"{stream.name} has relocations")
        if kind == "SHT_NULL" or section.name in (".text", ".symtab", ".strtab", ".shstrtab"):
            continue
        if section.name not in (".data", ".bss") or section["sh_size"]:
            sys.exit(f"{stream.name} has unexpected content in {section.name}")
