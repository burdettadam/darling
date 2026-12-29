#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Disposable VM only. The policy observer occupies the supervisor unit
# with its original sandbox. No production supervisor or set-ID guest.
set -eu
svc=darling-exec-supervisor.service
unit=ordinary@owner.service
pid=$(systemctl show -p MainPID --value "$svc")
test "$pid" -gt 1
test "/proc/$pid/exe" -ef /trial/policy-owner
test "/proc/$pid/root/usr/bin/darling" -ef /opt/ordinary/darling
test "/proc/$pid/root/usr/bin/darlingserver" -ef /opt/ordinary/darlingserver
image=/usr/libexec/darling/usr/libexec/darling/vchroot
test "/proc/$pid/root$image" -ef "$image"
test "$(systemctl show -p ActiveState --value "$unit")" = inactive
systemctl start ordinary-policy.service
test "$(systemctl show -p Result --value ordinary-policy.service)" = success
test "$(systemctl show -p ExecMainStatus --value "$svc")" = 0
test "$(systemctl show -p Result --value "$svc")" = success
test "$(systemctl show -p ActiveState --value "$unit")" = active
owner=$(systemctl show -p MainPID --value "$unit")
test "$owner" -gt 1
server=$(cat /var/lib/ordinary-worker/prefix/.init.pid)
test "/proc/$owner/exe" -ef /opt/ordinary/darling
test "/proc/$server/exe" -ef /opt/ordinary/darlingserver
test "/proc/$owner/root$image" -ef "$image"
test -f /var/lib/ordinary-worker/refusal
test -f /var/lib/ordinary-worker/restart-refusal
/bin/sh /trial/verify-owner.sh
systemctl stop "$svc"
test ! -e /run/darling
