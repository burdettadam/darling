#!/bin/sh
# Host qualification only; pass flags for the desired libarchive if needed.
# Example: CXXFLAGS="-I/path/to/pinned/headers" LDLIBS="-L/path/to/lib -larchive" sh tests/payload-probe.sh
set -eu
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
${CXX:-c++} -std=c++11 -Wall -Wextra -Werror ${CXXFLAGS:-} -Isrc/archive -I../../external/installer/src/archive \
    src/archive/LibarchivePayload.cpp tests/payload-probe.cpp \
    ${LDLIBS:--larchive} -o "$tmp/probe"
python3 tests/payload-fixtures.py "$tmp/fixtures"
for f in odc newc odc.gz newc.gz odc.concat.gz newc.concat.gz; do
    "$tmp/probe" "$tmp/fixtures/$f" accept
done
for f in odc.cut newc.cut; do
    "$tmp/probe" "$tmp/fixtures/$f" reject
done
echo "Passed eight positive/truncated CPIO checks"
for fmt in odc newc; do
    for suffix in "" .gz; do
        for kind in first last both; do
            "$tmp/probe" "$tmp/fixtures/$fmt.link-$kind$suffix" links
        done
        "$tmp/probe" "$tmp/fixtures/$fmt.link-empty$suffix" empty-links
        for kind in conflict size-conflict; do
            "$tmp/probe" "$tmp/fixtures/$fmt.link-$kind$suffix" reject-early
        done
    done
    "$tmp/probe" "$tmp/fixtures/$fmt.link-metadata-conflict" reject-early
done
echo "Passed 26 hardlink group checks"
# These are release gates, not expected-failure tests: fail until integrity
# is preserved by the selected backend.
failed=0
for f in odc.bad-crc.gz newc.bad-crc.gz odc.bad-size.gz newc.bad-size.gz odc.concat-bad.gz newc.concat-bad.gz odc.late-bad.gz newc.late-bad.gz; do
    if ! "$tmp/probe" "$tmp/fixtures/$f" reject-early; then
        echo "BLOCKED: accepted invalid gzip trailer in $f" >&2
        failed=1
    fi
done
if [ "${PBZX_EXPERIMENTAL:-0}" = 1 ]; then
    python3 ../pbzx-qualification/tests/pbzx-cpio-fixtures.py "$tmp/fixtures"
    for fmt in odc newc; do
        "$tmp/probe" "$tmp/fixtures/$fmt.pbzx" accept
        "$tmp/probe" "$tmp/fixtures/$fmt.link-last.pbzx" links
        "$tmp/probe" "$tmp/fixtures/$fmt.bad.pbzx" reject-early
        "$tmp/probe" "$tmp/fixtures/$fmt.link-last.bad.pbzx" reject-early
    done
    echo "Passed eight PBZX/CPIO integration checks"
fi
exit "$failed"
