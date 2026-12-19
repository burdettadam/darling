#!/bin/bash
# Background only the pinned checkout; publish its exit status atomically.
set -euo pipefail
dir=$1
batch=$2
[[ -d "$dir" && -f "$dir/start" && ! -e "$dir/status" ]]
export GIT_LFS_SKIP_SMUDGE=1
started=$SECONDS
rc=0
timeout -k 5s 600s bash -ec '
  python3 tools/configure-submodule-remotes.py
  bash tools/upstream-sudo/ci-checkout-submodules.sh "$1"
' checkout "$batch" || rc=$?
printf '%s\n' "$((SECONDS - started))" > "$dir/seconds"
printf '%s\n' "$rc" > "$dir/status.tmp"
mv "$dir/status.tmp" "$dir/status"
exit "$rc"
