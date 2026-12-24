#!/usr/bin/env bash
# Opt-in compiler-object-only comparison for the full source qualification.
# Only the public fork's ordinary active-branch hosted jobs are authorized.
full_cache_policy() {
    printf '%s\n' 'max_size = 1G' 'compiler_check = content' \
        'direct_mode = false' 'hard_link = false' 'file_clone = false' \
        'sloppiness =' 'hash_dir = true'
}
full_cache_config() {
    printf 'cache_dir = %s/objects\n' "$RUNNER_TEMP/full-cli-ccache"
    full_cache_policy
}
full_cache_environment() {
    [[ "${RUNNER_ENVIRONMENT:-}" == github-hosted &&
       "${GITHUB_REPOSITORY:-}" == burdettadam/darling &&
       "${GITHUB_REF:-}" == refs/heads/work/sudo-managed-exec &&
       "${CI_FULL_SPEED_MODE:-}" =~ ^cache-(cold|warm)$ &&
       "$(id -u)" != 0 &&
       "$(git -C "$GITHUB_WORKSPACE" rev-parse HEAD)" == "$GITHUB_SHA" ]] || return 1
    local root="$RUNNER_TEMP/full-cli-ccache"
    [[ "$RUNNER_TEMP" == "$(realpath -e -- "$RUNNER_TEMP")" &&
       "$root" == "$(realpath -m -- "$root")" ]] || return 1
    # No caller-supplied ccache overrides: the explicit private configuration
    # is the only cache policy. Do not normalize compiler inputs or flags.
    local name
    while IFS= read -r name; do
        if [[ "$name" == CCACHE_* ]]; then unset "$name"; fi
    done < <(compgen -v)
    export CCACHE_CONFIGPATH="$root/ccache.conf"
    [[ -f "$CCACHE_CONFIGPATH" && ! -L "$CCACHE_CONFIGPATH" &&
       -O "$CCACHE_CONFIGPATH" ]] || return 1
    full_cache_config | cmp - "$CCACHE_CONFIGPATH"
}
full_cache_objects() {
    local root="$RUNNER_TEMP/full-cli-ccache/objects" size found
    [[ -d "$root" && ! -L "$root" && -O "$root" &&
       "$(realpath -e -- "$root")" == "$root" ]] || return 1
    found=$(find "$root" ! -type f ! -type d -print -quit) || return 1
    [[ -z "$found" ]] || return 1
    found=$(find "$root" ! -uid "$(id -u)" -print -quit) || return 1
    [[ -z "$found" ]] || return 1
    found=$(find "$root" -type f \( -links +1 -o -perm /6000 \) -print -quit) || return 1
    [[ -z "$found" ]] || return 1
    size=$(du -sk "$root" | cut -f1) || return 1
    [[ "$size" =~ ^[0-9]+$ && "$size" -le 1258291 ]] || return 1
    printf 'CI_FULL_CACHE objects_kib=%s\n' "$size"
}
full_cache_main() {
    set -euo pipefail
    local root="$RUNNER_TEMP/full-cli-ccache" key legacy
    case "${1:-}" in
        prepare)
            [[ "${RUNNER_ENVIRONMENT:-}" == github-hosted &&
               "${GITHUB_REPOSITORY:-}" == burdettadam/darling &&
               "${GITHUB_REF:-}" == refs/heads/work/sudo-managed-exec &&
               "${CI_FULL_SPEED_MODE:-}" =~ ^cache-(cold|warm)$ ]]
            (umask 077; mkdir "$root"; mkdir "$root/objects"
                full_cache_config >"$root/ccache.conf")
            full_cache_environment
            # Compilation inputs, flags, compiler bytes and preprocessed source
            # are checked independently by ccache for every object. Namespace
            # only compatible toolchain/policy, not orchestration script text.
            key=$(
                { sha256sum /usr/bin/clang /usr/bin/clang++ /usr/bin/ccache /usr/bin/cmake /usr/bin/make
                  sha256sum "$GITHUB_WORKSPACE/debian/control"
                  dpkg-query -W -f='${binary:Package}\t${Version}\n' clang llvm cmake make ccache
                  cat /etc/os-release
                  full_cache_policy
                } | sha256sum | cut -d' ' -f1
            )
            [[ "$key" =~ ^[0-9a-f]{64}$ ]]
            printf 'prefix=darling-full-host-objects-v2-%s-\n' "$key" >>"$GITHUB_OUTPUT"
            # One-time migration of the last exact v1 recipe. Reconstruct its
            # namespace with the current toolchain and package inputs, never
            # restore an unrelated prefix. All restored objects remain checked.
            legacy=$(
                { sha256sum /usr/bin/clang /usr/bin/clang++ /usr/bin/ccache /usr/bin/cmake /usr/bin/make
                  sha256sum "$GITHUB_WORKSPACE/debian/control"
                  printf '%s  %s\n' 'b064462395e30f77a5e7a888fde4d422074434312035dee0fff376774ccbdd79' "$GITHUB_WORKSPACE/tools/upstream-sudo/build-integration.sh"
                  printf '%s  %s\n' '3050a418f666215c8abf665a0de29d0b65293e3d1c6a465354c9501a0b9c1ea5' "$GITHUB_WORKSPACE/tools/upstream-sudo/ci-full-cache.sh"
                  dpkg-query -W -f='${binary:Package}\t${Version}\n' clang llvm cmake make ccache
                  cat /etc/os-release
                } | sha256sum | cut -d' ' -f1
            )
            [[ "$legacy" =~ ^[0-9a-f]{64}$ ]]
            printf 'legacy=darling-full-host-objects-v1-%s-\n' "$legacy" >>"$GITHUB_OUTPUT"
            ;;
        verify)
            full_cache_environment
            full_cache_objects
            /usr/bin/ccache --zero-stats
            /usr/bin/ccache --show-config
            ;;
        publish-check)
            full_cache_environment
            local publish
            publish=$(/usr/bin/ccache --print-stats | bash "$GITHUB_WORKSPACE/tools/upstream-sudo/ci-full-cache-publication.sh" "$CI_FULL_SPEED_MODE" "${CACHE_MIGRATION:-false}")
            [[ "$publish" == true || "$publish" == false ]]
            if [[ "$publish" == true ]]; then
                /usr/bin/ccache --cleanup
                full_cache_objects
                /usr/bin/ccache --show-stats
            fi
            printf 'publish=%s\n' "$publish" >>"$GITHUB_OUTPUT"
            ;;
        *) return 64 ;;
    esac
}
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    full_cache_main "$@"
fi
