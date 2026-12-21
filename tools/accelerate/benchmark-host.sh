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
  -ffp-contract=off -Wl,--no-undefined "$B/backend.cpp" "$B/pocketfft-adapter.cpp" -ldl -o "$out/libdarling-accelerate.so"
for mode in legacy selected forced direct; do
  flags=()
  if [[ $mode == selected || $mode == direct ]]; then
    flags=(-DDARLING_ACCELERATE_BACKENDS=1 -I"$B")
  elif [[ $mode == forced ]]; then
    flags=(-DDARLING_ACCELERATE_BACKENDS=1 -DDARLING_ACCELERATE_GEMV_MIN=0 -DDARLING_ACCELERATE_SYRK_MIN=0 -I"$B")
  fi
  if [[ $mode == direct ]]; then
    "${CXX:-c++}" -std=c++14 -O2 -ffp-contract=off -DDARLING_ACCELERATE_DIRECT_POCKETFFT=1 \
      -c "$B/pocketfft-adapter.cpp" -o "$out/pocketfft.o"
    for path in tools/accelerate/benchmark.c "$A/vecLib/BLAS/src/cblas_ops.c" "$A/vecLib/vDSP/src/fft.c"; do
      "${CC:-cc}" -O2 "${flags[@]}" -DDARLING_ACCELERATE_DIRECT_POCKETFFT=1 \
        -I"$A/vecLib/BLAS/include" -I"$A/vecLib/vDSP/include" \
        -c "$path" -o "$out/$(basename "$path").o"
    done
    "${CXX:-c++}" "$out"/{benchmark.c,cblas_ops.c,fft.c,pocketfft}.o -lm -ldl -pthread -o "$out/$mode"
  else
  "${CC:-cc}" -O2 "${flags[@]}" -I"$A/vecLib/BLAS/include" -I"$A/vecLib/vDSP/include" \
    tools/accelerate/benchmark.c "$A/vecLib/BLAS/src/cblas_ops.c" "$A/vecLib/vDSP/src/fft.c" \
    -lm -ldl -pthread -o "$out/$mode"
  fi
  "$out/$mode" >"$out/$mode.csv"
done
python3 - "$out" <<'PY'
import csv,math,sys
from pathlib import Path
p=Path(sys.argv[1])
def read(name):
    return {(x[0],int(x[1])):(float(x[2]),float(x[3])) for x in csv.reader((p/f"{name}.csv").open())}
legacy,selected,forced,direct=map(read,("legacy","selected","forced","direct"))
assert legacy.keys()==selected.keys()==forced.keys()==direct.keys()
print("operation,size,legacy_ns,selected_ns,forced_ns,direct_ns,selected_speedup,forced_speedup,direct_speedup")
for key,(old,check) in legacy.items():
    new,result=selected[key]
    assert math.isfinite(result) and math.isclose(result,check,rel_tol=2e-4,abs_tol=2e-4), (key,check,result)
    force,force_result=forced[key]
    assert math.isfinite(force_result) and math.isclose(force_result,check,rel_tol=2e-4,abs_tol=2e-4), (key,check,force_result)
    local,local_result=direct[key]
    assert math.isfinite(local_result) and math.isclose(local_result,check,rel_tol=2e-4,abs_tol=2e-4), (key,check,local_result)
    print(f"{key[0]},{key[1]},{old:.1f},{new:.1f},{force:.1f},{local:.1f},{old/new:.2f},{old/force:.2f},{old/local:.2f}")
PY
