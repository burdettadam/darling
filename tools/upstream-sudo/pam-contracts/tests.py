#!/usr/bin/env python3
"""Check the PAM fixture's error accounting using an explicit stand-in interface."""
from pathlib import Path
import argparse
import os
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET


GROUPS = (
    ("success", "start", "requester", "missing-module", "no-prompt", "conversation-error",
     "deny-all", "accept-wrong", "changed-user", "account", "establish", "open", "close", "delete", "end"),
    ("same-password", "empty", "embedded-newline", "embedded-nul", "carriage-return",
     "too-long", "shared-mode", "final-symlink"),
    ("success", "missing-accounting", "active-after-close", "accept-locked", "accept-unknown",
     "allow-denied-shell", "no-privilege", "native-root", "tty", "restore-existing", "lose-existing"),
)
STAGES = {
    "initialization": {"start", "requester", "missing-module"},
    "conversation": {"no-prompt", "conversation-error"},
    "authentication": {"success", "deny-all", "accept-wrong", "changed-user"},
    "account": {"account", "accept-locked", "accept-unknown", "allow-denied-shell"},
    "credentials": {"establish", "delete"},
    "session": {"open", "close", "end", "missing-accounting", "active-after-close",
                "tty", "restore-existing", "lose-existing"},
    "entry": {"no-privilege", "native-root"},
    "inputs": set(GROUPS[1]),
}


def check_suite(tools, source, work, program, correct, wrong):
    cmake, ctest = tools
    build = work / "suite"
    subprocess.run([cmake, "-S", str(source), "-B", str(build),
        f"-DGUEST_RUNNER={cmake};-E;env", f"-DPAM_GUEST_BINARY={program}",
        "-DPAM_FIXTURE_USER=darling-sudo-test-driver", "-DPAM_SERVICE=sudo-fixture",
        f"-DPAM_CORRECT_PASSWORD_FILE={correct}", f"-DPAM_WRONG_PASSWORD_FILE={wrong}",
        "-DPAM_DIRECT_DIAGNOSTICS=ON", "-DPAM_FIXTURE_ACCOUNTS=ON", "-DPAM_UTMPX_SESSION=ON"],
        check=True, timeout=15)
    names = ("guest-pam.entry", "guest-pam.password-pair", "guest-pam.password-lifecycle")
    for scenario, expected in (
            ("no-privilege", ("failed", "skipped", "skipped")),
            ("open", ("passed", "passed", "failed")),
            ("success", ("passed", "passed", "passed"))):
        report = work / (scenario + ".xml")
        run = subprocess.run([ctest, "--test-dir", str(build), "--output-junit", str(report)],
            env=dict(os.environ, PAM_DRIVER_CONTROL=scenario), timeout=15, capture_output=True, text=True)
        cases = ET.parse(report).findall(".//testcase")
        observed = {case.get("name"): ("skipped" if case.find("skipped") is not None else
            "failed" if case.find("failure") is not None else "passed") for case in cases}
        if (len(cases) != 3 or observed != dict(zip(names, expected)) or
                (run.returncode == 0) != (scenario == "success")):
            raise AssertionError((scenario, observed, run.stdout, run.stderr))


def main(stage, tools=None):
    if set.union(*STAGES.values()) != set().union(*GROUPS):
        raise AssertionError("PAM stage inventory drift")

    source = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="darling-pam-driver-") as directory:
        work = Path(directory)
        program = work / "pam-driver-control"
        compile_command = [os.environ.get("CC_FOR_BUILD", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
            "-DDARLING_PAM_DRIVER_CONTROL", "-I" + str(source / "tests/include"),
            str(source / "pam-contract.c"), str(source / "tests/control.c"), "-o", str(program)]
        if os.uname().sysname != "Darwin":
            compile_command.append("-lutil")
        compiled = subprocess.run(compile_command, capture_output=True, text=True)
        if compiled.returncode:
            raise RuntimeError(compiled.stdout + compiled.stderr)
        correct, wrong = work / "correct", work / "wrong"
        correct.write_text("correct\n")
        wrong.write_text("wrong\n")
        correct.chmod(0o600)
        wrong.chmod(0o600)
        if tools:
            check_suite(tools, source, work, program, correct, wrong)
        controls, malformed, extended = (list(group) for group in GROUPS)
        if stage:
            for group in (controls, malformed, extended):
                group[:] = [case for case in group if case in STAGES[stage]]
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
        for control in extended:
            completed = subprocess.run([str(program), "sudo-fixture", "darling-sudo-test-driver", str(correct),
                str(wrong), "--fixture-accounts", "--utmpx-session"], capture_output=True, text=True, timeout=5,
                env=dict(os.environ, PAM_DRIVER_CONTROL=control))
            if (completed.returncode == 0) != (control in ("success", "restore-existing")):
                raise AssertionError(f"extended {control}:\n{completed.stdout}\n{completed.stderr}")
            if control in ("success", "restore-existing"):
                for phase in ("correct-password", "wrong-password", "locked-password", "unknown-user", "denied-shell"):
                    if f"PAM phase={phase} operation=pam_end" not in completed.stdout:
                        raise AssertionError("A requested account case was not reached: " + phase)
            if any(f"CONTROL_OPERATION phase={phase} name=establish" in completed.stdout for phase in range(2, 6)):
                raise AssertionError("A negative account control established credentials")
            print(f"PASS: host PAM-driver extended control {control}")
        focused = 0
        for mode, category, scenarios in (
                ("--entry-only", "entry", ("success", "no-privilege", "native-root")),
                ("--password-only", "authentication", ("success", "no-privilege", "native-root",
                 "start", "deny-all", "accept-wrong", "no-prompt", "conversation-error",
                 "changed-user", "end", "open"))):
            if stage and stage != category:
                continue
            for scenario in scenarios:
                args = [str(program), "sudo-fixture", "darling-sudo-test-driver"]
                if mode == "--password-only":
                    args.extend([str(correct), str(wrong)])
                result = subprocess.run(args + [mode], capture_output=True, text=True, timeout=5,
                    env=dict(os.environ, PAM_DRIVER_CONTROL=scenario))
                passed = scenario in ("success", "open")
                if (result.returncode == 0) != passed or "PAM_CONTRACT_RESULT" in result.stdout:
                    raise AssertionError((mode, scenario, result.stdout))
                if any("name=" + op in result.stdout for op in ("account", "establish", "open", "close", "delete")):
                    raise AssertionError("focused test crossed transaction boundary")
                if mode == "--entry-only" or scenario in ("no-privilege", "native-root"):
                    if "CONTROL_END" in result.stdout or "PAM_ENTRY_RESULT" not in result.stdout:
                        raise AssertionError("entry result missing or reached PAM")
                elif passed and (result.stdout.count("CONTROL_END") != 2 or
                                 "PAM_PASSWORD_PAIR_RESULT" not in result.stdout):
                    raise AssertionError("password pair incomplete")
                focused += 1
        print(f"PAM_DRIVER_CONTROL_RESULT controls={len(controls) + len(malformed) + len(extended) + focused} failures=0")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=STAGES)
    parser.add_argument("--suite-tools", nargs=2, metavar=("CMAKE", "CTEST"))
    args = parser.parse_args()
    main(args.stage, args.suite_tools)
