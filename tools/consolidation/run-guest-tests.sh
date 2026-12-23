#!/usr/bin/env bash
# Exercise installed Mach-O framework paths, not the host-only algorithm tests.
set -euo pipefail
build=${1:?build directory required}
mode=${2:-runtime}
case "$mode" in runtime|--syntax-only) ;; *) exit 64 ;; esac
scope=${3:-all}
case "$scope" in all|x86_64|i386) ;; *) exit 64 ;; esac
root=/usr/libexec/darling
sdk="$PWD/Developer/Platforms/MacOSX.platform/Developer/SDKs/MacOSX.sdk"
work="${RUNNER_TEMP:?}/consolidation-guest-tests-$scope"
mkdir -p "$work"
# Clang does not automatically search siblings of a directly included
# subframework (for example QD/QD.h -> CarbonCore/MacErrors.h).
# Use the actual SDK umbrella layouts from generate_sdk_subframework.
sdk_frameworks=()
link_frameworks=()
for umbrella in ApplicationServices CoreServices Carbon Quartz; do
    nested="System/Library/Frameworks/$umbrella.framework/Versions/A/Frameworks"
    if [[ -d "$sdk/$nested" ]]; then sdk_frameworks+=(-F "$sdk/$nested"); fi
    if [[ -d "$root/$nested" ]]; then link_frameworks+=("-Wl,-F,$root/$nested"); fi
done
if [[ "$mode" == runtime ]]; then
    ld=$(find "$build/src/external/cctools-port/cctools/ld64/src" -maxdepth 1 -name '*-apple-darwin*-ld' -print -quit)
    test -x "$ld"
    mkdir -p "$work/linker"
    ln -sf "$ld" "$work/linker/ld"
    test -x "$build/src/buildtools/adhoc-sign"
fi
# Do not let a missing optional wrapper hide which independent APIs work.
failures=()
scope_i386_blocked=false
record() {
    local label=$1
    shift
    echo "::group::$label"
    if "$@"; then
        if [[ "$mode" == runtime ]]; then echo "QUALIFIED: $label"; else echo "SYNTAX OK: $label"; fi
    else
        failures+=("$label")
        echo "::error::FAILED guest lane: $label"
    fi
    echo "::endgroup::"
}
compile() {
    local arch=$1 out=$2
    shift 2
    local target
    case "$arch" in
        i386) target=i386-apple-macos10.14 ;;
        x86_64) target=x86_64-apple-macos10.15 ;;
        *) return 2 ;;
    esac
    local flags=(-target "$target" -D__DARWIN_ONLY_UNIX_CONFORMANCE=1
                 -isysroot "$sdk" "${sdk_frameworks[@]}")
    if [[ "$mode" == --syntax-only ]]; then
        /usr/bin/clang "${flags[@]}" -fsyntax-only "$@"
        return
    fi
    /usr/bin/clang "${flags[@]}" -B "$work/linker" -Wl,-syslibroot,"$root" \
        "${link_frameworks[@]}" -o "$out" "$@" || return
    file "$out" | grep -E "Mach-O.*$arch" || return
    "$build/src/buildtools/adhoc-sign" "$out"
}
run_test() {
    local arch=$1 name=$2 marker=$3
    shift 3
    local out="$work/$arch-$name"
    compile "$arch" "$out" "tests/src/$name.c" "$@" || return
    [[ "$mode" == runtime ]] || return 0
    timeout -k 5s 150 darling shell "/Volumes/SystemRoot$out" </dev/null | tee "$out.log" || return
    check_marker "$marker" "$out.log"
}
check_marker() {
    local marker=$1 log=$2
    tr -d '\r' < "$log" > "$log.normalized" || return
    grep -Fx "$marker" "$log.normalized" || return
    if grep -Ei 'SKIP|no 64-bit API|^FAIL' "$log.normalized"; then
        return 1
    fi
    return 0
}
# Exercise both public launcher routes with a minimal ordinary guest. Never
# bypass managed exec by invoking mldr directly or changing credentials.
admit_guest() {
    local arch=$1 marker="PASS: $1 ordinary guest admission"
    local out="$work/$arch-admission"
    compile "$arch" "$out" tests/src/consolidation_guest_admission.c || return
    [[ "$mode" == runtime ]] || return 0
    local failed=0
    timeout -k 5s 150 darling exec "$out" </dev/null 2>&1 | tee "$out.exec.log" &&
        check_marker "$marker" "$out.exec.log" || failed=1
    timeout -k 5s 150 darling shell "/Volumes/SystemRoot$out" </dev/null 2>&1 | tee "$out.shell.log" &&
        check_marker "$marker" "$out.shell.log" || failed=1
    return "$failed"
}
lane() {
    record "$1 $2" run_test "$@"
}
# Check architecture admission before reporting framework behavior. The
# syntax-only preflight still compiles all sources even when runtime is blocked.
selected() { [[ "$scope" == all || "$scope" == "$1" ]]; }
if selected x86_64; then
    record 'x86_64 ordinary guest admission (direct and shell)' admit_guest x86_64
    if [[ "$mode" == runtime ]]; then
        record 'installed D-Bus wrapper' test -f "$root/usr/lib/native/libdbus.dylib"
        record 'installed Pixman wrapper' test -f "$root/usr/lib/native/libqd_pixman.dylib"
        record 'installed ASN.1 wrapper' test -f "$root/usr/lib/native/libentitlements_tasn1.dylib"
    fi
    lane x86_64 qd_region_math_host 'PASS: 20000 region operations, 400000 point checks and boundary fixtures' -O2
    lane x86_64 qd_raster_host 'PASS: 3000 fills, 3000 same-format copies, unaligned fallback and rejected unsafe rectangles' -O2
    lane x86_64 entitlements_der_host 'PASS: 25600 DER prefix cases, extreme lengths and 2048 entitlement round trips' \
        -O2 src/tools/entitlements/entitlements-der.c
    lane x86_64 icns_container_host 'PASS: shared ICNS writer/reader, 520 RLE round trips, overflow and malformed input' -O2
    # These existing LP64 API paths execute real IconRef and Resource Manager
    # calls; they do not pretend to certify the unavailable classic i386 APIs.
    lane x86_64 iconref 'PASS iconref' -framework ApplicationServices -framework CoreServices
    lane x86_64 carboncore_resource_chain PASSED -framework CoreServices -framework CoreFoundation
    lane x86_64 carboncore_load_resource PASSED -framework CoreServices -framework CoreFoundation
fi
if selected i386; then
    # Fail the architecture gate explicitly; do not call framework tests
    # "passed" merely because they built. No emulated managed exec bypass.
    if admit_guest i386; then
        if [[ "$mode" == runtime ]]; then echo 'QUALIFIED: i386 ordinary guest admission (direct and shell)'; else echo 'SYNTAX OK: i386 admission'; fi
    else
        failures+=('i386 ordinary guest admission (direct and shell)')
        if [[ "$mode" == runtime ]]; then
            echo '::error::BLOCKED i386 runtime: the ordinary guest admission probe failed; classic framework tests have not executed'
            # Do not run thirteen copies of the same failed startup.
            scope_i386_blocked=true
        fi
    fi
    if [[ "${scope_i386_blocked:-false}" != true ]]; then
        lane i386 entitlements_der_host 'PASS: 25600 DER prefix cases, extreme lengths and 2048 entitlement round trips' \
            -O2 -DDARLING_ENTITLEMENTS_DISABLE_TASN1 src/tools/entitlements/entitlements-der.c
        lane i386 qd_regions PASS -framework QD -framework ApplicationServices
        lane i386 qd_fill_solid PASS -framework Carbon -framework ApplicationServices
        lane i386 qd_copybits_same_table 'PASS qd_copybits_same_table' -framework ApplicationServices
        lane i386 qd_alpha_byte 'PASS qd_alpha_byte' -framework ApplicationServices
        lane i386 icon_utilities 'PASS icon_utilities' -framework ApplicationServices -framework CoreServices
        lane i386 iconref 'PASS iconref' -framework ApplicationServices -framework CoreServices
        lane i386 carboncore_resource_chain PASSED -framework CoreServices -framework CoreFoundation
        lane i386 carboncore_load_resource PASSED -framework CoreServices -framework CoreFoundation
    fi
fi
for arch in i386 x86_64; do
    selected "$arch" || continue
    if [[ "$arch" == i386 && "${scope_i386_blocked:-false}" == true ]]; then continue; fi
    lane "$arch" coremedia_time PASS -framework CoreMedia -framework CoreFoundation
    lane "$arch" corevideo_pixel_buffer PASS -framework CoreVideo -framework CoreFoundation
    lane "$arch" corevideo_pixel_format_description OK -framework CoreVideo -framework CoreFoundation
    lane "$arch" corevideo_plane_alignment_key OK -framework CoreVideo -framework CoreFoundation
done
# Run the two real Mach-O D-Bus clients independently.
run_portal() {
    local client=$1 out="$work/portal-client-$1"
    grep -q "libpipewire/${client}_portal.c" "$build/build.ninja" || return
    local cflags
    cflags=$(pkg-config --cflags dbus-1) || return
    # Word splitting is intentional for pkg-config's compiler flags.
    compile x86_64 "$out" -Isrc/libpipewire/include -Isrc/libdarlingdbus/include \
        $cflags src/libpipewire/tests/guest/portal_client.c \
        src/libdarlingdbus/darling_dbus.c src/libpipewire/{camera_portal,screencast_portal,portal_common}.c || return
    [[ "$mode" == runtime ]] || return 0
    timeout -k 5s 180 python3 "src/libpipewire/tests/${client}_portal_host.py" "$PWD" "/Volumes/SystemRoot$out" </dev/null | tee "$out.log" || return
    grep -q "PASS: guest $client" "$out.log"
}
if selected x86_64; then
    for client in camera screencast; do
        record "guest $client portal" run_portal "$client"
    done
fi
if (( ${#failures[@]} )); then
    printf 'FAILED guest lane: %s\n' "${failures[@]}"
    exit 1
fi
if [[ "$mode" == runtime ]]; then
    echo "PASS: $scope guest runtime qualification"
else
    echo "PASS: all guest test sources compile against the generated SDK"
fi
