#!/usr/bin/env bash
# Exercise installed Mach-O framework paths, not the host-only algorithm tests.
set -euo pipefail
build=${1:?build directory required}
root=/usr/libexec/darling
sdk="$PWD/Developer/Platforms/MacOSX.platform/Developer/SDKs/MacOSX.sdk"
work="${RUNNER_TEMP:?}/consolidation-guest-tests"
mkdir -p "$work"
ld=$(find "$build/src/external/cctools-port/cctools/ld64/src" -maxdepth 1 -name '*-apple-darwin*-ld' -print -quit)
test -x "$ld"
mkdir -p "$work/linker"
ln -sf "$ld" "$work/linker/ld"
test -x "$build/src/buildtools/adhoc-sign"
test -f "$root/usr/lib/native/libdbus.dylib"
test -f "$root/usr/lib/native/libqd_pixman.dylib"
compile() {
    local arch=$1 out=$2
    shift 2
    local target
    case "$arch" in
        i386) target=i386-apple-macos10.14 ;;
        x86_64) target=x86_64-apple-macos10.15 ;;
        *) return 2 ;;
    esac
    /usr/bin/clang -target "$target" -D__DARWIN_ONLY_UNIX_CONFORMANCE=1 \
        -isysroot "$sdk" -B "$work/linker" -Wl,-syslibroot,"$root" \
        -F "$sdk/System/Library/Frameworks/ApplicationServices.framework/Versions/A/Frameworks" \
        -Wl,-F,"$root/System/Library/Frameworks/ApplicationServices.framework/Versions/A/Frameworks" \
        -o "$out" "$@"
    file "$out" | grep -E "Mach-O.*$arch"
    "$build/src/buildtools/adhoc-sign" "$out"
}
run_test() {
    local arch=$1 name=$2 marker=$3
    shift 3
    local out="$work/$arch-$name"
    echo "::group::$arch $name"
    compile "$arch" "$out" "tests/src/$name.c" "$@"
    timeout -k 5s 150 darling shell "/Volumes/SystemRoot$out" </dev/null | tee "$out.log"
    tr -d '\r' < "$out.log" > "$out.normalized"
    grep -Fx "$marker" "$out.normalized"
    if grep -Ei 'SKIP|no 64-bit API|^FAIL' "$out.normalized"; then
        return 1
    fi
    echo "::endgroup::"
}
# These APIs have 64-bit stub/skip paths: require genuinely 32-bit Mach-O.
run_test i386 qd_regions PASS -framework QD -framework ApplicationServices
run_test i386 qd_fill_solid PASS -framework Carbon -framework ApplicationServices
run_test i386 qd_copybits_same_table 'PASS qd_copybits_same_table' -framework ApplicationServices
run_test i386 qd_alpha_byte 'PASS qd_alpha_byte' -framework ApplicationServices
run_test i386 icon_utilities 'PASS icon_utilities' -framework ApplicationServices -framework CoreServices
run_test i386 iconref 'PASS iconref' -framework ApplicationServices -framework CoreServices
run_test i386 carboncore_resource_chain PASSED -framework CoreServices -framework CoreFoundation
run_test i386 carboncore_load_resource PASSED -framework CoreServices -framework CoreFoundation
for arch in i386 x86_64; do
    run_test "$arch" coremedia_time PASS -framework CoreMedia -framework CoreFoundation
    run_test "$arch" corevideo_pixel_buffer PASS -framework CoreVideo -framework CoreFoundation
    run_test "$arch" corevideo_pixel_format_description OK -framework CoreVideo -framework CoreFoundation
    run_test "$arch" corevideo_plane_alignment_key OK -framework CoreVideo -framework CoreFoundation
done
# Real guest clients using the consolidated D-Bus loader, private host mock portals.
grep -q 'libpipewire/camera_portal.c' "$build/build.ninja"
out="$work/portal-client"
compile x86_64 "$out" -Isrc/libpipewire/include -Isrc/libdarlingdbus/include \
    $(pkg-config --cflags dbus-1) src/libpipewire/tests/guest/portal_client.c \
    src/libdarlingdbus/darling_dbus.c src/libpipewire/{camera_portal,screencast_portal,portal_common}.c
for client in camera screencast; do
    python3 "src/libpipewire/tests/${client}_portal_host.py" "$PWD" "/Volumes/SystemRoot$out" </dev/null | tee "$out.$client.log"
    grep -q "PASS: guest $client" "$out.$client.log"
done
echo "PASS: graphical and D-Bus guest qualification"
