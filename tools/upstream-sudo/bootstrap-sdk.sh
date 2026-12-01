#!/bin/sh
# Public Darling headers, pinned to the source of the CI binary packages.
set -eu
SDK_WORK=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
BASELINE=bfd3cae463fd45a4cfd1b164d438e68b73e35ab6
DARLING_SRC=${DARLING_SRC:-"$SDK_WORK/darling-baseline"}
if [ ! -e "$DARLING_SRC/.git" ]; then
    mkdir -p "$DARLING_SRC"
    git -C "$DARLING_SRC" init
    git -C "$DARLING_SRC" remote add origin https://github.com/darlinghq/darling.git
    git -C "$DARLING_SRC" fetch --depth 1 origin "$BASELINE"
fi
cd "$DARLING_SRC"
git checkout --detach "$BASELINE"
git submodule update --init --depth 1 --jobs 4 -- \
    src/external/xnu \
    src/external/libc \
    src/external/libplatform \
    src/external/libpthread \
    src/external/Libinfo \
    src/external/dyld \
    src/external/openpam \
    src/external/bsm \
    src/external/libutil \
    src/external/libsystem \
    src/external/AvailabilityVersions \
    src/external/cctools \
    src/external/cctools-port \
    src/external/libmalloc \
    src/external/syslog \
    src/external/zlib \
    src/external/libressl-3.3.6
