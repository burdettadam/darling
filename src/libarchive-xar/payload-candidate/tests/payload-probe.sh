#!/bin/sh
# Host qualification only; pass flags for the desired libarchive if needed.
# Example: CXXFLAGS="-I/path/to/pinned/headers" LDLIBS="-L/path/to/lib -larchive" sh tests/payload-probe.sh
set -eu
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
${CXX:-c++} -std=c++11 -Wall -Wextra -Werror ${CXXFLAGS:-} -I../../external/installer/src/archive \
    ../../external/installer/src/archive/LibarchivePayload.cpp tests/payload-probe.cpp \
    ${LDLIBS:--larchive} -o "$tmp/probe"
python3 tests/payload-fixtures.py "$tmp/fixtures"
if [ "${PBZX_EXPERIMENTAL:-0}" = 1 ]; then
    python3 ../pbzx-qualification/tests/pbzx-cpio-fixtures.py "$tmp/fixtures"
fi
sh tests/payload-cases.sh "$tmp/probe" "$tmp/fixtures"
