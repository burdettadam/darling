#!/bin/busybox sh
set -eu
/bin/busybox --install -s /bin
export PATH=/usr/bin:/bin LC_ALL=C
mount -t devtmpfs devtmpfs /dev
exec </dev/console >/dev/console 2>&1
mount -t proc proc /proc
mount -t sysfs sysfs /sys
test "$$" = 1
mkdir -p /dev/pts /dev/shm /mnt
mount -t devpts devpts /dev/pts
mount -t tmpfs tmpfs /dev/shm
ln -s /proc/self/fd /dev/fd
ln -s /proc/self/fd/0 /dev/stdin
ln -s /proc/self/fd/1 /dev/stdout
ln -s /proc/self/fd/2 /dev/stderr
mkdir -m700 /trial/home
chown 1000:1000 /trial/home
echo "INDEXED_BOOT $(uname -r)"
sha256sum -c /trial/expected.sha256
sha256sum -c /trial/mirror.sha256
finish() {
    status=$?
    trap - EXIT
    echo "INDEXED_DONE $status"
    /bin/busybox poweroff -f
}
trap finish EXIT
insmod /overlay.ko
mount -t ext4 -o loop /disk /mnt
/usr/bin/setpriv --reuid=1000 --regid=1000 --clear-groups --no-new-privs \
    env -i HOME=/trial/home USER=ubuntu LOGNAME=ubuntu PATH="$PATH" LC_ALL=C \
    /bin/sh /trial/indexed-warm.sh </dev/null
point=/trial/home/prefix/opt/darling-ownership-contracts
mkdir -p /mnt/lo/links /mnt/upper /mnt/work
printf 'Darling copy-up lower payload.\n' >/mnt/lo/lower
cp /mnt/lo/lower /mnt/lo/links/source
ln /mnt/lo/links/source /mnt/lo/links/alias
chmod 666 /mnt/lo/lower /mnt/lo/links/source
chmod 777 /mnt/lo/links
# Keep the original copy-up case untouched. Mirror only the sibling tree.
mkdir -p /mnt/lo/control/links /mnt/lo/control/retry/nested /mnt/upper/control
chmod 750 /mnt/lo/control/retry/nested
chmod 777 /mnt/lo/control/links
chown 1000:1000 /mnt/upper/control
# Start with a separate empty upper. Keep both the eager mirror and the
# untouched lower comparison above, including their original ownership.
mkdir -p /mnt/lo/fresh/links /mnt/lo/fresh/restricted /mnt/upper/fresh
chmod 0755 /mnt/upper/fresh
mkdir -p /mnt/lo/fresh/parent/nested /mnt/lo/fresh/sticky
chmod 0777 /mnt/lo/fresh/parent
chmod 1777 /mnt/lo/fresh/sticky
cp /mnt/lo/lower /mnt/lo/fresh/links/source
ln /mnt/lo/fresh/links/source /mnt/lo/fresh/links/alias
chmod 0666 /mnt/lo/fresh/links/source
chmod 0777 /mnt/lo/fresh/links
chmod 0750 /mnt/lo/fresh/restricted
mkdir -p /mnt/lo/resume/retry/nested /mnt/lo/resume/links /mnt/lo/resume/existing /mnt/upper/resume
chmod 0755 /mnt/upper/resume
cp /mnt/lo/lower /mnt/lo/resume/links/source
ln /mnt/lo/resume/links/source /mnt/lo/resume/links/alias
chmod 0666 /mnt/lo/resume/links/source
chmod 0777 /mnt/lo/resume/links /mnt/lo/resume/existing
chown 1000:1000 /mnt/upper/fresh /mnt/upper/resume
mount -o bind /mnt/lo /mnt/lo
mount -o remount,bind,ro /mnt/lo
observe_lower() {
    # Observe the actual mount, not the requested flags or overlay options.
    awk '$5 == "/mnt/lo" {
        print
        count++
        if ($4 == "/lo" && $(NF-2) == "ext4" && $6 ~ /(^|,)ro(,|$)/ &&
            $6 !~ /(^|,)rw(,|$)/) readonly++
    } END { exit !(count == 1 && readonly == 1) }' /proc/self/mountinfo
    echo "INDEXED_LOWER_READONLY $1"
}
observe_lower initial
/usr/bin/setpriv --reuid=1000 --regid=1000 --clear-groups --no-new-privs /bin/sh -eu -c '
    cd /mnt/upper/control
    mkdir -m 0555 retry
    printf "previous\n" >.darling-image-mirror
    rc=0
    /trial/mirror || rc=$?
    test "$rc" = 2
    test ! -e retry/nested
    test -d links
    printf "previous\n" | cmp - .darling-image-mirror
    chmod 0755 retry
    /trial/mirror
    test -d retry/nested
    printf "indexed-retry\n" | cmp - .darling-image-mirror
    echo INDEXED_MIRROR_RETRIED
    cd /mnt/upper/resume
    mkdir -m 0555 retry
    mkdir -m 0700 existing
    printf "kept\n" >existing/data
    rc=0
    /trial/mirror resume || rc=$?
    test "$rc" = 2
    test ! -e retry/nested
    test ! -e links
    chmod 0755 retry
    /trial/mirror resume
    test -d retry/nested
    test ! -e links
    test ! -e .darling-image-mirror
    printf "kept\n" | cmp - existing/data
    echo INDEXED_OVERLAY_RESUMED
'
test ! -e /mnt/upper/links
test ! -e /mnt/upper/fresh/links
test -d /mnt/upper/fresh/parent/nested
test "$(stat -c '%u:%g:%a' /mnt/upper/fresh/sticky)" = 1000:1000:1777
test "$(stat -c '%u:%g:%a' /mnt/upper/fresh/restricted)" = 1000:1000:750
test "$(stat -c '%u:%g:%a' /mnt/lo/control/links)" = 0:0:777
test "$(stat -c '%u:%g:%a' /mnt/upper/control/links)" = 1000:1000:777
test "$(stat -c '%u:%g:%a' /mnt/upper/resume/existing)" = 1000:1000:700
echo INDEXED_MIRROR_READY
# Private ext4 siblings outside the prefix and overlay. Supply only test data,
# never a guest pathname, credential source or production filesystem.
mkdir -m 0700 /mnt/stat-fixture
mkdir -m 0700 /mnt/stat-fixture/stage /mnt/stat-fixture/store
chown 1000:1000 /mnt/stat-fixture /mnt/stat-fixture/stage /mnt/stat-fixture/store
chgrp 1000 /trial/stat-input
test ! -e /mnt/stat-fixture/data
test "$(stat -c '%u:%g:%a:%h' /trial/stat-input/data/source)" = 0:0:444:2
cmp /trial/sudo-upstream/etc/sudoers /trial/stat-input/data/sudoers
# Stop the ordinary guest before inspecting either layer. A second
# mount must reconstruct the indexed link set without live overlay inodes.
for phase in prepare verify; do
    for dir in /trial/home/prefix /trial/home/prefix/opt "$point"; do
        test -d "$dir" && test ! -L "$dir" || exit 1
    done
    /trial/indexed-mount
    # Linux may accept the request but disable indexing on an unsupported
    # backing filesystem. Require the option before starting the caller.
    awk -v target="$point" '$5 == target {
        print
        count++
        if ($(NF-2) == "overlay" && $NF ~ /(^|,)index=on(,|$)/) indexed++
    } END { exit !(count == 1 && indexed == 1) }' /proc/self/mountinfo
    if [ -f /trial/public-writable-stat ] && [ "$phase" = prepare ]; then
        mkdir -m 0700 "$point/writable-stat-fixture"
        mkdir -m 0700 "$point/writable-stat-fixture/stage" "$point/writable-stat-fixture/store"
        chown 1000:1000 "$point/writable-stat-fixture" "$point/writable-stat-fixture/stage" "$point/writable-stat-fixture/store"
    fi
    /usr/bin/setpriv --reuid=1000 --regid=1000 --clear-groups --no-new-privs \
        env -i HOME=/trial/home USER=ubuntu LOGNAME=ubuntu PATH="$PATH" LC_ALL=C \
        /bin/sh /trial/indexed-check.sh "$phase" </dev/null
    if [ -f /trial/public-writable-stat ]; then
        test "$(stat -c '%u:%g:%a:%h' "$point/writable-stat-fixture/data/source")" = 1000:1000:600:2
        echo "INDEXED_PUBLIC_STAT_BACKING $phase"
        test "$(stat -c '%u:%g:%a' "$point/writable-stat-fixture/data")" = 1000:1000:700
        native_links=$(stat -c '%h' "$point/writable-stat-fixture/data")
        test "$native_links" -gt 0
        echo "INDEXED_HELD_DIRECTORY_BACKING $phase native_links=$native_links"
    fi
    umount "$point"
    awk -v target="$point" '$5 == target { found=1 } END { exit found+0 }' /proc/self/mountinfo
    echo "INDEXED_UNMOUNTED $phase"
    observe_lower "$phase"
    /usr/bin/setpriv --reuid=1000 --regid=1000 --clear-groups --no-new-privs \
        /bin/sh /trial/indexed-backing.sh "$phase" </dev/null
    echo "INDEXED_LAYER_CHECK $phase"
done
test "$(stat -c '%u:%g:%a' /mnt/upper/fresh/links)" = 0:0:777
test ! -e /mnt/lo/fresh/links/renamed
cmp /mnt/lo/lower /mnt/lo/fresh/links/source
echo INDEXED_FRESH_PARENT
test "$(stat -c '%u:%g:%a' /mnt/upper/resume/links)" = 0:0:777
test ! -e /mnt/lo/resume/links/renamed
cmp /mnt/lo/lower /mnt/lo/resume/links/source
echo INDEXED_RESUMED_PARENT
stat_backing=/mnt/stat-fixture/data
if [ -f /trial/public-writable-stat ]; then stat_backing=/mnt/upper/writable-stat-fixture/data; fi
test "$(stat -c '%u:%g:%a:%h' "$stat_backing/source")" = 1000:1000:600:2
test "$(stat -c '%u:%g:%a' "$stat_backing")" = 1000:1000:700
printf 'fixture' | cmp - "$stat_backing/alias"
test "$(stat -c '%u:%g:%a:%h' "$stat_backing/sudoers")" = 1000:1000:600:1
cmp /trial/sudo-upstream/etc/sudoers "$stat_backing/sudoers"
echo INDEXED_POLICY_BACKING
private=$stat_backing/private
for path in . etc etc/sudoers.d var var/db var/db/sudo var/db/sudo/lectured var/run var/run/sudo; do
    test -d "$private/$path"
    test "$(stat -c '%u:%g:%a' "$private/$path")" = 1000:1000:700
done
test "$(stat -c '%u:%g:%a:%h' "$private/etc/sudoers")" = 1000:1000:600:1
cmp /trial/stat-input/data/private/etc/sudoers "$private/etc/sudoers"
echo INDEXED_SYSTEM_STATE_BACKING
test "$(stat -c '%u:%g:%a:%h' "$stat_backing/ordinary")" = 1000:1000:600:1
printf 'before' | cmp - /trial/stat-input/data/ordinary
printf 'after-write' | cmp - "$stat_backing/ordinary"
echo INDEXED_ORDINARY_EDIT
echo INDEXED_PRIVATE_BACKING
