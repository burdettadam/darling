#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Disposable VM, installed supervisor with deny-only policy. The ordinary
# worker is launched by PID 1 independently of any client or enrollment.
set -eu
. /trial/check-parent.sh
svc=darling-exec-supervisor.service
worker=/usr/libexec/darling-ordinary-worker
test "$(stat -c %u:%g:%a "$worker")" = 0:0:755
test "$(stat -c %u:%g:%a /opt/ordinary/darling)" = 0:0:755
test ! /usr/bin/darling -ef /opt/ordinary/darling
systemctl start systemd-user-sessions.service polkit.service
systemctl start "$svc"
supervisor=$(systemctl show -p MainPID --value "$svc")
test "$supervisor" -gt 1
systemctl start ordinary-start.service
# The protected CLI cannot be used as an ordinary foreground owner.
negative=ordinary-protected.service
if systemctl start "$negative"; then exit 1; fi
test "$(systemctl show -p ExecMainCode --value "$negative")" = 1
test "$(systemctl show -p ExecMainStatus --value "$negative")" = 6
test ! -e /var/lib/ordinary-protected/prefix
unit=ordinary@installed.service
systemctl start "$unit"
test "$(systemctl show -p ActiveState --value "$unit")" = active
test "$(systemctl show -p SubState --value "$unit")" = running
owner=$(systemctl show -p MainPID --value "$unit")
server=$(cat /var/lib/ordinary-worker/prefix/.init.pid)
cli=$(worker_cli "$owner" "$server" /opt/ordinary/darling "$worker")
grep -Eq '^PPid:[[:space:]]+1$' "/proc/$owner/status"
test "/proc/$server/exe" -ef /opt/ordinary/darlingserver
test "$(systemctl show -p MainPID --value "$svc")" = "$supervisor"
systemctl stop "$svc"
test "$(systemctl show -p ActiveState --value "$unit")" = inactive
for pid in "$owner" "$cli" "$server"; do test ! -d "/proc/$pid"; done
test ! -e /run/darling
