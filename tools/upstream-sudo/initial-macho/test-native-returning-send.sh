#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Linux host control for the fixture only. No Server or guest is started.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
server=${1:-"$here/../../../src/external/darlingserver"}
if [ "$#" -gt 0 ]; then shift; fi
work=$(mktemp -d "${TMPDIR:-/tmp}/darling-bind-sent.XXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM
python3 -I "$server/scripts/generate-rpc-wrappers.py" \
    "$work/include/darlingserver/rpc.h" "$work/internal/rpc.internal.h" \
    "$work/rpc.c" '"rpc_hooks.h"'

# Reuse the Server host extractor. Start below the forward declarations so
# each named function is the definition compiled into the native fixture.
source_file="$here/native-submission-observer.cpp"
extract="$server/tests/host/extract-static.sh"
sh "$extract" "$here/initial_macho_test.cpp" require expectByte > "$work/phase.inc"
"${CXX:-c++}" -std=c++17 -O2 -Wall -Wextra -Werror -pthread -I"$work" \
    "$here/native_phase_wait_test.cpp" "$@" -UNDEBUG -o "$work/phase"
timeout 5 "$work/phase"
echo "Interrupted phase waits passed"

sed -n '/^void observeSent(/,$p' "$source_file" > "$work/definitions.cpp"
{
    sed -n '/^using namespace DarlingServer;/,/^Observer observer;$/p' "$source_file"
    sh "$extract" "$source_file" fail returningAttempt
    sh "$extract" "$work/definitions.cpp" returningReply returningRoute validateReturningReply \
        beforeReturningSend observeReturningSent observeSent
    echo '}'
    echo 'namespace NativeSubmissionObserver {'
    sh "$extract" "$work/definitions.cpp" armReturning returningSnapshot dispatchReturningStages
    echo '}'
    sed -n '/^extern "C" int __real_sendmmsg(/,$p' "$source_file"
} > "$work/observer.inc"

"${CXX:-c++}" -std=c++17 -O2 -Wall -Wextra -Werror -pthread \
    -I"$work" -isystem "$work/include" -I"$server/include" \
    "$here/native_returning_send_test.cpp" -Wl,--wrap=sendmmsg "$@" -UNDEBUG -o "$work/test"
for scenario in accepted rejected expired duplicate invalid ungated; do
    timeout 5 "$work/test" "$scenario"
    echo "BindSent $scenario passed"
done
