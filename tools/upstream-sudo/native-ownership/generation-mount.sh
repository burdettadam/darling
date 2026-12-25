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
if [[ $phase == sudo ]]; then
    source "$base/program/protected-mount.sh"
    mount_projection
    mount_protected_server
    check_lower
    rc=0
    setpriv --reuid="$SUDO_UID" --regid="$SUDO_GID" --init-groups -- \
        /usr/bin/env -i "$@" CLI_GENERATION_MOUNT_ID="$mount_id" CLI_SERVER_MOUNT_ID="$server_id" \
        /bin/bash "$recipe" </dev/null || rc=$?
    /usr/bin/python3 -IB "$base/program/runtime-stopped.py" "$root" /usr/bin/darling
    check_lower
    release_protected_server
    exit "$rc"
fi
mount --bind "$base/runtime" "$root"
mount -o remount,bind,nosuid,nodev "$root"
id=$(findmnt -nr -M "$root" -O nosuid,nodev -o ID)
[[ $id =~ ^[1-9][0-9]*$ && $root -ef $base/runtime ]]
fixture=()
if [[ $phase == active || $phase == volume ]]; then fixture=(--sudo-fixture); fi
verify() {
    [[ $(findmnt -nr -M "$root" -O nosuid,nodev -o ID) == "$id" ]]
    /usr/bin/python3 -IB "$base/program/runtime-stopped.py" "$root" /usr/bin/darling
    /usr/bin/python3 -IB "$base/program/check-generation.py" "$base/projection/tree" "$root" \
        --installed "$base/installed/usr/libexec/darling" "${fixture[@]}"
}
ordinary=(setpriv --reuid="$SUDO_UID" --regid="$SUDO_GID" --init-groups --
    /usr/bin/env -i "$@" CLI_GENERATION_MOUNT_ID="$id")
check_images() {
    # The receipts and build files belong to the ordinary runner.
    "${ordinary[@]}" /bin/bash -ec '
        exec python3 -IB "$DARLING_SRC/tools/upstream-sudo/pam-contracts/inputs.py" verify-images \
            --work "$SUDO_DARLING_EXPERIMENT" --runtime-root "$DARLING_ROOT" \
            --source-sha "$GITHUB_SHA" --generation "$CLI_GENERATION_ID"
    ' </dev/null
}
verify
if [[ $phase == direct ]]; then
    "${ordinary[@]}" /bin/bash "$(dirname "$recipe")/native-ownership/stage-direct.sh" </dev/null
    fixture=(--sudo-fixture)
    verify
fi
if [[ $phase == direct || $phase == active ]]; then check_images; fi
rc=0
"${ordinary[@]}" /bin/bash "$recipe" </dev/null || rc=$?
verify
if [[ $phase == direct || $phase == active ]]; then check_images; fi
umount "$root"
exit "$rc"
