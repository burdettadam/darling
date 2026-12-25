#!/bin/bash
# Invoke the ordinary qualification commands in a fresh mount namespace each
# time. Only their private /opt fixtures persist in the job's working copy.
set -euo pipefail
phase=${1:?phase}
case "$phase" in
    primitives) recipe=run-privilege-contracts.sh ;;
    volume) recipe=native-ownership/qualify-live-volume.sh ;;
    sudo) recipe=run-guest.sh ;;
    direct) recipe=run-direct-contracts.sh ;;
    active) recipe=run-active-policy-contracts.sh ;;
    cleanup) recipe= ;;
    *) exit 64 ;;
esac
[[ $EUID != 0 && $# == 1 ]]
if [[ ${CI_NATIVE_LEGACY_PLAN:-false} == false ]]; then
    [[ $phase != cleanup ]] || exit 0
    exec bash "tools/upstream-sudo/$recipe"
fi
[[ ${CI_NATIVE_LEGACY_PLAN:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]]
[[ $GITHUB_REPOSITORY == burdettadam/darling && ( $GITHUB_REF == refs/heads/work/sudo-managed-exec || ( $GITHUB_REF == refs/heads/work/sudo-exec-transaction && ${GITHUB_EVENT_NAME:-} == push ) ) ]]
[[ $GITHUB_SHA == "$(git rev-parse HEAD)" ]]
base=${CLI_GENERATION_STORE:?missing verified generation}
[[ $base =~ ^/root/darling-native-cli\.[a-zA-Z0-9]{8}$ ]]
[[ $CLI_GENERATION_ID =~ ^[0-9a-f]{32}$ ]]
owner="$GITHUB_SHA $GITHUB_RUN_ID $GITHUB_RUN_ATTEMPT $CLI_GENERATION_ID"
printf '%s\n' "$owner" | sudo -n cmp - "$base/job"
sudo -n python3 -IB "$base/program/runtime-stopped.py" /usr/libexec/darling /usr/bin/darling
if [[ $phase == cleanup ]]; then
    sudo -n rm -rf --one-file-system -- "$base"
    exit 0
fi
# Pass only the public build/test inputs to the ordinary process.
args=()
for key in HOME PATH USER LANG GITHUB_ACTIONS GITHUB_REPOSITORY GITHUB_REF GITHUB_SHA \
    GITHUB_RUN_ID GITHUB_RUN_ATTEMPT GITHUB_EVENT_NAME GITHUB_OUTPUT GITHUB_STEP_SUMMARY \
    RUNNER_TEMP RUNNER_ENVIRONMENT DARLING_SRC DARLING_ROOT DARLING_PREFIX DARLING_LAUNCHER \
    SUDO_DARLING_EXPERIMENT SUDO_SRC BUILD_DIR STAGE_DIR INPUT_MANIFEST SIGNER HOST_CLANG \
    CROSS_AR CROSS_RANLIB CROSS_NM JOBS INDEXED_FIRST_START CLI_GENERATION_ID; do
    if [[ -v $key ]]; then args+=("$key=${!key}"); fi
done
printf 'Using CLI generation %s for %s\n' "$CLI_GENERATION_ID" "$phase"
sudo -n unshare --mount --propagation private /bin/bash "$base/program/generation-mount.sh" \
    "$base" "$phase" "$PWD/tools/upstream-sudo/$recipe" "${args[@]}"
