#!/usr/bin/env python3
"""Host-only failure controls for the real sudo driver, never guest acceptance."""
from pathlib import Path
import os
import subprocess
import tempfile


def main():
    source = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="sudo-auth-driver-") as temporary:
        work = Path(temporary)
        driver, probe = work / "driver", work / "probe"
        for name, output in (("sudo-auth-contract", driver), ("session-probe", probe)):
            command = [os.environ.get("CC_FOR_BUILD", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                "-DDARLING_AUTH_DRIVER_CONTROL", str(source / (name + ".c")), str(source / "tests/control.c"),
                "-o", str(output)]
            if name == "session-probe":
                command.append("-DAUTH_PROBE_CONTROL")
            if os.uname().sysname != "Darwin":
                command += ["-lutil", "-ldl"]
            compiled = subprocess.run(command, capture_output=True, text=True)
            if compiled.returncode:
                raise RuntimeError(compiled.stdout + compiled.stderr)
        facade = work / "sudo-control"
        facade.write_bytes((source / "tests/facade.py").read_bytes())
        facade.chmod(0o755)
        correct, wrong = work / "correct", work / "wrong"
        correct.write_text("correct-fixture-secret\n")
        wrong.write_text("wrong-fixture-secret\n")
        correct.chmod(0o600)
        wrong.chmod(0o600)
        state = work / "accounting-control"
        cases = [(case, "forward", True) for case in
            ("correct-password", "wrong-password", "unknown-account", "locked-account", "session-close")]
        cases += [("correct-password", control, False) for control in
            ("bypass-password", "visible-echo", "leak-password", "failed-drop", "retain-root",
             "unprivileged-entry", "native-root", "bad-groups", "wrong-session-owner", "wrong-exit",
             "arbitrary-secret-path")]
        cases += [("wrong-password", control, False) for control in
            ("missing-module", "conversation-error", "accept-wrong")]
        cases += [("locked-account", "accept-locked", False), ("unknown-account", "unknown-generic", False),
            ("unknown-account", "unknown-exists", False), ("session-close", "missing-accounting", False),
            ("session-close", "skip-close", False)]
        for case, control, expected in cases:
            state.write_text("")
            state.chmod(0o600)
            result = subprocess.run([str(driver), str(facade), str(probe), case, "darling-sudo-test-auth",
                "60010", "60020", "60013",
                str(correct) if control == "arbitrary-secret-path" else "/opt/darling-pam-contracts/correct-password",
                "/opt/darling-pam-contracts/wrong-password"], capture_output=True, text=True, timeout=45,
                env=dict(os.environ, SUDO_AUTH_CONTROL=control, AUTH_CONTROL_STATE=str(state),
                    AUTH_CONTROL_CORRECT=str(correct), AUTH_CONTROL_WRONG=str(wrong)))
            if "correct-fixture-secret" in result.stdout + result.stderr or "wrong-fixture-secret" in result.stdout + result.stderr:
                raise AssertionError("The driver exposed a synthetic fixture secret in its logs")
            if (result.returncode == 0) != expected:
                raise AssertionError(f"{case}/{control}:\n{result.stdout}\n{result.stderr}")
            if expected and f"SUDO_AUTH_CONTRACT_RESULT case={case}" not in result.stdout:
                raise AssertionError("Missing final case marker")
            print(f"PASS: host sudo-auth driver control {case}/{control}")
        print(f"SUDO_AUTH_DRIVER_CONTROL_RESULT controls={len(cases)} failures=0 guest_executed=false")


if __name__ == "__main__":
    main()
