#!/bin/bash
# Shared by the cold/restart test and actual sudo invocation. Both callers
# are already in a private namespace with the previous guest stopped.
mount_projection() {
    server=/usr/bin/darlingserver
    [[ -f $server && ! -L $server && -x $server && ! -L $base/program/darlingserver ]]
    [[ $(stat -c '%u:%g:%a' "$base/program/darlingserver") == 0:0:755 ]]
    mount --bind "$base/projection/tree" "$base/lower"
    mount -o remount,bind,ro,nosuid,nodev "$base/lower"
}

mount_protected_server() {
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
}

check_lower() {
    [[ $(findmnt -nr -M "$server" -O ro,nosuid,nodev -o ID) == "$server_id" ]]
    [[ "$server" -ef "$base/program/darlingserver" ]]
    [[ $(findmnt -nr -M "$root" -O ro,nosuid,nodev -o ID) == "$mount_id" ]]
    [[ "$root" -ef "$base/lower" && "$root/usr/lib/dyld" -ef "$base/lower/usr/lib/dyld" ]]
}

release_protected_server() {
    umount "$server"
    umount "$root"
    umount "$base/lower"
}
