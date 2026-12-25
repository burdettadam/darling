"""Compare the public CLI snapshot, allowing additions only in top-level opt."""
import hashlib
import os
from pathlib import Path
import stat
import sys


def inventory(root, original_rows=None):
    rows = {}
    aliases = {}

    def visit(path, name):
        info = path.lstat()
        payload = None
        if stat.S_ISDIR(info.st_mode):
            for child in sorted(path.iterdir()):
                key = f"{name}/{child.name}" if name else child.name
                if original_rows is not None and (key == "opt" or key.startswith("opt/")) and key not in original_rows:
                    if key == "opt" and (child.is_symlink() or not child.is_dir()):
                        raise ValueError("unexpected opt type")
                    continue
                visit(child, key)
        elif stat.S_ISLNK(info.st_mode):
            payload = os.readlink(path)
        elif stat.S_ISREG(info.st_mode):
            group = aliases.setdefault((info.st_dev, info.st_ino), name)
            with path.open("rb") as stream:
                payload = group, info.st_nlink, hashlib.file_digest(stream, "sha256").digest()
        else:
            raise ValueError("unexpected object type")
        rows[name] = info.st_uid, info.st_gid, info.st_mode, payload

    visit(root, "")
    return rows


def expected_sudo_fixture(expected):
    # This is the existing guest stat fixture on a disposable nosuid mount.
    # Keep the published bytes, exact ownership and link count mandatory.
    path = "opt/sudo-upstream/bin/sudo"
    uid, gid, mode, payload = expected[path]
    if (uid, gid, mode) != (0, 0, stat.S_IFREG | 0o555) or payload[1] != 1:
        raise ValueError("unexpected published sudo identity")
    expected[path] = uid, gid, stat.S_IFREG | 0o4755, payload


def check(source, target, installed=None, prepare=False, sudo_fixture=False):
    expected = inventory(source)
    current = inventory(target, expected)
    if prepare and (current != expected or source.samefile(target)):
        raise ValueError("directory preparation requires an independent exact copy")
    if installed:
        # Public projection removes write bits. Reproduce the matched native
        # directory layout and sudo.conf mode on the disposable copy only.
        # Executable bytes and the public projection stay unchanged.
        directories = {}
        for name, (uid, gid, mode, _) in expected.items():
            if not stat.S_ISDIR(mode):
                continue
            info = (installed / name).lstat()
            bits = stat.S_IMODE(info.st_mode)
            if not stat.S_ISDIR(info.st_mode) or (info.st_uid, info.st_gid) != (uid, gid):
                raise ValueError(f"invalid installed directory {name}")
            if bits == 0o1777:
                if name not in ("private/tmp", "private/var/tmp") or any((source / name).iterdir()):
                    raise ValueError("unexpected sticky directory")
            elif bits not in (0o555, 0o755):
                raise ValueError(f"unsupported directory mode {name} {bits:o}")
            directories[name] = bits
        for name, bits in directories.items():
            if prepare:
                os.chmod(target / name, bits, follow_symlinks=False)
            uid, gid, _, _ = expected[name]
            expected[name] = uid, gid, stat.S_IFDIR | bits, None
        config = "opt/sudo-upstream/etc/sudo.conf"
        if config in expected:
            uid, gid, mode, payload = expected[config]
            if mode != stat.S_IFREG | 0o444 or payload[1] != 1:
                raise ValueError("unexpected projected configuration")
            if prepare:
                os.chmod(target / config, 0o644, follow_symlinks=False)
            expected[config] = uid, gid, stat.S_IFREG | 0o644, payload
        if prepare:
            current = inventory(target, expected)
    if sudo_fixture:
        if prepare or not installed or not os.statvfs(target).f_flag & os.ST_NOSUID:
            raise ValueError("sudo fixture requires a separate nosuid runtime")
        expected_sudo_fixture(expected)
    if expected != current:
        raise ValueError("CLI working copy differs from the published projection")
    print(f"Matched {len(current) - 1} public entries outside supplemental fixtures")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--installed", type=Path)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--sudo-fixture", action="store_true")
    options = parser.parse_args()
    check(options.source, options.target, options.installed, options.prepare, options.sudo_fixture)
