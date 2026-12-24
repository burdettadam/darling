#!/bin/bash
# One minimal, isolated, mapped-ID app container on a disposable hosted runner.
set -euo pipefail
[[ $# == 2 && $(id -u) == 0 ]]
[[ $(readlink /proc/self/ns/mnt) != "$(readlink /proc/1/ns/mnt)" ]]
launcher=$1
guest=$2
for file in "$launcher" "$guest"; do
    [[ -x "$file" && $(stat -c %u "$file") == 0 ]]
done
umask 077
fixture=$(mktemp -d /tmp/darling-lxc.XXXXXXXX)
uid_bound=0
gid_bound=0
cleanup() {
    local failure=0
    if mountpoint -q "$fixture/volume"; then umount "$fixture/volume" || failure=1; fi
    if [[ "$gid_bound" == 1 ]]; then
        umount /etc/subgid || failure=1
    fi
    if [[ "$uid_bound" == 1 ]]; then
        umount /etc/subuid || failure=1
    fi
    if ! mountpoint -q "$fixture/volume"; then rm -rf -- "$fixture" || failure=1; fi
    return "$failure"
}
trap cleanup EXIT
trap 'exit 143' TERM
trap 'exit 130' INT
# liblxc invokes shadow helpers, which require explicit subordinate IDs.
# Scope the allocation to this private mount namespace instead of changing
# the host's actual subuid/subgid assignments. The real helpers still
# validate the declared range, and namespace teardown revokes its visibility.
base=$(/usr/bin/python3 -I -B "${BASH_SOURCE[0]%/*}/subordinate_ids.py")
[[ "$base" =~ ^[1-9][0-9]{4,9}$ && "$base" -ge 65536 && "$base" -lt 2000000000 ]]
for kind in subuid subgid; do
    cp -- "/etc/$kind" "$fixture/$kind"
    printf '\nroot:%s:65536\n' "$base" >> "$fixture/$kind"
    chmod 0400 "$fixture/$kind"
    mount --bind "$fixture/$kind" "/etc/$kind"
    if [[ "$kind" == subuid ]]; then uid_bound=1; else gid_bound=1; fi
    mount -o remount,bind,ro,nosuid,nodev,noexec "/etc/$kind"
done
chmod 0711 "$fixture"
mkdir -m 0711 "$fixture/containers"
mkdir -m 0755 "$fixture/rootfs" "$fixture/rootfs/proc"
install -m 0755 "$guest" "$fixture/rootfs/probe"
mkdir -m 0755 "$fixture/rootfs/state" "$fixture/volume"
chown -R "$base:$base" "$fixture/rootfs"
truncate -s 64M "$fixture/image"
mkfs.ext4 -F -q "$fixture/image"
for phase in seed resume; do
    mount -o loop,nodev,nosuid,noexec "$fixture/image" "$fixture/volume"
    if [[ $phase == seed ]]; then
        chmod 0711 "$fixture/volume"
        chown "$base:$base" "$fixture/volume"
        printf data > "$fixture/volume/data"
        printf private > "$fixture/volume/private"
        chmod 0600 "$fixture/volume/data" "$fixture/volume/private"
        chown "$base:$base" "$fixture/volume/data" "$fixture/volume/private"
    fi
    "$launcher" "$fixture/containers" "$fixture/rootfs" "$base" "$fixture/volume" "$phase"
    [[ $(cat "$fixture/rootfs/receipt") == lxc-mapped ]]
    rm "$fixture/rootfs/receipt" "$fixture/rootfs/control.sock"
    [[ $(stat -c '%u:%g:%h' "$fixture/volume/data") == "$((base + 501)):$((base + 20)):2" ]]
    [[ $(stat -c '%i' "$fixture/volume/data") == "$(stat -c '%i' "$fixture/volume/alias")" ]]
    [[ $(stat -c '%u:%g:%a' "$fixture/volume/private") == "$base:$base:600" ]]
    umount "$fixture/volume"
    echo "PASS: liblxc mapped ext4 $phase, ownership, credential transition and exec"
done
