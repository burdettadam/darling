"""Verify only Git LFS object-store bytes, not pointer examples in tracked files."""
import hashlib
from pathlib import Path
import re
import sys


def verify(root):
    root = Path(root)
    if not root.is_dir() or root.is_symlink():
        raise ValueError("LFS object store is not a real directory")
    count = size = 0
    for entry in root.rglob("*"):
        parts = entry.relative_to(root).parts
        if entry.is_symlink():
            raise ValueError(f"Symlink in LFS object store: {entry}")
        if entry.is_dir():
            if len(parts) > 2 or any(not re.fullmatch(r"[0-9a-f]{2}", p) for p in parts):
                raise ValueError(f"Unexpected LFS object directory: {entry}")
            continue
        if (not entry.is_file() or len(parts) != 3 or
                not re.fullmatch(r"[0-9a-f]{64}", parts[-1]) or
                parts[:2] != (parts[-1][:2], parts[-1][2:4])):
            raise ValueError(f"Unexpected LFS object path: {entry}")
        with entry.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        if digest != parts[-1]:
            raise ValueError(f"LFS object hash mismatch: {entry}")
        count += 1
        size += entry.stat().st_size
    return count, size


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: ci-lfs-objects.py OBJECTS_DIRECTORY")
    count, size = verify(sys.argv[1])
    print(f"Verified LFS cache objects: {count}; bytes: {size}")
