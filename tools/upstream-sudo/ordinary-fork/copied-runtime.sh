#!/bin/sh
# Check a stopped, disposable NonRoot copy. UID 1000 is its physical owner.
set -eu
test "$(id -u)" = 1000
installed=/usr/libexec/darling
test -d "$DPREFIX" && test ! -L "$DPREFIX" || exit 1
fail() { echo "FAIL: copied runtime $1 $path" >&2; exit 1; }
files=0
while IFS="$(printf '\t')" read -r kind path value hash; do
    dest="$DPREFIX$path"
    case "$kind" in
        dir)
            test ! -L "$dest" && test -d "$dest" || fail directory ;;
        link)
            test "$(readlink "$dest")" = "$value" || fail target ;;
        file)
            test ! -L "$dest" && test -f "$dest" || fail file
            test "$(stat -c '%u:%g:%a' "$installed$path")" = "0:0:$value" || fail installed
            test "$(stat -c '%u:%g:%a' "$dest")" = "1000:1000:$value" || fail metadata
            printf '%s  %s\n' "$hash" "$dest" | sha256sum -c - >/dev/null || fail digest
            files=$((files + 1)) ;;
        *) fail record ;;
    esac
done </trial/copied-runtime.tsv
test "$files" -gt 0
