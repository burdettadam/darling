#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Disposable VM only. All three units run as the same ordinary account.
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
        mkdir -p prefix/private/etc/sudoers.d prefix/private/etc/pam.d prefix/usr/lib/pam
        mkdir -p prefix/private/var/db/sudo prefix/private/var/run/sudo
        mkdir -p prefix/usr/bin prefix/usr/sbin
        # Reserve mount points before systemd sets up the check unit's namespace.
        set -C
        : >prefix/usr/bin/sudo
        : >prefix/usr/sbin/visudo
        for name in sudo.conf sudoers sudoers.dist; do
            : >"prefix/private/etc/$name"
        done
        exit 0 ;;
    owner|isolated|isolated-worker|check) ;;
    *) exit 2 ;;
esac

test -d "$DPREFIX"
test ! -L "$DPREFIX"
image=/usr/libexec/darling
for path in System/Library/LaunchDaemons Library/LaunchDaemons private/etc/sudo.conf usr/libexec/sudo \
    private/etc/sudoers private/etc/sudoers.dist private/etc/sudoers.d private/etc/pam.d usr/lib/pam \
    private/var/db/sudo private/var/run/sudo usr/bin/sudo usr/sbin/visudo; do
    test "$(stat -c %u:%g "$DPREFIX/$path")" = 0:0
    test "$DPREFIX/$path" -ef "$image/$path"
    grep -F " $DPREFIX/$path ro," /proc/self/mountinfo >/dev/null
done

case "$1" in
    owner)
        test -f "$HOME/restart-refusal"
        test ! -d "/proc/$(cat "$DPREFIX/.init.pid")"
        exit 0 ;;
    isolated|isolated-worker)
        # systemd constructs a separate mount namespace for ExecStartPost.
        # Identical read-only files do not permit joining across it.
        test -S "$DPREFIX/var/run/shellspawn.sock"
        server=$(cat "$DPREFIX/.init.pid")
        test "$MAINPID" -gt 1
        grep -Eq '^PPid:[[:space:]]+1$' "/proc/$MAINPID/status"
        if test "$1" = isolated-worker; then
            . /trial/check-parent.sh
            worker_cli "$MAINPID" "$server" /usr/bin/darling >/dev/null
        else
            grep -Eq "^PPid:[[:space:]]+$MAINPID$" "/proc/$server/status"
        fi
        test "/proc/$MAINPID/ns/mnt" -ef "/proc/$server/ns/mnt"
        test ! /proc/self/ns/mnt -ef "/proc/$server/ns/mnt"
        rc=0
        DARLING_JOIN_ONLY=1 timeout -k 5 30 darling shell /usr/bin/true 2>"$HOME/isolated" || rc=$?
        test "$rc" = 1
        grep -F "The Darling container of $DPREFIX (process $server) was started in another mode" "$HOME/isolated" >/dev/null
        test "$(cat "$DPREFIX/.init.pid")" = "$server"
        test -d "/proc/$server"
        exit 0 ;;
esac

test ! -e "$DPREFIX/.init.pid"
guest() { /bin/sh /trial/run-contract.sh /usr/bin/darling "$@"; }
. /trial/expected-refusal.sh
stop() { timeout -k 5 35 darling shutdown; }
trap 'stop || exit 1' EXIT
darling --foreground &
owner=$!
remaining=90
while ! test -S "$DPREFIX/var/run/shellspawn.sock"; do
    kill -0 "$owner"
    test "$remaining" -gt 0
    remaining=$((remaining - 1))
    sleep 1
done
owned=$(cat "$DPREFIX/.init.pid")
grep -Eq "^PPid:[[:space:]]+$owner$" "/proc/$owned/status"
rc=0
timeout -k 2 5 darling --foreground || rc=$?
test "$rc" = 1
export DARLING_JOIN_ONLY=1

# Wait for the Darwin program to install its handler before cancelling.
# In non-PTY mode the CLI forwards the first interrupt as SIGTERM. Only
# the guest handler can produce 42. A disconnected client is not success.
ready=$(mktemp)
darling exec /usr/libexec/darling/bin/sh -c '
    trap "exit 42" TERM
    echo ready
    remaining=20
    while test "$remaining" -gt 0; do
        /bin/sleep 1
        remaining=$((remaining - 1))
    done
    exit 43
' </dev/null >"$ready" &
client=$!
remaining=30
# SIGINT is bit 1 of Linux SigCgt. shellspawn can start the guest before
# the launcher enters its forwarding loop, especially under emulation.
while ! grep -qx ready "$ready" ||
      ! grep -Eq '^SigCgt:.*[2367aAbBeEfF]$' "/proc/$client/status"; do
    kill -0 "$client"
    test "$remaining" -gt 0
    remaining=$((remaining - 1))
    sleep 1
done
kill -INT "$client"
rc=0
wait "$client" || rc=$?
rm -f "$ready"
test "$rc" = 42
test "$(timeout -k 5 30 darling exec /usr/libexec/darling/bin/echo resumed)" = resumed
test "$(cat "$DPREFIX/.init.pid")" = "$owned"

timeout -k 5 100 darling shell /usr/bin/true
identity=$(timeout -k 5 30 darling shell /usr/bin/id)
printf '%s\n' "$identity" | grep -F 'uid=1000(ordinary) gid=1000('

check_installation() {
    for path in usr/bin/sudo usr/sbin/visudo; do
        test "$image/$path" -ef "$DPREFIX/$path"
        cmp "$image/$path" "$DPREFIX/$path"
        test "$(stat -c '%u:%g:%a' "$DPREFIX/$path")" = 0:0:755
    done
    test "$(readlink "$DPREFIX/usr/bin/sudoedit")" = sudo
    jobs=/System/Library/LaunchDaemons
    metadata=$(guest /usr/bin/stat -f '%u:%g:%p %N' "$jobs" "$jobs/org.darlinghq.shellspawn.plist" \
        /etc/sudo.conf /etc/sudoers /etc/sudoers.dist /etc/sudoers.d /etc/pam.d/sudo \
        /var/db/sudo /var/db/sudo/lectured /var/run/sudo /usr/bin/sudo /usr/sbin/visudo)
    test "$metadata" = "0:0:40755 $jobs
0:0:100644 $jobs/org.darlinghq.shellspawn.plist
0:0:100644 /etc/sudo.conf
0:0:100440 /etc/sudoers
0:0:100440 /etc/sudoers.dist
0:0:40750 /etc/sudoers.d
0:0:100644 /etc/pam.d/sudo
0:0:40711 /var/db/sudo
0:0:40700 /var/db/sudo/lectured
0:0:40711 /var/run/sudo
0:0:100755 /usr/bin/sudo
0:0:100755 /usr/sbin/visudo"
    expected_refusal --exact "$HOME/$1" \
        'sudo: /usr/bin/sudo must be owned by uid 0 and have the setuid bit set' /usr/bin/sudo -V
}
check_installation refusal

# The early refusal does not exercise the policy parser or load the bundles.
policy=/Volumes/SystemRoot/trial/system-policy.dist
parsed=$(guest /usr/sbin/visudo -c -f "$policy")
test "$parsed" = "$policy: parsed OK"
plugins=$(guest /Volumes/SystemRoot/trial/pam-tty system-bundles)
test "$plugins" = 'SYSTEM_PLUGIN_ABI policy io audit audit_json group_file system_group'
guest /Volumes/SystemRoot/trial/pam-tty system-policy
guest /Volumes/SystemRoot/trial/account --systemd
guest /Volumes/SystemRoot/trial/pam-tty
expected_refusal --exact "$HOME/policy-refusal" \
    'visudo: unable to open /etc/sudoers: Permission denied' /usr/sbin/visudo -c -f /etc/sudoers

# A stale pid file is not proof of a running server. Require the original
# server to disappear and the same prefix to start a new server.
prefix_id=$(stat -c %d:%i "$DPREFIX")
server=$(cat "$DPREFIX/.init.pid")
test "$server" = "$owned"
test "$server" -gt 1
test -d "/proc/$server"
stop
rc=0
wait "$owner" || rc=$?
test "$rc" = 137
test ! -d "/proc/$server"
rc=0
timeout -k 5 30 darling shell /usr/bin/true || rc=$?
test "$rc" = 1
test "$(cat "$DPREFIX/.init.pid")" = "$server"
unset DARLING_JOIN_ONLY
timeout -k 5 100 darling shell /usr/bin/true
test "$(stat -c %d:%i "$DPREFIX")" = "$prefix_id"
restarted=$(cat "$DPREFIX/.init.pid")
test "$restarted" -gt 1
test "$restarted" != "$server"
test -d "/proc/$restarted"
test "$(timeout -k 5 30 darling shell /usr/bin/id)" = "$identity"
check_installation restart-refusal
