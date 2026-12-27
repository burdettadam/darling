#!/usr/bin/env python3
"""Native harness controls only: fake commands never qualify a Darling guest."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


CASES = ("direct-root", "valid-policy", "invalid-policy", "wrong-owner", "wrong-mode",
    "deny-command", "deny-argument", "deny-runas-user", "deny-runas-group",
    "list-allowed", "list-denied")


def execute(args, **kwargs):
    return subprocess.run(list(map(str, args)), capture_output=True, text=True, **kwargs)


def check(condition, message, result=None):
    if not condition:
        if result is not None:
            print(result.stdout + result.stderr, file=sys.stderr)
        raise AssertionError(message)


def main():
    cmake, ctest = sys.argv[1:]
    source = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="darling-policy-control-") as temporary:
        work = Path(temporary)
        result_dir = work / "results"
        result_dir.mkdir()
        generated = work / "generated"
        result = execute([sys.executable, source / "prepare-fixtures.py", "--output", generated,
            "--uid", "1001", "--gid", "1001", "--command-probe", "/opt/darling-command-contracts/command-probe"])
        check(result.returncode == 0, "fixture generation", result)
        manifest = json.loads((generated / "manifest.json").read_text())
        check(manifest["profile"] == "policy-only-no-authentication", "authentication claim")
        metadata = {entry["name"]: entry for entry in manifest["files"]}
        check(metadata["wrong-owner.sudoers"]["uid"] == 1001, "wrong-owner fixture")
        check(metadata["wrong-mode.sudoers"]["mode"] == "0666", "wrong-mode fixture")
        check(metadata["valid.sudoers"]["uid"] == 0 and metadata["valid.sudoers"]["mode"] == "0440", "valid fixture")
        original = (generated / "sudoers").read_bytes()
        result = execute([sys.executable, source / "prepare-fixtures.py", "--output", generated,
            "--uid", "1001", "--gid", "1001"])
        check(result.returncode != 0 and (generated / "sudoers").read_bytes() == original, "fixture reuse must fail without overwrite", result)
        for label, extra in (("root", ["--uid", "0"]), ("negative", ["--gid", "-1"]),
                ("path-injection", ["--guest-dir", "/opt/fixture, /bin/sh"]),
                ("parent-path", ["--guest-dir", "/opt/../fixture"])):
            result = execute([sys.executable, source / "prepare-fixtures.py", "--output", work / label,
                "--uid", "1001", "--gid", "1001", *extra])
            check(result.returncode != 0 and not (work / label).exists(), f"reject {label}", result)

        native_command = work / "native-command"
        result = execute([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
            source / "command.c", "-o", native_command])
        check(result.returncode == 0, "native command compile", result)
        result = execute([native_command, "caller"])
        expected = f"POLICY_COMMAND tag=caller ruid={os.getuid()} euid={os.geteuid()} rgid={os.getgid()} egid={os.getegid()}\n"
        check(result.returncode == 0 and result.stdout == expected, "native identity observation", result)
        result = execute([native_command, "invalid"])
        check(result.returncode == 2, "invalid command argument", result)

        fixtures = work / "fixtures"
        fixtures.mkdir()
        shutil.copyfile(source / "check-policy.sh", fixtures / "check-policy.sh")
        command = fixtures / "command"
        command.write_text('''#!/usr/bin/env python3
import os
uid = 0 if os.environ.get('POLICY_TEST_MODE') == 'caller-root' else 1001
print(f'POLICY_COMMAND tag=caller ruid={uid} euid={uid} rgid=1001 egid=1001')
''')
        command.chmod(0o755)
        shutil.copyfile(command, fixtures / "denied-command")
        (fixtures / "denied-command").chmod(0o755)
        fake_sudo = work / "sudo"
        fake_sudo.write_text('''#!/usr/bin/env python3
import os, sys
from pathlib import Path
args = sys.argv[1:]
mode = os.environ.get('POLICY_TEST_MODE', 'success')
target = args[args.index('--') + 1:]
listing = '-l' in args
root = args[args.index('-u') + 1] == '#0' and args[args.index('-g') + 1] == '#0'
if mode.startswith('active-'):
    profile = os.environ['POLICY_TEST_PROFILE']
    policy = '/opt/sudo-upstream/etc/sudoers'
    if mode == 'active-unrelated':
        policy = '/opt/sudo-upstream/etc/sudo.conf'
    reasons = {'active-invalid-policy': ':1:14: syntax error',
        'active-wrong-owner': ' is owned by uid 1001, should be 0',
        'active-wrong-mode': ' is world writable'}
    if mode == 'active-module':
        print('sudo: unable to initialize policy plugin')
    else:
        print(policy + reasons[profile])
    if mode == 'active-executed':
        print('POLICY_COMMAND tag=allowed ruid=0 euid=0 rgid=0 egid=0')
    sys.exit(0 if mode == 'active-accepted' else 1)
if target[0].endswith('/visudo'):
    policy = Path(target[-1])
    if mode == 'visudo-module-error':
        print('sudo: unable to initialize policy plugin')
        sys.exit(1)
    if policy.name == 'valid.sudoers':
        print(f'{policy}: parsed OK')
        sys.exit(1 if mode == 'visudo-valid-failure' else 0)
    reason = {'invalid.sudoers': '1: syntax error',
        'wrong-owner.sudoers': 'wrong owner (uid, gid) should be (0, 0)',
        'wrong-mode.sudoers': 'bad permissions, should be mode 0440'}[policy.name]
    if mode == 'visudo-wrong-reason':
        reason = 'Permission denied'
    print(f'{policy}: {reason}')
    sys.exit(0 if mode == 'visudo-rejection-success' else 1)
allowed = Path(target[0]).name == 'command' and target[1:] == ['allowed'] and root
if allowed:
    if mode in ('loader-refusal', 'loader-mixed', 'loader-wrong-status'):
        print('Failed to complete exec transition with darlingserver')
        if mode == 'loader-mixed':
            print('POLICY_COMMAND tag=allowed ruid=0 euid=0 rgid=0 egid=0')
        sys.exit(2 if mode == 'loader-wrong-status' else 1)
    if mode in ('sudo-refusal', 'sudo-other-path', 'sudo-config', 'sudo-config-mixed', 'sudo-config-other'):
        path = '/other/sudo' if mode == 'sudo-other-path' else sys.argv[0]
        if mode.startswith('sudo-config'):
            owner = 1002 if mode == 'sudo-config-other' else 1001
            print(f'sudo: /etc/sudo.conf is owned by uid {owner}, should be 0')
        print(f'sudo: {path} must be owned by uid 0 and have the setuid bit set')
        if mode == 'sudo-config-mixed':
            print('POLICY_COMMAND tag=allowed ruid=0 euid=0 rgid=0 egid=0')
        sys.exit(1)
    if listing:
        print('wrong command' if mode == 'list-wrong-command' else ' '.join(target))
        sys.exit(0)
    if mode != 'baseline-no-receipt':
        euid = 1001 if mode == 'baseline-identity' else 0
        print(f'POLICY_COMMAND tag=allowed ruid=0 euid={euid} rgid=0 egid=0')
    if mode == 'baseline-extra-output':
        print('sudo: unrelated problem')
    sys.exit(1 if mode == 'baseline-status' else 0)
if mode == 'deny-command-output':
    print('POLICY_COMMAND tag=denied ruid=0 euid=0 rgid=0 egid=0')
if mode == 'deny-password':
    print('sudo: a password is required')
elif mode == 'deny-module':
    print('sudo: unable to initialize policy plugin')
elif mode != 'deny-no-diagnostic':
    print("Sorry, user fixture is not allowed to execute this command as root")
sys.exit(0 if mode == 'deny-success' else 127 if mode == 'deny-status' else 1)
''')
        fake_sudo.chmod(0o755)
        fake_runner = work / "runner"
        fake_runner.write_text('#!/bin/sh\nexec "$@"\n')
        fake_runner.chmod(0o755)
        build = work / "build"
        result = execute([cmake, "-S", source, "-B", build,
            f"-DGUEST_RUNNER={fake_runner}", f"-DGUEST_SUDO={fake_sudo}",
            f"-DGUEST_VISUDO={work / 'visudo'}", f"-DGUEST_POLICY_DIR={fixtures}",
            "-DGUEST_REAL_UID=1001", "-DGUEST_REAL_GID=1001"])
        check(result.returncode == 0, "CTest registration", result)
        env = dict(os.environ, POLICY_TEST_MODE="success", TMPDIR=str(result_dir))
        result = execute([ctest, "--output-on-failure"], cwd=build, env=env)
        check(result.returncode == 0 and "11 tests" in result.stdout, "all synthetic controls", result)
        print("PASS: all 11 synthetic policy cases and CTest registrations")
        failures = 0
        generic = "direct upstream sudo prerequisite did not execute with the requested identity"
        entry_failures = {
            "loader-refusal": "Darling reported an exec transition failure during the sudo invocation",
            "sudo-refusal": "upstream sudo rejected its executable ownership or setuid mode",
            "sudo-config": "upstream sudo rejected configuration and executable ownership",
            "sudo-config-mixed": generic, "sudo-config-other": generic,
            "loader-mixed": generic, "loader-wrong-status": generic, "sudo-other-path": generic,
        }
        for mode, case in (
            *((mode, "direct-root") for mode in entry_failures),
            ("caller-root", "direct-root"), ("baseline-status", "direct-root"),
            ("baseline-no-receipt", "direct-root"), ("baseline-identity", "direct-root"),
            ("baseline-extra-output", "direct-root"),
            ("visudo-module-error", "invalid-policy"), ("visudo-valid-failure", "invalid-policy"),
            ("visudo-wrong-reason", "wrong-owner"), ("visudo-rejection-success", "wrong-mode"),
            ("deny-password", "deny-command"), ("deny-module", "deny-command"),
            ("deny-status", "deny-command"), ("deny-command-output", "deny-command"),
            ("deny-success", "deny-argument"), ("deny-no-diagnostic", "deny-runas-user"),
            ("list-wrong-command", "list-allowed")):
            result = execute([ctest, "--output-on-failure", "-R", f"^guest-sudo-policy.{case}$"],
                cwd=build, env=dict(os.environ, POLICY_TEST_MODE=mode, TMPDIR=str(result_dir)))
            check(result.returncode != 0 and "FAIL:" in result.stdout, f"reject {mode}", result)
            if mode in entry_failures:
                check("FAIL: " + entry_failures[mode] in result.stdout, f"classify {mode}", result)
            failures += 1
            print(f"PASS: synthetic {mode} remains a failing CTest")
        for profile in ("active-invalid-policy", "active-wrong-owner", "active-wrong-mode"):
            active_build = work / profile
            result = execute([cmake, "-S", source, "-B", active_build,
                f"-DGUEST_RUNNER={fake_runner}", f"-DGUEST_SUDO={fake_sudo}",
                f"-DGUEST_VISUDO={work / 'visudo'}", f"-DGUEST_POLICY_DIR={fixtures}",
                "-DGUEST_REAL_UID=1001", "-DGUEST_REAL_GID=1001", f"-DPOLICY_PROFILE={profile}"])
            check(result.returncode == 0, f"register {profile}", result)
            for mode in ("active-correct", "active-unrelated", "active-module", "active-executed", "active-accepted"):
                result = execute([ctest, "--output-on-failure"], cwd=active_build,
                    env=dict(os.environ, POLICY_TEST_MODE=mode, POLICY_TEST_PROFILE=profile,
                        TMPDIR=str(result_dir)))
                should_pass = mode == "active-correct"
                check((result.returncode == 0) == should_pass, f"{profile} {mode}", result)
                if not should_pass:
                    check("FAIL:" in result.stdout, f"{profile} {mode} must report failure", result)
                    failures += 1
            print(f"PASS: synthetic {profile} and four false-positive controls")
    print(f"POLICY_RUNNER_CONTROL_RESULT cases=14 rejected={failures} failures=0 guest=unqualified")


if __name__ == "__main__":
    main()
