#!/bin/bash
# Produce the installer receipt on the build host, before the indexed boot.
set -euo pipefail
here=$(dirname "$(realpath "$0")")
work=$1
trial="$work/stage/trial"
lower="$work/stat-lower"
catalog="$work/stat-build/guest-metadata"
mkdir -p "$lower/data"
printf 'fixture' >"$lower/data/source"
ln "$lower/data/source" "$lower/data/alias"
cmp "$work/sudo-stage/opt/sudo-upstream/etc/sudoers" "$trial/sudo-upstream/etc/sudoers"
install -m600 "$trial/sudo-upstream/etc/sudoers" "$lower/data/sudoers"
system="$work/sudo-system-stage"
mkdir -p "$lower/data/private/"{etc/sudoers.d,var/db/sudo/lectured,var/run/sudo}
install -m600 "$system/etc/sudoers" "$lower/data/private/etc/sudoers"
cmake -S "$here" -B "$work/stat-build"
python3 -IB "$here/../../../../cmake/guest-metadata-payloads.py" \
    --lower "$lower" --catalog-directory "$catalog" \
    --declarations "$(sha256sum "$catalog/generation.manifest" | cut -d' ' -f1)"
mkdir "$trial/stat-catalog"
mkdir -m 0750 "$trial/stat-input"
cp -a "$lower/data" "$trial/stat-input/"
chmod 0555 "$trial/stat-input/data"
chmod 0444 "$trial/stat-input/data/"{source,sudoers}
find "$trial/stat-input/data/private" -type d -exec chmod 0555 {} +
chmod 0444 "$trial/stat-input/data/private/etc/sudoers"
install -m444 "$catalog"/{ownership.json,generation.manifest,payloads.manifest} "$trial/stat-catalog/"
python3 -IB - "$trial" <<'PY'
import hashlib
from pathlib import Path
import sys
trial = Path(sys.argv[1])
with (trial / 'stat-digests').open('xb') as stream:
    for name in ('generation.manifest', 'payloads.manifest'):
        stream.write(hashlib.sha256((trial / 'stat-catalog' / name).read_bytes()).digest())
(trial / 'stat-digests').chmod(0o444)
PY
