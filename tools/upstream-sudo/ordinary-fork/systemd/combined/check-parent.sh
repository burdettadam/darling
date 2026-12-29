# SPDX-License-Identifier: GPL-3.0-or-later
# Disposable VM only. Verify both process edges independently of readiness.
# The manager can inspect the root-only source. The ordinary post-start
# check sees the same inode through the unit's read-only bind mount.
worker_cli() {
    test "$1" -gt 1 && test "$2" -gt 1 || return 1
    test "/proc/$1/exe" -ef "${4-/trial/worker-child}" || return 1
    while read -r key value; do
        test "$key" = PPid: || continue
        test "$value" -gt 1 && test "/proc/$value/exe" -ef "$3" &&
            grep -Eq "^PPid:[[:space:]]+$1$" "/proc/$value/status" &&
            grep -Eq "^PPid:[[:space:]]+$value$" "/proc/$2/status" &&
            test "/proc/$1/ns/mnt" -ef "/proc/$value/ns/mnt" &&
            test "/proc/$value/ns/mnt" -ef "/proc/$2/ns/mnt" || return 1
        echo "$value"
        return 0
    done <"/proc/$2/status"
    return 1
}
