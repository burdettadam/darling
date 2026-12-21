#!/bin/sh
set -eu
test "$(/usr/bin/id -u)" = 1000
round=0
completed=0
while [ "$round" -lt 4 ]; do
    pids=''
    count=0
    while [ "$count" -lt 8 ]; do
        /usr/bin/true &
        pids="$pids $!"
        count=$((count + 1))
    done
    for pid in $pids; do
        wait "$pid"
        completed=$((completed + 1))
        echo "FORK_WAIT $completed $pid"
    done
    round=$((round + 1))
done
test "$completed" = 32
echo FORK_OVERLAP_COMPLETE
