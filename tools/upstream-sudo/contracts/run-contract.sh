#!/bin/sh
# Preserve both the launcher status and the guest program's exit status.
set -eu
if [ "$#" -lt 2 ]; then
    printf 'FAIL: usage: run-contract.sh LAUNCHER GUEST_PROGRAM [ARGUMENT ...]\n' >&2
    exit 2
fi
launcher=$1
shift
result_dir=$(mktemp -d)
result_dir=$(CDPATH= cd -- "$result_dir" && pwd)
finish() {
    status=$?
    trap - EXIT
    cleanup_status=0
    rm -rf -- "$result_dir" || cleanup_status=$?
    if [ "$status" -eq 0 ] && [ "$cleanup_status" -ne 0 ]; then
        status=$cleanup_status
    fi
    # CTest's required success marker can otherwise mask an unrelated nonzero
    # wrapper exit, such as a failed status-file read after the guest printed it.
    if [ "$status" -ne 0 ]; then
        printf 'FAIL: guest contract wrapper exited with status %s\n' "$status" >&2
    fi
    exit "$status"
}
trap finish EXIT
trap 'printf "FAIL: guest contract runner interrupted\n" >&2; exit 1' HUP INT TERM
launcher_status=0
timeout -s KILL "${GUEST_TEST_TIMEOUT:-60}" "$launcher" shell /bin/sh -c '
    status_file=$1
    shift
    "$@"
    status=$?
    printf "%s\n" "$status" > "$status_file"
    exit "$status"
' sh "/Volumes/SystemRoot$result_dir/status" "$@" </dev/null || launcher_status=$?
if [ "$launcher_status" -ne 0 ]; then
    printf 'FAIL: Darling launcher exited with status %s\n' "$launcher_status" >&2
    exit 1
fi
if [ ! -f "$result_dir/status" ]; then
    printf 'FAIL: guest did not write its exit status\n' >&2
    exit 1
fi
guest_status=$(cat "$result_dir/status")
if [ "$guest_status" != 0 ]; then
    printf 'FAIL: guest program exited with status %s\n' "$guest_status" >&2
    exit 1
fi
