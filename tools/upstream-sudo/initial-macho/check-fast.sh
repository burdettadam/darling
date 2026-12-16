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

# Balance the longest suite across two workers. Run every group and retain
# each failure even if another suite on the same worker already failed.
(
    result=0
    check_suite linking server-startup/test-build.py NativeSubmissionLink NativeDeallocationLink || result=1
    check_suite returning initial-macho/test-returning-exec.py || result=1
    check_suite namespace erofs-backing/test-native-namespace-failure.py || result=1
    check_suite workflow composefs-backing/test-vm-contract.py -k test_managed_exec_ || result=1
    check_suite recovery composefs-backing/test-server-recovery.py \
        ServerRecovery.test_native_submission_proof_requires_exact_sources_objects_and_real_routes \
        ServerRecovery.test_native_reply_entry_accepts_only_the_exact_generated_helper_hop \
        ServerRecovery.test_shared_object_receipt_requires_matching_pairs || result=1
    exit "$result"
) >"$logs/transport" 2>&1 &
transport=$!
# The growing archive suite now takes about as long as a packing shard.
check_suite package-ownership tests/package-artifacts.py /usr/bin/dpkg-deb >"$logs/packages" 2>&1 &
packages=$!
check_suite packing-even composefs-backing/test-startup-contract.py --packing-even >"$logs/even" 2>&1 &
even=$!
check_suite packing-odd composefs-backing/test-startup-contract.py --packing-odd >"$logs/odd" 2>&1 &
odd=$!
check_suite loader initial-macho/tests.py >"$logs/loader" 2>&1 &
loader=$!

failed=0
for worker in "$transport" "$packages" "$even" "$odd" "$loader"; do
    wait "$worker" || failed=1
done
for group in transport packages even odd loader; do
    printf '\n%s (last 32 KiB)\n' "$group"
    tail -c 32768 "$logs/$group"
done
exit "$failed"
