#!/bin/sh
# Host qualification for physical inode links using the candidate adapter.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
root=$(CDPATH= cd -- "$here/../../.." && pwd)
release="$root/src/external/installer"
test "$(git -C "$release" rev-parse HEAD)" = b1f6f61d49e3041c7417f72e7a4bbff663b7106b
src="$release/src/archive"
for legacy in CPIOArchive GzipReader PbzxReader; do
    test ! -e "$src/$legacy.cpp"
    test ! -e "$src/$legacy.h"
done
${CXX:-c++} -std=c++11 -Wall -Wextra -Werror -I"$src" \
    "$src/PayloadHardlinks.cpp" "$here/tests/hardlink-install-test.cpp" -o "$tmp/fs-probe"
mkdir "$tmp/fs"
"$tmp/fs-probe" "$tmp/fs"
${CXX:-c++} -std=c++11 -Wall -Wextra -Werror ${CXXFLAGS:-} -I"$src" \
    "$src/PayloadHardlinks.cpp" "$src/LibarchivePayload.cpp" "$here/tests/payload-install-probe.cpp" \
    ${LDLIBS:--larchive} -o "$tmp/payload-probe"
python3 "$here/tests/payload-fixtures.py" "$tmp/fixtures"
python3 "$here/../pbzx-qualification/tests/pbzx-cpio-fixtures.py" "$tmp/fixtures"
python3 "$here/tests/package-fixtures.py" "$tmp/fixtures"
for fmt in odc newc; do
    for suffix in "" .gz .pbzx; do
        f="$fmt.link-last$suffix"
        mkdir "$tmp/$f"
        "$tmp/payload-probe" "$tmp/fixtures/$f" "$tmp/$f"
    done
done
echo "PASS: six physical-inode ODC/NEWC, GZIP and PBZX integration cases"
