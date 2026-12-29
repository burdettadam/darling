#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Disposable VM only. Both units run as the same ordinary account.
set -eu
export HOME=/var/lib/ordinary-worker DARLING_NONROOT=1
export DPREFIX="$HOME/prefix"
cd "$HOME"
test "$(id -u):$(id -g)" = 1000:1000
grep -Eq '^NoNewPrivs:[[:space:]]+1$' /proc/self/status
for flag in CapEff CapBnd; do
    grep -Eq "^$flag:[[:space:]]+0+$" /proc/self/status
done

case "$1" in
    prepare)
        test ! -e "$DPREFIX" && test ! -L "$DPREFIX" || exit 1
        darling prefix create --prefix "$DPREFIX" --json >/dev/null
        mkdir -p prefix/System/Library/LaunchDaemons prefix/Library/LaunchDaemons prefix/private/etc prefix/usr/libexec/sudo
        # Reserve the file before systemd sets up the check unit's namespace.
        set -C
        : >prefix/private/etc/sudo.conf
        exit 0 ;;
    check) ;;
    *) exit 2 ;;
esac

test -d "$DPREFIX"
test ! -L "$DPREFIX"
test ! -e "$DPREFIX/.init.pid"
image=/usr/libexec/darling
for path in System/Library/LaunchDaemons Library/LaunchDaemons private/etc/sudo.conf usr/libexec/sudo; do
    test "$(stat -c %u:%g "$DPREFIX/$path")" = 0:0
    test "$DPREFIX/$path" -ef "$image/$path"
    grep -F " $DPREFIX/$path ro," /proc/self/mountinfo >/dev/null
done

guest() { /bin/sh /trial/run-contract.sh /usr/bin/darling "$@"; }
. /trial/expected-refusal.sh
trap 'timeout -k 5 35 darling shutdown || exit 1' EXIT
timeout -k 5 100 darling shell /usr/bin/true
identity=$(timeout -k 5 30 darling shell /usr/bin/id)
printf '%s\n' "$identity" | grep -F 'uid=1000(ordinary) gid=1000('
cmp "$image/usr/bin/sudo" "$DPREFIX/usr/bin/sudo"
test "$(stat -c '%u:%g:%a' "$DPREFIX/usr/bin/sudo")" = 1000:1000:755
test "$(readlink "$DPREFIX/usr/bin/sudoedit")" = sudo

jobs=/System/Library/LaunchDaemons
metadata=$(guest /usr/bin/stat -f '%u:%g:%p %N' "$jobs" "$jobs/org.darlinghq.shellspawn.plist" /etc/sudo.conf /usr/bin/sudo)
test "$metadata" = "0:0:40755 $jobs
0:0:100644 $jobs/org.darlinghq.shellspawn.plist
0:0:100644 /etc/sudo.conf
1000:1000:100755 /usr/bin/sudo"
expected_refusal --exact "$HOME/refusal" \
    'sudo: /usr/bin/sudo must be owned by uid 0 and have the setuid bit set' /usr/bin/sudo -V

# The early refusal does not exercise the policy parser or load the bundles.
cmp "$image/usr/sbin/visudo" "$DPREFIX/usr/sbin/visudo"
policy=/Volumes/SystemRoot/trial/system-policy.dist
parsed=$(guest /usr/sbin/visudo -c -f "$policy")
test "$parsed" = "$policy: parsed OK"
plugins=$(guest /Volumes/SystemRoot/trial/pam-tty system-bundles)
test "$plugins" = 'SYSTEM_PLUGIN_ABI policy io audit audit_json group_file system_group'
