#!/usr/bin/env python3
"""Bind an explicit, nonprivileged regular-file build payload to one CI attempt."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat

MAX_FILE = 128 * 1024**2
MAX_TOTAL = 512 * 1024**2


def validate_binding(source, attempt, profile, tools):
    if not re.fullmatch(r"[0-9a-f]{40}", source) or not re.fullmatch(r"[0-9]+:[0-9]+", attempt):
        raise ValueError("invalid exact source or run binding")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", profile) or not re.fullmatch(r"[0-9a-f]{64}", tools):
        raise ValueError("invalid profile or toolchain digest")
    return {"source": source, "attempt": attempt, "profile": profile, "tools_sha256": tools}


def record(root, name):
    path = PurePosixPath(name)
    if (not name or path.is_absolute() or str(path) != name or
            any(part in (".", "..") for part in path.parts)):
        raise ValueError("noncanonical payload name")
    target = root / name
    if target.resolve(strict=True) != target:
        raise ValueError("payload path is not canonical")
    fd = os.open(target, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as handle:
        before = os.fstat(handle.fileno())
        mode = stat.S_IMODE(before.st_mode)
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or
                mode not in (0o444, 0o555, 0o644, 0o755) or before.st_size > MAX_FILE):
            raise ValueError("unsupported build artifact type, mode, link count or size")
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
        after = os.fstat(handle.fileno())
        identity = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink,
                              s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        if identity(before) != identity(after) or identity(after) != identity(target.lstat()):
            raise ValueError("build artifact changed while reading")
    return {"bytes": before.st_size, "sha256": digest, "mode": mode}


def inventory(root, names):
    if not root.is_absolute() or root.resolve(strict=True) != root or not root.is_dir():
        raise ValueError("noncanonical artifact root")
    if not names or len(names) != len(set(names)) or len(names) > 128:
        raise ValueError("invalid or duplicate artifact names")
    expected = set(names)
    actual = set()
    for item in root.rglob("*"):
        if item.is_symlink():
            raise ValueError("symlink in regular-only artifact root")
        if not item.is_dir():
            actual.add(item.relative_to(root).as_posix())
    if actual != expected:
        raise ValueError("unexpected or missing payload entries")
    result = {name: record(root, name) for name in sorted(names)}
    if sum(item["bytes"] for item in result.values()) > MAX_TOTAL:
        raise ValueError("payload size exceeds budget")
    return result


def receipt(root, names, binding):
    return {"format": 1, "kind": "ci-build-inputs-only",
            "binding": binding, "files": inventory(root, names)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("create", "verify"))
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--receipt", type=Path, required=True)
    p.add_argument("--source", required=True)
    p.add_argument("--attempt", required=True)
    p.add_argument("--profile", required=True)
    p.add_argument("--tools", required=True)
    p.add_argument("--file", action="append", required=True)
    a = p.parse_args()
    binding = validate_binding(a.source, a.attempt, a.profile, a.tools)
    value = receipt(a.root, a.file, binding)
    if a.mode == "create":
        with a.receipt.open("x") as out:
            json.dump(value, out, sort_keys=True, indent=2)
            out.write("\n")
    elif json.loads(a.receipt.read_text()) != value:
        raise SystemExit("build payload binding or inventory differs")
    print(f"CI_BUILD_ARTIFACTS {a.mode} files={len(value['files'])} "
          f"bytes={sum(item['bytes'] for item in value['files'].values())}")


if __name__ == "__main__":
    main()
