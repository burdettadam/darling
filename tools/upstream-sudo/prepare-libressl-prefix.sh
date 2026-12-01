#!/bin/sh
# Select real, matching Darling LibreSSL libraries without changing runtime aliases.
set -eu
SDK_WORK=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
EXPERIMENT_DIR=${SUDO_DARLING_EXPERIMENT:-$(dirname -- "$SDK_WORK")}
DARLING_SRC=${DARLING_SRC:-"$SDK_WORK/darling-baseline"}
DARLING_ROOT=${DARLING_ROOT:-"$EXPERIMENT_DIR/install/usr/libexec/darling"}
LIBRESSL_PREFIX=${LIBRESSL_PREFIX:-"$SDK_WORK/libressl-3.3.6-prefix"}
test -f "$DARLING_SRC/src/external/libressl-3.3.6/include/openssl/ssl.h"
test -f "$DARLING_ROOT/usr/lib/libssl.48.dylib"
test -f "$DARLING_ROOT/usr/lib/libcrypto.46.dylib"
mkdir -p "$LIBRESSL_PREFIX/lib"
ln -sfn "$DARLING_SRC/src/external/libressl-3.3.6/include" "$LIBRESSL_PREFIX/include"
ln -sf "$DARLING_ROOT/usr/lib/libssl.48.dylib" "$LIBRESSL_PREFIX/lib/libssl.dylib"
ln -sf "$DARLING_ROOT/usr/lib/libcrypto.46.dylib" "$LIBRESSL_PREFIX/lib/libcrypto.dylib"
