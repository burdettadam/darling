#!/bin/bash
# Run only in a fresh disposable Darling prefix on the qualification runner.
set -euo pipefail
: "${RUNNER_TEMP:?}" "${DPREFIX:?}"
work=$(mktemp -d "$RUNNER_TEMP/installer-receipts.XXXXXX")
trap 'darling shutdown || true; rm -rf "$work"' EXIT
root="/Volumes/SystemRoot$work"
guest() { timeout -k 5s 180 darling shell "$@" </dev/null; }
id=org.darling.test.receiptpair
mkdir "$work/destination"
for version in 1 2; do
    src="$work/v$version"
    mkdir -p "$src/payload" "$src/pkg"
    if [ "$version" = 1 ]; then name=old.txt; else name=new.txt; fi
    printf 'version %s\n' "$version" > "$src/payload/$name"
    # Exercise the guest writer; the two guest receipt readers consume the same bytes.
    guest /usr/bin/mkbom "$root/v$version/payload" "$root/v$version/pkg/Bom"
    guest /usr/bin/lsbom -s "$root/v$version/pkg/Bom" | tr -d '\r' | grep -Fx "./$name"
    bsdtar --format odc -cf - -C "$src/payload" . | gzip > "$src/pkg/Payload"
    cat > "$src/pkg/PackageInfo" <<PKG
<?xml version="1.0" encoding="utf-8"?>
<pkg-info format-version="2" identifier="$id" version="$version.0" install-location="/" auth="root"><payload installKBytes="1" numberOfFiles="1"/></pkg-info>
PKG
    bsdtar --format xar --options xar:compression=none -cf "$work/v$version.pkg" -C "$src/pkg" Bom PackageInfo Payload
    guest /usr/sbin/installer -pkg "$root/v$version.pkg" -target "$root/destination"
    cmp "$src/payload/$name" "$work/destination/$name"
    guest /usr/bin/pkgutil --only-files --files "$id" | tr -d '\r' | grep -Fx "$root/destination/$name"
    guest /bin/cp "/private/var/db/receipts/$id.bom" "$root/receipt.bom"
    cmp "$src/pkg/Bom" "$work/receipt.bom"
    guest /bin/cp "/private/var/db/receipts/$id.plist" "$root/receipt.plist"
    python3 - "$work/receipt.plist" "$version" <<'PY'
import plistlib,sys
with open(sys.argv[1], "rb") as f:
    receipt = plistlib.load(f)
assert receipt["PackageIdentifier"] == "org.darling.test.receiptpair"
assert receipt["PackageVersion"] == sys.argv[2] + ".0"
PY
    guest /usr/sbin/installer-journal status | tr -d '\r' | grep -Fx 'No unresolved installation'
done
test ! -e "$work/destination/old.txt"
echo 'PASS: guest BOM writer and readers, native receipts and upgrade removal'
