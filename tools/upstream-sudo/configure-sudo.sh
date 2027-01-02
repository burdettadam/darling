#!/bin/sh
# Cross-compile upstream sudo using public source headers and installed libraries.
set -eu
recipe=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
: "${DARLING_SRC:?Set the matching Darling source checkout}"
: "${DARLING_PREFIX:?Set the installed Darling prefix}"
: "${SUDO_SRC:?Set the unchanged upstream sudo checkout}"
: "${BUILD_DIR:?Set an out-of-source sudo build directory}"
case "${SUDO_LAYOUT:-isolated}" in
    isolated)
        set -- --prefix=/opt/sudo-upstream --sysconfdir=/opt/sudo-upstream/etc \
            --with-rundir=/opt/sudo-upstream/var/run \
            --with-vardir=/opt/sudo-upstream/var/db \
            --with-iologdir=/opt/sudo-upstream/var/log \
            --with-logpath=/opt/sudo-upstream/var/log/sudo.log \
            --with-relaydir=/opt/sudo-upstream/var/log/sudo_logsrvd
        ;;
    system)
        set -- --prefix=/usr --sysconfdir=/etc --mandir=/usr/share/man \
            --with-rundir=/var/run/sudo --with-vardir=/var/db/sudo \
            --with-iologdir=/var/log/sudo-io --with-logpath=/var/log/sudo.log \
            --with-relaydir=/var/log/sudo_logsrvd
        ;;
    *) echo 'SUDO_LAYOUT must be isolated or system.' >&2; exit 2 ;;
esac
sdk="$DARLING_SRC/Developer/Platforms/MacOSX.platform/Developer/SDKs/MacOSX.sdk"
sdk_link_flag=$(python3 "$recipe/sdk-link-flags.py")
cd "$BUILD_DIR"
# Standalone configure probes need the same library search as build-and-stage.
unset LIBRARY_PATH
exec env \
    CONFIG_SITE=/dev/null \
    CFLAGS= CPPFLAGS= CXXFLAGS= PKG_CONFIG_PATH= \
    CC="$recipe/darling-clang" \
    CPP="$recipe/darling-clang -E" \
    CC_FOR_BUILD="${CC_FOR_BUILD:-cc}" \
    CPP_FOR_BUILD="${CPP_FOR_BUILD:-cc -E}" \
    AR="${CROSS_AR:-llvm-ar}" \
    RANLIB="${CROSS_RANLIB:-llvm-ranlib}" \
    NM="${CROSS_NM:-llvm-nm}" \
    PKG_CONFIG_LIBDIR="$sdk/usr/lib/pkgconfig:$sdk/usr/share/pkgconfig" \
    PKG_CONFIG_SYSROOT_DIR="$sdk" \
    LDFLAGS="-Wl,-syslibroot,$DARLING_PREFIX/libexec/darling $sdk_link_flag" \
    "$SUDO_SRC/configure" \
        --build="$(sh "$SUDO_SRC/scripts/config.guess")" \
        --host=x86_64-apple-darwin19 \
        "$@" \
        --enable-tmpfiles.d=no \
        --cache-file=/dev/null \
        --with-pam \
        --enable-openssl="$BUILD_DIR/libressl"
