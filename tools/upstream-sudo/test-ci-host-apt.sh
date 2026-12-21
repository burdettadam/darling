#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/ci-host-apt.sh"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cat > "$tmp/mirrors" <<'MIRRORS'
# Keep this comment.
http://azure.archive.ubuntu.com/ubuntu/ priority:1
https://archive.ubuntu.com/ubuntu/ priority:2
https://security.ubuntu.com/ubuntu/ priority:3 suite:resolute-security
MIRRORS
ci_host_apt_fallback_plan "$tmp/mirrors" > "$tmp/plan"
grep -Fx '# Keep this comment.' "$tmp/plan"
grep -Fx 'https://archive.ubuntu.com/ubuntu/ priority:2' "$tmp/plan"
grep -Fx 'https://security.ubuntu.com/ubuntu/ priority:3 suite:resolute-security' "$tmp/plan"
! grep -Fq 'azure.archive' "$tmp/plan"
printf '%s\n' 'http://azure.archive.ubuntu.com/ubuntu/' > "$tmp/unsupported"
if ci_host_apt_fallback_plan "$tmp/unsupported" > /dev/null; then exit 1; fi
printf '%s\n' 'https://archive.ubuntu.com/ubuntu/' > "$tmp/unsupported"
if ci_host_apt_fallback_plan "$tmp/unsupported" > /dev/null; then exit 1; fi
printf '%s\n' 'https://archive.ubuntu.com.example/ubuntu/' \
  'http://azure.archive.ubuntu.com/ubuntu/' > "$tmp/unsupported"
if ci_host_apt_fallback_plan "$tmp/unsupported" > /dev/null; then exit 1; fi
# Substitute only the command boundaries. No root or network calls in tests.
events=() statuses=() switched=0 switch_ok=true
ci_host_apt_run_fetch() {
  events+=("fetch $*")
  local status=${statuses[0]}
  statuses=("${statuses[@]:1}")
  return "$status"
}
ci_host_apt_switch_mirror() {
  events+=('switch')
  switched=$((switched + 1))
  "$switch_ok"
}
sudo() {
  events+=("install $*")
  return "${install_status:-0}"
}
expect() {
  local expected=$1
  shift
  [[ "${events[*]}" == "$expected" ]] || { printf 'unexpected events: %s\n' "${events[*]}"; exit 1; }
  events=()
}
statuses=(0)
ci_host_apt_install -y install gcc
expect 'fetch 150 --download-only -y install gcc install -n apt-get --no-download -y install gcc'
statuses=(124 0)
ci_host_apt_install -y --no-remove build-dep ./
expect 'fetch 150 --download-only -y --no-remove build-dep ./ switch fetch 240 --download-only -y --no-remove build-dep ./ install -n apt-get --no-download -y --no-remove build-dep ./'
statuses=(100)
if ci_host_apt_install -y install gcc; then exit 1; else [[ $? == 100 ]]; fi
expect 'fetch 150 --download-only -y install gcc'
statuses=(137 100)
if ci_host_apt_install -y install gcc; then exit 1; else [[ $? == 100 ]]; fi
expect 'fetch 150 --download-only -y install gcc switch fetch 240 --download-only -y install gcc'
statuses=(124)
switch_ok=false
if ci_host_apt_fetch update; then exit 1; else [[ $? == 124 ]]; fi
expect 'fetch 150 update switch'
statuses=(0)
install_status=42
if ci_host_apt_install -y install gcc; then exit 1; else [[ $? == 42 ]]; fi
expect 'fetch 150 --download-only -y install gcc install -n apt-get --no-download -y install gcc'
echo 'Host APT fallback contracts passed'
