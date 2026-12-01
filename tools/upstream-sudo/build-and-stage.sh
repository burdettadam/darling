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
export DARLING_SRC DARLING_PREFIX SUDO_SRC BUILD_DIR STAGE_DIR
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
mkdir -p "$BUILD_DIR/toolchain" "$STAGE_DIR"
cp "$INPUT_MANIFEST" "$BUILD_DIR/input-manifest.json"
ln -s "$DARLING_PREFIX/libexec/darling/Library/Developer/DarlingCLT/usr/bin/ld" "$BUILD_DIR/toolchain/ld"
"$recipe/prepare-libressl-prefix.sh"
# This must compile through libutil.h without modifying either source checkout.
"$recipe/darling-clang" -Wall -Wextra -Werror "$recipe/pty-header.c" \
    -Wl,-syslibroot,"$DARLING_PREFIX/libexec/darling" -o "$BUILD_DIR/pty-header"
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
make -C "$BUILD_DIR" -j"${JOBS:-4}" >"$BUILD_DIR/build-output.log" 2>&1
make -C "$BUILD_DIR" install INSTALL_OWNER= DESTDIR="$STAGE_DIR" >"$BUILD_DIR/install-output.log" 2>&1
python3 "$recipe/sign-stage.py" "$SIGNER" "$STAGE_DIR" >"$BUILD_DIR/signing-manifest.json"
python3 "$recipe/manifest.py" verify --darling-source "$DARLING_SRC" \
    --sudo-source "$SUDO_SRC" --prefix "$DARLING_PREFIX" --manifest "$BUILD_DIR/input-manifest.json"
