#!/bin/sh
# Inspect stopped VM layers as the ordinary user, outside the merged mount.
set -eu
test "$(id -u)" = 1000
test "$(id -g)" = 1000
test "$(awk '/^CapEff:/ {print $2}' /proc/self/status)" = 0000000000000000
test "$(awk '/^NoNewPrivs:/ {print $2}' /proc/self/status)" = 1
check_file() {
    echo "Checking stopped layer $1"
    test -f "$1" && test ! -L "$1" || exit 1
    test "$(stat -c '%u:%g:%a' "$1")" = 0:0:666
    printf 'Darling copy-up %s payload.\n' "$2" | cmp - "$1"
}
check_file /mnt/lo/lower lower
check_file /mnt/upper/lower modified
for path in links fresh/links resume/links; do
    lower=/mnt/lo/$path
    upper=/mnt/upper/$path
    check_file "$lower/source" lower
    check_file "$lower/alias" lower
    test "$(stat -c %d:%i "$lower/source")" = "$(stat -c %d:%i "$lower/alias")"
    test ! -e "$lower/renamed" && test ! -L "$lower/renamed" || exit 1
    check_file "$upper/source" modified
    check_file "$upper/renamed" modified
    test "$(stat -c %d:%i "$upper/source")" = "$(stat -c %d:%i "$upper/renamed")"
    # OverlayFS can keep another link in its private index. The guest
    # contract independently requires two visible links after each mount.
done
