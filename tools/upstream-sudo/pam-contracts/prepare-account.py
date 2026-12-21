#!/usr/bin/env python3
"""Prepare disposable guest account files and a real PAM fixture without installing them."""
import argparse
import ctypes
import ctypes.util
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import stat


ACCOUNT_FILES = {"passwd": 7, "master.passwd": 10, "group": 4}
SERVICE_NAME = "darling-sudo-test"
SERVICE = """# Dedicated disposable guest contract; the default PAM service is unchanged.
auth required pam_opendirectory.so.2
account required pam_opendirectory.so.2
password required pam_deny.so.2
session required pam_uwtmp.so.2
"""
ALPHABET = "./0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def regular_contents(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "rb") as stream:
        metadata = os.fstat(stream.fileno())
        if not stat.S_ISREG(metadata.st_mode):
            raise ValueError("Account inputs must be regular files")
        data = stream.read(1024 * 1024 + 1)
    if len(data) > 1024 * 1024 or not data.endswith(b"\n") or b"\x00" in data:
        raise ValueError("Account input is oversized or has an unsupported record format")
    return data, {"mode": format(stat.S_IMODE(metadata.st_mode), "04o"),
        "uid": metadata.st_uid, "gid": metadata.st_gid}


def require_absent(prefix, relative):
    """New fixture destinations cannot replace files or traverse guest symlinks."""
    path = prefix
    parts = Path(relative).parts
    for index, part in enumerate(parts):
        path = path / part
        if path.is_symlink() or (path.exists() and
            (index == len(parts) - 1 or not path.is_dir())):
            raise ValueError("A new fixture destination already exists or has an unsafe parent")


def generate_credentials():
    """Use the existing crypt API; the chosen guest documents two-character salts."""
    library = ctypes.util.find_library("crypt")
    if not library:
        raise ValueError("The host crypt library is required to prepare fixture hashes")
    provider = ctypes.CDLL(library)
    provider.crypt.argtypes = (ctypes.c_char_p, ctypes.c_char_p)
    provider.crypt.restype = ctypes.c_char_p
    password = "".join(secrets.choice(ALPHABET) for _ in range(8)).encode("ascii")
    salt = "".join(secrets.choice(ALPHABET) for _ in range(2)).encode("ascii")
    encoded = provider.crypt(password, salt)
    if encoded is None or len(encoded) != 13 or encoded[:2] != salt or not re.fullmatch(rb"[./0-9A-Za-z]{13}", encoded):
        raise ValueError("The host crypt provider does not support the selected guest fixture format")
    for attempt in range(16):
        wrong = "".join(secrets.choice(ALPHABET) for _ in range(8)).encode("ascii")
        negative = provider.crypt(wrong, encoded)
        if negative is None or not re.fullmatch(rb"[./0-9A-Za-z]{13}", negative) or negative[:2] != salt:
            raise ValueError("The crypt provider failed to hash the negative fixture")
        if wrong != password and negative != encoded:
            break
    else:
        raise ValueError("The crypt provider did not produce a distinct negative fixture")
    if provider.crypt(password, encoded) != encoded:
        raise ValueError("The crypt provider did not reproduce the fixture hash")
    return password, wrong, encoded


def records(data, field_count):
    for line in data.decode("utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        fields = line.split(":")
        if len(fields) != field_count:
            raise ValueError("Account input contains a malformed record")
        try:
            number = int(fields[2])
            primary_group = None if field_count == 4 else int(fields[3])
        except ValueError as error:
            raise ValueError("Account input contains a nonnumeric identity") from error
        yield fields[0], number, primary_group


def prepare(prefix, output, name, uid, gid, include_sudo_service=False):
    """Only output is written; prefix is a snapshot of an owned, stopped guest."""
    if not re.fullmatch(r"darling-sudo-test-[a-z0-9-]+", name) or len(name) > 24:
        raise ValueError("Use a disposable darling-sudo-test-NAME account stem of at most 24 characters")
    if not 1000 <= uid < 2**32 - 4 or not 1000 <= gid < 2**32 - 1:
        raise ValueError("Choose non-root fixture IDs with room for three users and one absent UID")
    prefix = Path(prefix)
    output = Path(output)
    if prefix.is_symlink() or not prefix.is_dir() or output.exists() or output.is_symlink():
        raise ValueError("The prefix must be a directory and the output must not already exist")
    if prefix.resolve() in output.resolve().parents:
        raise ValueError("The output must be separate from the unchanged guest prefix")
    account_directory = prefix / "private/etc"
    if any(part.is_symlink() for part in (prefix / "private", account_directory)):
        raise ValueError("Account input directories must be real guest directories")
    inputs = {filename: regular_contents(account_directory / filename) for filename in ACCOUNT_FILES}
    original = {filename: pair[0] for filename, pair in inputs.items()}
    names = {"valid": name, "locked": name + "-locked", "denied_shell": name + "-shell",
        "unknown": name + "-unknown"}
    used_names = set(names.values())
    for filename, field_count in ACCOUNT_FILES.items():
        for existing_name, existing_id, primary_group in records(original[filename], field_count):
            if existing_name in used_names or primary_group == gid or existing_id in (
                {gid} if filename == "group" else {uid, uid + 1, uid + 2, uid + 3}):
                raise ValueError("A fixture name or numeric identity already exists in the guest")
    new_paths = ["private/etc/pam.d/" + SERVICE_NAME,
        "opt/darling-pam-contracts/correct-password", "opt/darling-pam-contracts/wrong-password"]
    if include_sudo_service:
        new_paths.append("private/etc/pam.d/sudo")
    new_paths.extend("Users/" + names[role] for role in ("valid", "locked", "denied_shell"))
    for relative in new_paths:
        require_absent(prefix, relative)
    password, wrong, encoded = generate_credentials()
    passwd, master = original["passwd"], original["master.passwd"]
    for offset, role in enumerate(("valid", "locked", "denied_shell")):
        account = names[role]
        home = "/Users/" + account
        shell = "/usr/bin/false" if role == "denied_shell" else "/bin/sh"
        account_hash = b"*" if role == "locked" else encoded
        passwd += f"{account}:*:{uid + offset}:{gid}:Disposable PAM fixture:{home}:{shell}\n".encode()
        master += (f"{account}:".encode() + account_hash +
            f":{uid + offset}:{gid}::0:0:Disposable PAM fixture:{home}:{shell}\n".encode())
    group = original["group"] + f"{name}:*:{gid}:{','.join(names[role] for role in ('valid', 'locked', 'denied_shell'))}\n".encode()
    staged = {"private/etc/passwd": (passwd, 0o644, 0, 0),
        "private/etc/master.passwd": (master, 0o600, 0, 0),
        "private/etc/group": (group, 0o644, 0, 0),
        "private/etc/pam.d/" + SERVICE_NAME: (SERVICE.encode(), 0o644, 0, 0),
        "opt/darling-pam-contracts/correct-password": (password + b"\n", 0o600, 0, 0),
        "opt/darling-pam-contracts/wrong-password": (wrong + b"\n", 0o600, 0, 0)}
    if include_sudo_service:
        staged["private/etc/pam.d/sudo"] = (SERVICE.encode(), 0o644, 0, 0)
    output.mkdir(mode=0o700)
    inventory = []
    try:
        for relative, (data, mode, guest_uid, guest_gid) in staged.items():
            target = output / "stage" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(data)
                os.fchmod(stream.fileno(), mode)
            inventory.append({"path": relative, "mode": format(mode, "04o"),
                "guest_uid": guest_uid, "guest_gid": guest_gid, "sha256": digest(data)})
        for offset, role in enumerate(("valid", "locked", "denied_shell")):
            relative = "Users/" + names[role]
            (output / "stage" / relative).mkdir(parents=True, mode=0o700)
            inventory.append({"path": relative, "kind": "directory", "mode": "0700",
                "guest_uid": uid + offset, "guest_gid": gid})
        (output / "originals").mkdir(mode=0o700)
        for filename, data in original.items():
            target = output / "originals" / filename
            descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(data)
                os.fchmod(stream.fileno(), 0o600)
        manifest = {"format": 1, "installed": False, "authentication_qualified": False,
            "prefix": str(prefix.resolve()), "service": SERVICE_NAME, "accounts": names,
            "first_uid": uid, "unknown_uid": uid + 3, "gid": gid, "files": inventory,
            "include_sudo_service": include_sudo_service,
            "source_sha256": {filename: digest(data) for filename, data in original.items()},
            "source_native_metadata": {filename: pair[1] for filename, pair in inputs.items()},
            "must_be_absent": new_paths,
            "modules": ["/usr/lib/pam/pam_opendirectory.so.2", "/usr/lib/pam/pam_deny.so.2",
                "/usr/lib/pam/pam_uwtmp.so.2"],
            "session_scope": "actual PTY and utmpx accounting; non-terminal sessions remain unqualified"}
        (output / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
        (output / "manifest.json").chmod(0o600)
    except BaseException:
        shutil.rmtree(output)
        raise
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prefix", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--name", default="darling-sudo-test-auth")
    parser.add_argument("--uid", type=int, required=True)
    parser.add_argument("--gid", type=int, required=True)
    parser.add_argument("--include-sudo-service", action="store_true",
        help="Also stage the same real PAM profile at the absent guest sudo service path")
    args = parser.parse_args()
    # This entry point may read only an integration-owned guest, never /etc or
    # an existing personal prefix. Unit controls call prepare on synthetic files.
    experiment = os.environ.get("SUDO_DARLING_EXPERIMENT")
    if not experiment:
        parser.error("SUDO_DARLING_EXPERIMENT must identify the disposable work directory")
    root = Path(experiment).resolve()
    if root == Path("/") or any(root not in path.resolve().parents for path in (args.prefix, args.output)):
        parser.error("Both prefix and new output must be inside the disposable work directory")
    manifest = prepare(args.prefix, args.output, args.name, args.uid, args.gid, args.include_sudo_service)
    # Do not log password contents, hashes, account-file bodies or private backups.
    print(json.dumps({"format": 1, "installed": False, "prepared_accounts": 3,
        "service": manifest["service"], "authentication_qualified": False}, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(str(error))
