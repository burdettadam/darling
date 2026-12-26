# Sourced by the ordinary fork runner after the first shutdown.
# Use only the disposable nonroot prefix. Never replace the installed provider.
. /trial/expected-refusal.sh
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
test ! -e "$DPREFIX$app" && test ! -L "$DPREFIX$app" || exit 1
for name in fcntl-ofd-locks file-identity mach-ipc-contract mach-portsets mach-ool-descriptors attributes guest-groups ownership account pam-tty event-pam command-probe ordinary-editor.sh; do
    test ! -e "$DPREFIX/opt/$name" && test ! -L "$DPREFIX/opt/$name" || exit 1
    cp -R "/trial/$name" "$DPREFIX/opt/"
done
check_probe() {
    probe_case=$1 probe_marker=$2 probe_binary=$3
    shift 3
    probe_log="$HOME/probe-$probe_case.log"
    cmp "/trial/$probe_binary" "$DPREFIX/opt/$probe_binary"
    if GUEST_TEST_TIMEOUT=30 guest "/opt/$probe_binary" "$@" >"$probe_log" 2>&1 &&
        grep -qxF "$probe_marker" "$probe_log" && ! grep -qF FAIL "$probe_log"; then
        echo "FORK_$probe_case"
    else
        echo "FAIL: guest probe $probe_case"
        cat "$probe_log"
        failed=1
    fi
}
entry_probe() (
    route=$1
    shift
    log="$HOME/entry-$route.log"
    status=0
    "$@" </dev/null >"$log" 2>&1 || status=$?
    # The program can report its state before a later launcher failure.
    if [ "$status" -ne 0 ]; then
        sed "s/^ENTRY_PROGRAM /ENTRY_$route /" "$log"
        exit "$status"
    fi
    sed -n "/^ENTRY_/ { s/^ENTRY_PROGRAM /ENTRY_$route /; p; }" "$log"
)
check_launcher_pty() (
    log="$HOME/launcher-pty.log"
    command=$(cat <<'EOF'
exec /usr/bin/darling shell /bin/sh -ec '
    test -t 0 && test -t 1 && test -t 2 || exit 1
    i=1
    while [ "$i" -le 4096 ]; do
        printf "LAUNCHER_PTY_ROW %s\n" "$i"
        i=$((i + 1))
    done
    printf "LAUNCHER_PTY_END\n"
    exit 37
'
EOF
    )
    status=0
    SHELL=/bin/sh /usr/bin/timeout -k 5 40 /usr/bin/script -q -e -c "$command" /dev/null \
        </dev/null >"$log" 2>&1 || status=$?
    if [ "$status" != 37 ] || ! awk '
        { sub(/\r+$/, "") }
        $1 == "LAUNCHER_PTY_ROW" {
            if (done || $0 != ("LAUNCHER_PTY_ROW " ++rows)) bad = 1
        }
        $0 == "LAUNCHER_PTY_END" {
            if (++done != 1 || rows != 4096) bad = 1
        }
        END { exit bad || rows != 4096 || done != 1 }
    ' "$log"; then
        printf 'FAIL: installed launcher PTY output or exit status (%s)\n' "$status"
        tail -n 12 "$log"
        exit 1
    fi
    echo FORK_LAUNCHER_PTY_OUTPUT
)
check_file_views() (
    log="$HOME/$1.log"
    guest /opt/ownership verify native-owner /unused "$2" 1000 1000 "$3" "$4" >"$log" 2>&1 &&
        grep -qxF 'OWNERSHIP_PERSISTENCE_RESULT case=native-owner phase=verify checks=13 failures=0' "$log" &&
        grep -qxF 'FORK_UNATTACHED_STAT_REFUSED' "$log" ||
        { cat "$log"; exit 1; }
)
check_installed_sudo() {
    test ! -L "$DPREFIX$app"
    for dir in bin sbin etc etc/pam.d libexec libexec/sudo; do
        test -d "$DPREFIX$app/$dir"
        test ! -L "$DPREFIX$app/$dir"
    done
    test "$(readlink "$DPREFIX$app/bin/sudoedit")" = sudo
    test "$(readlink "$DPREFIX$app/libexec/sudo/libsudo_util.dylib")" = libsudo_util.0.dylib
    for file in bin/sudo bin/cvtsudoers bin/sudoreplay sbin/visudo sbin/sudo_logsrvd sbin/sudo_sendlog \
            libexec/sudo/libsudo_util.0.dylib libexec/sudo/sudoers.so \
            libexec/sudo/audit_json.so libexec/sudo/group_file.so libexec/sudo/system_group.so \
            libexec/sudo/sudo_intercept.so libexec/sudo/sudo_noexec.so etc/sudoers etc/sudo.conf etc/pam.d/sudo; do
        path="$DPREFIX$app/$file"
        test -f "$path"
        test ! -L "$path"
        test ! -u "$path"
        test ! -g "$path"
        test "$(stat -c '%u:%g %a' "$path")" = "1000:1000 $(stat -c '%a' "/trial/sudo-upstream/$file")"
        cmp "/trial/sudo-upstream/$file" "$path"
    done
    echo "FORK_SUDO_PACKAGE_$1"
}
cmp /trial/ownership "$DPREFIX/opt/ownership"
cmp /trial/pam-tty "$DPREFIX/opt/pam-tty"
service="$DPREFIX/private/etc/pam.d/sudo"
check_service_path() {
    for dir in private private/etc private/etc/pam.d; do
        test ! -L "$DPREFIX/$dir"
        test -d "$DPREFIX/$dir"
    done
    test ! -L "$service"
}
check_service() {
    check_service_path
    test -f "$service"
    test "$(stat -c '%u:%g %a' "$service")" = '1000:1000 644'
    cmp /trial/sudo-upstream/etc/pam.d/sudo "$service"
}
check_account_file() (
    test ! -L "$1" && test -f "$1" || exit 1
    test "$(stat -c '%u:%g:%h' "$1")" = 1000:1000:1
)
# Public records in a stopped disposable prefix. No login or password data.
# Use a separate account so the single-membership directory cases stay exact.
prepare_policy_groups() (
    accounts="$DPREFIX/private/etc"
    stem=darling-sudo-wide
    for file in "$accounts/passwd" "$accounts/group"; do
        check_account_file "$file"
        awk -F: -v stem="$stem" 'index($1,stem)==1 || ($3>=60021 && $3<=60041) ||
            (NF==7 && $4>=60021 && $4<=60041) {exit 1}' "$file"
    done
    printf '%s:*:60021:60021:Group fixture:/Users/%s:/usr/bin/false\n' "$stem" "$stem" >>"$accounts/passwd"
    printf '%s:*:60021:%s\n' "$stem" "$stem" >>"$accounts/group"
    gid=60022
    while [ "$gid" -le 60041 ]; do
        printf '%s-%s:*:%s:%s\n' "$stem" "$gid" "$gid" "$stem" >>"$accounts/group"
        gid=$((gid + 1))
    done
)
# Only after shutdown. Preserve any existing configuration byte for byte.
install_packaged_service() {
    check_service_path
    if [ ! -e "$service" ]; then
        source_service="$DPREFIX$app/etc/pam.d/sudo"
        test ! -L "$source_service"
        test -f "$source_service"
        cmp /trial/sudo-upstream/etc/pam.d/sudo "$source_service"
        (set -C; umask 022; cat "$source_service" >"$service")
        action=installed
    else
        action=preserved
    fi
    check_service
    echo "FORK_PAM_SERVICE_$action"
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
check_service_path
if [ -e "$service" ]; then check_service; fi
for phase in prepare verify; do
    log="$HOME/$phase.log"
    guest /opt/ownership "$phase" persistence /opt/persist-ordinary /unused 1000 1000 0 0 >"$log" 2>&1 ||
        { cat "$log"; exit 1; }
    grep -Ex "OWNERSHIP_PERSISTENCE_RESULT case=persistence phase=$phase checks=[1-9][0-9]* failures=0" "$log"
    if [ "$phase" = verify ]; then
        check_file_views native-owner /Volumes/SystemRoot/trial/ownership 0 0 || exit 1
        grep -xF 'FORK_UNATTACHED_STAT_REFUSED' "$HOME/native-owner.log"
        echo FORK_NATIVE_OWNER
    fi
    package_check "$phase"
    check_installed_sudo "$phase"
    if [ "$phase" = verify ]; then
        # The isolated package belongs to the ordinary installer. Compare
        # views within the guest without equating overlay and host inodes.
        check_service
        check_file_views installed-command "$app/bin/sudo" 1000 1000 || exit 1
        echo FORK_INSTALLED_COMMAND_STAT
        check_file_views installed-service /private/etc/pam.d/sudo 1000 1000 || exit 1
        echo FORK_INSTALLED_SERVICE_STAT
        # The disabled group fixture and the packaged service are now present.
        cmp /trial/event-pam "$DPREFIX/opt/event-pam"
        guest /opt/event-pam
        check_launcher_pty
        cmp /trial/command-probe "$DPREFIX/opt/command-probe"
        cmp /trial/ordinary-editor.sh "$DPREFIX/opt/ordinary-editor.sh"
        guest /bin/sh /Volumes/SystemRoot/trial/commands.sh
        cmp /trial/sudo-upstream/etc/sudoers "$DPREFIX$app/etc/sudoers"
        cmp /trial/sudo-upstream/etc/sudo.conf "$DPREFIX$app/etc/sudo.conf"
        cmp /trial/sudo-upstream/libexec/sudo/sudoers.so "$DPREFIX$app/libexec/sudo/sudoers.so"
        check_service
        cmp /trial/account "$DPREFIX/opt/account"
        # The launcher maps /trial/account to /Volumes/SystemRoot/trial/account.
        # Compare the same inode and arguments through both launch routes.
        entry_probe DIRECT /usr/bin/timeout -k 5 30 /usr/bin/darling exec /trial/account --entry || exit $?
        entry_probe SHELL guest /Volumes/SystemRoot/trial/account --entry || exit $?
        guest /opt/account >"$HOME/directory.log" 2>&1 ||
            { cat "$HOME/directory.log"; exit 1; }
        grep -Fx 'FORK_DIRECTORY checks=21 failures=0' "$HOME/directory.log" ||
            { cat "$HOME/directory.log"; exit 1; }
        grep -Fx 'FORK_PAM_ACCOUNT checks=18 failures=0' "$HOME/directory.log" ||
            { cat "$HOME/directory.log"; exit 1; }
        guest /opt/pam-tty dependencies >"$HOME/dependencies.log" 2>&1 ||
            { cat "$HOME/dependencies.log"; exit 1; }
        grep -Fx FORK_POLICY_DEPENDENCIES "$HOME/dependencies.log"
        grep -Fx 'FORK_PLUGIN_EXPORTS audit_json group_file system_group' "$HOME/dependencies.log"
        guest "$app/sbin/visudo" -c -f "$app/etc/sudoers" >"$HOME/valid.log" 2>&1 ||
            { cat "$HOME/valid.log"; exit 1; }
        grep -Fx "$app/etc/sudoers: parsed OK" "$HOME/valid.log"
        echo FORK_POLICY_VALID
        expected_refusal "$HOME/invalid.log" \
            '/opt/invalid-sudoers:1:14: syntax error' \
            "$app/sbin/visudo" -c -f /opt/invalid-sudoers || exit 1
        echo FORK_POLICY_INVALID
        expected_refusal "$HOME/version.log" \
            "sudo: $app/bin/sudo must be owned by uid 0 and have the setuid bit set" \
            "$app/bin/sudo" -V || exit 1
        echo FORK_SUDO_REFUSED
        # Only query the version. Never start a service or connect to a log server.
        failed_tool=0
        for tool in bin/cvtsudoers bin/sudoreplay sbin/sudo_logsrvd sbin/sudo_sendlog; do
            name=${tool##*/}
            if guest "$app/$tool" -V >"$HOME/$name.log" 2>&1 &&
                grep -qxF "$name version 1.9.17p2" "$HOME/$name.log"; then
                echo "FORK_TOOL_$name"
            else
                echo "FAIL: $name version"
                cat "$HOME/$name.log"
                failed_tool=1
            fi
        done
        test "$failed_tool" = 0
        check_service
        guest /opt/pam-tty >"$HOME/pty.log" 2>&1 || { cat "$HOME/pty.log"; exit 1; }
        grep -Fx 'PAM_PTY_ACCOUNTING active=1 close_code=0 retired=1' "$HOME/pty.log"
        grep -Fx 'PAM_PTY_SESSION_OK' "$HOME/pty.log"
        check_service
        cmp /trial/guest-groups "$DPREFIX/opt/guest-groups"
        # Collect independent results even when an earlier contract fails.
        failed=0
        check_probe ATTRIBUTES_OK 'PASS: getattrlist basic metadata' attributes
        check_probe FILE_IDENTITY_OK 'FILE_IDENTITY_RESULT checks=98 failures=0' file-identity /opt
        check_probe OFD_LOCKS_OK 'PASS fcntl ofd locks' fcntl-ofd-locks
        # The Linux init drops all supplementary groups before starting Darling.
        /trial/native-credentials 1000 1000 none
        if guest /opt/guest-groups 1000 1000 1000 1000 /Volumes/SystemRoot/trial/native-credentials \
                1000 1000 none >"$HOME/groups.log" 2>&1 &&
            grep -qxE 'GROUP_CONTRACT_RESULT checks=[1-9][0-9]* failures=0' "$HOME/groups.log" &&
            grep -qxF 'PASS: native IDs ruid=1000 euid=1000 suid=1000 rgid=1000 egid=1000 sgid=1000' "$HOME/groups.log" &&
            grep -qxF 'PASS: native supplementary-group multiset is unchanged (expected=0 observed=0)' "$HOME/groups.log" &&
            ! grep -qF 'FAIL:' "$HOME/groups.log"; then
            echo FORK_GROUPS_NORMAL_OK
        else
            cat "$HOME/groups.log"
            failed=1
        fi
        check_probe IPC_payload-trailers-timeouts 'PASS: Mach IPC payload, trailers and timeouts' mach-ipc-contract payload
        check_probe IPC_cross-process 'PASS: Mach IPC cross-process payload and trailers' mach-ipc-contract fork
        check_probe IPC_port-sets PASS mach-portsets
        check_probe IPC_out-of-line 'PASS: mach out-of-line descriptors' mach-ool-descriptors
        test "$failed" = 0
        # Reinstall the saved v1 archive after v2. Keep both providers unchanged.
        for action in upgrade restore; do
            package_check "$action"
            check_installed_sudo "$action"
            check_service
            cmp /usr/libexec/darling/usr/bin/sudo "$DPREFIX/usr/bin/sudo"
        done
        package_check remove
        check_service
        test ! -L "$DPREFIX$app" && test ! -L "$DPREFIX$app/bin" || exit 1
        test "$(cat "$DPREFIX$app/bin/unrelated")" = preserve
        test ! -e "$DPREFIX$app/bin/sudo" && test ! -L "$DPREFIX$app/bin/sudo" || exit 1
        echo FORK_SUDO_PACKAGE_removed
    fi
    cmp /usr/libexec/darling/usr/bin/sudo "$DPREFIX/usr/bin/sudo"
    /usr/bin/timeout -k 5 35 /usr/bin/darling shutdown </dev/null
    assert_stopped
    if [ "$phase" = prepare ]; then
        (set -C; umask 077; printf '%s\n' 'root ALL=(ALL' >"$DPREFIX/opt/invalid-sudoers")
        install_packaged_service
        prepare_policy_groups
        echo FORK_PREPARE_STOPPED
    fi
done
echo FORK_RESTART_STOPPED

# Public directory records only, inside the stopped disposable VM prefix.
# Leave master.passwd and all authentication inputs alone. The account-only
# conversation rejects prompts and never authenticates or opens a session.
check_service
accounts="$DPREFIX/private/etc"
stem=darling-sudo-test-auth
for db in passwd group; do
    file="$accounts/$db"
    check_account_file "$file"
    awk -F: -v stem="$stem" 'index($1,stem)==1 || ($3>=60010 && $3<=60013) || $3==60020 || (NF==7 && $4==60020) {exit 1}' "$file"
done
mkdir "$DPREFIX/opt/darling-account-contracts"
account_image=/opt/darling-account-contracts/account-contract
cp /trial/account-contract "$DPREFIX$account_image"
cmp /trial/account-contract "$DPREFIX$account_image"
cat >>"$accounts/passwd" <<EOF
$stem:*:60010:60020:Disposable PAM fixture:/Users/$stem:/bin/sh
$stem-locked:*:60011:60020:Disposable PAM fixture:/Users/$stem-locked:/bin/sh
$stem-shell:*:60012:60020:Disposable PAM fixture:/Users/$stem-shell:/usr/bin/false
EOF
printf '%s:*:60020:%s,%s-locked,%s-shell\n' "$stem" "$stem" "$stem" "$stem" >>"$accounts/group"
failed=0
for contract in lookup groups opendirectory pam-same-user pam-denied-shell pam-unknown reentrant-concurrent reentrant-buffers; do
    log="$HOME/account-$contract.log"
    if GUEST_TEST_TIMEOUT=60 guest "$account_image" "$contract" sudo "$stem" 60010 60020 60013 1000 1000 >"$log" 2>&1 &&
        grep -qxE "ACCOUNT_CONTRACT_RESULT case=$contract checks=[1-9][0-9]* failures=0 authentication=unqualified session=unqualified" "$log" &&
        ! grep -q 'FAIL:' "$log"; then
        echo "FORK_ACCOUNT_$contract"
    else
        echo "FAIL: account contract $contract"
        cat "$log"
        failed=1
    fi
done
/usr/bin/timeout -k 5 35 /usr/bin/darling shutdown </dev/null
assert_stopped
check_service
cmp /usr/libexec/darling/usr/bin/sudo "$DPREFIX/usr/bin/sudo"
test "$failed" = 0
echo FORK_ACCOUNTS_STOPPED
