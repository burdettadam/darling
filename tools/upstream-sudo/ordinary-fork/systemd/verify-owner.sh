#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Run from the disposable VM's outer check after ordinary@owner has started.
set -eu
for stage in prepare check; do
    test "$(systemctl show -p Result --value "ordinary@$stage.service")" = success
    test "$(systemctl show -p ExecMainStatus --value "ordinary@$stage.service")" = 0
    test "$(systemctl show -p ExecMainCode --value "ordinary@$stage.service")" = 1
done

check_and_stop() {
    test -s /var/lib/ordinary-worker/isolated
    test "$(systemctl show -p ActiveState --value ordinary@owner.service)" = active
    test "$(systemctl show -p SubState --value ordinary@owner.service)" = running
    server=$(cat /var/lib/ordinary-worker/prefix/.init.pid)
    owner=$(systemctl show -p MainPID --value ordinary@owner.service)
    test "$owner" -gt 1
    systemctl stop ordinary@owner.service
    test "$(systemctl show -p Result --value ordinary@owner.service)" = success
    test "$(systemctl show -p ActiveState --value ordinary@owner.service)" = inactive
    test ! -d "/proc/$owner"
    test ! -d "/proc/$server"
}
previous_invocation=$(systemctl show -p InvocationID --value ordinary@owner.service)
test -n "$previous_invocation"
# A fresh pipe represents each request. The checker keeps the only writer.
request_start() {
    /trial/owner-job < /trial/request &
    watcher=$!
    exec 3> /trial/request
}

# A running unit cannot satisfy another request or be stopped by it.
request_start
rc=0
wait "$watcher" || rc=$?
exec 3>&-
test "$rc" = 3
test "$(systemctl show -p InvocationID --value ordinary@owner.service)" = "$previous_invocation"
check_and_stop
previous_owner=$owner
previous_server=$server

# Disconnect during startup. PID 1 must finish stopping the original job
# before this fixture attempts another start on the same prefix.
request_start
i=0
while test "$i" -lt 200; do
    i=$((i+1))
    interrupted=$(systemctl show -p MainPID --value ordinary@owner.service)
    if test "$interrupted" -gt 1; then
        child=$(cat /var/lib/ordinary-worker/prefix/.init.pid 2>/dev/null || :)
        if test -n "$child" && test "$child" != "$previous_server" && test -d "/proc/$child"; then break; fi
    fi
    sleep 0.1
done
test "$interrupted" -gt 1
test "$child" -gt 1
test "$child" != "$previous_server"
test -d "/proc/$child"
test "$(systemctl show -p ActiveState --value ordinary@owner.service)" = activating
cancelled=$(systemctl show -p InvocationID --value ordinary@owner.service)
test -n "$cancelled"
test "$cancelled" != "$previous_invocation"
exec 3>&-
rc=0
wait "$watcher" || rc=$?
test "$rc" = 2
test "$(systemctl show -p ActiveState --value ordinary@owner.service)" = inactive
test ! -d "/proc/$interrupted"
test ! -d "/proc/$child"

request_start
wait "$watcher"
exec 3>&-
current=$(systemctl show -p InvocationID --value ordinary@owner.service)
test -n "$current"
test "$current" != "$cancelled"
test "$current" != "$previous_invocation"
check_and_stop
test "$owner" != "$interrupted"
test "$owner" != "$previous_owner"
test "$server" != "$previous_server"
test "$server" != "$child"
