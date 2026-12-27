#!/bin/bash
# Full source-coherent build for the public fork's disposable hosted runner.
set -euo pipefail
ulimit -c 0

[[ $# == 0 ]]
[[ ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]]
[[ ${GITHUB_REPOSITORY:-} == burdettadam/darling ]]
case ${GITHUB_REF:-} in
    refs/heads/integration/sudo-replacement|refs/heads/test/sudo-milestones-2-6|refs/heads/work/sudo-managed-exec) ;;
    refs/heads/work/sudo-xar-integration) [[ "${GITHUB_EVENT_NAME:-}" == push ]] ;;
    refs/heads/work/credential-consolidation|refs/heads/work/accelerate-consolidation|refs/heads/work/consolidation-integration) [[ "${GITHUB_EVENT_NAME:-}" == push || "${GITHUB_EVENT_NAME:-}" == workflow_dispatch ]] ;;
    *) printf 'Use an authorized fork integration branch\n' >&2; exit 1 ;;
esac
[[ $(uname -m) == x86_64 && $(id -u) != 0 ]]
[[ $(. /etc/os-release; printf '%s:%s' "$ID" "$VERSION_ID") == ubuntu:26.04 ]]
: "${DARLING_SRC:?Set the checked-out integration source}"
: "${SUDO_DARLING_EXPERIMENT:?Set an isolated runner work directory}"
[[ $(git -C "$DARLING_SRC" rev-parse HEAD) == "$GITHUB_SHA" ]]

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
mode=${CI_FULL_SPEED_MODE:-baseline}
case "$mode" in baseline|prepared|lean-debug|cache-cold|cache-warm) ;; *) exit 64 ;; esac
tuning=${CI_FULL_TEST_TUNING:-standard}
case "$tuning" in
    standard) ;;
    warm-six|host-overlap|cost-priority|warm-six-overlap|warm-ninja|prep-overlap|metadata-grouping|metadata-shards|object-reuse|object-reuse-extended) [[ "$GITHUB_REF" == refs/heads/work/sudo-managed-exec ]] ;;
    *) exit 64 ;;
esac
printf 'CI_FULL_CONFIG mode=%s jobs=%s tuning=%s\n' "$mode" "$JOBS" "$tuning"
# Hosted CPU models and entitlements vary between matched lanes.
cpu_model=$(awk -F ': ' '/^model name[[:space:]]*:/ {print $2; exit}' /proc/cpuinfo)
memory_kib=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo)
cpu_quota=unknown
if [[ -r /sys/fs/cgroup/cpu.max ]]; then read -r cpu_quota cpu_period </sys/fs/cgroup/cpu.max || true; fi
printf 'CI_FULL_RUNNER cpus=%s memory_kib=%s cpu_quota=%s cpu_period=%s model=%s\n' \
    "$JOBS" "$memory_kib" "$cpu_quota" "${cpu_period:-unknown}" "$cpu_model"
unset DARLING_NONROOT DARLING_ROOTLESS LD_LIBRARY_PATH LD_PRELOAD GIT_LFS_SKIP_SMUDGE
mkdir -p "$work/logs" "$work/results" "$work/dependencies"

for name in DARLING_PREFIX DARLING_ROOT DARLING_LAUNCHER SUDO_SRC BUILD_DIR STAGE_DIR \
        INPUT_MANIFEST SIGNER HOST_CLANG CROSS_AR CROSS_RANLIB CROSS_NM JOBS; do
    printf '%s=%s\n' "$name" "${!name}" >>"$GITHUB_ENV"
done

core_pid=
assembler_pid=
join_assembler() {
    local status=0
    if [[ -n "$assembler_pid" ]]; then
        wait "$assembler_pid" || status=$?
        assembler_pid=
        cat "$work/logs/assembler-console.log" || { (( status != 0 )) || status=1; }
    fi
    return "$status"
}
finish() {
    local status=$?
    trap - EXIT
    local assembler_status=0
    join_assembler || assembler_status=$?
    if (( status == 0 && assembler_status != 0 )); then status=$assembler_status; fi
    if [[ -n "$core_pid" ]]; then
        wait "$core_pid" || true
        cat "$work/logs/core-console.log"
    fi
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

run_logged() {
    local label=$1 status=0 started=$SECONDS
    shift
    printf '\nRunning %s\n' "$label"
    "$@" >"$work/logs/$label.log" 2>&1 || status=$?
    case "$label" in
        saved-id-source-preflight|darling-ctest|sudo-recipe-ctest|full-cli-cache-stats|full-cli-cache-counters|full-compile-inventory)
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
    printf 'CI_FULL_PHASE mode=%s phase=%s seconds=%s status=%s\n' \
        "${mode:-baseline}" "$label" "$((SECONDS - started))" "$status"
    return "$status"
}

# Only the source worker writes the checkout. Package tools use the
# root control file and work outside the source tree. Join both workers
# before verifying revisions, including when either worker fails.
(
    cd "$DARLING_SRC"
    run_logged submodule-remotes python3 tools/configure-submodule-remotes.py
    if [[ "$mode" == baseline ]]; then
        run_logged submodules git submodule update --init --recursive --depth=1 --jobs="$JOBS"
    else
        export GIT_LFS_SKIP_SMUDGE=1 CI_SOURCE_WORKERS=6 CI_SOURCE_FIRST_TIMEOUT=55
        run_logged submodules timeout -k 5s 20m bash "$recipe/ci-checkout-submodules.sh" 6
        unset GIT_LFS_SKIP_SMUDGE
    fi
    run_logged source-lfs git lfs pull
    run_logged submodule-lfs bash "$recipe/pull-submodule-lfs.sh"
) &
sources_pid=$!

# Build dependency packaging happens outside the checkout so its temporary
# .changes/.buildinfo files cannot contaminate the source receipt.
install_build_dependencies() (
    cd "$work/dependencies"
    host_packages=(binutils-m68k-linux-gnu bison libboost-wave-dev libboost-filesystem-dev
                   libboost-thread-dev libboost-regex-dev libboost-program-options-dev
                   libopenblas0-pthread liblapacke libyuv0)
    if [[ "$mode" == baseline ]]; then
        run_logged project-build-dependencies sudo -n mk-build-deps -i -r \
            -t 'apt-get --no-install-recommends -y' "$DARLING_SRC/debian/control"
        run_logged host-test-dependencies sudo -n apt-get install -y --no-install-recommends --no-remove \
            "${host_packages[@]}"
    else
        source "$recipe/ci-host-apt.sh"
        run_logged project-build-dependencies ci_host_apt_install -y --no-install-recommends --no-remove \
            build-dep "$DARLING_SRC/"
        dpkg-checkbuilddeps "$DARLING_SRC/debian/control"
        run_logged host-test-dependencies ci_host_apt_install -y --no-install-recommends --no-remove install \
            "${host_packages[@]}"
    fi
)
install_build_dependencies &
packages_pid=$!

source_status=0
package_status=0
wait "$sources_pid" || source_status=$?
wait "$packages_pid" || package_status=$?
printf 'Source checkout status=%s, dependency status=%s\n' "$source_status" "$package_status"
(( source_status == 0 && package_status == 0 ))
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

[[ ! -e "$build" && ! -e "$SUDO_SRC" && ! -e "$BUILD_DIR" && ! -e "$STAGE_DIR" ]]
# The CFM checks compare emitted words with the pinned Darwin assembler.
# Keep its tools outside the CLI prefix and off the guest build's PATH.
ppc_tools="$work/ppc-tools"
prep_started=$SECONDS
assembler_jobs=$JOBS
prep_overlap=false
prep_default=${CI_FULL_PREP_DEFAULT:-false}
case "$prep_default" in
    false) ;;
    true) [[ "$GITHUB_REF" == refs/heads/work/sudo-managed-exec ]] ;;
    *) exit 64 ;;
esac
# The qualified active-branch default or explicit candidate may overlap the
# out-of-tree assembler build and CLI configure. Reserve one configure CPU.
if [[ ( "$tuning" == prep-overlap || "$prep_default" == true ) && "$JOBS" -ge 4 ]]; then
    assembler_jobs=$((JOBS - 1))
    prep_overlap=true
fi
run_host_assembler() {
    run_logged host-assembler env PPC_TC_PREFIX="$ppc_tools" PPC_TC_WORK="$work/ppc-work" \
        PPC_TC_JOBS="$assembler_jobs" bash "$DARLING_SRC/tools/ppc-toolchain/build.sh" cctools || return $?
    [[ -x "$ppc_tools/bin/powerpc-apple-darwin8-as" ]]
}
if [[ "$prep_overlap" == true ]]; then
    # The worker writes only its private prefix and build directory. It is
    # not on the CLI compiler PATH and has no guest runtime or receipt.
    run_host_assembler >"$work/logs/assembler-console.log" 2>&1 &
    assembler_pid=$!
else
    run_host_assembler
fi
# Keep the exact optimized-with-debug-information configuration.
# The candidate reduces only debug metadata, not optimization, assertions,
# target membership, install contents, test membership, or guest gates.
debug_options=()
if [[ "$mode" == lean-debug || "$mode" == cache-cold || "$mode" == cache-warm ]]; then
    for language in C CXX OBJC OBJCXX; do
        debug_options+=("-DCMAKE_${language}_FLAGS_RELWITHDEBINFO=-O2 -gline-tables-only -DNDEBUG")
    done
fi
cache_flag=ON
if [[ "$mode" == cache-cold || "$mode" == cache-warm ]]; then
    # Cache only compiler objects. Fresh CMake, linkage, installation, signing,
    # source/run receipts and every host/guest gate remain mandatory.
    source "$recipe/ci-full-cache.sh"
    full_cache_environment
    cache_flag=OFF
fi
# The real CLI plan is an independent, explicit qualification.  A plan
# generator failure must stop that candidate rather than silently configure
# an ordinary build and claim protected image coverage.
image_plan=OFF
case "${CI_NATIVE_LEGACY_PLAN:-false}" in
    false) ;;
    true)
        [[ "$GITHUB_REF" == refs/heads/work/sudo-managed-exec ]]
        image_plan=ON ;;
    *) exit 64 ;;
esac
cost_options=()
cost_default=${CI_FULL_COST_DEFAULT:-false}
case "$cost_default" in
    false) ;;
    true) [[ "$GITHUB_REF" == refs/heads/work/sudo-managed-exec ]] ;;
    *) exit 64 ;;
esac
if [[ "$tuning" == cost-priority || "$cost_default" == true ]]; then
    run_logged ctest-cost-fixture bash "$recipe/tests/ctest-cost-priority.sh"
    cost_options+=(-DDARLING_CI_CTEST_COST_PRIORITY=ON)
fi
inventory_options=()
inventory_requested=${CI_FULL_BUILD_INVENTORY:-false}
case "$inventory_requested" in
    false) ;;
    true)
        [[ "$GITHUB_REF" == refs/heads/work/sudo-managed-exec ]]
        inventory_options+=(-DCMAKE_EXPORT_COMPILE_COMMANDS=ON) ;;
    *) exit 64 ;;
esac
metadata_options=()
metadata_test_grouping=0
if [[ "$tuning" == metadata-grouping ]]; then
    metadata_options+=(-DDARLING_CI_METADATA_SINGLE_PASS=ON)
    metadata_test_grouping=1
fi
if [[ "$tuning" == metadata-shards && "$JOBS" -ge 4 ]]; then
    metadata_options+=(-DDARLING_CI_METADATA_TEST_SHARDS=ON)
fi
if [[ "$tuning" == object-reuse || "$tuning" == object-reuse-extended ]]; then
    metadata_options+=(-DDSERVER_CREDENTIAL_FORK_TEST_OBJECT_REUSE=ON)
fi
if [[ "$tuning" == object-reuse-extended ]]; then
    metadata_options+=(-DMLDR_TEST_OBJECT_REUSE=ON)
fi
printf 'CI_FULL_TUNING metadata_test_grouping=%s metadata_options=%s\n' "$metadata_test_grouping" "${metadata_options[*]}"
# A warm Ninja experiment reuses only compiler objects, never a build
# directory or link/install output. A cold auto fallback retains Make.
generator='Unix Makefiles'
if [[ "$tuning" == warm-ninja && "$mode" == cache-warm ]]; then
    generator=Ninja
fi
printf 'CI_FULL_TUNING generator=%s cost_priority=%s\n' "$generator" "${#cost_options[@]}"
configure_args=(-G "$generator" \
        -DCMAKE_INSTALL_PREFIX="$DARLING_PREFIX" -DCOMPONENTS=cli \
        -DDARLING_GENERATE_CLI_IMAGE_DECLARATIONS="$image_plan" -DDARLING_HELD_PATH_METADATA="$image_plan" \
        -DDARLING_ARCHS=x86_64 -DCMAKE_BUILD_TYPE=RelWithDebInfo \
        -DMACFORK_BUILD_REZ=ON \
        -DSWIFT_TOOLCHAIN=OFF -DENABLE_METAL=OFF -DDARLING_NO_CCACHE="$cache_flag" \
        -DDSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION=ON \
        -DCMAKE_RULE_MESSAGES=OFF -DCMAKE_C_COMPILER=/usr/bin/clang -DCMAKE_CXX_COMPILER=/usr/bin/clang++ \
        "${debug_options[@]}" "${cost_options[@]}" "${metadata_options[@]}" "${inventory_options[@]}")
# Record the exact argument vector for the independent native-generation server.
# NUL delimiting preserves spaces in flags without eval or shell re-parsing.
if [[ "$image_plan" == ON ]]; then
    (umask 077; printf '%s\0' "${configure_args[@]}" >"$work/results/native-cli-configure.args")
fi
run_logged configure env CFLAGS= CXXFLAGS= CPPFLAGS= LDFLAGS= OBJCFLAGS= OBJCXXFLAGS= \
    cmake -S "$DARLING_SRC" -B "$build" "${configure_args[@]}"
# Join before the source build even if the assembler has already exited.
# On earlier failure the EXIT trap drains it and preserves the failure.
join_assembler
printf 'CI_FULL_PREPARATION overlap=%s assembler_jobs=%s seconds=%s\n' \
    "$prep_overlap" "$assembler_jobs" "$((SECONDS - prep_started))"
if [[ "$image_plan" == ON ]]; then
    plan="$build/guest-image/declarations.json"
    [[ -f "$plan" && ! -L "$plan" ]]
    sha256sum "$plan" >"$work/results/native-cli-plan.sha256"
    cat "$work/results/native-cli-plan.sha256"
fi
compile_jobs=$JOBS
# Cache-hit work has different CPU/I/O behavior from cold compilation.
# Only the explicit warm lane tests modest oversubscription on roomy hosts.
if [[ ( "$tuning" == warm-six || "$tuning" == warm-six-overlap ) && "$mode" == cache-warm && "$JOBS" == 4 ]]; then
    available=$(awk '/^MemAvailable:/ { print $2 }' /proc/meminfo)
    if [[ "$available" =~ ^[0-9]+$ ]] && (( available >= 8 * 1024 * 1024 )); then
        compile_jobs=6
    fi
fi
printf 'CI_FULL_TUNING compile_jobs=%s\n' "$compile_jobs"
# Bash time measures the actual complete build and its child processes.
# The same command and status are preserved (including a failing build).
run_logged darling-build bash -c 'TIMEFORMAT="CI_FULL_BUILD_CPU wall=%3R user=%3U sys=%3S"; time "$@"' _ \
    cmake --build "$build" --parallel "$compile_jobs"
if [[ "$inventory_requested" == true ]]; then
    # Performance observations never stand in for a qualification receipt.
    run_logged full-compile-inventory python3 -I -B "$recipe/ci-compile-inventory.py" \
        --build "$build" --source "$DARLING_SRC" || \
        printf 'Compilation inventory unavailable; full qualification continues unchanged.\n'
fi
if [[ "$cache_flag" == OFF ]]; then
    run_logged full-cli-cache-stats /usr/bin/ccache --show-stats
    run_logged full-cli-cache-counters /usr/bin/ccache --print-stats
    unset CCACHE_CONFIGPATH
fi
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

suite_started=$SECONDS
core_status=0
core_workers=$JOBS
recipe_workers=4
recipe_make_jobs=$JOBS
overlap=false
if [[ "$tuning" == host-overlap || "$tuning" == warm-six-overlap ]] && (( JOBS >= 4 )); then
    core_workers=$((JOBS / 2))
    recipe_workers=$((JOBS - core_workers))
    recipe_make_jobs=$recipe_workers
    overlap=true
fi
printf 'CI_FULL_TUNING host_workers=%s recipe_workers=%s overlap=%s\n' "$core_workers" "$recipe_workers" "$overlap"
run_core_tests() {
    local result=0
    # The metadata candidate also exercises its actual finalizer in all
    # fixture projects using the shared declarations test helper.
    run_logged darling-ctest env DARLING_PPC_TOOLCHAIN="$ppc_tools" \
        DARLING_CI_TEST_METADATA_GROUPING="$metadata_test_grouping" \
        ctest --test-dir "$build" --parallel "$core_workers" \
        --output-on-failure --no-tests=error --timeout 180 \
        --output-junit "$work/results/darling-ctest.xml" || result=$?
    printf '%s\n' "$result" >"$work/results/darling-ctest.status"
    return "$result"
}
if [[ "$overlap" == true ]]; then
    # Host tests use their own build/fixture directories. The independent
    # upstream recipe stages into a separate fresh directory, not the runtime.
    # Join both suites before phase sealing or any guest execution.
    run_core_tests >"$work/logs/core-console.log" 2>&1 &
    core_pid=$!
else
    run_core_tests || core_status=$?
fi

git init "$SUDO_SRC"
git -C "$SUDO_SRC" remote add origin https://github.com/sudo-project/sudo.git
run_logged sudo-source git -C "$SUDO_SRC" fetch --no-tags --depth=1 origin "$sudo_commit"
git -C "$SUDO_SRC" checkout --detach FETCH_HEAD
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
run_logged sudo-recipe-ctest env JOBS="$recipe_make_jobs" ctest --test-dir "$work/recipe-ctest" --parallel "$recipe_workers" \
    --output-on-failure --no-tests=error \
    --output-junit "$work/results/sudo-recipe-ctest.xml" || recipe_status=$?
printf '%s\n' "$recipe_status" >"$work/results/sudo-recipe-ctest.status"
if [[ -n "$core_pid" ]]; then
    wait "$core_pid" || core_status=$?
    core_pid=
    cat "$work/logs/core-console.log"
fi
printf 'CI_FULL_TUNING suites_wall_seconds=%s\n' "$((SECONDS - suite_started))"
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

