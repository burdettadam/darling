#!/bin/bash
# Stage and execute the independent contracts in a disposable hosted runner.
set -euo pipefail
ulimit -c 0
[[ $# == 0 ]]
[[ ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]]
[[ ${GITHUB_REPOSITORY:-} == burdettadam/darling ]]
[[ $(uname -m) == x86_64 && $(id -u) != 0 ]]
[[ ! ${DARLING_MACH_SERVER+x} ]]
: "${DARLING_SRC:?Set the matching Darling source}"
: "${SUDO_DARLING_EXPERIMENT:?Set the isolated integration work directory}"
: "${SIGNER:?Set the source-built native signer}"
[[ ${DARLING_PREFIX:-} == /usr && ${DARLING_ROOT:-} == /usr/libexec/darling ]]
launcher=${DARLING_LAUNCHER:-/usr/bin/darling}
recipe="$DARLING_SRC/tools/upstream-sudo"
contracts="$recipe/contracts"
work="$SUDO_DARLING_EXPERIMENT/privilege-contracts"
guest_dir=/opt/darling-privilege-contracts
group_guest_dir=/opt/darling-group-contracts
ownership_guest_dir=/opt/darling-ownership-contracts
ownership_probe_dir=/opt/darling-ownership-probe
ownership_root=/private/var/tmp/darling-ownership-persistence
[[ ! -e "$work" && ! -e "$DARLING_ROOT$guest_dir" ]]
mkdir -p "$work/bin" "$work/logs" "$work/results" "$work/build/toolchain"
export DPREFIX="$work/prefix"
unset DARLING_NONROOT DARLING_ROOTLESS DARLING_NOOVERLAYFS LD_LIBRARY_PATH LD_PRELOAD
host_uid=$(id -u)
host_gid=$(id -g)
started=false

assert_stopped() {
    sudo -n python3 - "$DARLING_ROOT" "$launcher" "$work/bin/native-credentials" <<'PY'
import os
from pathlib import Path
import sys
root = os.path.realpath(sys.argv[1]) + '/'
launcher = Path(sys.argv[2])
owned = {os.path.realpath(launcher), os.path.realpath(launcher.with_name('darlingserver')),
         os.path.realpath(sys.argv[3])}
survivors = []
for entry in Path('/proc').iterdir():
    if not entry.name.isdigit():
        continue
    try:
        executable = os.readlink(entry / 'exe').removesuffix(' (deleted)')
    except (FileNotFoundError, ProcessLookupError):
        continue
    if executable in owned or executable.startswith(root):
        survivors.append((entry.name, executable))
if survivors:
    raise SystemExit(f'Darling processes survived shutdown: {survivors}')
print('Verified Darling shutdown')
PY
}

# Disposable hosted runner only. Keep the installed bytes and inode identities
# intact. The read-only view lasts from first start through the final stop.
indexed_mount_id=
prepare_indexed_start() {
    case $GITHUB_REF in
        refs/heads/work/sudo-managed-exec)
            [[ $GITHUB_EVENT_NAME == push || $GITHUB_EVENT_NAME == workflow_dispatch ]] || return 1 ;;
        refs/heads/work/credential-consolidation|refs/heads/work/sudo-exec-transaction)
            [[ $GITHUB_EVENT_NAME == push ]] || return 1 ;;
        *) return 1 ;;
    esac
    [[ $launcher == /usr/bin/darling && $ownership_build_status == 0 ]]
    [[ ! -e $DPREFIX && ! -L $DPREFIX && ! -e $DPREFIX.workdir && ! -L $DPREFIX.workdir ]]
    [[ $(realpath -e "$DARLING_ROOT") == /usr/libexec/darling ]]
    # Reuse only the exact mount supplied by the private generation owner.
    # An ordinary run must still have no mount at or below the runtime root.
    if [[ -n ${CLI_GENERATION_MOUNT_ID:-} ]]; then
        local host_namespace
        host_namespace=$(sudo -n readlink /proc/1/ns/mnt)
        [[ -n $host_namespace && $(readlink /proc/self/ns/mnt) != "$host_namespace" ]]
        [[ $CLI_GENERATION_MOUNT_ID =~ ^[1-9][0-9]*$ ]]
        [[ $(findmnt -nr -M "$DARLING_ROOT" -O nosuid,nodev -o ID) == "$CLI_GENERATION_MOUNT_ID" ]]
        awk 'index($5, "/usr/libexec/darling/") == 1 {exit 1}' /proc/self/mountinfo
    else
        awk '$5 == "/usr/libexec/darling" || index($5, "/usr/libexec/darling/") == 1 { exit 1 }' /proc/self/mountinfo
        sudo -n /usr/bin/mount --bind /usr/libexec/darling /usr/libexec/darling
        indexed_mount_id=unconfirmed
    fi
    local observed
    observed=$(findmnt -nr -M /usr/libexec/darling -o ID)
    [[ $observed =~ ^[1-9][0-9]*$ ]]
    [[ -z ${CLI_GENERATION_MOUNT_ID:-} || $observed == "$CLI_GENERATION_MOUNT_ID" ]]
    indexed_mount_id=$observed
    sudo -n /usr/bin/mount -o remount,bind,ro,nosuid,nodev /usr/libexec/darling
    [[ $(findmnt -nr -M /usr/libexec/darling -O ro,nosuid,nodev -o ID) == "$indexed_mount_id" ]]
    printf 'Indexed startup lower mount %s observed read-only, nosuid, nodev\n' "$indexed_mount_id"
    # A mode file alone would make an uninitialized prefix nonempty. The
    # normal launcher creates and checks the user-owned layout without booting.
    "$launcher" prefix create --prefix "$DPREFIX" --json
    [[ -O $DPREFIX && -d $DPREFIX && ! -L $DPREFIX ]]
    (umask 077; set -C; printf '%s\n' indexed-overlayfs >"$DPREFIX/.darling-fsmode")
    assert_stopped
}

release_indexed_start() {
    [[ -n $indexed_mount_id ]] || return 0
    [[ $(findmnt -nr -M /usr/libexec/darling -o ID) == "$indexed_mount_id" ]] || return 1
    if [[ -n ${CLI_GENERATION_MOUNT_ID:-} ]]; then
        # The namespace owner rechecks the copy before releasing its mount.
        [[ $indexed_mount_id == "$CLI_GENERATION_MOUNT_ID" ]]
        return
    fi
    sudo -n /usr/bin/umount /usr/libexec/darling
}

cleanup() {
    local status=$? shutdown_status=0 survivor_status=0 name
    trap - EXIT
    if $started; then
        for name in dserver.log shellspawn.log launchd-pid1.crash; do
            if [[ -f "$DPREFIX/private/var/log/$name" ]]; then
                printf '\nGuest diagnostic: %s\n' "$name"
                tail -c 32768 "$DPREFIX/private/var/log/$name" || true
            fi
        done
        timeout -s KILL 30 "$launcher" shutdown </dev/null \
            >"$work/logs/shutdown.log" 2>&1 || shutdown_status=$?
        cat "$work/logs/shutdown.log"
        (( shutdown_status == 0 )) || status=1
    fi
    assert_stopped || survivor_status=$?
    if (( shutdown_status == 0 && survivor_status == 0 )) && release_indexed_start; then
        printf 'runtime_stopped=true\n' >>"$GITHUB_OUTPUT"
    else
        status=1
    fi
    if [[ -e "$work/host-private" && $(stat -c '%u:%g:%a' "$work/host-private") != 0:0:400 ]]; then
        printf 'Host boundary fixture ownership or mode changed\n' >&2
        status=1
    fi
    printf '%s\n' "$status" >"$SUDO_DARLING_EXPERIMENT/results/privilege-contracts.status"
    exit "$status"
}
trap cleanup EXIT
assert_stopped

ln -s "$DARLING_ROOT/Library/Developer/DarlingCLT/usr/bin/ld" "$work/build/toolchain/ld"
# A single strict-POSIX object supplies the installed-group reader to the
# privilege and fork fixtures. The Darwin-extension callers must not compile
# that translation unit with their own feature macros.
BUILD_DIR="$work/build" "$recipe/darling-clang" -std=c11 -Wall -Wextra -Werror \
    -c "$recipe/credential-boundaries/installed-groups.c" -o "$work/bin/installed-groups.o"
BUILD_DIR="$work/build" "$recipe/darling-clang" -std=c11 -D_DARWIN_C_SOURCE -Wall -Wextra -Werror \
    "$contracts/guest-privileges.c" "$work/bin/installed-groups.o" -Wl,-syslibroot,"$DARLING_ROOT" \
    -o "$work/bin/guest-privileges"
"$SIGNER" "$work/bin/guest-privileges"
BUILD_DIR="$work/build" "$recipe/darling-clang" -std=c11 -Wall -Wextra -Werror \
    "$recipe/file-identity/file-identity.c" -Wl,-syslibroot,"$DARLING_ROOT" \
    -o "$work/bin/file-identity"
"$SIGNER" "$work/bin/file-identity"
cc -std=c11 -Wall -Wextra -Werror "$contracts/native-credentials.c" \
    -o "$work/bin/native-credentials"
chmod 0755 "$work/bin/native-credentials"
"$work/bin/native-credentials" "$host_uid" "$host_gid"
file "$work/bin/guest-privileges" "$work/bin/file-identity" "$work/bin/native-credentials"

sudo -n install -d -o 0 -g 0 -m 0755 "$DARLING_ROOT$guest_dir"
for entry in normal:0755 setuid:4755 setgid:2755 setid:6755; do
    name=${entry%%:*}
    mode=${entry#*:}
    sudo -n install -o 0 -g 0 -m "$mode" "$work/bin/guest-privileges" "$DARLING_ROOT$guest_dir/$name"
    cmp "$work/bin/guest-privileges" "$DARLING_ROOT$guest_dir/$name"
done
sudo -n install -o 0 -g 0 -m 0755 "$work/bin/file-identity" "$DARLING_ROOT$guest_dir/file-identity"
cmp "$work/bin/file-identity" "$DARLING_ROOT$guest_dir/file-identity"
printf 'Guest privilege regression fixture.\n' >"$work/fixture-content"
sudo -n install -o 0 -g 0 -m 0400 "$work/fixture-content" "$DARLING_ROOT$guest_dir/private"
sudo -n install -o 0 -g 0 -m 0400 "$work/fixture-content" "$work/host-private"
python3 - "$DARLING_ROOT$guest_dir" "$work" <<'PY'
from pathlib import Path
import stat
import sys
guest, work = map(Path, sys.argv[1:])
for name, mode in [('normal', 0o755), ('setuid', 0o4755), ('setgid', 0o2755), ('setid', 0o6755), ('file-identity', 0o755), ('private', 0o400)]:
    path = guest / name
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or (st.st_uid, st.st_gid, stat.S_IMODE(st.st_mode)) != (0, 0, mode):
        raise SystemExit(f'Invalid guest fixture: {path}')
    if name != 'private' and path.read_bytes()[:4] != b'\xcf\xfa\xed\xfe':
        raise SystemExit(f'Guest fixture is not x86_64 Mach-O: {path}')
    print(f'Guest fixture: {path} native={st.st_uid}:{st.st_gid}:{stat.S_IMODE(st.st_mode):o}')
host = (work / 'host-private').lstat()
if not stat.S_ISREG(host.st_mode) or (host.st_uid, host.st_gid, stat.S_IMODE(host.st_mode)) != (0, 0, 0o400):
    raise SystemExit('Invalid native host boundary fixture')
native = work / 'bin/native-credentials'
if native.read_bytes()[:4] != b'\x7fELF' or stat.S_IMODE(native.stat().st_mode) != 0o755:
    raise SystemExit('Native helper must be an ordinary ELF executable with mode 0755')
PY
# Keep an IPC build/staging failure separate from the remaining diagnostics.
# Every step must explicitly propagate failure because this function is called
# in a conditional context, where bash does not apply errexit.
prepare_ipc() {
    local name
    source "$recipe/ordinary-ipc/build.sh" || return
    build_ordinary_ipc "$work/build" "$DARLING_ROOT" "$work/bin" || return
    for name in mach-ipc-contract mach-portsets mach-ool-descriptors; do
        sudo -n install -o 0 -g 0 -m 0755 "$work/bin/$name" "$DARLING_ROOT$guest_dir/$name" || return
        cmp "$work/bin/$name" "$DARLING_ROOT$guest_dir/$name" || return
        file "$work/bin/$name" || return
    done
    python3 - "$DARLING_ROOT$guest_dir" <<'PY'
from pathlib import Path
import stat
import sys
for name in ('mach-ipc-contract', 'mach-portsets', 'mach-ool-descriptors'):
    path = Path(sys.argv[1]) / name
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or (st.st_uid, st.st_gid, stat.S_IMODE(st.st_mode)) != (0, 0, 0o755):
        raise SystemExit(f'Invalid ordinary IPC fixture: {path}')
    if path.read_bytes()[:4] != b'\xcf\xfa\xed\xfe':
        raise SystemExit(f'IPC fixture is not x86_64 Mach-O: {path}')
    print(f'Guest IPC fixture: {path} native=0:0:755')
PY
}
ipc_status=0
prepare_ipc >"$work/logs/ordinary-ipc-build.log" 2>&1 || ipc_status=$?
cat "$work/logs/ordinary-ipc-build.log"
printf '%s\n' "$ipc_status" >"$SUDO_DARLING_EXPERIMENT/results/ordinary-ipc.status"

# Supplementary groups have an independent preparation/result path. A missing
# root transition or a group fixture failure must not hide the other suites.
# Capture native getgroups(), rather than id(1)'s combined primary/group list.
host_groups=
prepare_groups() {
    local entry name mode
    [[ ! -e "$DARLING_ROOT$group_guest_dir" && ! -L "$DARLING_ROOT$group_guest_dir" ]] || return 1
    host_groups=$(python3 -c 'import os; print(",".join(map(str, os.getgroups())) or "none")') || return
    printf 'Invoking native supplementary groups: %s\n' "$host_groups" || return
    # The shared helper was already checked above as ordinary mode-0755 ELF.
    # Its optional third argument checks the native supplementary list as well.
    "$work/bin/native-credentials" "$host_uid" "$host_gid" "$host_groups" || return
    BUILD_DIR="$work/build" "$recipe/darling-clang" -std=c11 \
        -U_DARWIN_C_SOURCE -U_DARWIN_UNLIMITED_GETGROUPS -Wall -Wextra -Werror \
        "$recipe/groups/guest-groups.c" -Wl,-syslibroot,"$DARLING_ROOT" \
        -o "$work/bin/guest-groups" || return
    "$SIGNER" "$work/bin/guest-groups" || return
    file "$work/bin/guest-groups" || return
    sudo -n install -d -o 0 -g 0 -m 0755 "$DARLING_ROOT$group_guest_dir" || return
    for entry in normal:0755 setuid:4755 setgid:2755 setid:6755; do
        name=${entry%%:*}
        mode=${entry#*:}
        sudo -n install -o 0 -g 0 -m "$mode" "$work/bin/guest-groups" "$DARLING_ROOT$group_guest_dir/$name" || return
        cmp "$work/bin/guest-groups" "$DARLING_ROOT$group_guest_dir/$name" || return
    done
    python3 - "$DARLING_ROOT$group_guest_dir" <<'PY'
from pathlib import Path
import stat
import sys
for name, mode in [('normal', 0o755), ('setuid', 0o4755), ('setgid', 0o2755), ('setid', 0o6755)]:
    path = Path(sys.argv[1]) / name
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or (st.st_uid, st.st_gid, stat.S_IMODE(st.st_mode)) != (0, 0, mode):
        raise SystemExit(f'Invalid guest group fixture: {path}')
    if path.read_bytes()[:4] != b'\xcf\xfa\xed\xfe':
        raise SystemExit(f'Group fixture is not x86_64 Mach-O: {path}')
    print(f'Guest group fixture: {path} native={st.st_uid}:{st.st_gid}:{mode:o}')
PY
}
group_status=0
prepare_groups >"$work/logs/groups-build.log" 2>&1 || group_status=$?
cat "$work/logs/groups-build.log"
printf '%s\n' "$group_status" >"$SUDO_DARLING_EXPERIMENT/results/groups-build.status"
if (( group_status == 0 )); then
    printf 'not-run\n' >"$SUDO_DARLING_EXPERIMENT/results/groups.status"
else
    printf '%s\n' "$group_status" >"$SUDO_DARLING_EXPERIMENT/results/groups.status"
fi
for phase in configure discovery ctest; do
    printf 'not-run\n' >"$SUDO_DARLING_EXPERIMENT/results/groups-$phase.status"
done

# The same public paired-ID fixture used for native observations is a separate
# guest gate. Its saved-ID output stays observation-only; no runtime rule is
# inferred from it. A real set-ID invocation is required before its cases run.
prepare_pairs() {
    BUILD_DIR="$work/build" "$recipe/darling-clang" -std=c11 -D_DARWIN_C_SOURCE \
        -Wall -Wextra -Werror \
        "$DARLING_SRC/tools/darwin-credential-contracts/credential-pairs.c" \
        -Wl,-syslibroot,"$DARLING_ROOT" -o "$work/bin/credential-pairs" || return
    "$SIGNER" "$work/bin/credential-pairs" || return
    sudo -n install -o 0 -g 0 -m 6755 "$work/bin/credential-pairs" \
        "$DARLING_ROOT$guest_dir/credential-pairs" || return
    cmp "$work/bin/credential-pairs" "$DARLING_ROOT$guest_dir/credential-pairs" || return
    [[ $(stat -c '%u:%g:%a' "$DARLING_ROOT$guest_dir/credential-pairs") == 0:0:6755 ]] || return
    file "$work/bin/credential-pairs"
}
pair_status=0
prepare_pairs >"$work/logs/credential-pairs-build.log" 2>&1 || pair_status=$?
cat "$work/logs/credential-pairs-build.log"
printf '%s\n' "$pair_status" >"$SUDO_DARLING_EXPERIMENT/results/credential-pairs-build.status"
printf 'not-run\n' >"$SUDO_DARLING_EXPERIMENT/results/credential-pairs.status"

# Preserve the reviewed uncertainty separately from actual guest outcomes.
# Exit 2 is the documented unresolved review, never a successful runtime gate.
review_status=0
python3 "$recipe/credential-pairs/review.py" --source-root "$DARLING_SRC" \
    --source-sha "$GITHUB_SHA" >"$work/results/credential-saved-id-review.json" \
    2>"$work/logs/credential-saved-id-review.log" || review_status=$?
cat "$work/results/credential-saved-id-review.json" "$work/logs/credential-saved-id-review.log"
printf '%s\n' "$review_status" >"$SUDO_DARLING_EXPERIMENT/results/credential-saved-id-review.status"

# The subsequent user-approved development decision is a separate record.
# It preserves the historical unresolved review and never supplies guest XML.
saved_decision_status=0
python3 -I "$recipe/credential-saved-ids/decision.py" --source-root "$DARLING_SRC" \
    --source-sha "$GITHUB_SHA" >"$work/results/credential-saved-id-decision.json" \
    2>"$work/logs/credential-saved-id-decision.log" || saved_decision_status=$?
cat "$work/results/credential-saved-id-decision.json" "$work/logs/credential-saved-id-decision.log"
printf '%s\n' "$saved_decision_status" >"$SUDO_DARLING_EXPERIMENT/results/credential-saved-id-decision.status"

observe_saved_ids() {
    python3 -I "$recipe/credential-saved-ids/inputs.py" \
        --source-sha "$GITHUB_SHA" --runtime-receipt "$SUDO_DARLING_EXPERIMENT/runtime-inputs.json" \
        --decision-receipt "$work/results/credential-saved-id-decision.json" \
        --built "$work/bin/credential-saved-ids" \
        --installed "$DARLING_ROOT$guest_dir/credential-saved-ids"
}
prepare_saved_ids() {
    (( saved_decision_status == 0 )) || return 1
    BUILD_DIR="$work/build" "$recipe/darling-clang" -std=c11 -D_DARWIN_C_SOURCE \
        -Wall -Wextra -Werror "$recipe/credential-saved-ids/credential-saved-ids.c" \
        -Wl,-syslibroot,"$DARLING_ROOT" -o "$work/bin/credential-saved-ids" || return
    "$SIGNER" "$work/bin/credential-saved-ids" || return
    sudo -n install -o 0 -g 0 -m 6755 "$work/bin/credential-saved-ids" \
        "$DARLING_ROOT$guest_dir/credential-saved-ids" || return
    observe_saved_ids >"$work/results/credential-saved-ids-before.json"
}
saved_status=0
prepare_saved_ids >"$work/logs/credential-saved-ids-build.log" 2>&1 || saved_status=$?
cat "$work/logs/credential-saved-ids-build.log"
printf '%s\n' "$saved_status" >"$SUDO_DARLING_EXPERIMENT/results/credential-saved-ids-build.status"
printf 'not-run\n' >"$SUDO_DARLING_EXPERIMENT/results/credential-saved-ids.status"

# Thread visibility, fork activation and exec completion use an independent
# public-contract fixture. Never mix the synthetic host controls into this build.
completion_guest_dir=/opt/darling-credential-completion
write_completion_invalid_image() {
    # Four or more binary bytes with no recognised executable magic. Printable
    # text enters the selected exec path's shell fallback instead of returning.
    printf '\000\001\002\003\004\005\006\007' >"$1"
}
prepare_completion() {
    local entry name mode
    [[ ! -e "$DARLING_ROOT$completion_guest_dir" && ! -L "$DARLING_ROOT$completion_guest_dir" ]] || return 1
    BUILD_DIR="$work/build" "$recipe/darling-clang" -std=c11 -D_DARWIN_C_SOURCE \
        -Wall -Wextra -Werror \
        "$recipe/credential-completion/credential-completion.c" \
        -Wl,-syslibroot,"$DARLING_ROOT" -o "$work/bin/credential-completion" || return
    "$SIGNER" "$work/bin/credential-completion" || return
    sudo -n install -d -o 0 -g 0 -m 0755 "$DARLING_ROOT$completion_guest_dir" || return
    for entry in ordinary:0755 privileged:6755; do
        name=${entry%%:*}
        mode=${entry#*:}
        sudo -n install -o 0 -g 0 -m "$mode" "$work/bin/credential-completion" \
            "$DARLING_ROOT$completion_guest_dir/$name" || return
        cmp "$work/bin/credential-completion" "$DARLING_ROOT$completion_guest_dir/$name" || return
    done
    write_completion_invalid_image "$work/invalid-image" || return
    sudo -n install -o 0 -g 0 -m 6755 "$work/invalid-image" \
        "$DARLING_ROOT$completion_guest_dir/invalid" || return
    cmp "$work/invalid-image" "$DARLING_ROOT$completion_guest_dir/invalid" || return
    [[ $(stat -c '%u:%g:%a' "$DARLING_ROOT$completion_guest_dir/ordinary") == 0:0:755 ]] || return
    [[ $(stat -c '%u:%g:%a' "$DARLING_ROOT$completion_guest_dir/privileged") == 0:0:6755 ]] || return
    [[ $(stat -c '%u:%g:%a' "$DARLING_ROOT$completion_guest_dir/invalid") == 0:0:6755 ]] || return
    file "$work/bin/credential-completion"
}
completion_status=0
prepare_completion >"$work/logs/credential-completion-build.log" 2>&1 || completion_status=$?
cat "$work/logs/credential-completion-build.log"
printf '%s\n' "$completion_status" >"$SUDO_DARLING_EXPERIMENT/results/credential-completion-build.status"
printf 'not-run\n' >"$SUDO_DARLING_EXPERIMENT/results/credential-completion.status"

# An external fixture-only controller orders the actual native fork boundary.
# Its partial fork evidence does not supply the separate two-case fork/exec gate.
fork_boundary_guest_dir=/opt/darling-credential-boundaries
prepare_fork_boundary() {
    [[ ! -e "$DARLING_ROOT$fork_boundary_guest_dir" && ! -L "$DARLING_ROOT$fork_boundary_guest_dir" ]] || return 1
    BUILD_DIR="$work/build" "$recipe/darling-clang" -std=c11 -Wall -Wextra -Werror \
        "$recipe/credential-boundaries/fork-boundary.c" \
        "$work/bin/installed-groups.o" \
        -Wl,-syslibroot,"$DARLING_ROOT" -o "$work/bin/fork-boundary" || return
    "$SIGNER" "$work/bin/fork-boundary" || return
    sudo -n install -d -o 0 -g 0 -m 0755 "$DARLING_ROOT$fork_boundary_guest_dir" || return
    sudo -n install -o 0 -g 0 -m 6755 "$work/bin/fork-boundary" \
        "$DARLING_ROOT$fork_boundary_guest_dir/fork-boundary" || return
    cmp "$work/bin/fork-boundary" "$DARLING_ROOT$fork_boundary_guest_dir/fork-boundary" || return
    [[ $(stat -c '%u:%g:%a' "$DARLING_ROOT$fork_boundary_guest_dir/fork-boundary") == 0:0:6755 ]] || return
    file "$work/bin/fork-boundary"
}
fork_boundary_build_status=0
prepare_fork_boundary >"$work/logs/credential-fork-boundary-build.log" 2>&1 || fork_boundary_build_status=$?
cat "$work/logs/credential-fork-boundary-build.log"
printf '%s\n' "$fork_boundary_build_status" >"$SUDO_DARLING_EXPERIMENT/results/credential-fork-boundary-build.status"
printf 'not-run\n' >"$SUDO_DARLING_EXPERIMENT/results/credential-fork-boundary.status"

# Persistent guest metadata is checked by an ordinary image across a real
# stop/restart. A separate lower file must copy up without changing the runtime.
prepare_ownership() {
    [[ ! -e "$DARLING_ROOT$ownership_probe_dir" && ! -L "$DARLING_ROOT$ownership_probe_dir" ]] || return 1
    [[ ! -e "$DARLING_ROOT$ownership_guest_dir" && ! -L "$DARLING_ROOT$ownership_guest_dir" ]] || return 1
    BUILD_DIR="$work/build" "$recipe/darling-clang" -std=c11 -Wall -Wextra -Werror \
        "$recipe/ownership-persistence/ownership-persistence.c" \
        "$recipe/policy/legacy-stat.c" \
        -Wl,-syslibroot,"$DARLING_ROOT" -o "$work/bin/ownership-persistence" || return
    "$SIGNER" "$work/bin/ownership-persistence" || return
    sudo -n install -d -o 0 -g 0 -m 0755 "$DARLING_ROOT$ownership_guest_dir" || return
    sudo -n install -d -o 0 -g 0 -m 0755 "$DARLING_ROOT$ownership_probe_dir" || return
    sudo -n install -o 0 -g 0 -m 0755 "$work/bin/ownership-persistence" \
        "$DARLING_ROOT$ownership_probe_dir/ownership-persistence" || return
    cmp "$work/bin/ownership-persistence" "$DARLING_ROOT$ownership_probe_dir/ownership-persistence" || return
    [[ $(stat -c '%u:%g:%a' "$DARLING_ROOT$ownership_probe_dir/ownership-persistence") == 0:0:755 ]] || return
    printf 'Darling copy-up lower payload.\n' >"$work/copy-up-lower" || return
    sudo -n install -o 0 -g 0 -m 0666 "$work/copy-up-lower" \
        "$DARLING_ROOT$ownership_guest_dir/lower" || return
    python3 "$recipe/ownership-persistence/backing.py" snapshot \
        --runtime-root "$DARLING_ROOT" --guest-file "$ownership_guest_dir/lower" \
        >"$work/results/ownership-lower-before.json" || return
    # This separate inert parent permits ordinary rename by directory mode.
    # Its two lower names must already be hard links before guest startup.
    sudo -n install -d -o 0 -g 0 -m 0777 "$DARLING_ROOT$ownership_guest_dir/links" || return
    sudo -n install -o 0 -g 0 -m 0666 "$work/copy-up-lower" \
        "$DARLING_ROOT$ownership_guest_dir/links/source" || return
    sudo -n ln -- "$DARLING_ROOT$ownership_guest_dir/links/source" \
        "$DARLING_ROOT$ownership_guest_dir/links/alias" || return
    python3 "$recipe/ownership-persistence/backing.py" snapshot-links \
        --runtime-root "$DARLING_ROOT" --guest-file "$ownership_guest_dir/links" \
        >"$work/results/ownership-links-lower-before.json" || return
    file "$work/bin/ownership-persistence" || return
    cat "$work/results/ownership-lower-before.json"
    cat "$work/results/ownership-links-lower-before.json"
}
ownership_build_status=0
prepare_ownership >"$work/logs/ownership-build.log" 2>&1 || ownership_build_status=$?
cat "$work/logs/ownership-build.log"
printf '%s\n' "$ownership_build_status" >"$SUDO_DARLING_EXPERIMENT/results/ownership-build.status"
printf 'not-run\n' >"$SUDO_DARLING_EXPERIMENT/results/ownership-persistence.status"

# Query-format coverage runs as an ordinary user, independently of the later
# ownership and privilege assertions. Keep preparation failures visible too.
prepare_attributes() {
    local name=getattrlist-basic-metadata
    BUILD_DIR="$work/build" "$recipe/darling-clang" -std=c11 -D_DARWIN_C_SOURCE -Wall -Wextra -Werror \
        "$DARLING_SRC/src/external/xnu/darling/tests/$name.c" \
        -Wl,-syslibroot,"$DARLING_ROOT" -o "$work/bin/$name" || return
    "$SIGNER" "$work/bin/$name" || return
    sudo -n install -o 0 -g 0 -m 0755 "$work/bin/$name" "$DARLING_ROOT$guest_dir/$name" || return
    cmp "$work/bin/$name" "$DARLING_ROOT$guest_dir/$name" || return
    file "$work/bin/$name" || return
    python3 - "$DARLING_ROOT$guest_dir/$name" <<'PY'
from pathlib import Path
import stat
import sys
path = Path(sys.argv[1])
st = path.lstat()
if not stat.S_ISREG(st.st_mode) or (st.st_uid, st.st_gid, stat.S_IMODE(st.st_mode)) != (0, 0, 0o755):
    raise SystemExit(f'Invalid ordinary attribute fixture: {path}')
if path.read_bytes()[:4] != b'\xcf\xfa\xed\xfe':
    raise SystemExit(f'Attribute fixture is not x86_64 Mach-O: {path}')
print(f'Guest attribute fixture: {path} native=0:0:755')
PY
}
attribute_status=0
prepare_attributes >"$work/logs/attributes-build.log" 2>&1 || attribute_status=$?
cat "$work/logs/attributes-build.log"
printf '%s\n' "$attribute_status" >"$SUDO_DARLING_EXPERIMENT/results/attributes-build.status"
if (( attribute_status == 0 )); then
    printf 'not-run\n' >"$SUDO_DARLING_EXPERIMENT/results/attributes.status"
else
    printf '%s\n' "$attribute_status" >"$SUDO_DARLING_EXPERIMENT/results/attributes.status"
fi
for phase in configure discovery ctest; do
    printf 'not-run\n' >"$SUDO_DARLING_EXPERIMENT/results/attributes-$phase.status"
done

# Prefix lifecycle has its own fresh/restarted prefix and cannot inherit a pass
# from the ownership suite's separate preparation or cleanup. It runs in this
# primitives invocation before any output is sealed.
prepare_lifecycle() {
    local lifecycle_guest_dir=/opt/darling-lifecycle-contracts
    [[ ! -e "$DARLING_ROOT$lifecycle_guest_dir" && ! -L "$DARLING_ROOT$lifecycle_guest_dir" ]] || return 1
    BUILD_DIR="$work/build" "$recipe/darling-clang" -std=c11 -D_DARWIN_C_SOURCE -Wall -Wextra -Werror \
        "$recipe/lifecycle/probe.c" -Wl,-syslibroot,"$DARLING_ROOT" \
        -o "$work/bin/lifecycle-probe" || return
    "$SIGNER" "$work/bin/lifecycle-probe" || return
    cc -std=gnu11 -D_GNU_SOURCE -Wall -Wextra -Werror -I"$DARLING_SRC/src/startup" \
        "$recipe/lifecycle/observe-mode.c" "$DARLING_SRC/src/startup/launcher-server.c" \
        -o "$work/bin/lifecycle-mode" || return
    chmod 0755 "$work/bin/lifecycle-mode" || return
    sudo -n install -d -o 0 -g 0 -m 0755 "$DARLING_ROOT$lifecycle_guest_dir" || return
    sudo -n install -o 0 -g 0 -m 0755 "$work/bin/lifecycle-probe" "$DARLING_ROOT$lifecycle_guest_dir/probe" || return
    cmp "$work/bin/lifecycle-probe" "$DARLING_ROOT$lifecycle_guest_dir/probe" || return
    file "$work/bin/lifecycle-probe" "$work/bin/lifecycle-mode" || return
}
lifecycle_status=0
prepare_lifecycle >"$work/logs/lifecycle-build.log" 2>&1 || lifecycle_status=$?
cat "$work/logs/lifecycle-build.log"
printf '%s\n' "$lifecycle_status" >"$SUDO_DARLING_EXPERIMENT/results/lifecycle-build.status"
sha256sum "$work/bin/"* >"$work/results/probes.sha256"
cat "$work/results/probes.sha256"

if (( lifecycle_status == 0 )); then
    python3 "$recipe/lifecycle/run.py" --work "$SUDO_DARLING_EXPERIMENT" \
        --root "$DARLING_ROOT" --launcher "$launcher" --observer "$work/bin/lifecycle-mode" \
        --source-sha "$GITHUB_SHA" --run-id "$GITHUB_RUN_ID:$GITHUB_RUN_ATTEMPT" \
        >"$work/logs/lifecycle.log" 2>&1 || lifecycle_status=$?
    cat "$work/logs/lifecycle.log"
fi
printf '%s\n' "$lifecycle_status" >"$SUDO_DARLING_EXPERIMENT/results/lifecycle.status"
# No later guest startup follows an unverified lifecycle stop, even if a failed
# lifecycle result has already been written.
assert_stopped

if [[ ${INDEXED_FIRST_START:-false} == true ]]; then
    prepare_indexed_start
fi

observe_initial_ownership_parent() {
    # These read-only native diagnostics distinguish initial prefix creation
    # from later contract operations. They do not fill any guest gate.
    (( ownership_build_status == 0 )) || return 0
    printf 'COPY_UP_PARENT_AT %s\n' "$1"
    python3 "$recipe/ownership-persistence/backing.py" observe-parent \
        --runtime-root "$DARLING_ROOT" --prefix "$DPREFIX" \
        --guest-file "$ownership_guest_dir/links" ||
        printf 'COPY_UP_PARENT_AT %s unavailable\n' "$1"
}
observe_initial_ownership_parent before-first-start
started=true
"$contracts/run-contract.sh" "$launcher" /usr/bin/id >"$work/logs/startup.log" 2>&1 || {
    status=$?
    cat "$work/logs/startup.log"
    exit "$status"
}
cat "$work/logs/startup.log"
observe_initial_ownership_parent after-first-start
# Observe the ordinary guest's exact view before invoking the credential
# matrix. The native preflight above already checked these installed modes.
# A missing or mismatched observation is diagnostic only; independent
# credential and ownership tests always run with their original expectations.
if python3 -I -B "$recipe/credential-entry-metadata.py" paths \
    >"$work/results/credential-entry-paths.txt" &&
    mapfile -t entry_paths <"$work/results/credential-entry-paths.txt" &&
    (( ${#entry_paths[@]} != 0 )); then
    entry_stat_status=0
    "$contracts/run-contract.sh" "$launcher" /usr/bin/stat -f '%u:%g:%p %N' \
        "${entry_paths[@]}" >"$work/logs/credential-entry-stat.log" \
        2>"$work/logs/credential-entry-stat-stderr.log" || entry_stat_status=$?
    if python3 -I -B "$recipe/credential-entry-metadata.py" report \
        --stat-output "$work/logs/credential-entry-stat.log" \
        --exit-status "$entry_stat_status" >"$work/results/credential-entry-metadata.json"; then
        cat "$work/results/credential-entry-metadata.json"
    else
        printf 'Credential entry metadata diagnostic could not be produced\n'
    fi
fi
# These public-API cases also run on a server that declines shared queues.
# Record their result independently and continue even if configuration or
# execution fails, so later filesystem and privilege gaps remain visible.
if (( ipc_status == 0 )); then
    if cmake -S "$recipe/ordinary-ipc" -B "$work/ipc-ctest" \
        -DGUEST_RUNNER="$contracts/run-contract.sh;$launcher" -DGUEST_IPC_DIR="$guest_dir" \
        >"$work/logs/ordinary-ipc-configure.log" 2>&1; then
        ctest --test-dir "$work/ipc-ctest" -N || ipc_status=$?
        ctest --test-dir "$work/ipc-ctest" --output-on-failure --no-tests=error \
            --output-junit "$work/results/ordinary-ipc.xml" >"$work/logs/ordinary-ipc.log" 2>&1 || ipc_status=$?
        cat "$work/logs/ordinary-ipc.log"
    else
        ipc_status=$?
    fi
    cat "$work/logs/ordinary-ipc-configure.log"
fi
printf '%s\n' "$ipc_status" >"$SUDO_DARLING_EXPERIMENT/results/ordinary-ipc.status"

if (( attribute_status == 0 )); then
    attribute_configure_status=0
    cmake -S "$recipe/file-attributes" -B "$work/attribute-ctest" \
        -DGUEST_RUNNER="$contracts/run-contract.sh;$launcher" \
        -DGUEST_GETATTRLIST_BINARY="$guest_dir/getattrlist-basic-metadata" \
        >"$work/logs/attributes-configure.log" 2>&1 || attribute_configure_status=$?
    cat "$work/logs/attributes-configure.log"
    printf '%s\n' "$attribute_configure_status" >"$SUDO_DARLING_EXPERIMENT/results/attributes-configure.status"
    if (( attribute_configure_status == 0 )); then
        attribute_discovery_status=0
        ctest --test-dir "$work/attribute-ctest" -N >"$work/logs/attributes-discovery.log" 2>&1 || attribute_discovery_status=$?
        cat "$work/logs/attributes-discovery.log"
        printf '%s\n' "$attribute_discovery_status" >"$SUDO_DARLING_EXPERIMENT/results/attributes-discovery.status"
        attribute_ctest_status=0
        ctest --test-dir "$work/attribute-ctest" --verbose --output-on-failure --no-tests=error \
            --output-junit "$work/results/attributes.xml" >"$work/logs/attributes-ctest.log" 2>&1 || attribute_ctest_status=$?
        cat "$work/logs/attributes-ctest.log"
        printf '%s\n' "$attribute_ctest_status" >"$SUDO_DARLING_EXPERIMENT/results/attributes-ctest.status"
        (( attribute_discovery_status == 0 && attribute_ctest_status == 0 )) || attribute_status=1
    else
        attribute_status=$attribute_configure_status
    fi
fi
printf '%s\n' "$attribute_status" >"$SUDO_DARLING_EXPERIMENT/results/attributes.status"

if (( group_status == 0 )); then
    group_configure_status=0
    cmake -S "$recipe/groups" -B "$work/group-ctest" \
        -DGUEST_RUNNER="$contracts/run-contract.sh;$launcher" \
        -DGUEST_GROUP_PROBE_DIR="$group_guest_dir" \
        -DGUEST_REAL_UID="$host_uid" -DGUEST_REAL_GID="$host_gid" \
        -DNATIVE_CREDENTIAL_HELPER="/Volumes/SystemRoot$work/bin/native-credentials" \
        -DHOST_UID="$host_uid" -DHOST_GID="$host_gid" -DHOST_GROUPS="$host_groups" \
        >"$work/logs/groups-configure.log" 2>&1 || group_configure_status=$?
    cat "$work/logs/groups-configure.log"
    printf '%s\n' "$group_configure_status" >"$SUDO_DARLING_EXPERIMENT/results/groups-configure.status"
    if (( group_configure_status == 0 )); then
        group_discovery_status=0
        ctest --test-dir "$work/group-ctest" -N >"$work/logs/groups-discovery.log" 2>&1 || group_discovery_status=$?
        cat "$work/logs/groups-discovery.log"
        printf '%s\n' "$group_discovery_status" >"$SUDO_DARLING_EXPERIMENT/results/groups-discovery.status"
        group_ctest_status=0
        ctest --test-dir "$work/group-ctest" --verbose --output-on-failure --no-tests=error \
            --output-junit "$work/results/groups.xml" >"$work/logs/groups-ctest.log" 2>&1 || group_ctest_status=$?
        cat "$work/logs/groups-ctest.log"
        printf '%s\n' "$group_ctest_status" >"$SUDO_DARLING_EXPERIMENT/results/groups-ctest.status"
        (( group_discovery_status == 0 && group_ctest_status == 0 )) || group_status=1
    else
        group_status=$group_configure_status
    fi
fi
printf '%s\n' "$group_status" >"$SUDO_DARLING_EXPERIMENT/results/groups.status"

if (( pair_status == 0 )); then
    cmake -S "$recipe/credential-pairs" -B "$work/pair-ctest" \
        -DGUEST_RUNNER="$contracts/run-contract.sh;$launcher" \
        -DGUEST_PAIR_FIXTURE="$guest_dir/credential-pairs" \
        -DGUEST_REAL_UID="$host_uid" -DGUEST_REAL_GID="$host_gid" \
        >"$work/logs/credential-pairs-configure.log" 2>&1 || pair_status=$?
    cat "$work/logs/credential-pairs-configure.log"
    if (( pair_status == 0 )); then
        ctest --test-dir "$work/pair-ctest" --verbose --output-on-failure --no-tests=error \
            --output-junit "$work/results/credential-pairs.xml" \
            >"$work/logs/credential-pairs.log" 2>&1 || pair_status=$?
        cat "$work/logs/credential-pairs.log"
    fi
fi
printf '%s\n' "$pair_status" >"$SUDO_DARLING_EXPERIMENT/results/credential-pairs.status"

if (( saved_status == 0 )); then
    cmake -S "$recipe/credential-saved-ids" -B "$work/saved-id-ctest" \
        -DGUEST_RUNNER="$contracts/run-contract.sh;$launcher" \
        -DGUEST_SAVED_ID_FIXTURE="$guest_dir/credential-saved-ids" \
        -DGUEST_REAL_UID="$host_uid" -DGUEST_REAL_GID="$host_gid" \
        >"$work/logs/credential-saved-ids-configure.log" 2>&1 || saved_status=$?
    cat "$work/logs/credential-saved-ids-configure.log"
    if (( saved_status == 0 )); then
        ctest --test-dir "$work/saved-id-ctest" --verbose --output-on-failure --no-tests=error \
            --output-junit "$work/results/credential-saved-ids.xml" \
            >"$work/logs/credential-saved-ids.log" 2>&1 || saved_status=$?
        cat "$work/logs/credential-saved-ids.log"
    fi
    # Retain the after observation even when the guest test itself fails.
    observe_saved_ids >"$work/results/credential-saved-ids-after.json" \
        2>"$work/logs/credential-saved-ids-after.log" || saved_status=1
    cat "$work/logs/credential-saved-ids-after.log"
    cmp "$work/results/credential-saved-ids-before.json" \
        "$work/results/credential-saved-ids-after.json" || saved_status=1
fi
printf '%s\n' "$saved_status" >"$SUDO_DARLING_EXPERIMENT/results/credential-saved-ids.status"

if (( completion_status == 0 )); then
    cmake -S "$recipe/credential-completion" -B "$work/completion-ctest" \
        -DGUEST_RUNNER="$contracts/run-contract.sh;$launcher" \
        -DGUEST_CREDENTIAL_DIR="$completion_guest_dir" \
        -DGUEST_REAL_UID="$host_uid" -DGUEST_REAL_GID="$host_gid" \
        >"$work/logs/credential-completion-configure.log" 2>&1 || completion_status=$?
    cat "$work/logs/credential-completion-configure.log"
    if (( completion_status == 0 )); then
        ctest --test-dir "$work/completion-ctest" --verbose --output-on-failure --no-tests=error \
            --output-junit "$work/results/credential-completion.xml" \
            >"$work/logs/credential-completion.log" 2>&1 || completion_status=$?
        cat "$work/logs/credential-completion.log"
    fi
fi
printf '%s\n' "$completion_status" >"$SUDO_DARLING_EXPERIMENT/results/credential-completion.status"
fork_boundary_status=$fork_boundary_build_status
if (( fork_boundary_status == 0 )); then
    # The controller launches only this signed fixture as the exact ordinary
    # native caller, verifies its identity before attachment, and owns bounded
    # detach/reap cleanup. It neither traces nor starts the launcher as root.
    # Re-read the caller's installed groups independently of the group suite's
    # build outcome, so unrelated preparation cannot change this launch input.
    fork_boundary_groups=$(python3 -c 'import os; print(",".join(map(str, os.getgroups())) or "none")') || fork_boundary_status=$?
    if (( fork_boundary_status == 0 )); then
        sudo -n python3 "$recipe/credential-boundaries/run.py" \
        --work "$SUDO_DARLING_EXPERIMENT" --prefix "$DPREFIX" --runtime-prefix "$DARLING_PREFIX" \
        --image "$DARLING_ROOT$fork_boundary_guest_dir/fork-boundary" \
        --guest-image "$fork_boundary_guest_dir/fork-boundary" \
        --uid "$host_uid" --gid "$host_gid" --groups "$fork_boundary_groups" \
        --source-sha "$GITHUB_SHA" --input-manifest "$SUDO_DARLING_EXPERIMENT/runtime-inputs.json" \
        --report "$work/results/credential-fork-boundary.json" \
        --junit "$work/results/credential-fork-boundary.xml" \
        --log "$work/logs/credential-fork-boundary.log" \
        >"$work/logs/credential-fork-boundary-controller.log" 2>&1 || fork_boundary_status=$?
        cat "$work/logs/credential-fork-boundary-controller.log"
    fi
    for fork_boundary_output in "$work/results/credential-fork-boundary.json" "$work/logs/credential-fork-boundary.log"; do
        if [[ -f "$fork_boundary_output" ]]; then
            tail -c 32768 "$fork_boundary_output"
        fi
    done
fi
printf '%s\n' "$fork_boundary_status" >"$SUDO_DARLING_EXPERIMENT/results/credential-fork-boundary.status"
# This ordinary-user object test has its own CTest project and result. Continue
# to the privilege matrix on failure so both independent gaps remain visible.
cmake -S "$recipe/file-identity" -B "$work/file-ctest" \
    -DGUEST_RUNNER="$contracts/run-contract.sh;$launcher" \
    -DGUEST_FILE_IDENTITY_BINARY="$guest_dir/file-identity" -DGUEST_WORK_ROOT=/tmp
ctest --test-dir "$work/file-ctest" -N
file_status=0
ctest --test-dir "$work/file-ctest" --output-on-failure --no-tests=error \
    --output-junit "$work/results/file-identity.xml" >"$work/logs/file-identity.log" 2>&1 || file_status=$?
cat "$work/logs/file-identity.log"
printf '%s\n' "$file_status" >"$SUDO_DARLING_EXPERIMENT/results/file-identity.status"
cmake -S "$contracts" -B "$work/ctest" \
    -DGUEST_RUNNER="$contracts/run-contract.sh;$launcher" \
    -DGUEST_PROBE_DIR="$guest_dir" -DGUEST_PRIVATE_FILE="$guest_dir/private" \
    -DHOST_PRIVATE_FILE="/Volumes/SystemRoot$work/host-private" \
    -DNATIVE_CREDENTIAL_HELPER="/Volumes/SystemRoot$work/bin/native-credentials" \
    -DGUEST_REAL_UID="$host_uid" -DGUEST_REAL_GID="$host_gid" \
    -DHOST_UID="$host_uid" -DHOST_GID="$host_gid"
ctest --test-dir "$work/ctest" -N
status=0
ctest --test-dir "$work/ctest" --output-on-failure --no-tests=error \
    --output-junit "$work/results/ctest.xml" >"$work/logs/ctest.log" 2>&1 || status=$?
cat "$work/logs/ctest.log"
printf '%s\n' "$status" >"$SUDO_DARLING_EXPERIMENT/results/guest-privileges.status"

stop_ownership() {
    local label=$1 shutdown_status=0 survivor_status=0
    timeout -s KILL 30 "$launcher" shutdown </dev/null \
        >"$work/logs/ownership-stop-$label.log" 2>&1 || shutdown_status=$?
    cat "$work/logs/ownership-stop-$label.log" || return
    assert_stopped || survivor_status=$?
    if (( shutdown_status != 0 || survivor_status != 0 )); then
        printf '1\n' >"$SUDO_DARLING_EXPERIMENT/results/ownership-stop-$label.status"
        return 1
    fi
    started=false
    printf '0\n' >"$SUDO_DARLING_EXPERIMENT/results/ownership-stop-$label.status"
}

verify_ownership_backing() {
    local label=$1 result=0 links_result=0
    # Caller has just proved shutdown; no host-side prefix access while active.
    python3 "$recipe/ownership-persistence/backing.py" verify \
        --runtime-root "$DARLING_ROOT" --prefix "$DPREFIX" \
        --guest-file "$ownership_guest_dir/lower" \
        --receipt "$work/results/ownership-lower-before.json" \
        --selection "$work/results/ownership-mode-selection.json" \
        >"$work/results/ownership-backing-$label.json" \
        2>"$work/logs/ownership-backing-$label.log" || result=$?
    cat "$work/results/ownership-backing-$label.json" "$work/logs/ownership-backing-$label.log" || return
    printf '%s\n' "$result" >"$SUDO_DARLING_EXPERIMENT/results/ownership-backing-$label.status" || return
    python3 "$recipe/ownership-persistence/backing.py" verify-links \
        --runtime-root "$DARLING_ROOT" --prefix "$DPREFIX" \
        --guest-file "$ownership_guest_dir/links" \
        --receipt "$work/results/ownership-links-lower-before.json" \
        --selection "$work/results/ownership-links-selection.json" \
        --mode-selection "$work/results/ownership-mode-selection.json" \
        >"$work/results/ownership-links-backing-$label.json" \
        2>"$work/logs/ownership-links-backing-$label.log" || links_result=$?
    cat "$work/results/ownership-links-backing-$label.json" "$work/logs/ownership-links-backing-$label.log" || return
    printf '%s\n' "$links_result" >"$SUDO_DARLING_EXPERIMENT/results/ownership-links-backing-$label.status" || return
    (( result == 0 && links_result == 0 ))
}

observe_ownership_mount() {
    local label=$1 result=0
    python3 "$recipe/ownership-persistence/backing.py" observe-mount \
        --runtime-root "$DARLING_ROOT" --prefix "$DPREFIX" --guest-file "$ownership_guest_dir/links" \
        --mode-selection "$work/results/ownership-mode-selection.json" \
        --experiment "$SUDO_DARLING_EXPERIMENT" --source-sha "$GITHUB_SHA" \
        --run-id "$GITHUB_RUN_ID:$GITHUB_RUN_ATTEMPT" --stage "$label" \
        >"$work/results/ownership-mount-$label.json" \
        2>"$work/logs/ownership-mount-$label-producer.log" || result=$?
    cat "$work/results/ownership-mount-$label.json" "$work/logs/ownership-mount-$label-producer.log" || return
    if [[ -f "$work/logs/ownership-mount-$label.log" ]]; then
        cat "$work/logs/ownership-mount-$label.log" || return
    fi
    printf '%s\n' "$result" >"$SUDO_DARLING_EXPERIMENT/results/ownership-mount-$label.status" || return
    return "$result"
}

run_ownership_sequence() {
    local case lower prepare_status=0 operation_status=0 backing_status=0 mount_status=0 restart_status=0 configure_status=0 ctest_status=not-run
    (( ownership_build_status == 0 )) || return 1
    # A fresh default-overlay prefix may have no preference file. Select the
    # existing documented mode while stopped, before any ownership mutation,
    # and prove the upper file has not already been eagerly copied. The inherited
    # DARLING_NOOVERLAYFS override is cleared above for every guest startup.
    stop_ownership initialized || return 1
    operation_status=0
    python3 "$recipe/ownership-persistence/backing.py" select-mode \
        --runtime-root "$DARLING_ROOT" --prefix "$DPREFIX" \
        --guest-file "$ownership_guest_dir/lower" \
        --receipt "$work/results/ownership-lower-before.json" \
        >"$work/results/ownership-mode-selection.json" \
        2>"$work/logs/ownership-mode-selection.log" || operation_status=$?
    cat "$work/results/ownership-mode-selection.json" "$work/logs/ownership-mode-selection.log" || return
    printf '%s\n' "$operation_status" >"$SUDO_DARLING_EXPERIMENT/results/ownership-mode-selection.status" || return
    (( operation_status == 0 )) || return 1
    operation_status=0
    python3 "$recipe/ownership-persistence/backing.py" select-links \
        --runtime-root "$DARLING_ROOT" --prefix "$DPREFIX" \
        --guest-file "$ownership_guest_dir/links" --receipt "$work/results/ownership-links-lower-before.json" \
        --mode-selection "$work/results/ownership-mode-selection.json" \
        >"$work/results/ownership-links-selection.json" \
        2>"$work/logs/ownership-links-selection.log" || operation_status=$?
    cat "$work/results/ownership-links-selection.json" "$work/logs/ownership-links-selection.log" || return
    printf '%s\n' "$operation_status" >"$SUDO_DARLING_EXPERIMENT/results/ownership-links-selection.status" || return
    (( operation_status == 0 )) || return 1
    started=true
    "$contracts/run-contract.sh" "$launcher" /usr/bin/id \
        >"$work/logs/ownership-mode-startup.log" 2>&1 || restart_status=$?
    cat "$work/logs/ownership-mode-startup.log" || return
    printf '%s\n' "$restart_status" >"$SUDO_DARLING_EXPERIMENT/results/ownership-mode-startup.status" || return
    (( restart_status == 0 )) || return 1
    observe_ownership_mount startup || mount_status=1
    for case in persistence copy-up copy-up-links; do
        operation_status=0
        lower="$ownership_guest_dir/lower"
        [[ $case != copy-up-links ]] || lower="$ownership_guest_dir/links"
        "$contracts/run-contract.sh" "$launcher" "$ownership_probe_dir/ownership-persistence" \
            prepare "$case" "$ownership_root" "$lower" \
            "$host_uid" "$host_gid" 0 0 >"$work/logs/ownership-prepare-$case.log" 2>&1 || operation_status=$?
        cat "$work/logs/ownership-prepare-$case.log" || return
        printf '%s\n' "$operation_status" >"$SUDO_DARLING_EXPERIMENT/results/ownership-prepare-$case.status" || return
        (( operation_status == 0 )) || prepare_status=1
    done
    stop_ownership prepared || return 1
    verify_ownership_backing prepared || backing_status=1
    started=true
    "$contracts/run-contract.sh" "$launcher" /usr/bin/id \
        >"$work/logs/ownership-restart.log" 2>&1 || restart_status=$?
    cat "$work/logs/ownership-restart.log" || return
    printf '%s\n' "$restart_status" >"$SUDO_DARLING_EXPERIMENT/results/ownership-restart.status" || return
    (( restart_status == 0 )) || return 1
    observe_ownership_mount restarted || mount_status=1
    cmake -S "$recipe/ownership-persistence" -B "$work/ownership-ctest" \
        -DGUEST_RUNNER="$contracts/run-contract.sh;$launcher" \
        -DGUEST_OWNERSHIP_BINARY="$ownership_probe_dir/ownership-persistence" \
        -DGUEST_PERSISTENT_ROOT="$ownership_root" -DGUEST_COPY_UP_FILE="$ownership_guest_dir/lower" \
        -DGUEST_COPY_UP_LINK_DIRECTORY="$ownership_guest_dir/links" \
        -DGUEST_REAL_UID="$host_uid" -DGUEST_REAL_GID="$host_gid" \
        >"$work/logs/ownership-configure.log" 2>&1 || configure_status=$?
    cat "$work/logs/ownership-configure.log" || return
    if (( configure_status == 0 )); then
        ctest_status=0
        ctest --test-dir "$work/ownership-ctest" --verbose --output-on-failure --no-tests=error \
            --output-junit "$work/results/ownership-persistence.xml" \
            >"$work/logs/ownership-ctest.log" 2>&1 || ctest_status=$?
        cat "$work/logs/ownership-ctest.log" || return
    fi
    printf '%s\n' "$configure_status" >"$SUDO_DARLING_EXPERIMENT/results/ownership-configure.status" || return
    printf '%s\n' "$ctest_status" >"$SUDO_DARLING_EXPERIMENT/results/ownership-ctest.status" || return
    stop_ownership verified || return 1
    verify_ownership_backing verified || backing_status=1
    (( prepare_status == 0 && backing_status == 0 && mount_status == 0 && configure_status == 0 && ctest_status == 0 ))
}
ownership_status=0
run_ownership_sequence || ownership_status=$?
printf '%s\n' "$ownership_status" >"$SUDO_DARLING_EXPERIMENT/results/ownership-persistence.status"
(( lifecycle_status == 0 && ipc_status == 0 && attribute_status == 0 && group_status == 0 && pair_status == 0 && review_status == 2 && saved_decision_status == 0 && saved_status == 0 && completion_status == 0 && fork_boundary_status == 0 && status == 0 && file_status == 0 && ownership_status == 0 ))
