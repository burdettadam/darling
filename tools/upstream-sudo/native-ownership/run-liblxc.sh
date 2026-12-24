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
uid_assigned=0
gid_assigned=0
cleanup() {
    local failure=0
    if [[ "$gid_assigned" == 1 ]]; then
        usermod --del-subgids "$base-$last" root || failure=1
    fi
    if [[ "$uid_assigned" == 1 ]]; then
        usermod --del-subuids "$base-$last" root || failure=1
    fi
    rm -rf -- "$fixture" || failure=1
    return "$failure"
}
trap cleanup EXIT
trap 'exit 143' TERM
trap 'exit 130' INT
# liblxc uses the shadow helpers (newuidmap/newgidmap), which require an
# explicit subordinate range even for this root-driven fixture. Allocate a
# non-overlapping range on this disposable runner; revoke it on exit.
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
last=$((base + 65535))
usermod --add-subuids "$base-$last" root
uid_assigned=1
usermod --add-subgids "$base-$last" root
gid_assigned=1
chmod 0711 "$fixture"
mkdir -m 0700 "$fixture/containers"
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
