#!/usr/bin/env bash
# Native API regression check. This does not replace a Mach-O guest build.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cc=${CC:-cc}
read -r -a flags <<< "${CFLAGS:--O2}"
lz4="$root/src/external/lz4/lib"
lzfse="$root/src/external/lzfse/src"
src="$root/src/libcompression"
# The real public header only needs these Darwin annotation macros.
mkdir -p "$tmp/include/os"
printf '#ifndef __has_feature\n#define __has_feature(x) 0\n#endif\n' > "$tmp/include/os/base.h"
printf '#define __OSX_AVAILABLE_STARTING(a,b)\n' > "$tmp/include/Availability.h"
# Compile the actual API and bundled codecs, linking native zlib, liblzma
# and Brotli. No test-only changes to the API implementation are needed.
"$cc" "${flags[@]}" -fPIC -shared \
    -I"$tmp/include" -I"$src/include" -I"$lz4" -I"$lzfse" \
    "$src/src/compression.c" "$src/src/bv4.c" "$lz4/lz4.c" \
    "$lzfse/lzfse_decode.c" "$lzfse/lzfse_decode_base.c" \
    "$lzfse/lzfse_encode.c" "$lzfse/lzfse_encode_base.c" \
    "$lzfse/lzfse_fse.c" "$lzfse/lzvn_decode_base.c" "$lzfse/lzvn_encode_base.c" \
    -lz -llzma -lbrotlienc -lbrotlidec -o "$tmp/libcompression-native.so"
for name in compression_lz4_lzma compression_stream_brotli compression_stream_lzfse; do
    "$cc" "${flags[@]}" -I"$tmp/include" -I"$src/include" \
        "$root/tests/src/$name.c" "$tmp/libcompression-native.so" \
        -o "$tmp/$name"
    echo "Running $name"
    "$tmp/$name"
done
