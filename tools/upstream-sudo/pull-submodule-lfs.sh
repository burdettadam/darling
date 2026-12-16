#!/bin/bash
# Run after recursive checkout and the root LFS pull. Git supplies each
# initialized working tree once, including submodules of submodules.
set -euo pipefail
git submodule foreach --quiet --recursive 'printf "%s\0" "$PWD"' |
    xargs -0 -r -P 4 -n 1 bash -euc '
        cd -- "$1"
        printf "Pulling LFS objects in %s\n" "$PWD"
        git lfs install --local
        git lfs pull
    ' pull-lfs
