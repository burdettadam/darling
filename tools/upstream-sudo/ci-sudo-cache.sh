#!/usr/bin/env bash
# Ordinary compiler cache only, scoped to two fresh sudo layouts in one run.
set -euo pipefail
[[ $# == 0 &&
   "${CI_FULL_SUDO_CACHE:-}" == true &&
   "${GITHUB_ACTIONS:-}" == true &&
   "${RUNNER_ENVIRONMENT:-}" == github-hosted &&
   "${GITHUB_REPOSITORY:-}" == burdettadam/darling &&
   "${GITHUB_REF:-}" == refs/heads/work/sudo-managed-exec &&
   "$(id -u)" != 0 ]] || { echo "unauthorized sudo compiler cache" >&2; exit 64; }
: "${SUDO_DARLING_EXPERIMENT:?}" "${DARLING_SRC:?}" "${BUILD_DIR:?}" "${SUDO_LAYOUT:?}"
work="$SUDO_DARLING_EXPERIMENT"
recipe="$DARLING_SRC/tools/upstream-sudo"
[[ "$work" == "$(realpath -e -- "$work")" &&
   "$work" == "${RUNNER_TEMP:?}/"* &&
   "$DARLING_SRC" == "${GITHUB_WORKSPACE:?}" &&
   "$(git -C "$DARLING_SRC" rev-parse HEAD)" == "${GITHUB_SHA:?}" &&
   "${HOST_CLANG:-}" == /usr/bin/clang ]] || exit 64
case "$SUDO_LAYOUT" in
    isolated) [[ "$BUILD_DIR" == "$work/sudo-build" ]] || exit 64 ;;
    system) [[ "$BUILD_DIR" == "$work/sudo-system-build" ]] || exit 64 ;;
    *) exit 64 ;;
esac
[[ "$BUILD_DIR" == "$(realpath -e -- "$BUILD_DIR")" && -x /usr/bin/ccache ]] || exit 64
root="$work/sudo-compiler-cache"
config() {
    printf '%s\n' "cache_dir = $root/objects" 'max_size = 128M' \
        'compiler_check = content' 'direct_mode = false' 'hard_link = false' \
        'file_clone = false' 'sloppiness =' 'hash_dir = true'
}
if [[ "$SUDO_LAYOUT" == isolated ]]; then
    (umask 077; mkdir "$root"; mkdir "$root/objects"; config >"$root/ccache.conf")
fi
for path in "$root" "$root/objects"; do
    [[ -d "$path" && ! -L "$path" && -O "$path" &&
       "$path" == "$(realpath -e -- "$path")" ]] || exit 64
done
[[ -f "$root/ccache.conf" && ! -L "$root/ccache.conf" && -O "$root/ccache.conf" ]] || exit 64
config | cmp - "$root/ccache.conf"
# No unreviewed cache configuration, path normalization, sloppiness,
# prebuilt stages, or publication across jobs.
while IFS= read -r name; do
    if [[ "$name" == CCACHE_* ]]; then unset "$name"; fi
done < <(compgen -v)
export CCACHE_CONFIGPATH="$root/ccache.conf"
export CI_FULL_SUDO_CACHE_ACTIVE=true
export HOST_CLANG="$recipe/ci-sudo-cache-clang"
/usr/bin/ccache --zero-stats
started=$SECONDS
status=0
make -C "$BUILD_DIR" -j"${JOBS:-4}" || status=$?
printf 'SUDO_CACHE layout=%s make_seconds=%s status=%s\n' \
    "$SUDO_LAYOUT" "$((SECONDS - started))" "$status" >"$work/results/sudo-cache-$SUDO_LAYOUT.timing"
/usr/bin/ccache --print-stats >"$work/results/sudo-cache-$SUDO_LAYOUT.stats"
exit "$status"
