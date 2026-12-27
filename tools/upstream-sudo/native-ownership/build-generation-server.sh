#!/bin/bash
# The identity exists only after publication. Relink the production target
# from the same completed build, without reinstalling into the host prefix.
set -euo pipefail
[[ $EUID != 0 ]]
enrollment=0
options=()
targets=(darlingserver)
if [[ $# == 4 && $4 == --require-supervisor ]]; then
    enrollment=1
    options+=(-DDARLING_LEGACY_SUPERVISOR_ENROLLMENT:BOOL=ON)
    # The independent listener links this EXCLUDE_FROM_ALL target separately.
    targets+=(dserver_external_supervisor)
else
    [[ $# == 3 ]]
fi
base=$1 id=$2 digest=$3
[[ $base =~ ^/root/darling-native-cli\.[a-zA-Z0-9]{8}$ ]]
[[ $id =~ ^[0-9a-f]{32}$ && $digest =~ ^[0-9a-f]{64}$ && ! $digest =~ ^0+$ ]]
build=${SUDO_DARLING_EXPERIMENT:?}/darling-build
generation=$base/store/generation-$id
server=$build/src/external/darlingserver/darlingserver
[[ -f "$build/CMakeCache.txt" && -x "$server" && ! -L "$server" ]]
# The installed libsystem_kernel is already part of the generation. Relinking
# darlingserver alone cannot add the guest side of the ownership RPC.
python3 -IB "$(dirname "$0")/../sudo_evidence/build_profile.py" "$build/CMakeCache.txt"
# Reuse the production CMake checks and template. Leave the original host
# install intact for the independent writable fixture tests.
env CFLAGS= CXXFLAGS= CPPFLAGS= LDFLAGS= OBJCFLAGS= OBJCXXFLAGS= \
    cmake -S "${DARLING_SRC:?}" -B "$build" \
        "${options[@]}" \
        -DDARLING_LEGACY_GENERATION_ROOT="$generation" \
        -DDARLING_LEGACY_GENERATION_ID="$id" \
        -DDARLING_LEGACY_MANIFEST_SHA256="$digest"
# Check the generated selection consumed by the server. Never downgrade a
# cached enrollment requirement to run the ordinary two-boot fixture.
header=${server%/*}/internal-include/darlingserver/protected-legacy.hpp
grep -Fxq "#define DARLING_LEGACY_SUPERVISOR_ENROLLMENT $enrollment" "$header"
cmake --build "$build" --target "${targets[@]}" --parallel "${JOBS:-2}"
[[ -f "$server" && ! -L "$server" && -x "$server" ]]
LC_ALL=C grep -aFq -- "$generation" "$server"
printf 'Built protected server for published CLI generation %s\n' "$id"
