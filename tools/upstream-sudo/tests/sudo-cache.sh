#!/usr/bin/env bash
set -euo pipefail
recipe=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
reject() {
    local result=0
    "$@" >/dev/null 2>&1 || result=$?
    [[ $result == 64 ]] || { echo "Expected scoped-cache rejection, got $result" >&2; exit 1; }
}
reject env CI_FULL_SUDO_CACHE=false bash "$recipe/ci-sudo-cache.sh"
reject env CI_FULL_SUDO_CACHE=true GITHUB_ACTIONS=false bash "$recipe/ci-sudo-cache.sh"
reject env CI_FULL_SUDO_CACHE=true GITHUB_ACTIONS=true RUNNER_ENVIRONMENT=github-hosted \
    GITHUB_REPOSITORY=other/fork GITHUB_REF=refs/heads/work/sudo-managed-exec bash "$recipe/ci-sudo-cache.sh"
reject env CI_FULL_SUDO_CACHE=true GITHUB_ACTIONS=true RUNNER_ENVIRONMENT=github-hosted \
    GITHUB_REPOSITORY=burdettadam/darling GITHUB_REF=refs/heads/other bash "$recipe/ci-sudo-cache.sh"
reject env CI_FULL_SUDO_CACHE_ACTIVE=false "$recipe/ci-sudo-cache-clang" --version
reject env -u CCACHE_CONFIGPATH CI_FULL_SUDO_CACHE_ACTIVE=true "$recipe/ci-sudo-cache-clang" --version
echo "sudo same-run compiler cache authorization tests passed"
