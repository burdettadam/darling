# run-contract.sh maps all launcher failures to 1. Check its final
# records even when the guest printed the diagnostic before a timeout.
expected_refusal() (
    exact=no
    if [ "$1" = --exact ]; then exact=yes; shift; fi
    log=$1 diagnostic=$2
    shift 2
    rc=0
    guest "$@" >"$log" 2>&1 || rc=$?
    trailer="FAIL: Darling launcher exited with status 1
Guest exit record: 1
FAIL: guest contract wrapper exited with status 1"
    test "$rc" = 1 || { cat "$log"; exit 1; }
    if [ "$exact" = yes ]; then
        printf '%s\n' "$diagnostic" "$trailer" | cmp -s - "$log"
    else
        grep -qxF "$diagnostic" "$log" && test "$(tail -n 3 "$log")" = "$trailer"
    fi || { cat "$log"; exit 1; }
)
