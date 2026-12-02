#!/usr/bin/env python3
"""Generate a disposable policy-only profile; do not install it on a host."""
import argparse
import json
from pathlib import Path, PurePosixPath
import re


def identity(value):
    if not value.isdecimal() or not 0 < int(value) < 2**32 - 1:
        raise argparse.ArgumentTypeError("a nonzero decimal UID/GID is required")
    return int(value)


def guest_path(value):
    if not re.fullmatch(r"/[A-Za-z0-9_./-]+", value) or ".." in PurePosixPath(value).parts:
        raise argparse.ArgumentTypeError("use an absolute guest path without sudoers metacharacters")
    return value.rstrip("/")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--uid", required=True, type=identity)
    parser.add_argument("--gid", required=True, type=identity)
    parser.add_argument("--guest-dir", default="/opt/darling-sudo-policy", type=guest_path)
    parser.add_argument("--visudo", default="/opt/sudo-upstream/sbin/visudo", type=guest_path)
    parser.add_argument("--command-probe", type=guest_path)
    args = parser.parse_args()
    # Reject reuse instead of replacing policy that another run might still use.
    args.output.mkdir(parents=True, exist_ok=False)
    names = ("valid", "invalid", "wrong-owner", "wrong-mode")
    commands = [f"{args.guest_dir}/command allowed"]
    commands.extend(f"{args.visudo} -c -O -P -f {args.guest_dir}/{name}.sudoers"
        for name in names)
    if args.command_probe:
        commands.append(args.command_probe)
    policy = (
        "# Disposable Darling policy tests. This profile does not test authentication.\n"
        "Defaults !authenticate\n"
        "Defaults env_reset\n"
        "Defaults env_keep += \"DARLING_TEST_KEEP\"\n"
        f"#{args.uid} ALL=(#0:#0) NOPASSWD: " + ", ".join(commands) + "\n"
    )
    files = []
    for name in ("sudoers", *(f"{name}.sudoers" for name in names)):
        content = "root ALL=(ALL\n" if name == "invalid.sudoers" else policy
        path = args.output / name
        path.write_text(content, encoding="utf-8")
        path.chmod(0o600)
        owner = args.uid if name == "wrong-owner.sudoers" else 0
        group = args.gid if name == "wrong-owner.sudoers" else 0
        mode = "0666" if name == "wrong-mode.sudoers" else "0440"
        files.append({"name": name, "uid": owner, "gid": group, "mode": mode})
    (args.output / "manifest.json").write_text(json.dumps({
        "schema": 1, "profile": "policy-only-no-authentication",
        "guest_dir": args.guest_dir, "ordinary_uid": args.uid,
        "ordinary_gid": args.gid, "files": files,
    }, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Generated policy-only fixtures in {args.output}; authentication is unqualified")


if __name__ == "__main__":
    main()
