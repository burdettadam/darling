#!/bin/bash
# Materialize only pinned Git trees. LFS is deliberately handled by the caller.
set -euo pipefail
batch="${1:-6}"
case "$batch" in 1|3|6) ;; *) exit 64 ;; esac
[[ "${GIT_LFS_SKIP_SMUDGE:-}" == 1 ]]
# Bound idle HTTP transfers and each top-level recursive checkout. The
# workflow also has an overall source deadline. Never retry non-network errors.
export GIT_HTTP_LOW_SPEED_LIMIT=1 GIT_HTTP_LOW_SPEED_TIME=45
checkout_module() (
    local path=$1 errors delay rc
    local -a retry=()
    errors=$(mktemp)
    trap 'rm -f "$errors"' EXIT
    for delay in 3 9 0; do
        if timeout -k 5s 150s git --literal-pathspecs submodule update --init --recursive --depth 1 --jobs 1 \
            "${retry[@]}" -- "$path" 2>"$errors"; then
            cat "$errors" >&2
            return 0
        else
            rc=$?
        fi
        cat "$errors" >&2
        if (( delay == 0 )) || { [[ "$rc" != 124 ]] &&
            ! grep -Eiq 'Could not resolve host: github.com|Connection timed out|Operation timed out|Failed to connect to github\.com|Operation too slow|Connection reset by peer|HTTP (502|503|504)' "$errors"; }; then
            return "$rc"
        fi
        printf 'Retrying pinned submodule %s after transport failure in %ss\n' "$path" "$delay" >&2
        # A failed initial checkout can leave a pinned HEAD but no worktree.
        # The callers use an isolated fresh checkout and verify it afterwards.
        retry=(--checkout --force)
        sleep "$delay"
    done
)
checkout_batch() {
    local path
    for path in "$@"; do checkout_module "$path" || return "$?"; done
}
export -f checkout_module checkout_batch
git submodule init
git ls-files --stage -z | python3 -c '
import sys
for row in sys.stdin.buffer.read().split(b"\0"):
    if row.startswith(b"160000 "):
        sys.stdout.buffer.write(row.split(b"\t", 1)[1] + b"\0")
' | xargs -0 -r -n "$batch" -P 4 bash -eu -c 'checkout_batch "$@"' checkout-batch
