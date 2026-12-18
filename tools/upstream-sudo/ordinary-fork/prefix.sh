# Sourced by the ordinary fork runner after the first shutdown.
# Use only the disposable nonroot prefix. Never replace the installed provider.
assert_stopped() {
    for exe in /proc/[0-9]*/exe; do
        case "$(readlink "$exe" || :)" in
            /usr/bin/darling*|/usr/libexec/darling/*|/trial/home/prefix/*)
                echo "FAIL: surviving guest executable $exe" >&2
                return 1 ;;
        esac
    done
}
assert_stopped
test ! -L "$DPREFIX/opt"
mkdir -p "$DPREFIX/opt"
app=/opt/sudo-upstream
for name in ownership pam-tty sudo-upstream; do
    test ! -e "$DPREFIX/opt/$name" && test ! -L "$DPREFIX/opt/$name" || exit 1
    cp -R "/trial/$name" "$DPREFIX/opt/"
done
test ! -u "$DPREFIX$app/bin/sudo"
for file in bin/sudo sbin/visudo libexec/sudo/libsudo_util.0.dylib etc/sudoers etc/sudo.conf; do
    cmp "/trial/sudo-upstream/$file" "$DPREFIX$app/$file"
done
cmp /trial/ownership "$DPREFIX/opt/ownership"
cmp /trial/pam-tty "$DPREFIX/opt/pam-tty"
for path in "$DPREFIX/private" "$DPREFIX/private/etc" "$DPREFIX/private/etc/pam.d"; do
    test -d "$path"
    test ! -L "$path"
done
service="$DPREFIX/private/etc/pam.d/sudo"
test ! -L "$service"
if [ ! -e "$service" ]; then
    (set -C; umask 022; cat /trial/pam-service >"$service")
fi
check_service() {
    test ! -L "$service"
    test -f "$service"
    test "$(stat -c '%u:%g %a' "$service")" = '1000:1000 644'
    cmp /trial/pam-service "$service"
}
# Preserve the guest exit status. Snapshot task states before the existing
# launcher deadline, while the stalled child and its parent are still alive.
package_check() {
    guest /bin/sh /Volumes/SystemRoot/trial/package.sh "$1" &
    runner=$!
    seconds=0
    while kill -0 "$runner" 2>/dev/null && [ "$seconds" -lt 40 ]; do
        sleep 1
        seconds=$((seconds + 1))
    done
    if kill -0 "$runner" 2>/dev/null; then
        echo "package: $1 still running after $seconds seconds"
        log_path="$DPREFIX/private/var/log/dserver.log"
        if [ -f "$log_path" ] && [ ! -L "$log_path" ]; then
            # Keep service threads separately: the receiver usually predates
            # the package process. Never include message bodies or arguments.
            routes=$(tail -c 4194304 "$log_path" |
                sed -nE -e 's/.*Received call #[0-9]+ \(([a-zA-Z0-9_]+)\) from PID ([0-9]+) .*TID ([0-9]+) .*/\2 \3 \1/p' \
                    -e 's/.* ([0-9]+)\([0-9]+\):([0-9]+)\([0-9]+\): Mach send id=(-?[0-9]+) receiver=(-?[0-9]+)$/\1 \2 mach:\3:ns\4/p' |
                awk -v first="$runner" '
                    {
                        key = $1 "/" $2
                        if ($1 >= first && $3 ~ /^mach:-?[0-9]+:ns[0-9]+$/) {
                            split($3, route, ":ns")
                            receiver[route[2]] = 1
                        }
                        if (!(key in count) && ++tasks[$1 >= first] > 256) next
                        pid[key] = $1
                        sub(/^dserver_callnum_/, "", $3)
                        recent[key, count[key]++ % 12] = $3
                    }
                    function emit(key, i) {
                        printf "rpc %s %d", key, count[key]
                        for (i = count[key] > 12 ? count[key]-12 : 0; i < count[key]; i++)
                            printf " %s", recent[key, i % 12]
                        print ""
                    }
                    END {
                        # DARLING_NONROOT uses the VM PID namespace. Print
                        # callers last to preserve them under the byte cap.
                        for (key in count)
                            if (pid[key] < first && (pid[key] in receiver)) emit(key)
                        for (key in count)
                            if (pid[key] >= first) emit(key)
                    }' | tail -c 8192)
            printf '%s\n' "$routes"
            printf '%s\n' "$routes" | awk -v first="$runner" '
                $1 == "rpc" && $2 ~ /^[0-9]+\/[0-9]+$/ {
                    split($2, ids, "/")
                    if (ids[1]+0 < first && ++n <= 24) print ids[1], ids[2]
                }' | while read -r owner tid; do
                    thread=/proc/$owner/task/$tid
                    [ -r "$thread/wchan" ] || continue
                    printf 'receiver %s/%s wait=%s\n' "$owner" "$tid" \
                        "$(cat "$thread/wchan" 2>/dev/null || :)"
                done
        fi
        for proc in /proc/[0-9]*; do
            [ -e "$proc/exe" ] || continue
            read -r pid name state parent rest <"$proc/stat" || continue
            ns=$(awk '/^NSpid:/ {print $NF}' "$proc/status" 2>/dev/null || :)
            printf 'task %s %s state=%s parent=%s ns=%s wait=%s\n' "$pid" "$name" "$state" "$parent" "$ns" \
                "$(cat "$proc/wchan" 2>/dev/null || :)"
        done
    fi
    wait "$runner"
}
check_service
# Only the first, disposable package-preparation session needs RPC diagnostics.
export DSERVER_LOG_LEVEL=debug
for phase in prepare verify; do
    log="$HOME/$phase.log"
    guest /opt/ownership "$phase" persistence /opt/persist-ordinary /unused 1000 1000 0 0 >"$log" 2>&1 ||
        { cat "$log"; exit 1; }
    grep -Ex "OWNERSHIP_PERSISTENCE_RESULT case=persistence phase=$phase checks=[1-9][0-9]* failures=0" "$log"
    package_check "$phase"
    if [ "$phase" = verify ]; then
        guest "$app/sbin/visudo" -c -f "$app/etc/sudoers" >"$HOME/valid.log" 2>&1 ||
            { cat "$HOME/valid.log"; exit 1; }
        grep -Fx "$app/etc/sudoers: parsed OK" "$HOME/valid.log"
        echo FORK_POLICY_VALID
        rc=0
        guest "$app/sbin/visudo" -c -f /opt/invalid-sudoers >"$HOME/invalid.log" 2>&1 || rc=$?
        test "$rc" = 1 && grep -qxF 'Guest exit record: 1' "$HOME/invalid.log" &&
            grep -qxF '/opt/invalid-sudoers:1:14: syntax error' "$HOME/invalid.log" ||
            { cat "$HOME/invalid.log"; exit 1; }
        echo FORK_POLICY_INVALID
        rc=0
        guest "$app/bin/sudo" -V >"$HOME/version.log" 2>&1 || rc=$?
        test "$rc" = 1 && grep -qxF 'Guest exit record: 1' "$HOME/version.log" &&
            grep -qxF "sudo: $app/bin/sudo must be owned by uid 0 and have the setuid bit set" "$HOME/version.log" ||
            { cat "$HOME/version.log"; exit 1; }
        echo FORK_SUDO_REFUSED
        check_service
        guest /opt/pam-tty >"$HOME/pty.log" 2>&1 || { cat "$HOME/pty.log"; exit 1; }
        grep -Fx 'PAM_PTY_ACCOUNTING active=1 close_code=0 retired=1' "$HOME/pty.log"
        grep -Fx 'PAM_PTY_SESSION_OK' "$HOME/pty.log"
        check_service
    fi
    cmp /usr/libexec/darling/usr/bin/sudo "$DPREFIX/usr/bin/sudo"
    /usr/bin/timeout -k 5 35 /usr/bin/darling shutdown </dev/null
    assert_stopped
    if [ "$phase" = prepare ]; then
        (set -C; umask 077; printf '%s\n' 'root ALL=(ALL' >"$DPREFIX/opt/invalid-sudoers")
        unset DSERVER_LOG_LEVEL
        echo FORK_PREPARE_STOPPED
    fi
done
echo FORK_RESTART_STOPPED
