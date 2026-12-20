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
mount -o bind /mnt/lo /mnt/lo
mount -o remount,bind,ro /mnt/lo
mount -t overlay overlay -o lowerdir=/mnt/lo,upperdir=/mnt/upper,workdir=/mnt/work,index=on,nfs_export=off,uuid=on,metacopy=off,redirect_dir=on,xino=on "$point"
grep -F " $point " /proc/self/mountinfo
/usr/bin/setpriv --reuid=1000 --regid=1000 --clear-groups --no-new-privs \
    env -i HOME=/trial/home USER=ubuntu LOGNAME=ubuntu PATH="$PATH" LC_ALL=C \
    /bin/sh /trial/indexed-check.sh </dev/null
