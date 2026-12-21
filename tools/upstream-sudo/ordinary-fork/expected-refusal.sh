# run-contract.sh maps all launcher failures to 1. Check its final
# records even when the guest printed the diagnostic before a timeout.
expected_refusal() (
    log=$1 diagnostic=$2
    shift 2
    rc=0
    guest "$@" >"$log" 2>&1 || rc=$?
    test "$rc" = 1 && grep -qxF "$diagnostic" "$log" &&
        test "$(tail -n 3 "$log")" = "FAIL: Darling launcher exited with status 1
Guest exit record: 1
FAIL: guest contract wrapper exited with status 1" ||
        { cat "$log"; exit 1; }
)
