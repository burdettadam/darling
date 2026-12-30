#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Disposable ordinary VM only. Start with an empty prepared prefix.
set -eu
. /trial/check-parent.sh
svc=darling-exec-supervisor.service
sock=darling-ordinary.socket
prefix=/var/lib/ordinary-worker/prefix
observer=$(systemctl show -p MainPID --value "$svc")
case "$#:$*" in
    0:) image=/trial/probe; stop=ordinary-probe.service ;;
    1:--service-stop) image=/usr/libexec/darling-exec-supervisor; stop=$svc ;;
    *) exit 64 ;;
esac
test "/proc/$observer/exe" -ef "$image"
test "$(stat -c %u:%g:%a /run/darling-ordinary.sock)" = 0:0:600
test "$(systemctl show -p NAccepted --value "$sock")" = 0
test ! -e "$prefix/.init.pid"

# Cancel only after the direct ordinary CLI and its server are both live.
systemctl start --no-block ordinary-probe.service
i=0
while test "$i" -lt 300; do
    i=$((i+1))
    if test -s "$prefix/.init.pid"; then
        server=$(cat "$prefix/.init.pid")
        owner=$(systemctl show -p MainPID --value 'darling-ordinary@*.service')
        if cli=$(worker_cli "$owner" "$server" /opt/ordinary/darling /usr/libexec/darling-ordinary-worker); then
            break
        fi
    fi
    sleep 0.1
done
test "$cli" -gt 1
test "/proc/$server/exe" -ef /opt/ordinary/darlingserver
test "$(systemctl show -p ActiveState --value 'darling-ordinary@*.service')" = activating
client=$(systemctl show -p MainPID --value ordinary-probe.service)
test "$client" -gt 1
systemctl stop "$stop"
retired() {
    i=0
    while test "$i" -lt 40; do
        i=$((i+1))
        if test "$(systemctl show -p NConnections --value "$sock")" = 0 &&
            test ! -d "/proc/$1"; then return 0; fi
        sleep 1
    done
    return 1
}
retired "$server"
for pid in "$client" "$owner" "$cli" "$server"; do test ! -d "/proc/$pid"; done
test "$(systemctl show -p NAccepted --value "$sock")" = 1
if test "$stop" = "$svc"; then
    test ! -d "/proc/$observer"
    test ! -e /run/darling
    test "$(systemctl show -p Result --value "$svc")" = success
    test "$(systemctl show -p Result --value ordinary-probe.service)" = exit-code
    test "$(systemctl show -p ExecMainStatus --value ordinary-probe.service)" = 2
    systemctl start "$svc"
    previous=$observer
    observer=$(systemctl show -p MainPID --value "$svc")
    test "$observer" -gt 1
    test "$observer" != "$previous"
    test "/proc/$observer/exe" -ef "$image"
fi
test "$(systemctl show -p MainPID --value "$svc")" = "$observer"

systemctl start ordinary-probe.service
test "$(systemctl show -p Result --value ordinary-probe.service)" = success
test "$(systemctl show -p NAccepted --value "$sock")" = 2
fresh=$(cat "$prefix/.init.pid")
test "$fresh" -gt 1
test "$fresh" != "$server"
retired "$fresh"
test "$(systemctl show -p MainPID --value "$svc")" = "$observer"
