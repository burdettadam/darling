#!/bin/bash
# CMake compiler launcher. Leave arguments, diagnostics and exit status intact.
set -u
log=$1
target=$2
shift 2
[[ $target =~ ^[a-zA-Z0-9_.+-]+$ ]] || target=other
TIMEFORMAT="$target %3R %3U %3S"
exec 3>&2
{ time "$@" 2>&3 3>&-; } 2>>"$log"
