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
install -m644 "$here"/{check,stress,expected-refusal}.sh "$here/../contracts/run-contract.sh" trial/
printf 'root:x:0:0:root:/root:/bin/sh\nubuntu:x:1000:1000:ubuntu:/trial/home:/bin/sh\n' >etc/passwd
printf 'root:x:0:\nubuntu:x:1000:\n' >etc/group
mkdir -p usr/lib/x86_64-linux-gnu
cp ../probe-runtime/* usr/lib/x86_64-linux-gnu/
chmod 755 usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2
ln -s usr/lib lib
ln -s ../usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 lib64/
find usr -type f -perm /6000 -exec chmod ug-s {} +
if [[ $2 == fork ]]; then
    install -m755 /usr/bin/script usr/bin/
    app=../sudo-stage/opt/sudo-upstream
    for tool in bin/{sudo,cvtsudoers,sudoreplay} sbin/{visudo,sudo_logsrvd,sudo_sendlog}; do
        install -Dm755 "$app/$tool" "trial/sudo-upstream/$tool"
    done
    install -Dm755 "$app/libexec/sudo/libsudo_util.0.dylib" trial/sudo-upstream/libexec/sudo/libsudo_util.0.dylib
    for module in sudoers audit_json group_file system_group sudo_intercept sudo_noexec; do
        install -Dm755 "$app/libexec/sudo/$module.so" "trial/sudo-upstream/libexec/sudo/$module.so"
    done
    test "$(readlink "$app/bin/sudoedit")" = sudo
    test "$(readlink "$app/libexec/sudo/libsudo_util.dylib")" = libsudo_util.0.dylib
    for link in bin/sudoedit libexec/sudo/libsudo_util.dylib; do
        cp -P "$app/$link" "trial/sudo-upstream/$link"
    done
    install -Dm644 "$app/etc/sudo.conf" trial/sudo-upstream/etc/sudo.conf
    install -Dm644 "$app/etc/sudoers" trial/sudo-upstream/etc/sudoers
    install -m755 ../mach-{ipc-contract,portsets,ool-descriptors} trial/
    install -m755 ../testsudoers ../getgids ../closefrom_test ../open_parent_dir_test ../proc-info-listfds ../check_starttime ../proc-start-cpu-time ../posix-spawn-exec-complete ../mincore-unaligned ../check_ttyname ../account-contract trial/
    install -m755 ../fcntl-ofd-locks ../file-identity ../attributes ../guest-groups ../native-credentials ../ownership ../account ../pam-tty ../event-pam ../command-probe trial/
    install -Dm644 ../pam-stage/etc/pam.d/sudo trial/sudo-upstream/etc/pam.d/sudo
    # Only the parser reads this inert input. Keep it outside the installed tree.
    python3 -IB "$here/../policy/prepare-fixtures.py" --uid 1000 --gid 1000 \
        --output ../parser-fixtures >/dev/null
    install -m444 ../parser-fixtures/sudoers trial/parser-policy
    install -m755 "$here/ordinary-editor.sh" trial/
    install -m644 "$here/prefix.sh" "$here/package.sh" "$here/commands.sh" ../program.o trial/
fi
sha256sum usr/bin/{darling,darlingserver} usr/libexec/darling/{bin/{mldr,bash},sbin/launchd,usr/libexec/{darling/mldr,shellspawn},usr/lib/system/libsystem_kernel.dylib,usr/bin/{true,id}} trial/*.sh >trial/expected.sha256
if [[ $2 == fork ]]; then
    sha256sum usr/bin/script >>trial/expected.sha256
    sha256sum usr/libexec/darling/{usr/bin/{installer,mkbom},Library/Developer/DarlingCLT/usr/bin/{ld,xcrun}} \
        trial/program.o >>trial/expected.sha256
    sha256sum trial/parser-policy trial/testsudoers trial/getgids trial/closefrom_test trial/open_parent_dir_test trial/proc-info-listfds trial/check_starttime trial/proc-start-cpu-time trial/posix-spawn-exec-complete trial/mincore-unaligned trial/check_ttyname trial/account-contract trial/mach-{ipc-contract,portsets,ool-descriptors} >>trial/expected.sha256
    sha256sum trial/fcntl-ofd-locks trial/file-identity trial/attributes trial/guest-groups trial/native-credentials >>trial/expected.sha256
    sha256sum trial/command-probe trial/ownership trial/account trial/pam-tty trial/event-pam trial/sudo-upstream/{bin/sudo,bin/cvtsudoers,bin/sudoreplay,sbin/visudo,sbin/sudo_logsrvd,sbin/sudo_sendlog,etc/sudoers,etc/sudo.conf,etc/pam.d/sudo,libexec/sudo/libsudo_util.0.dylib,libexec/sudo/sudoers.so} >>trial/expected.sha256
    sha256sum trial/sudo-upstream/libexec/sudo/{audit_json,group_file,system_group,sudo_intercept,sudo_noexec}.so >>trial/expected.sha256
fi
find . -mindepth 1 -print0 | cpio --null --quiet -o -H newc --owner=0:0 | gzip -1 >../initrd
