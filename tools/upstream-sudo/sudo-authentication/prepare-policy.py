#!/usr/bin/env python3
"""Stage a password-required sudo policy for the disposable real PAM accounts.

Stage only the signed session probe or, for initial identity verification,
the argument-free id command. Neither profile installs policy or starts a guest.
The settings follow upstream sudo's public sudoers manual, pinned for this work:
https://github.com/sudo-project/sudo/blob/d1b48c651cec19fe37d1f0d3299d2283fb0f88e4/docs/sudoers.man.in
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat


SESSION_PROBE = "/opt/darling-sudo-auth/session-probe"
DEFAULT_SERVICE = "darling-sudo-test"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_accounts(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        metadata = os.fstat(stream.fileno())
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_mode & 0o077:
            raise ValueError("The account manifest must be a private regular file")
        data = stream.read(1024 * 1024 + 1)
    if len(data) > 1024 * 1024:
        raise ValueError("The account manifest exceeds the fixture input bound")
    manifest = json.loads(data)
    if (not isinstance(manifest, dict) or type(manifest.get("format")) is not int or
            manifest["format"] != 1 or
            manifest.get("installed") is not False or
            manifest.get("authentication_qualified") is not False):
        raise ValueError("Expected an uninstalled, unqualified account-stage manifest")
    uid, gid = manifest.get("first_uid"), manifest.get("gid")
    if (type(uid) is not int or not 1000 <= uid < 2**32 - 4 or
            type(gid) is not int or not 1000 <= gid < 2**32 - 1):
        raise ValueError("The account stage must name ordinary numeric fixture identities")
    if type(manifest.get("unknown_uid")) is not int or manifest["unknown_uid"] != uid + 3:
        raise ValueError("The account stage must reserve the absent fourth UID")
    accounts = manifest.get("accounts")
    name = accounts.get("valid") if isinstance(accounts, dict) else None
    if (not isinstance(name, str) or len(name) > 24 or
            not re.fullmatch(r"darling-sudo-test-[a-z0-9-]+", name) or
            accounts.get("locked") != name + "-locked" or
            accounts.get("denied_shell") != name + "-shell" or
            accounts.get("unknown") != name + "-unknown"):
        raise ValueError("The account stage must use the reserved disposable account names")
    return manifest, digest(data)


def write_private(path, content, mode):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(content)
        os.fchmod(stream.fileno(), mode)


def prepare(account_manifest, output, pam_service=DEFAULT_SERVICE, *, identity_only=False):
    if not isinstance(pam_service, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", pam_service):
        raise ValueError("The PAM service must be a single literal service name")
    accounts, account_digest = read_accounts(account_manifest)
    uid, gid = accounts["first_uid"], accounts["gid"]
    if identity_only and pam_service != "sudo":
        raise ValueError("Identity verification requires the installed sudo PAM service")
    allowed = [uid] if identity_only else [uid, uid + 1]
    callers = ",".join(f"#{item}" for item in allowed)
    command = "/usr/bin/id" if identity_only else SESSION_PROBE
    # A bare command path in sudoers also matches arbitrary arguments.
    rule = command + ' ""' if identity_only else command
    # The identity fixture checks which account sudo asks to authenticate.
    # Upstream's default prompt can be just "Password: " on Darwin.
    prompt = 'Defaults passprompt="[sudo] password for %p: "\n' if identity_only else ""
    # set_utmp controls sudo's own newly allocated PTY record. Keeping the real
    # PAM session enabled lets the probe independently observe its invoking TTY.
    policy = (
        "# Disposable authenticated sudo fixture; no password bypass is permitted.\n"
        "Defaults authenticate, pam_session, pam_setcred, use_pty, !set_utmp\n"
        f'Defaults pam_service="{pam_service}"\n'
        "Defaults passwd_tries=1, timestamp_timeout=0, passwd_timeout=1\n"
        "Defaults lecture=never, passprompt_override, !rootpw, !runaspw, !targetpw\n"
        f"{prompt}"
        f"{callers} ALL=(#0:#0) PASSWD: {rule}\n"
    ).encode("utf-8")
    manifest = {
        "format": 1, "profile": "password-authentication-required",
        "installed": False, "authentication_qualified": False,
        "account_manifest_sha256": account_digest,
        "allowed_uids": allowed, "fixture_gid": gid,
        "unknown_uid": accounts["unknown_uid"], "pam_service": pam_service,
        "command": command,
        "policy": {"path": "sudoers", "sha256": digest(policy),
            "guest_uid": 0, "guest_gid": 0, "mode": "0440"},
    }
    if identity_only:
        manifest.update(profile="password-required-identity", arguments=[])
    output = Path(output)
    # mkdir is exclusive: existing files, directories and dangling links all
    # fail without overwriting a stage that another phase might still use.
    output.mkdir(mode=0o700)
    try:
        write_private(output / "sudoers", policy, 0o440)
        write_private(output / "manifest.json",
            (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode("utf-8"), 0o600)
    except BaseException:
        shutil.rmtree(output)
        raise
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--account-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--pam-service", default=DEFAULT_SERVICE)
    parser.add_argument("--identity-only", action="store_true",
        help="Require --pam-service sudo and allow only the first fixture UID to run /usr/bin/id without arguments")
    args = parser.parse_args()
    manifest = prepare(args.account_manifest, args.output, args.pam_service, identity_only=args.identity_only)
    # No account-file bodies, passwords, password hashes or policy body in logs.
    print(json.dumps({"format": 1, "installed": False,
        "authentication_qualified": False, "pam_service": manifest["pam_service"],
        "account_manifest_sha256": manifest["account_manifest_sha256"],
        "policy_sha256": manifest["policy"]["sha256"]}, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(str(error))
