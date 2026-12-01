#!/bin/bash
# Stage and execute the independent contracts in a disposable hosted runner.
set -euo pipefail
ulimit -c 0
[[ $# == 0 ]]
[[ ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]]
[[ ${GITHUB_REPOSITORY:-} == burdettadam/darling ]]
[[ $(uname -m) == x86_64 && $(id -u) != 0 ]]
: "${DARLING_SRC:?Set the matching Darling source}"
: "${SUDO_DARLING_EXPERIMENT:?Set the isolated integration work directory}"
: "${SIGNER:?Set the source-built native signer}"
[[ ${DARLING_PREFIX:-} == /usr && ${DARLING_ROOT:-} == /usr/libexec/darling ]]
launcher=${DARLING_LAUNCHER:-/usr/bin/darling}
recipe="$DARLING_SRC/tools/upstream-sudo"
contracts="$recipe/contracts"
work="$SUDO_DARLING_EXPERIMENT/privilege-contracts"
guest_dir=/opt/darling-privilege-contracts
[[ ! -e "$work" && ! -e "$DARLING_ROOT$guest_dir" ]]
mkdir -p "$work/bin" "$work/logs" "$work/results" "$work/build/toolchain"
export DPREFIX="$work/prefix"
unset DARLING_NONROOT DARLING_ROOTLESS LD_LIBRARY_PATH LD_PRELOAD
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
    if (( shutdown_status == 0 && survivor_status == 0 )); then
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
BUILD_DIR="$work/build" "$recipe/darling-clang" -std=c11 -D_DARWIN_C_SOURCE -Wall -Wextra -Werror \
    "$contracts/guest-privileges.c" -Wl,-syslibroot,"$DARLING_ROOT" \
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
sha256sum "$work/bin/guest-privileges" "$work/bin/file-identity" "$work/bin/native-credentials" >"$work/results/probes.sha256"
cat "$work/results/probes.sha256"

started=true
"$contracts/run-contract.sh" "$launcher" /usr/bin/id >"$work/logs/startup.log" 2>&1 || {
    status=$?
    cat "$work/logs/startup.log"
    exit "$status"
}
cat "$work/logs/startup.log"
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
(( status == 0 && file_status == 0 ))
