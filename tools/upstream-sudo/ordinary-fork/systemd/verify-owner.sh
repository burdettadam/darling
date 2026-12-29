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

check_and_stop
previous_owner=$owner
previous_server=$server
systemctl start ordinary@owner.service
check_and_stop
test "$owner" != "$previous_owner"
test "$server" != "$previous_server"
