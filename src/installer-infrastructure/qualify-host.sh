#!/bin/sh
# Qualify the pinned default implementations without modifying submodules.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
root=$(CDPATH= cd -- "$here/../.." && pwd)
bomutils=${BOMUTILS_SOURCE:-"$root/src/external/bomutils"}
installer=${INSTALLER_SOURCE:-"$root/src/external/installer"}
sqlite=${SQLITE_HEADER_DIR:-"$root/src/external/sqlite"}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT HUP INT TERM
cp -R "$bomutils" "$work/bomutils"
cp -R "$installer" "$work/installer"
# Work on detached disposable source copies, not live submodule worktrees.
rm -rf "$work/bomutils/.git" "$work/installer/.git"
cxx=${CXX:-c++}

# Compare the unchanged writer and the new CLI with the historical upstream reader.
"$cxx" -std=c++11 "$bomutils/src/mkbom.cpp" "$bomutils/src/printnode.cpp" "$bomutils/src/crc32.cpp" -o "$work/mkbom"
if [ -n "${BASELINE_LSBOM_SOURCE:-}" ]; then
    cp "$BASELINE_LSBOM_SOURCE" "$work/lsbom-baseline.cpp"
else
    git -C "$bomutils" show c2796cb074aa81e122b16a42164b62945de9a293:src/lsbom.cpp > "$work/lsbom-baseline.cpp"
fi
"$cxx" -std=c++11 -I"$bomutils/src" "$work/lsbom-baseline.cpp" -o "$work/lsbom-old"
"$cxx" -std=c++11 -Wall -Wextra -Werror -I"$here" -I"$work/bomutils/src" \
    "$work/bomutils/src/lsbom.cpp" "$work/bomutils/src/BomReader.cpp" -o "$work/lsbom-shared"
"$cxx" -std=c++11 -Wall -Wextra -Werror \
    -I"$here" -I"$work/installer/src" -I"$bomutils/src" \
    "$work/installer/tests/receipt-lookup.cpp" "$work/installer/src/archive/FileReader.cpp" \
    "$work/bomutils/src/BomReader.cpp" "$here/InstallerBomAdapter.cpp" -o "$work/receipt-lookup"

# Multiple leaves, permissions, ownership, symbolic links and recursive names.
mkdir -p "$work/root/bin" "$work/empty"
printf 'sample' > "$work/root/bin/tool"
chmod 0755 "$work/root/bin/tool"
ln -s tool "$work/root/bin/alias"
i=1
while [ "$i" -le 360 ]; do
    mkdir "$work/root/d$i"
    touch "$work/root/d$i/record"
    i=$((i+1))
done
"$work/mkbom" "$work/root" "$work/test.bom"
"$work/mkbom" "$work/empty" "$work/empty.bom"
for fixture in "$work/test.bom" "$work/empty.bom"; do
    for flags in '' '-s' '-f' '-d' '-l' '-x' '-p Fm/tscl' '-p fgu' '-p flL' '-p f012'; do
        # flags intentionally split into individual CLI tokens.
        "$work/lsbom-old" $flags "$fixture" > "$work/old"
        "$work/lsbom-shared" $flags "$fixture" > "$work/new"
        cmp "$work/old" "$work/new"
    done
done
"$work/receipt-lookup" "$work/test.bom"

# Negative artifacts: malformed headers, block table, and Paths tree.
python3 - "$work/test.bom" "$work" <<'PY'
import pathlib, struct, sys
good = pathlib.Path(sys.argv[1]).read_bytes()
work = pathlib.Path(sys.argv[2])
u32 = lambda offset: struct.unpack_from(">I", good, offset)[0]
index, vars = u32(16), u32(24)
def mutate(name, offset, value):
    bad = bytearray(good)
    struct.pack_into(">I", bad, offset, value)
    (work / (name + ".bad")).write_bytes(bad)
(work / "truncated.bad").write_bytes(good[:20])
(work / "magic.bad").write_bytes(b"badmagic" + good[8:])
mutate("index", 16, len(good) + 1)
mutate("count", index, 0xffffffff)
mutate("vars", 24, len(good))
count = u32(vars)
pos = vars + 4
for _ in range(count):
    block = u32(pos)
    n = good[pos+4]
    if good[pos+5:pos+5+n] == b"Paths":
        tree = u32(index + 4 + 8*block)
        mutate("tree-child", tree + 8, 0xffffffff)
        mutate("path-count", tree + 16, 0)
        break
    pos += 5 + n
else:
    raise AssertionError("Fixture lacks Paths tree")
PY
for bad in "$work/"*.bad; do
    if "$work/lsbom-shared" "$bad" > "$work/negative" 2>&1; then
        echo "Malformed fixture accepted: $bad" >&2
        exit 1
    fi
done
echo "Shared BOM: ten CLI modes, empty + multi-leaf fixtures, installer lookup, seven malformed cases passed."

# Use host SQLite, but compile against the actual guest-pinned header.
# SQLITE_LIBS may select a host library when pkg-config is unavailable.
# shellcheck disable=SC2086
"$cxx" -std=c++11 -Wall -Wextra -Werror -I"$sqlite" -I"$here" \
    "$here/InstallJournal.cpp" "$here/ReceiptTransaction.cpp" "$here/journal-test.cpp" ${SQLITE_LIBS:--lsqlite3} -o "$work/journal-test"
"$work/journal-test" "$work/attempts.db"
python3 - "$work/attempts.db" <<'PY'
import sqlite3, sys
with sqlite3.connect(sys.argv[1]) as db:
    assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
PY
echo "SQLite integrity check passed."
mkdir "$work/receipts"
"$cxx" -std=c++11 -Wall -Wextra -Werror -I"$sqlite" -I"$here"     "$here/InstallJournal.cpp" "$here/ReceiptTransaction.cpp" "$here/receipt-pair-test.cpp" ${SQLITE_LIBS:--lsqlite3} -o "$work/pair-test"
"$work/pair-test" "$work/receipts"
"$cxx" -std=c++11 -Wall -Wextra -Werror -I"$sqlite" -I"$here"     -DRECEIPTS_DIR=\""$work/receipts"\" "$here/InstallJournal.cpp" "$here/ReceiptTransaction.cpp"     "$here/journal-recovery.cpp" ${SQLITE_LIBS:--lsqlite3} -o "$work/installer-journal"
"$work/installer-journal" status | grep -Fx "No unresolved installation"

if [ "${BENCHMARK:-0}" = 1 ]; then
    "$cxx" -O2 -std=c++11 -I"$bomutils/src" "$work/lsbom-baseline.cpp" -o "$work/old-opt"
    "$cxx" -O2 -std=c++11 -I"$here" -I"$bomutils/src" \
        "$work/bomutils/src/lsbom.cpp" "$work/bomutils/src/BomReader.cpp" -o "$work/new-opt"
    mkdir "$work/large"
    python3 - "$work/large" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1])
for i in range(100):
    d = p / f"d{i:03}"
    d.mkdir()
    for j in range(100):
        (d / f"file{j:03}").touch()
PY
    "$work/mkbom" "$work/large" "$work/large.bom"
    python3 - "$work" <<'PY'
import pathlib, statistics, subprocess, sys, time
p = pathlib.Path(sys.argv[1])
args = ["-s", str(p / "large.bom")]
old, new = (str(p / name) for name in ["old-opt", "new-opt"])
a = subprocess.check_output([old] + args)
b = subprocess.check_output([new] + args)
assert a == b
print("Matching large manifest rows:", len(a.splitlines()))
times = {old: [], new: []}
for i in range(13):
    for command in ([old, new] if i % 2 == 0 else [new, old]):
        begin = time.monotonic()
        subprocess.run([command] + args, stdout=subprocess.DEVNULL, check=True)
        times[command].append(time.monotonic() - begin)
for command in [old, new]:
    print(pathlib.Path(command).name, "median milliseconds:",
          round(statistics.median(times[command]) * 1000, 2))
PY
fi

