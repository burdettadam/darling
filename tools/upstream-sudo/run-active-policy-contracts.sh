#!/bin/bash
# Unsafe active policies are tested only after the same candidate's positive profile.
set -euo pipefail
ulimit -c 0
[[ $# == 0 && ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]]
[[ ${GITHUB_REPOSITORY:-} == burdettadam/darling && $(id -u) != 0 ]]
: "${DARLING_SRC:?Set the matching source}"
: "${SUDO_DARLING_EXPERIMENT:?Set the isolated work directory}"
[[ ${DARLING_ROOT:-} == /usr/libexec/darling ]]
recipe="$DARLING_SRC/tools/upstream-sudo"
root_work="$SUDO_DARLING_EXPERIMENT"
work="$root_work/active-policy"
launcher=${DARLING_LAUNCHER:-/usr/bin/darling}
active_policy="$DARLING_ROOT/opt/sudo-upstream/etc/sudoers"
fixtures="$root_work/direct-contracts/policy-fixtures"
[[ ! -e "$work" && $(cat "$root_work/results/direct-policy.status") == 0 ]]
mkdir -p "$work/results"
unset DARLING_NONROOT DARLING_ROOTLESS LD_LIBRARY_PATH LD_PRELOAD
started=false
changed=false
assert_stopped() { sudo -n python3 "$recipe/runtime-stopped.py" "$DARLING_ROOT" "$launcher"; }
stop_prefix() {
    local shutdown=0 survivors=0
    if $started; then
        timeout -s KILL 30 "$launcher" shutdown </dev/null >"$work/shutdown.log" 2>&1 || shutdown=$?
        cat "$work/shutdown.log"
    fi
    assert_stopped || survivors=$?
    if (( shutdown == 0 && survivors == 0 )); then
        started=false
        return 0
    fi
    return 1
}
cleanup() {
    local status=$? stopped=0 restore=0
    trap - EXIT
    stop_prefix || stopped=$?
    if (( stopped == 0 )); then
        if $changed; then
            sudo -n cp -a "$work/original-sudoers" "$active_policy" || restore=$?
        fi
        printf 'runtime_stopped=true\n' >>"$GITHUB_OUTPUT"
    fi
    (( stopped == 0 && restore == 0 )) || status=1
    printf '%s\n' "$status" >"$root_work/results/direct-active-policy.status"
    exit "$status"
}
trap cleanup EXIT
assert_stopped
sudo -n cp -a "$active_policy" "$work/original-sudoers"
host_uid=$(id -u)
host_gid=$(id -g)
failures=0
for profile in active-wrong-owner active-wrong-mode active-invalid-policy; do
    assert_stopped
    name=${profile#active-}
    [[ $name != invalid-policy ]] || name=invalid
    owner=0 group=0 mode=0440
    if [[ $profile == active-wrong-owner ]]; then owner=$host_uid; group=$host_gid; fi
    if [[ $profile == active-wrong-mode ]]; then mode=0666; fi
    changed=true
    sudo -n install -o "$owner" -g "$group" -m "$mode" "$fixtures/$name.sudoers" "$active_policy"
    [[ $(stat -c '%u:%g:%a' "$active_policy") == "$owner:$group:${mode#0}" ]]
    export DPREFIX="$work/$profile/prefix"
    mkdir -p "$work/$profile"
    status=0
    started=true
    "$recipe/contracts/run-contract.sh" "$launcher" /usr/bin/id \
        >"$work/$profile/startup.log" 2>&1 || status=$?
    cat "$work/$profile/startup.log"
    if (( status == 0 )); then
        cmake -S "$recipe/policy" -B "$work/$profile/ctest" \
            -DGUEST_RUNNER="$recipe/contracts/run-contract.sh;$launcher" \
            -DGUEST_REAL_UID="$host_uid" -DGUEST_REAL_GID="$host_gid" \
            -DPOLICY_PROFILE="$profile" >"$work/$profile/configure.log" 2>&1 || status=$?
        cat "$work/$profile/configure.log"
        if (( status == 0 )); then
            ctest --test-dir "$work/$profile/ctest" --verbose --output-on-failure --no-tests=error \
                --output-junit "$work/$profile/ctest.xml" \
                >"$work/$profile/ctest.log" 2>&1 || status=$?
            cat "$work/$profile/ctest.log"
        fi
    fi
    printf '%s\n' "$status" >"$work/$profile/status"
    (( status == 0 )) || failures=$((failures + 1))
    # A failed shutdown prevents all further mutation of the installed fixture.
    stop_prefix || exit 1
done
python3 - "$work" <<'PY'
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
work = Path(sys.argv[1])
combined = ET.Element('testsuites')
for name in ('active-wrong-owner', 'active-wrong-mode', 'active-invalid-policy'):
    path = work / name / 'ctest.xml'
    if path.exists():
        combined.append(ET.parse(path).getroot())
ET.ElementTree(combined).write(work / 'results/ctest.xml', encoding='unicode')
PY
(( failures == 0 ))
