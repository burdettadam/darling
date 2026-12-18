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
for name in ownership sudo-upstream; do
    test ! -e "$DPREFIX/opt/$name" && test ! -L "$DPREFIX/opt/$name" || exit 1
    cp -R "/trial/$name" "$DPREFIX/opt/"
done
test ! -u "$DPREFIX$app/bin/sudo"
for file in bin/sudo sbin/visudo libexec/sudo/libsudo_util.0.dylib etc/sudoers etc/sudo.conf; do
    cmp "/trial/sudo-upstream/$file" "$DPREFIX$app/$file"
done
cmp /trial/ownership "$DPREFIX/opt/ownership"
for phase in prepare verify; do
    log="$HOME/$phase.log"
    guest /opt/ownership "$phase" persistence /opt/persist-ordinary /unused 1000 1000 0 0 >"$log" 2>&1 ||
        { cat "$log"; exit 1; }
    grep -Ex "OWNERSHIP_PERSISTENCE_RESULT case=persistence phase=$phase checks=[1-9][0-9]* failures=0" "$log"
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
    fi
    cmp /usr/libexec/darling/usr/bin/sudo "$DPREFIX/usr/bin/sudo"
    /usr/bin/timeout -k 5 35 /usr/bin/darling shutdown </dev/null
    assert_stopped
    if [ "$phase" = prepare ]; then
        (set -C; umask 077; printf '%s\n' 'root ALL=(ALL' >"$DPREFIX/opt/invalid-sudoers")
        echo FORK_PREPARE_STOPPED
    fi
done
echo FORK_RESTART_STOPPED
