#!/bin/bash
# Run upstream sudo and independent API checks in an isolated Darling prefix.
set -euo pipefail
ulimit -c 0

: "${SUDO_DARLING_EXPERIMENT:?Set the experiment directory}"
: "${STAGE_DIR:?Set the signed upstream installation stage}"
DARLING_ROOT=${DARLING_ROOT:-/usr/libexec/darling}
launcher=${DARLING_LAUNCHER:-/usr/bin/darling}
work=$SUDO_DARLING_EXPERIMENT
export DPREFIX="$work/guest"
unset DARLING_NONROOT DARLING_ROOTLESS LD_LIBRARY_PATH LD_PRELOAD
mkdir -p "$work/logs" "$work/results"
[[ ! -e "$DPREFIX" && ! -e "$DARLING_ROOT/opt/sudo-upstream" ]]

# Install only into this disposable runner's guest root. Preserve upstream's
# policy and modes; host ownership is recorded separately from guest metadata.
sudo -n mkdir -p "$DARLING_ROOT/opt"
sudo -n cp -a "$STAGE_DIR/opt/sudo-upstream" "$DARLING_ROOT/opt/"
sudo -n chown -Rh root:root "$DARLING_ROOT/opt/sudo-upstream"
sudo -n chmod 4755 "$DARLING_ROOT/opt/sudo-upstream/bin/sudo"
stat -c '%u:%g:%a %n' "$DARLING_ROOT/opt/sudo-upstream/bin/sudo" \
    "$DARLING_ROOT/opt/sudo-upstream/etc/sudoers"

cleanup() {
    local result=$? shutdown_status=0 survivor_status=0 log
    trap - EXIT
    for log in dserver.log shellspawn.log launchd-pid1.crash; do
        if [[ -f "$DPREFIX/private/var/log/$log" ]]; then
            printf '\nGuest diagnostic: %s\n' "$log"
            tail -c 32768 "$DPREFIX/private/var/log/$log" || true
        fi
    done
    timeout -s KILL 30 "$launcher" shutdown </dev/null \
        >"$work/logs/shutdown.log" 2>&1 || shutdown_status=$?
    printf 'Shutdown exit: %s\n' "$shutdown_status"
    cat "$work/logs/shutdown.log"
    if (( shutdown_status != 0 )); then
        result=1
    fi
    # Report survivors, without signaling unrelated host processes.
    sudo -n python3 - "$DARLING_ROOT" "$launcher" <<'PY' || survivor_status=$?
import os
from pathlib import Path
import sys
root = os.path.realpath(sys.argv[1]) + "/"
launcher = Path(sys.argv[2])
owned = {os.path.realpath(launcher), os.path.realpath(launcher.with_name("darlingserver"))}
survivors = []
for entry in Path("/proc").iterdir():
    if not entry.name.isdigit():
        continue
    try:
        executable = os.readlink(entry / "exe").removesuffix(" (deleted)")
    except (FileNotFoundError, ProcessLookupError):
        continue
    if executable in owned or executable.startswith(root):
        survivors.append((entry.name, executable))
if survivors:
    raise SystemExit(f"Darling processes survived shutdown: {survivors}")
print("Verified Darling shutdown")
PY
    if (( shutdown_status == 0 && survivor_status == 0 )); then
        if [[ -n ${GITHUB_OUTPUT:-} ]]; then
            printf 'runtime_stopped=true\n' >>"$GITHUB_OUTPUT"
        fi
    else
        result=1
    fi
    exit "$result"
}
trap cleanup EXIT

# Startup is a separate prerequisite, not an upstream sudo result.
startup_status=0
timeout -s KILL 60 "$launcher" shell /usr/bin/id </dev/null \
    >"$work/logs/guest-start.log" 2>&1 || startup_status=$?
cat "$work/logs/guest-start.log"
if (( startup_status != 0 )); then
    # Observe readiness before cleanup removes the sockets. Never print the
    # complete status document (it also describes the runner session).
    timeout -s KILL 10 "$launcher" status --json </dev/null | python3 -I -B -c '
import json, sys
state = json.load(sys.stdin)
print("Startup readiness", json.dumps({
    "mode": state["mode"]["selected"],
    "filesystem": state["prefix"]["fs_mode"]["selected"],
    "running": state["container"]["running"],
    "shellspawn_socket": state["container"]["shellspawn_socket_exists"],
}, sort_keys=True))
' || echo "Startup readiness unavailable"
    for entry in System/Library/LaunchDaemons System/Library/LaunchDaemons/org.darlinghq.shellspawn.plist usr/libexec/shellspawn; do
        printf 'Installation metadata %s ' "$entry"
        stat -c '%F uid=%u gid=%g mode=%a' "$DARLING_ROOT/$entry" || true
    done
    exit "$startup_status"
fi

failures=0
run_case() {
    local name=$1 launcher_status=0 guest_status=missing
    shift
    timeout -s KILL 45 "$launcher" shell /bin/sh -c '
        status_file=$1
        shift
        "$@"
        status=$?
        printf "%s\n" "$status" > "$status_file"
        exit "$status"
    ' sh "/Volumes/SystemRoot$work/results/$name.status" "$@" \
        </dev/null >"$work/logs/$name.log" 2>&1 || launcher_status=$?
    if [[ -f "$work/results/$name.status" ]]; then
        guest_status=$(cat "$work/results/$name.status")
    fi
    printf '\nCASE %s: launcher=%s guest=%s\n' "$name" "$launcher_status" "$guest_status"
    cat "$work/logs/$name.log"
    printf '%s\t%s\t%s\n' "$name" "$launcher_status" "$guest_status" >>"$work/results/status.tsv"
    if [[ "$launcher_status" != 0 || "$guest_status" != 0 ]]; then
        failures=$((failures + 1))
    fi
}

run_case normal-stat /usr/bin/stat -f '%u:%g:%p %N' \
    /opt/sudo-upstream/bin/sudo /opt/sudo-upstream/etc/sudoers
run_case normal-version /opt/sudo-upstream/bin/sudo -V
run_case bootstrap-identity /usr/bin/sudo /usr/bin/id
run_case bootstrap-stat /usr/bin/sudo /usr/bin/stat -f '%u:%g:%p %N' \
    /opt/sudo-upstream/bin/sudo /opt/sudo-upstream/etc/sudoers
run_case bootstrap-version /usr/bin/sudo /opt/sudo-upstream/bin/sudo -V
run_case policy-validation /usr/bin/sudo /opt/sudo-upstream/sbin/visudo -c
run_case policy-list /usr/bin/sudo /opt/sudo-upstream/bin/sudo -n -l
run_case command-execution /usr/bin/sudo /opt/sudo-upstream/bin/sudo -n /usr/bin/id
run_case credential-contracts /usr/bin/sudo \
    "/Volumes/SystemRoot$work/credentials" /opt/sudo-upstream/etc/sudoers

if [[ -n ${GITHUB_STEP_SUMMARY:-} ]]; then
    {
        printf '## Upstream sudo runtime results\n\n'
        printf 'Normal startup and bootstrap root execution are separate tests. Bootstrap success does not establish setuid execution or authentication support.\n\n'
        printf '| Case | Launcher exit | Guest exit |\n|---|---:|---:|\n'
        while IFS=$'\t' read -r name launcher_status guest_status; do
            printf '| %s | %s | %s |\n' "$name" "$launcher_status" "$guest_status"
        done <"$work/results/status.tsv"
    } >>"$GITHUB_STEP_SUMMARY"
fi
(( failures == 0 ))
