#!/bin/bash
# Direct upstream sudo policy/command tests in their own disposable profile.
set -euo pipefail
ulimit -c 0
[[ $# == 0 && ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]]
[[ ${GITHUB_REPOSITORY:-} == burdettadam/darling && $(id -u) != 0 ]]
: "${DARLING_SRC:?Set the matching source}"
: "${SUDO_DARLING_EXPERIMENT:?Set the isolated work directory}"
: "${SIGNER:?Set the matching signer}"
[[ ${DARLING_ROOT:-} == /usr/libexec/darling && ${DARLING_PREFIX:-} == /usr ]]
recipe="$DARLING_SRC/tools/upstream-sudo"
root_work="$SUDO_DARLING_EXPERIMENT"
work="$root_work/direct-contracts"
launcher=${DARLING_LAUNCHER:-/usr/bin/darling}
policy_dir=/opt/darling-sudo-policy
command_dir=/opt/darling-command-contracts
sudo_guest=/opt/sudo-upstream/bin/sudo
active_policy="$DARLING_ROOT/opt/sudo-upstream/etc/sudoers"
[[ ! -e "$work" && ! -e "$DARLING_ROOT$policy_dir" && ! -e "$DARLING_ROOT$command_dir" ]]
mkdir -p "$work/bin" "$work/build/toolchain" "$work/logs" \
    "$root_work/policy-contracts/results" "$root_work/command-contracts/results"
export DPREFIX="$work/prefix"
unset DARLING_NONROOT DARLING_ROOTLESS LD_LIBRARY_PATH LD_PRELOAD
started=false
policy_replaced=false
for name in direct-policy command-contracts pam-contracts; do
    printf 'not-run\n' >"$root_work/results/$name.status"
done

assert_stopped() { sudo -n python3 "$recipe/runtime-stopped.py" "$DARLING_ROOT" "$launcher"; }
cleanup() {
    local status=$? shutdown=0 survivors=0 restore=0
    trap - EXIT
    if $started; then
        timeout -s KILL 30 "$launcher" shutdown </dev/null >"$work/logs/shutdown.log" 2>&1 || shutdown=$?
        cat "$work/logs/shutdown.log"
    fi
    assert_stopped || survivors=$?
    if (( shutdown == 0 && survivors == 0 )); then
        if $policy_replaced; then
            sudo -n cp -a "$work/original-sudoers" "$active_policy" || restore=$?
        fi
        printf 'runtime_stopped=true\n' >>"$GITHUB_OUTPUT"
    fi
    (( shutdown == 0 && survivors == 0 && restore == 0 )) || status=1
    printf '%s\n' "$status" >"$root_work/results/direct-runtime.status"
    exit "$status"
}
trap cleanup EXIT
assert_stopped
[[ -f "$active_policy" ]]
cmp "$STAGE_DIR/opt/sudo-upstream/bin/sudo" "$DARLING_ROOT$sudo_guest"
ln -s "$DARLING_ROOT/Library/Developer/DarlingCLT/usr/bin/ld" "$work/build/toolchain/ld"

compile() {
    local source=$1 output=$2
    shift 2
    BUILD_DIR="$work/build" "$recipe/darling-clang" -std=c11 -Wall -Wextra -Werror \
        "$source" -Wl,-syslibroot,"$DARLING_ROOT" "$@" -o "$work/bin/$output" || return
    "$SIGNER" "$work/bin/$output" || return
    file -E "$work/bin/$output"
}
compile "$recipe/policy/command.c" policy-command
compile "$recipe/command-contracts/command-contract.c" command-contract -lutil
compile "$recipe/command-contracts/command-probe.c" command-probe
# Compile the real PAM probe now, without supplying a host account or a fake
# success service. Its actual account/service fixture is a separate prerequisite.
pam_build_status=0
(
    compile "$recipe/pam-contracts/pam-contract.c" pam-contract -lpam
) >"$work/logs/pam-fixture-build.log" 2>&1 || pam_build_status=$?
cat "$work/logs/pam-fixture-build.log"
printf '%s\n' "$pam_build_status" >"$root_work/results/pam-fixture-build.status"
printf 'blocked\n' >"$root_work/results/pam-contracts.status"
printf 'Real guest PAM requires its disposable account and reviewed authentication/account/session service.\n'

sudo -n install -d -o 0 -g 0 -m 0755 "$DARLING_ROOT$policy_dir" "$DARLING_ROOT$command_dir"
for name in command denied-command; do
    sudo -n install -o 0 -g 0 -m 0755 "$work/bin/policy-command" "$DARLING_ROOT$policy_dir/$name"
    cmp "$work/bin/policy-command" "$DARLING_ROOT$policy_dir/$name"
done
sudo -n install -o 0 -g 0 -m 0755 "$recipe/policy/check-policy.sh" "$DARLING_ROOT$policy_dir/check-policy.sh"
for name in command-contract command-probe; do
    sudo -n install -o 0 -g 0 -m 0755 "$work/bin/$name" "$DARLING_ROOT$command_dir/$name"
    cmp "$work/bin/$name" "$DARLING_ROOT$command_dir/$name"
done
host_uid=$(id -u)
host_gid=$(id -g)
python3 "$recipe/policy/prepare-fixtures.py" --output "$work/policy-fixtures" \
    --uid "$host_uid" --gid "$host_gid" --command-probe "$command_dir/command-probe"
sudo -n cp -a "$active_policy" "$work/original-sudoers"
policy_replaced=true
python3 - "$work/policy-fixtures/manifest.json" >"$work/fixture-install.tsv" <<'PY'
import json, sys
for item in json.load(open(sys.argv[1]))['files']:
    print('\t'.join(str(item[key]) for key in ('name', 'uid', 'gid', 'mode')))
PY
while IFS=$'\t' read -r name uid gid mode; do
    destination="$DARLING_ROOT$policy_dir/$name"
    [[ $name != sudoers ]] || destination="$active_policy"
    sudo -n install -o "$uid" -g "$gid" -m "$mode" "$work/policy-fixtures/$name" "$destination"
    [[ $(stat -c '%u:%g:%a' "$destination") == "$uid:$gid:${mode#0}" ]]
done <"$work/fixture-install.tsv"
cat "$work/policy-fixtures/manifest.json"
sha256sum "$work/bin/"*

started=true
"$recipe/contracts/run-contract.sh" "$launcher" /usr/bin/id >"$work/logs/startup.log" 2>&1 || {
    status=$?
    cat "$work/logs/startup.log"
    exit "$status"
}
cat "$work/logs/startup.log"
run_suite() {
    local name=$1 project=$2 result_name=$3 status=0
    shift 3
    cmake -S "$recipe/$project" -B "$work/$name-ctest" \
        -DGUEST_RUNNER="$recipe/contracts/run-contract.sh;$launcher" "$@" \
        >"$work/logs/$name-configure.log" 2>&1 || status=$?
    cat "$work/logs/$name-configure.log"
    if (( status == 0 )); then
        ctest --test-dir "$work/$name-ctest" --verbose --output-on-failure --no-tests=error \
            --output-junit "$root_work/$result_name/results/ctest.xml" \
            >"$work/logs/$name-ctest.log" 2>&1 || status=$?
        cat "$work/logs/$name-ctest.log"
    fi
    printf '%s\n' "$status" >"$root_work/results/$name.status"
    return "$status"
}
policy_status=0
run_suite direct-policy policy policy-contracts \
    -DGUEST_REAL_UID="$host_uid" -DGUEST_REAL_GID="$host_gid" || policy_status=$?
command_status=0
run_suite command-contracts command-contracts command-contracts \
    -DSUDO_GUEST_BINARY="$sudo_guest" \
    -DCOMMAND_CONTRACT_GUEST_BINARY="$command_dir/command-contract" \
    -DCOMMAND_PROBE_GUEST_BINARY="$command_dir/command-probe" || command_status=$?
if (( policy_status == 0 )); then
    printf 'policy_passed=true\n' >>"$GITHUB_OUTPUT"
fi
# PAM remains an explicit missing gate, not a passing password-rejection case.
(( policy_status == 0 && command_status == 0 && pam_build_status == 0 ))
