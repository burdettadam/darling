#!/bin/sh
#
# This file is part of Darling.
#
# Darling is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Darling is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with Darling. If not, see <http://www.gnu.org/licenses/>.

# Host-only failure injection; pass the sudo_cli_host.c test executable.
# Usage: sh tests/sudo-identity.sh /absolute/path/to/host-adapter
# Identity setup failures must stop processing with an error and exit status 1.
# https://github.com/sudo-project/sudo/blob/cc856f0fc2ce40994cf699b246dee57e4fcbb5aa/src/exec.c
# https://github.com/sudo-project/sudo/blob/cc856f0fc2ce40994cf699b246dee57e4fcbb5aa/docs/sudo.man.in

if [ "$#" -ne 1 ] || [ ! -x "$1" ]; then
    echo "Usage: $0 /absolute/path/to/host-adapter" >&2
    exit 2
fi
case "$1" in
    /*) SUDO=$1 ;;
    *) echo "The host adapter path must be absolute." >&2; exit 2 ;;
esac

T=$(mktemp -d "${TMPDIR:-/tmp}/darling-sudo-identity.XXXXXX") || exit 2
trap 'rm -rf "$T"' 0
trap 'exit 2' HUP INT TERM
LC_ALL=C
export LC_ALL
unset DARLING_SUDO_TEST_FAIL_SETUID DARLING_SUDO_TEST_FAIL_SETGID
checks=0
fails=0

cat >"$T/command-probe" <<'EOF'
#!/bin/sh
: >"$1"
printf 'command executed\n'
EOF
chmod +x "$T/command-probe" || exit 2

check_failure() {
    name=$1; flag=$2; operation=$3; target_id=$4; shift 4
    rm -f "$T/ran"
    actual_output=$(/usr/bin/env "$flag=1" "$SUDO" "$@" 2>"$T/stderr"); actual_status=$?
    actual_error=$(cat "$T/stderr")
    printf 'Setting sudo %s ID %s failed: Operation not permitted\n' \
        "$operation" "$target_id" >"$T/expected-error"
    checks=$((checks + 1))
    if [ "$actual_status" -eq 1 ] && [ -z "$actual_output" ] &&
       [ ! -e "$T/ran" ] && cmp -s "$T/expected-error" "$T/stderr"; then
        printf 'PASS: %s\n' "$name"
    else
        fails=$((fails + 1))
        printf 'FAIL: %s (status %s, expected 1)\n' "$name" "$actual_status"
        printf '  output: <%s>\n  error: <%s>\n' "$actual_output" "$actual_error"
        [ ! -e "$T/ran" ] || printf '  command marker was created\n'
    fi
}

# The adapter exits with status 2 if a GID call follows a failed UID call,
# so each user failure case also verifies that group setup is skipped.
for operation in user group; do
    case "$operation" in
        user) flag=DARLING_SUDO_TEST_FAIL_SETUID; target_id=123 ;;
        group) flag=DARLING_SUDO_TEST_FAIL_SETGID; target_id=456 ;;
    esac
    check_failure "$operation ID failure stops execution" "$flag" "$operation" "$target_id" \
        -u 123 -g 456 "$T/command-probe" "$T/ran"
    check_failure "$operation ID failure stops command listing" "$flag" "$operation" "$target_id" \
        -u 123 -g 456 -l "$T/command-probe" "$T/ran"
    check_failure "$operation ID failure rejects a request without a command" "$flag" "$operation" "$target_id" \
        -u 123 -g 456
done

checks=$((checks + 1))
"$SUDO" -u 123 -g 456 >"$T/stdout" 2>"$T/stderr"
if [ "$?" -eq 0 ] && [ ! -s "$T/stdout" ] && [ ! -s "$T/stderr" ]; then
    printf 'PASS: successful identity setup without a command\n'
else
    fails=$((fails + 1))
    printf 'FAIL: successful identity setup without a command\n'
    cat "$T/stdout" "$T/stderr"
fi

printf '%s checks, %s failures\n' "$checks" "$fails"
[ "$fails" -eq 0 ]
