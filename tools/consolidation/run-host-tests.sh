#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# This is a host-only gate; it does not certify guest integration.
set -euo pipefail
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cc_flags=(-O2 -g -std=gnu11 -Wall -Wextra -Werror)
case "${1:?pass the consolidation branch name}" in
  work/consolidation-integration)
    bash "$0" work/quickdraw-region-consolidation
    bash "$0" work/icns-consolidation
    bash "$0" work/dbus-message-consolidation
    bash "$0" work/quickdraw-raster-consolidation
    bash "$0" work/codesign-entitlements-consolidation
    bash "$0" work/corevideo-format-consolidation
    bash "$0" work/resource-fork-consolidation
    bash "$0" work/coremedia-time-consolidation
    # Real big-endian 32-bit ELF execution, not merely a macro override.
    powerpc-linux-gnu-gcc -std=gnu11 -O2 -Wall -Wextra -Werror -static \
      tests/src/consolidation_ppc_host.c -pthread -o "$tmp/ppc"
    qemu-ppc "$tmp/ppc"
    ;;
  work/quickdraw-region-consolidation)
    for backend in native portable; do
      flags=()
      if [[ "$backend" == portable ]]; then flags+=(-DQD_REGION_FORCE_PORTABLE); fi
      cc "${cc_flags[@]}" "${flags[@]}" tests/src/qd_region_math_host.c -ldl -pthread -o "$tmp/test"
      "$tmp/test"
    done
    ;;
  work/icns-consolidation)
    cc "${cc_flags[@]}" tests/src/icns_container_host.c -o "$tmp/test"
    "$tmp/test"
    cc "${cc_flags[@]}" src/buildtools/iconset2icns.c -o "$tmp/iconset2icns"
    ;;
  work/dbus-message-consolidation)
    pkg-config --exists dbus-1
    cc "${cc_flags[@]}" tests/src/dbus_loader.c src/libdarlingdbus/darling_dbus.c \
      -Isrc/libdarlingdbus/include $(pkg-config --cflags dbus-1) -ldl -pthread -o "$tmp/test"
    dbus-run-session -- sh -c 'DBUS_LOADER_TEST_HOST=1 DBUS_LOADER_TEST_BUS="$DBUS_SESSION_BUS_ADDRESS" "$1"' sh "$tmp/test"
    python3 src/libpipewire/tests/camera_portal_host.py . | tee "$tmp/camera.log"
    grep -Fx 'PASS: Camera portal client' "$tmp/camera.log"
    python3 src/libpipewire/tests/screencast_portal_host.py . | tee "$tmp/screencast.log"
    grep -Fx 'PASS: ScreenCast portal client' "$tmp/screencast.log"
    ;;
  work/quickdraw-raster-consolidation)
    for backend in native portable; do
      flags=()
      if [[ "$backend" == portable ]]; then flags+=(-DQD_RASTER_FORCE_PORTABLE); fi
      cc "${cc_flags[@]}" "${flags[@]}" tests/src/qd_raster_host.c -ldl -pthread -o "$tmp/test"
      "$tmp/test"
    done
    ;;
  work/codesign-entitlements-consolidation)
    for backend in portable native; do
      flags=()
      if [[ "$backend" == native ]]; then flags+=('-DDARLING_ENTITLEMENTS_TASN1_PATH="libtasn1.so.6"'); fi
      cc "${cc_flags[@]}" "${flags[@]}" tests/src/entitlements_der_host.c src/tools/entitlements/entitlements-der.c -ldl -pthread -o "$tmp/test"
      "$tmp/test"
    done
    ;;
  work/corevideo-format-consolidation)
    cc "${cc_flags[@]}" tests/src/cv_plane_layout_host.c -ldl -o "$tmp/test"
    "$tmp/test"
    ;;
  work/resource-fork-consolidation)
    c++ -std=c++11 -O2 -Wall -Wextra tests/src/resource_fork_host.cpp \
      src/buildtools/Rez/ResourceFiles/{ResourceFork,BinaryIO,ResType}.cc -o "$tmp/test"
    "$tmp/test"
    ;;
  work/coremedia-time-consolidation)
    for backend in native portable; do
      flags=()
      if [[ "$backend" == portable ]]; then flags+=(-DDARLING_CMTIME_FORCE_PORTABLE); fi
      cc "${cc_flags[@]}" "${flags[@]}" tests/src/cmtime_wide_host.c -o "$tmp/test"
      "$tmp/test"
    done
    ;;
  *) echo "Unknown consolidation branch: $1" >&2; exit 64 ;;
esac
