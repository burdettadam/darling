#!/bin/bash
# One minimal, isolated, mapped-ID app container on a disposable hosted runner.
set -euo pipefail
[[ $# == 2 && $(id -u) == 0 ]]
launcher=$1
guest=$2
for file in "$launcher" "$guest"; do
    [[ -x "$file" && $(stat -c %u "$file") == 0 ]]
done
umask 077
fixture=$(mktemp -d /tmp/darling-lxc.XXXXXXXX)
trap 'rm -rf -- "$fixture"' EXIT
chmod 0711 "$fixture"
mkdir -m 0700 "$fixture/containers"
mkdir -m 0755 "$fixture/rootfs" "$fixture/rootfs/proc"
install -m 0755 "$guest" "$fixture/rootfs/probe"
printf data > "$fixture/rootfs/data"
printf private > "$fixture/rootfs/private"
chmod 0600 "$fixture/rootfs/data" "$fixture/rootfs/private"
chown -R 200000:200000 "$fixture/rootfs"
# No network, downloaded image or host bind mount is needed.
"$launcher" "$fixture/containers" "$fixture/rootfs"
[[ $(cat "$fixture/rootfs/receipt") == lxc-mapped ]]
[[ $(stat -c '%u:%g:%h' "$fixture/rootfs/data") == 200501:200020:2 ]]
[[ $(stat -c '%i' "$fixture/rootfs/data") == "$(stat -c '%i' "$fixture/rootfs/alias")" ]]
[[ $(stat -c '%u:%g:%a' "$fixture/rootfs/private") == 200000:200000:600 ]]
echo "PASS: liblxc real mapped app container, ownership, credential transition and exit"
