#!/usr/bin/env python3
"""Check the PAM fixture's error accounting using an explicit stand-in interface."""
from pathlib import Path
import os
import re
import subprocess
import tempfile


def main():
    source = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="darling-pam-driver-") as directory:
        work = Path(directory)
        program = work / "pam-driver-control"
        subprocess.run([os.environ.get("CC_FOR_BUILD", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
            "-DDARLING_PAM_DRIVER_CONTROL", "-I" + str(source / "tests/include"),
            str(source / "pam-contract.c"), str(source / "tests/control.c"), "-o", str(program)],
            check=True, capture_output=True, text=True)
        correct, wrong = work / "correct", work / "wrong"
        correct.write_text("correct\n")
        wrong.write_text("wrong\n")
        correct.chmod(0o600)
        wrong.chmod(0o600)
        controls = ("success", "start", "requester", "missing-module", "no-prompt", "conversation-error",
            "deny-all", "accept-wrong", "changed-user", "account", "establish", "open", "close", "delete", "end")
        for control in controls:
            completed = subprocess.run([str(program), "sudo-fixture", "darling-sudo-test-driver", str(correct),
                str(wrong)], capture_output=True, text=True, timeout=5,
                env=dict(os.environ, PAM_DRIVER_CONTROL=control))
            if (completed.returncode == 0) != (control == "success"):
                raise AssertionError(f"{control}:\n{completed.stdout}\n{completed.stderr}")
            for supplied, expected in re.findall(r"CONTROL_END phase=\d+ supplied=(\d+) expected=(\d+)", completed.stdout):
                if supplied != expected:
                    raise AssertionError(f"{control}: cleanup hid the transaction's original PAM status")
            if control in ("success", "open", "establish", "close", "delete", "end"):
                if "CONTROL_OPERATION phase=1 name=delete" not in completed.stdout:
                    raise AssertionError(f"{control}: credentials were not cleaned up")
            if control in ("success", "open", "close", "delete", "end"):
                if "CONTROL_OPERATION phase=1 name=close" not in completed.stdout:
                    raise AssertionError(f"{control}: session cleanup was not attempted")
            if "CONTROL_OPERATION phase=2 name=establish" in completed.stdout:
                raise AssertionError(f"{control}: wrong-password transaction established credentials")
            print(f"PASS: host PAM-driver control {control}")

        malformed = ("same-password", "empty", "embedded-newline", "embedded-nul", "carriage-return",
            "too-long", "shared-mode", "final-symlink")
        for control in malformed:
            bad = work / ("bad-" + control)
            content = {"same-password": b"wrong", "empty": b"", "embedded-newline": b"a\nb",
                "embedded-nul": b"a\x00b", "carriage-return": b"a\rb", "too-long": b"x" * 512}.get(control, b"correct")
            if control == "final-symlink":
                bad.symlink_to(correct)
            else:
                bad.write_bytes(content)
                bad.chmod(0o644 if control == "shared-mode" else 0o600)
            completed = subprocess.run([str(program), "sudo-fixture", "darling-sudo-test-driver", str(bad),
                str(wrong)], capture_output=True, text=True, timeout=5)
            if completed.returncode != 2 or "CONTROL_END" in completed.stdout:
                raise AssertionError(f"{control}: malformed password fixture reached PAM")
            print(f"PASS: host PAM-driver fixture {control}")
        print(f"PAM_DRIVER_CONTROL_RESULT controls={len(controls) + len(malformed)} failures=0")


if __name__ == "__main__":
    main()
