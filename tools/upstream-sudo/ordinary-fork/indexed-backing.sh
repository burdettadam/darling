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

# Repeat the launcher's directory walk after actual guest writes. In
# particular the copied-up parent now belongs to the kernel's lower owner.
resume_state() (
    cd /mnt/upper/resume
    test -d links && test ! -L links || exit 1
    test "$(stat -c '%u:%g:%a' links)" = 0:0:777
    test "$(stat -c '%u:%g:%a' existing)" = 1000:1000:700
    printf 'kept\n' | cmp - existing/data
    test ! -e .darling-image-mirror && test ! -L .darling-image-mirror || exit 1
    stat -c '%d:%i:%u:%g:%a:%h:%y:%z' links links/source links/renamed existing existing/data
)
case "$1" in
    prepare)
        before=$(resume_state)
        /trial/mirror resume
        after=$(resume_state)
        test "$before" = "$after"
        check_file /mnt/upper/resume/links/source modified
        check_file /mnt/upper/resume/links/renamed modified
        echo INDEXED_RESUME_AFTER_COPY_UP
        ;;
    verify) resume_state >/dev/null ;;
    *) exit 64 ;;
esac
