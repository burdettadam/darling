#!/bin/bash
# Guest-only wrapper for the existing suite. Use the candidate for both
# installer and pkgutil so they see the same isolated receipt directory.
set -eu
fixtures=$1
installer=$2
suite=$3
tools=$(mktemp -d /tmp/xar-tools.XXXXXX)
trap 'rm -rf "$tools"' EXIT
cp "$installer" "$tools/pkgutil"
export PATH="$tools:$PATH"
# Preserve the absolute fixture paths used when building the packages.
if [ ! -d "$fixtures" ]; then
    cp -R "/Volumes/SystemRoot$fixtures" "$fixtures"
fi
test -f "$fixtures/choices.pkg"
/bin/bash "$suite" run "$fixtures" "$installer"
