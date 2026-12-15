#!/bin/sh
# Exercise sudo's relay and the XNU job-control fixture on private PTYs.
set -eu
: "${SUDO_SRC:?Set the unmodified sudo source path}"
: "${SUDO_HOST_BUILD:?Set the configured native sudo build path}"
if [ "$(uname -s):$(uname -m)" != Linux:x86_64 ] || [ "$(id -u)" = 0 ]; then
    echo "Run as an ordinary user on Linux x86_64" >&2
    exit 2
fi
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
xnu=$(CDPATH= cd -- "${XNU_SRC:-$here/../../src/external/xnu}" && pwd)
em="$xnu/darling/src/libsystem_kernel/emulation"
work=$(mktemp -d "${TMPDIR:-/tmp}/darling-relay.XXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM
mkdir -p "$work/include/darling" "$work/darwin/sys"
ln -s "$em/include" "$work/include/darling/emulation"
ln -s "$xnu/bsd/sys/errno.h" "$work/darwin/sys/errno.h"
cc=${CC:-cc}
set -- -O1 -g -Wall -Wextra -Werror -Wno-unused-parameter -Wno-attributes -Ulinux
if [ "${RELAY_SANITIZE:-0}" = 1 ]; then
    set -- "$@" -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -fno-pie
fi
"$cc" "$@" -I"$work/include" -isystem "$work/darwin" -D__DARWIN_UNIX03=1 \
    -D__DARWIN_C_LEVEL=200809L -Wno-override-init -Wno-sign-compare \
    -c "$em/src/conversion/errno.c" -o "$work/errno.o"
if [ "${RELAY_SANITIZE:-0}" = 1 ]; then
    set -- "$@" -no-pie
fi
set -- "$@" -I"$work/include" "$work/errno.o" "$em/src/linux_premigration/misc/ioctl.c" \
    "$em/src/xnu_syscall/bsd/impl/unistd/read.c" "$here/event-relay-io.c" \
    "$em/src/xnu_syscall/bsd/impl/unistd/write.c" "$em/src/xnu_syscall/bsd/helper/network/nosigpipe.c" \
    -Wl,--wrap=read,--wrap=__read_chk
"$cc" "$@" -D_GNU_SOURCE "$xnu/darling/tests/tty-background-signals.c" -o "$work/tty"
timeout -s KILL 15 "$work/tty"
# sudo's signal table relies on zero initialization of trailing members.
"$cc" "$@" -Wno-missing-field-initializers -DDARLING_TEST_RELAY_IO=1 -Wl,--wrap=write \
    -ffunction-sections -fdata-sections -Wl,--gc-sections \
    -I"$SUDO_SRC/include" -I"$SUDO_HOST_BUILD" -I"$SUDO_HOST_BUILD/src" \
    -I"$SUDO_SRC/src" -I"$SUDO_SRC/lib/util" "$here/event-relay.c" \
    "$SUDO_HOST_BUILD/lib/util/.libs/libsudo_util.a" -lutil -ldl -lcrypto -o "$work/relay"
timeout -s KILL 7 "$work/relay"
