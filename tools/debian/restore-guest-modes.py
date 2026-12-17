#!/usr/bin/env python3
"""Restore guest modes after debhelper normalizes Debian package permissions."""

import importlib.util
import os
from pathlib import Path
import re
import stat
import sys


def producer_module():
    source = Path(__file__).resolve().parents[2] / "cmake/guest-metadata-payloads.py"
    spec = importlib.util.spec_from_file_location("guest_metadata_payloads", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def restore_package(package: str, producer) -> int:
    if not re.fullmatch(r"darling-[a-z0-9-]+", package):
        raise ValueError("invalid package name")
    root = Path("debian") / package
    catalog_dir = root / "usr/share/darling/guest-metadata"
    if not catalog_dir.is_dir():
        return 0
    catalogs = sorted(catalog_dir.glob("*.json"))
    if not catalogs:
        return 0
    entries = producer.parse_declarations((item.name, item.read_bytes()) for item in catalogs)
    lower_path = root / "usr/libexec/darling"
    restored = 0
    with producer.opened(lower_path, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC) as lower:
        for path, entry in entries.items():
            if entry["type"] == "symlink":
                continue
            expected = stat.S_IFREG if entry["type"] == "file" else stat.S_IFDIR
            with producer.physical_parent(lower, path) as (parent, leaf):
                before = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
                producer.require(stat.S_IFMT(before.st_mode) == expected,
                                 "packaged object kind differs: " + path)
                mode = int(entry["mode"], 8)
                os.chmod(leaf, mode, dir_fd=parent, follow_symlinks=False)
                after = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
                producer.require((before.st_dev, before.st_ino) == (after.st_dev, after.st_ino) and
                                 stat.S_IMODE(after.st_mode) == mode,
                                 "packaged object changed while restoring mode: " + path)
                restored += 1
    return restored


def main() -> int:
    if len(sys.argv) < 2:
        raise ValueError("at least one package is required")
    producer = producer_module()
    count = 0
    for package in sys.argv[1:]:
        count += restore_package(package, producer)
    print(f"Restored {count} declared guest package modes")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        print("Darling guest mode restore: " + str(error), file=sys.stderr)
        raise SystemExit(1)
