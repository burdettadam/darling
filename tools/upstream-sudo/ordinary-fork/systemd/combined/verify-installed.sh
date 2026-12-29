#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Run in the outer disposable VM check after the installed timeout case.
set -eu
svc=darling-exec-supervisor.service
unit=ordinary@owner.service
pid=$(systemctl show -p MainPID --value "$svc")
test "$pid" -gt 1
systemctl start "$unit"
owner=$(systemctl show -p MainPID --value "$unit")
server=$(cat /var/lib/ordinary-worker/prefix/.init.pid)
test "$owner" -gt 1
test "$server" -gt 1
invocation=$(systemctl show -p InvocationID --value "$unit")
test -n "$invocation"
test "/proc/$owner/exe" -ef /opt/ordinary/darling
test "/proc/$server/exe" -ef /opt/ordinary/darlingserver
test ! /usr/bin/darling -ef /opt/ordinary/darling
test ! /usr/bin/darlingserver -ef /opt/ordinary/darlingserver
test "/proc/$pid/root/usr/libexec/darling/usr/libexec/darling/mldr" -ef /usr/libexec/darling/usr/libexec/darling/mldr
test "/proc/$server/root/usr/libexec/darling/usr/libexec/darling/mldr" -ef /opt/ordinary/mldr
test ! /usr/libexec/darling/usr/libexec/darling/mldr -ef /opt/ordinary/mldr

# The installed client must still report policy denial while an ordinary
# guest with the same invoking IDs is running in its own mount namespace.
same_session() {
    test "$(systemctl show -p MainPID --value "$svc")" = "$pid"
    test "$(systemctl show -p MainPID --value "$unit")" = "$owner"
    test "$(systemctl show -p InvocationID --value "$unit")" = "$invocation"
    test "$(cat /var/lib/ordinary-worker/prefix/.init.pid)" = "$server"
    test "$(systemctl show -p ActiveState --value "$unit")" = active
    test "/proc/$owner/exe" -ef /opt/ordinary/darling
    test "/proc/$server/exe" -ef /opt/ordinary/darlingserver
}
systemctl start ordinary-start.service
same_session
systemctl stop polkit.service
cat /challenge.policy > /usr/share/polkit-1/actions/org.darlinghq.fixture.policy
systemctl start polkit.service
systemctl start ordinary-challenge.service
same_session

# Only stop the supervisor. Require systemd to retire the dependent owner.
systemctl stop "$svc"
test ! -e /run/darling
test "$(systemctl show -p Result --value "$svc")" = success
test "$(systemctl show -p ActiveState --value "$unit")" = inactive
test "$(systemctl show -p Result --value "$unit")" = success
test ! -d "/proc/$owner"
test ! -d "/proc/$server"

systemctl start "$svc"
systemctl start "$unit"
next=$(systemctl show -p InvocationID --value "$unit")
test -n "$next"
test "$next" != "$invocation"
test "$(systemctl show -p MainPID --value "$svc")" != "$pid"
test "$(systemctl show -p ActiveState --value "$unit")" = active
test "$(cat /var/lib/ordinary-worker/prefix/.init.pid)" != "$server"
