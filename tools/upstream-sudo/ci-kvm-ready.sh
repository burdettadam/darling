#!/bin/bash
# Refresh only the current hosted runner user's existing VM access.
set -euo pipefail
[[ "${RUNNER_ENVIRONMENT:-}" == github-hosted && "$(id -u)" != 0 ]]
test -c /dev/kvm
sudo -n setfacl -m "u:$(id -u):rw" /dev/kvm
# Check the actual device open without launching or changing any guest.
python3 -I -B - <<'PY'
import os
import stat
assert stat.S_ISCHR(os.stat('/dev/kvm').st_mode), 'KVM is not a character device'
fd = os.open('/dev/kvm', os.O_RDWR | os.O_CLOEXEC)
os.close(fd)
print('KVM available to the ordinary hosted runner user')
PY
