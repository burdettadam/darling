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
# Exercise the actual native CMake target and its core_native install rule.
mkdir -p "$out/cmake"
cat >"$out/cmake/CMakeLists.txt" <<CMAKE
cmake_minimum_required(VERSION 3.13)
project(accelerate_package_fixture CXX)
include("$PWD/cmake/architecture.cmake")
set(CMAKE_SYSTEM_PROCESSOR "\${TEST_PROCESSOR}")
set(DARLING_ACCELERATE_BACKENDS "\${TEST_ENABLED}")
include("$PWD/$B/select.cmake")
if(TEST_EXPECTED AND NOT TARGET darling-accelerate-elf)
    message(FATAL_ERROR "Missing selected native Accelerate target for \${TEST_PROCESSOR}")
elseif(NOT TEST_EXPECTED AND TARGET darling-accelerate-elf)
    message(FATAL_ERROR "Unexpected native Accelerate target for \${TEST_PROCESSOR}")
endif()
CMAKE
cmake -S "$out/cmake" -B "$out/native-build" -DCMAKE_CXX_COMPILER="$cxx" -DCMAKE_INSTALL_PREFIX=/usr \
  -DTEST_PROCESSOR=x86-64 -DTEST_ENABLED=ON -DTEST_EXPECTED=ON
# Exercise the exact mldr selection for equivalent spellings, unsupported
# architectures and opt-out, rather than bypassing it in a standalone build.
for profile in x86_64:ON:ON AMD64:ON:ON aarch64:ON:OFF i386:ON:OFF x86-64:OFF:OFF; do
  IFS=: read -r processor enabled expected <<<"$profile"
  cmake -S "$out/cmake" -B "$out/config-$profile" -DCMAKE_CXX_COMPILER="$cxx" \
    -DTEST_PROCESSOR="$processor" -DTEST_ENABLED="$enabled" -DTEST_EXPECTED="$expected"
done
echo 'PASS normalized native Accelerate selection and opt-out'
cmake --build "$out/native-build" --parallel 2
DESTDIR="$out/native-stage" cmake --install "$out/native-build" --component core_native
DESTDIR="$out/indep-stage" cmake --install "$out/native-build" --component core
test ! -e "$out/indep-stage/usr/libexec/darling/lib/libdarling-accelerate.so"
cp "$out/native-stage/usr/libexec/darling/lib/libdarling-accelerate.so" "$out/"
"$cc" -O2 -I"$B" tools/accelerate/backend-test.c -L"$out" -ldarling-accelerate -lm -o "$out/backend"
tools/accelerate/qualify-package.sh "$out/libdarling-accelerate.so"
"$out/backend"
# Compile the very same source used by the Mach-O loader test without linking
# the native companion. Any accidental direct da_* reference must fail here,
# before the expensive installed-guest build; execute via dlopen/dlsym too.
"$cc" -O2 -I"$B" tools/accelerate/guest-backend-test.c -lm -ldl -pthread -o "$out/backend-through-loader"
"$out/backend-through-loader"
echo 'PASS loader-only backend test (no direct ELF companion linkage)'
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
  echo "PASS $profile public BLAS/LAPACK suites"
done
# vDSP always links the bundled PocketFFT directly.
# Compile its C and C++ translation units separately, like the guest target.
"$cxx" -std=c++14 -O2 -ffp-contract=off -fvisibility=hidden -fvisibility-inlines-hidden \
  -c "$V/pocketfft/pocketfft-adapter.cpp" -o "$out/pocketfft.o"
"$cc" -O2 -I"$V/include" \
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

"$cc" -O2 -I"$V/pocketfft" -c tools/accelerate/pocketfft-test.c -o "$out/pocketfft-test.o"
"$cxx" "$out/pocketfft-test.o" "$out/pocketfft.o" -lm -o "$out/pocketfft-test"
env -u LD_LIBRARY_PATH "$out/pocketfft-test"
"$cc" -O2 "${inc[@]}" -I"$BLAS/include" -I"$V/include" -c tools/accelerate/public-test.c -o "$out/public.o"
"$cc" -O2 "${inc[@]}" -I"$BLAS/include" -c "$BLAS/src/cblas_ops.c" -o "$out/cblas.o"
"$cxx" "$out"/{public,cblas,fft-direct,pocketfft}.o -lm -ldl -pthread -o "$out/public"
"$out/public"
"$cc" -O2 "${inc[@]}" -I"$BLAS/include" tools/accelerate/level1-test.c "$out/cblas.o" -lm -ldl -pthread -o "$out/level1"
"$out/level1"
# The FFT dependency is not exported by the native companion anymore.
if nm -D --defined-only "$out/libdarling-accelerate.so" | grep -E ' da_fft_'; then exit 1; fi
