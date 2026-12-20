#!/bin/sh
# Produce a disposable installer source tree; never change the submodule.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root=$(CDPATH= cd -- "$here/../../.." && pwd)
release="$root/src/external/installer"
test "$(git -C "$release" rev-parse HEAD)" = ef8d5471efaacb3f3c815105387c7ff58bddcac4
out=$1
mkdir "$out"
git -C "$release" archive HEAD | tar -C "$out" -xf -
(cd "$out" && git apply --check "$here/installer-cutover.patch" &&
    git apply "$here/installer-cutover.patch")
for source in LibarchivePayload PayloadHardlinks; do
    cp "$here/src/archive/$source.cpp" "$here/src/archive/$source.h" "$out/src/archive/"
done
echo "PASS: exact installer cutover patch staged (legacy files not selected)"
