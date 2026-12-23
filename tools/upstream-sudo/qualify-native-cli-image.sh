#!/bin/bash
# Qualify publication of the matched actual CLI image, before guest fixtures.
# No running guest sees the private generation; no production pin is changed.
set -euo pipefail
[[ $# == 0 && ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]]
[[ ${GITHUB_REPOSITORY:-} == burdettadam/darling && ${GITHUB_REF:-} == refs/heads/work/sudo-managed-exec ]]
[[ ${CI_NATIVE_LEGACY_PLAN:-false} == true && $(id -u) != 0 ]]
[[ $(git rev-parse HEAD) == "$GITHUB_SHA" ]]
work=${SUDO_DARLING_EXPERIMENT:?}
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
# This disposable qualification intentionally removes the unselected generation
# after retaining receipts. Never put a pointer to this temporary store.
trap 'sudo -n rm -rf -- "$native"' EXIT
sudo -n install -d -o 0 -g 0 -m 0700 "$native/program" "$native/stage" "$native/store" "$native/installed"
for relative in tools/install/complete-image-envelope.py tools/install/publish-image-generation.py cmake/guest-metadata-payloads.py; do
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
staging_id=$(python3 -I -B -c 'import secrets; print(secrets.token_hex(16))')
envelope="$work/logs/native-cli-envelope.json"
status=0
sudo -n timeout -s KILL 900 /usr/bin/python3 -I -B \
    "$native/program/tools/install/complete-image-envelope.py" \
    --native-installed-prefix "$prefix" --staging "$native/stage" \
    --declarations "$native/plan.json" --staging-id "$staging_id" >"$envelope" || status=$?
cat "$envelope"
[[ "$status" == 0 ]]
python3 -I -B - "$envelope" <<'PY'
import json, sys
with open(sys.argv[1], encoding="utf-8") as source:
    receipt = json.load(source)
if not (receipt.get("completed") is True
        and receipt.get("native_installed_prefix_checked") is True
        and receipt.get("runtime_admitted") is False
        and receipt.get("publication_attempted") is False):
    raise SystemExit("Native envelope qualification was incomplete")
PY
publication="$work/logs/native-cli-publication.json"
status=0
sudo -n timeout -s KILL 900 /usr/bin/python3 -I -B \
    "$native/program/tools/install/publish-image-generation.py" \
    --staging "$native/stage" --store "$native/store" >"$publication" || status=$?
cat "$publication"
[[ "$status" == 0 ]]
python3 -I -B - "$publication" <<'PY'
import json, sys
with open(sys.argv[1], encoding="utf-8") as source:
    receipt = json.load(source)
if not (receipt.get("status") == "published-unselected"
        and receipt.get("published") is True
        and receipt.get("native_root_protection_observed") is True
        and receipt.get("selected") is False
        and receipt.get("runtime_admitted") is False):
    raise SystemExit("Actual CLI publication qualification was incomplete")
PY
printf 'Actual installed CLI published into a disposable protected store; no startup selection or runtime admission.\n' >>"$GITHUB_STEP_SUMMARY"
