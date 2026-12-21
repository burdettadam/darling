#!/bin/sh
# Apply only to the exact reviewed submodule versions, never silently rebase.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root=$(CDPATH= cd -- "$here/../.." && pwd)
installer="$root/src/external/installer"
bomutils="$root/src/external/bomutils"
check() {
    test "$(git -C "$1" rev-parse HEAD)" = "$2" || { echo "Unexpected pin: $1" >&2; exit 1; }
    test -z "$(git -C "$1" status --porcelain)" || { echo "Dirty submodule: $1" >&2; exit 1; }
    git -C "$1" apply --check --index "$here/patches/$3"
}
check "$installer" ee935a87e6c826e4133ef64b41cfef5b106e2497 installer.patch
check "$bomutils" c2796cb074aa81e122b16a42164b62945de9a293 bomutils.patch
git -C "$installer" apply "$here/patches/installer.patch"
git -C "$bomutils" apply "$here/patches/bomutils.patch"
echo "Integration patches applied; enable both explicit CMake qualification options."
