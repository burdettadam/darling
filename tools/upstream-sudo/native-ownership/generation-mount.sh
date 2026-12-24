#!/bin/bash
set -euo pipefail
base=$1 phase=$2 recipe=$3
shift 3
[[ $EUID == 0 && $base =~ ^/root/darling-native-cli\.[a-zA-Z0-9]{8}$ ]]
[[ $SUDO_UID =~ ^[1-9][0-9]{0,8}$ && $SUDO_GID =~ ^[1-9][0-9]{0,8}$ ]]
[[ $(readlink /proc/self/ns/mnt) != "$(readlink /proc/1/ns/mnt)" ]]
root=/usr/libexec/darling
[[ $(realpath -e "$root") == "$root" ]]
awk '$5 == "/usr/libexec/darling" || index($5,"/usr/libexec/darling/") == 1 {exit 1}' /proc/self/mountinfo
[[ -d $base/runtime && ! -L $base/runtime ]]
case "$phase" in
    primitives|sudo|direct|active|volume) ;;
    *) exit 64 ;;
esac
mount --bind "$base/runtime" "$root"
mount -o remount,bind,nosuid,nodev "$root"
id=$(findmnt -nr -M "$root" -O nosuid,nodev -o ID)
[[ $id =~ ^[1-9][0-9]*$ && $root -ef $base/runtime ]]
verify() {
    [[ $(findmnt -nr -M "$root" -O nosuid,nodev -o ID) == "$id" ]]
    /usr/bin/python3 -IB "$base/program/runtime-stopped.py" "$root" /usr/bin/darling
    /usr/bin/python3 -IB "$base/program/check-generation.py" "$base/projection/tree" "$root" \
        --installed "$base/installed/usr/libexec/darling"
}
verify
rc=0
setpriv --reuid="$SUDO_UID" --regid="$SUDO_GID" --init-groups -- \
    /usr/bin/env -i "$@" CLI_GENERATION_MOUNT_ID="$id" /bin/bash "$recipe" </dev/null || rc=$?
verify
umount "$root"
exit "$rc"
