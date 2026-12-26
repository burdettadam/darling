#!/bin/sh
# Run in the ordinary Darwin shell. The linked output stays in the disposable VM.
set -eu
umask 022
d=/opt/cli-install
phase=$1
case "$phase" in
    prepare|verify|reject|restore|remove|reinstall) revision=1 ;;
    upgrade) revision=2 ;;
    *) exit 64 ;;
esac

# A single stored final PBZX chunk. The two big-endian lengths are equal.
# Keep NULs in printf's output, never in shell variables.
stored_pbzx() (
    n=$1
    test "$n" -gt 0 && test "$n" -lt 16777216 || exit 1
    length=$(printf '\\0000\\0%03o\\0%03o\\0%03o' "$((n >> 16))" "$(((n >> 8) & 255))" "$((n & 255))")
    printf 'pbzx\000\000\000\000\001\000\000\000'
    for copy in 1 2; do printf '\000\000\000\000%b' "$length"; done
    /bin/cat "$2"
)

# Optional shared directory already present in the disposable target.
shared_dir=
# Build from ordinary-user files and install only into disposable targets.
install_payload() (
    id=$1 target=$2 count=$3
    shift 3
    work="$d/$id"
    set -- "$@" revision
    count=$((count + 1))
    if [ "$phase" = prepare ] && [ -z "$shared_dir" ]; then
        mkdir "$target"
    fi
    if [ "$phase" = prepare ] || [ "$phase" = upgrade ]; then
        mkdir "$work/package-$revision"
        printf 'revision %s\n' "$revision" >"$work/root/revision"
        /usr/bin/mkbom "$work/root" "$work/package-$revision/Bom"
        (cd "$work/root"; printf '%s\n' "$@" | /usr/bin/cpio -o -H odc) >"$work/archive"
        size=$(/usr/bin/wc -c <"$work/archive")
        if [ "$phase" = upgrade ] && [ "$target" = /opt/system-package ]; then
            echo "package: stored PBZX $id"
            stored_pbzx "$size" "$work/archive" >"$work/package-$revision/Payload"
            test "$(/usr/bin/wc -c <"$work/package-$revision/Payload")" -eq "$((size + 28))"
        else
            echo "package: compress $id"
            /usr/bin/gzip -c "$work/archive" >"$work/package-$revision/Payload"
        fi
        printf '<pkg-info format-version="2" identifier="%s" version="%s" install-location="/" auth="none"><payload installKBytes="%s" numberOfFiles="%s"/></pkg-info>\n' "$id" "$revision" "$(((size + 1023) / 1024))" "$count" >"$work/package-$revision/PackageInfo"
        echo "package: create XAR"
        (cd "$work/package-$revision"; /usr/bin/xar -cf "$work/application-$revision.pkg" PackageInfo Payload Bom)
    fi
    if [ "$phase" = reject ]; then
        # Reuse the first package's payload and BOM. The flat package's
        # preinstall must still see v1 and reject before any files are removed.
        test "$target" = /opt/system-package
        # Use the original v1 payload size even after building the v2 archive.
        /usr/bin/gzip -dc "$work/package-1/Payload" >"$work/v1.cpio"
        size=$(/usr/bin/wc -c <"$work/v1.cpio")
        mkdir "$work/reject"
        (
            cd "$work/reject"
            /bin/cp ../package-1/Bom ../package-1/Payload .
            printf '%s\n' '#!/bin/sh' 'set -eu' \
                'test "$DSTVOLUME" = /opt/system-package' \
                'test "$(/bin/cat "$DSTVOLUME/revision")" = "revision 1"' \
                'test -x "$DSTVOLUME/bin/sudo"' 'exit 42' >preinstall
            chmod 755 preinstall
            printf 'preinstall\n' | /usr/bin/cpio -o -H odc >scripts.cpio
            /usr/bin/gzip -c scripts.cpio >Scripts
            printf '<pkg-info format-version="2" identifier="%s" version="2" install-location="/" auth="none"><payload installKBytes="%s" numberOfFiles="%s"/><scripts><preinstall file="./preinstall"/></scripts></pkg-info>\n' "$id" "$(((size + 1023) / 1024))" "$count" >PackageInfo
            /usr/bin/xar -cf rejected.pkg PackageInfo Payload Scripts Bom
        )
        receipts=/private/var/db/receipts
        for ext in plist bom; do
            /bin/cp "$receipts/$id.$ext" "$work/reject/before.$ext"
        done
        rc=0
        /usr/sbin/installer -pkg "$work/reject/rejected.pkg" -target "$target" >"$work/reject/log" 2>&1 || rc=$?
        /bin/cat "$work/reject/log"
        test "$rc" -ne 0
        /usr/bin/grep -qF 'The script has terminated with exit code 42' "$work/reject/log"
        # A script may have side effects even when the old files are intact.
        # Keep this attempt unresolved in the disposable prefix.
        status="$work/reject/status"
        /usr/sbin/installer-journal status >"$status"
        /usr/bin/grep -qxE 'Attempt: [1-9][0-9]*' "$status"
        # The installer stages both receipt images before starting preinstall.
        # A rejected script leaves that snapshot pending for review.
        for field in "Package: $id" 'Operation: install' "Target: $target" 'Version: 2' \
            'Phase: needs-review' 'Receipt snapshot: available'; do
            /usr/bin/grep -Fx "$field" "$status"
        done
        read -r label attempt <"$status"
        test "$label" = Attempt:
        rc=0
        /usr/sbin/installer -pkg "$work/application-2.pkg" -target "$target" >"$work/reject/retry" 2>&1 || rc=$?
        test "$rc" = 1
        /usr/bin/grep -Fx "installer: Unresolved installation attempt $attempt (needs-review). Run installer-journal status" "$work/reject/retry"
        # Both standalone mutations must stop before touching the payload or
        # either half of the receipt. Queries remain available for review.
        for action in forget uninstall; do
            rc=0
            case "$action" in
                forget) /usr/bin/pkgutil --forget "$id" >"$work/reject/$action" 2>&1 || rc=$? ;;
                uninstall) /usr/bin/uninstaller "$id" >"$work/reject/$action" 2>&1 || rc=$? ;;
            esac
            test "$rc" = 1
            /usr/bin/grep -Fx "Unresolved installation attempt $attempt (needs-review). Run installer-journal status" "$work/reject/$action"
            for ext in plist bom; do
                /usr/bin/cmp "$receipts/$id.$ext" "$work/reject/before.$ext"
            done
        done
        /usr/sbin/installer-journal status >"$work/reject/after"
        /usr/bin/cmp "$status" "$work/reject/after"
        echo INDEXED_JOURNAL_REMOVAL_REFUSED
    elif [ "$phase" != verify ] && [ "$phase" != remove ]; then
        echo "package: $phase $id revision $revision"
        /usr/sbin/installer -pkg "$work/application-$revision.pkg" -target "$target"
    fi
    echo "package: verify receipt for $id"
    /usr/bin/pkgutil --pkg-info "$id" >"$work/receipt"
    for field in "package-id: $id" "version: $revision" "location: $target/"; do
        /usr/bin/grep -Fx "$field" "$work/receipt"
    done
    printf 'revision %s\n' "$revision" | /usr/bin/cmp - "$target/revision"
    /usr/bin/pkgutil --files "$id" >"$work/files"
    test "$(/usr/bin/wc -l <"$work/files")" -eq "$#" ||
        { /bin/cat "$work/files"; exit 1; }
    for entry do
        /usr/bin/grep -Fx "$target/$entry" "$work/files" >/dev/null ||
            { echo "package: missing $entry"; /bin/cat "$work/files"; exit 1; }
    done
    if [ "$phase" = remove ]; then
        # A shared directory must survive alongside its unowned contents.
        (set -C; printf 'preserve\n' >"$target/bin/unrelated")
        /usr/bin/uninstaller "$id"
        for entry do
            [ "$entry" = bin ] && continue
            [ "$entry" = "$shared_dir" ] && continue
            test ! -e "$target/$entry" && test ! -L "$target/$entry" ||
                { echo "package: retained $entry"; exit 1; }
        done
        printf 'preserve\n' | /usr/bin/cmp - "$target/bin/unrelated"
        rc=0
        /usr/bin/pkgutil --pkg-info "$id" >"$work/removed" 2>&1 || rc=$?
        test "$rc" = 1
        /usr/bin/grep -Fx 'No such package is installed' "$work/removed"
    fi
)

if [ "${2-}" = system ]; then
    # Repackage the inspected system images in a disposable guest target.
    # No active configuration, injection libraries or privileged mode.
    id=org.darling.project.sudo-system-ordinary
    target=/opt/system-package
    shared_dir=etc
    root="$d/$id/root"
    sample=/Volumes/SystemRoot/trial/system-policy.dist
    test -f "$target/etc/sudoers" && test ! -L "$target/etc/sudoers" || exit 1
    set -- bin/cvtsudoers bin/sudoreplay sbin/visudo sbin/sudo_logsrvd sbin/sudo_sendlog \
        libexec/sudo/libsudo_util.0.dylib libexec/sudo/sudoers.so libexec/sudo/audit_json.so \
        libexec/sudo/group_file.so libexec/sudo/system_group.so
    if [ "$phase" = prepare ]; then
        mkdir "$d" "$d/$id" "$root"
        /bin/cp -R /opt/system-command "$root/bin"
        mkdir "$root/etc" "$root/sbin" "$root/libexec" "$root/libexec/sudo"
        for file do /bin/cp "/usr/$file" "$root/$file"; done
        /bin/cp -P /usr/libexec/sudo/libsudo_util.dylib "$root/libexec/sudo/"
        test -L "$root/libexec/sudo/libsudo_util.dylib"
        /bin/cat "$sample" >"$root/etc/sudoers.dist"
    elif [ "$phase" = upgrade ]; then
        # Replace only the inert sample. Keep v1 archived for rollback.
        printf '# revision 2\n' >"$root/etc/sudoers.dist"
        /bin/cat "$sample" >>"$root/etc/sudoers.dist"
    fi
    install_payload "$id" "$target" "$(($# + 4))" bin sbin libexec libexec/sudo \
        bin/sudo bin/sudoedit etc etc/sudoers.dist "$@" libexec/sudo/libsudo_util.dylib
    if [ "$phase" != reject ]; then
        /usr/sbin/installer-journal status >"$d/$id/journal"
        printf 'No unresolved installation\n' | /usr/bin/cmp - "$d/$id/journal"
    fi
    # Check the receipt independently of the Linux backing file checks.
    receipt="$d/$id/file-info"
    /usr/bin/pkgutil --file-info "$target/etc/sudoers" >"$receipt"
    printf 'volume: /\npath: %s/etc/sudoers\n' "$target" | /usr/bin/cmp - "$receipt"
    /usr/bin/pkgutil --file-info "$target/bin/sudo" >"$receipt"
    /usr/bin/grep -Fx "path: $target/bin/sudo" "$receipt"
    if [ "$phase" != remove ]; then
        for field in "pkgid: $id" "pkg-version: $revision" "uid: 1000" "gid: 1000" "mode: 755"; do
            /usr/bin/grep -Fx "$field" "$receipt"
        done
        /usr/bin/pkgutil --file-info "$target/libexec/sudo/sudoers.so" >"$receipt"
        /usr/bin/grep -Fx "pkgid: $id" "$receipt"
        /usr/bin/grep -Fx "mode: 644" "$receipt"
        /usr/bin/pkgutil --file-info "$target/etc/sudoers.dist" >"$receipt"
        /usr/bin/grep -Fx "pkgid: $id" "$receipt"
        /usr/bin/grep -Fx "pkg-version: $revision" "$receipt"
        if [ "$phase" = upgrade ]; then
            /usr/bin/cmp "$root/etc/sudoers.dist" "$target/etc/sudoers.dist"
        else
            /usr/bin/cmp "$sample" "$target/etc/sudoers.dist"
        fi
        "$target/sbin/visudo" -c -f "$target/etc/sudoers.dist"
    else
        test "$(/usr/bin/wc -l <"$receipt")" -eq 2
    fi
    exit 0
fi

object=org.darling.project.cli-install
sudo_id=org.darling.project.sudo-ordinary
prefix=/trial/home/prefix
case "${2-}" in
    '') test "$#" = 1 || exit 64 ;;
    object)
        # The indexed guest already has a signed sudo installation. Exercise
        # the developer package independently, without installing over it.
        test "$#" = 3 || exit 64
        case "$phase" in prepare|verify) ;; *) exit 64 ;; esac
        case "$3" in /*) prefix=$3 ;; *) exit 64 ;; esac
        ;;
    *) exit 64 ;;
esac
link_object() (
    test "$(/usr/bin/xcrun --find ld)" = /Library/Developer/DarlingCLT/usr/bin/ld
    # The installed ld is native. Check its view of the installed object.
    input="$prefix$d/target/program.o"
    /usr/bin/cmp "$d/target/program.o" "/Volumes/SystemRoot$input"
    for mode in automatic explicit; do
        set --
        if [ "$mode" = explicit ]; then set -- -syslibroot "$prefix"; fi
        out=/trial/home/program-$mode
        echo "package: link with $mode sysroot"
        /usr/bin/xcrun ld -arch x86_64 -platform_version macos 10.15 10.15 "$@" \
            -o "$out" -lSystem "$input"
        "/Volumes/SystemRoot$out" "$mode"
    done
)
if [ "$phase" = prepare ]; then
    mkdir "$d" "$d/$object" "$d/$object/root"
    /bin/cp /Volumes/SystemRoot/trial/program.o "$d/$object/root/program.o"
    if [ "${2-}" != object ]; then
        mkdir "$d/$sudo_id"
        /bin/cp -R /Volumes/SystemRoot/trial/sudo-upstream "$d/$sudo_id/root"
    fi
fi
case "$phase" in
    prepare|verify) install_payload "$object" "$d/target" 1 program.o ;;
esac
/usr/bin/cmp /Volumes/SystemRoot/trial/program.o "$d/target/program.o"
if [ "${2-}" = object ]; then
    if [ "$phase" = verify ]; then link_object; fi
    exit 0
fi
install_payload "$sudo_id" /opt/sudo-upstream 18 \
    bin bin/sudo bin/sudoedit bin/cvtsudoers bin/sudoreplay \
    sbin sbin/visudo sbin/sudo_logsrvd sbin/sudo_sendlog \
    etc etc/sudoers etc/sudo.conf etc/pam.d etc/pam.d/sudo libexec libexec/sudo \
    libexec/sudo/libsudo_util.0.dylib libexec/sudo/libsudo_util.dylib libexec/sudo/sudoers.so \
    libexec/sudo/audit_json.so libexec/sudo/group_file.so libexec/sudo/system_group.so \
    libexec/sudo/sudo_intercept.so libexec/sudo/sudo_noexec.so
if [ "$phase" = remove ]; then
    # Forget the development package's receipt only. Its linked input stays.
    /usr/bin/pkgutil --pkg-info "$object" >/dev/null
    /usr/bin/pkgutil --forget "$object"
    rc=0
    /usr/bin/pkgutil --pkg-info "$object" >"$d/forgotten" 2>&1 || rc=$?
    test "$rc" = 1
    /usr/bin/grep -Fx 'No such package is installed' "$d/forgotten"
    for ext in plist bom; do
        path="/private/var/db/receipts/$object.$ext"
        test ! -e "$path" && test ! -L "$path" || exit 1
    done
    /usr/bin/cmp /Volumes/SystemRoot/trial/program.o "$d/target/program.o"
    echo FORK_FORGET_RETAINED_PAYLOAD
fi
echo "FORK_PACKAGE_$1"
if [ "$1" = verify ]; then
    link_object
fi
