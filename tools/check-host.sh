#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Fast Linux development checks. No install, guest, network or cached test results.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd -P)
server=$root/src/external/darlingserver
build=${DARLING_HOST_BUILD_DIR:-"$root/build/host-checks"}
jobs=${CMAKE_BUILD_PARALLEL_LEVEL:-4}
usage() {
    echo "Usage: $0 [all|mldr] [--rust BURDETTIE_CHECKOUT]"
    echo "       $0 server|server-full|check-GROUP"
}
mode=all
case ${1:-} in
    -h|--help) usage; exit 0 ;;
    all|mldr|server|server-full|check-*) mode=$1; shift ;;
    ""|--rust) ;;
    *) usage >&2; exit 2 ;;
esac
reader=(-DDARLING_MLDR_RUST_MACHO=OFF)
if [[ $mode == all || $mode == mldr ]] && [[ ${1:-} == --rust && -n ${2:-} ]]; then
    checkout=$(cd -- "$2" && pwd -P)
    reader=(-DDARLING_MLDR_RUST_MACHO=ON "-DBURDETTIE_MACHO_DIR:PATH=$checkout")
    shift 2
fi
if (( $# )) || ! [[ $jobs =~ ^[1-9][0-9]*$ ]]; then
    usage >&2
    exit 2
fi
if [[ ! -f $server/tests/exec/CMakeLists.txt ]]; then
    echo 'Run git submodule update --init src/external/darlingserver first.' >&2
    exit 1
fi

check_loader() {
    local dir=$build/mldr
    cmake -G Ninja -S "$root/tests/mldr/host" -B "$dir" "${reader[@]}"
    cmake --build "$dir" --parallel "$jobs"
    (cd "$dir" && ctest --output-on-failure --no-tests=error -j "$jobs")
}

check_server() {
    local dir=$build/server
    cmake -G Ninja -S "$server/tests/exec" -B "$dir" -DCMAKE_BUILD_TYPE=
    case $mode in
        server-full)
            cmake --build "$dir" --parallel "$jobs"
            (cd "$dir" && ctest --output-on-failure --no-tests=error -j "$jobs")
            ;;
        check-*) cmake --build "$dir" --parallel "$jobs" --target "$mode" ;;
        *)
            # Reuse the server's component definitions and CTest labels.
            cmake --build "$dir" --parallel "$jobs" --target \
                check-admission check-phases check-descriptors check-capture \
                check-observers check-credentials
            ;;
    esac
}

if [[ $mode == all || $mode == mldr ]]; then
    check_loader
fi
if [[ $mode != mldr ]]; then
    check_server
fi
