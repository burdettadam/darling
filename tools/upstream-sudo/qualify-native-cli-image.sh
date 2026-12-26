#!/bin/bash
# Qualify publication of the matched actual CLI image, before guest fixtures.
# Keep the private store alive until both guest boots and final verification finish.
set -euo pipefail
[[ $# == 0 && ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]]
[[ ${GITHUB_REPOSITORY:-} == burdettadam/darling && ( ${GITHUB_REF:-} == refs/heads/work/sudo-managed-exec || ( ${GITHUB_REF:-} == refs/heads/work/sudo-exec-transaction && ${GITHUB_EVENT_NAME:-} == push ) ) ]]
[[ ${CI_NATIVE_LEGACY_PLAN:-false} == true && $(id -u) != 0 ]]
[[ $(git rev-parse HEAD) == "$GITHUB_SHA" ]]
work=${SUDO_DARLING_EXPERIMENT:?}
python3 -IB tools/upstream-sudo/tests/generation-copy.py
python3 -IB tools/upstream-sudo/tests/sudo-images.py
plan="$work/darling-build/guest-image/declarations.json"
[[ -f "$plan" && ! -L "$plan" ]]
sha256sum --check "$work/results/native-cli-plan.sha256"
# Only the fresh native install and the explicit authored plan are inputs.
# Ordinary coverage is useful even for guest-private modes, so its public
# projection exit status does not control this separate publication gate.
coverage="$work/logs/native-cli-coverage.json"
status=0
timeout -s KILL 180 python3 -I -B tools/install/image-coverage.py --prefix /usr --plan "$plan" >"$coverage" || status=$?
cat "$coverage"
[[ "$status" == 0 || "$status" == 2 ]]
python3 -I -B - "$coverage" <<'PY'
import json, sys
with open(sys.argv[1], encoding="utf-8") as source:
    report = json.load(source)
if not (report.get("structural_candidate_only") is True
        and report["native_stage_writable_blockers"]["count"] == 0):
    raise SystemExit("Full installed CLI namespace is not yet a native staging candidate")
PY
native=$(sudo -n mktemp -d /root/darling-native-cli.XXXXXXXX)
case "$native" in /root/darling-native-cli.????????) ;; *) exit 1 ;; esac
# Only the public projection enters the private guest mount namespace.
trap 'sudo -n rm -rf -- "$native"' EXIT
sudo -n install -d -o 0 -g 0 -m 0700 "$native/program" "$native/stage" "$native/store" "$native/installed" "$native/projection" "$native/lower"
consumer="$work/darling-build/native-cli-startup"
bash tools/upstream-sudo/native-ownership/build-cli-startup.sh "$consumer"
sudo -n install -m 0500 -o 0 -g 0 "$consumer" "$native/program/cli-startup"
for relative in tools/install/image-coverage.py tools/install/project-cli-image.py tools/install/native-cli-receipt.py tools/install/complete-image-envelope.py tools/install/publish-image-generation.py cmake/guest-metadata-payloads.py \
        tools/upstream-sudo/{pam_policy.py,pam.d/sudo,isolated_policy.py}; do
    sudo -n install -D -o 0 -g 0 -m 0444 "$relative" "$native/program/$relative"
    git show "$GITHUB_SHA:$relative" | sudo -n cmp - "$native/program/$relative"
done
sudo -n install -o 0 -g 0 -m 0400 "$plan" "$native/plan.json"
sudo -n cmp "$plan" "$native/plan.json"
# Do not promote the shared hosted /usr ancestry to a trusted hierarchy.
# Reinstall the same completed build into a newly created private root-owned
# DESTDIR; CMake still uses /usr as its configured logical install prefix.
# No source files are copied from the unprotected live installation.
if ! sudo -n timeout -s KILL 300 /bin/bash -c \
    'umask 022; exec env DESTDIR="$1" CMAKE_INSTALL_MODE=COPY /usr/bin/cmake --install "$2"' \
    _ "$native/installed" "$work/darling-build" >"$work/logs/native-cli-install.log" 2>&1; then
    tail -n 90 "$work/logs/native-cli-install.log"
    exit 1
fi
prefix="$native/installed/usr"
# Cross-check the complete catalogs and recorded payloads against the matched
# ordinary integration install. These observations are consistency checks, not
# trust inputs: the production envelope separately verifies every installed
# byte and protected ancestor of the independent installation.
for manifest in generation.manifest payloads.manifest; do
    direct=$(sha256sum "/usr/share/darling/guest-metadata/$manifest")
    staged=$(sudo -n sha256sum "$prefix/share/darling/guest-metadata/$manifest")
    [[ "${direct%% *}" == "${staged%% *}" ]]
    printf 'Matched native CLI %s sha256=%s\n' "$manifest" "${direct%% *}"
done
# Selection uses the combined declarations. The build owner reads the stage,
# and the private installer only receives bounded image records on stdin.
images=tools/upstream-sudo/native-ownership/sudo-images.py
sudo -n install -o 0 -g 0 -m 0400 "$images" "$native/program/sudo-images.py"
git show "$GITHUB_SHA:$images" | sudo -n cmp - "$native/program/sudo-images.py"
composition=$(python3 -IB "$images" send |
    sudo -n /usr/bin/python3 -IB "$native/program/sudo-images.py" install)
read -r expected_entries declarations_sha payloads_sha <<<"$composition"
[[ $expected_entries =~ ^[1-9][0-9]*$ && $declarations_sha =~ ^[a-f0-9]{64}$ && $payloads_sha =~ ^[a-f0-9]{64}$ ]]
printf 'Combined CLI and sudo installation: %s entries, declaration digest %s\n' "$expected_entries" "$declarations_sha"
staging_id=$(python3 -I -B -c 'import secrets; print(secrets.token_hex(16))')
envelope="$work/logs/native-cli-envelope.json"
status=0
sudo -n timeout -s KILL 900 /usr/bin/python3 -I -B \
    "$native/program/tools/install/complete-image-envelope.py" \
    --native-installed-prefix "$prefix" --staging "$native/stage" \
    --declarations "$native/combined.json" --staging-id "$staging_id" >"$envelope" || status=$?
cat "$envelope"
[[ "$status" == 0 ]]
python3 -I -B tools/install/native-cli-receipt.py envelope "$envelope" "$staging_id" \
    "$expected_entries" "$declarations_sha" "$payloads_sha"
publication="$work/logs/native-cli-publication.json"
# Keep the publisher receipt private through validation. Never open a path
# supplied by the receipt. The consumer derives it from the fixed store and ID.
sudo -n timeout -s KILL 900 /usr/bin/python3 -I -B \
    "$native/program/tools/install/publish-image-generation.py" \
    --staging "$native/stage" --store "$native/store" |
    sudo -n tee "$native/publication.json" >"$publication"
cat "$publication"
selection=$(sudo -n /usr/bin/python3 -I -B "$native/program/tools/install/native-cli-receipt.py" \
    publication "$native/publication.json" "$staging_id" "$expected_entries")
read -r identifier digest <<<"$selection"
sudo -n timeout -s KILL 600 /usr/bin/python3 -I -B \
    "$native/program/tools/install/project-cli-image.py" "$native" |
    tee "$work/logs/native-cli-projection.log"
for relative in native-ownership/{generation-guest.sh,generation-mount.sh,protected-mount.sh,check-generation.py} runtime-stopped.py; do
    target="$native/program/${relative##*/}"
    sudo -n install -o 0 -g 0 -m 0400 "tools/upstream-sudo/$relative" "$target"
    git show "$GITHUB_SHA:tools/upstream-sudo/$relative" | sudo -n cmp - "$target"
done
# The public tree and the protected input now both exist. Select them in
# the actual server for the two read-only guest boots in this namespace.
if ! timeout -s KILL 420 bash tools/upstream-sudo/native-ownership/build-generation-server.sh \
    "$native" "$identifier" "$digest" >"$work/logs/native-cli-server.log" 2>&1; then
    tail -n 100 "$work/logs/native-cli-server.log"
    exit 1
fi
tail -n 1 "$work/logs/native-cli-server.log"
sudo -n install -o 0 -g 0 -m 0755 "$work/darling-build/src/external/darlingserver/darlingserver" \
    "$native/program/darlingserver"
sudo -n timeout -s KILL 480 unshare --mount --propagation private \
    /bin/bash "$native/program/generation-guest.sh" "$native" "$(id -u)" "$(id -g)" \
    "$expected_entries" "$identifier" "$digest" "$HOME" "$PWD/tools/upstream-sudo/contracts/run-contract.sh" \
    </dev/null | tee "$work/logs/native-cli-startup.log"
sudo -n python3 -IB tools/upstream-sudo/runtime-stopped.py /usr/libexec/darling /usr/bin/darling
printf 'Verified CLI generation `%s` through protected server startup, restart and shutdown. Privileged acceptance is separate.\n' "$identifier" >>"$GITHUB_STEP_SUMMARY"
# Preserve a verified copy for mutable /opt test additions. No working-copy
# object is a permission grant or a source of privileged execution authority.
sudo -n cp -a --reflink=auto "$native/projection/tree" "$native/runtime"
sudo -n python3 -IB "$native/program/check-generation.py" "$native/projection/tree" "$native/runtime" \
    --installed "$native/installed/usr/libexec/darling" --prepare
printf '%s %s %s %s\n' "$GITHUB_SHA" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" "$identifier" |
    sudo -n tee "$native/job" >/dev/null
printf 'CLI_GENERATION_STORE=%s\nCLI_GENERATION_ID=%s\n' "$native" "$identifier" >>"$GITHUB_ENV"
# The workflow's always-run cleanup owns the store after this handoff.
trap - EXIT
