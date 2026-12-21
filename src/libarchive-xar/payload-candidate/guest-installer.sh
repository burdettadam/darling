#!/bin/sh
# Exercise actual installed installer, not just the adapter. Use a disposable DPREFIX.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
build=$(CDPATH= cd -- "$1" && pwd)
mkdir -p "$2"
work=$(CDPATH= cd -- "$2" && pwd)
cmp "$build/src/external/installer/installer" /usr/libexec/darling/usr/bin/installer
python3 "$here/tests/payload-fixtures.py" "$work"
python3 "$here/../pbzx-qualification/tests/pbzx-cpio-fixtures.py" "$work"
python3 "$here/tests/package-fixtures.py" "$work"
root="/Volumes/SystemRoot$work"
install_package() {
    name=$1
    timeout -k 5s 180 darling shell /usr/sbin/installer -pkg "$root/$name.pkg" \
        -target "$root/install-$name" </dev/null
}
for fmt in odc newc; do
    for kind in plain gzip pbzx; do
        name="$fmt-$kind"
        dest="$work/install-$name"
        mkdir "$dest"
        install_package "$name"
        printf hello | cmp - "$dest/first"
        printf hello | cmp - "$dest/second"
        printf xyz | cmp - "$dest/other"
        printf xyz | cmp - "$dest/other-link"
        test "$(stat -c '%d:%i:%h:%a' "$dest/first")" = "$(stat -c '%d:%i:%h:%a' "$dest/second")"
        test "$(stat -c '%d:%i:%h:%a' "$dest/other")" = "$(stat -c '%d:%i:%h:%a' "$dest/other-link")"
        test "$(stat -c '%d:%i' "$dest/first")" != "$(stat -c '%d:%i' "$dest/other")"
        test "$(stat -c '%h:%a' "$dest/first")" = 2:640
        test "$(stat -c '%h:%a' "$dest/other")" = 2:640
        timeout -k 5s 60 darling shell /bin/sh -c \
            "test -s /private/var/db/receipts/org.darling.test.archive.$name.plist" </dev/null
        journal=$(timeout -k 5s 60 darling shell /usr/sbin/installer-journal status </dev/null)
        printf '%s\n' "$journal" | tr -d '\r' | grep -Fx "No unresolved installation"
        echo "PASS: $name package contents, hardlink inodes, mode and receipt"
    done
    for kind in conflict badpbzx; do (
        export DPREFIX="$DPREFIX-$fmt-$kind"
        trap 'darling shutdown || true' EXIT
        name="$fmt-$kind"
        dest="$work/install-$name"
        mkdir "$dest"
        status=0
        install_package "$name" || status=$?
        test "$status" = 1
        test -z "$(find "$dest" -mindepth 1 -print -quit)"
        timeout -k 5s 60 darling shell /bin/sh -c \
            "test ! -e /private/var/db/receipts/org.darling.test.archive.$name.plist" </dev/null
        echo "PASS: $name rejected without installed payload or receipt"
    ); done
done
