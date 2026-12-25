#!/bin/bash
# One private mount namespace, one published lower and one ordinary prefix.
set -euo pipefail
[[ $# == 8 && $EUID == 0 ]]
base=$1 uid=$2 gid=$3 entries=$4 generation=$5 digest=$6 home=$7 contract=$8
[[ $base =~ ^/root/darling-native-cli\.[a-zA-Z0-9]{8}$ ]]
[[ $uid =~ ^[1-9][0-9]{0,8}$ && $uid == "$SUDO_UID" ]]
[[ $gid =~ ^[1-9][0-9]{0,8}$ && $gid == "$SUDO_GID" ]]
[[ $generation =~ ^[0-9a-f]{32}$ && $digest =~ ^[0-9a-f]{64}$ ]]
[[ $(readlink /proc/self/ns/mnt) != "$(readlink /proc/1/ns/mnt)" ]]
root=/usr/libexec/darling
launcher=/usr/bin/darling
server=/usr/bin/darlingserver
[[ -f $server && ! -L $server && -x $server && ! -L $base/program/darlingserver ]]
[[ $(stat -c '%u:%g:%a' "$base/program/darlingserver") == 0:0:755 ]]
[[ $(realpath -e "$root") == "$root" ]]
awk '$5 == "/usr/libexec/darling" || index($5,"/usr/libexec/darling/") == 1 {exit 1}' /proc/self/mountinfo
stopped() { /usr/bin/python3 -IB "$base/program/runtime-stopped.py" "$root" "$launcher"; }
stopped
umask 077
work=$(mktemp -d /var/lib/darling-generation.XXXXXXXX)
active=0
ordinary() {
    setpriv --reuid="$uid" --regid="$gid" --init-groups -- /usr/bin/env -i \
        HOME="$home" PATH=/usr/bin:/bin DPREFIX="$work/state/prefix" "$@"
}
stop() {
    ordinary timeout -s KILL 35 "$launcher" shutdown </dev/null || return 1
    stopped || return 1
    active=0
}
cleanup() {
    local rc=$?
    trap - EXIT
    if (( active )); then stop || rc=1; fi
    if (( ! active )); then rm -rf --one-file-system -- "$work" || rc=1; fi
    exit "$rc"
}
trap cleanup EXIT
chmod 0711 "$work"
install -d -m 0700 -o "$uid" -g "$gid" "$work/state"
mount --bind "$base/projection/tree" "$base/lower"
mount -o remount,bind,ro,nosuid,nodev "$base/lower"
verify() {
    "$base/program/cli-startup" "$uid" "$gid" "$entries" "$base" "$generation" "$digest" </dev/null
}
verify
# Bind the exact verified projection. Never mount the private generation tree.
mount --bind "$base/lower" "$root"
mount -o remount,bind,ro,nosuid,nodev "$root"
mount_id=$(findmnt -nr -M "$root" -O ro,nosuid,nodev -o ID)
[[ $mount_id =~ ^[1-9][0-9]*$ ]]
# Keep this selection private. No system binary is overwritten, and the
# launcher still checks the server at the normal installation path.
mount --bind "$base/program/darlingserver" "$server"
mount -o remount,bind,ro,nosuid,nodev "$server"
server_id=$(findmnt -nr -M "$server" -O ro,nosuid,nodev -o ID)
[[ $server_id =~ ^[1-9][0-9]*$ ]]
check_lower() {
    [[ $(findmnt -nr -M "$server" -O ro,nosuid,nodev -o ID) == "$server_id" ]]
    [[ "$server" -ef "$base/program/darlingserver" ]]
    [[ $(findmnt -nr -M "$root" -O ro,nosuid,nodev -o ID) == "$mount_id" ]]
    [[ "$root" -ef "$base/lower" && "$root/usr/lib/dyld" -ef "$base/lower/usr/lib/dyld" ]]
}
check_lower
ordinary "$launcher" prefix create --prefix "$work/state/prefix" --json
ordinary /bin/sh -ec 'set -C; echo indexed-overlayfs > "$DPREFIX/.darling-fsmode"'
for phase in initial restart; do
    check_lower
    active=1
    ordinary /bin/sh "$contract" "$launcher" /bin/sh -ec '
        test -r /usr/lib/dyld
        test -x /opt/sudo-upstream/bin/sudo
        test -x /opt/sudo-upstream/sbin/visudo
        test -r /opt/sudo-upstream/libexec/sudo/sudoers.so
        test "$(/usr/bin/id -u)" = "$1"
        test "$(/usr/bin/id -g)" = "$2"
        /usr/bin/id
    ' sh "$uid" "$gid"
    # Observe the live executable before handing shutdown to the launcher.
    live=()
    for exe in /proc/[0-9]*/exe; do
        if [[ $exe -ef $server ]]; then live+=("$exe"); fi
    done
    if (( ${#live[@]} != 1 )); then
        printf 'Expected one protected server, found %s\n' "${#live[@]}" >&2
        exit 1
    fi
    printf 'Verified live protected server %s for %s on generation %s\n' "${live[0]}" "$phase" "$generation"
    stop
    check_lower
    printf 'Guest %s stopped on generation %s with lower mount %s\n' "$phase" "$generation" "$mount_id"
done
verify
check_lower
umount "$server"
umount "$root"
umount "$base/lower"
printf 'PASS: verified generation %s through protected guest startup, restart and shutdown\n' "$generation"
