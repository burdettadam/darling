#!/bin/bash
set -euo pipefail
here=$(dirname "$(realpath "$0")")
work=$1
server="$here/../../../src/external/darlingserver"
g++ -std=c++17 -O2 -static -I"$server/internal-include" "$here/mirror.cpp" \
    "$server/src/"{prefix-setup,startup-directories,filesystem-object,utility}.cpp -o "$work/mirror"
g++ -std=c++17 -O2 -static -I"$server/internal-include" "$here/indexed-mount.cpp" -o "$work/indexed-mount"
bash "$here/stat-inputs/stage.sh" "$work"
cd "$work/stage"
install -m755 "$work/event-monitor" "$work/event-relay" "$work/event-nopty" "$work/event-conversation" trial/
install -m755 "$work/system-policy/testsudoers" trial/system-testsudoers
cp -R "$work/system-policy/regress" trial/
install -m755 "$work/mirror" trial/mirror
install -m700 "$work/indexed-mount" trial/indexed-mount
install -m644 "$here/copied-runtime.sh" trial/
sha256sum trial/system-testsudoers trial/regress/harness trial/regress/testsudoers/* trial/event-monitor trial/event-relay trial/event-nopty trial/event-conversation trial/mirror trial/indexed-mount trial/stat-digests trial/stat-catalog/* trial/stat-current/* trial/stat-input/data/ordinary trial/copied-runtime.{sh,tsv} >trial/mirror.sha256
sha256sum trial/stat-input/data/private/etc/sudoers trial/system-command/sudo trial/system-policy.dist usr/libexec/darling/usr/{bin/{sudo,cvtsudoers,sudoreplay},sbin/{visudo,sudo_logsrvd,sudo_sendlog}} \
    usr/libexec/darling/usr/libexec/sudo/{libsudo_util.0.dylib,sudoers.so,audit_json.so,group_file.so,system_group.so} >>trial/mirror.sha256
install -m755 "$here/indexed-init.sh" init
install -m644 "$here/indexed-warm.sh" "$here/indexed-check.sh" "$here/indexed-backing.sh" trial/
sha256sum trial/indexed-{warm,check,backing}.sh >>trial/mirror.sha256
install -m644 "$work/overlay.ko" overlay.ko
install -m644 "$work/disk" disk
find . -mindepth 1 -print0 | cpio --null --quiet -o -H newc --owner=0:0 | gzip -1 >"$work/indexed-initrd"
