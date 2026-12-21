#!/bin/bash
# Run after recursive checkout and the root LFS pull. Git supplies each
# initialized working tree once, including submodules of submodules.
set -euo pipefail
workers="${CI_SOURCE_WORKERS:-4}"
case "$workers" in 4|6) ;; *) exit 64 ;; esac
git submodule foreach --quiet --recursive 'printf "%s\0" "$PWD"' |
    xargs -0 -r -P "$workers" -n 1 bash -euc '
        cd -- "$1"
        # Inspect the selected commit, not history or the smudged worktree.
        # The OID-bearing output cannot be empty for a filename containing
        # only whitespace. A failed listing is fatal, never a skip.
        objects=$(git lfs ls-files --include="" --exclude="" HEAD)
        if [[ -z "$objects" ]]; then
            printf "No LFS objects in %s\n" "$PWD"
            exit 0
        fi
        printf "Pulling LFS objects in %s\n" "$PWD"
        git lfs install --local
        git lfs pull
    ' pull-lfs
