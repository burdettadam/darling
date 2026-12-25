# Direct sudo contract lifecycle and cleanup. Sourced by run-direct-contracts.sh.

# Use one profile selection for installation, startup and both observations.
native_private_accounts=false
if [[ ( ${GITHUB_REF:-} == refs/heads/work/sudo-managed-exec || ( ${GITHUB_REF:-} == refs/heads/work/sudo-exec-transaction && ${GITHUB_EVENT_NAME:-} == push ) ) ]]; then
    native_private_accounts=true
fi

assert_stopped() { sudo -n python3 "$recipe/runtime-stopped.py" "$DARLING_ROOT" "$launcher"; }
account_transaction() {
    local operation=$1
    local -a stage_arguments=()
    if [[ $operation == apply ]]; then
        stage_arguments=(--stage "$work/account-stage")
        if $native_private_accounts; then
            stage_arguments+=(--native-private)
        fi
    fi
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
# Disposable hosted direct profile only. Keep the registrations across both
# launcher lifetimes, and release them only after a verified shutdown.
account_registry=/run/darling-volumes
account_view=
register_direct_accounts() {
    local key owner leaf profile
    [[ $GITHUB_REPOSITORY == burdettadam/darling && $RUNNER_ENVIRONMENT == github-hosted &&
       $GITHUB_ACTIONS == true && $EUID != 0 && -z $account_view ]]
    assert_stopped
    account_transaction verify >/dev/null
    for owner in 60010 60011 60012; do
        if getent passwd "$owner" >/dev/null; then return 1; fi
    done
    if getent group 60020 >/dev/null; then return 1; fi
    key=$(stat -c '%u-%d-%i' "$DPREFIX")
    [[ $key =~ ^[1-9][0-9]*-[0-9]+-[0-9]+$ && ${key%%-*} == "$EUID" ]]
    sudo -n mkdir -m 0700 "$account_registry"
    account_view="$account_registry/$key"
    for leaf in homes pam accounts; do
        sudo -n mkdir -m 0700 "$account_view.$leaf"
        sudo -n mount -t tmpfs -o mode=0700,nodev,nosuid,noexec,size=16M tmpfs "$account_view.$leaf"
    done
    account_transaction register-public-accounts >/dev/null
    owner=60010
    for leaf in darling-sudo-test-auth darling-sudo-test-auth-locked darling-sudo-test-auth-shell; do
        sudo -n install -d -m 0700 -o "$owner" -g 60020 "$account_view.homes/$leaf"
        owner=$((owner+1))
    done
    # Pin the public test service independently of all guest and staged files.
    # Private account files remain outside these public mounts.
    for leaf in darling-sudo-test sudo; do
        profile="$account_view.pam/$leaf"
        python3 -IB -c 'import runpy, sys; sys.stdout.write(runpy.run_path(sys.argv[1])["SERVICE"])' \
            "$recipe/pam-contracts/prepare-account.py" | sudo -n tee "$profile" >/dev/null
        printf 'ae5fece6d00ed92a28f89a9da8829607a574e4ace2b6656d1f9966cc8fb5e0df  %s\n' "$profile" |
            sudo -n sha256sum --check --status -
        sudo -n chmod 0644 "$profile"
    done
    echo 'Registered three native homes, two public databases and two verified PAM services'
}
release_direct_accounts() {
    local path
    [[ -n $account_view ]] || return 0
    for path in "$account_view.homes" "$account_view.pam" "$account_view.accounts"; do
        if sudo -n mountpoint -q "$path"; then sudo -n umount "$path" || return 1; fi
        if sudo -n test -d "$path"; then sudo -n rmdir "$path" || return 1; fi
    done
    sudo -n rmdir "$account_registry" || return 1
    account_view=
}
start_guest() {
    local label=$1 status=0
    if [[ $label == direct && $native_private_accounts == true &&
          ${pam_inputs_recorded:-false} == true ]]; then
        register_direct_accounts
    fi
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
        release_direct_accounts || restore=$?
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
