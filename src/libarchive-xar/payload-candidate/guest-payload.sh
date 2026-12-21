#!/bin/sh
# Use a prebuilt matching Darling runtime and Mach-O guest-payload-probe.
# Arguments: absolute build directory, absolute fixture directory.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
build=$(CDPATH= cd -- "$1" && pwd)
mkdir -p "$2"
fixtures=$(CDPATH= cd -- "$2" && pwd)
probe="$build/src/libarchive-xar/guest-payload-probe"
test -x "$probe"
file "$probe" | grep -F 'Mach-O'
python3 "$here/tests/payload-fixtures.py" "$fixtures"
if [ "${PBZX_EXPERIMENTAL:-0}" = 1 ]; then
    python3 "$here/../pbzx-qualification/tests/pbzx-cpio-fixtures.py" "$fixtures"
fi
PAYLOAD_GUEST=1 sh "$here/tests/payload-cases.sh" "$probe" "$fixtures"
