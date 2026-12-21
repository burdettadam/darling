#!/usr/bin/env python3
"""Check result handling only; this fixture never starts Darling or guest code."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile


def main():
    cmake, ctest = sys.argv[1:]
    runner = Path(__file__).resolve().parents[1] / "contracts/run-contract.sh"
    with tempfile.TemporaryDirectory(prefix="darling-contract-runner-") as temporary:
        work = Path(temporary)
        launcher = work / "launcher.py"
        launcher.write_text("""#!/usr/bin/env python3
from pathlib import Path
import os, sys
mode = os.environ['CONTRACT_RUNNER_CONTROL']
if mode != 'no-marker':
    print('CONTRACT_RUNNER_CONTROL_SUCCESS')
status = Path(sys.argv[6].removeprefix('/Volumes/SystemRoot'))
if mode == 'launcher-symlink':
    other = status.with_name('other')
    other.write_text('5\\n')
    status.symlink_to(other)
elif mode not in ('no-status', 'launcher-missing'):
    status.write_text({'guest-failure': '7\\n', 'launcher-both': '7\\n',
        'launcher-limit': '255\\n', 'launcher-invalid': '256\\n',
        'launcher-extra': '7\\n8\\n'}.get(mode, '0\\n'))
if mode == 'failure-output':
    print('FAIL: deliberate wrapper control')
sys.exit(9 if mode.startswith('launcher-') else 0)
""")
        launcher.chmod(0o755)
        (work / "CMakeLists.txt").write_text(f'''cmake_minimum_required(VERSION 3.13)
project(contract_runner_control NONE)
enable_testing()
add_test(NAME result COMMAND "{runner}" "{launcher}" /fixture)
set_tests_properties(result PROPERTIES
    PASS_REGULAR_EXPRESSION "CONTRACT_RUNNER_CONTROL_SUCCESS"
    FAIL_REGULAR_EXPRESSION "FAIL:")
''')
        configured = subprocess.run([cmake, "-S", str(work), "-B", str(work / "build")],
            capture_output=True, text=True)
        if configured.returncode:
            raise RuntimeError(configured.stdout + configured.stderr)

        # Deterministic I/O failures even if a developer invokes these host
        # checks as native root, which could still read a chmod-000 status file.
        for command, status in (("cat", 17), ("rm", 19)):
            directory = work / command
            directory.mkdir()
            replacement = directory / command
            replacement.write_text(f"#!/bin/sh\nexit {status}\n")
            replacement.chmod(0o755)

        launcher_records = {
            "launcher-failure": "0", "launcher-both": "7", "launcher-limit": "255",
            "launcher-missing": "unavailable", "launcher-invalid": "unavailable",
            "launcher-extra": "unavailable", "launcher-symlink": "unavailable",
        }
        controls = ("success", "no-marker", "no-status", "guest-failure",
            *launcher_records, "failure-output", "read-failure", "cleanup-failure")
        (work / "results").mkdir()
        for mode in controls:
            env = dict(os.environ, CONTRACT_RUNNER_CONTROL=mode, TMPDIR=str(work / "results"))
            if mode in ("read-failure", "cleanup-failure"):
                command = "cat" if mode == "read-failure" else "rm"
                env["PATH"] = str(work / command) + os.pathsep + env["PATH"]
            completed = subprocess.run([ctest, "--output-on-failure"], cwd=work / "build",
                env=env, capture_output=True, text=True)
            expected_failure = mode != "success"
            if (completed.returncode != 0) != expected_failure:
                print(completed.stdout + completed.stderr, file=sys.stderr)
                raise AssertionError(f"{mode}: unexpected CTest exit {completed.returncode}")
            if mode in launcher_records:
                output = (completed.stdout + completed.stderr).splitlines()
                for message in ("FAIL: Darling launcher exited with status 9",
                                "Guest exit record: " + launcher_records[mode],
                                "FAIL: guest contract wrapper exited with status 1"):
                    if output.count(message) != 1:
                        raise AssertionError(f"{mode}: expected one {message!r} in {output}")
            print(f"PASS: wrapper control {mode} CTest exit={completed.returncode}")
    print(f"CONTRACT_RUNNER_RESULT controls={len(controls)} failures=0")


if __name__ == "__main__":
    main()
