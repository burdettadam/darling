#!/bin/bash
# CMake compiler launcher. Leave arguments, diagnostics and exit status intact.
set -u
log=$1
target=$2
shift 2
[[ $target =~ ^[a-zA-Z0-9_.+-]+$ ]] || target=other
TIMEFORMAT='%3R %3U %3S'
# Keep compiler output on its original descriptors. Collect the shell's
# timing separately so parallel workers append one complete line each.
exec 3>&1 4>&2
timing=$( { time "$@" 1>&3 2>&4 3>&- 4>&-; } 2>&1 )
status=$?
printf '%s %s\n' "$target" "$timing" >>"$log"
exit "$status"
