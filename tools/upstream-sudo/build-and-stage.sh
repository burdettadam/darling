#!/bin/sh
# Build, stage and sign Mach-O files; do not install or execute the result.
set -eu
recipe=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
: "${DARLING_SRC:?Set the matching Darling source checkout}"
: "${DARLING_PREFIX:?Set the installed Darling prefix}"
: "${SUDO_SRC:?Set the unchanged upstream sudo checkout}"
: "${INPUT_MANIFEST:?Set the receipt from the Darling build/install step}"
: "${BUILD_DIR:?Set a new out-of-source sudo build directory}"
: "${STAGE_DIR:?Set a new staging directory}"
: "${SIGNER:?Set the native Darling adhoc-sign executable}"
[ "$#" -eq 0 ] || { echo 'This recipe takes its inputs through the documented environment variables.' >&2; exit 2; }
SUDO_LAYOUT=${SUDO_LAYOUT:-isolated}
case "$SUDO_LAYOUT" in isolated|system) ;; *) echo 'SUDO_LAYOUT must be isolated or system.' >&2; exit 2 ;; esac
export DARLING_SRC DARLING_PREFIX SUDO_SRC BUILD_DIR STAGE_DIR SUDO_LAYOUT
# Clang searches LIBRARY_PATH ahead of the Darwin sysroot. Keep the PTY
# probe, configure and make from selecting Linux archives such as libz.a.
unset LIBRARY_PATH
for path in "$recipe" "$DARLING_SRC" "$DARLING_PREFIX" "$SUDO_SRC" "$BUILD_DIR" "$STAGE_DIR"; do
    case "$path" in
        /*) ;;
        *) echo "Build paths must be absolute: $path" >&2; exit 2 ;;
    esac
    case "$path" in
        *[[:space:]]*) echo "Autoconf build paths must not contain whitespace: $path" >&2; exit 2 ;;
    esac
done
test -x "$SIGNER"
test -x "$SUDO_SRC/configure"
test ! -e "$BUILD_DIR"
test ! -e "$STAGE_DIR"
python3 "$recipe/manifest.py" verify --darling-source "$DARLING_SRC" \
    --sudo-source "$SUDO_SRC" --prefix "$DARLING_PREFIX" --manifest "$INPUT_MANIFEST"
mkdir -p "$(dirname "$BUILD_DIR")" "$(dirname "$STAGE_DIR")"
mkdir -m 700 "$BUILD_DIR" "$STAGE_DIR"
mkdir "$BUILD_DIR/toolchain"
cp "$INPUT_MANIFEST" "$BUILD_DIR/input-manifest.json"
ln -s "$DARLING_PREFIX/libexec/darling/Library/Developer/DarlingCLT/usr/bin/ld" "$BUILD_DIR/toolchain/ld"
"$recipe/prepare-libressl-prefix.sh"
# This must compile through libutil.h without modifying either source checkout.
sdk_link_flag=$(python3 "$recipe/sdk-link-flags.py")
"$recipe/darling-clang" -Wall -Wextra -Werror "$recipe/pty-header.c" \
    -Wl,-syslibroot,"$DARLING_PREFIX/libexec/darling" "$sdk_link_flag" -o "$BUILD_DIR/pty-header"
"$recipe/configure-sudo.sh" >"$BUILD_DIR/configure-output.log" 2>&1
# Record the configured credential path before compilation, including a failed
# build. Source conditionals alone do not establish which fallback sudo selected.
python3 - "$BUILD_DIR/config.h" >"$BUILD_DIR/credential-config.txt" <<'PY'
from pathlib import Path
import sys

lines = Path(sys.argv[1]).read_text().splitlines()
print('Upstream sudo generated credential configuration:')
for name in ('HAVE_SETRESUID', 'HAVE_SETREUID', 'HAVE_SETEUID',
             'HAVE_SETRESGID', 'HAVE_SETREGID', 'HAVE_SETEGID', 'HAVE_SETGROUPS'):
    matches = [line for line in lines
               if line.startswith('#define ' + name + ' ') or
               line == '/* #undef ' + name + ' */']
    print('\n'.join(matches) if matches else name + ': not present in config.h')
PY
cat "$BUILD_DIR/credential-config.txt"
(
    # Libtool carries the build modes of libsudo_util into the stage.
    # Use the package mask for both steps inside the private roots.
    umask 022
    started=$(date +%s)
    case "${CI_FULL_SUDO_CACHE:-false}" in
        true) bash "$recipe/ci-sudo-cache.sh" >"$BUILD_DIR/build-output.log" 2>&1 ;;
        false) make -C "$BUILD_DIR" -j"${JOBS:-4}" >"$BUILD_DIR/build-output.log" 2>&1 ;;
        *) echo 'Invalid sudo compiler cache selector.' >&2; exit 64 ;;
    esac
    printf 'SUDO_MAKE layout=%s seconds=%s\n' "$SUDO_LAYOUT" "$(($(date +%s) - started))" >"$BUILD_DIR/ci-make-timing.txt"
    make -C "$BUILD_DIR" install INSTALL_OWNER= DESTDIR="$STAGE_DIR" >"$BUILD_DIR/install-output.log" 2>&1
)
if [ "$SUDO_LAYOUT" = system ]; then
    python3 "$recipe/pam_policy.py" stage --stage "$STAGE_DIR" \
        --config "$BUILD_DIR/config.h" --receipt "$BUILD_DIR/pam-policy.json" \
        >"$BUILD_DIR/pam-policy-output.log"
fi
python3 "$recipe/sign-stage.py" "$SIGNER" "$STAGE_DIR" >"$BUILD_DIR/signing-manifest.json"
python3 - "$BUILD_DIR" "$SUDO_LAYOUT" "$STAGE_DIR" <<'PY'
import hashlib
import json
from pathlib import Path
import stat
import sys

build = Path(sys.argv[1])
receipt = {'format': 1, 'layout': sys.argv[2], 'guest_execution': False,
           'inputs_sha256': hashlib.sha256((build / 'input-manifest.json').read_bytes()).hexdigest(),
           'config_sha256': hashlib.sha256((build / 'config.h').read_bytes()).hexdigest(),
           'signing_sha256': hashlib.sha256((build / 'signing-manifest.json').read_bytes()).hexdigest()}


def staged_file(guest, mode):
    path = Path(sys.argv[3]) / guest[1:]
    metadata = path.lstat()
    if path.resolve() != path or not stat.S_ISREG(metadata.st_mode) or stat.S_IMODE(metadata.st_mode) != mode:
        raise SystemExit(f'The {sys.argv[2]} build must produce a regular {guest} with mode {mode:04o}')
    return {'path': guest, 'mode': mode, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}


if sys.argv[2] == 'system':
    receipt['pam_policy_sha256'] = hashlib.sha256((build / 'pam-policy.json').read_bytes()).hexdigest()
    receipt['sudoers'] = staged_file('/etc/sudoers', 0o440)
    if staged_file('/etc/sudoers.dist', 0o440)['sha256'] != receipt['sudoers']['sha256']:
        raise SystemExit('Freshly staged sudoers differs from its distribution copy')
    guest = '/etc/sudo.conf'
else:
    guest = '/opt/sudo-upstream/etc/sudo.conf'
receipt['sudo_configuration'] = staged_file(guest, 0o644)
(build / 'build-configuration.json').write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
PY
python3 "$recipe/manifest.py" verify --darling-source "$DARLING_SRC" \
    --sudo-source "$SUDO_SRC" --prefix "$DARLING_PREFIX" --manifest "$BUILD_DIR/input-manifest.json"
