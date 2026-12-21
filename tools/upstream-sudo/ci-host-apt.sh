#!/usr/bin/env bash
# Hosted CI only. Keep APT's original sources, keys, package selection and
# verification. A timeout may interrupt acquisition, never dpkg installation.

ci_host_apt_fallback_plan() {
  # Remove only the known Azure archive when the runner already provides its
  # canonical alternative. Preserve every other mirror, priority and comment.
  awk '
    $1 ~ /^https?:\/\/azure[.]archive[.]ubuntu[.]com\/ubuntu\/?$/ { azure++; next }
    $1 ~ /^https?:\/\/archive[.]ubuntu[.]com\/ubuntu\/?$/ { canonical++ }
    { print }
    END { if (!azure || !canonical) exit 1 }
  ' "$1"
}

ci_host_apt_switch_mirror() {
  local list=/etc/apt/apt-mirrors.txt plan
  [[ -f "$list" && ! -L "$list" ]] || return 1
  plan=$(mktemp) || return 1
  if ! ci_host_apt_fallback_plan "$list" > "$plan"; then
    rm -f -- "$plan"
    return 1
  fi
  if ! sudo -n install -m 0644 -- "$plan" "$list"; then
    rm -f -- "$plan"
    return 1
  fi
  rm -f -- "$plan"
  echo 'Host APT: slow Azure archive excluded; using existing Ubuntu fallback mirrors'
}

ci_host_apt_run_fetch() {
  local seconds=$1
  shift
  # timeout runs as root so the whole download process group can be stopped.
  sudo -n timeout -k 5s "${seconds}s" apt-get \
    -o Acquire::Retries=1 -o Acquire::http::Timeout=15 -o Acquire::https::Timeout=15 "$@"
}

ci_host_apt_fetch() {
  local status=0 started=$SECONDS
  ci_host_apt_run_fetch 150 "$@" || status=$?
  if (( status == 0 )); then
    printf 'Host APT acquisition elapsed: %ss\n' "$((SECONDS - started))"
    return 0
  fi
  # Ordinary dependency, integrity and configuration errors are not retried
  # here. Only an externally bounded network acquisition gets one failover.
  if (( status != 124 && status != 137 )); then return "$status"; fi
  if ! ci_host_apt_switch_mirror; then
    echo 'Host APT: timed out and no configured canonical fallback remains' >&2
    return "$status"
  fi
  ci_host_apt_run_fetch 240 "$@" || return $?
  printf 'Host APT acquisition elapsed after failover: %ss\n' "$((SECONDS - started))"
}

ci_host_apt_install() {
  # The identical resolver invocation must succeed twice: first fetching
  # verified .debs, then installing them with network acquisition disabled.
  # If a slow fetch is killed no unpack/configure transaction has begun.
  local started
  ci_host_apt_fetch --download-only "$@" || return $?
  started=$SECONDS
  sudo -n apt-get --no-download "$@" || return $?
  printf 'Host APT install elapsed: %ss\n' "$((SECONDS - started))"
}
