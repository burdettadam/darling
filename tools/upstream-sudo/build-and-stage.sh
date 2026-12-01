#!/bin/sh
# Build unchanged sudo and stage/sign it; never run target Mach-O programs here.
set -eu
SDK_WORK=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export SUDO_DARLING_EXPERIMENT=${SUDO_DARLING_EXPERIMENT:-$(dirname -- "$SDK_WORK")}
export SUDO_SRC=${SUDO_SRC:-"$SUDO_DARLING_EXPERIMENT/../sudo-upstream-recipe-source"}
export BUILD_DIR=${BUILD_DIR:-"$SUDO_DARLING_EXPERIMENT/sudo-source-build/coherent-tls"}
export DARLING_SRC=${DARLING_SRC:-"$SDK_WORK/darling-baseline"}
export DARLING_ROOT=${DARLING_ROOT:-"$SUDO_DARLING_EXPERIMENT/install/usr/libexec/darling"}
export LIBRESSL_PREFIX=${LIBRESSL_PREFIX:-"$SDK_WORK/libressl-3.3.6-prefix"}
export STAGE_DIR=${STAGE_DIR:-"$BUILD_DIR/stage"}
SIGNER=${SIGNER:-"$SUDO_DARLING_EXPERIMENT/tools/adhoc-sign"}
JOBS=${JOBS:-4}
test "$(git -C "$SUDO_SRC" rev-parse HEAD)" = d1b48c651cec19fe37d1f0d3299d2283fb0f88e4
test "$(git -C "$DARLING_SRC" rev-parse HEAD)" = bfd3cae463fd45a4cfd1b164d438e68b73e35ab6
test -x "$SIGNER"
mkdir -p "$BUILD_DIR"
"$SDK_WORK/prepare-libressl-prefix.sh"
"$SDK_WORK/configure-sudo.sh" --enable-openssl="$LIBRESSL_PREFIX" "$@" >"$BUILD_DIR/configure-output.log" 2>&1
make -C "$BUILD_DIR" -j"$JOBS" >"$BUILD_DIR/build-output.log" 2>&1
make -C "$BUILD_DIR" install INSTALL_OWNER= DESTDIR="$STAGE_DIR" >"$BUILD_DIR/install-output.log" 2>&1
python3 "$SDK_WORK/sign-stage.py" "$SIGNER" "$STAGE_DIR" >"$BUILD_DIR/signing-manifest.json"
