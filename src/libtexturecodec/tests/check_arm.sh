#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
set -eu
cd "$(dirname "$0")/.."
arm=${1:?Pass the absolute path to astcenc 5.7.1 Source}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cc=${CC:-cc}
cxx=${CXX:-c++}
for file in src/astc_*.c; do
    "$cc" -std=c99 -O2 -Iinclude -Ddtc_astc_decode_ex=reference_decode_ex \
        -Ddtc_astc_decode_block=reference_decode_block -Ddtc_astc_decode=reference_decode \
        -c "$file" -o "$tmp/$(basename "$file" .c).o"
done
"$cxx" -std=c++14 -O2 -ffp-contract=off -DASTCENC_SSE=0 -DASTCENC_AVX=0 \
    -DASTCENC_POPCNT=0 -DASTCENC_F16C=0 -Iinclude -I"$arm" -pthread \
    -c src/astc_arm.cpp -o "$tmp/adapter.o"
for file in "$arm"/astcenc_*.cpp; do
    "$cxx" -std=c++14 -O2 -ffp-contract=off -DASTCENC_SSE=0 -DASTCENC_AVX=0 \
        -DASTCENC_POPCNT=0 -DASTCENC_F16C=0 -pthread -c "$file" \
        -o "$tmp/$(basename "$file" .cpp).o"
done
"$cxx" -std=c++14 -O2 -Iinclude tests/arm_compare.cpp "$tmp"/*.o -pthread -o "$tmp/compare"
"$tmp/compare"
for test in tests/test_astc_decode.c tests/test_astc_file.c; do
    "$cc" -std=c99 -Isrc -Iinclude -c "$test" -o "$tmp/unit.obj"
    "$cxx" "$tmp/unit.obj" "$tmp"/*.o -pthread -o "$tmp/unit"
    "$tmp/unit"
done
