#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Disposable VM only. The policy observer occupies the supervisor unit
# with its original sandbox. No production supervisor or set-ID guest.
set -eu
svc=darling-exec-supervisor.service
unit=ordinary@owner.service
mode=${1-direct}
case "$mode" in
    direct) ;;
    worker) . /trial/check-parent.sh ;;
    *) exit 1 ;;
esac

check_observer() {
    pid=$(systemctl show -p MainPID --value "$svc")
    test "$pid" -gt 1
    test "/proc/$pid/exe" -ef /trial/policy-owner
    test "/proc/$pid/root/usr/bin/darling" -ef /opt/ordinary/darling
    test "/proc/$pid/root/usr/bin/darlingserver" -ef /opt/ordinary/darlingserver
    image=/usr/libexec/darling/usr/libexec/darling/vchroot
    test "/proc/$pid/root$image" -ef "$image"
    test "$(systemctl show -p ActiveState --value "$unit")" = inactive
}

start_guest() {
    systemctl start ordinary-policy.service
    test "$(systemctl show -p Result --value ordinary-policy.service)" = success
    test "$(systemctl show -p ExecMainStatus --value "$svc")" = 0
    test "$(systemctl show -p Result --value "$svc")" = success
    test "$(systemctl show -p ActiveState --value "$unit")" = active
    owner=$(systemctl show -p MainPID --value "$unit")
    test "$owner" -gt 1
    server=$(cat /var/lib/ordinary-worker/prefix/.init.pid)
    if test "$mode" = worker; then
        cli=$(worker_cli "$owner" "$server" /opt/ordinary/darling)
    else
        cli=$owner
    fi
    test "/proc/$cli/exe" -ef /opt/ordinary/darling
    test "/proc/$server/exe" -ef /opt/ordinary/darlingserver
    test "/proc/$owner/root$image" -ef "$image"
    test -f /var/lib/ordinary-worker/refusal
    test -f /var/lib/ordinary-worker/restart-refusal
}

check_observer
start_guest
/bin/sh /trial/verify-owner.sh

# Cancel the policy client itself while the ordinary server is still
# starting. The supervisor must retire the job before reporting cancellation.
systemctl restart "$svc"
check_observer
systemctl start --no-block ordinary-policy.service
i=0
while test "$i" -lt 200; do
    i=$((i+1))
    interrupted=$(systemctl show -p MainPID --value "$unit")
    if test "$interrupted" -gt 1; then
        child=$(cat /var/lib/ordinary-worker/prefix/.init.pid 2>/dev/null || :)
        if test -n "$child" && test -d "/proc/$child"; then
            if test "$mode" = worker; then
                interrupted_cli=$(worker_cli "$interrupted" "$child" /opt/ordinary/darling) && break
            elif grep -Eq "^PPid:[[:space:]]+$interrupted$" "/proc/$child/status"; then
                interrupted_cli=$interrupted
                break
            fi
        fi
    fi
    sleep 0.1
done
test "$interrupted" -gt 1
test "$child" -gt 1
test "$interrupted_cli" -gt 1
grep -Eq "^PPid:[[:space:]]+$interrupted_cli$" "/proc/$child/status"
test "$(systemctl show -p ActiveState --value "$unit")" = activating
cancelled=$(systemctl show -p InvocationID --value "$unit")
test -n "$cancelled"
client=$(systemctl show -p MainPID --value ordinary-policy.service)
test "$client" -gt 1
systemctl stop ordinary-policy.service
test ! -d "/proc/$client"
i=0
while test -d "/proc/$pid" && test "$i" -lt 500; do
    i=$((i+1))
    sleep 0.1
done
test ! -d "/proc/$pid"
test "$(systemctl show -p ExecMainCode --value "$svc")" = 1
test "$(systemctl show -p ExecMainStatus --value "$svc")" = 2
test "$(systemctl show -p ActiveState --value "$unit")" = inactive
test ! -d "/proc/$interrupted"
test ! -d "/proc/$interrupted_cli"
test ! -d "/proc/$child"

systemctl start "$svc"
check_observer
start_guest
test "$(systemctl show -p InvocationID --value "$unit")" != "$cancelled"
test "$owner" != "$interrupted"
test "$cli" != "$interrupted_cli"
test "$server" != "$child"
systemctl stop "$svc"
test ! -d "/proc/$owner"
test ! -d "/proc/$cli"
test ! -d "/proc/$server"
test ! -e /run/darling
