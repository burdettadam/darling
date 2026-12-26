#!/bin/bash
# One private mount namespace, one published lower and one ordinary prefix.
set -euo pipefail
[[ $# == 8 && $EUID == 0 ]]
base=$1 uid=$2 gid=$3 entries=$4 generation=$5 digest=$6 home=$7 contract=$8
[[ $base =~ ^/root/darling-native-cli\.[a-zA-Z0-9]{8}$ ]]
[[ $uid =~ ^[1-9][0-9]{0,8}$ && $uid == "$SUDO_UID" ]]
[[ $gid =~ ^[1-9][0-9]{0,8}$ && $gid == "$SUDO_GID" ]]
[[ $generation =~ ^[0-9a-f]{32}$ && $digest =~ ^[0-9a-f]{64}$ ]]
[[ $(readlink /proc/self/ns/mnt) != "$(readlink /proc/1/ns/mnt)" ]]
root=/usr/libexec/darling
launcher=/usr/bin/darling
source "$base/program/protected-mount.sh"
[[ $(realpath -e "$root") == "$root" ]]
awk '$5 == "/usr/libexec/darling" || index($5,"/usr/libexec/darling/") == 1 {exit 1}' /proc/self/mountinfo
stopped() { /usr/bin/python3 -IB "$base/program/runtime-stopped.py" "$root" "$launcher"; }
stopped
umask 077
work=$(mktemp -d /var/lib/darling-generation.XXXXXXXX)
active=0
ordinary() {
    setpriv --reuid="$uid" --regid="$gid" --init-groups -- /usr/bin/env -i \
        HOME="$home" PATH=/usr/bin:/bin DPREFIX="$work/state/prefix" "$@"
}
stop() {
    ordinary timeout -s KILL 35 "$launcher" shutdown </dev/null || return 1
    stopped || return 1
    active=0
}
cleanup() {
    local rc=$?
    trap - EXIT
    if (( active )); then stop || rc=1; fi
    if (( ! active )); then rm -rf --one-file-system -- "$work" || rc=1; fi
    exit "$rc"
}
trap cleanup EXIT
chmod 0711 "$work"
install -d -m 0700 -o "$uid" -g "$gid" "$work/state"
mount_projection
verify() {
    "$base/program/cli-startup" "$uid" "$gid" "$entries" "$base" "$generation" "$digest" </dev/null
}
verify
mount_protected_server
check_lower
ordinary "$launcher" prefix create --prefix "$work/state/prefix" --json
ordinary /bin/sh -ec 'set -C; echo indexed-overlayfs > "$DPREFIX/.darling-fsmode"'
for phase in initial restart; do
    check_lower
    active=1
    ordinary /bin/sh "$contract" "$launcher" /bin/sh -ec '
        test -r /usr/lib/dyld
        test -x /opt/sudo-upstream/bin/sudo
        test -x /opt/sudo-upstream/sbin/visudo
        test -r /opt/sudo-upstream/libexec/sudo/sudoers.so
        # Check the declarations independently of native projection modes.
        # With no path, Darwin stat reads the open file on standard input.
        check_metadata() {
            test ! -L "$1"
            test "$(/usr/bin/stat -f "$2" "$1")" = "$3"
            test "$(/usr/bin/stat -f "$2" <"$1")" = "$3"
        }
        check_installed() {
            identity=$(/usr/bin/stat -f "%d:%i" "$1")
            check_metadata "$1" "%u:%g:%p:%d:%i" "0:0:$2:$identity"
        }
        # Supporting files in the writable prefix also create parent directories.
        # Verify the merged directories independently of the installed files.
        for directory in /private/etc/pam.d /opt /opt/sudo-upstream \
                /opt/sudo-upstream/bin /opt/sudo-upstream/sbin /opt/sudo-upstream/etc \
                /opt/sudo-upstream/libexec /opt/sudo-upstream/libexec/sudo; do
            check_installed "$directory" 40755
        done
        check_installed /private/etc/pam.d/sudo 100644
        check_installed /opt/sudo-upstream/etc/sudo.conf 100644
        # The public copy excludes the restricted file and include directory.
        for private in /opt/sudo-upstream/etc/sudoers /opt/sudo-upstream/etc/sudoers.d; do
            test ! -e "$private" && test ! -L "$private" || exit 1
        done
        check_installed /opt/sudo-upstream/bin/sudo 104755
        for library in libsudo_util.0.dylib sudoers.so audit_json.so group_file.so \
                system_group.so sudo_intercept.so sudo_noexec.so; do
            check_installed "/opt/sudo-upstream/libexec/sudo/$library" 100555
        done
        for tool in bin/cvtsudoers bin/sudoreplay sbin/visudo sbin/sudo_logsrvd sbin/sudo_sendlog; do
            check_installed "/opt/sudo-upstream/$tool" 100555
            # Version only. Do not start services or contact a log server.
            if test "$3" = restart; then
                version=$("/opt/sudo-upstream/$tool" -V 2>&1)
                expected="${tool##*/} version 1.9.17p2"
                case "$tool" in
                    bin/cvtsudoers|sbin/visudo) expected="$expected
${tool##*/} grammar version 50" ;;
                esac
                test "$version" = "$expected"
            fi
        done
        check_link() {
            test "$(/bin/readlink "$1")" = "$2"
            test "$1" -ef "${1%/*}/$2"
        }
        check_link /opt/sudo-upstream/bin/sudoedit sudo
        check_link /opt/sudo-upstream/libexec/sudo/libsudo_util.dylib libsudo_util.0.dylib
        # Exercise the installed parser without reading or editing active policy.
        # A launcher or loader failure can also exit 1. Require the parser diagnostic.
        visudo=/opt/sudo-upstream/sbin/visudo
        valid=$(printf "%s\n" "Defaults env_reset" | "$visudo" -c -f - 2>&1)
        test "$valid" = "stdin: parsed OK"
        rc=0
        invalid=$(printf "%s\n" "Defaults =" | "$visudo" -c -f - 2>&1) || rc=$?
        test "$rc" = 1
        test "$invalid" = "stdin:1:10: syntax error
Defaults =
         ^"
        # An ordinary file in the disposable prefix must keep its own
        # identity through both names, including after the server restarts.
        (
            umask 077
            dir=/private/var/tmp/ordinary-ownership
            if test "$3" = initial; then
                mkdir "$dir"
                printf "%s\n" "Defaults env_reset" >"$dir/source"
                ln "$dir/source" "$dir/alias"
            fi
            test ! -L "$dir"
            cd "$dir"
            inode=$(/usr/bin/stat -f "%d:%i" source)
            for file in source alias; do
                check_metadata "$file" "%u:%g:%p:%l:%d:%i" "$1:$2:100600:2:$inode"
            done
            printf "%s\n" "Defaults env_reset" | /usr/bin/cmp - alias
            parsed=$("$visudo" -c -f "$dir/alias" 2>&1)
            test "$parsed" = "$dir/alias: parsed OK"
            # Check inclusion order and the backup exclusions on a disposable
            # policy. Create files out of order so enumeration alone is insufficient.
            if test "$3" = initial; then
                mkdir fragments
                printf "@includedir %s/fragments\n" "$dir" >sample
                printf "Defaults passwd_tries=3\n" >fragments/20-local
                printf "Defaults env_reset\n" >fragments/10-base
                printf "Defaults =\n" >fragments/ignored.conf
                printf "Defaults =\n" >fragments/backup~
            fi
            parsed=$("$visudo" -c -f "$dir/sample" 2>&1)
            test "$parsed" = "$dir/sample: parsed OK
$dir/fragments/10-base: parsed OK
$dir/fragments/20-local: parsed OK"
            # Conversion must not import the user-owned directory.
            convert=/opt/sudo-upstream/bin/cvtsudoers
            rejected=$(LC_ALL=C "$convert" -f json "$dir/sample" 2>&1)
            case "$rejected" in
                *"env_reset"*|*"passwd_tries"*) exit 1 ;;
                *"cvtsudoers: $dir/fragments is owned by uid $1, should be 0"*) ;;
                *) exit 1 ;;
            esac
            converted=$(printf "Defaults env_reset\nDefaults passwd_tries=3\n" | "$convert" -f json)
            compact=$(printf "%s" "$converted" | /usr/bin/tr -d "[:space:]")
            test "$compact" = "{\"Defaults\":[{\"Options\":[{\"env_reset\":true}]},{\"Options\":[{\"passwd_tries\":\"3\"}]}]}"
            # Synthetic input only. Replay two interleaved streams from the
            # disposable prefix without a tty or an active sudo policy.
            if test "$3" = initial; then
                mkdir session
                printf "%s\n" "1700000000:guest:guest::tty:1:1" "/" "/bin/echo" >session/log
                printf "%s\n" "1 0.001 3" "4 0.001 3" "1 0.001 3" >session/timing
                printf "abcdef" >session/stdout
                printf "123" >session/ttyout
            fi
            replay=/opt/sudo-upstream/bin/sudoreplay
            output=$(LC_ALL=C "$replay" -n "$dir/session" </dev/null 2>&1)
            filtered=$(LC_ALL=C "$replay" -n -f stdout "$dir/session" </dev/null 2>&1)
            check_replay() {
                # The header uses stdio and the payload uses write(2).
                # The CRLF can flush before or after the payload on a pipe.
                test "$1" = "$(printf "Replaying sudo session: /bin/echo\r\n%s" "$2")" ||
                    test "$1" = "$(printf "Replaying sudo session: /bin/echo%s\r\n" "$2")"
            }
            check_replay "$output" abc123def
            check_replay "$filtered" abcdef
        )
        test "$(/usr/bin/id -u)" = "$1"
        test "$(/usr/bin/id -g)" = "$2"
        /usr/bin/id
    ' sh "$uid" "$gid" "$phase"
    # Observe the live executable before handing shutdown to the launcher.
    live=()
    for exe in /proc/[0-9]*/exe; do
        if [[ $exe -ef $server ]]; then live+=("$exe"); fi
    done
    if (( ${#live[@]} != 1 )); then
        printf 'Expected one protected server, found %s\n' "${#live[@]}" >&2
        exit 1
    fi
    printf 'Verified live protected server %s for %s on generation %s\n' "${live[0]}" "$phase" "$generation"
    stop
    check_lower
    printf 'Guest %s stopped on generation %s with lower mount %s\n' "$phase" "$generation" "$mount_id"
done
verify
check_lower
release_protected_server
printf 'PASS: verified generation %s through protected guest startup, restart and shutdown\n' "$generation"
