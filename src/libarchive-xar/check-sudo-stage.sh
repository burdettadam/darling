#!/bin/bash
# Hosted integration test only. The staged programs are data, never executed.
set -euo pipefail
[[ "$RUNNER_ENVIRONMENT" == github-hosted && "$GITHUB_REPOSITORY" == burdettadam/darling ]]
case "$GITHUB_REF" in
    refs/heads/work/libarchive-modernization|refs/heads/work/sudo-xar-integration|refs/heads/work/installer-infrastructure|refs/heads/work/installer-lifecycle|refs/heads/work/archive-consolidation|refs/heads/work/archive-sudo-qualification|refs/heads/work/archive-sudo-cleanup|refs/heads/work/sudo-managed-exec) ;;
    *) exit 1 ;;
esac
work=$(mktemp -d "$RUNNER_TEMP/xar-sudo.XXXXXX")
export DARLING_SRC="$GITHUB_WORKSPACE" DARLING_PREFIX=/usr
export SUDO_SRC="$work/sudo-source" BUILD_DIR="$work/sudo-build" STAGE_DIR="$work/sudo-stage"
export INPUT_MANIFEST="$work/runtime-inputs.json" SIGNER="$RUNNER_TEMP/build/src/buildtools/adhoc-sign"
export SUDO_LAYOUT=isolated HOST_CLANG=/usr/bin/clang JOBS=4
export CROSS_AR=llvm-ar CROSS_RANLIB=llvm-ranlib CROSS_NM=llvm-nm
revision=d1b48c651cec19fe37d1f0d3299d2283fb0f88e4
git init -q "$SUDO_SRC"
git -C "$SUDO_SRC" fetch --no-tags --depth=1 https://github.com/sudo-project/sudo.git "$revision"
git -C "$SUDO_SRC" checkout --detach FETCH_HEAD
python3 tools/upstream-sudo/manifest.py create --darling-source "$DARLING_SRC" \
    --sudo-source "$SUDO_SRC" --prefix "$DARLING_PREFIX" --darling-commit "$GITHUB_SHA" \
    --sudo-commit "$revision" >"$INPUT_MANIFEST"
bash tools/upstream-sudo/build-and-stage.sh || {
    tail -40 "$BUILD_DIR"/*output.log 2>/dev/null || true
    exit 1
}
python3 src/libarchive-xar/sudo-stage.py build "$work"
export DPREFIX="$work/prefix"
trap 'darling shutdown || true' EXIT
mkdir "$work/installed-stage"
guest="/Volumes/SystemRoot$work"
timeout -k 5s 180 darling shell /usr/sbin/installer -pkg "$guest/sudo-stage.pkg" \
    -target "$guest/installed-stage" </dev/null
timeout -k 5s 60 darling shell /bin/cp /private/var/db/receipts/org.darling.test.xarsudostage.plist \
    "$guest/sudo-stage.plist" </dev/null
python3 src/libarchive-xar/sudo-stage.py verify "$work"
if [[ "$GITHUB_REF" == refs/heads/work/installer-infrastructure || "$GITHUB_REF" == refs/heads/work/installer-lifecycle || "$GITHUB_REF" == refs/heads/work/archive-sudo-cleanup || "$GITHUB_REF" == refs/heads/work/sudo-managed-exec ]]; then
    timeout -k 5s 60 darling shell /usr/sbin/installer-journal status </dev/null | tr -d '\r' | grep -Fx 'No unresolved installation'
fi
