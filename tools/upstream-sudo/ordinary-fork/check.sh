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
startup_snapshot() {
    printf 'STARTUP_SNAPSHOT phase=%s uptime=%s\n' "$1" "$(cut -d' ' -f1 /proc/uptime)"
    awk '/^(MemTotal|MemAvailable|SwapTotal|SwapFree):/ {print}' /proc/meminfo
    awk '$1 == "oom_kill" {print}' /proc/vmstat
    count=0
    for proc in /proc/[0-9]*; do
        [ -r "$proc/stat" ] || continue
        read -r pid name state parent rest <"$proc/stat" || continue
        case "$name" in
            \(darling\)|\(darlingserver\)|\(mldr\)|\(launchd\)|\(shellspawn\))
                printf 'STARTUP_TASK pid=%s name=%s state=%s parent=%s wait=%s\n' \
                    "$pid" "$name" "$state" "$parent" "$(cat "$proc/wchan" 2>/dev/null || :)"
                count=$((count + 1))
                [ "$count" -lt 24 ] || break ;;
        esac
    done
}
(
    sleep 15
    startup_snapshot early > /trial/home/startup-early.log
    sleep 30
    startup_snapshot late > /trial/home/startup-late.log
) &
observer=$!
if guest /usr/bin/id >/trial/home/identity.log; then
    kill "$observer" 2>/dev/null || :
    wait "$observer" 2>/dev/null || :
else
    status=$?
    kill "$observer" 2>/dev/null || :
    wait "$observer" 2>/dev/null || :
    cat /trial/home/identity.log
    for snapshot in /trial/home/startup-early.log /trial/home/startup-late.log; do
        [ ! -f "$snapshot" ] || cat "$snapshot"
    done
    startup_snapshot after
    exit "$status"
fi
grep -F 'uid=1000(ubuntu) gid=1000(ubuntu)' /trial/home/identity.log
echo FORK_IDENTITY_COMPLETE
guest /bin/sh /Volumes/SystemRoot/trial/stress.sh
/usr/bin/timeout -k 5 35 /usr/bin/darling shutdown </dev/null
if [ -f /trial/prefix.sh ]; then . /trial/prefix.sh; fi
trap - EXIT
echo FORK_SHUTDOWN_COMPLETE
