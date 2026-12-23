#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
source "$here/ci-full-cache.sh"
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
export RUNNER_TEMP="$scratch"
root="$RUNNER_TEMP/full-cli-ccache"
mkdir -p "$root/objects"
printf 'object-data' > "$root/objects/entry"
full_cache_objects
reject() {
    if full_cache_objects; then
        echo "invalid object cache accepted" >&2
        exit 1
    fi
}
ln -s entry "$root/objects/link"
reject
rm "$root/objects/link"
ln "$root/objects/entry" "$root/objects/hard"
reject
rm "$root/objects/hard"
chmod u+s "$root/objects/entry"
reject
chmod u-s "$root/objects/entry"
full_cache_objects
# Ordinary compiler calls remain unchanged, and the candidate cannot use a
# cache in a non-hosted or wrong-branch context.
mkdir "$scratch/sudo-build"
cat > "$scratch/clang" <<'EOF'
#!/bin/sh
printf '%s\n' "$@"
EOF
chmod 700 "$scratch/clang"
export DARLING_SRC="$scratch" DARLING_PREFIX=/usr BUILD_DIR="$scratch/sudo-build"
export SUDO_DARLING_EXPERIMENT="$scratch" HOST_CLANG="$scratch/clang"
env -u CI_FULL_SUDO_CACHE_CONFIG sh "$here/darling-clang" -c fixture.c >"$scratch/compiler"
grep -qx -- '-target' "$scratch/compiler"
grep -qx -- 'fixture.c' "$scratch/compiler"
if CI_FULL_SUDO_CACHE_CONFIG="$scratch/wrong" sh "$here/darling-clang" -c fixture.c; then
    echo 'unauthorized compiler reuse accepted' >&2
    exit 1
fi
printf 'full compiler object cache boundaries passed\n'
