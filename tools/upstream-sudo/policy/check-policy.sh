#!/bin/sh
# Each negative case first proves that the same direct sudo can execute a command.
set -eu
export LC_ALL=C
fail() { printf 'FAIL: %s\n' "$*" >&2; exit 1; }
[ "$#" -eq 6 ] || [ "$#" -eq 7 ] || fail 'usage: check-policy.sh CASE SUDO VISUDO FIXTURE_DIR UID GID [ACTIVE_POLICY]'
test_case=$1 sudo=$2 visudo=$3 fixtures=$4 ordinary_uid=$5 ordinary_gid=$6
active_policy=${7:-/opt/sudo-upstream/etc/sudoers}
case "$test_case" in
    direct-root|valid-policy|invalid-policy|wrong-owner|wrong-mode|deny-command|deny-argument|deny-runas-user|deny-runas-group|list-allowed|list-denied|active-invalid-policy|active-wrong-owner|active-wrong-mode) ;;
    *) fail 'unknown policy case' ;;
esac
case "$sudo:$visudo:$fixtures" in /*:/*:/*) ;; *) fail 'absolute guest paths are required' ;; esac
case "$ordinary_uid:$ordinary_gid" in *[!0-9:]*|:*|*:) fail 'invalid ordinary identity' ;; esac
[ "$ordinary_uid" -gt 0 ] && [ "$ordinary_gid" -gt 0 ] || fail 'the caller must be an ordinary guest'
command="$fixtures/command"
[ -x "$command" ] && [ -x "$fixtures/denied-command" ] || fail 'missing policy command fixtures'

# The host removes these files only after bounded guest shutdown.
work=$(mktemp -d "${TMPDIR:-/tmp}/darling-sudo-policy.XXXXXXXX") || fail 'cannot create result directory'
printf 'POLICY_CASE name=%s results=%s authentication=unqualified\n' "$test_case" "$work"
run() {
    status=0
    "$@" >"$work/output" 2>&1 || status=$?
    output=$(cat "$work/output") || fail 'cannot read command result'
    printf '%s\n' "$output"
    # Entry failures precede policy evaluation. Match the complete diagnostic
    # so any command receipt still goes through the normal assertions.
    if [ "$1" = "$sudo" ] && [ "$status" -eq 1 ]; then
        case "$output" in
            'Failed to complete exec transition with darlingserver')
                fail 'Darling reported an exec transition failure during the sudo invocation' ;;
            "sudo: /etc/sudo.conf is owned by uid $ordinary_uid, should be 0
sudo: $sudo must be owned by uid 0 and have the setuid bit set")
                fail 'upstream sudo rejected configuration and executable ownership' ;;
            "sudo: $sudo must be owned by uid 0 and have the setuid bit set")
                fail 'upstream sudo rejected its executable ownership or setuid mode' ;;
        esac
    fi
}
run "$command" caller
[ "$status" -eq 0 ] && [ "$output" = "POLICY_COMMAND tag=caller ruid=$ordinary_uid euid=$ordinary_uid rgid=$ordinary_gid egid=$ordinary_gid" ] ||
    fail 'policy suite did not start as the recorded ordinary guest'

# These cases run in separately stopped and reseeded prefixes. They cannot run
# their own positive control against an intentionally unusable active policy.
# The acceptance collector must require the complete positive suite from the
# same recorded candidate before crediting any of these observations.
case "$test_case" in
    active-*)
        case "$active_policy" in /*) ;; *) fail 'an absolute active policy path is required' ;; esac
        run "$sudo" -k -n -u '#0' -g '#0' -- "$command" allowed
        [ "$status" -eq 1 ] || fail 'unsafe active policy did not return status 1'
        case "$output" in *POLICY_COMMAND*) fail 'unsafe active policy executed the command' ;; esac
        case "$test_case:$output" in
            active-invalid-policy:*"$active_policy:"*'syntax error'*) ;;
            active-wrong-owner:*"$active_policy is owned by uid $ordinary_uid, should be 0"*) ;;
            active-wrong-mode:*"$active_policy is world writable"*) ;;
            *) fail 'the expected active policy rejection was not reached' ;;
        esac
        printf 'SUDO_ACTIVE_POLICY_RESULT case=%s failures=0 positive_control=required authentication=unqualified\n' "$test_case"
        exit 0
        ;;
esac
run "$sudo" -k -n -u '#0' -g '#0' -- "$command" allowed
[ "$status" -eq 0 ] && [ "$output" = 'POLICY_COMMAND tag=allowed ruid=0 euid=0 rgid=0 egid=0' ] ||
    fail 'direct upstream sudo prerequisite did not execute with the requested identity'

check_visudo() {
    run "$sudo" -k -n -u '#0' -g '#0' -- "$visudo" -c -O -P -f "$fixtures/$1.sudoers"
}
deny() {
    [ "$status" -eq 1 ] || fail 'denied operation did not return the documented status 1'
    case "$output" in *POLICY_COMMAND*) fail 'denied command was executed' ;; esac
    case "$output" in *'not allowed to execute'*) ;; *) fail 'policy denial was not reached' ;; esac
}
case "$test_case" in
    direct-root) ;;
    valid-policy|invalid-policy|wrong-owner|wrong-mode)
        check_visudo valid
        [ "$status" -eq 0 ] || fail 'visudo positive control failed'
        case "$output" in *"$fixtures/valid.sudoers: parsed OK"*) ;; *) fail 'visudo positive receipt is missing' ;; esac
        if [ "$test_case" != valid-policy ]; then
            name=$test_case
            [ "$name" != invalid-policy ] || name=invalid
            check_visudo "$name"
            [ "$status" -eq 1 ] || fail 'invalid policy was not rejected with status 1'
            case "$test_case:$output" in
                invalid-policy:*"$fixtures/invalid.sudoers:"*'syntax error'*) ;;
                wrong-owner:*"$fixtures/wrong-owner.sudoers: wrong owner"*) ;;
                wrong-mode:*"$fixtures/wrong-mode.sudoers: bad permissions"*) ;;
                *) fail 'the expected visudo policy check was not reached' ;;
            esac
        fi
        ;;
    deny-command)
        run "$sudo" -k -n -u '#0' -g '#0' -- "$fixtures/denied-command" denied
        deny ;;
    deny-argument)
        run "$sudo" -k -n -u '#0' -g '#0' -- "$command" denied
        deny ;;
    deny-runas-user)
        run "$sudo" -k -n -u "#$ordinary_uid" -g '#0' -- "$command" allowed
        deny ;;
    deny-runas-group)
        run "$sudo" -k -n -u '#0' -g "#$ordinary_gid" -- "$command" allowed
        deny ;;
    list-allowed)
        run "$sudo" -n -l -u '#0' -g '#0' -- "$command" allowed
        [ "$status" -eq 0 ] || fail 'the permitted command was not listed'
        case "$output" in *"$command allowed"*) ;; *) fail 'allowed listing omitted its command' ;; esac
        ;;
    list-denied)
        run "$sudo" -n -l -u '#0' -g '#0' -- "$command" denied
        deny ;;
esac
printf 'SUDO_POLICY_RESULT case=%s failures=0 authentication=unqualified\n' "$test_case"
