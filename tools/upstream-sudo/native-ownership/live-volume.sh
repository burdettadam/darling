#!/bin/bash
# Disposable hosted integration. Only a dedicated ext4 image is writable.
# The ordinary launcher inherits its mapped view when assembling the prefix.
set -euo pipefail
[[ $# == 6 && $(id -u) == 0 && $(readlink /proc/self/ns/mnt) != "$(readlink /proc/1/ns/mnt)" ]]
uid=$1 gid=$2 home=$3 work=$4 recipe=$5 mode=$6
[[ $mode == native || $mode == darling ]]
[[ $uid =~ ^[1-9][0-9]{0,8}$ && $gid =~ ^[1-9][0-9]{0,8}$ && $uid == "$SUDO_UID" && $gid == "$SUDO_GID" ]]
umask 077
dir=$(mktemp -d /var/lib/darling-live.XXXXXXXX)
active=0
registry=/run/darling-volumes
view=
registered=0
attached=0
target="$work/prefix/Volumes/DarlingData"
ordinary() {
    setpriv --reuid="$uid" --regid="$gid" --init-groups -- /usr/bin/env -i \
        HOME="$home" PATH=/usr/bin:/bin DPREFIX="$work/prefix" "$@"
}
shutdown_guest() {
    ordinary timeout -s KILL 30 /usr/bin/darling shutdown </dev/null
}
cleanup() {
    local result=$?
    trap - EXIT
    if (( active )); then shutdown_guest || result=1; fi
    if (( attached )); then umount "$target" || result=1; fi
    if [[ -n $view ]]; then
        if mountpoint -q "$view"; then umount "$view" || result=1; fi
        rmdir "$view" || result=1
    fi
    if (( registered )); then rmdir "$registry" || result=1; fi
    if mountpoint -q "$dir/private/raw"; then umount "$dir/private/raw" || result=1; fi
    if ! mountpoint -q "$dir/private/raw"; then
        rm -rf -- "$dir" || result=1
    fi
    exit "$result"
}
trap cleanup EXIT
mkdir "$dir/private" "$dir/private/raw"
truncate -s 64M "$dir/private/image"
mkfs.ext4 -F -q "$dir/private/image"
raw="$dir/private/raw"
guest=/Volumes/DarlingData
contract() { ordinary /bin/sh "$recipe/contracts/run-contract.sh" /usr/bin/darling "$@"; }
# Initialize a fresh prefix without a volume. The administrator selects its
# actual backing directory, never a path from the guest environment.
if [[ $mode == darling ]]; then
    active=1
    contract /usr/bin/id
    shutdown_guest
    active=0
    ordinary mkdir -m 0700 "$target"
fi
key=$(ordinary stat -c '%d-%i' "$work/prefix")
[[ $key =~ ^[0-9]+-[0-9]+$ ]]
mkdir -m 0700 "$registry"
registered=1
view="$registry/$uid-$key"
mkdir -m 0700 "$view"
for phase in prepare verify; do
    mount -o loop,nodev,nosuid,noexec "$dir/private/image" "$raw"
    if [[ $phase == prepare ]]; then
        mkdir -m 0700 "$raw/state"
        chown 60010:60020 "$raw/state"
    fi
    # util-linux creates the mount user namespace. Neither map includes host root.
    mount --bind -o "X-mount.idmap=u:60010:$uid:1 g:60020:$gid:1" "$raw/state" "$view"
    [[ $(stat -c '%u:%g:%a' "$view") == "$uid:$gid:700" ]]
    for flag in noexec nodev nosuid; do
        findmnt -n -o VFS-OPTIONS --mountpoint "$view" | tr ',' '\n' | grep -Fx "$flag"
    done
    if [[ $mode == native ]]; then
        "${BASH_SOURCE[0]%/*}/attach" "$work/prefix"
        attached=1
        ordinary "$work/probe" "$phase" persistence "$target/test" /unused "$uid" "$gid" "$uid" "$gid"
        umount "$target"
        attached=0
    else
        active=1
        contract /opt/darling-ownership-probe/ownership-persistence "$phase" persistence \
            "$guest/test" /unused "$uid" "$gid" "$uid" "$gid"
        shutdown_guest
        active=0
    fi
    [[ $(stat -c '%u:%g:%a:%h' "$raw/state/test/renamed") == 60010:60020:440:2 ]]
    [[ $(stat -c '%i' "$raw/state/test/renamed") == "$(stat -c '%i' "$raw/state/test/alias")" ]]
    umount "$view"
    umount "$raw"
    echo "PASS: $mode $phase mapped ext4 stat, fstat and hard links"
done
