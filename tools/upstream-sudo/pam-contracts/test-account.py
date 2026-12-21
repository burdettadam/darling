#!/usr/bin/env python3
"""Stage-only account preparation controls; no host or guest account is changed."""
from pathlib import Path
import ctypes
import ctypes.util
import importlib.util
import json
import os
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pam_fixture_metadata import guest_rows


def main():
    source = Path(__file__).with_name("prepare-account.py")
    specification = importlib.util.spec_from_file_location("pam_account_fixture", source)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    with tempfile.TemporaryDirectory(prefix="pam-account-stage-") as temporary:
        work = Path(temporary)
        prefix = work / "prefix"
        etc = prefix / "private/etc"
        etc.mkdir(parents=True)
        originals = {"passwd": b"root:*:0:0:Root:/var/root:/bin/sh\nnobody:*:-2:-2:Nobody:/var/empty:/usr/bin/false\n",
            "master.passwd": b"root:*:0:0::0:0:Root:/var/root:/bin/sh\nnobody:*:-2:-2::0:0:Nobody:/var/empty:/usr/bin/false\n",
            "group": b"wheel:*:0:root\nnobody:*:-2:\n"}
        for filename, data in originals.items():
            (etc / filename).write_bytes(data)
        output = work / "stage-output"
        receipt = module.prepare(prefix, output, "darling-sudo-test-auth", 60010, 60020)
        assert not receipt["installed"] and not receipt["authentication_qualified"]
        assert {filename: (etc / filename).read_bytes() for filename in originals} == originals
        assert {filename: (output / "originals" / filename).read_bytes() for filename in originals} == originals
        for filename in originals:
            metadata = (etc / filename).stat()
            assert receipt["source_native_metadata"][filename] == {"mode": format(metadata.st_mode & 0o7777, "04o"),
                "uid": metadata.st_uid, "gid": metadata.st_gid}
        print("PASS: prepared files preserve every source account and restoration snapshot")

        stage = output / "stage"
        ordinary = (stage / "private/etc/passwd").read_text()
        master = (stage / "private/etc/master.passwd").read_text()
        account_rows = {row.split(":")[0]: row.split(":") for row in master.splitlines()}
        assert all(row.split(":")[1] == "*" for row in ordinary.splitlines())
        encoded = account_rows[receipt["accounts"]["valid"]][1]
        assert len(encoded) == 13 and account_rows[receipt["accounts"]["locked"]][1] == "*"
        assert account_rows[receipt["accounts"]["denied_shell"]][-1] == "/usr/bin/false"
        assert receipt["accounts"]["unknown"] not in account_rows
        assert receipt["unknown_uid"] == 60013 and not any(row[2] == "60013" for row in account_rows.values())
        print("PASS: ordinary hashes are masked and explicit locked/shell/unknown fixtures are distinct")

        crypt = ctypes.CDLL(ctypes.util.find_library("crypt")).crypt
        crypt.argtypes = (ctypes.c_char_p, ctypes.c_char_p)
        crypt.restype = ctypes.c_char_p
        correct = (stage / "opt/darling-pam-contracts/correct-password").read_bytes().rstrip(b"\n")
        wrong = (stage / "opt/darling-pam-contracts/wrong-password").read_bytes().rstrip(b"\n")
        assert crypt(correct, encoded.encode()) == encoded.encode()
        negative = crypt(wrong, encoded.encode())
        assert negative is not None and len(negative) == 13 and negative != encoded.encode()
        print("PASS: real crypt generates a reproducible positive and distinct negative password fixture")
        assert output.stat().st_mode & 0o777 == 0o700
        for item in receipt["files"]:
            path = stage / item["path"]
            assert path.stat().st_mode & 0o777 == int(item["mode"], 8)
        assert "pam_permit" not in (stage / "private/etc/pam.d/darling-sudo-test").read_text()
        assert (stage / "private/etc/pam.d/darling-sudo-test").read_text() == module.SERVICE
        assert not (stage / "private/etc/pam.d/other").exists()
        print("PASS: private modes and a separate real PAM service preserve the default fallback")

        alias_output = work / "stage-with-sudo"
        alias = module.prepare(prefix, alias_output, "darling-sudo-test-auth", 60010, 60020, include_sudo_service=True)
        for manifest, isolated in ((receipt, False), (alias, True)):
            rows = guest_rows(manifest, include_sudo_service=isolated)
            assert [row[0] for row in rows] == ["/" + entry["path"] for entry in manifest["files"]]
            assert ("/Users/darling-sudo-test-auth-shell", 60012, 60020, 0o40700) in rows
            assert (("/private/etc/pam.d/sudo", 0, 0, 0o100644) in rows) == isolated
            try:
                guest_rows(manifest, include_sudo_service=not isolated)
            except ValueError:
                pass
            else:
                raise AssertionError("Guest metadata accepted the other runner's PAM layout")
        assert alias["include_sudo_service"] and "private/etc/pam.d/sudo" in alias["must_be_absent"]
        assert (alias_output / "stage/private/etc/pam.d/sudo").read_text() == module.SERVICE
        assert not (stage / "private/etc/pam.d/sudo").exists()
        print("PASS: the explicit sudo service alias uses the same real profile and remains absent by default")

        cases = ("existing-output", "nested-output", "invalid-name", "root-id", "uid-collision", "gid-collision",
            "primary-gid-collision", "name-collision", "unknown-collision", "malformed-record", "symlink-file",
            "symlink-directory", "existing-home", "existing-service", "symlink-fixture-parent",
            "unknown-uid-collision", "existing-sudo-service")
        for case in cases:
            for filename, data in originals.items():
                (etc / filename).write_bytes(data)
            name, uid, gid = "darling-sudo-test-auth", 60010, 60020
            destination = work / ("rejected-" + case)
            created = None
            if case == "existing-output":
                destination = output
            elif case == "nested-output":
                destination = prefix / "nested-output"
            elif case == "invalid-name":
                name = "real-person"
            elif case == "root-id":
                uid = 0
            elif case == "uid-collision":
                (etc / "passwd").write_bytes(originals["passwd"] + b"existing:*:60010:1000:Existing:/tmp:/bin/sh\n")
            elif case == "unknown-uid-collision":
                (etc / "passwd").write_bytes(originals["passwd"] + b"existing:*:60013:1000:Existing:/tmp:/bin/sh\n")
            elif case == "gid-collision":
                (etc / "group").write_bytes(originals["group"] + b"existing:*:60020:\n")
            elif case == "primary-gid-collision":
                (etc / "passwd").write_bytes(originals["passwd"] + b"existing:*:60100:60020:Existing:/tmp:/bin/sh\n")
            elif case in ("name-collision", "unknown-collision"):
                selected = name + ("-unknown" if case == "unknown-collision" else "")
                (etc / "passwd").write_bytes(originals["passwd"] + f"{selected}:*:60100:1000:Existing:/tmp:/bin/sh\n".encode())
            elif case == "malformed-record":
                (etc / "master.passwd").write_text("not:a:record\n")
            elif case == "symlink-file":
                (etc / "master.passwd").unlink()
                (etc / "master.passwd").symlink_to(etc / "passwd")
            elif case == "symlink-directory":
                etc.rename(prefix / "private/real-etc")
                etc.symlink_to(prefix / "private/real-etc", target_is_directory=True)
            elif case == "existing-home":
                created = prefix / "Users" / name
                created.mkdir(parents=True)
            elif case in ("existing-service", "existing-sudo-service"):
                created = etc / ("pam.d/sudo" if case == "existing-sudo-service" else "pam.d/darling-sudo-test")
                created.parent.mkdir(parents=True, exist_ok=True)
                created.write_text("existing private fixture profile\n")
            elif case == "symlink-fixture-parent":
                created = prefix / "opt"
                created.symlink_to(work, target_is_directory=True)
            try:
                module.prepare(prefix, destination, name, uid, gid, include_sudo_service=(case == "existing-sudo-service"))
            except (ValueError, OSError):
                pass
            else:
                raise AssertionError("Unexpected account preparation success: " + case)
            if case == "symlink-file":
                (etc / "master.passwd").unlink()
            if case == "symlink-directory":
                etc.unlink()
                (prefix / "private/real-etc").rename(etc)
            if created is not None:
                if created.is_dir() and not created.is_symlink():
                    created.rmdir()
                else:
                    created.unlink()
            assert destination == output or not destination.exists()
            print("PASS: rejected account preparation " + case)
        assert json.loads((output / "manifest.json").read_text())["source_sha256"] == receipt["source_sha256"]
        print(f"PAM_ACCOUNT_STAGE_RESULT controls={5 + len(cases)} failures=0 installed=false")


if __name__ == "__main__":
    main()
