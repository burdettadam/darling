#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cc=${CC:-cc}

"$cc" -Isrc tools/embed.c src/ICCBuilder.c -llcms2 -o "$tmp/embed"
"$tmp/embed" > "$tmp/NamedProfiles.h"
cmp src/NamedProfiles.h "$tmp/NamedProfiles.h"
"$cc" -Isrc -Itests/host tests/ICCBuilderTest.c src/ICCBuilder.c src/ICCProfile.c -lcrypto -llcms2 -lm -o "$tmp/builder"
"$tmp/builder"
"$cc" -Isrc -Itests/host tests/ICCProfileTest.c src/ICCProfile.c -lcrypto -o "$tmp/profile"
"$tmp/profile"

# The normal build uses only the embedded bytes.
"$cc" -Isrc tools/genprofile.c -o "$tmp/genprofile"
"$tmp/genprofile" genericrgb "$tmp/rgb.icc"
"$tmp/genprofile" genericgray "$tmp/gray.icc"
(cd "$tmp" && sha256sum -c -) <<'SUMS'
361a408a5a6950898a9f4398df9af7256e1da314525f44c6959ca80800161a09  rgb.icc
8caeb1ceaeee1347da297f002a01da3d8e5fb95734d1c4368cb41afeec90706e  gray.icc
SUMS
