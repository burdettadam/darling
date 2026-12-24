#!/usr/bin/env bash
set -euo pipefail
recipe=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
decision() {
    printf 'cache_miss\t%s\npreprocessed_cache_hit\t%s\ndirect_cache_hit\t0\n' "$3" "$4" |
        bash "$recipe/ci-full-cache-publication.sh" "$1" "$2"
}
[[ $(decision cache-warm false 7 16556) == false ]]
[[ $(decision cache-warm false 1000 10000) == false ]]
[[ $(decision cache-warm false 1700 14000) == true ]]
[[ $(decision cache-warm true 7 16556) == true ]]
[[ $(decision cache-cold false 16237 326) == true ]]
if printf 'cache_miss 1\npreprocessed_cache_hit 2\ndirect_cache_hit 1\n' |
    bash "$recipe/ci-full-cache-publication.sh" cache-warm false; then exit 1; fi
if printf 'cache_miss 1\ncache_miss 2\npreprocessed_cache_hit 2\ndirect_cache_hit 0\n' |
    bash "$recipe/ci-full-cache-publication.sh" cache-warm false; then exit 1; fi
echo 'cache publication policy tests passed'
