# Read-only direct ownership observations. Sourced by run-direct-contracts.sh.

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
    local phase=$1 suffix= status=not-run
    shift
    case "$phase" in
        initial) ;;
        restart) suffix=-restart ;;
        *) return 2 ;;
    esac
    local -a options=()
    if [[ ${native_private_accounts:-false} == true ]]; then
        options+=(--direct-access)
    fi
    local log="$work/logs/pam-installed-descriptor-metadata$suffix.log"
    if matched_ownership_probe; then
        status=0
        "$recipe/contracts/run-contract.sh" "$launcher" "$ownership_probe" \
            installed-metadata "$host_uid" "$host_gid" "$@" >"$log" 2>&1 || status=$?
        # Preserve API agreement as a separate diagnostic from expected ownership.
        # Read all observations, including a probe that failed.
        local reader_status=0
        python3 -IB "$recipe/ownership_observations.py" "${options[@]}" \
            "$work/results/pam-metadata-expected.txt" "$log" \
            "$work/results/pam-installed-descriptor-comparison$suffix.json" || reader_status=$?
        if (( status == 0 && reader_status != 0 )); then status=$reader_status; fi
        cat "$log" || { (( status != 0 )) || status=1; }
    fi
    if (( ${#options[@]} )) && [[ $status != 0 ]]; then
        pam_metadata_status=1
        printf '1\n' >"$root_work/results/pam-guest-metadata.status"
    fi
    printf 'Direct PAM installed descriptor metadata observation (%s): %s\n' "$phase" "$status"
    printf '%s\n' "$status" >"$root_work/results/pam-installed-descriptor-metadata$suffix.status" || :
}
observe_mounted_account_catalog() {
    local directory=$1 log=$2 status=0
    timeout -s KILL 30 sudo -n "$pam_observer_directory/observe" \
        "$DPREFIX" /usr/bin/darlingserver "$host_uid" "$host_gid" --pam-backing "${directory##*/}" \
        "$GITHUB_SHA" "$GITHUB_RUN_ID:$GITHUB_RUN_ATTEMPT" </dev/null >"$log" 2>&1 || status=$?
    cat "$log" || status=1
    local scope=LIVE
    if [[ ${native_private_accounts:-false} == true ]]; then
        scope=OVERLAY
        [[ $(grep -Fxc 'PAM_NATIVE_VOLUMES registered=7 private=3' "$log") == 1 ]] || status=1
    fi
    if (( status == 0 )) &&
        [[ $(grep -Fxc "PAM_${scope}_CATALOG rows=10 upper_refusals=10 unlisted_refusals=1" "$log") != 1 ]]; then
        status=1
    fi
    return "$status"
}
report_mounted_home_scope() {
    local phase=$1 log=$2 catalog_status=$3 status=not-run
    if [[ $catalog_status == 0 ]]; then
        status=1
        local scope=LIVE
        if [[ ${native_private_accounts:-false} == true ]]; then scope=OVERLAY; fi
        if [[ $(grep -Fxc "PAM_${scope}_HOME status=0" "$log") == 1 &&
              $(grep -Fxc 'Observed direct account filesystem: "overlay"' "$log") == 1 ]]; then
            status=0
        fi
    fi
    printf 'Direct PAM mounted home scope %s: %s\n' "$phase" "$status"
    printf '%s\n' "$status" >"$root_work/results/pam-mounted-home-scope-$phase.status" || :
}


direct_restart_ownership_available() {
    (( pam_stage_status == 0 )) && {
        $retain_backing_fixture ||
            [[ -f "$work/results/pam-metadata-paths.txt" && -f "$work/results/pam-metadata-expected.txt" ]]
    }
}

prepare_direct_restart_ownership() {
    pam_restart_catalog_status=not-run
    if $retain_backing_fixture; then
        pam_restart_catalog_status=0
        account_transaction verify >/dev/null 2>"$work/logs/pam-mounted-declaration-restart-native.log" ||
            pam_restart_catalog_status=$?
    fi
}

observe_direct_restart_ownership() {
    # Reuse the exact independent fixture expectation after the verified stop
    # and restart. This observation does not depend on the PAM result.
    if [[ -f "$work/results/pam-metadata-paths.txt" && -f "$work/results/pam-metadata-expected.txt" ]]; then
        mapfile -t pam_metadata_paths <"$work/results/pam-metadata-paths.txt"
        observe_installed_pam_metadata restart "${pam_metadata_paths[@]}"
    fi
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
}
