#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
cd "$(dirname "$0")/../.."
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
A=src/frameworks/Accelerate
B=src/startup/mldr/host-accelerate
export LD_LIBRARY_PATH="$out${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export OPENBLAS_NUM_THREADS=1
if command -v ldconfig >/dev/null; then ldconfig -p | grep -E "lib(openblas|lapacke|lapack|yuv)\.so" || true; fi
cc=${CC:-cc}
cxx=${CXX:-c++}
"$cxx" -std=c++17 -O2 -fPIC -shared -fvisibility=hidden -fvisibility-inlines-hidden -pthread \
  -ffp-contract=off -Wl,--no-undefined "$B/backend.cpp" "$B/pocketfft-adapter.cpp" -ldl -o "$out/libdarling-accelerate.so"
"$cc" -O2 -I"$B" tools/accelerate/backend-test.c -L"$out" -ldarling-accelerate -lm -o "$out/backend"
"$out/backend"
inc=(-DDARLING_ACCELERATE_BACKENDS=1 -I"$B")
BLAS="$A/vecLib/BLAS"
LAPACK="$A/vecLib/LAPACK"
V="$A/vecLib/vDSP"
# Test both selected and legacy builds. Load the LAPACK facade RTLD_LOCAL,
# not exported from the executable: Linux ELF symbol interposition would
# otherwise redirect OpenBLAS's own Fortran calls to the facade.
for profile in legacy selected forced; do
  flags=()
  [[ $profile == legacy ]] || flags=("${inc[@]}")
  [[ $profile != forced ]] || flags+=(-DDARLING_ACCELERATE_GEMV_MIN=0 -DDARLING_ACCELERATE_SYRK_MIN=0)
  "$cc" -O2 "${flags[@]}" -I"$BLAS/include" -rdynamic "$BLAS/src/cblas_ops.c" \
    "$BLAS/tests/blas_newlapack.c" -lm -ldl -pthread -o "$out/blas"
  "$out/blas"
  "$cc" -O2 "${flags[@]}" -fPIC -shared -I"$LAPACK/include" \
    "$LAPACK/src/lapack_posv_syev.c" "$LAPACK/src/lapack_sysv_gesvd.c" \
    -lm -ldl -pthread -o "$out/lapack.so"
  "$cc" -O2 "$LAPACK/tests/lapack_newlapack.c" -lm -ldl -o "$out/lapack"
  LAPACK_DYLIB="$out/lapack.so" "$out/lapack"
  "$cc" -O2 "${flags[@]}" -I"$V/include" "$V/tests/vDSPTest.c" \
    "$V"/src/{arith,conv,convert,fft,extrema,reduce,biquad,biquadm}.c \
    -lm -ldl -pthread -o "$out/vdsp"
  "$out/vdsp"
  echo "PASS $profile public BLAS/LAPACK/vDSP suites"
done
"$cc" -O2 "${inc[@]}" -I"$BLAS/include" -I"$V/include" tools/accelerate/public-test.c \
  "$BLAS/src/cblas_ops.c" "$V/src/fft.c" -lm -ldl -pthread -o "$out/public"
"$out/public"

# The direct profile deliberately has no ELF backend dispatch in fft.c.
# Compile its C and C++ translation units separately, like the guest target.
"$cxx" -std=c++14 -O2 -ffp-contract=off -fvisibility=hidden -fvisibility-inlines-hidden \
  -DDARLING_ACCELERATE_DIRECT_POCKETFFT=1 -c "$B/pocketfft-adapter.cpp" -o "$out/pocketfft.o"
"$cc" -O2 -DDARLING_ACCELERATE_DIRECT_POCKETFFT=1 -I"$B" -I"$V/include" \
  -c "$V/src/fft.c" -o "$out/fft-direct.o"
nm -u "$out/fft-direct.o" >"$out/direct-imports"
grep -E ' U da_fft_complex$' "$out/direct-imports"
grep -E ' U da_fft_real$' "$out/direct-imports"
if grep -E ' U (dlopen|dlsym)$' "$out/direct-imports"; then exit 1; fi
for unit in arith conv convert extrema reduce biquad biquadm; do
  "$cc" -O2 -I"$V/include" -c "$V/src/$unit.c" -o "$out/$unit.o"
done
"$cc" -O2 -I"$V/include" -c "$V/tests/vDSPTest.c" -o "$out/vdsp-test.o"
"$cxx" "$out/vdsp-test.o" "$out/fft-direct.o" "$out/pocketfft.o" \
  "$out"/{arith,conv,convert,extrema,reduce,biquad,biquadm}.o -lm -pthread -o "$out/vdsp-direct"
# No host provider available in this executable, even via LD_LIBRARY_PATH.
env -u LD_LIBRARY_PATH "$out/vdsp-direct"
"$cc" -O2 -I"$V/include" -c tools/accelerate/dft-concurrency-test.c -o "$out/dft-concurrency.o"
"$cxx" "$out/dft-concurrency.o" "$out/fft-direct.o" "$out/pocketfft.o" -lm -pthread -o "$out/dft-concurrency"
env -u LD_LIBRARY_PATH "$out/dft-concurrency"
echo "PASS direct PocketFFT vDSP (no ELF backend imports)"
