#!/bin/bash
set -euo pipefail
here=$(dirname "$(realpath "$0")")
work=$1
cd "$work/stage"
install -m755 "$here/indexed-init.sh" init
install -m644 "$here/indexed-warm.sh" "$here/indexed-check.sh" trial/
install -m644 "$work/overlay.ko" overlay.ko
install -m644 "$work/disk" disk
find . -mindepth 1 -print0 | cpio --null --quiet -o -H newc --owner=0:0 | gzip -1 >"$work/indexed-initrd"
