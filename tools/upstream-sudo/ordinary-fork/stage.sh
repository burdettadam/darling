#!/bin/bash
# Package only the clean CLI stage and a minimal Linux initramfs. No host
# filesystem, user account or network is exposed to the running guest.
set -euo pipefail
here=$(dirname "$(realpath "$0")")
cd "$1/stage"
mkdir -p bin dev proc sys run etc lib64 trial
mkdir -m1777 tmp
install -m755 "$here/init.sh" init
install -m755 /bin/busybox bin/
install -m755 /usr/bin/{timeout,setpriv} usr/bin/
install -m644 "$here"/{check,stress}.sh "$here/../contracts/run-contract.sh" trial/
printf 'root:x:0:0:root:/root:/bin/sh\nubuntu:x:1000:1000:ubuntu:/trial/home:/bin/sh\n' >etc/passwd
printf 'root:x:0:\nubuntu:x:1000:\n' >etc/group
mkdir -p usr/lib/x86_64-linux-gnu
cp ../probe-runtime/* usr/lib/x86_64-linux-gnu/
chmod 755 usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2
ln -s usr/lib lib
ln -s ../usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 lib64/
find usr -type f -perm /6000 -exec chmod ug-s {} +
sha256sum usr/bin/{darling,darlingserver} usr/libexec/darling/{bin/{mldr,bash},sbin/launchd,usr/libexec/{darling/mldr,shellspawn},usr/lib/system/libsystem_kernel.dylib,usr/bin/{true,id}} trial/*.sh >trial/expected.sha256
find . -mindepth 1 -print0 | cpio --null --quiet -o -H newc --owner=0:0 | gzip -1 >../initrd
