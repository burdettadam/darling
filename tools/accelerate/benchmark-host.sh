#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
cd "$(dirname "$0")/../.."
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
A=src/frameworks/Accelerate
B=src/startup/mldr/host-accelerate
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export LD_LIBRARY_PATH="$out${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
"${CXX:-c++}" -std=c++17 -O2 -fPIC -shared -fvisibility=hidden -fvisibility-inlines-hidden -pthread \
  -ffp-contract=off -Wl,--no-undefined "$B/backend.cpp" -ldl -o "$out/libdarling-accelerate.so"
V="$A/vecLib/vDSP"
"${CXX:-c++}" -std=c++14 -O2 -ffp-contract=off -c "$V/pocketfft/pocketfft-adapter.cpp" -o "$out/pocketfft.o"
"${CC:-cc}" -O2 -I"$V/include" -c "$V/src/fft.c" -o "$out/fft.o"
for mode in legacy selected forced; do
  flags=()
  if [[ $mode == selected ]]; then
    flags=(-DDARLING_ACCELERATE_BACKENDS=1 -I"$B")
  elif [[ $mode == forced ]]; then
    flags=(-DDARLING_ACCELERATE_BACKENDS=1 -DDARLING_ACCELERATE_GEMV_MIN=0 -DDARLING_ACCELERATE_SYRK_MIN=0 -I"$B")
  fi
  for path in tools/accelerate/benchmark.c "$A/vecLib/BLAS/src/cblas_ops.c"; do
    "${CC:-cc}" -O2 "${flags[@]}" -I"$A/vecLib/BLAS/include" -I"$V/include" \
      -c "$path" -o "$out/$(basename "$path").o"
  done
  "${CXX:-c++}" "$out"/{benchmark.c,cblas_ops.c,fft,pocketfft}.o -lm -ldl -pthread -o "$out/$mode"
  "$out/$mode" >"$out/$mode.csv"
done
python3 - "$out" <<'PY'
import csv,math,sys
from pathlib import Path
p=Path(sys.argv[1])
def read(name):
    return {(x[0],int(x[1])):(float(x[2]),float(x[3])) for x in csv.reader((p/f"{name}.csv").open())}
legacy,selected,forced=map(read,("legacy","selected","forced"))
assert legacy.keys()==selected.keys()==forced.keys()
print("operation,size,legacy_ns,selected_ns,forced_ns,selected_speedup,forced_speedup")
for key,(old,check) in legacy.items():
    new,result=selected[key]
    assert math.isfinite(result) and math.isclose(result,check,rel_tol=2e-4,abs_tol=2e-4), (key,check,result)
    force,force_result=forced[key]
    assert math.isfinite(force_result) and math.isclose(force_result,check,rel_tol=2e-4,abs_tol=2e-4), (key,check,force_result)
    # DFT uses the same direct dependency in every profile: report absolute
    # latency and do not fabricate a speedup against the deleted kernel.
    if key[0].startswith("dft_"):
        print(f"{key[0]},{key[1]},{old:.1f},{new:.1f},{force:.1f},n/a,n/a")
    else:
        print(f"{key[0]},{key[1]},{old:.1f},{new:.1f},{force:.1f},{old/new:.2f},{old/force:.2f}")
PY
