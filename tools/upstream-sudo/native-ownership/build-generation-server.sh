#!/bin/bash
# The identity exists only after publication. Relink the production target
# from the same completed build, without reinstalling into the host prefix.
set -euo pipefail
[[ $# == 3 && $EUID != 0 ]]
base=$1 id=$2 digest=$3
[[ $base =~ ^/root/darling-native-cli\.[a-zA-Z0-9]{8}$ ]]
[[ $id =~ ^[0-9a-f]{32}$ && $digest =~ ^[0-9a-f]{64}$ && ! $digest =~ ^0+$ ]]
build=${SUDO_DARLING_EXPERIMENT:?}/darling-build
generation=$base/store/generation-$id
server=$build/src/external/darlingserver/darlingserver
[[ -f "$build/CMakeCache.txt" && -x "$server" && ! -L "$server" ]]
# Reuse the production CMake checks and template. Leave the original host
# install intact for the independent writable fixture tests.
env CFLAGS= CXXFLAGS= CPPFLAGS= LDFLAGS= OBJCFLAGS= OBJCXXFLAGS= \
    cmake -S "${DARLING_SRC:?}" -B "$build" -DDARLING_HELD_PATH_METADATA=ON -DDSERVER_EXEC_ROUTE_DIAGNOSTICS=ON \
        -DDARLING_LEGACY_GENERATION_ROOT="$generation" \
        -DDARLING_LEGACY_GENERATION_ID="$id" \
        -DDARLING_LEGACY_MANIFEST_SHA256="$digest"
cmake --build "$build" --target darlingserver --parallel "${JOBS:-2}"
[[ -f "$server" && ! -L "$server" && -x "$server" ]]
LC_ALL=C grep -aFq -- "$generation" "$server"
printf 'Built protected server for published CLI generation %s\n' "$id"
