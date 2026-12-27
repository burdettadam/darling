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
# Exercise the installed XAR backend with package data in a disposable
# directory. Never extract into the staged installation or activate policy.
(
    cd "$out"
    mkdir xar-input xar-output
    cp /opt/sudo-upstream/etc/sudo.conf xar-input/sudo.conf
    (cd xar-input && /usr/bin/xar -cf ../config.xar sudo.conf)
    /usr/bin/xar -tf config.xar >config.list
    test "$(cat config.list)" = sudo.conf
    (cd xar-output && /usr/bin/xar -xf ../config.xar)
    test -f xar-output/sudo.conf && test ! -L xar-output/sudo.conf || exit 1
    /usr/bin/cmp /opt/sudo-upstream/etc/sudo.conf xar-output/sudo.conf
)
echo FORK_XAR_CONFIG_ROUNDTRIP
check_regression() (
    name=$1 expected=$2
    if ! "/Volumes/SystemRoot/trial/$name" >"$out/$name" 2>&1 ||
        [ "$(cat "$out/$name")" != "$expected" ]; then
        cat "$out/$name" >&2
        exit 1
    fi
)
run_regression() (
    check_regression "$1" "$2"
    echo "FORK_${3}_$1"
)
# sudoers timestamp directories use sudo_open_parent_dir. The upstream
# regression creates relative paths, so confine it to an empty guest directory.
(
    mkdir "$out/parents"
    cd "$out/parents"
    check_regression open_parent_dir_test 'open_parent_dir_test: 9 tests run, 0 errors, 100% success rate'
    cd "$out"
    rmdir parents
)
# Check sparse descriptor enumeration independently of sudo's fallback loop.
run_regression proc-info-listfds 'PASS: sparse descriptor list and alias flags' DESCRIPTOR
run_regression closefrom_test 'closefrom_test: 5 tests run, 0 errors, 100% success rate' DESCRIPTOR
# Exercise both the Mach clock API and the wall-clock sysctl path used by sudo.
run_regression proc-start-cpu-time PASS TIME
run_regression check_starttime 'check_starttime: 3 tests run, 0 errors, 100% success rate' TIME
run_regression posix-spawn-exec-complete PASS DARWIN
run_regression mincore-unaligned 'ok   aligned, 8 bytes
ok   unaligned, 8 bytes
ok   unaligned word on the stack
ok   unaligned, crossing a page
ok   unaligned, to the end of the next page
ok   unaligned, zero length
ok   aligned, zero length
PASS' DARWIN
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
    /Volumes/SystemRoot/trial/check_ttyname
    exec /opt/command-probe exit 1000 1000 1000 1000
' </dev/null >"$out/pty" 2>&1 || rc=$?
if [ "$rc" != 37 ] || [ "$(tr -d '\r' <"$out/pty")" != 'COMMAND_PROBE_RESULT case=pty failures=0
check_ttyname: 2 tests run, 0 errors, 100% success rate
COMMAND_PROBE_RESULT case=exit failures=0' ]; then
    echo "terminal command status=$rc" >&2
    cat "$out/pty" >&2
    exit 1
fi
echo FORK_DIRECT_pty
echo FORK_DIRECT_pty_exit
echo FORK_TTY_check_ttyname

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

# Explicit files only. The initrd supplies a root-owned, readable copy;
# create an ordinary-owned copy with the configured mode and identical bytes.
original=/Volumes/SystemRoot/trial/sudo-upstream/etc/sudoers
copy="$scratch/ordinary.sudoers"
(set -C; umask 0227; cat "$original" >"$copy")
check_metadata() (
    file=$1 metadata=$2 positive=$3 diagnostic=$4
    test "$(/usr/bin/stat -f '%u:%g:%p' "$file")" = "$metadata"
    "$visudo" -c "$positive" -f "$file" >"$out/metadata-ok" 2>&1 ||
        { cat "$out/metadata-ok" >&2; exit 1; }
    grep -qxF "$file: parsed OK" "$out/metadata-ok"
    rc=0
    "$visudo" -c -O -P -f "$file" >"$out/metadata-rejected" 2>&1 || rc=$?
    if [ "$rc" != 1 ] || [ "$(grep -F "$file:" "$out/metadata-rejected")" != "$file: $diagnostic" ]; then
        cat "$out/metadata-rejected" >&2
        exit 1
    fi
)
check_metadata "$copy" 1000:1000:100440 -P 'wrong owner (uid, gid) should be (0, 0)'
echo FORK_VISUDO_WRONG_OWNER
check_metadata "$original" 0:0:100644 -O 'bad permissions, should be mode 0440'
/usr/bin/cmp "$original" "$copy"
echo FORK_VISUDO_WRONG_MODE

# Upstream's parser reads stdin and never runs the requested command.
check_match() (
    expected=$1 decision=$2 password=$3
    shift 3
    rc=0
    /Volumes/SystemRoot/trial/testsudoers "$@" >"$out/match" 2>&1 || rc=$?
    if [ "$rc" != "$expected" ] || ! grep -qxF 'Parses OK' "$out/match" ||
        [ "$(grep -xcF 'Password required' "$out/match")" != "$password" ] ||
        [ "$(grep '^Command ' "$out/match")" != "Command $decision" ]; then
        cat "$out/match" >&2
        exit 1
    fi
)
match_rule() (
    arg=$1 expected=$2 decision=$3 user=$4 subject=$5
    printf '%s\n' "$subject ALL=(ubuntu:ubuntu) /usr/bin/id -u, !/usr/bin/id -g" |
        check_match "$expected" "$decision" 1 -u ubuntu -g ubuntu "$user" /usr/bin/id "$arg"
)
# Exercise the numeric run-as rule from the command policy fixture. Missing
# matches differ from an explicit negation and must return status 2, not 3.
match_policy() (
    check_match "$1" "$2" 0 -u "#$3" -g "#$4" ubuntu "/opt/darling-sudo-policy/$5" "$6" \
        </Volumes/SystemRoot/trial/parser-policy
)
# On Darwin, upstream's getgrouplist_test compiles out its checks when
# getgrouplist_2 is available. Exercise the actual sudo utility path instead.
getgids=/Volumes/SystemRoot/trial/getgids
# Compare getpwuid and getpwnam for the invoking user before the wide fixture.
"$getgids" >"$out/caller-groups"
"$getgids" ubuntu >"$out/named-groups"
cmp "$out/caller-groups" "$out/named-groups"
/usr/bin/id -G ubuntu >"$out/id-groups"
cmp "$out/caller-groups" "$out/id-groups"
awk 'NR != 1 || NF < 1 {exit 1}
    {for (i=1; i<=NF; i++) if ($i !~ /^[0-9]+$/ || seen[$i]++) exit 1}
    END {if (NR != 1 || !seen[1000]) exit 1}' "$out/caller-groups"
wide=darling-sudo-wide
"$getgids" "$wide" >"$out/groups"
awk 'NR != 1 || NF != 21 {exit 1}
    {for (i=1; i<=NF; i++) if ($i !~ /^[0-9]+$/ || $i<60021 || $i>60041 || seen[$i]++) exit 1}
    END {if (NR != 1) exit 1}' "$out/groups"
match_rule -u 0 allowed ubuntu ubuntu
match_rule -u 0 allowed "$wide" "%$wide-60041"
match_policy 0 allowed 0 0 command allowed
echo FORK_TESTSUDOERS_allowed
match_rule -g 3 denied ubuntu ubuntu
match_rule -g 3 denied "$wide" "%$wide-60041"
echo FORK_TESTSUDOERS_denied
match_rule -G 2 unmatched ubuntu ubuntu
match_rule -u 2 unmatched ubuntu "%$wide-60041"
match_policy 2 unmatched 0 0 denied-command denied
match_policy 2 unmatched 0 0 command denied
match_policy 2 unmatched 1000 0 command allowed
match_policy 2 unmatched 0 1000 command allowed
echo FORK_TESTSUDOERS_unmatched
