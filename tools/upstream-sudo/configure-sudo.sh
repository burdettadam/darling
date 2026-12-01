#!/bin/sh
# Cross-compile unmodified sudo 1.9.17p2 against the bfd3cae Darling CI runtime.
set -eu
SDK_WORK=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
EXPERIMENT_DIR=${SUDO_DARLING_EXPERIMENT:-$(dirname -- "$SDK_WORK")}
SUDO_SRC=${SUDO_SRC:-"$EXPERIMENT_DIR/../sudo-upstream-recipe-source"}
BUILD_DIR=${BUILD_DIR:-"$EXPERIMENT_DIR/sudo-source-build"}
DARLING_ROOT=${DARLING_ROOT:-"$EXPERIMENT_DIR/install/usr/libexec/darling"}
DARLING_SRC=${DARLING_SRC:-"$SDK_WORK/darling-baseline"}
DARLING_SDK=${DARLING_SDK:-"$DARLING_SRC/Developer/Platforms/MacOSX.platform/Developer/SDKs/MacOSX.sdk"}
HOST_TOOLS=${HOST_TOOLS:-"$EXPERIMENT_DIR/host-tools/bin"}
CROSS_AR=${CROSS_AR:-"$HOST_TOOLS/llvm-ar"}
CROSS_RANLIB=${CROSS_RANLIB:-"$HOST_TOOLS/llvm-ranlib"}
CROSS_NM=${CROSS_NM:-"$HOST_TOOLS/llvm-nm"}
DARLING_LD=${DARLING_LD:-"$DARLING_ROOT/Library/Developer/DarlingCLT/usr/bin/ld"}
mkdir -p "$BUILD_DIR" "$SDK_WORK/bin"
ln -sf "$DARLING_LD" "$SDK_WORK/bin/ld"
cd "$BUILD_DIR"
exec env \
    CC="$SDK_WORK/darling-clang" \
    CPP="$SDK_WORK/darling-clang -E" \
    CC_FOR_BUILD=/usr/bin/cc \
    CPP_FOR_BUILD='/usr/bin/cc -E' \
    AR="$CROSS_AR" \
    RANLIB="$CROSS_RANLIB" \
    NM="$CROSS_NM" \
    PKG_CONFIG_LIBDIR="$DARLING_SDK/usr/lib/pkgconfig:$DARLING_SDK/usr/share/pkgconfig" \
    PKG_CONFIG_SYSROOT_DIR="$DARLING_SDK" \
    LDFLAGS="-Wl,-syslibroot,$DARLING_ROOT" \
    "$SUDO_SRC/configure" \
        --build="$(sh "$SUDO_SRC/scripts/config.guess")" \
        --host=x86_64-apple-darwin19 \
        --prefix=/opt/sudo-upstream \
        --sysconfdir=/opt/sudo-upstream/etc \
        --with-rundir=/opt/sudo-upstream/var/run \
        --with-vardir=/opt/sudo-upstream/var/db \
        --with-iologdir=/opt/sudo-upstream/var/log \
        --with-logpath=/opt/sudo-upstream/var/log/sudo.log \
        --with-relaydir=/opt/sudo-upstream/var/log/sudo_logsrvd \
        --enable-tmpfiles.d=no \
        --with-pam \
        "$@"
