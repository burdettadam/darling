#!/bin/bash
# Sourced only by the development-feedback container after a fresh configure.
# Never a qualification path. The caller owns set -euo pipefail and /work.
closure_installed=false
if [[ "$CLOSURE_STAGE" == true ]]; then
  targets=$(python3 -I -B tools/upstream-sudo/ci-target-closure.py /work/build --feedback-target sudo-install-closure)
  mapfile -t target_list <<< "$targets"
  [[ "${#target_list[@]}" -gt 0 && -n "${target_list[0]}" ]]
  cmake --build /work/build --parallel "$BUILD_JOBS" --target "${target_list[@]}" >/work/closure-build.log 2>&1 || {
    tail -c 65536 /work/closure-build.log
    exit 1
  }
  printf 'Candidate compile seconds: %s\n' "$((SECONDS - start))" | tee /work/closure-audit.txt
  attempt=$SECONDS
  # The entire real CLI installation contract is required. A missing
  # output is evidence of a closure gap, not permission to omit it.
  if DESTDIR=/work/closure-stage cmake --install /work/build >/work/closure-install.log 2>&1 &&
     python3 -I -B tools/upstream-sudo/delivery.py inspect-startup \
       --runtime-root /work/closure-stage/usr/libexec/darling >/work/closure-startup.json 2>>/work/closure-install.log; then
    closure_installed=true
    echo 'Candidate CLI installation and startup inspection: passed' | tee -a /work/closure-audit.txt
  else
    echo 'Candidate CLI installation or startup inspection: incomplete; finishing full build' | tee -a /work/closure-audit.txt
    tail -c 16384 /work/closure-install.log
  fi
  printf 'Candidate installation seconds: %s\n' "$((SECONDS - attempt))" | tee -a /work/closure-audit.txt
  rm -rf -- /work/closure-stage
fi
residual_started=$SECONDS
if [[ "$closure_installed" != true ]]; then
  if ! cmake --build /work/build --parallel "$BUILD_JOBS" >/work/build.log 2>&1; then
    tail -c 65536 /work/build.log
    exit 1
  fi
fi
if [[ "$CLOSURE_STAGE" == true ]]; then
  printf 'Residual full build seconds: %s\n' "$((SECONDS - residual_started))" | tee -a /work/closure-audit.txt
fi
