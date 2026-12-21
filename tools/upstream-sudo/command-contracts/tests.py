#!/usr/bin/env python3
"""Host controls for the command test driver, never Darling/sudo qualification."""
from pathlib import Path
import os
import subprocess
import tempfile


def main():
    source = Path(__file__).resolve().parent
    if os.getuid() == 0 or os.getgid() == 0:
        raise SystemExit("The command driver controls require an ordinary host user")
    with tempfile.TemporaryDirectory(prefix="darling-command-controls-") as directory:
        work = Path(directory)
        driver, probe = work / "driver", work / "probe"
        for name, output in (("command-contract", driver), ("command-probe", probe)):
            command = [os.environ.get("CC_FOR_BUILD", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                str(source / (name + ".c")), "-o", str(output)]
            if name == "command-contract" and os.uname().sysname != "Darwin":
                command.append("-lutil")
            subprocess.run(command, check=True, capture_output=True, text=True)

        facade = work / "sudo-control"
        # This process changes no IDs and authenticates nobody. It only lets the
        # real driver observe deterministic child behavior and deliberate errors.
        facade.write_text("""#!/usr/bin/env python3
import os, sys
mode = os.environ.get('COMMAND_CONTROL', 'forward')
arguments = sys.argv[sys.argv.index('--') + 1:]
os.environ['SUDO_UID'] = str(os.getuid())
os.environ['SUDO_GID'] = str(os.getgid())
os.environ['SUDO_USER'] = 'host-driver-control'
if mode != 'unfiltered-environment':
    os.environ.pop('DARLING_TEST_DROP', None)
if mode == 'no-marker':
    sys.exit(0)
if mode == 'wrong-exit':
    print('COMMAND_PROBE_RESULT case=exit failures=0')
    sys.exit(0)
if mode == 'diagnostic-failure':
    print('COMMAND_PROBE_RESULT case=argv failures=0')
    print('FAIL: intentional control failure')
    sys.exit(0)
if mode == 'no-terminal-input':
    with open(os.devnull, 'rb') as incoming:
        os.dup2(incoming.fileno(), 0)
if mode == 'bad-argument':
    arguments[-1] = 'changed'
if mode == 'bad-identity':
    arguments[2] = str(os.getuid() + 1)
os.execv(arguments[0], arguments)
""")
        facade.chmod(0o755)
        cases = [(case, "forward", True) for case in
            ("argv", "environment", "pipe", "pty", "exit", "signal", "signal-pty")]
        cases += [("signal-pty", "no-terminal-input", False),
            ("argv", "no-marker", False), ("exit", "wrong-exit", False),
            ("argv", "diagnostic-failure", False), ("argv", "bad-argument", False),
            ("argv", "bad-identity", False), ("environment", "unfiltered-environment", False)]
        for case, control, expected in cases:
            completed = subprocess.run([str(driver), str(facade), str(probe), case,
                str(os.getuid()), str(os.getgid())], capture_output=True, text=True, timeout=20,
                env=dict(os.environ, COMMAND_CONTROL=control))
            if (completed.returncode == 0) != expected:
                raise AssertionError(f"{case}/{control}:\n{completed.stdout}\n{completed.stderr}")
            if control == "no-terminal-input":
                if ("FAIL: command probe terminal execution supplies all three terminal descriptors"
                        not in completed.stdout or "COMMAND_SIGNAL_READY" in completed.stdout):
                    raise AssertionError(f"unexpected terminal failure: {completed.stdout}")
            if expected and f"COMMAND_CONTRACT_RESULT case={case}" not in completed.stdout:
                raise AssertionError(f"missing result receipt: {case}")
            print(f"PASS: host command-driver control {case}/{control}")
        print(f"COMMAND_DRIVER_CONTROL_RESULT controls={len(cases)} failures=0")


if __name__ == "__main__":
    main()
