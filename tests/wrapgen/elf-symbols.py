# SPDX-License-Identifier: GPL-3.0-or-later
"""Check wrapgen's ELF selection policy using locally compiled fixtures."""
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

CC = shlex.split(os.environ.get("CC", "cc"))
WRAPGEN = Path(sys.argv[1]).resolve()


def generate(library, root, options=()):
    wrapper = root / "wrapper.c"
    header = root / "vars.h"
    for output in (wrapper, header):
        if output.exists():
            output.unlink()
    result = subprocess.run(
        [WRAPGEN, library, wrapper, header, *options],
        capture_output=True, text=True, timeout=30)
    return result, wrapper, header


def check(root, expected, flags):
    library = root / "fixture.so"
    subprocess.run(CC + [
        "-shared", "-fPIC", str(root / "fixture.c"), "-o", str(library),
        *flags,
    ], check=True)
    result, wrapper, header = generate(library, root)
    result.check_returncode()
    source, variables = wrapper.read_text(), header.read_text()
    assert f'___elfname: .asciz \\"{expected}\\"' in source, "wrong embedded library name"
    assert "___elf_lazy_fixture_function:" in source, "missing function"
    assert "__elf_get_fixture_data" in variables, "missing data accessor"
    for symbol in ("fixture_weak", "fixture_hidden", "fixture_import",
                   "fixture_protected", "fixture_tls"):
        assert symbol not in source and symbol not in variables, "unexpected export " + symbol
    # Optional and mandatory wrappers have the same ELF selection policy.
    result, wrapper, header = generate(library, root, ("fixture_available",))
    result.check_returncode()
    assert "fixture_available" in wrapper.read_text()
    assert "__elf_get_fixture_data" in header.read_text()
    return library.read_bytes()


def reject(root, filename, contents=None):
    path = root / filename
    if contents is not None:
        path.write_bytes(contents)
    result, wrapper, header = generate(path, root)
    assert result.returncode > 0, (filename, result.returncode, result.stderr)
    assert not wrapper.read_bytes() and not header.exists(), filename


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / "fixture.c").write_text("""
        extern int fixture_import(void);
        int fixture_data = 42;
        int fixture_function(void) { return fixture_import(); }
        __attribute__((weak)) int fixture_weak(void) { return 0; }
        __attribute__((visibility("hidden"))) int fixture_hidden = 1;
        __attribute__((visibility("protected"))) int fixture_protected(void) { return 0; }
        __thread int fixture_tls;
    """)
    image = check(root, "libnamed.so.2", ["-Wl,-soname,libnamed.so.2"])
    check(root, "fixture.so", [])
    check(root, "libstripped.so.1", ["-Wl,-soname,libstripped.so.1", "-Wl,-s"])

    reject(root, "empty.so", b"")
    reject(root, "short.so", image[:32])
    reject(root, "truncated.so", image[:len(image) // 2])
    subprocess.run(CC + ["-c", str(root / "fixture.c"), "-o", str(root / "relocatable.o")],
                   check=True)
    reject(root, "relocatable.o")
    (root / "data-only.c").write_text("int only_data = 1;")
    subprocess.run(CC + ["-shared", "-fPIC", str(root / "data-only.c"),
                         "-o", str(root / "data-only.so")], check=True)
    reject(root, "data-only.so")
    print("ELF symbol policy, SONAME, optional wrappers and invalid-input checks passed")
