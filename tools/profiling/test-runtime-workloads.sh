#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
"${CC:-cc}" -std=gnu11 -O2 -Wall -Wextra -Werror "$here/runtime-workload.c" -ldl -o "$work/workload"
"${CC:-cc}" -O2 -Wall -Wextra -Werror -shared -fPIC "$here/runtime-library.c" -o "$work/libprobe.so"
python3 -c 'import sys; open(sys.argv[1],"wb").write(bytes(range(64)))' "$work/input"
for mode in stat read dyld; do
    path="$work/input"
    if [[ $mode == dyld ]]; then path="$work/libprobe.so"; fi
    "$work/workload" "$mode" "$path" 200 > "$work/$mode.csv"
    python3 - "$mode" "$work/$mode.csv" <<'PY'
import csv, math, sys
with open(sys.argv[2]) as f:
    rows = list(csv.DictReader(f))
assert len(rows) == 12
for i, row in enumerate(rows):
    assert row["workload"] == sys.argv[1] and int(row["sample"]) == i
    assert int(row["iterations"]) == 200
    value = float(row["ns_per_op"])
    assert math.isfinite(value) and value > 0
PY
done
if "$work/workload" read /dev/null 200 > "$work/bad.csv" 2>/dev/null; then
    echo 'invalid fixture was accepted' >&2
    exit 1
fi
echo 'PASS: portable workload CSV and invalid-input control'
