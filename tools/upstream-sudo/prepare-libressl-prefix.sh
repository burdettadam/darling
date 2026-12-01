#!/bin/sh
# Pair the existing LibreSSL 3.3.6 headers and libraries, without changing aliases.
set -eu
: "${DARLING_SRC:?Set the matching Darling source checkout}"
: "${DARLING_PREFIX:?Set the installed Darling prefix}"
: "${BUILD_DIR:?Set an out-of-source sudo build directory}"
headers="$DARLING_SRC/src/external/libressl-3.3.6/include"
libraries="$DARLING_PREFIX/libexec/darling/usr/lib"
test -f "$headers/openssl/ssl.h"
test -f "$libraries/libssl.48.dylib"
test -f "$libraries/libcrypto.46.dylib"
mkdir -p "$BUILD_DIR/libressl/lib"
ln -s "$headers" "$BUILD_DIR/libressl/include"
ln -s "$libraries/libssl.48.dylib" "$BUILD_DIR/libressl/lib/libssl.dylib"
ln -s "$libraries/libcrypto.46.dylib" "$BUILD_DIR/libressl/lib/libcrypto.dylib"
