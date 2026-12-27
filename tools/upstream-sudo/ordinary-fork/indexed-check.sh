#!/bin/sh
set -eu
test "$(id -u)" = 1000
test "$(awk '/^CapEff:/ {print $2}' /proc/self/status)" = 0000000000000000
test "$(awk '/^NoNewPrivs:/ {print $2}' /proc/self/status)" = 1
export DPREFIX=/trial/home/prefix DARLING_NONROOT=1 GUEST_TEST_TIMEOUT=95
guest() { /bin/sh /trial/run-contract.sh /usr/bin/darling "$@"; }
stop() { /usr/bin/timeout -k 5 40 /usr/bin/darling shutdown </dev/null; }
. /trial/expected-refusal.sh
check_command() (
    candidate="$DPREFIX$1"
    test -d "$candidate" && test ! -L "$candidate" || exit 1
    test -f "$candidate/sudo" && test ! -L "$candidate/sudo" || exit 1
    test "$(stat -c '%u:%g:%a' "$candidate/sudo")" = 1000:1000:755
    test "$(readlink "$candidate/sudoedit")" = sudo
    cmp /trial/system-command/sudo "$candidate/sudo"
    for name in sudo sudoedit; do
        expected_refusal --exact "$log" \
            "$name: $1/$name must be owned by uid 0 and have the setuid bit set" \
            "$1/$name" -V || exit 1
    done
)
check_utility_link() (
    dir="$1/libexec/sudo"
    test "$(readlink "$dir/libsudo_util.dylib")" = libsudo_util.0.dylib
    cmp /usr/libexec/darling/usr/libexec/sudo/libsudo_util.0.dylib "$dir/libsudo_util.dylib"
)
# This guest-created local file is outside the package BOM and active /etc.
retained_configuration() (
    target="$DPREFIX/opt/system-package"
    file="$target/etc/sudoers"
    for dir in "$target" "$target/etc"; do
        test -d "$dir" && test ! -L "$dir" || exit 1
    done
    test -f "$file" && test ! -L "$file" || exit 1
    test "$(stat -c '%u:%g:%a:%h' "$file")" = 1000:1000:440:1
    printf '# Retain local configuration.\n' | cmp - "$file"
    stat -c '%d:%i:%y:%z' "$file"
)
check_package() (
    action=$1
    target="$DPREFIX/opt/system-package"
    if [ "$action" = prepare ]; then
        guest /bin/sh -ec '
            mkdir /opt/system-package /opt/system-package/etc
            umask 337
            set -C
            echo "# Retain local configuration." >/opt/system-package/etc/sudoers
        '
        retained_configuration >"$HOME/retained-stat"
    fi
    guest /bin/sh /Volumes/SystemRoot/trial/package.sh "$action" system
    if [ "$action" = upgrade ]; then
        payload="$DPREFIX/opt/cli-install/org.darling.project.sudo-system-ordinary/package-2/Payload"
        test "$(head -c 4 "$payload")" = pbzx
        echo INDEXED_SYSTEM_PBZX_UPGRADE
    fi
    retained_configuration >"$HOME/current-stat"
    cmp "$HOME/retained-stat" "$HOME/current-stat"
    echo "INDEXED_RETAINED_CONFIG $action"
    cmp /usr/libexec/darling/usr/bin/sudo "$DPREFIX/usr/bin/sudo"
    if [ "$action" != remove ]; then
        for dir in . bin sbin libexec libexec/sudo; do
            test -d "$target/$dir" && test ! -L "$target/$dir" || exit 1
        done
        test ! -L "$target"
        for file in bin/cvtsudoers bin/sudoreplay sbin/visudo sbin/sudo_logsrvd sbin/sudo_sendlog \
            libexec/sudo/libsudo_util.0.dylib libexec/sudo/sudoers.so libexec/sudo/audit_json.so \
            libexec/sudo/group_file.so libexec/sudo/system_group.so; do
            test -f "$target/$file" && test ! -L "$target/$file" || exit 1
            case "$file" in
                *.so) mode=644 ;;
                *) mode=755 ;;
            esac
            test "$(stat -c '%u:%g:%a' "$target/$file")" = "1000:1000:$mode"
            cmp "/usr/libexec/darling/usr/$file" "$target/$file"
        done
        check_utility_link "$target"
        check_command /opt/system-package/bin
    fi
    echo "INDEXED_SYSTEM_PACKAGE $action"
)
trap 'stop || :' EXIT
phase=$1
case "$phase" in
    prepare)
        guest /usr/bin/id
        tool="$DPREFIX/usr/bin/cvtsudoers"
        test -f "$tool" && test ! -L "$tool" || exit 1
        test "$(stat -c '%u:%g:%a:%Y' "$tool")" = "1000:1000:755:$(stat -c %Y /usr/libexec/darling/usr/bin/cvtsudoers)"
        echo INDEXED_REFRESH_RETRIED
        guest /opt/ownership attached-stat
        ;;
    verify) guest /opt/ownership resumed-stat ;;
    *) exit 64 ;;
esac
check_phase() {
    for file in usr/bin/sudo usr/sbin/visudo usr/bin/cvtsudoers usr/bin/sudoreplay usr/sbin/sudo_logsrvd \
        usr/sbin/sudo_sendlog usr/libexec/sudo/libsudo_util.0.dylib usr/libexec/sudo/sudoers.so \
        usr/libexec/sudo/audit_json.so usr/libexec/sudo/group_file.so usr/libexec/sudo/system_group.so; do
        test -f "$DPREFIX/$file" && test ! -L "$DPREFIX/$file" || exit 1
        test ! -u "$DPREFIX/$file"
        test ! -g "$DPREFIX/$file"
        case "$file" in
            *.so) test "$(stat -c %a "$DPREFIX/$file")" = 644 ;;
        esac
        cmp "/usr/libexec/darling/$file" "$DPREFIX/$file"
    done
    check_utility_link /usr/libexec/darling/usr
    check_utility_link "$DPREFIX/usr"
    policy=/Volumes/SystemRoot/trial/system-policy.dist
    log="$HOME/system-tools.log"
    guest /usr/sbin/visudo -c -f "$policy" >"$log" 2>&1 &&
        grep -Fx "$policy: parsed OK" "$log" || { cat "$log"; exit 1; }
    # Version queries only. Never launch a service or contact a server.
    for tool in bin/cvtsudoers bin/sudoreplay sbin/sudo_logsrvd sbin/sudo_sendlog; do
        guest "/usr/$tool" -V >"$log" 2>&1 &&
            grep -Fx "${tool##*/} version 1.9.17p2" "$log" || { cat "$log"; exit 1; }
    done
    echo "INDEXED_SYSTEM_TOOLS $phase"
    cmp /trial/pam-tty "$DPREFIX/opt/pam-tty"
    guest /opt/pam-tty system-bundles >"$log" 2>&1 &&
        grep -Fx 'SYSTEM_PLUGIN_ABI policy io audit audit_json group_file system_group' "$log" ||
        { cat "$log"; exit 1; }
    echo "INDEXED_SYSTEM_BUNDLES $phase"
    # This checks ordinary exec return and retry, not managed cancellation.
    if [ "$phase" = verify ]; then
        cmp /trial/event-monitor "$DPREFIX/opt/event-monitor"
        cmp /trial/event-relay "$DPREFIX/opt/event-relay"
        # Require both PTY observations before reporting the monitor result.
        relay=$(guest /opt/event-relay) || { printf '%s\n' "$relay" >&2; exit 1; }
        test "$relay" = 'PASS sudo PTY relay restored the terminal across background and foreground resumes
PASS sudo PTY relay resized, exchanged input and output, and preserved the next line on cleanup'
        cmp /trial/event-nopty "$DPREFIX/opt/event-nopty"
        guest /opt/event-nopty
        cmp /trial/event-conversation "$DPREFIX/opt/event-conversation"
        guest /opt/event-conversation
        guest /opt/event-monitor
        # Upstream checks include ownership, modes, command digests and Runas groups.
        result=$(guest /bin/sh -ec '
            mkdir /opt/testsudoers-build
            cd /opt/testsudoers-build
            cp /Volumes/SystemRoot/trial/system-testsudoers ./testsudoers
            cmp /Volumes/SystemRoot/trial/system-testsudoers ./testsudoers
            /bin/bash /Volumes/SystemRoot/trial/regress/harness testsudoers
        ') || { printf '%s\n' "$result" >&2; exit 1; }
        test "$result" = 'testsudoers: 16 tests run, 0 errors, 100% success rate'
    fi
    # Exercise the system build and its relative alias without replacing the shim.
    if [ "$phase" = prepare ]; then
        test "$(readlink /trial/system-command/sudoedit)" = sudo
        test "$(stat -c %a /trial/system-command/sudo)" = 755
        guest /bin/sh -ec '
            mkdir /opt/system-command
            cd /Volumes/SystemRoot/trial/system-command
            /usr/bin/xar -cf /opt/system-command.xar sudo sudoedit
            cd /opt/system-command
            /usr/bin/xar -xf ../system-command.xar
        '
    fi
    check_command /opt/system-command
    echo "INDEXED_SYSTEM_XAR_REFUSAL $phase"
    check_package "$phase"
    if [ "$phase" = verify ]; then
        for action in upgrade restore remove reinstall reject; do check_package "$action"; done
    fi
    # Compare the same lower mode with and without a pre-existing mirror.
    # The strict ownership contract below still requires 0:0 on links.
    root=/opt/darling-ownership-contracts
    guest /usr/bin/stat -f "PARENT_VIEW $phase %u:%g:%p %N" "$root/links" "$root/control/links" \
        "$root/control/retry/nested" "$root/fresh/links" "$root/resume/links"
    for case in persistence copy-up copy-up-links fresh-links resumed-links; do
        case "$case" in
            persistence|copy-up) lower=/opt/darling-ownership-contracts/lower ;;
            copy-up-links) lower=/opt/darling-ownership-contracts/links ;;
            resumed-links) lower=/opt/darling-ownership-contracts/resume/links ;;
            fresh-links) lower=/opt/darling-ownership-contracts/fresh/links ;;
        esac
        guest /opt/ownership "$phase" "$case" /opt/persist "$lower" 1000 1000 0 0
    done
}
check_phase
stop
trap - EXIT
if [ "$phase" = prepare ]; then
    echo INDEXED_PREPARE_STOPPED
    exit 0
fi
/bin/sh /trial/copied-runtime.sh
echo INDEXED_RUNTIME_FINAL
echo INDEXED_PROBES_DONE
