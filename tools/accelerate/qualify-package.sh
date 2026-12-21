#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Verify actual dpkg-gencontrol output for selected, prebuilt, and absent
# companion cases without building all Darling components.
set -euo pipefail
cd "$(dirname "$0")/../.."
if [[ $# == 1 ]]; then set -- "$(realpath "$1")"; fi
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
mkdir -p "$out/debian"
cp debian/{control,rules} "$out/debian/"
cd "$out"
cat > debian/changelog <<'CHANGELOG'
darling (1.0-1) unstable; urgency=medium

  * Local dependency contract fixture.

 -- Darling Developers <devnull@example.invalid>  Mon, 21 Dec 2026 00:00:00 +0000
CHANGELOG
mkdir -p debian/darling-core-native/DEBIAN
mkdir -p debian/darling-core/DEBIAN
companion=debian/darling-core-native/usr/libexec/darling/lib/libdarling-accelerate.so
dependencies() {
  make --no-print-directory -s -f debian/rules \
    --eval='print-accelerate-deps: ; @printf "%s\n" "$(DARLING_ACCELERATE_DEPENDS)"' print-accelerate-deps "$@"
}
check_control() {
  local pkg=$1 deps=$2
  dpkg-gencontrol -p"$pkg" -P"debian/$pkg" -O \
    "-VdarlingAccelerate:Depends=$deps" -Vdarling:Recommends= \
    -Vshlibs:Depends=libc6 -Vmisc:Depends= -Vmacho:Depends= >"$pkg.control"
}
assert_absent() {
  if grep -Eq '^(Depends|Recommends):.*(libopenblas|liblapacke|libyuv)' "$1"; then
    echo "Unexpected Accelerate provider dependency in $1" >&2
    exit 1
  fi
}
[[ -z "$(dependencies)" ]]
check_control darling-core-native "$(dependencies)"
assert_absent darling-core-native.control
# Use the actual built companion if supplied, otherwise a staged fixture for
# the packaging contract. Detection is based on the installed artifact,
# including CI-produced prebuilt native trees rather than an option guess.
mkdir -p "$(dirname "$companion")"
if [[ $# == 1 ]]; then cp "$1" "$companion"; else touch "$companion"; fi
expected='libopenblas0-pthread, liblapacke, libyuv0'
[[ "$(dependencies)" == "$expected" ]]
[[ "$(dependencies DARLING_ACCELERATE_BACKENDS=OFF DARLING_PREBUILT_TREES=/fixture)" == "$expected" ]]
make -n -f debian/rules override_dh_gencontrol | grep -F -- "-VdarlingAccelerate:Depends=\"$expected\""
check_control darling-core-native "$(dependencies)"
for dependency in libopenblas0-pthread liblapacke libyuv0; do
  grep -E "^Depends:.*(^|[ ,])$dependency([ ,]|$)" darling-core-native.control
done
check_control darling-core "$(dependencies)"
assert_absent darling-core.control
rm "$companion"
[[ -z "$(dependencies)" ]]
check_control darling-core-native "$(dependencies)"
assert_absent darling-core-native.control
echo 'PASS Debian package dependency contract: selected/prebuilt/absent companion and independent package'
