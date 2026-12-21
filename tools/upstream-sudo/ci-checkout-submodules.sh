#!/bin/bash
# Materialize only pinned Git trees. LFS is deliberately handled by the caller.
set -euo pipefail
workers="${CI_SOURCE_WORKERS:-4}"
case "$workers" in 4|6) ;; *) exit 64 ;; esac
batch="${1:-6}"
case "$batch" in 1|3|6) ;; *) exit 64 ;; esac
[[ "${GIT_LFS_SKIP_SMUDGE:-}" == 1 ]]
# Bound idle HTTP transfers and each top-level recursive checkout. The
# workflow also has an overall source deadline. Never retry non-network errors.
export GIT_HTTP_LOW_SPEED_LIMIT=1 GIT_HTTP_LOW_SPEED_TIME=45
# An optional shorter first attempt bounds observed 150-second connection
# stalls. Every retry keeps the full normal deadline and exact pin checks.
export CI_SOURCE_FIRST_TIMEOUT="${CI_SOURCE_FIRST_TIMEOUT:-150}"
case "$CI_SOURCE_FIRST_TIMEOUT" in 55|150) ;; *) exit 64 ;; esac
checkout_module() (
    local path=$1 errors delay rc deadline started=$SECONDS attempt=0
    local -a retry=()
    errors=$(mktemp)
    trap 'rm -f "$errors"' EXIT
    for delay in 3 9 0; do
        attempt=$((attempt + 1))
        deadline=150
        if (( attempt == 1 )); then deadline="$CI_SOURCE_FIRST_TIMEOUT"; fi
        if timeout -k 5s "${deadline}s" git --literal-pathspecs submodule update --init --recursive --depth 1 --jobs 1 \
            "${retry[@]}" -- "$path" 2>"$errors"; then
            cat "$errors" >&2
            printf 'Pinned submodule %s: %ss across %s attempt(s)\n' "$path" "$((SECONDS - started))" "$attempt" >&2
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
# Experimental long-tail scheduling: start the known retry-prone paths
# first, then dynamically fill workers. No source or pin is omitted.
priority="${CI_SOURCE_PRIORITY:-0}"
case "$priority" in 0) ;; 1) batch=1 ;; *) exit 64 ;; esac
git ls-files --stage -z | python3 -c '
import sys
paths = [row.split(b"\t", 1)[1] for row in sys.stdin.buffer.read().split(b"\0")
         if row.startswith(b"160000 ")]
if sys.argv[1] == "1":
    first = [b"src/external/darlingserver", b"src/external/installer",
             b"src/external/openal-soft", b"src/external/xnu"]
    ranks = {path: i for i, path in enumerate(first)}
    paths.sort(key=lambda path: ranks.get(path, len(first)))
for path in paths:
    sys.stdout.buffer.write(path + b"\0")
' "$priority" | xargs -0 -r -n "$batch" -P "$workers" bash -eu -c 'checkout_batch "$@"' checkout-batch
