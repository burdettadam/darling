#!/bin/bash
set -euo pipefail
[[ "$RUNNER_ENVIRONMENT" == github-hosted ]]
recipe=tools/upstream-sudo
probe=/usr/libexec/darling/opt/darling-ownership-probe/ownership-persistence
[[ $(stat -c '%u:%g:%a' "$probe") == 0:0:755 ]]
cmp "$probe" "$SUDO_DARLING_EXPERIMENT/privilege-contracts/bin/ownership-persistence"
sudo -n python3 "$recipe/runtime-stopped.py" /usr/libexec/darling /usr/bin/darling
native=$(sudo -n mktemp -d /root/darling-volume.XXXXXXXX)
[[ $native == /root/darling-volume.???????? ]]
trap 'sudo -n rm -rf -- "$native"' EXIT
work=$(mktemp -d "$RUNNER_TEMP/live-prefix.XXXXXXXX")
git show "$GITHUB_SHA:$recipe/native-ownership/live-volume.sh" | sudo -n tee "$native/live.sh" >/dev/null
status=0
sudo -n unshare --mount --propagation private -- /bin/bash "$native/live.sh" \
  "$(id -u)" "$(id -g)" "$HOME" "$work" "$PWD/$recipe" darling || status=$?
sudo -n python3 "$recipe/runtime-stopped.py" /usr/libexec/darling /usr/bin/darling
# OverlayFS creates a root-only private subtree. Limit privileged
# removal to its workdir after the isolated mount namespace exits.
[[ "$work" == "$RUNNER_TEMP"/live-prefix.???????? && ! -L "$work" ]]
(
  cd -P -- "$work"
  [[ "$PWD" == "$work" && $(stat -c '%u:%a' .) == "$(id -u):700" ]]
  ! mountpoint -q ./prefix.workdir || exit 1
  sudo -n rm -rf --one-file-system -- ./prefix.workdir
)
rm -rf -- "$work"
exit "$status"
