#!/bin/bash
# Dedicated disposable-host qualification, not an installer or runtime mode.
set -euo pipefail
[[ $# == 1 && $(id -u) == 0 ]]
[[ $(readlink /proc/self/ns/mnt) != "$(readlink /proc/1/ns/mnt)" ]]
probe=$1
[[ -x "$probe" && $(stat -c %u "$probe") == 0 ]]
base=$(/usr/bin/python3 -I -B "${BASH_SOURCE[0]%/*}/subordinate_ids.py")
[[ "$base" =~ ^[1-9][0-9]{4,9}$ && "$base" -ge 65536 && "$base" -lt 2000000000 ]]
umask 077
fixture=$(mktemp -d /tmp/darling-idmapped.XXXXXXXX)
cleanup() {
    if mountpoint -q "$fixture/view"; then umount "$fixture/view"; fi
    if mountpoint -q "$fixture/backing"; then umount "$fixture/backing"; fi
    if ! mountpoint -q "$fixture/view" && ! mountpoint -q "$fixture/backing"; then
        rm -rf -- "$fixture"
    fi
}
trap cleanup EXIT
chmod 0711 "$fixture"
mkdir "$fixture/backing" "$fixture/view"
truncate -s 64M "$fixture/image"
mkfs.ext4 -F -q "$fixture/image"
mount -o loop,nodev,nosuid,noexec "$fixture/image" "$fixture/backing"
chmod 0700 "$fixture/backing"
printf private > "$fixture/backing/private"
chmod 0600 "$fixture/backing/private"
"$probe" "$fixture/backing" "$fixture/view" seed "$base"
umount "$fixture/view"
umount "$fixture/backing"
# Independent new mount and new mapped process. No persistent in-memory record
# can supply the restarted ownership values.
mount -o loop,nodev,nosuid,noexec "$fixture/image" "$fixture/backing"
"$probe" "$fixture/backing" "$fixture/view" verify "$base"
