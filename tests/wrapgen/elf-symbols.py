# SPDX-License-Identifier: GPL-3.0-or-later
"""Check wrapgen's ELF selection policy using a locally built shared object."""
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile


def check(path, expected, flags):
    library = path / "fixture.so"
    wrapper = path / "wrapper.c"
    header = path / "vars.h"
    subprocess.run(shlex.split(os.environ.get("CC", "cc")) + [
        "-shared", "-fPIC", str(path / "fixture.c"), "-o", str(library),
    ] + flags, check=True)
    subprocess.run([sys.argv[1], library, wrapper, header], check=True)
    source = wrapper.read_text()
    if expected not in source or "fixture_function" not in source:
        raise RuntimeError("missing library name or function")
    if "__elf_get_fixture_data" not in header.read_text():
        raise RuntimeError("missing data accessor")
    for symbol in ("fixture_weak", "fixture_hidden", "fixture_import"):
        if symbol in source or symbol in header.read_text():
            raise RuntimeError("unexpected export " + symbol)


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / "fixture.c").write_text("""
        extern int fixture_import(void);
        int fixture_data = 42;
        int fixture_function(void) { return fixture_import(); }
        __attribute__((weak)) int fixture_weak(void) { return 0; }
        __attribute__((visibility("hidden"))) int fixture_hidden = 1;
    """)
    check(root, "libnamed.so.2", ["-Wl,-soname,libnamed.so.2"])
    (root / "vars.h").unlink()
    check(root, "fixture.so", [])
