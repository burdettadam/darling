#!/usr/bin/env bash
# Root checkout only. Keep the groups independent of submodules and the VM.
set -euo pipefail
cd "$(dirname "$0")/.."
logs=$(mktemp -d)
trap 'rm -rf "$logs"' EXIT

check_suite() {
    local name=$1
    shift
    printf 'Running %s\n' "$name"
    timeout -k 5s 90s python3 -I -B "$@"
}

# Overlap the two longest suites. Always join all groups and keep failures.
(
    check_suite returning initial-macho/test-returning-exec.py
    check_suite namespace erofs-backing/test-native-namespace-failure.py
    check_suite workflow composefs-backing/test-vm-contract.py -k test_managed_exec_
    check_suite recovery composefs-backing/test-server-recovery.py \
        ServerRecovery.test_native_submission_proof_requires_exact_sources_objects_and_real_routes \
        ServerRecovery.test_native_reply_entry_accepts_only_the_exact_generated_helper_hop \
        ServerRecovery.test_shared_object_receipt_requires_matching_pairs
) >"$logs/transport" 2>&1 &
transport=$!
check_suite linking server-startup/test-build.py NativeSubmissionLink NativeDeallocationLink \
    >"$logs/linking" 2>&1 &
linking=$!
check_suite packing composefs-backing/test-startup-contract.py ExactDetailCompaction \
    >"$logs/packing" 2>&1 &
packing=$!
check_suite loader initial-macho/tests.py >"$logs/loader" 2>&1 &
loader=$!

failed=0
for worker in "$transport" "$linking" "$packing" "$loader"; do
    wait "$worker" || failed=1
done
for group in transport linking packing loader; do
    printf '\n%s (last 32 KiB)\n' "$group"
    tail -c 32768 "$logs/$group"
done
exit "$failed"
