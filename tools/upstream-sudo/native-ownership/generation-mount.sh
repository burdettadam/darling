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
if [[ $phase == sudo ]]; then
    # The direct account suite also consumes this independently built probe.
    probe=darling-ownership-probe/ownership-persistence
    [[ $(stat -c '%u:%g:%a' "$root/opt/$probe") == 0:0:755 ]]
    [[ ! -L $base/runtime/opt && ! -e $base/runtime/opt/$probe ]]
    install -D -m 0755 -o 0 -g 0 "$root/opt/$probe" "$base/runtime/opt/$probe"
    cmp "$root/opt/$probe" "$base/runtime/opt/$probe"
else
    [[ $phase == direct || $phase == active ]]
fi
mount --bind "$base/runtime" "$root"
mount -o remount,bind,nosuid,nodev "$root"
id=$(findmnt -nr -M "$root" -O nosuid,nodev -o ID)
[[ $id =~ ^[1-9][0-9]*$ && $root -ef $base/runtime ]]
verify() {
    [[ $(findmnt -nr -M "$root" -O nosuid,nodev -o ID) == "$id" ]]
    /usr/bin/python3 -IB "$base/program/runtime-stopped.py" "$root" /usr/bin/darling
    /usr/bin/python3 -IB "$base/program/check-generation.py" "$base/projection/tree" "$root"
}
verify
rc=0
setpriv --reuid="$SUDO_UID" --regid="$SUDO_GID" --init-groups -- \
    /usr/bin/env -i "$@" /bin/bash "$recipe" </dev/null || rc=$?
verify
umount "$root"
exit "$rc"
