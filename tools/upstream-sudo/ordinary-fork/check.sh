#!/bin/sh
set -eu
test "$(id -u)" = 1000
test "$(awk '/^CapEff:/ {print $2}' /proc/self/status)" = 0000000000000000
test "$(awk '/^NoNewPrivs:/ {print $2}' /proc/self/status)" = 1
export DPREFIX=/trial/home/prefix DARLING_NONROOT=1
cleanup() {
    status=$?
    trap - EXIT
    /usr/bin/timeout -k 5 35 /usr/bin/darling shutdown </dev/null || :
    exit "$status"
}
trap cleanup EXIT
guest() {
    /bin/sh /trial/run-contract.sh /usr/bin/darling "$@"
}
guest /usr/bin/id >/trial/home/identity.log
grep -F 'uid=1000(ubuntu) gid=1000(ubuntu)' /trial/home/identity.log
echo FORK_IDENTITY_COMPLETE
guest /bin/sh /Volumes/SystemRoot/trial/stress.sh
/usr/bin/timeout -k 5 35 /usr/bin/darling shutdown </dev/null
if [ -f /trial/prefix.sh ]; then . /trial/prefix.sh; fi
trap - EXIT
echo FORK_SHUTDOWN_COMPLETE
