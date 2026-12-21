#!/bin/sh
# Verify the actual CMake source overlay against the disposable exact-pin tree.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
root=$(CDPATH= cd -- "$here/../../.." && pwd)
expected=$1
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
mkdir "$tmp/project"
cat > "$tmp/project/CMakeLists.txt" <<'CMAKE'
cmake_minimum_required(VERSION 3.13)
project(CheckInstallerStage NONE)
include("${CANDIDATE}/StageInstaller.cmake")
darling_stage_archive_installer("${UPSTREAM}" "${CMAKE_BINARY_DIR}/installer" "${CANDIDATE}")
add_custom_target(check-stage ALL COMMAND "${CMAKE_COMMAND}" -E echo "installer graph valid")
CMAKE
for run in first second; do
    cmake -G Ninja -S "$tmp/project" -B "$tmp/build" \
        -DCANDIDATE="$here" -DUPSTREAM="$root/src/external/installer"
    cmake --build "$tmp/build"
    cmp "$expected/CMakeLists.txt" "$tmp/build/installer/CMakeLists.txt"
    cmp "$expected/installer.8" "$tmp/build/installer/installer.8"
    diff -r "$expected/src" "$tmp/build/installer/src"
    if [ -d "$expected/cmake_modules" ]; then
        diff -r "$expected/cmake_modules" "$tmp/build/installer/cmake_modules"
    fi
done
echo "PASS: installer CMake overlay matches exact-pin patch on initial and repeat Ninja configure"
