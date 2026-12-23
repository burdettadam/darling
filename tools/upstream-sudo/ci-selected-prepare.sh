#!/usr/bin/env bash
# Exact hosted selected qualification dependencies, shared across job roles.
set -euo pipefail
role="${1:?role required}"
case "$role" in core|server|host|vm) ;; *) exit 64 ;; esac
[[ "$RUNNER_ENVIRONMENT" == github-hosted && "$(id -u)" != 0 &&
   "$(git rev-parse HEAD)" == "$GITHUB_SHA" ]]
started=$SECONDS
trap 'printf "CI_SELECTED_SETUP role=%s elapsed_seconds=%s\n" "$role" "$((SECONDS - started))"' EXIT
source tools/upstream-sudo/ci-host-apt.sh
export CI_SOURCE_WORKERS=6 CI_SOURCE_FIRST_TIMEOUT=55
# Use the already installed LFS executable when available, as on the legacy
# selected-group lane; require a real installation otherwise. An index refresh
# need not serialize Git checkout when LFS is already present.
refresh_index=true
if ! git lfs version; then
    ci_host_apt_fetch update
    ci_host_apt_install -y --no-install-recommends install git-lfs
    refresh_index=false
fi
(
    phase=$SECONDS
    if [[ "$refresh_index" == true ]]; then ci_host_apt_fetch update; fi
    if [[ "$role" == core ]]; then
        packages=(clang llvm cmake make ninja-build ccache patchelf bison flex libxml2-dev libssl-dev pkg-config gcc g++ linux-libc-dev)
    else
        packages=(dpkg-dev erofs-utils gcc g++ linux-libc-dev pkg-config libssl-dev libjitterentropy3-dev
            gnupg gpgv curl e2fsprogs acl clang cmake make bison flex libxml2-dev patchelf)
        if [[ "$role" == host || "$role" == vm || "$role" == server ]]; then packages+=(qemu-system-x86 qemu-utils); fi
        if [[ "$role" == host ]]; then packages+=(ccache ninja-build); fi
    fi
    ci_host_apt_install -y --no-install-recommends install "${packages[@]}"
    ci_host_apt_install -y --no-install-recommends --no-remove build-dep ./
    dpkg-checkbuilddeps debian/control
    if [[ "$role" == vm || "$role" == server ]]; then
        rustup toolchain install 1.100.1 --profile minimal
    fi
    if [[ "$role" == vm ]]; then
        bash tools/upstream-sudo/ci-kvm-ready.sh
    fi
    printf 'CI_SELECTED_SETUP packages_seconds=%s\n' "$((SECONDS - phase))"
) >"$RUNNER_TEMP/deps.log" 2>&1 &
deps_pid=$!
(
    phase=$SECONDS
    export GIT_LFS_SKIP_SMUDGE=1
    python3 tools/configure-submodule-remotes.py
    timeout -k 5s 15m bash tools/upstream-sudo/ci-checkout-submodules.sh 6
    unset GIT_LFS_SKIP_SMUDGE
    git lfs pull
    bash tools/upstream-sudo/pull-submodule-lfs.sh
    pins=$(git submodule status --recursive)
    if grep -q '^[+U-]' <<< "$pins"; then exit 1; fi
    git diff --exit-code
    git diff --cached --exit-code
    printf 'CI_SELECTED_SETUP sources_seconds=%s\n' "$((SECONDS - phase))"
) >"$RUNNER_TEMP/sources.log" 2>&1 &
source_pid=$!
status=0
wait "$source_pid" || status=1
wait "$deps_pid" || status=1
tail -n 30 "$RUNNER_TEMP/sources.log"
tail -n 30 "$RUNNER_TEMP/deps.log"
(( status == 0 ))
