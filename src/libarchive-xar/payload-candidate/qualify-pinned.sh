#!/bin/sh
# Build the exact fork source, without editing the checked-out submodule.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root=$(CDPATH= cd -- "$here/../../.." && pwd)
release="$root/src/external/libarchive-upstream"
test "$(git -C "$release" rev-parse HEAD)" = e41fe436f23551ac79c6702f91dc00f161e93b1f
test -f "$root/src/external/installer/src/archive/Reader.h"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
mkdir "$tmp/upstream"
git -C "$release" archive HEAD | tar -C "$tmp/upstream" -xf -
cmake -S "$tmp/upstream" -B "$tmp/build" -DENABLE_TEST=ON -DENABLE_ZLIB=ON
cmake --build "$tmp/build" --target archive libarchive_test --parallel 2
lib="$tmp/build/libarchive"
# Prove the actual loaded library matches the pin, not the host package.
cat > "$tmp/version.c" <<'C'
#include <archive.h>
int main(void) { return archive_version_number() == 3008011 ? 0 : 1; }
C
cc -I"$tmp/upstream/libarchive" "$tmp/version.c" -L"$lib" -Wl,-rpath,"$lib" -larchive -o "$tmp/version"
"$tmp/build/bin/libarchive_test" -r "$tmp/upstream/libarchive/test" test_compat_gzip
"$tmp/version"
CXXFLAGS="-I$tmp/upstream/libarchive" LDLIBS="-L$lib -Wl,-rpath,$lib -larchive" \
    sh "$here/tests/payload-probe.sh"
