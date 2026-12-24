#!/usr/bin/env bash
# Read only ccache counters; emit one bounded publication decision.
set -euo pipefail
[[ $# == 2 && "$1" =~ ^cache-(cold|warm)$ && "$2" =~ ^(true|false)$ ]] || exit 64
awk -v mode="$1" -v migration="$2" '
$1 ~ /^(cache_miss|preprocessed_cache_hit|direct_cache_hit)$/ {
    if (NF != 2 || $2 !~ /^[0-9]+$/ || seen[$1]++) bad=1
    value[$1]=$2+0
}
END {
    if (bad || !seen["cache_miss"] || !seen["preprocessed_cache_hit"] ||
        !seen["direct_cache_hit"] || value["direct_cache_hit"] != 0) exit 64
    m=value["cache_miss"]; h=value["preprocessed_cache_hit"]
    if (m+h == 0 || (mode=="cache-cold" && (m == 0 || migration=="true"))) exit 64
    print (mode=="cache-cold" || migration=="true" || (m>=1000 && m*10>=m+h)) ? "true" : "false"
}'
