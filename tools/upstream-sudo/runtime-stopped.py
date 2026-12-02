#!/usr/bin/env python3
"""Check for survivors belonging to this disposable runner's Darling install."""
import os
from pathlib import Path
import sys


root = os.path.realpath(sys.argv[1]) + "/"
launcher = Path(sys.argv[2])
owned = {os.path.realpath(launcher), os.path.realpath(launcher.with_name("darlingserver"))}
survivors = []
for entry in Path("/proc").iterdir():
    if not entry.name.isdigit():
        continue
    try:
        executable = os.readlink(entry / "exe").removesuffix(" (deleted)")
    except (FileNotFoundError, ProcessLookupError):
        continue
    if executable in owned or executable.startswith(root):
        survivors.append((entry.name, executable))
if survivors:
    raise SystemExit(f"Darling processes survived shutdown: {survivors}")
print("Verified Darling shutdown")
