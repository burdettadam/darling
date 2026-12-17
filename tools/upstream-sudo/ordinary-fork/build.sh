#!/bin/bash
# A fresh ordinary CLI build. Do not use the selected Mach-O filesystem
# profile: its pre-fork refusal is a separate, required boundary.
set -euo pipefail
test "$RUNNER_ENVIRONMENT" = github-hosted
test "$MANAGED_EXEC_PROFILE" = fork
test "$(id -u)" != 0
work="$RUNNER_TEMP/ordinary-fork"
mkdir -m700 "$work"
verify_source() {
    test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
    git diff --exit-code --ignore-submodules=untracked HEAD
    git submodule status --recursive >"$work/pins"
    if grep -v '^ ' "$work/pins"; then exit 1; fi
    for module in xnu darlingserver; do
        test "$(git -C src/external/$module rev-parse HEAD)" = "$(git rev-parse HEAD:src/external/$module)"
    done
}
verify_source
build="$work/build"
trap 'rc=$?; if (( rc )); then tail -c 16384 "$work/build.log" || :; fi' EXIT
cmake -S . -B "$build" -DCMAKE_INSTALL_PREFIX=/usr -DDARLING_TEST_ORDINARY_FORK_OPERATIONS=ON \
    -DDARLING_NO_CCACHE=ON -DDSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION:BOOL=OFF >"$work/build.log" 2>&1
grep -Fx 'DARLING_TEST_ORDINARY_FORK_OPERATIONS:BOOL=ON' "$build/CMakeCache.txt"
grep -Fx 'DARLING_SUDO_PROVIDER:STRING=shim' "$build/CMakeCache.txt"
grep -Fx 'DSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION:BOOL=OFF' "$build/CMakeCache.txt"
cmake --build "$build" --parallel 4 >>"$work/build.log" 2>&1
DESTDIR="$work/stage" cmake --install "$build" >>"$work/build.log" 2>&1
trap - EXIT
verify_source
cmp "$build/src/startup/mldr/mldr" "$work/stage/usr/libexec/darling/bin/mldr"
sha256sum "$build/src/startup/mldr/mldr" "$work/pins"
python3 -I -B tools/upstream-sudo/ordinary-fork/run.py
