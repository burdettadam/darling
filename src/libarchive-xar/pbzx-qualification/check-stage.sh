#!/bin/sh
# Compare the exact guest-selected delta with the full host patch, twice.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
source=$1
patched=$2
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
mkdir "$tmp/project" "$tmp/project/alias"
# Generate with Ninja, not Make: duplicate output paths only fail at Ninja parse time.
cat > "$tmp/project/CMakeLists.txt" <<'CMAKE'
cmake_minimum_required(VERSION 3.13)
project(CheckGuestPBZX NONE)
include("${HELPER}/StagePBZX.cmake")
get_filename_component(canonical "${UPSTREAM}" ABSOLUTE)
get_filename_component(parent "${canonical}" DIRECTORY)
get_filename_component(basename "${canonical}" NAME)
darling_stage_pbzx("${parent}/${basename}/../${basename}" "${CMAKE_BINARY_DIR}/staged"
    "${HELPER}/pbzx-chunk-decoding.patch" sources includes manifest)
list(LENGTH sources n)
if(NOT n EQUAL 4)
    message(FATAL_ERROR "Expected exactly four PBZX compilation units")
endif()
file(READ "${manifest}" manifest_text)
string(REGEX MATCH "SET\\(libarchive_SOURCES[^)]*\\)" common "${manifest_text}")
string(REGEX MATCHALL "[a-zA-Z0-9_]+\\.c" names "${common}")
list(LENGTH names count)
if(NOT count EQUAL 124)
    message(FATAL_ERROR "Expected exactly 124 common sources")
endif()
add_custom_target(stage-check ALL COMMAND "${CMAKE_COMMAND}" -E echo "stage graph valid")
CMAKE
for run in first second; do
    cmake -G Ninja -S "$tmp/project" -B "$tmp/build" -DHELPER="$here" -DUPSTREAM="$source"
    cmake --build "$tmp/build"
    for file in Makefile.am contrib/android/Android.mk libarchive/CMakeLists.txt \
        libarchive/archive.h libarchive/archive_read_append_filter.c \
        libarchive/archive_read_support_filter_all.c \
        libarchive/archive_read_support_filter_by_code.c \
        libarchive/archive_read_support_filter_pbzx.c; do
        cmp "$tmp/build/staged/$file" "$patched/$file"
    done
done
echo "PASS: guest staging matches full upstream patch on initial and repeat configure"
