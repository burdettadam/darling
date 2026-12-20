#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root=$(CDPATH= cd -- "$here/../../.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
${CC:-cc} -std=c99 -Wall -Wextra -Werror ${CXXFLAGS:-} "$root/src/unxip/xip_extract_cpio_archive.c" ${LDLIBS:--larchive} -o "$tmp/probe"
python3 "$root/src/libarchive-xar/payload-candidate/tests/payload-fixtures.py" "$tmp"
python3 "$here/tests/pbzx-cpio-fixtures.py" "$tmp"
python3 "$here/tests/xip-fixtures.py" "$tmp"
for fmt in odc newc; do
    "$tmp/probe" "$tmp/$fmt.xip" > "$tmp/out"
    cmp "$tmp/$fmt" "$tmp/out"
    "$tmp/probe" "$tmp/$fmt-legacy.xip" > "$tmp/out"
    cmp "$tmp/$fmt" "$tmp/out"
    for kind in trailing prefix duplicate checksum; do
        if "$tmp/probe" "$tmp/$fmt-$kind.xip" > "$tmp/out"; then
            echo "Unexpected XIP success: $fmt-$kind" >&2
            exit 1
        fi
        test ! -s "$tmp/out"
    done
done
echo "PASS: four XIP payloads and eight malformed/ambiguous XIP cases, no partial output"
