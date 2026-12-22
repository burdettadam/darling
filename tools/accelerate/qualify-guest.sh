#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Run after installing an x86_64 Darling build configured with
# -DDARLING_ACCELERATE_BACKENDS=ON and its SDK.
set -Eeuo pipefail
trap 'echo "Accelerate guest qualification failed at line $LINENO: $BASH_COMMAND" >&2' ERR
cd "$(dirname "$0")/../.."
build=$(realpath "${1:?pass the installed Darling build directory}")
root=${DARLING_GUEST_ROOT:-/usr/libexec/darling}
sdk="$PWD/Developer/Platforms/MacOSX.platform/Developer/SDKs/MacOSX.sdk"
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
# Match existing ASTC qualification's Mach-O linker/adhoc signing path.
ld="$build/src/external/cctools-port/cctools/ld64/src/x86_64-apple-darwin20-ld"
require_file() { if [[ ! -f "$1" ]]; then echo "Missing required installed artifact: $1" >&2; exit 1; fi; }
require_executable() { if [[ ! -x "$1" ]]; then echo "Missing required executable: $1" >&2; exit 1; fi; }
require_executable "$ld"
require_executable "$build/src/buildtools/adhoc-sign"
ln -s "$ld" "$out/ld"
require_file "$root/lib/libdarling-accelerate.so"
tools/accelerate/qualify-package.sh "$root/lib/libdarling-accelerate.so"
if nm -D --defined-only "$root/lib/libdarling-accelerate.so" | grep -E ' da_fft_'; then exit 1; fi
require_file "$root/System/Library/Frameworks/Accelerate.framework/Accelerate"
# Direct vDSP must not import the guest-to-ELF loader. The vDSP public
# suites below then demonstrate that the linked PocketFFT path actually runs.
vdsp="$root/System/Library/Frameworks/Accelerate.framework/Versions/A/Frameworks/vecLib.framework/Versions/A/libvDSP.dylib"
require_file "$vdsp"
llvm-nm -u "$vdsp" >"$out/vdsp-imports"
if grep -E '(_elfcalls|_da_fft_(complex|real))$' "$out/vdsp-imports"; then
  echo "Unexpected external FFT/loader import in direct vDSP" >&2
  exit 1
fi
A="$PWD/src/frameworks/Accelerate/vecLib"
compile_run() {
  local name=$1 source=$2
  shift 2
  echo "Qualifying guest suite: $name"
  clang -target x86_64-apple-macos10.15 -D__DARWIN_ONLY_UNIX_CONFORMANCE=1 \
    -isysroot "$sdk" -B "$out" -Wl,-syslibroot,"$root" \
    -I"$A/BLAS/include" -I"$A/vDSP/include" -I"$A/LAPACK/include" \
    -I"$PWD/src/startup/mldr/host-accelerate" -I"$PWD/src/startup/mldr/elfcalls" \
    -o "$out/$name" "$source" -framework Accelerate "$@"
  "$build/src/buildtools/adhoc-sign" "$out/$name"
  local status=0
  timeout -s KILL 150 darling shell "/Volumes/SystemRoot$out/$name" </dev/null >"$out/$name.log" 2>&1 || status=$?
  cat "$out/$name.log"
  if (( status != 0 )); then return "$status"; fi
  grep -E 'PASS|: OK' "$out/$name.log"
}
compile_run backend tools/accelerate/guest-backend-test.c
compile_run gemm-dft tools/accelerate/public-test.c
compile_run level1 tools/accelerate/level1-test.c
compile_run lapack "$A/LAPACK/tests/lapack_newlapack.c"
compile_run blas "$A/BLAS/tests/blas_newlapack.c"
compile_run vdsp "$A/vDSP/tests/vDSPTest.c"
compile_run dft-concurrency tools/accelerate/dft-concurrency-test.c
compile_run vimage tools/accelerate/guest-vimage-test.c
compile_run vimage-fill tests/src/vimage_buffer_fill_argb8888.c
compile_run vimage-legacy tests/src/vimage_legacy_convert.c
echo 'PASS selected Mach-O Accelerate public suites'
