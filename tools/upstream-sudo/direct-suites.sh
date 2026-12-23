# Direct test suite execution and status recording. Sourced by run-direct-contracts.sh.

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

run_direct_account_contracts() {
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
}

run_direct_pam_contracts() {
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
}

run_direct_policy_contracts() {
    policy_status=0
    run_suite direct-policy policy "$root_work/policy-contracts/results/ctest.xml" \
        -DGUEST_REAL_UID="$host_uid" -DGUEST_REAL_GID="$host_gid" || policy_status=$?
}

run_direct_command_contracts() {
    command_status=0
    run_suite command-contracts command-contracts "$root_work/command-contracts/results/ctest.xml" \
        -DSUDO_GUEST_BINARY="$sudo_guest" \
        -DCOMMAND_CONTRACT_GUEST_BINARY="$command_dir/command-contract" \
        -DCOMMAND_PROBE_GUEST_BINARY="$command_dir/command-probe" || command_status=$?
}

run_direct_authentication_contracts() {
    run_suite sudo-authentication sudo-authentication "$root_work/pam-contracts/results/sudo-authentication.xml" \
        -DSUDO_GUEST_BINARY="$sudo_guest" \
        -DSUDO_AUTH_GUEST_BINARY="$auth_dir/sudo-auth-contract" \
        -DSUDO_AUTH_PROBE_GUEST_BINARY="$auth_dir/session-probe" \
        -DPAM_FIXTURE_USER=darling-sudo-test-auth -DPAM_FIXTURE_UID=60010 -DPAM_FIXTURE_GID=60020 \
        -DPAM_UNKNOWN_UID=60013 -DPAM_CORRECT_PASSWORD_FILE="$pam_dir/correct-password" \
        -DPAM_WRONG_PASSWORD_FILE="$pam_dir/wrong-password" || auth_status=$?
}
