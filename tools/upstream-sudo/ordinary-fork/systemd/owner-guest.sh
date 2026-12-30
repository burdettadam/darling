#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Run inside the guest before the foreground owner reports readiness.
set -eu
test -z "${NOTIFY_SOCKET+x}"
test "$(/usr/bin/id -u):$(/usr/bin/id -g)" = 1000:1000
# Require the same real/effective IDs and installed group list across
# account lookup and cancelled PAM authentication before reporting ready.
/Volumes/SystemRoot/trial/account --systemd >/dev/null
policy=/Volumes/SystemRoot/trial/system-policy.dist
parsed=$(/usr/sbin/visudo -c -f "$policy")
test "$parsed" = "$policy: parsed OK"
rc=0
message=$(/usr/bin/sudo -V 2>&1) || rc=$?
test "$rc" = 1
test "$message" = 'sudo: /usr/bin/sudo must be owned by uid 0 and have the setuid bit set'
# The direct user rule is a control. Only local lookup should add the
# primary group. Keep every input rule negative and off the filesystem.
rules='ordinary ALL = !/usr/bin/id
%#1000 ALL = !/usr/bin/true
%#0 ALL = !/usr/bin/false'
filter_rules() {
    printf '%s\n' "$rules" | /usr/bin/cvtsudoers -f sudoers -m user=ordinary "$@"
}
literal=$(filter_rules)
local_rules=$(filter_rules -M)
for result in "$literal" "$local_rules"; do
    case "$result" in *'!/usr/bin/id'*) ;; *) exit 1 ;; esac
    case "$result" in *'/usr/bin/false'*) exit 1 ;; esac
done
case "$literal" in *'/usr/bin/true'*) exit 1 ;; esac
case "$local_rules" in *'!/usr/bin/true'*) ;; *) exit 1 ;; esac
