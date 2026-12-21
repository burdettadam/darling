#!/bin/sh
# Fixture allocator forwarding/ordering controls only; no native guest claim.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/darling-native-deallocation.XXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM
compile() {
    "${CXX:-c++}" -std=c++17 -O2 -Wall -Wextra -Werror -pthread -fno-builtin-free \
        "$here/native-deallocation-observer.cpp" "$here/native_deallocation_observer_test.cpp" "$@"
}
compile -Wl,--wrap=free -o "$work/forwarding"
"$work/forwarding"
compile -DNATIVE_DEALLOCATION_CONTROLLED_FREE -o "$work/ordering"
"$work/ordering"
# Keep the observer implementation but deliberately omit linker interception.
# Exactly the five positive free observations must fail; absence is not a pass.
compile -Wl,--defsym=__real_free=free -o "$work/unwrapped"
set +e
"$work/unwrapped" > "$work/unwrapped.out" 2> "$work/unwrapped.err"
negative_status=$?
set -e
test "$negative_status" -eq 1
python3 - "$work/unwrapped.out" "$work/unwrapped.err" <<'PY'
import json
import pathlib
import sys
output = pathlib.Path(sys.argv[1]).read_text()
errors = pathlib.Path(sys.argv[2]).read_text()
print('Expected unwrapped negative control:')
print(output + errors, end='')
result = json.loads(output)
assert result == {'checks': 20, 'failures': 5}, result
assert errors.splitlines() == [
    'FAIL real forwarded control free is observed',
    'FAIL real forwarded current thread-slot free is observed',
    'FAIL real forwarded current task-slot free is observed',
    'FAIL real forwarded thread-slot free is observed',
    'FAIL real forwarded task-slot free is observed',
]
print('Unwrapped negative control: exactly five absent free observations detected')
PY
