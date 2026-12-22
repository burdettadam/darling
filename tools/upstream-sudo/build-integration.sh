#!/bin/bash
# Full source-coherent build for the public fork's disposable hosted runner.
set -euo pipefail
ulimit -c 0

[[ $# == 0 ]]
[[ ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]]
[[ ${GITHUB_REPOSITORY:-} == burdettadam/darling ]]
case ${GITHUB_REF:-} in
    refs/heads/integration/sudo-replacement|refs/heads/test/sudo-milestones-2-6|refs/heads/work/sudo-managed-exec) ;;
    refs/heads/work/ci-architecture-bench) [[ ${GITHUB_EVENT_NAME:-} == push || ${GITHUB_EVENT_NAME:-} == workflow_dispatch ]] ;;
    refs/heads/work/sudo-xar-integration) [[ "${GITHUB_EVENT_NAME:-}" == push ]] ;;
    refs/heads/work/credential-consolidation|refs/heads/work/accelerate-consolidation) [[ "${GITHUB_EVENT_NAME:-}" == push || "${GITHUB_EVENT_NAME:-}" == workflow_dispatch ]] ;;
    *) printf 'Use an authorized fork integration branch\n' >&2; exit 1 ;;
esac
[[ $(uname -m) == x86_64 && $(id -u) != 0 ]]
[[ $(. /etc/os-release; printf '%s:%s' "$ID" "$VERSION_ID") == ubuntu:26.04 ]]
: "${DARLING_SRC:?Set the checked-out integration source}"
: "${SUDO_DARLING_EXPERIMENT:?Set an isolated runner work directory}"
[[ $(git -C "$DARLING_SRC" rev-parse HEAD) == "$GITHUB_SHA" ]]

# Candidate profiles are restricted to the explicit benchmark branch.
profile=${DARLING_INTEGRATION_PROFILE:-make-serial}
case "$profile" in
    make-serial) generator='Unix Makefiles'; prefetch=0 ;;
    ninja-serial) generator=Ninja; prefetch=0 ;;
    ninja-prefetch) generator=Ninja; prefetch=1 ;;
    *) printf 'Invalid integration benchmark profile: %s\n' "$profile" >&2; exit 1 ;;
esac
if [[ "$profile" != make-serial ]]; then
    [[ "$GITHUB_REF" == refs/heads/work/ci-architecture-bench ]]
fi
printf 'CI_INTEGRATION_PROFILE=%s generator=%s prefetch=%s\n' "$profile" "$generator" "$prefetch"

recipe="$DARLING_SRC/tools/upstream-sudo"
work=$SUDO_DARLING_EXPERIMENT
build="$work/darling-build"
sudo_commit=d1b48c651cec19fe37d1f0d3299d2283fb0f88e4
export DARLING_PREFIX=/usr
export DARLING_ROOT="$DARLING_PREFIX/libexec/darling"
export DARLING_LAUNCHER=/usr/bin/darling
export SUDO_SRC="$work/sudo-source"
export BUILD_DIR="$work/sudo-build"
export STAGE_DIR="$work/sudo-stage"
export INPUT_MANIFEST="$work/runtime-inputs.json"
export SIGNER="$build/src/buildtools/adhoc-sign"
export HOST_CLANG=/usr/bin/clang
export CROSS_AR=llvm-ar CROSS_RANLIB=llvm-ranlib CROSS_NM=llvm-nm
export JOBS
JOBS=$(nproc)
unset DARLING_NONROOT DARLING_ROOTLESS LD_LIBRARY_PATH LD_PRELOAD GIT_LFS_SKIP_SMUDGE
mkdir -p "$work/logs" "$work/results" "$work/dependencies"

for name in DARLING_PREFIX DARLING_ROOT DARLING_LAUNCHER SUDO_SRC BUILD_DIR STAGE_DIR \
        INPUT_MANIFEST SIGNER HOST_CLANG CROSS_AR CROSS_RANLIB CROSS_NM JOBS; do
    printf '%s=%s\n' "$name" "${!name}" >>"$GITHUB_ENV"
done

finish() {
    local status=$?
    trap - EXIT
    printf '%s\n' "$status" >"$work/results/build-integration.status"
    exit "$status"
}
trap finish EXIT

for installed in "$DARLING_LAUNCHER" /usr/bin/darlingserver "$DARLING_ROOT"; do
    if [[ -e "$installed" || -L "$installed" ]]; then
        printf 'Refusing to replace a pre-existing Darling installation: %s\n' "$installed" >&2
        exit 1
    fi
done

[[ ! -e "$build" && ! -e "$SUDO_SRC" && ! -e "$BUILD_DIR" && ! -e "$STAGE_DIR" ]]
fetch_sudo_source() (
    set -e
    git init "$SUDO_SRC"
    git -C "$SUDO_SRC" remote add origin https://github.com/sudo-project/sudo.git
    run_logged sudo-source git -C "$SUDO_SRC" fetch --no-tags --depth=1 origin "$sudo_commit"
    git -C "$SUDO_SRC" checkout --detach FETCH_HEAD
    [[ $(git -C "$SUDO_SRC" rev-parse HEAD) == "$sudo_commit" ]]
)

run_logged() {
    local label=$1 status=0 start=$SECONDS
    shift
    printf '\nRunning %s\n' "$label"
    "$@" >"$work/logs/$label.log" 2>&1 || status=$?
    printf 'CI_BUILD_PHASE profile=%s phase=%s seconds=%s status=%s\n' "${profile:-make-serial}" "$label" "$((SECONDS - start))" "$status"
    case "$label" in
        saved-id-source-preflight|darling-ctest|sudo-recipe-ctest)
            # Keep every test result visible, including previously failing
            # gates after they pass, and the bounded source-preflight result.
            # A final tail can omit their early rows.
            cat "$work/logs/$label.log"
            ;;
        *)
            if (( status == 0 )); then
                tail -n 15 "$work/logs/$label.log"
            else
                # Keep the first actionable diagnostics, not just the last
                # lines of a parallel build. Reuse the managed-exec renderer;
                # treat the contents strictly as data in the workflow log.
                python3 -I -B - "$recipe/build-diagnostics.py" "$work/logs/$label.log" <<'PY_DIAGNOSTICS' || \
                    printf 'Diagnostic rendering failed; full phase log retained.\n' >&2
import runpy
import secrets
import sys

token = secrets.token_hex(16)
print('::stop-commands::' + token, flush=True)
try:
    render = runpy.run_path(sys.argv[1])['render_build_diagnostics']
    print(render(sys.argv[2]), end='', flush=True)
finally:
    print('::' + token + '::', flush=True)
PY_DIAGNOSTICS
            fi
            ;;
    esac
    return "$status"
}

# Only the source worker writes the checkout. Package tools use the
# root control file and work outside the source tree. Join both workers
# before verifying revisions, including when either worker fails.
(
    cd "$DARLING_SRC"
    run_logged submodule-remotes python3 tools/configure-submodule-remotes.py
    run_logged submodules git submodule update --init --recursive --depth=1 --jobs="$JOBS"
    run_logged source-lfs git lfs pull
    run_logged submodule-lfs bash "$recipe/pull-submodule-lfs.sh"
) &
sources_pid=$!

# Build dependency packaging happens outside the checkout so its temporary
# .changes/.buildinfo files cannot contaminate the source receipt.
install_build_dependencies() (
    cd "$work/dependencies"
    run_logged project-build-dependencies sudo -n mk-build-deps -i -r \
        -t 'apt-get --no-install-recommends -y' "$DARLING_SRC/debian/control"
    run_logged host-test-dependencies sudo -n apt-get install -y --no-install-recommends --no-remove \
        binutils-m68k-linux-gnu bison libboost-wave-dev libboost-filesystem-dev \
        libboost-thread-dev libboost-regex-dev libboost-program-options-dev \
        libopenblas0-pthread liblapacke libyuv0
)
install_build_dependencies &
packages_pid=$!
sudo_source_pid=
if (( prefetch )); then
    fetch_sudo_source &
    sudo_source_pid=$!
fi

source_status=0
package_status=0
wait "$sources_pid" || source_status=$?
wait "$packages_pid" || package_status=$?
sudo_source_status=0
if [[ -n "$sudo_source_pid" ]]; then
    wait "$sudo_source_pid" || sudo_source_status=$?
fi
printf 'Source checkout status=%s, dependency status=%s, sudo prefetch status=%s\n' "$source_status" "$package_status" "$sudo_source_status"
(( source_status == 0 && package_status == 0 && sudo_source_status == 0 ))
sudo -n apt-get clean
git -C "$DARLING_SRC" submodule status --recursive >"$work/results/submodules.txt"
python3 - "$work/results/submodules.txt" <<'PY'
from pathlib import Path
import sys
rows = Path(sys.argv[1]).read_text().splitlines()
if not rows or any(not row.startswith(' ') for row in rows):
    raise SystemExit('Submodules are missing, conflicted or differ from committed gitlinks')
print(f'Verified {len(rows)} recursive submodule revisions')
PY
git -C "$DARLING_SRC" diff --exit-code
git -C "$DARLING_SRC" diff --cached --exit-code
printf 'Darling source commit: %s\n' "$GITHUB_SHA"
cat "$work/results/submodules.txt"
df -h "$work"

# Reject stale reviewed root or component inputs before compiling or
# installing the CLI. Reuse the same decision producer as the recipe CTest;
# this read-only preflight is not a guest result or runtime qualification.
run_logged saved-id-source-preflight timeout -s KILL 60 python3 -I -B \
    "$recipe/credential-saved-ids/decision.py" \
    --source-root "$DARLING_SRC" --source-sha "$GITHUB_SHA"

[[ ! -e "$build" && ! -e "$BUILD_DIR" && ! -e "$STAGE_DIR" ]]
# The CFM checks compare emitted words with the pinned Darwin assembler.
# Keep its tools outside the CLI prefix and off the guest build's PATH.
ppc_tools="$work/ppc-tools"
run_logged host-assembler env PPC_TC_PREFIX="$ppc_tools" PPC_TC_WORK="$work/ppc-work" \
    PPC_TC_JOBS="$JOBS" bash "$DARLING_SRC/tools/ppc-toolchain/build.sh" cctools
[[ -x "$ppc_tools/bin/powerpc-apple-darwin8-as" ]]
run_logged configure env CFLAGS= CXXFLAGS= CPPFLAGS= LDFLAGS= OBJCFLAGS= OBJCXXFLAGS= \
    cmake -S "$DARLING_SRC" -B "$build" -G "$generator" \
        -DCMAKE_INSTALL_PREFIX="$DARLING_PREFIX" -DCOMPONENTS=cli \
        -DDARLING_ARCHS=x86_64 -DCMAKE_BUILD_TYPE=RelWithDebInfo \
        -DMACFORK_BUILD_REZ=ON \
        -DSWIFT_TOOLCHAIN=OFF -DENABLE_METAL=OFF -DDARLING_NO_CCACHE=ON \
        -DDSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION=ON \
        -DCMAKE_RULE_MESSAGES=OFF -DCMAKE_C_COMPILER=/usr/bin/clang -DCMAKE_CXX_COMPILER=/usr/bin/clang++
run_logged darling-build cmake --build "$build" --parallel "$JOBS"
# A normal complete install qualifies the matched server, libraries and dyld.
# There is deliberately no short timeout around installation.
run_logged darling-install sudo -n cmake --install "$build"
[[ $(stat -c '%u:%g:%a' "$DARLING_LAUNCHER") == 0:0:4755 ]]
cmp "$build/src/external/xnu/darling/src/libsystem_kernel/libsystem_kernel.dylib" \
    "$DARLING_ROOT/usr/lib/system/libsystem_kernel.dylib"
cmp "$build/src/external/dyld/dyld" "$DARLING_ROOT/usr/lib/dyld"
sha256sum "$DARLING_ROOT/usr/lib/system/libsystem_kernel.dylib" \
    "$DARLING_ROOT/usr/lib/dyld" >"$work/results/installed-images.sha256"
cat "$work/results/installed-images.sha256"
[[ -x "$SIGNER" ]]

core_status=0
run_logged darling-ctest env DARLING_PPC_TOOLCHAIN="$ppc_tools" \
    ctest --test-dir "$build" --parallel "$JOBS" \
    --output-on-failure --no-tests=error --timeout 180 \
    --output-junit "$work/results/darling-ctest.xml" || core_status=$?
printf '%s\n' "$core_status" >"$work/results/darling-ctest.status"

if (( ! prefetch )); then
    fetch_sudo_source
fi
[[ $(git -C "$SUDO_SRC" rev-parse HEAD) == "$sudo_commit" ]]
python3 "$recipe/manifest.py" create --darling-source "$DARLING_SRC" \
    --sudo-source "$SUDO_SRC" --prefix "$DARLING_PREFIX" \
    --darling-commit "$GITHUB_SHA" --sudo-commit "$sudo_commit" >"$INPUT_MANIFEST"
cat "$INPUT_MANIFEST"
sha256sum "$INPUT_MANIFEST" >"$work/results/runtime-inputs.sha256"
printf 'runtime_ready=true\n' >>"$GITHUB_OUTPUT"

run_logged sudo-recipe-configure cmake -S "$recipe" -B "$work/recipe-ctest" \
    -DUPSTREAM_SUDO_BUILD_TEST=ON -DDARLING_SRC="$DARLING_SRC" \
    -DDARLING_PREFIX="$DARLING_PREFIX" -DSUDO_SRC="$SUDO_SRC" \
    -DINPUT_MANIFEST="$INPUT_MANIFEST" -DSIGNER="$SIGNER" \
    -DSUDO_BUILD_DIR="$BUILD_DIR" -DSUDO_STAGE_DIR="$STAGE_DIR"
recipe_status=0
run_logged sudo-recipe-ctest ctest --test-dir "$work/recipe-ctest" --parallel 4 \
    --output-on-failure --no-tests=error \
    --output-junit "$work/results/sudo-recipe-ctest.xml" || recipe_status=$?
printf '%s\n' "$recipe_status" >"$work/results/sudo-recipe-ctest.status"
if (( recipe_status == 0 )); then
    "$recipe/darling-clang" -Wall -Wextra -Werror "$recipe/credentials.c" \
        -Wl,-syslibroot,"$DARLING_ROOT" -o "$work/credentials"
    "$SIGNER" "$work/credentials"
    file "$STAGE_DIR/opt/sudo-upstream/bin/sudo" "$work/credentials"
    cat "$BUILD_DIR/signing-manifest.json"
    python3 "$recipe/manifest.py" verify --darling-source "$DARLING_SRC" \
        --sudo-source "$SUDO_SRC" --prefix "$DARLING_PREFIX" --manifest "$INPUT_MANIFEST"
    printf 'sudo_ready=true\n' >>"$GITHUB_OUTPUT"
fi
(( core_status == 0 && recipe_status == 0 ))
