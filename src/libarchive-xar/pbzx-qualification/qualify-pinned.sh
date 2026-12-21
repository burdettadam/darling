#!/bin/sh
# Qualify the actual published dependency pin.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root=$(CDPATH= cd -- "$here/../../.." && pwd)
release="$root/src/external/libarchive-upstream"
test "$(git -C "$release" rev-parse HEAD)" = 3b4887af7c0dbe554f5ba6e09e87eb4e9b47f195
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
mkdir "$tmp/upstream"
git -C "$release" archive HEAD | tar -C "$tmp/upstream" -xf -
cmake -S "$tmp/upstream" -B "$tmp/build" -DENABLE_TEST=ON -DENABLE_ZLIB=ON -DENABLE_LZMA=ON
# Fail early if CMake silently configured without liblzma support.
grep -Eq '^#define HAVE_LZMA_H 1' "$tmp/build/config.h"
grep -Eq '^#define HAVE_LIBLZMA 1' "$tmp/build/config.h"
cmake --build "$tmp/build" --target archive libarchive_test --parallel 2
lib="$tmp/build/libarchive"
"$tmp/build/bin/libarchive_test" -r "$tmp/upstream/libarchive/test" test_compat_gzip
export CXXFLAGS="-I$tmp/upstream/libarchive"
export LDLIBS="-L$lib -Wl,-rpath,$lib -larchive"
sh "$here/tests/pbzx-probe.sh"
PBZX_EXPERIMENTAL=1 sh "$root/src/libarchive-xar/payload-candidate/tests/payload-probe.sh"

sh "$root/src/libarchive-xar/payload-candidate/tests/qualify-install.sh"

sh "$here/xip-probe.sh"
