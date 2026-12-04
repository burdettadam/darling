#!/bin/sh
# Composefs component VM init; no network or shared host folders.
set -eu
finish() {
    trap - EXIT HUP INT TERM
    /bin/sync || true
    /bin/busybox poweroff -f || true
    while :; do /bin/busybox sleep 1; done
}
trap finish EXIT HUP INT TERM
/bin/mkdir -p /proc /sys /dev /run /var/lib
if ! /bin/mountpoint -q /proc; then /bin/mount -t proc proc /proc; fi
if ! /bin/mountpoint -q /sys; then /bin/mount -t sysfs sysfs /sys; fi
if ! /bin/mountpoint -q /dev; then /bin/mount -t devtmpfs devtmpfs /dev; fi
/bin/chmod 0700 /root
cd /
/usr/bin/python3 -I -B /opt/darling-checkout/tools/upstream-sudo/composefs-backing/vm-guest.py
