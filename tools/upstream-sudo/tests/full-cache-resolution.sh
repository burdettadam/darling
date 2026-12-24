#!/usr/bin/env bash
set -euo pipefail
recipe=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export RUNNER_TEMP="$tmp" GITHUB_ENV="$tmp/env" GITHUB_OUTPUT="$tmp/out"
export EXPECTED_PREFIX="darling-full-host-objects-v2-$(printf 'a%.0s' {1..64})-"
mkdir -p "$tmp/full-cli-ccache/objects"
: >"$GITHUB_ENV"; : >"$GITHUB_OUTPUT"
RESTORED_KEY="${EXPECTED_PREFIX}123-1" bash "$recipe/ci-full-cache-resolution.sh"
grep -qx 'seed=false' "$GITHUB_OUTPUT"
[[ ! -s "$GITHUB_ENV" ]]
export LEGACY_PREFIX="darling-full-host-objects-v1-$(printf 'b%.0s' {1..64})-"
: >"$GITHUB_OUTPUT"
RESTORED_KEY="${LEGACY_PREFIX}321-1" bash "$recipe/ci-full-cache-resolution.sh"
grep -qx 'migrate=true' "$GITHUB_OUTPUT"
: >"$GITHUB_OUTPUT"
RESTORED_KEY='' bash "$recipe/ci-full-cache-resolution.sh"
grep -qx 'seed=true' "$GITHUB_OUTPUT"
grep -qx 'CI_FULL_SPEED_MODE=cache-cold' "$GITHUB_ENV"
reject() {
    local status=0
    "$@" >/dev/null 2>&1 || status=$?
    [[ $status == 64 ]]
}
RESTORED_KEY='wrong-123-1' reject bash "$recipe/ci-full-cache-resolution.sh"
RESTORED_KEY="${EXPECTED_PREFIX}bad" reject bash "$recipe/ci-full-cache-resolution.sh"
touch "$tmp/full-cli-ccache/objects/partial"
RESTORED_KEY='' reject bash "$recipe/ci-full-cache-resolution.sh"
echo 'compiler cache resolution tests passed'
