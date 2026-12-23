#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
mkdir -p "$scratch"/{bin,tools/upstream-sudo,runner}
cp "$here/ci-selected-prepare.sh" "$scratch/tools/upstream-sudo/"
cd "$scratch"
export PATH="$scratch/bin:$PATH" RUNNER_ENVIRONMENT=github-hosted RUNNER_TEMP="$scratch/runner"
export GITHUB_SHA=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa TRACE="$scratch/trace"
cat >bin/git <<'EOF'
#!/bin/bash
case "$*" in
    'rev-parse HEAD') echo "$GITHUB_SHA" ;;
    'lfs version') [[ "${MISSING_LFS:-0}" == 0 ]] || exit 1 ;;
    'lfs pull') echo 'lfs pull' >>"$TRACE" ;;
    'submodule status --recursive') echo "${BAD_PIN:- }deadbeef src/external/test" ;;
    'diff --exit-code'|'diff --cached --exit-code') ;;
    *) exit 2 ;;
esac
EOF
cat >bin/python3 <<'EOF'
#!/bin/bash
echo "configure $*" >>"$TRACE"
EOF
cat >bin/dpkg-checkbuilddeps <<'EOF'
#!/bin/bash
echo "checkbuilddeps $*" >>"$TRACE"
EOF
cat >bin/rustup <<'EOF'
#!/bin/bash
echo "rustup $*" >>"$TRACE"
EOF
cat >tools/upstream-sudo/ci-host-apt.sh <<'EOF'
ci_host_apt_fetch() { echo "fetch $*" >>"$TRACE"; }
ci_host_apt_install() {
    echo "install $*" >>"$TRACE"
    [[ "${FAIL_APT:-0}" == 0 ]]
}
EOF
cat >tools/upstream-sudo/ci-checkout-submodules.sh <<'EOF'
[[ "$CI_SOURCE_WORKERS" == 6 && "$CI_SOURCE_FIRST_TIMEOUT" == 55 && "$GIT_LFS_SKIP_SMUDGE" == 1 && "$1" == 6 ]]
echo checkout >>"$TRACE"
EOF
cat >tools/upstream-sudo/pull-submodule-lfs.sh <<'EOF'
[[ -z "${GIT_LFS_SKIP_SMUDGE:-}" ]]
echo materialize >>"$TRACE"
EOF
cat >tools/upstream-sudo/ci-kvm-ready.sh <<'EOF'
echo kvm >>"$TRACE"
EOF
chmod +x bin/*
for role in core server host vm; do
    : >"$TRACE"
    bash tools/upstream-sudo/ci-selected-prepare.sh "$role"
    grep -qx checkout "$TRACE"
    grep -qx materialize "$TRACE"
    grep -q '^checkbuilddeps debian/control$' "$TRACE"
    [[ $(grep -c '^fetch update$' "$TRACE") == 1 ]]
    if grep -q 'install git-lfs' "$TRACE"; then exit 1; fi
    if [[ "$role" == vm ]]; then grep -qx kvm "$TRACE"; grep -q '^rustup toolchain install 1.100.1' "$TRACE"; fi
    if [[ "$role" == server ]]; then grep -q "^rustup toolchain install 1.100.1" "$TRACE"; grep -q "qemu-system-x86 qemu-utils" "$TRACE"; fi
    if [[ "$role" == host ]]; then grep -q 'ccache ninja-build' "$TRACE"; fi
    if [[ "$role" == core ]]; then grep -q 'ninja-build ccache' "$TRACE"; fi
done
: >"$TRACE"
MISSING_LFS=1 bash tools/upstream-sudo/ci-selected-prepare.sh core
[[ $(grep -c '^fetch update$' "$TRACE") == 1 ]]
grep -q 'install git-lfs' "$TRACE"
if BAD_PIN=+ bash tools/upstream-sudo/ci-selected-prepare.sh vm; then exit 1; fi
if FAIL_APT=1 bash tools/upstream-sudo/ci-selected-prepare.sh vm; then exit 1; fi
echo 'selected role setup boundaries passed'
