#!/bin/sh
# Qualify a libarchive build with the proposed PBZX filter. The current
# Darling pin does not include that filter. All cases are strict gates.
set -eu
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
${CXX:-c++} -std=c++11 -Wall -Wextra -Werror ${CXXFLAGS:-} \
    tests/pbzx-probe.cpp ${LDLIBS:--larchive} -o "$tmp/probe"
python3 tests/pbzx-fixtures.py "$tmp/fixtures"
failed=0
for f in "$tmp"/fixtures/*.pbzx; do
    if "$tmp/probe" "$f" accept "${f%.pbzx}.expected"; then
        echo "PASS: $(basename "$f")"
    else
        echo "BLOCKED: $(basename "$f")" >&2
        failed=1
    fi
done
for f in "$tmp"/fixtures/*.bad; do
    if "$tmp/probe" "$f" reject -; then
        echo "PASS: rejected $(basename "$f")"
    else
        echo "BLOCKED: accepted $(basename "$f")" >&2
        failed=1
    fi
done
for f in "$tmp"/fixtures/*.unclaimed; do
    if "$tmp/probe" "$f" unclaimed "$f"; then
        echo "PASS: not claimed $(basename "$f")"
    else
        echo "BLOCKED: claimed $(basename "$f")" >&2
        failed=1
    fi
done
if "$tmp/probe" "$tmp/fixtures/magic-collision.tar" tar -; then
    echo "PASS: tar filename is not PBZX"
else
    echo "BLOCKED: tar filename collision" >&2
    failed=1
fi
exit "$failed"
