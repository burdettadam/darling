#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
set -eu
cd "$(dirname "$0")/.."
arm=${1:?Pass the absolute path to astcenc 5.7.1 Source}
ref=${2:?Pass the original codec directory for differential testing}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cc=${CC:-cc}
cxx=${CXX:-c++}
for file in "$ref"/src/astc_*.c; do
    "$cc" -std=c99 -O2 -Iinclude -Ddtc_astc_decode_ex=reference_decode_ex \
        -Ddtc_astc_decode_block=reference_decode_block -Ddtc_astc_decode=reference_decode \
        -c "$file" -o "$tmp/$(basename "$file" .c).o"
done
"$cxx" -std=c++14 -O2 -ffp-contract=off -ffunction-sections -fdata-sections \
    -Iinclude -I"$arm" -pthread \
    -c src/astc_arm.cpp -o "$tmp/adapter.o"
for file in "$arm"/astcenc_*.cpp; do
    "$cxx" -std=c++14 -O2 -ffp-contract=off -ffunction-sections -fdata-sections \
        -pthread -c "$file" \
        -o "$tmp/$(basename "$file" .cpp).o"
done
"$cxx" -std=c++14 -O2 -Iinclude tests/arm_compare.cpp "$tmp"/*.o -pthread -o "$tmp/compare"
"$tmp/compare"
for test in tests/test_astc_decode.c tests/test_astc_file.c tests/test_astc_image.c tests/test_vectors.c; do
    "$cc" -std=c99 -Isrc -Iinclude -c "$test" -o "$tmp/unit.obj"
    "$cxx" "$tmp/unit.obj" "$tmp"/*.o -pthread -o "$tmp/unit"
    "$tmp/unit"
done
# Identical stripped host harnesses with linker garbage collection.
"$cc" -O2 -Isrc -Iinclude -c "$ref/src/astc_decode.c" -o "$tmp/original.obj"
"$cxx" -std=c++14 -O2 -Iinclude -c tests/bench_arm.cpp -o "$tmp/bench.obj"
"$cxx" -s -Wl,--gc-sections -pthread "$tmp/bench.obj" "$tmp/original.obj" \
    "$tmp"/astc_*.o -o "$tmp/reference"
"$cxx" -s -Wl,--gc-sections -pthread "$tmp/bench.obj" "$tmp/adapter.o" \
    "$tmp/astc_file.o" "$tmp"/astcenc_*.o -o "$tmp/arm"
for impl in reference arm; do
    stat -c '%n %s bytes' "$tmp/$impl"
    "$tmp/$impl" tests/vectors/alpha_6x5_srgb_exh.astc tests/vectors/blobs_4x4_lin_exh.astc \
        tests/vectors/noise_12x12_lin_fast.astc
done
