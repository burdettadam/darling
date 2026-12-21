#!/bin/bash
# Produce the installer receipt on the build host, before the indexed boot.
set -euo pipefail
here=$(dirname "$(realpath "$0")")
work=$1
trial="$work/stage/trial"
lower="$work/stat-lower"
catalog="$work/stat-build/guest-metadata"
mkdir -p "$lower/data"
printf 'before' >"$lower/data/ordinary"
printf 'fixture' >"$lower/data/source"
ln "$lower/data/source" "$lower/data/alias"
cmp "$work/sudo-stage/opt/sudo-upstream/etc/sudoers" "$trial/sudo-upstream/etc/sudoers"
install -m600 "$trial/sudo-upstream/etc/sudoers" "$lower/data/sudoers"
system="$work/sudo-system-stage"
mkdir -p "$lower/data/private/"{etc/sudoers.d,var/db/sudo/lectured,var/run/sudo}
install -m600 "$system/etc/sudoers" "$lower/data/private/etc/sudoers"
cmake -S "$here" -B "$work/stat-build"
# Build both receipt sets before boot. Only the inert ordinary file changes.
# The second payload manifest is never computed from the guest's output.
generation=$(sha256sum "$catalog/generation.manifest" | cut -d' ' -f1)
for name in stat-catalog stat-current; do
    tree="$lower"
    if [[ $name == stat-current ]]; then
        tree="$work/stat-edited"
        cp -a "$lower" "$tree"
        printf 'after-write' >"$tree/data/ordinary"
    fi
    out="$trial/$name"
    mkdir "$out"
    install -m444 "$catalog"/{ownership.json,generation.manifest} "$out/"
    python3 -IB "$here/../../../../cmake/guest-metadata-payloads.py" \
        --lower "$tree" --catalog-directory "$out" --declarations "$generation"
    chmod 0444 "$out/payloads.manifest"
done
mkdir -m 0750 "$trial/stat-input"
cp -a "$lower/data" "$trial/stat-input/"
chmod 0555 "$trial/stat-input/data"
chmod 0444 "$trial/stat-input/data/"{source,sudoers,ordinary}
find "$trial/stat-input/data/private" -type d -exec chmod 0555 {} +
chmod 0444 "$trial/stat-input/data/private/etc/sudoers"
python3 -IB - "$trial" <<'PY'
import hashlib
from pathlib import Path
import sys
trial = Path(sys.argv[1])
with (trial / 'stat-digests').open('xb') as stream:
    for directory, name in (('stat-catalog', 'generation.manifest'),
                            ('stat-catalog', 'payloads.manifest'),
                            ('stat-current', 'payloads.manifest')):
        stream.write(hashlib.sha256((trial / directory / name).read_bytes()).digest())
(trial / 'stat-digests').chmod(0o444)
PY
