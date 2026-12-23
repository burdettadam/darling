#!/usr/bin/env bash
# Resolve an optional matching compiler seed, never an arbitrary cache.
# Explicit cold and strict warm benchmark lanes retain their prior behavior.
set -euo pipefail
[[ "${EXPECTED_PREFIX:-}" =~ ^darling-full-host-objects-v1-[0-9a-f]{64}-$ ]] || exit 64
if [[ -n "${RESTORED_KEY:-}" ]]; then
    [[ "$RESTORED_KEY" == "$EXPECTED_PREFIX"* ]] || exit 64
    suffix=${RESTORED_KEY#"$EXPECTED_PREFIX"}
    [[ "$suffix" =~ ^[0-9]+-[0-9]+$ ]] || exit 64
    printf 'CI_FULL_CACHE_RESOLUTION mode=cache-warm\n'
    printf 'seed=false\n' >>"${GITHUB_OUTPUT:?}"
else
    # A miss must start with a genuinely empty, private object directory.
    # Never label a partial/unverified restore as a cold cache.
    root="${RUNNER_TEMP:?}/full-cli-ccache/objects"
    [[ -d "$root" && ! -L "$root" && -O "$root" &&
       "$root" == "$(realpath -e -- "$root")" ]] || exit 64
    found=$(find "$root" -mindepth 1 -print -quit)
    [[ -z "$found" ]] || exit 64
    printf 'CI_FULL_CACHE_RESOLUTION mode=cache-cold\n'
    printf 'CI_FULL_SPEED_MODE=cache-cold\n' >>"${GITHUB_ENV:?}"
    printf 'seed=true\n' >>"${GITHUB_OUTPUT:?}"
fi
