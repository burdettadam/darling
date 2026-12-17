#!/bin/bash
# A fresh ordinary CLI build. Do not use the selected Mach-O filesystem
# profile: its pre-fork refusal is a separate, required boundary.
set -euo pipefail
test "$RUNNER_ENVIRONMENT" = github-hosted
case "$MANAGED_EXEC_PROFILE" in
    fork) birth=OFF ;;
    birth) birth=ON ;;
    *) exit 64 ;;
esac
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
report_failure() {
    local rc=$?
    trap - EXIT
    if (( rc )); then
        python3 -I -B tools/upstream-sudo/ordinary-fork/failure.py "$work/build.log" ||
            echo "::error::Incomplete ordinary CLI build log transport"
    fi
    exit "$rc"
}
trap report_failure EXIT
# Fresh CMake defaults select stock (including GUI) and both Intel slices.
# Match the ordinary x86_64 CLI installation used in the guest control.
cmake -S . -B "$build" -DCMAKE_INSTALL_PREFIX=/usr -DCOMPONENTS=cli -DDARLING_ARCHS=x86_64 \
    -DSWIFT_TOOLCHAIN=OFF -DENABLE_METAL=OFF -DDARLING_GENERATE_CLI_IMAGE_DECLARATIONS=ON \
    -DDARLING_TEST_ORDINARY_FORK_OPERATIONS=ON -DDARLING_TEST_FORK_BIRTH:BOOL="$birth" \
    -DCMAKE_EXPORT_COMPILE_COMMANDS=ON -DDARLING_NO_CCACHE=ON \
    -DDSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION:BOOL=OFF >"$work/build.log" 2>&1
grep -Fx 'COMPONENTS:STRING=cli' "$build/CMakeCache.txt"
grep -Fx 'DARLING_ARCHS:STRING=x86_64' "$build/CMakeCache.txt"
grep -Fx 'DARLING_TEST_ORDINARY_FORK_OPERATIONS:BOOL=ON' "$build/CMakeCache.txt"
grep -Fx "DARLING_TEST_FORK_BIRTH:BOOL=$birth" "$build/CMakeCache.txt"
grep -Fx 'DARLING_COMPOSEFS_INSTALLATION_ROOT:PATH=' "$build/CMakeCache.txt"
grep -Fx 'DARLING_TEST_PUBLIC_PATH_QUERIES:BOOL=OFF' "$build/CMakeCache.txt"
grep -Fx 'DARLING_SUDO_PROVIDER:STRING=shim' "$build/CMakeCache.txt"
grep -Fx 'DSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION:BOOL=OFF' "$build/CMakeCache.txt"
cmake --build "$build" --parallel 4 >>"$work/build.log" 2>&1
DESTDIR="$work/stage" cmake --install "$build" >>"$work/build.log" 2>&1
trap - EXIT
verify_source
cmp "$build/src/startup/mldr/mldr" "$work/stage/usr/libexec/darling/bin/mldr"
sha256sum "$build/src/startup/mldr/mldr" "$work/pins"
python3 -I -B tools/upstream-sudo/ordinary-fork/run.py
