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
    if [[ "$gid_bound" == 1 ]]; then
        umount /etc/subgid || failure=1
    fi
    if [[ "$uid_bound" == 1 ]]; then
        umount /etc/subuid || failure=1
    fi
    rm -rf -- "$fixture" || failure=1
    return "$failure"
}
trap cleanup EXIT
trap 'exit 143' TERM
trap 'exit 130' INT
# liblxc invokes shadow helpers, which require explicit subordinate IDs.
# Scope the allocation to this private mount namespace instead of changing
# the host's actual subuid/subgid assignments. The real helpers still
# validate the declared range, and namespace teardown revokes its visibility.
base=$(python3 - <<'PYIDS'
import subprocess
occupied = []
for path in ("/etc/subuid", "/etc/subgid"):
    with open(path) as stream:
        for line in stream:
            if not line.strip() or line.startswith("#"):
                continue
            _, lo, count = line.strip().split(":")
            lo, count = int(lo), int(count)
            if lo < 0 or count <= 0:
                raise ValueError("invalid subordinate ID range")
            occupied.append((lo, lo + count))
for database in ("passwd", "group"):
    for line in subprocess.check_output(["getent", database], text=True).splitlines():
        identifier = int(line.split(":")[2])
        occupied.append((identifier, identifier + 1))
for start in range(200000, 2000000000, 65536):
    if all(start + 65536 <= lo or hi <= start for lo, hi in occupied):
        print(start)
        break
else:
    raise ValueError("no free subordinate range")
PYIDS
)
[[ "$base" =~ ^[0-9]+$ && "$base" -ge 65536 ]]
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
printf data > "$fixture/rootfs/data"
printf private > "$fixture/rootfs/private"
chmod 0600 "$fixture/rootfs/data" "$fixture/rootfs/private"
chown -R "$base:$base" "$fixture/rootfs"
# No network, downloaded image or host bind mount is needed.
"$launcher" "$fixture/containers" "$fixture/rootfs" "$base"
[[ $(cat "$fixture/rootfs/receipt") == lxc-mapped ]]
[[ $(stat -c '%u:%g:%h' "$fixture/rootfs/data") == "$((base + 501)):$((base + 20)):2" ]]
[[ $(stat -c '%i' "$fixture/rootfs/data") == "$(stat -c '%i' "$fixture/rootfs/alias")" ]]
[[ $(stat -c '%u:%g:%a' "$fixture/rootfs/private") == "$base:$base:600" ]]
echo "PASS: liblxc real mapped app container, ownership, credential transition and exit"
