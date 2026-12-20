#!/bin/sh
# Build the exact upstream source, without editing the checked-out submodule.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root=$(CDPATH= cd -- "$here/../../.." && pwd)
release="$root/src/external/libarchive-upstream"
test "$(git -C "$release" rev-parse HEAD)" = 03036ffa409a2aa1c5bbad35be2202641a040fda
test -f "$root/src/external/installer/src/archive/Reader.h"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
mkdir "$tmp/upstream"
git -C "$release" archive HEAD | tar -C "$tmp/upstream" -xf -
patch -d "$tmp/upstream" --batch --forward --fuzz=0 -p1 < "$here/gzip-trailer.patch"
cmake -S "$tmp/upstream" -B "$tmp/build" -DENABLE_TEST=OFF -DENABLE_ZLIB=ON
cmake --build "$tmp/build" --target archive --parallel 2
lib="$tmp/build/libarchive"
# Prove the actual loaded library matches the pin, not the host package.
cat > "$tmp/version.c" <<'C'
#include <archive.h>
int main(void) { return archive_version_number() == 3008011 ? 0 : 1; }
C
cc -I"$tmp/upstream/libarchive" "$tmp/version.c" -L"$lib" -Wl,-rpath,"$lib" -larchive -o "$tmp/version"
"$tmp/version"
CXXFLAGS="-I$tmp/upstream/libarchive" LDLIBS="-L$lib -Wl,-rpath,$lib -larchive" \
    sh "$here/tests/payload-probe.sh"
