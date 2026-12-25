#!/bin/bash
# Direct PAM and policy tests still need a mutable, nosuid fixture.
set -euo pipefail
[[ $EUID != 0 && -n ${CLI_GENERATION_ID:?} && $DARLING_ROOT == /usr/libexec/darling ]]
installed="$DARLING_ROOT/opt/sudo-upstream"
# The generation supplies every signed image. Install only missing
# supporting files. Preserve the earlier stat fixture only on the
# isolated nosuid working copy, never the installed or published tree.
[[ ${CLI_GENERATION_MOUNT_ID:-} =~ ^[1-9][0-9]*$ ]]
[[ $(findmnt -nr -T "$installed/bin/sudo" -O nosuid,nodev -o ID) == "$CLI_GENERATION_MOUNT_ID" ]]
[[ $(stat -c '%u:%g:%a:%h' "$installed/bin/sudo") == 0:0:555:1 ]]
[[ -f "$installed/bin/sudo" && ! -L "$installed/bin/sudo" && -f "$installed/etc/sudo.conf" && ! -L "$installed/etc/sudo.conf" ]]
sudo -n cp -an --no-preserve=ownership "$STAGE_DIR/opt/sudo-upstream/." "$installed/"
sudo -n chmod 4755 "$installed/bin/sudo"
python3 -IB "$DARLING_SRC/tools/upstream-sudo/pam-contracts/inputs.py" record-images \
    --work "$SUDO_DARLING_EXPERIMENT" --runtime-root "$DARLING_ROOT" \
    --source-sha "$GITHUB_SHA" --generation "$CLI_GENERATION_ID"
