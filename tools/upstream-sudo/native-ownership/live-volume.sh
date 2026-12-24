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
home_path=/Users/darling-volume-home
service_path=/private/etc/pam.d/darling-volume-service
# Never reuse an allocated native identity for the isolated home owner.
[[ $uid != 60010 && $gid != 60020 ]]
if getent passwd 60010 >/dev/null || getent group 60020 >/dev/null; then exit 1; fi
unmount_accounts() {
    local item
    for item in "$work/prefix/private/etc/group" "$work/prefix$service_path" "$work/prefix$home_path"; do
        if mountpoint -q "$item"; then umount "$item" || return 1; fi
    done
}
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
    if [[ $mode == native ]] && (( attached )); then
        unmount_accounts || result=1
        umount "$target" || result=1
    fi
    if [[ -n $view ]]; then
        for path in "$view.accounts" "$view.homes" "$view.pam" "$view"; do
            if mountpoint -q "$path"; then umount "$path" || result=1; fi
            if [[ -d $path ]]; then rmdir "$path" || result=1; fi
        done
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
ordinary mkdir -p "$work/prefix/Users" "$work/prefix/private/etc/pam.d"
ordinary mkdir -m 0700 "$work/prefix$home_path"
ordinary /bin/sh -ec 'set -C; : > "$1"' sh "$work/prefix$service_path"
key=$(ordinary stat -c '%d-%i' "$work/prefix")
[[ $key =~ ^[0-9]+-[0-9]+$ ]]
mkdir -m 0700 "$registry"
registered=1
view="$registry/$uid-$key"
mkdir -m 0700 "$view" "$view.homes" "$view.pam"
if [[ $mode == native ]]; then
    mkdir -m 0700 "$view.accounts"
    ordinary /bin/sh -ec 'set -C; umask 022; echo "test:*:60020:" > "$1"' sh "$work/prefix/private/etc/group"
fi
for phase in prepare verify; do
    mount -o loop,nodev,nosuid,noexec "$dir/private/image" "$raw"
    if [[ $phase == prepare ]]; then
        mkdir -m 0700 "$raw/state"
        chown 60010:60020 "$raw/state"
        mkdir -m 0700 "$raw/homes" "$raw/pam" "$raw/homes/darling-volume-home"
        chown 60010:60020 "$raw/homes/darling-volume-home"
        printf '%s\n' 'auth requisite pam_deny.so' 'account requisite pam_deny.so' > "$raw/pam/darling-volume-service"
        chmod 0644 "$raw/pam/darling-volume-service"
    fi
    if [[ $mode == native ]]; then
        if [[ $phase == prepare ]]; then
            mkdir -m 0700 "$raw/accounts"
            echo "test:*:60020:" > "$raw/accounts/group"
            chmod 0644 "$raw/accounts/group"
        fi
        mount --bind "$raw/accounts" "$view.accounts"
    fi
    mount --bind "$raw/homes" "$view.homes"
    mount --bind "$raw/pam" "$view.pam"
    # util-linux creates the mount user namespace. Neither map includes host root.
    mount --bind -o "X-mount.idmap=u:60010:$uid:1 g:60020:$gid:1" "$raw/state" "$view"
    [[ $(stat -c '%u:%g:%a' "$view") == "$uid:$gid:700" ]]
    for flag in noexec nodev nosuid; do
        findmnt -n -o VFS-OPTIONS --mountpoint "$view" | tr ',' '\n' | grep -Fx "$flag"
    done
    # Enter through the administrator-held view, then drop all supplementary
    # groups and all three native IDs before touching any home contents.
    (
        cd "$view.homes/darling-volume-home"
        setpriv --reuid=60010 --regid=60020 --clear-groups --no-new-privs -- \
            /usr/bin/env -i PATH=/usr/bin:/bin /bin/sh -ec '
                if [ "$1" = prepare ]; then
                    umask 077
                    set -C
                    printf persistent > owned
                    ln owned alias
                    sync -f .
                fi
                [ "$(cat alias)" = persistent ]
                [ "$(stat -c "%u:%g:%a:%h" owned)" = 60010:60020:600:2 ]
                [ "$(stat -c %i owned)" = "$(stat -c %i alias)" ]
            ' home-check "$phase"
    )
    echo "PASS: native home owner $phase private data and hard links"
    if [[ $mode == native ]]; then
        attached=1
        "${BASH_SOURCE[0]%/*}/attach" "$work/prefix"
        [[ $(ordinary stat -c '%u:%g:%a' "$work/prefix/private/etc/group") == 0:0:644 ]]
        [[ $(ordinary cat "$work/prefix/private/etc/group") == "test:*:60020:" ]]
        echo "PASS: mounted public group $phase ownership and contents"
        ordinary "$work/probe" installed-metadata "$uid" "$gid" "$work/prefix$service_path" "$work/prefix$home_path" > "$dir/observed"
        ordinary "$work/probe" "$phase" persistence "$target/test" /unused "$uid" "$gid" "$uid" "$gid"
        unmount_accounts
        umount "$view.accounts"
        umount "$target"
        attached=0
    else
        active=1
        contract /opt/darling-ownership-probe/ownership-persistence "$phase" persistence \
            "$guest/test" /unused "$uid" "$gid" "$uid" "$gid"
        contract /opt/darling-ownership-probe/ownership-persistence installed-metadata "$uid" "$gid" \
            "$service_path" "$home_path" > "$dir/observed"
        shutdown_guest
        active=0
    fi
    [[ $(stat -c '%u:%g:%a:%h' "$raw/state/test/renamed") == 60010:60020:440:2 ]]
    [[ $(stat -c '%i' "$raw/state/test/renamed") == "$(stat -c '%i' "$raw/state/test/alias")" ]]
    cat "$dir/observed"
    grep -Fx 'INSTALLED_METADATA_VALUES row=1 path=0:0:100644 descriptor=0:0:100644' "$dir/observed"
    grep -Fx 'INSTALLED_METADATA_VALUES row=2 path=60010:60020:40700 descriptor=-' "$dir/observed"
    grep -Fx 'INSTALLED_METADATA row=2 result=open-refused' "$dir/observed"
    umount "$view.homes"
    umount "$view.pam"
    umount "$view"
    umount "$raw"
    if [[ $phase == prepare ]]; then
        # Restart over an identical, nonempty service, as the direct suite does.
        ordinary /bin/sh -ec 'umask 022; printf "%s\n" "auth requisite pam_deny.so" "account requisite pam_deny.so" > "$1"; chmod 0644 "$1"' sh "$work/prefix$service_path"
    fi
    echo "PASS: $mode $phase mapped ext4 stat, fstat and hard links"
done
