#!/bin/bash
# Full core rebuild/install and guest comparison, in a disposable hosted runner.
# Usage: qualify-stat-ownership.sh
# Prerequisites: prepare-runtime.sh and bootstrap-sdk.sh from this experiment.
set -euo pipefail
ulimit -c 0

: "${SUDO_DARLING_EXPERIMENT:?Set the isolated experiment directory}"
: "${DARLING_SRC:?Set the pinned Darling source directory}"
[[ $# == 0 ]]
[[ ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]]
[[ $(uname -m) == x86_64 && $(id -u) != 0 ]]
[[ $(. /etc/os-release; printf '%s:%s' "$ID" "$VERSION_ID") == ubuntu:26.04 ]]
baseline=bfd3cae463fd45a4cfd1b164d438e68b73e35ab6
baseline_xnu=bca1777f5070e5c477780861cda2346511f03043
candidate=0bcc35a4c73d270c88be2c044a35a9fb21f9a5e0
candidate_base=721dad4c7d1d5f7b95ad7a74d7b7148deb97ea73
[[ $(git -C "$DARLING_SRC" rev-parse HEAD) == "$baseline" ]]
[[ $(git -C "$DARLING_SRC" remote get-url origin) == https://github.com/darlinghq/darling.git ]]
DARLING_ROOT=${DARLING_ROOT:-/usr/libexec/darling}
[[ $DARLING_ROOT == /usr/libexec/darling && -x /usr/bin/darling ]]
launcher=/usr/bin/darling
work="$SUDO_DARLING_EXPERIMENT/stat-ownership"
[[ ! -e $work && ! -e "$DARLING_ROOT/opt/stat-ownership-fixtures" ]]
mkdir -p "$work/logs" "$work/results" "$work/bin"
build="$work/build"
xnu="$DARLING_SRC/src/external/xnu"
conversion=darling/src/libsystem_kernel/emulation/src/conversion/stat/common.c
test_source=darling/tests/stat-ownership.c
active_prefix=
unset DARLING_NONROOT DARLING_ROOTLESS LD_LIBRARY_PATH LD_PRELOAD
export DSERVER_LOG_LEVEL=debug

run_logged() {
    local label=$1 status=0
    shift
    printf '\nRunning %s: %s\n' "$label" "$*"
    "$@" >"$work/logs/$label.log" 2>&1 || status=$?
    if (( status == 0 )); then
        tail -n 12 "$work/logs/$label.log"
    else
        tail -n 160 "$work/logs/$label.log"
    fi
    return "$status"
}

assert_stopped() {
    sudo -n python3 - "$DARLING_ROOT" "$launcher" <<'PY'
import os
from pathlib import Path
import sys
root = os.path.realpath(sys.argv[1]) + "/"
launcher = Path(sys.argv[2])
owned = {os.path.realpath(launcher), os.path.realpath(launcher.with_name("darlingserver"))}
survivors = []
for entry in Path("/proc").iterdir():
    if not entry.name.isdigit():
        continue
    try:
        executable = os.readlink(entry / "exe").removesuffix(" (deleted)")
    except (FileNotFoundError, ProcessLookupError):
        continue
    if executable in owned or executable.startswith(root):
        survivors.append((entry.name, executable))
if survivors:
    raise SystemExit(f"Darling processes survived shutdown: {survivors}")
print("Verified Darling shutdown")
PY
}

guest_diagnostics() {
    local name directory
    [[ -n $active_prefix ]] || return 0
    printf '\nNative lower/upper ownership for %s\n' "$active_prefix"
    for name in System/Library/LaunchDaemons Library/LaunchDaemons; do
        stat -c '%u:%g:%a %F %n' "$DARLING_ROOT/$name" "$active_prefix/$name" || true
    done
    if [[ -s "$work/logs/launchctl-ownership.log" ]]; then
        printf '\nGuest launchctl ownership rejection\n'
        tail -c 32768 "$work/logs/launchctl-ownership.log" || true
    fi
    for directory in private/var/log var/log; do
        for name in dserver.log shellspawn.log launchd-pid1.crash com.apple.launchd/launchd-debug.root.log; do
            if [[ -f "$active_prefix/$directory/$name" ]]; then
                printf '\nGuest diagnostic: %s/%s\n' "$directory" "$name"
                tail -c 32768 "$active_prefix/$directory/$name" || true
            fi
        done
    done
}

stop_guest() {
    local status=0
    [[ -n $active_prefix ]] || { assert_stopped; return; }
    guest_diagnostics
    DPREFIX="$active_prefix" timeout -s KILL 30 "$launcher" shutdown </dev/null \
        >"$work/logs/shutdown-$(basename "$active_prefix").log" 2>&1 || status=$?
    cat "$work/logs/shutdown-$(basename "$active_prefix").log"
    assert_stopped || return 1
    active_prefix=
    return "$status"
}

cleanup() {
    local status=$?
    trap - EXIT
    stop_guest || status=1
    exit "$status"
}
trap cleanup EXIT
assert_stopped

# These are the normal distribution build dependencies. They are installed only
# in this disposable VM; no local development host is reconfigured.
run_logged build-dependencies sudo -n apt-get install -y --no-install-recommends \
    devscripts equivs debhelper git-lfs automake xdg-user-dirs
(
    cd "$DARLING_SRC"
    run_logged project-build-dependencies sudo -n mk-build-deps -i -r \
        -t 'apt-get --no-install-recommends -y' debian/control
)
sudo -n apt-get clean
unset GIT_LFS_SKIP_SMUDGE
run_logged submodules git -C "$DARLING_SRC" submodule update --init --recursive --depth=1 --jobs=8
run_logged source-lfs git -C "$DARLING_SRC" lfs pull
run_logged submodule-lfs git -C "$DARLING_SRC" submodule foreach --recursive 'git lfs pull'
[[ $(git -C "$xnu" rev-parse HEAD) == "$baseline_xnu" ]]
git -C "$xnu" diff --exit-code
git -C "$xnu" diff --cached --exit-code
run_logged candidate-fetch git -C "$xnu" fetch --no-tags --depth=3 \
    https://github.com/burdettadam/darling-xnu.git "$candidate"
git -C "$xnu" merge-base --is-ancestor "$candidate_base" "$candidate"
[[ $(git -C "$xnu" diff --name-only "$candidate_base" "$candidate") == \
    "$(printf '%s\n%s' "$conversion" "$test_source")" ]]
# Retain the runtime's original source cohort. Only the reviewed conversion
# change is applied; no newer server protocol or unrelated XNU change enters.
git -C "$xnu" diff "$candidate_base" "$candidate" -- "$conversion" >"$work/stat-ownership.patch"
git -C "$xnu" show "$candidate:$test_source" >"$work/stat-ownership.c"
git -C "$xnu" apply --check "$work/stat-ownership.patch"
[[ $(git -C "$xnu" apply --numstat "$work/stat-ownership.patch" | cut -f3) == "$conversion" ]]
df -h "$work"
free_bytes=$(df --output=avail -B1 "$work" | tail -n 1)
(( free_bytes >= 18 * 1024 * 1024 * 1024 )) || {
    echo 'Insufficient free disk for the full core build/install budget.' >&2
    exit 1
}
sha256sum "$work/stat-ownership.patch" "$work/stat-ownership.c" "$xnu/$conversion"
printf 'Darling baseline %s; XNU baseline %s; reviewed XNU candidate %s (base %s).\n' \
    "$baseline" "$baseline_xnu" "$candidate" "$candidate_base"
if [[ -n ${GITHUB_STEP_SUMMARY:-} ]]; then
    printf '## Source cohort\n\nDarling `%s`, XNU `%s`. Applied only the stat conversion diff from candidate `%s` (base `%s`); its test is used unchanged. This qualifies that patch against the pinned runtime cohort, not the entire newer XNU revision.\n\n' \
        "$baseline" "$baseline_xnu" "$candidate" "$candidate_base" >>"$GITHUB_STEP_SUMMARY"
fi

# Apply identical logging-only instrumentation before both full core builds.
# Preserve launchctl's comparisons and rejection; this run diagnoses the failure.
python3 "$(dirname "$0")/instrument-launchctl.py" \
    "$DARLING_SRC/src/launchd/support/launchctl.c" "$work/logs/launchctl-ownership.log"
if [[ -n ${GITHUB_STEP_SUMMARY:-} ]]; then
    printf 'Both core phases include identical logging-only instrumentation at launchctl ownership rejection; no guard or acceptance behavior changes.\n\n' >>"$GITHUB_STEP_SUMMARY"
fi

# core contains the complete libSystem/dyld/native-runtime dependency closure.
# The pinned CLI packages supply unchanged shell/stat/sudo guest programs.
# Both phases build ALL targets and use the normal top-level install. In
# particular this rebuilds both dynamic system_kernel and dyld's static copy.
run_logged configure env CFLAGS= CXXFLAGS= CPPFLAGS= LDFLAGS= OBJCFLAGS= OBJCXXFLAGS= \
    cmake -S "$DARLING_SRC" -B "$build" -G 'Unix Makefiles' \
        -DCMAKE_INSTALL_PREFIX=/usr -DCOMPONENTS=core \
        -DDARLING_ARCHS=x86_64 -DCMAKE_BUILD_TYPE=RelWithDebInfo \
        -DSWIFT_TOOLCHAIN=OFF -DENABLE_METAL=OFF -DDARLING_NO_CCACHE=ON \
        -DCMAKE_C_COMPILER=/usr/bin/clang -DCMAKE_CXX_COMPILER=/usr/bin/clang++

build_install() {
    local phase=$1
    assert_stopped
    run_logged "$phase-build" cmake --build "$build" --parallel "$(nproc)"
    # A short install timeout would leave an invalid partially installed tree.
    run_logged "$phase-install" sudo -n cmake --install "$build"
    [[ $(stat -c '%u:%g:%a' "$launcher") == 0:0:4755 ]]
    cmp "$build/src/external/xnu/darling/src/libsystem_kernel/libsystem_kernel.dylib" \
        "$DARLING_ROOT/usr/lib/system/libsystem_kernel.dylib"
    cmp "$build/src/external/dyld/dyld" "$DARLING_ROOT/usr/lib/dyld"
    sha256sum "$xnu/$conversion" "$DARLING_ROOT/usr/lib/system/libsystem_kernel.dylib" \
        "$DARLING_ROOT/usr/lib/dyld" >"$work/results/$phase-images.sha256"
    cat "$work/results/$phase-images.sha256"
}

ctest_phase() {
    local phase=$1 status=0
    run_logged "$phase-ctest" ctest --test-dir "$build" --output-on-failure \
        --no-tests=error --timeout 180 --output-junit "$work/results/$phase-ctest.xml" || status=$?
    printf '%s\n' "$status" >"$work/results/$phase-ctest.status"
    [[ -s "$work/results/$phase-ctest.xml" ]]
}

run_case() {
    local phase=$1 name=$2 launcher_status=0 guest_status
    shift 2
    timeout -s KILL 45 "$launcher" shell /bin/sh -c '
        status_file=$1
        shift
        "$@"
        status=$?
        printf "%s\n" "$status" > "$status_file"
        exit "$status"
    ' sh "/Volumes/SystemRoot$work/results/$phase-$name.status" "$@" \
        </dev/null >"$work/logs/$phase-$name.log" 2>&1 || launcher_status=$?
    cat "$work/logs/$phase-$name.log"
    [[ -f "$work/results/$phase-$name.status" ]]
    guest_status=$(cat "$work/results/$phase-$name.status")
    printf '%s\t%s\t%s\n' "$name" "$launcher_status" "$guest_status" \
        >>"$work/results/$phase-status.tsv"
    # Exit 1 is an assertion mismatch. Setup failure, signal or timeout invalidates
    # the comparison; it must never be accepted as the expected baseline failure.
    [[ $guest_status == 0 || $guest_status == 1 ]]
    [[ $launcher_status == 0 || $launcher_status == "$guest_status" ]]
}

guest_phase() {
    local phase=$1 status=0 mode abi fixture uid gid
    local -a command_prefix
    active_prefix="$work/prefix-$phase"
    [[ ! -e $active_prefix ]]
    export DPREFIX=$active_prefix
    # Match the cold-start bound in run-guest.sh.
    timeout -s KILL 95 "$launcher" shell /usr/bin/id </dev/null \
        >"$work/logs/$phase-startup.log" 2>&1 || status=$?
    cat "$work/logs/$phase-startup.log"
    if (( status != 0 )); then
        echo "The $phase source-built core did not start; no ownership conclusion is valid." >&2
        return "$status"
    fi
    for mode in ordinary root selected; do
        command_prefix=()
        case "$mode" in
            ordinary) uid=$(id -u); gid=$(id -g) ;;
            root) command_prefix=(/usr/bin/sudo); uid=0; gid=0 ;;
            selected) command_prefix=(/usr/bin/sudo -u 123 -g 456); uid=123; gid=456 ;;
        esac
        status=0
        timeout -s KILL 45 "$launcher" shell "${command_prefix[@]}" /bin/sh -c \
            '/usr/bin/id -u; /usr/bin/id -g' </dev/null \
            >"$work/logs/$phase-$mode-identity.log" 2>&1 || status=$?
        cat "$work/logs/$phase-$mode-identity.log"
        (( status == 0 ))
        printf '%s\n%s\n' "$uid" "$gid" >"$work/results/identity.expected"
        cmp "$work/results/identity.expected" "$work/logs/$phase-$mode-identity.log"
        for abi in inode64 legacy; do
            for fixture in root other; do
                if [[ $fixture == root ]]; then uid=0; gid=0; else uid=12345; gid=23456; fi
                run_case "$phase" "$mode-$abi-$fixture" "${command_prefix[@]}" \
                    "/Volumes/SystemRoot$work/bin/stat-$abi" \
                    "/opt/stat-ownership-fixtures/$fixture" "$uid" "$gid"
            done
        done
    done
    stop_guest
}

build_install baseline
sudo -n install -d -m 755 "$DARLING_ROOT/opt/stat-ownership-fixtures"
printf 'Known native ownership fixture.\n' >"$work/fixture"
sudo -n install -o 0 -g 0 -m 644 "$work/fixture" "$DARLING_ROOT/opt/stat-ownership-fixtures/root"
sudo -n install -o 12345 -g 23456 -m 644 "$work/fixture" "$DARLING_ROOT/opt/stat-ownership-fixtures/other"
stat -c '%u:%g:%a %n' "$DARLING_ROOT/opt/stat-ownership-fixtures/"{root,other}
ln -s "$DARLING_ROOT/Library/Developer/DarlingCLT/usr/bin/ld" "$work/bin/ld"
sdk="$DARLING_SRC/Developer/Platforms/MacOSX.platform/Developer/SDKs/MacOSX.sdk"
for abi in inode64 legacy; do
    flags=()
    [[ $abi != legacy ]] || flags=(-D_DARWIN_NO_64_BIT_INODE)
    /usr/bin/clang -target x86_64-apple-macos10.15 -isysroot "$sdk" \
        -D__DARWIN_ONLY_UNIX_CONFORMANCE=1 -B"$work/bin" \
        -Wall -Wextra -Werror "${flags[@]}" "$work/stat-ownership.c" \
        -Wl,-syslibroot,"$DARLING_ROOT" -o "$work/bin/stat-$abi"
    "$build/src/buildtools/adhoc-sign" "$work/bin/stat-$abi"
done
sha256sum "$work/bin/stat-inode64" "$work/bin/stat-legacy"
ctest_phase baseline
guest_phase baseline
python3 "$(dirname "$0")/report-stat-ownership.py" "$work" baseline

git -C "$xnu" apply "$work/stat-ownership.patch"
git -C "$xnu" diff --check
git -C "$xnu" diff --stat
build_install fixed
ctest_phase fixed
guest_phase fixed
python3 "$(dirname "$0")/report-stat-ownership.py" "$work" fixed
