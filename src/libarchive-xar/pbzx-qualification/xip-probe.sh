#!/bin/sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root=$(CDPATH= cd -- "$here/../../.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
if [ "${XIP_GUEST:-0}" != 1 ]; then
    ${CC:-cc} -std=c99 -Wall -Wextra -Werror ${CXXFLAGS:-} "$root/src/unxip/xip_extract_cpio_archive.c" ${LDLIBS:--larchive} -o "$tmp/probe"
fi
run_probe() {
    if [ "${XIP_GUEST:-0}" = 1 ]; then
        timeout -k 5s 120 darling shell /usr/libexec/xip_extract_cpio "/Volumes/SystemRoot$1" </dev/null
    else
        "$tmp/probe" "$1"
    fi
}
python3 "$root/src/libarchive-xar/payload-candidate/tests/payload-fixtures.py" "$tmp"
python3 "$here/tests/pbzx-cpio-fixtures.py" "$tmp"
python3 "$here/tests/xip-fixtures.py" "$tmp"
for fmt in odc newc; do
    run_probe "$tmp/$fmt.xip" > "$tmp/out"
    cmp "$tmp/$fmt" "$tmp/out"
    run_probe "$tmp/$fmt-legacy.xip" > "$tmp/out"
    cmp "$tmp/$fmt" "$tmp/out"
    for kind in trailing prefix duplicate checksum; do
        status=0
        run_probe "$tmp/$fmt-$kind.xip" > "$tmp/out" || status=$?
        test "$status" = 1
        test ! -s "$tmp/out"
    done
done
echo "PASS: four XIP payloads and eight malformed/ambiguous XIP cases, no partial output"
