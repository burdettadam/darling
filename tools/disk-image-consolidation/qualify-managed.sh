#!/bin/bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
server=$(realpath "$1")
dmg=$(realpath "$2")/src
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir "$work/authority"
python3 - "$here" "$work/gpt" <<'PY'
import runpy, sys
from pathlib import Path
f = runpy.run_path(str(Path(sys.argv[1]) / "qualify-partitions.py"))
f["gpt"](Path(sys.argv[2]), [(0, 64, 256, f["HFS"], "Café"), (4, 512, 512, f["APFS"], "Data")])
PY
# The optional override permits matching runtime-only libblkid test environments.
read -r -a cflags <<< "${DMG_BLKID_CFLAGS:-$(pkg-config --cflags blkid)}"
read -r -a libs <<< "${DMG_BLKID_LIBS:-$(pkg-config --libs blkid)}"
"${CXX:-c++}" -std=c++17 -O2 -pthread -I"$server/internal-include" -I"$server/include" \
    -I"$server/tests/host" -I"$dmg" "${cflags[@]}" "$here/test-managed-snapshot.cpp" \
    "$server/src/filesystem-authority.cpp" "$server/src/readable-object.cpp" \
    "$server/src/filesystem-object.cpp" "$server/src/filesystem-records.cpp" "$server/src/utility.cpp" \
    "$dmg/GuestPartitionMap.cpp" "$dmg/PartitionSnapshot.cpp" "$dmg/native-partitions.cpp" \
    "$dmg/FileReader.cpp" "$dmg/Reader.cpp" -lcrypto "${libs[@]}" -o "$work/test"
"$work/test" "$work/authority" "$work/gpt"
