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


if __name__ == "__main__":
    original_rows = inventory(Path(sys.argv[1]))
    current = inventory(Path(sys.argv[2]), original_rows)
    if original_rows != current:
        raise SystemExit("CLI working copy differs from the published projection")
    print(f"Matched {len(current) - 1} public entries outside supplemental fixtures")
