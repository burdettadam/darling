#!/usr/bin/env bash
# Opt-in compiler-object-only comparison for the full source qualification.
# Only the public fork's ordinary active-branch hosted jobs are authorized.
full_cache_environment() {
    [[ "${RUNNER_ENVIRONMENT:-}" == github-hosted &&
       "${GITHUB_REPOSITORY:-}" == burdettadam/darling &&
       "${GITHUB_REF:-}" == refs/heads/work/sudo-managed-exec &&
       "${CI_FULL_SPEED_MODE:-}" =~ ^cache-(cold|warm)$ &&
       "$(id -u)" != 0 &&
       "$(git -C "$GITHUB_WORKSPACE" rev-parse HEAD)" == "$GITHUB_SHA" ]]
    local root="$RUNNER_TEMP/full-cli-ccache"
    [[ "$RUNNER_TEMP" == "$(realpath -e -- "$RUNNER_TEMP")" &&
       "$root" == "$(realpath -m -- "$root")" ]]
    # No caller-supplied ccache overrides: the explicit private configuration
    # is the only cache policy. Do not normalize compiler inputs or flags.
    local name
    while IFS= read -r name; do
        if [[ "$name" == CCACHE_* ]]; then unset "$name"; fi
    done < <(compgen -v)
    export CCACHE_CONFIGPATH="$root/ccache.conf"
    [[ -f "$CCACHE_CONFIGPATH" && ! -L "$CCACHE_CONFIGPATH" &&
       -O "$CCACHE_CONFIGPATH" ]]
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
    local root="$RUNNER_TEMP/full-cli-ccache" key
    case "${1:-}" in
        prepare)
            [[ "${RUNNER_ENVIRONMENT:-}" == github-hosted &&
               "${GITHUB_REPOSITORY:-}" == burdettadam/darling &&
               "${GITHUB_REF:-}" == refs/heads/work/sudo-managed-exec &&
               "${CI_FULL_SPEED_MODE:-}" =~ ^cache-(cold|warm)$ ]]
            (umask 077; mkdir "$root"; mkdir "$root/objects"
                printf '%s\n' "cache_dir = $root/objects" 'max_size = 1G' \
                    'compiler_check = content' 'direct_mode = false' 'hard_link = false' \
                    'file_clone = false' 'sloppiness =' 'hash_dir = true' >"$root/ccache.conf")
            full_cache_environment
            # Exact bootstrap compiler/configuration namespace. The compiler
            # additionally checks preprocessed source, flags and compiler bytes
            # on every compile; later installed headers are not assumed equal.
            key=$(
                { sha256sum /usr/bin/clang /usr/bin/clang++ /usr/bin/ccache /usr/bin/cmake /usr/bin/make
                  sha256sum "$GITHUB_WORKSPACE/debian/control" \
                      "$GITHUB_WORKSPACE/tools/upstream-sudo/build-integration.sh" \
                      "$GITHUB_WORKSPACE/tools/upstream-sudo/ci-full-cache.sh"
                  dpkg-query -W -f='${binary:Package}\t${Version}\n' clang llvm cmake make ccache
                  cat /etc/os-release
                } | sha256sum | cut -d' ' -f1
            )
            [[ "$key" =~ ^[0-9a-f]{64}$ ]]
            printf 'prefix=darling-full-host-objects-v1-%s-\n' "$key" >>"$GITHUB_OUTPUT"
            ;;
        verify)
            full_cache_environment
            full_cache_objects
            /usr/bin/ccache --zero-stats
            /usr/bin/ccache --show-config
            ;;
        prepare-sudo)
            full_cache_environment
            root="$RUNNER_TEMP/full-sudo-ccache"
            (umask 077; mkdir "$root"; mkdir "$root/objects"
                printf '%s\n' "cache_dir = $root/objects" 'max_size = 128M' \
                    'compiler_check = content' 'direct_mode = false' 'hard_link = false' \
                    'file_clone = false' 'sloppiness =' 'hash_dir = true' >"$root/ccache.conf")
            printf 'CI_FULL_SUDO_CACHE_CONFIG=%s\n' "$root/ccache.conf" >>"$GITHUB_ENV"
            ;;
        sudo-stats)
            full_cache_environment
            export CCACHE_CONFIGPATH="$RUNNER_TEMP/full-sudo-ccache/ccache.conf"
            [[ -f "$CCACHE_CONFIGPATH" && ! -L "$CCACHE_CONFIGPATH" && -O "$CCACHE_CONFIGPATH" ]]
            printf 'CI_FULL_SUDO_CACHE counters (cumulative)\n'
            /usr/bin/ccache --print-stats
            ;;
        publish-check)
            [[ "$CI_FULL_SPEED_MODE" == cache-cold ]]
            full_cache_environment
            /usr/bin/ccache --cleanup
            full_cache_objects
            /usr/bin/ccache --show-stats
            /usr/bin/ccache --print-stats | awk '$1 == "cache_miss" && $2 > 0 { seen=1 } END { exit !seen }'
            ;;
        *) return 64 ;;
    esac
}
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    full_cache_main "$@"
fi
