#!/bin/bash
# Build a separate normal-path stage; do not replace the running guest image.
set -euo pipefail
[[ $# == 0 && ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]]
[[ ${GITHUB_REPOSITORY:-} == burdettadam/darling ]]
: "${SUDO_DARLING_EXPERIMENT:?Set the integration work directory}"
: "${DARLING_SRC:?Set the matching source}"
: "${DARLING_ROOT:?Set the installed runtime}"
recipe="$DARLING_SRC/tools/upstream-sudo"
work="$SUDO_DARLING_EXPERIMENT"
mkdir -p "$work/system-layout/results"
build_status=0
cmake -S "$recipe" -B "$work/system-recipe-ctest" \
    -DUPSTREAM_SUDO_BUILD_TEST=ON -DSUDO_LAYOUT=system \
    -DDARLING_SRC="$DARLING_SRC" -DDARLING_PREFIX="$DARLING_PREFIX" \
    -DSUDO_SRC="$SUDO_SRC" -DINPUT_MANIFEST="$INPUT_MANIFEST" -DSIGNER="$SIGNER" \
    -DSUDO_BUILD_DIR="$work/sudo-system-build" \
    -DSUDO_STAGE_DIR="$work/sudo-system-stage" \
    >"$work/logs/system-layout-configure.log" 2>&1 || build_status=$?
cat "$work/logs/system-layout-configure.log"
if (( build_status == 0 )); then
    ctest --test-dir "$work/system-recipe-ctest" --parallel 4 --output-on-failure --no-tests=error \
        --output-junit "$work/system-layout/results/ctest.xml" \
        >"$work/logs/system-layout-ctest.log" 2>&1 || build_status=$?
    cat "$work/logs/system-layout-ctest.log"
fi
printf '%s\n' "$build_status" >"$work/results/system-layout.status"
printf 'not-run\n' >"$work/results/delivery-inventory.status"
printf 'not-run\n' >"$work/results/delivery-files.status"
(( build_status == 0 )) || exit "$build_status"

inventory_status=0
python3 "$recipe/delivery.py" inspect --stage "$work/sudo-system-stage" \
    --build "$work/sudo-system-build" --runtime-root "$DARLING_ROOT" \
    --package-runtime "$work/sudo-system-runtime" \
    >"$work/logs/delivery-inventory.json" 2>&1 || inventory_status=$?
cat "$work/logs/delivery-inventory.json"
printf '%s\n' "$inventory_status" >"$work/results/delivery-inventory.status"
file_status=0
python3 "$recipe/delivery.py" rehearse-files --stage "$work/sudo-system-stage" \
    >"$work/logs/delivery-files.json" 2>&1 || file_status=$?
cat "$work/logs/delivery-files.json"
printf '%s\n' "$file_status" >"$work/results/delivery-files.status"
(( inventory_status == 0 && file_status == 0 ))
