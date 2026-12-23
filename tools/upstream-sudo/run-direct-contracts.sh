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
pam_dir=/opt/darling-pam-contracts
auth_dir=/opt/darling-sudo-auth
account_dir=/opt/darling-account-contracts
ownership_probe=/opt/darling-ownership-probe/ownership-persistence
sudo_guest=/opt/sudo-upstream/bin/sudo
active_policy="$DARLING_ROOT/opt/sudo-upstream/etc/sudoers"
[[ ! -e "$work" && ! -e "$DARLING_ROOT$policy_dir" && ! -e "$DARLING_ROOT$command_dir" ]]
for directory in "$policy_dir" "$command_dir" "$pam_dir" "$auth_dir" "$account_dir"; do
    [[ ! -e "$DARLING_ROOT$directory" && ! -L "$DARLING_ROOT$directory" ]]
done
mkdir -p "$work/bin" "$work/build/toolchain" "$work/logs" \
    "$work/results" "$root_work/policy-contracts/results" \
    "$root_work/command-contracts/results" "$root_work/pam-contracts/results" \
    "$root_work/account-contracts/results"
export DPREFIX="$work/prefix"
unset DARLING_NONROOT DARLING_ROOTLESS LD_LIBRARY_PATH LD_PRELOAD
started=false
policy_replaced=false
runtime_ready=false
runtime_failed=false
account_restored=false
pam_inputs_status=not-run
pam_inputs_recorded=false
policy_status=1
pam_observer_directory=
pam_observer_ready=false
pam_catalog_status=not-run
retain_backing_fixture=false
pam_publication_status=not-run
for name in direct-policy command-contracts pam-contracts sudo-authentication account-contracts pam-inputs pam-guest-metadata \
    pam-backing pam-mounted-declaration pam-writable-identity pam-writable-store-write pam-writable-store-resume \
    pam-writable-stat pam-writable-publication pam-published-store-write pam-published-store-resume \
    pam-installed-descriptor-metadata pam-mounted-declaration-restart pam-stopped-home-scope +    pam-mounted-home-scope-initial pam-mounted-home-scope-restart; do
    printf 'not-run\n' >"$root_work/results/$name.status"
done

assert_stopped() { sudo -n python3 "$recipe/runtime-stopped.py" "$DARLING_ROOT" "$launcher"; }
account_transaction() {
    local operation=$1
    local -a stage_arguments=()
    [[ $operation != apply ]] || stage_arguments=(--stage "$work/account-stage")
    sudo -n env GITHUB_ACTIONS="$GITHUB_ACTIONS" RUNNER_ENVIRONMENT="$RUNNER_ENVIRONMENT" \
        GITHUB_REPOSITORY="$GITHUB_REPOSITORY" RUNNER_TEMP="$RUNNER_TEMP" \
        DARLING_SRC="$DARLING_SRC" SUDO_SRC="$SUDO_SRC" DARLING_PREFIX="$DARLING_PREFIX" \
        INPUT_MANIFEST="$INPUT_MANIFEST" SUDO_DARLING_EXPERIMENT="$root_work" \
        python3 "$recipe/pam-contracts/install-account.py" "$operation" \
        --work "$root_work" --prefix "$DPREFIX" "${stage_arguments[@]}" \
        --transaction "$work/account-transaction" --source-sha "$GITHUB_SHA" \
        --run-id "$GITHUB_RUN_ID:$GITHUB_RUN_ATTEMPT"
}
pam_inputs() {
    # Tie the before/after content receipts to the exact installer objects.
    account_transaction verify >/dev/null || return
    local -a image_arguments=(--image "$policy_dir/command" --image "$policy_dir/denied-command"
        --image "$command_dir/command-contract" --image "$command_dir/command-probe")
    (( pam_build_status != 0 )) || image_arguments+=(--image "$pam_dir/pam-contract")
    (( auth_build_status != 0 )) || image_arguments+=(--image "$auth_dir/sudo-auth-contract" --image "$auth_dir/session-probe")
    (( account_build_status != 0 )) || image_arguments+=(--image "$account_dir/account-contract")
    sudo -n python3 "$recipe/pam-contracts/inputs.py" "$@" \
        --work "$root_work" --stage "$work/account-stage" --prefix "$DPREFIX" \
        --runtime-root "$DARLING_ROOT" --source-sha "$GITHUB_SHA" \
        --sudo-build "$BUILD_DIR" "${image_arguments[@]}"
}
restore_accounts() {
    if ! $account_restored && sudo -n test -f "$work/account-transaction/state.json"; then
        account_transaction restore >"$work/logs/pam-account-restore.log" 2>&1 || {
            local status=$?
            cat "$work/logs/pam-account-restore.log"
            return "$status"
        }
        cat "$work/logs/pam-account-restore.log"
        account_restored=true
    fi
}
start_guest() {
    local label=$1 status=0
    runtime_ready=false
    started=true
    "$recipe/contracts/run-contract.sh" "$launcher" /usr/bin/id \
        >"$work/logs/$label-startup.log" 2>&1 || status=$?
    cat "$work/logs/$label-startup.log"
    printf '%s\n' "$status" >"$root_work/results/direct-startup-$label.status"
    if (( status != 0 )); then
        runtime_failed=true
        return "$status"
    fi
    runtime_ready=true
}
stop_guest() {
    local label=$1 status=0
    timeout -s KILL 30 "$launcher" shutdown </dev/null \
        >"$work/logs/$label-shutdown.log" 2>&1 || status=$?
    cat "$work/logs/$label-shutdown.log"
    if (( status != 0 )); then
        runtime_failed=true
        return "$status"
    fi
    if ! assert_stopped; then
        runtime_failed=true
        return 1
    fi
    started=false
}
cleanup() {
    local status=$? shutdown=0 survivors=0 restore=0 runtime_status=0
    trap - EXIT
    if [[ ${pam_observer_directory:-} =~ ^/tmp/darling-pam-observer\.[[:alnum:]]{8}$ ]]; then
        local catalog="$pam_observer_directory/writable-catalog"
        if sudo -n test -d "$catalog" && sudo -n test ! -L "$catalog"; then
            sudo -n rm -f -- "$catalog/writable.json" "$catalog/generation.manifest" "$catalog/payloads.manifest" &&
                sudo -n rmdir -- "$catalog" ||
                printf 'The disposable writable catalog could not be removed.\n' >&2
        fi
        sudo -n rm -f -- "$pam_observer_directory/writable-observation" ||
            printf 'The disposable writable publication receipt could not be removed.\n' >&2
        sudo -n rm -f -- "$pam_observer_directory/observe" &&
            sudo -n rmdir -- "$pam_observer_directory" ||
            printf 'The disposable observer directory could not be removed.\n' >&2
    fi
    if $started; then
        timeout -s KILL 30 "$launcher" shutdown </dev/null >"$work/logs/shutdown.log" 2>&1 || shutdown=$?
        cat "$work/logs/shutdown.log"
    fi
    assert_stopped || survivors=$?
    # A snapshot is only half the check. If cleanup cannot verify it,
    # preserve a blocked result even when the snapshot succeeded.
    if $pam_inputs_recorded; then pam_inputs_status=blocked; fi
    if (( shutdown == 0 && survivors == 0 )); then
        if [[ "${retain_backing_fixture:-false}" == true ]] && ! remove_backing_files; then
            printf 'The stopped-prefix catalog controls could not be removed.\n' >&2
            status=1
        fi
        if $pam_inputs_recorded; then
            pam_inputs_status=0
            pam_inputs verify --receipt "$work/results/pam-inputs-before.json" \
                >"$work/results/pam-inputs-after.json" 2>"$work/logs/pam-inputs-after.log" || pam_inputs_status=$?
            cat "$work/logs/pam-inputs-after.log"
        fi
        restore_accounts || restore=$?
        if $policy_replaced; then
            sudo -n cp -a "$work/original-sudoers" "$active_policy" || restore=$?
        fi
        if (( restore == 0 )) && ! $runtime_failed; then
            printf 'runtime_stopped=true\n' >>"$GITHUB_OUTPUT"
        fi
    fi
    (( shutdown == 0 && survivors == 0 && restore == 0 )) || status=1
    if $runtime_failed; then status=1; fi
    [[ $pam_inputs_status == 0 ]] || status=1
    if ! $runtime_ready || $runtime_failed || (( shutdown != 0 || survivors != 0 || restore != 0 )); then
        runtime_status=1
    fi
    # Lifecycle/preparation integrity is independent of a suite's assertions.
    # A failing PAM or command case does not erase a complete policy result.
    printf '%s\n' "$runtime_status" >"$root_work/results/direct-runtime.status"
    printf '%s\n' "$pam_inputs_status" >"$root_work/results/pam-inputs.status"
    if (( policy_status == 0 && runtime_status == 0 )) && [[ $pam_inputs_status == 0 ]]; then
        printf 'policy_passed=true\n' >>"$GITHUB_OUTPUT"
    fi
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
# Real PAM uses only disposable guest accounts and the installed real modules.
pam_build_status=0
(
    compile "$recipe/pam-contracts/pam-contract.c" pam-contract -lpam -lutil
) >"$work/logs/pam-fixture-build.log" 2>&1 || pam_build_status=$?
cat "$work/logs/pam-fixture-build.log"
printf '%s\n' "$pam_build_status" >"$root_work/results/pam-fixture-build.status"
auth_build_status=0
(
    compile "$recipe/sudo-authentication/sudo-auth-contract.c" sudo-auth-contract -lutil &&
    compile "$recipe/sudo-authentication/session-probe.c" session-probe
) >"$work/logs/sudo-auth-build.log" 2>&1 || auth_build_status=$?
cat "$work/logs/sudo-auth-build.log"
printf '%s\n' "$auth_build_status" >"$root_work/results/sudo-auth-build.status"
account_build_status=0
(
    compile "$recipe/account-contracts/account-contract.c" account-contract \
        "$recipe/account-contracts/account-pam.c" "$recipe/account-contracts/installed-groups.c" "$recipe/account-contracts/account-directory.c" \
        "$recipe/account-contracts/account-reentrant.c" \
        "$recipe/credential-boundaries/installed-groups.c" \
        -framework CoreFoundation -framework OpenDirectory -lpam
) >"$work/logs/account-fixture-build.log" 2>&1 || account_build_status=$?
cat "$work/logs/account-fixture-build.log"
printf '%s\n' "$account_build_status" >"$root_work/results/account-fixture-build.status"

sudo -n install -d -o 0 -g 0 -m 0755 "$DARLING_ROOT$policy_dir" "$DARLING_ROOT$command_dir" \
    "$DARLING_ROOT$pam_dir" "$DARLING_ROOT$auth_dir" "$DARLING_ROOT$account_dir"
install_fixture() {
    local source=$1 destination=$2 mode=$3
    sudo -n install -o 0 -g 0 -m "$mode" "$source" "$DARLING_ROOT$destination" || return
    cmp "$source" "$DARLING_ROOT$destination"
}
if (( account_build_status == 0 )); then
    install_fixture "$work/bin/account-contract" "$account_dir/account-contract" 0755
fi
for name in command denied-command; do
    install_fixture "$work/bin/policy-command" "$policy_dir/$name" 0755
done
if (( pam_build_status == 0 )); then
    install_fixture "$work/bin/pam-contract" "$pam_dir/pam-contract" 4755
fi
if (( auth_build_status == 0 )); then
    install_fixture "$work/bin/sudo-auth-contract" "$auth_dir/sudo-auth-contract" 4755
    install_fixture "$work/bin/session-probe" "$auth_dir/session-probe" 0755
fi
install_fixture "$recipe/policy/check-policy.sh" "$policy_dir/check-policy.sh" 0755
for name in command-contract command-probe; do
    install_fixture "$work/bin/$name" "$command_dir/$name" 0755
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

build_pam_mount_observer() {
    local server="$DARLING_SRC/src/external/darlingserver" startup="$DARLING_SRC/src/startup"
    python3 -I -B "$recipe/pam_fixture_metadata.py" --write-live-account-header \
        "$work/build/pam-live-account-expectations.h" &&
    cc -std=gnu11 -D_GNU_SOURCE -DPAM_BACKING_OBSERVER -Wall -Wextra -Werror -I"$startup" \
        -c "$recipe/lifecycle/observe-mode.c" -o "$work/build/pam-observe-mode.o" &&
    cc -std=gnu11 -D_GNU_SOURCE -Wall -Wextra -Werror -I"$startup" \
        -c "$startup/launcher-server.c" -o "$work/build/pam-observe-server.o" &&
    c++ -std=c++17 -O1 -Wall -Wextra -Werror -I"$work/build" -I"$server/internal-include" -I"$server/include" -pthread \
        "$recipe/pam-contracts/inspect-backing.cpp" "$recipe/pam-contracts/inspect-writable.cpp" \
        "$recipe/pam-contracts/check-writable-store.cpp" "$server/src/filesystem-authority.cpp" \
        "$server/src/filesystem-path-context.cpp" "$server/src/filesystem-path-resolver.cpp" \
        "$work/build/pam-observe-mode.o" "$server/src/filesystem-records.cpp" \
        "$work/build/pam-observe-server.o" "$server/src/guest-metadata.cpp" "$server/src/startup-directories.cpp" \
        "$server/src/protected-installation.cpp" "$server/src/filesystem-object.cpp" \
        "$server/src/readable-object.cpp" "$server/src/utility.cpp" -lcrypto -o "$work/bin/pam-mount-observer"
}
stage_pam_mount_observer() {
    build_pam_mount_observer || return
    pam_observer_directory=$(sudo -n mktemp -d /tmp/darling-pam-observer.XXXXXXXX) || return
    [[ $pam_observer_directory =~ ^/tmp/darling-pam-observer\.[[:alnum:]]{8}$ ]] || return 1
    sudo -n install -o 0 -g 0 -m 0500 "$work/bin/pam-mount-observer" "$pam_observer_directory/observe" &&
        sudo -n cmp "$work/bin/pam-mount-observer" "$pam_observer_directory/observe"
}
pam_observer_status=0
stage_pam_mount_observer >"$work/logs/pam-mounted-declaration-build.log" 2>&1 || pam_observer_status=$?
if (( pam_observer_status != 0 )); then
    cat "$work/logs/pam-mounted-declaration-build.log" || :
    printf '%s\n' "$pam_observer_status" >"$root_work/results/pam-mounted-declaration.status" || :
fi

# Startup creates the original guest account files. All subsequent preparation
# and policy changes happen only after verified shutdown.
start_guest initialize
stop_guest initialize
# A fresh prefix must also restart before account files are changed. Retain
# this lifecycle prerequisite independently of the post-installation startup.
start_guest unmodified
stop_guest unmodified
pam_stage_status=0
python3 "$recipe/pam-contracts/prepare-account.py" --prefix "$DPREFIX" \
    --output "$work/account-stage" --uid 60010 --gid 60020 --include-sudo-service \
    >"$work/logs/pam-account-stage.log" 2>&1 || pam_stage_status=$?
cat "$work/logs/pam-account-stage.log"
if (( pam_stage_status == 0 )); then
    account_transaction apply >"$work/logs/pam-account-native-metadata.json" \
        2>"$work/logs/pam-account-install.log" || pam_stage_status=$?
    cat "$work/logs/pam-account-native-metadata.json" "$work/logs/pam-account-install.log"
fi
if (( pam_stage_status != 0 )); then
    # A partial installer failure must be restored before any further startup.
    restore_accounts
fi
printf '%s\n' "$pam_stage_status" >"$root_work/results/pam-account-stage.status"
if (( pam_stage_status == 0 )); then
    pam_inputs_status=0
    pam_inputs snapshot >"$work/results/pam-inputs-before.json" \
        2>"$work/logs/pam-inputs-before.log" || pam_inputs_status=$?
    cat "$work/logs/pam-inputs-before.log"
    (( pam_inputs_status != 0 )) || pam_inputs_recorded=true
fi
if (( pam_observer_status == 0 )) && $pam_inputs_recorded; then
    if account_transaction prepare-observation >/dev/null 2>"$work/logs/pam-mounted-declaration-prepare.log"; then
        pam_observer_ready=true
        pam_home_scope_status=0
        account_transaction prepare-home-scope >/dev/null 2>"$work/logs/pam-stopped-home-prepare.log" ||
            pam_home_scope_status=$?
        printf 'Direct PAM stopped home preparation: %s\n' "$pam_home_scope_status"
        printf '%s\n' "$pam_home_scope_status" >"$root_work/results/pam-stopped-home-scope.status" || :
        if (( pam_home_scope_status != 0 )); then cat "$work/logs/pam-stopped-home-prepare.log" || :; fi
    else
        pam_observer_status=$?
        cat "$work/logs/pam-mounted-declaration-prepare.log" || :
        printf '%s\n' "$pam_observer_status" >"$root_work/results/pam-mounted-declaration.status" || :
    fi
fi
run_suite() {
    local name=$1 project=$2 result_file=$3 status=0
    shift 3
    cmake -S "$recipe/$project" -B "$work/$name-ctest" \
        -DGUEST_RUNNER="$recipe/contracts/run-contract.sh;$launcher" "$@" \
        >"$work/logs/$name-configure.log" 2>&1 || status=$?
    cat "$work/logs/$name-configure.log"
    if (( status == 0 )); then
        ctest --test-dir "$work/$name-ctest" --verbose --output-on-failure --no-tests=error \
            --output-junit "$result_file" \
            >"$work/logs/$name-ctest.log" 2>&1 || status=$?
        cat "$work/logs/$name-ctest.log"
    fi
    printf '%s\n' "$status" >"$root_work/results/$name.status"
    return "$status"
}
compare_pam_metadata() {
    if ! python3 -IB "$recipe/pam_fixture_metadata.py" \
        "$work/results/pam-metadata-expected.txt" "$work/logs/pam-metadata.log"; then
        (( pam_metadata_status != 0 )) || pam_metadata_status=1
    fi
}
matched_ownership_probe() {
    local installed="$DARLING_ROOT$ownership_probe" built="$root_work/privilege-contracts/bin/ownership-persistence"
    [[ -f $installed && ! -L $installed &&
        $(stat -c '%u:%g:%a' "$installed") == 0:0:755 ]] && cmp -s "$built" "$installed"
}
check_writable_guest_stat() {
    local path=$1 log="$work/logs/pam-writable-stat.log" status=1
    if matched_ownership_probe; then
        if "$recipe/contracts/run-contract.sh" "$launcher" "$ownership_probe" \
            verify native-owner /unused "$path" "$host_uid" "$host_gid" "$host_uid" "$host_gid" \
            >"$log" 2>&1 &&
            [[ $(grep -Fxc 'OWNERSHIP_PERSISTENCE_RESULT case=native-owner phase=verify checks=13 failures=0' "$log") == 1 ]]; then
            status=0
        fi
    else
        printf 'The matched ordinary ownership probe is unavailable.\n' >"$log"
        status=not-run
    fi
    cat "$log" || status=1
    printf 'Direct PAM writable guest stat: %s\n' "$status"
    printf '%s\n' "$status" >"$root_work/results/pam-writable-stat.status" || :
}
observe_installed_pam_metadata() {
    local log="$work/logs/pam-installed-descriptor-metadata.log" status=not-run
    if matched_ownership_probe; then
        status=0
        "$recipe/contracts/run-contract.sh" "$launcher" "$ownership_probe" \
            installed-metadata "$host_uid" "$host_gid" "$@" >"$log" 2>&1 || status=$?
        local summary='^INSTALLED_METADATA_RESULT matched=([0-9]+) refused=([0-9]+) errors=([0-9]+)$' result
        result=$(grep -E "$summary" "$log") || :
        if (( status == 0 )) &&
            ! { [[ $result =~ $summary ]] &&
                (( BASH_REMATCH[1] > 0 && BASH_REMATCH[1] + BASH_REMATCH[2] == $# && BASH_REMATCH[3] == 0 )); }; then
            status=1
        fi
        grep -E "$summary|^INSTALLED_METADATA row=[0-9]+ result=[a-z-]+$" "$log" || :
    fi
    printf 'Direct PAM installed descriptor metadata observation: %s\n' "$status"
    printf '%s\n' "$status" >"$root_work/results/pam-installed-descriptor-metadata.status" || :
}
observe_mounted_account_catalog() {
    local directory=$1 log=$2 status=0
    timeout -s KILL 30 sudo -n "$pam_observer_directory/observe" \
        "$DPREFIX" /usr/bin/darlingserver "$host_uid" "$host_gid" --pam-backing "${directory##*/}" \
        "$GITHUB_SHA" "$GITHUB_RUN_ID:$GITHUB_RUN_ATTEMPT" </dev/null >"$log" 2>&1 || status=$?
    cat "$log" || status=1
    if (( status == 0 )) &&
        [[ $(grep -Fxc 'PAM_LIVE_CATALOG rows=10 upper_refusals=10 unlisted_refusals=1' "$log") != 1 ]]; then
        status=1
    fi
    return "$status"
}
report_mounted_home_scope() {
    local phase=$1 log=$2 catalog_status=$3 status=not-run
    if [[ $catalog_status == 0 ]]; then
        status=1
        if [[ $(grep -Fxc 'PAM_LIVE_HOME status=0' "$log") == 1 &&
              $(grep -Fxc 'Observed direct account filesystem: "overlay"' "$log") == 1 ]]; then
            status=0
        fi
    fi
    printf 'Direct PAM mounted home scope %s: %s\n' "$phase" "$status"
    printf '%s\n' "$status" >"$root_work/results/pam-mounted-home-scope-$phase.status" || :
}
run_direct_guest() {
    start_guest direct
    if [[ -n $backing_directory ]]; then
        local guest_directory="/${backing_directory##*/}"
        "$recipe/contracts/run-contract.sh" "$launcher" /bin/sh -ec '
            test "$(/usr/bin/id -u)" = "$2" && test "$(/usr/bin/id -ur)" = "$2" &&
                test "$(/usr/bin/id -g)" = "$3" && test "$(/usr/bin/id -gr)" = "$3" || exit 1
            IFS= read -r before <"$1/object"
            IFS= read -r control <"$1/control"
            test "$before" = before && test "$control" = before || exit 1
            printf "after\n" >"$1/object"
            IFS= read -r after <"$1/object"
            test "$after" = after
        ' backing-check "$guest_directory" "$host_uid" "$host_gid" \
            >"$work/logs/pam-backing.log" 2>&1 || backing_status=$?
        if (( backing_status == 0 )); then
            check_writable_guest_stat "$guest_directory/object"
        fi
        if (( backing_status == 0 )) && $pam_observer_ready; then
            local identity_status=not-run write_status=not-run resume_status=not-run
            pam_catalog_status=0
            observe_mounted_account_catalog "$backing_directory" "$work/logs/pam-mounted-declaration.log" ||
                pam_catalog_status=$?
            report_mounted_home_scope initial "$work/logs/pam-mounted-declaration.log" "$pam_catalog_status"
            printf 'Direct PAM mounted declaration: %s\n' "$pam_catalog_status"
            printf '%s\n' "$pam_catalog_status" >"$root_work/results/pam-mounted-declaration.status" || :
            if (( pam_catalog_status == 0 )); then
                identity_status=1
                if [[ $(grep -Fxc 'Ordinary mounted fixture identity: checked' "$work/logs/pam-mounted-declaration.log") == 1 ]]; then
                    identity_status=0
                fi
            fi
            printf 'Direct PAM writable identity: %s\n' "$identity_status"
            printf '%s\n' "$identity_status" >"$root_work/results/pam-writable-identity.status" || :
            if [[ $identity_status == 0 && $pam_publication_status == 0 ]] &&
                [[ $(grep -Fxc 'Observed direct account filesystem: "overlay"' "$work/logs/pam-mounted-declaration.log") == 1 ]]; then
                local store_status=0 store_log="$work/logs/pam-writable-store.log"
                timeout -s KILL 30 sudo -n "$pam_observer_directory/observe" \
                    "$DPREFIX" /usr/bin/darlingserver "$host_uid" "$host_gid" --pam-published-store "${guest_directory#/}" \
                    "$GITHUB_SHA" "$GITHUB_RUN_ID:$GITHUB_RUN_ATTEMPT" </dev/null >"$store_log" 2>&1 || store_status=$?
                cat "$store_log" || store_status=1
                if (( store_status != 0 )); then
                    printf 'Direct PAM writable store observer exited %s.\n' "$store_status" >&2
                fi
                write_status=1
                if [[ $(grep -Fxc 'Ordinary mounted fixture published store write: checked' "$store_log") == 1 ]]; then
                    write_status=0
                    resume_status=1
                    if (( store_status == 0 )) &&
                        [[ $(grep -Fxc 'Ordinary mounted fixture published store resume: checked' "$store_log") == 1 ]]; then
                        resume_status=0
                    fi
                fi
            fi
            printf 'Direct PAM published store write: %s\nDirect PAM published store resume: %s\n' "$write_status" "$resume_status"
            printf '%s\n' "$write_status" >"$root_work/results/pam-published-store-write.status" || :
            printf '%s\n' "$resume_status" >"$root_work/results/pam-published-store-resume.status" || :
        fi
    fi

    # The installer records native metadata only. Query the ordinary guest's view
    # before any PAM result is allowed to qualify these account fixtures.
    pam_metadata_status=$pam_stage_status
    if (( pam_metadata_status == 0 )); then
        python3 -IB - "$work/account-stage/manifest.json" "$work/results" "$recipe" <<'PY'
import json
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[3])
from pam_fixture_metadata import direct_stat_request
manifest = json.loads(Path(sys.argv[1]).read_text())
results = Path(sys.argv[2])
paths, expected = direct_stat_request(manifest)
(results / 'pam-metadata-paths.txt').write_text('\n'.join(paths) + '\n')
(results / 'pam-metadata-expected.txt').write_text(expected)
PY
        mapfile -t pam_metadata_paths <"$work/results/pam-metadata-paths.txt"
        "$recipe/contracts/run-contract.sh" "$launcher" /usr/bin/stat -f '%u:%g:%p %N' \
            "${pam_metadata_paths[@]}" >"$work/logs/pam-metadata.log" \
            2>"$work/logs/pam-metadata-stderr.log" || pam_metadata_status=$?
        cat "$work/logs/pam-metadata.log"
        cat "$work/logs/pam-metadata-stderr.log"
        compare_pam_metadata
        observe_installed_pam_metadata "${pam_metadata_paths[@]}"
    fi
    printf '%s\n' "$pam_metadata_status" >"$root_work/results/pam-guest-metadata.status"
    # These read-only cases use the ordinary caller and do not depend on the
    # independently failing privileged-entry or guest-ownership metadata gates.
    account_status=$account_build_status
    (( pam_stage_status == 0 )) || account_status=$pam_stage_status
    if (( account_status == 0 )); then
        run_suite account-contracts account-contracts "$root_work/account-contracts/results/ctest.xml" \
            -DACCOUNT_GUEST_BINARY="$account_dir/account-contract" \
            -DACCOUNT_CALLER_UID="$host_uid" -DACCOUNT_CALLER_GID="$host_gid" \
            -DACCOUNT_FIXTURE_USER=darling-sudo-test-auth -DACCOUNT_FIXTURE_UID=60010 \
            -DACCOUNT_FIXTURE_GID=60020 -DACCOUNT_UNKNOWN_UID=60013 \
            -DPAM_SERVICE=darling-sudo-test || account_status=$?
    else
        printf '%s\n' "$account_status" >"$root_work/results/account-contracts.status"
    fi
    pam_status=$pam_build_status
    (( pam_stage_status == 0 )) || pam_status=$pam_stage_status
    if (( pam_status == 0 )); then
        run_suite pam-contracts pam-contracts "$root_work/pam-contracts/results/ctest.xml" \
            -DPAM_GUEST_BINARY="$pam_dir/pam-contract" -DPAM_SERVICE=darling-sudo-test \
            -DPAM_FIXTURE_USER=darling-sudo-test-auth \
            -DPAM_CORRECT_PASSWORD_FILE="$pam_dir/correct-password" \
            -DPAM_WRONG_PASSWORD_FILE="$pam_dir/wrong-password" \
            -DPAM_DIRECT_DIAGNOSTICS=ON -DPAM_FIXTURE_ACCOUNTS=ON -DPAM_UTMPX_SESSION=ON || pam_status=$?
    else
        printf '%s\n' "$pam_status" >"$root_work/results/pam-contracts.status"
    fi
    policy_status=0
    run_suite direct-policy policy "$root_work/policy-contracts/results/ctest.xml" \
        -DGUEST_REAL_UID="$host_uid" -DGUEST_REAL_GID="$host_gid" || policy_status=$?
    command_status=0
    run_suite command-contracts command-contracts "$root_work/command-contracts/results/ctest.xml" \
        -DSUDO_GUEST_BINARY="$sudo_guest" \
        -DCOMMAND_CONTRACT_GUEST_BINARY="$command_dir/command-contract" \
        -DCOMMAND_PROBE_GUEST_BINARY="$command_dir/command-probe" || command_status=$?
    stop_guest direct
}

# Observe backing continuity independently of PAM, using disposable non-account files.
# Acquire the native descriptor while stopped and keep it out of the guest runner.
backing_directory=
prepare_backing_observation() {
    backing_directory=$(mktemp -d "$DPREFIX/.darling-backing.XXXXXXXX") || return
    backing_directory_identity=$(stat -c '%d:%i:%u:%g:%a' "$backing_directory") || return
    backing_object=$backing_directory/object
    backing_control=$backing_directory/control
    (umask 077; printf 'before\n' >"$backing_object" && printf 'before\n' >"$backing_control") || return
    exec {backing_fd}<"$backing_object" || return
    backing_pin=/proc/$$/fd/$backing_fd
    backing_identity=$(stat -Lc '%d:%i:%u:%g:%a:%h' "$backing_pin") || return
    backing_control_identity=$(stat -c '%d:%i:%u:%g:%a:%h' "$backing_control") || return
    local store_probe="$backing_directory/store-probe"
    (umask 077; mkdir -- "$store_probe" "$store_probe/root" "$store_probe/stage" "$store_probe/store" &&
        printf 'before\n' >"$store_probe/root/object" &&
        printf 'control\n' >"$store_probe/root/control") ||
        printf 'The stopped-prefix writable store probe could not be staged.\n' >&2
}
prepare_writable_publication() {
    local log="$work/logs/pam-writable-publication.log"
    pam_publication_status=0
    timeout -k 5 120 sudo -n /usr/bin/python3 -I -B "$recipe/pam-contracts/stage-writable-projection.py" \
        --observer-directory "$pam_observer_directory" --prefix "$DPREFIX" \
        --source "$GITHUB_SHA" --run "$GITHUB_RUN_ID:$GITHUB_RUN_ATTEMPT" --fixture "${backing_directory##*/}" \
        --uid "$host_uid" --gid "$host_gid" </dev/null >"$log" 2>&1 || pam_publication_status=$?
    cat "$log" || pam_publication_status=1
    printf 'Direct PAM protected writable publication: %s\n' "$pam_publication_status"
    printf '%s\n' "$pam_publication_status" >"$root_work/results/pam-writable-publication.status" || :
}
remove_backing_files() {
    [[ -d $backing_directory && ! -L $backing_directory &&
        -f $backing_object && ! -L $backing_object &&
        -f $backing_control && ! -L $backing_control ]] &&
        [[ $(stat -c '%d:%i:%u:%g:%a' "$backing_directory") == "$backing_directory_identity" &&
            $(stat -c '%d:%i:%u:%g:%a:%h' "$backing_object") == "$backing_identity" &&
            $(stat -c '%d:%i:%u:%g:%a:%h' "$backing_control") == "$backing_control_identity" ]] &&
        printf 'after\n' | cmp -s - "$backing_object" &&
        printf 'before\n' | cmp -s - "$backing_control" &&
        rm -- "$backing_object" "$backing_control" && rmdir -- "$backing_directory"
}
remove_writable_store_probe() {
    local probe="$backing_directory/store-probe" dir
    [[ -e $probe || -L $probe ]] || return 0
    for dir in "$probe" "$probe/root" "$probe/stage" "$probe/store"; do
        [[ -d $dir && ! -L $dir ]] || return 1
    done
    rm -f -- "$probe/root/object" "$probe/root/control" "$probe/store/records" &&
        rmdir -- "$probe/root" "$probe/stage" "$probe/store" "$probe"
}
backing_status=0
if (( pam_stage_status == 0 )); then
    prepare_backing_observation || backing_status=$?
fi
if (( pam_stage_status == 0 && backing_status == 0 )); then
    if $pam_observer_ready; then prepare_writable_publication {backing_fd}<&-; fi
    run_direct_guest {backing_fd}<&-
    if (( backing_status == 0 )); then
        if [[ -f $backing_object && ! -L $backing_object && -f $backing_control && ! -L $backing_control ]] &&
            [[ $backing_identity != "$backing_control_identity" ]] &&
            [[ $(stat -c '%d:%i:%u:%g:%a:%h' "$backing_object") == "$backing_identity" ]] &&
            [[ $(stat -c '%d:%i:%u:%g:%a:%h' "$backing_control") == "$backing_control_identity" ]] &&
            printf 'after\n' | cmp -s - "$backing_pin" &&
            printf 'before\n' | cmp -s - "$backing_control"; then
            printf 'Guest write reached the held native object; the sibling was unchanged.\n'
            if remove_writable_store_probe; then
                if [[ $pam_catalog_status == 0 ]] &&
                    [[ $(grep -Fxc 'Observed direct account filesystem: "overlay"' "$work/logs/pam-mounted-declaration.log") == 1 ]]; then
                    retain_backing_fixture=true
                else
                    remove_backing_files || backing_status=$?
                fi
            else
                printf 'The stopped-prefix writable store probe could not be removed.\n' >&2
                backing_status=1
                remove_backing_files || :
            fi
        else
            printf 'Guest backing observation disagreed with the stopped prefix.\n' >&2
            backing_status=1
        fi
    fi
    exec {backing_fd}<&-
    if ! cat "$work/logs/pam-backing.log"; then backing_status=1; fi
    printf 'Direct PAM backing observation on Linux %s: %s\n' "$(uname -r)" "$backing_status"
else
    if (( backing_status != 0 )); then
        if [[ -n ${backing_fd:-} ]]; then exec {backing_fd}<&-; fi
        printf 'The stopped-prefix backing observation could not be staged.\n' >&2
    fi
    backing_directory=
    run_direct_guest
fi
if (( pam_stage_status == 0 )); then
    printf '%s\n' "$backing_status" >"$root_work/results/pam-backing.status" ||
        printf 'The backing observation status could not be saved.\n' >&2
fi
# A separately generated authenticated policy is installed only after the
# policy/command profile has stopped. These cases directly invoke unchanged
# upstream sudo after the driver permanently drops its child caller identity.
auth_status=$auth_build_status
(( pam_stage_status == 0 )) || auth_status=$pam_stage_status
if (( auth_status == 0 )); then
    python3 "$recipe/sudo-authentication/prepare-policy.py" \
        --account-manifest "$work/account-stage/manifest.json" --output "$work/auth-policy" \
        --pam-service darling-sudo-test >"$work/logs/auth-policy-stage.log" 2>&1 || auth_status=$?
    cat "$work/logs/auth-policy-stage.log"
fi
if (( auth_status == 0 )); then
    sudo -n install -o 0 -g 0 -m 0440 "$work/auth-policy/sudoers" "$active_policy"
    pam_restart_catalog_status=not-run
    if $retain_backing_fixture; then
        pam_restart_catalog_status=0
        account_transaction verify >/dev/null 2>"$work/logs/pam-mounted-declaration-restart-native.log" ||
            pam_restart_catalog_status=$?
    fi
    start_guest authenticated
    if [[ $pam_restart_catalog_status == 0 ]]; then
        restart_catalog_log="$work/logs/pam-mounted-declaration-restart.log"
        observe_mounted_account_catalog "$backing_directory" "$restart_catalog_log" || pam_restart_catalog_status=$?
        if (( pam_restart_catalog_status == 0 )) &&
            [[ $(grep -Fxc 'Observed direct account filesystem: "overlay"' "$restart_catalog_log") != 1 ||
                $(grep -Fxc 'Ordinary mounted fixture identity: checked' "$restart_catalog_log") != 1 ]]; then
            pam_restart_catalog_status=1
        fi
    fi
    printf 'Direct PAM mounted declaration after restart: %s\n' "$pam_restart_catalog_status"
    report_mounted_home_scope restart "$work/logs/pam-mounted-declaration-restart.log" "$pam_restart_catalog_status"
    printf '%s\n' "$pam_restart_catalog_status" >"$root_work/results/pam-mounted-declaration-restart.status" || :
    run_suite sudo-authentication sudo-authentication "$root_work/pam-contracts/results/sudo-authentication.xml" \
        -DSUDO_GUEST_BINARY="$sudo_guest" \
        -DSUDO_AUTH_GUEST_BINARY="$auth_dir/sudo-auth-contract" \
        -DSUDO_AUTH_PROBE_GUEST_BINARY="$auth_dir/session-probe" \
        -DPAM_FIXTURE_USER=darling-sudo-test-auth -DPAM_FIXTURE_UID=60010 -DPAM_FIXTURE_GID=60020 \
        -DPAM_UNKNOWN_UID=60013 -DPAM_CORRECT_PASSWORD_FILE="$pam_dir/correct-password" \
        -DPAM_WRONG_PASSWORD_FILE="$pam_dir/wrong-password" || auth_status=$?
else
    printf '%s\n' "$auth_status" >"$root_work/results/sudo-authentication.status"
fi
(( policy_status == 0 && command_status == 0 && pam_status == 0 && auth_status == 0 && account_status == 0 && pam_metadata_status == 0 )) && [[ $pam_inputs_status == 0 ]]
