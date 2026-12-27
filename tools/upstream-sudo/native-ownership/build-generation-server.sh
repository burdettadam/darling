#!/bin/bash
# The identity exists only after publication. Build the same production target
# in an independent graph; never reconfigure the sealed ordinary build.
set -euo pipefail
[[ $# == 3 && $EUID != 0 ]]
base=$1 id=$2 digest=$3
[[ $base =~ ^/root/darling-native-cli\.[a-zA-Z0-9]{8}$ ]]
[[ $id =~ ^[0-9a-f]{32}$ && $digest =~ ^[0-9a-f]{64}$ && ! $digest =~ ^0+$ ]]
work=${SUDO_DARLING_EXPERIMENT:?}
original="$work/darling-build"
build="$work/native-generation-build"
args="$work/results/native-cli-configure.args"
[[ -f "$args" && ! -L "$args" && -O "$args" && ! -e "$build" && ! -L "$build" ]]
mapfile -d '' -t configure_args <"$args"
(( ${#configure_args[@]} > 2 ))
generation=$base/store/generation-$id
server=$build/src/external/darlingserver/darlingserver
[[ -f "$original/CMakeCache.txt" && -x "$original/src/external/darlingserver/darlingserver" ]]
# Compare original evidence after the independent build, including the
# executable that was installed and tested before publication.
original_receipt=$(sha256sum "$original/CMakeCache.txt" "$original/src/external/darlingserver/darlingserver")
if [[ ${CI_FULL_SPEED_MODE:-baseline} =~ ^cache-(cold|warm)$ ]]; then
    source "${DARLING_SRC:?}/tools/upstream-sudo/ci-full-cache.sh"
    full_cache_environment
fi
# Reuse the production CMake checks and template. Leave the original host
# install intact for the independent writable fixture tests.
env CFLAGS= CXXFLAGS= CPPFLAGS= LDFLAGS= OBJCFLAGS= OBJCXXFLAGS= \
    cmake -S "${DARLING_SRC:?}" -B "$build" "${configure_args[@]}" -DDARLING_HELD_PATH_METADATA=ON \
        -DDARLING_LEGACY_GENERATION_ROOT="$generation" \
        -DDARLING_LEGACY_GENERATION_ID="$id" \
        -DDARLING_LEGACY_MANIFEST_SHA256="$digest"
cmake --build "$build" --target darlingserver --parallel "${JOBS:-2}"
[[ -f "$server" && ! -L "$server" && -x "$server" ]]
LC_ALL=C grep -aFq -- "$generation" "$server"
[[ $(sha256sum "$original/CMakeCache.txt" "$original/src/external/darlingserver/darlingserver") == "$original_receipt" ]]
printf 'Built protected server for published CLI generation %s\n' "$id"
