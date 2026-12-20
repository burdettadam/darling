#!/bin/sh
# Direct ordinary Darwin controls. No sudo, policy decision or credential change.
set -eu
umask 077
probe=/opt/command-probe
out=/opt/persist-ordinary/command-output
signal_output() {
    if [ "$1" = signal-pty ]; then
        tr -d '\r' <"$out/$1"
    else
        cat "$out/$1"
    fi
}
signal_child() (
    mode=$1
    if [ "$mode" = signal-pty ]; then
        # Noninteractive shells otherwise give a background job /dev/null.
        "$probe" "$mode" 1000 1000 1000 1000 </dev/tty &
    else
        "$probe" "$mode" 1000 1000 1000 1000 >"$out/$mode" &
    fi
    child=$!
    trap 'kill -KILL "$child" 2>/dev/null || :; wait "$child" || :' EXIT
    tries=0
    while ! signal_output "$mode" | grep -qxF "COMMAND_SIGNAL_READY case=$mode"; do
        kill -0 "$child" || exit 1
        tries=$((tries + 1))
        test "$tries" -lt 10 || exit 1
        sleep 1
    done
    kill -TERM "$child" || exit 1
    rc=0
    wait "$child" || rc=$?
    trap - EXIT
    exit "$rc"
)
if [ "${1-}" = signal-pty ]; then
    signal_child signal-pty
    exit 0
fi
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

for mode in signal signal-pty; do
    rc=0
    if [ "$mode" = signal-pty ]; then
        /usr/bin/script -q /dev/null /bin/sh "$0" "$mode" </dev/null >"$out/$mode" 2>&1 || rc=$?
    else
        : >"$out/$mode"
        signal_child "$mode" || rc=$?
    fi
    if [ "$rc" != 73 ] || [ "$(signal_output "$mode")" != "COMMAND_SIGNAL_READY case=$mode
COMMAND_PROBE_RESULT case=$mode failures=0" ]; then
        echo "command $mode status=$rc" >&2
        cat "$out/$mode" >&2
        exit 1
    fi
    echo "FORK_DIRECT_$mode"
done

# Darwin script(1) supplies a new foreground session through login_tty.
# Require both probe records and the final child's deliberate exit code.
rc=0
/usr/bin/script -q /dev/null /bin/sh -ec '
    /opt/command-probe pty 1000 1000 1000 1000
    exec /opt/command-probe exit 1000 1000 1000 1000
' </dev/null >"$out/pty" 2>&1 || rc=$?
if [ "$rc" != 37 ] || [ "$(tr -d '\r' <"$out/pty")" != 'COMMAND_PROBE_RESULT case=pty failures=0
COMMAND_PROBE_RESULT case=exit failures=0' ]; then
    echo "terminal command status=$rc" >&2
    cat "$out/pty" >&2
    exit 1
fi
echo FORK_DIRECT_pty
echo FORK_DIRECT_pty_exit

# Exercise upstream's lock, child exec, reparse and rename on an uninstalled
# document containing only the editor selection. The installed files stay put.
visudo=/opt/sudo-upstream/sbin/visudo
scratch=/opt/visudo-check
mkdir "$scratch"
document="$scratch/sample file"
printf '%s\n' 'Defaults editor=/opt/ordinary-editor.sh' >"$document"
edit_document() {
    DARLING_EDIT_PASS="$1" DARLING_EDITOR_EMPTY='' DARLING_EDITOR_TEXT='first line
second line = two words' "$visudo" -f "$document" </dev/null
    test ! -e "$document.tmp" && test ! -L "$document.tmp" || exit 1
}
edit_document first
printf '%s\n' 'Defaults editor=/opt/ordinary-editor.sh' '# ordinary editor completed' |
    /usr/bin/cmp - "$document"
"$visudo" -c -f "$document" >"$out/recheck"
grep -Fx "$document: parsed OK" "$out/recheck"
echo FORK_VISUDO_EDIT
edit_document second
printf '%s\n' 'Defaults editor=/opt/ordinary-editor.sh' '# ordinary editor completed' '# second edit completed' |
    /usr/bin/cmp - "$document"
"$visudo" -c -f "$document" >"$out/recheck-second"
grep -Fx "$document: parsed OK" "$out/recheck-second"
echo FORK_VISUDO_LOCK_REEDIT
