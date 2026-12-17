#!/bin/busybox sh
set -eu
/bin/busybox --install -s /bin
export PATH=/usr/bin:/bin LC_ALL=C
mount -t devtmpfs devtmpfs /dev || exit 1
exec </dev/console >/dev/console 2>&1
mount -t proc proc /proc
mount -t sysfs sysfs /sys
test "$$" = 1
mkdir -p /dev/pts /dev/shm
mount -t devpts devpts /dev/pts
mount -t tmpfs tmpfs /dev/shm
ln -s /proc/self/fd /dev/fd
ln -s /proc/self/fd/0 /dev/stdin
ln -s /proc/self/fd/1 /dev/stdout
ln -s /proc/self/fd/2 /dev/stderr
mkdir -m700 /trial/home
chown 1000:1000 /trial/home
echo "FORK_BOOT $(uname -r)"
sha256sum -c /trial/expected.sha256
echo "FORK_IMAGES $(sha256sum /trial/expected.sha256 | cut -d' ' -f1)"
rc=0
/usr/bin/setpriv --reuid=1000 --regid=1000 --clear-groups --no-new-privs env -i HOME=/trial/home USER=ubuntu LOGNAME=ubuntu PATH="$PATH" LC_ALL=C /bin/sh /trial/check.sh </dev/null || rc=$?
echo "FORK_DONE $rc"
/bin/busybox poweroff -f
