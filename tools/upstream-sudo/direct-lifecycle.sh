# Direct sudo contract lifecycle and cleanup. Sourced by run-direct-contracts.sh.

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


# Called only after the prior direct profile has stopped. Restart observation
# has its own prerequisites and never supplies a successful auth result.
run_direct_restart() {
    local label
    if (( auth_status == 0 )); then
        label=authenticated
    elif direct_restart_ownership_available; then
        label=ownership-restart
    else
        printf '%s\n' "$auth_status" >"$root_work/results/sudo-authentication.status"
        return
    fi

    prepare_direct_restart_ownership
    start_guest "$label" || return
    observe_direct_restart_ownership
    if (( auth_status == 0 )); then
        run_direct_authentication_contracts
    else
        printf '%s\n' "$auth_status" >"$root_work/results/sudo-authentication.status"
    fi
}
