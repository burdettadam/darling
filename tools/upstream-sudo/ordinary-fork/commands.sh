#!/bin/sh
# Direct ordinary Darwin controls. No sudo, policy decision or credential change.
set -eu
umask 077
probe=/opt/command-probe
out=/opt/persist-ordinary/command-output
mkdir "$out"
check_result() {
    test "$(cat "$out/$1")" = "COMMAND_PROBE_RESULT case=$1 failures=0"
    echo "FORK_DIRECT_$1"
}
"$probe" argv 1000 1000 1000 1000 '' 'two words' '-literal' 'semi;colon' '$(literal)' 'line
break' >"$out/argv"
check_result argv
printf 'command input\n' | "$probe" pipe 1000 1000 1000 1000 >"$out/pipe"
check_result pipe
rc=0
"$probe" exit 1000 1000 1000 1000 >"$out/exit" || rc=$?
test "$rc" = 37
check_result exit

"$probe" signal 1000 1000 1000 1000 >"$out/signal" &
child=$!
trap 'kill -TERM "$child" 2>/dev/null || :; wait "$child" || :' EXIT
tries=0
while ! grep -qxF 'COMMAND_SIGNAL_READY case=signal' "$out/signal" 2>/dev/null; do
    kill -0 "$child"
    tries=$((tries + 1))
    test "$tries" -lt 10
    sleep 1
done
kill -TERM "$child"
rc=0
wait "$child" || rc=$?
trap - EXIT
test "$rc" = 73
test "$(cat "$out/signal")" = "COMMAND_SIGNAL_READY case=signal
COMMAND_PROBE_RESULT case=signal failures=0"
echo FORK_DIRECT_signal
