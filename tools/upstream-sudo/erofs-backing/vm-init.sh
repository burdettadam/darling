#!/bin/sh
# Fixed Linux VM init for the native EROFS experiment; no network or host shares.
set -eu

finish() {
    trap - EXIT HUP INT TERM
    /bin/sync || true
    /bin/busybox poweroff -f || true
    # A failed poweroff remains bounded by the parent runner's QEMU deadline.
    while :; do /bin/busybox sleep 1; done
}
trap finish EXIT HUP INT TERM

/bin/mkdir -p /proc /sys /dev /run /var/lib
if ! /bin/mountpoint -q /proc; then /bin/mount -t proc proc /proc; fi
if ! /bin/mountpoint -q /sys; then /bin/mount -t sysfs sysfs /sys; fi
if ! /bin/mountpoint -q /dev; then /bin/mount -t devtmpfs devtmpfs /dev; fi
/bin/chmod 0700 /root
cd /
/usr/bin/python3 -I -B /opt/darling-checkout/tools/upstream-sudo/erofs-backing/vm-guest.py
