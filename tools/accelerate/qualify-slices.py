#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Compile bundled PocketFFT for the other Darling Mach-O slices."""
import json
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

build = Path(sys.argv[1]).resolve()
entries = json.loads((build / "compile_commands.json").read_text())
(matches,) = [e for e in entries if e["file"].endswith("/pocketfft-adapter.cpp")
              and "darling_vdsp_pocketfft" in e["command"]]
original = shlex.split(matches["command"])
with tempfile.TemporaryDirectory(prefix="accelerate-slices-") as directory:
    for arch, triple in (("i386", "i386-apple-darwin20"),
                         ("arm64", "aarch64-apple-darwin20")):
        output = str(Path(directory) / (arch + ".o"))
        args = original.copy()
        for i, arg in enumerate(args[:-1]):
            if arg == "-arch":
                args[i + 1] = arch
            elif arg == "-target":
                args[i + 1] = triple
            elif arg == "-o":
                args[i + 1] = output
            elif arg == "-MF":
                args[i + 1] = output + ".d"
        assert "-arch" in args and "-target" in args and "-o" in args
        if arch == "arm64":
            args += ["-mcpu=generic"]
        subprocess.run(args, cwd=matches["directory"], check=True)
        subprocess.run(["llvm-readobj", "--file-headers", output], check=True)
        print(f"PASS PocketFFT Mach-O compile: {arch}", flush=True)
