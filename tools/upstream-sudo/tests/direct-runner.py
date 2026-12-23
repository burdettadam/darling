#!/usr/bin/env python3
"""Check the direct runner's actual cleanup functions using only synthetic host I/O."""
import argparse
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile


SETUP = r"""
set -euo pipefail
root_work=$CONTROL_WORK
work="$root_work/direct-contracts"
recipe="$root_work/recipe"
launcher="$root_work/synthetic-launcher"
active_policy="$root_work/runtime/sudoers"
DARLING_ROOT="$root_work/runtime"
DPREFIX="$work/prefix"
GITHUB_OUTPUT="$root_work/github-output"
started=false
policy_replaced=true
policy_status=0
runtime_ready=false
runtime_failed=false
account_restored=false
pam_inputs_status=0
pam_inputs_recorded=true
shutdown_calls=0
stopped_calls=0
"""

# These overrides exist only in this temporary test harness. The production
# script has no bypass switch, and none of its main installation/runtime body
# is sourced. Real lifecycle/cleanup function bodies remain unchanged.
SYNTHETIC = r"""
timeout() {
    [[ $# == 5 && $1 == -s && $2 == KILL && $3 == 30 && $4 == "$launcher" && $5 == shutdown ]] || return 96
    shutdown_calls=$((shutdown_calls + 1))
    printf 'shutdown:%s\n' "$shutdown_calls" >>"$CONTROL_TRACE"
    if [[ $CONTROL_CASE == cleanup-stop-failure ]]; then return 17; fi
    if [[ $CONTROL_CASE == failed-stop-retry && $shutdown_calls == 1 ]]; then return 17; fi
}
assert_stopped() {
    stopped_calls=$((stopped_calls + 1))
    printf 'stopped-check:%s\n' "$stopped_calls" >>"$CONTROL_TRACE"
    if [[ $CONTROL_CASE == failed-survivor-retry && $stopped_calls == 1 ]]; then return 19; fi
}
account_transaction() {
    [[ $# == 1 && $1 == restore ]] || return 96
    printf 'account-restore\n' >>"$CONTROL_TRACE"
    if [[ $CONTROL_CASE == account-restore-failure ]]; then return 29; fi
    printf 'restored\n' >"$work/accounts-restored"
}
pam_inputs() {
    [[ $# == 3 && $1 == verify && $2 == --receipt && $3 == "$work/results/pam-inputs-before.json" ]] || return 96
    printf 'pam-verify\n' >>"$CONTROL_TRACE"
    if [[ $CONTROL_CASE == pam-drift ]]; then
        printf '{"verified":false}\n'
        return 31
    fi
    printf '{"verified":true}\n'
}
sudo() {
    [[ $# -gt 0 && $1 == -n ]] || return 96
    shift
    if [[ $# == 3 && $1 == test && $2 == -f && $3 == "$work/account-transaction/state.json" ]]; then
        [[ -f "$3" ]]
    elif [[ $# == 4 && $1 == cp && $2 == -a && $3 == "$work/original-sudoers" && $4 == "$active_policy" ]]; then
        printf 'policy-restore\n' >>"$CONTROL_TRACE"
        if [[ $CONTROL_CASE == policy-restore-failure ]]; then return 37; fi
        command cp -a -- "$3" "$4"
    else
        printf 'unexpected synthetic privileged operation\n' >&2
        return 96
    fi
}
trap cleanup EXIT
case "$CONTROL_CASE" in
    failed-stop-retry|failed-survivor-retry)
        start_guest control
        observed_stop=0
        stop_guest deliberate || observed_stop=$?
        printf '%s\n' "$observed_stop" >"$work/observed-stop.status"
        ;;
    failed-initialize)
        pam_inputs_status=not-run
        pam_inputs_recorded=false
        start_guest initialize
        ;;
    failed-startup)
        # A failed later startup must invalidate an earlier ready state.
        runtime_ready=true
        observed_start=0
        start_guest deliberate || observed_start=$?
        printf '%s\n' "$observed_start" >"$work/observed-start.status"
        ;;
    policy-case-failure)
        start_guest control
        policy_status=1
        exit 41
        ;;
    *) start_guest control ;;
esac
# Deliberately discard an earlier failure here: cleanup must remember it.
exit 0
"""

STARTUP = r"""#!/bin/bash
set -euo pipefail
[[ $# == 2 && $1 == "$CONTROL_WORK/synthetic-launcher" && $2 == /usr/bin/id ]] || exit 96
printf 'startup\n' >>"$CONTROL_TRACE"
if [[ $CONTROL_CASE == failed-startup || $CONTROL_CASE == failed-initialize ]]; then exit 23; fi
"""


def functions_from(script):
    source = script.read_text(encoding="utf-8")
    if 'source "$recipe/direct-lifecycle.sh"\ntrap cleanup EXIT' not in source:
        raise ValueError("The direct runner does not install the shared lifecycle cleanup")
    functions = script.with_name("direct-lifecycle.sh").read_text(encoding="utf-8")
    for name in ("restore_accounts", "start_guest", "stop_guest", "cleanup"):
        if re.search(r"^" + name + r"\(\) \{", functions, re.MULTILINE) is None:
            raise ValueError("The direct runner function region is missing " + name)
    return functions


def check_case(bash, functions, root, case, changes):
    expected = {"exit": 0, "runtime": "0", "pam": "0", "shutdowns": 1, "stopped_checks": 1,
        "stopped_output": True, "policy_output": True, "accounts_restored": True, "policy_restored": True}
    expected.update(changes)
    case_root = root / case
    work = case_root / "direct-contracts"
    for relative in ("direct-contracts/logs", "direct-contracts/results", "direct-contracts/account-transaction",
            "results", "runtime", "recipe/contracts"):
        (case_root / relative).mkdir(parents=True, exist_ok=True)
    (work / "account-transaction/state.json").write_text('{"synthetic":true}\n')
    (work / "results/pam-inputs-before.json").write_text('{"synthetic":true}\n')
    (work / "original-sudoers").write_text("original synthetic policy\n")
    active = case_root / "runtime/sudoers"
    active.write_text("temporary synthetic policy\n")
    output = case_root / "github-output"
    output.touch()
    trace = case_root / "trace"
    trace.touch()
    startup = case_root / "recipe/contracts/run-contract.sh"
    startup.write_text(STARTUP)
    startup.chmod(0o755)
    launcher = case_root / "synthetic-launcher"
    launcher.write_text("#!/bin/sh\nprintf 'unexpected launcher execution\\n' >&2\nexit 96\n")
    launcher.chmod(0o755)
    harness = case_root / "control.sh"
    harness.write_text(SETUP + functions + SYNTHETIC)
    # No inherited BASH_ENV, function exports, launcher settings or credentials.
    environment = {"PATH": os.defpath, "CONTROL_CASE": case, "CONTROL_WORK": str(case_root),
        "CONTROL_TRACE": str(trace)}
    completed = subprocess.run([bash, str(harness)], cwd=case_root, env=environment,
        stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10)
    diagnostic = f"{case}: exit={completed.returncode}\n{completed.stdout}{completed.stderr}"
    assert completed.returncode == expected["exit"], diagnostic
    assert (case_root / "results/direct-runtime.status").read_text().strip() == expected["runtime"], diagnostic
    assert (case_root / "results/pam-inputs.status").read_text().strip() == expected["pam"], diagnostic
    flags = output.read_text().splitlines()
    assert flags.count("runtime_stopped=true") == int(expected["stopped_output"]), (diagnostic, flags)
    assert flags.count("policy_passed=true") == int(expected["policy_output"]), (diagnostic, flags)
    assert all(line in ("runtime_stopped=true", "policy_passed=true") for line in flags), (diagnostic, flags)
    assert (work / "accounts-restored").exists() == expected["accounts_restored"], diagnostic
    assert (active.read_text() == "original synthetic policy\n") == expected["policy_restored"], diagnostic
    events = trace.read_text().splitlines()
    assert events.count("startup") == 1, (diagnostic, events)
    assert sum(event.startswith("shutdown:") for event in events) == expected["shutdowns"], (diagnostic, events)
    assert sum(event.startswith("stopped-check:") for event in events) == expected["stopped_checks"], (diagnostic, events)
    if case == "cleanup-stop-failure":
        assert events[-2:] == ["shutdown:1", "stopped-check:1"] and "pam-verify" not in events, events
    elif case == "failed-initialize":
        assert "pam-verify" not in events and events[-2:] == ["account-restore", "policy-restore"], events
    else:
        assert events[-3:] == ["pam-verify", "account-restore", "policy-restore"], (diagnostic, events)
    if "stop_status" in expected:
        assert (work / "observed-stop.status").read_text().strip() == expected["stop_status"], diagnostic
    if case == "failed-startup":
        assert (work / "observed-start.status").read_text().strip() == "23", diagnostic
    print(f"PASS: direct runner control {case} exit={completed.returncode} runtime={expected['runtime']} pam_inputs={expected['pam']}")


def check_suite_boundaries(bash, runner, root):
    """Exercise the extracted sequencing without executing any guest program."""
    source = runner.read_text()
    if 'source "$recipe/direct-suites.sh"' not in source:
        raise ValueError("The direct runner does not source the suite owner")
    root.mkdir()
    (root / "results").mkdir()
    (root / "logs").mkdir()
    script = r"""
set -euo pipefail
root_work=$1
work=$root_work
recipe=$2
source "$recipe/direct-suites.sh"
launcher=ordinary-launcher
trace="$work/trace"
configure_status=7
test_status=8
cmake() { printf 'configure\n' >>"$trace"; return "$configure_status"; }
ctest() { printf 'test\n' >>"$trace"; return "$test_status"; }
code=0
run_suite configured fake "$work/unused.xml" || code=$?
[[ $code == 7 && $(cat "$work/results/configured.status") == 7 && $(cat "$trace") == configure ]]
configure_status=0
code=0
run_suite tested fake "$work/unused.xml" || code=$?
[[ $code == 8 && $(cat "$work/results/tested.status") == 8 ]]
[[ $(grep -c '^test$' "$trace") == 1 ]]
# Only the ordinary-account/PAM suites depend on account staging.
run_suite() {
    printf '%s\n' "$1" >>"$trace"
    case "$1" in
        account-contracts) code=19 ;;
        pam-contracts) code=0 ;;
        direct-policy) code=41 ;;
        command-contracts) code=0 ;;
        sudo-authentication) code=29 ;;
        *) return 97 ;;
    esac
    printf '%s\n' "$code" >"$root_work/results/$1.status"
    return "$code"
}
account_build_status=0
pam_build_status=0
pam_stage_status=11
account_dir=/account
pam_dir=/pam
auth_dir=/auth
command_dir=/command
sudo_guest=/sudo
host_uid=1000
host_gid=1000
auth_status=0
: >"$trace"
run_direct_account_contracts
run_direct_pam_contracts
run_direct_policy_contracts
run_direct_command_contracts
[[ $account_status == 11 && $pam_status == 11 && $policy_status == 41 && $command_status == 0 ]]
[[ $(cat "$trace") == $'direct-policy\ncommand-contracts' ]]
[[ $(cat "$root_work/results/account-contracts.status") == 11 && $(cat "$root_work/results/pam-contracts.status") == 11 ]]
pam_stage_status=0
: >"$trace"
run_direct_account_contracts
run_direct_pam_contracts
run_direct_policy_contracts
run_direct_command_contracts
run_direct_authentication_contracts
[[ $account_status == 19 && $pam_status == 0 && $policy_status == 41 && $command_status == 0 && $auth_status == 29 ]]
[[ $(cat "$trace") == $'account-contracts\npam-contracts\ndirect-policy\ncommand-contracts\nsudo-authentication' ]]
"""
    result = subprocess.run([bash, "-c", script, "suite-control", str(root),
                             str(runner.resolve().parent)], capture_output=True, text=True, timeout=10)
    if result.returncode:
        raise AssertionError("Direct suite control failed: " + result.stdout + result.stderr)
    print("DIRECT_SUITE_CONTROL_RESULT controls=4 failures=0 guest_executed=false")



def check_restart_boundaries(bash, runner, root):
    """Authentication setup failure must not erase independent ownership evidence."""
    root.mkdir()
    (root / "results").mkdir()
    (root / "logs").mkdir()
    script = r"""
set -euo pipefail
root_work=$1
work=$root_work
recipe=$2
source "$recipe/direct-lifecycle.sh"
source "$recipe/direct-ownership.sh"
trace="$work/trace"
retain_backing_fixture=false
pam_stage_status=0
start_status=0
start_guest() { printf 'start:%s\n' "$1" >>"$trace"; return "$start_status"; }
# Double the I/O boundaries, not ownership restart eligibility or sequencing.
prepare_direct_restart_ownership() { printf 'prepare\n' >>"$trace"; }
observe_direct_restart_ownership() { printf 'observe\n' >>"$trace"; }
run_direct_authentication_contracts() {
    printf 'authenticate\n' >>"$trace"
    auth_status=17
    printf '%s\n' "$auth_status" >"$root_work/results/sudo-authentication.status"
}
reset() { : >"$trace"; rm -f "$root_work/results/sudo-authentication.status"; }
# A healthy auth setup retains the established authenticated startup.
auth_status=0
reset
run_direct_restart
[[ $(cat "$trace") == $'prepare\nstart:authenticated\nobserve\nauthenticate' ]]
[[ $(cat "$root_work/results/sudo-authentication.status") == 17 ]]
# Missing account fixture: never start a new guest just to cover a blocked suite.
auth_status=29
reset
run_direct_restart
[[ ! -s "$trace" && $(cat "$root_work/results/sudo-authentication.status") == 29 ]]
# Staged ownership evidence is independent of the failed auth build.
printf '/fixture\n' >"$work/results/pam-metadata-paths.txt"
printf 'declared metadata\n' >"$work/results/pam-metadata-expected.txt"
reset
run_direct_restart
[[ $(cat "$trace") == $'prepare\nstart:ownership-restart\nobserve' ]]
[[ $(cat "$root_work/results/sudo-authentication.status") == 29 ]]
# The file pair cannot authorize a restart after failed staging.
pam_stage_status=31
reset
run_direct_restart
[[ ! -s "$trace" && $(cat "$root_work/results/sudo-authentication.status") == 29 ]]
# A failed startup must propagate without running the observer or auth.
pam_stage_status=0
start_status=23
reset
code=0
run_direct_restart || code=$?
[[ $code == 23 && $(cat "$trace") == $'prepare\nstart:ownership-restart' ]]
[[ ! -e "$root_work/results/sudo-authentication.status" ]]
# A retained mounted fixture is independent of the pathname receipt.
start_status=0
retain_backing_fixture=true
rm "$work/results/pam-metadata-paths.txt" "$work/results/pam-metadata-expected.txt"
reset
run_direct_restart
[[ $(cat "$trace") == $'prepare\nstart:ownership-restart\nobserve' ]]
[[ $(cat "$root_work/results/sudo-authentication.status") == 29 ]]
"""
    result = subprocess.run([bash, "-c", script, "restart-control", str(root),
                             str(runner.resolve().parent)], capture_output=True, text=True, timeout=10)
    if result.returncode:
        raise AssertionError("Direct restart control failed: " + result.stdout + result.stderr)
    print("DIRECT_RESTART_CONTROL_RESULT controls=6 failures=0 guest_executed=false")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runner-script", type=Path,
        default=Path(__file__).resolve().parents[1] / "run-direct-contracts.sh")
    args = parser.parse_args()
    bash = shutil.which("bash")
    if bash is None:
        parser.error("Bash is required for the direct runner host controls")
    functions = functions_from(args.runner_script)
    cases = {
        "success": {},
        "cleanup-stop-failure": {"exit": 1, "runtime": "1", "pam": "blocked",
            "accounts_restored": False, "policy_restored": False,
            "stopped_output": False, "policy_output": False},
        "failed-stop-retry": {"exit": 1, "runtime": "1", "shutdowns": 2, "stop_status": "17",
            "stopped_output": False, "policy_output": False},
        "failed-survivor-retry": {"exit": 1, "runtime": "1", "shutdowns": 2, "stopped_checks": 2,
            "stop_status": "1", "stopped_output": False, "policy_output": False},
        "failed-initialize": {"exit": 1, "runtime": "1", "pam": "not-run",
            "stopped_output": False, "policy_output": False},
        "failed-startup": {"exit": 1, "runtime": "1", "stopped_output": False, "policy_output": False},
        "account-restore-failure": {"exit": 1, "runtime": "1", "accounts_restored": False,
            "stopped_output": False, "policy_output": False},
        "policy-restore-failure": {"exit": 1, "runtime": "1", "policy_restored": False,
            "stopped_output": False, "policy_output": False},
        # Lifecycle may be complete while the independent PAM input gate fails.
        "pam-drift": {"exit": 1, "pam": "31", "policy_output": False},
        "policy-case-failure": {"exit": 41, "policy_output": False},
    }
    with tempfile.TemporaryDirectory(prefix="darling-direct-runner-") as directory:
        root = Path(directory)
        for case, expected in cases.items():
            check_case(bash, functions, root, case, expected)
        check_suite_boundaries(bash, args.runner_script, root / "suite-boundaries")
        check_restart_boundaries(bash, args.runner_script, root / "restart-boundaries")
    print(f"DIRECT_RUNNER_CONTROL_RESULT controls={len(cases)} failures=0 guest_executed=false")


if __name__ == "__main__":
    main()
