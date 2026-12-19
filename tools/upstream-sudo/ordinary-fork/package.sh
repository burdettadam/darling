#!/bin/sh
# Run in the ordinary Darwin shell. The linked output stays in the disposable VM.
set -eu
umask 022
d=/opt/cli-install
phase=$1
case "$phase" in prepare|verify) ;; *) exit 64 ;; esac

# Build from ordinary-user files and install only into fresh disposable targets.
install_payload() (
    id=$1 target=$2 count=$3
    shift 3
    work="$d/$id"
    if [ "$phase" = prepare ]; then
        mkdir "$work/package" "$target"
        (cd "$work"; printf '%s\n' "$@" | /usr/bin/cpio -o -H odc) >"$work/archive"
        size=$(/usr/bin/wc -c <"$work/archive")
        echo "package: compress $id"
        /usr/bin/gzip -c "$work/archive" >"$work/package/Payload"
        printf '<pkg-info format-version="2" identifier="%s" version="1" install-location="/" auth="none"><payload installKBytes="%s" numberOfFiles="%s"/></pkg-info>\n' "$id" "$(((size + 1023) / 1024))" "$count" >"$work/package/PackageInfo"
        echo "package: create XAR"
        (cd "$work/package"; /usr/bin/xar -cf "$work/application.pkg" PackageInfo Payload)
        if [ -f /Volumes/SystemRoot/trial/xar-roundtrip ]; then
            (cd "$work/package"; /Volumes/SystemRoot/trial/xar-roundtrip "$work/application.pkg")
            echo "XAR_NATIVE_MATCH $id"
        fi
        echo "package: run installer"
        /usr/sbin/installer -pkg "$work/application.pkg" -target "$target"
    fi
    echo "package: verify receipt for $id"
    /usr/bin/pkgutil --pkg-info "$id" >"$work/receipt"
    for field in "package-id: $id" "version: 1" "location: $target/"; do
        /usr/bin/grep -Fx "$field" "$work/receipt"
    done
)

object=org.darling.project.cli-install
sudo_id=org.darling.project.sudo-ordinary
if [ "$phase" = prepare ]; then
    if [ -f /Volumes/SystemRoot/trial/xar-roundtrip ]; then
        /Volumes/SystemRoot/trial/xar-roundtrip
        echo XAR_CANDIDATE_ROUNDTRIP_OK
    fi
    mkdir "$d" "$d/$object"
    /bin/cp /Volumes/SystemRoot/trial/program.o "$d/$object/program.o"
    /bin/cp -R /Volumes/SystemRoot/trial/sudo-upstream "$d/$sudo_id"
fi
install_payload "$object" "$d/target" 1 program.o
/usr/bin/cmp /Volumes/SystemRoot/trial/program.o "$d/target/program.o"
install_payload "$sudo_id" /opt/sudo-upstream 7 bin bin/sudo sbin sbin/visudo \
    etc etc/sudoers etc/sudo.conf etc/pam.d etc/pam.d/sudo libexec libexec/sudo \
    libexec/sudo/libsudo_util.0.dylib libexec/sudo/sudoers.so
echo "FORK_PACKAGE_$1"
if [ "$1" = verify ]; then
    test "$(/usr/bin/xcrun --find ld)" = /Library/Developer/DarlingCLT/usr/bin/ld
    # The installed ld is a native tool. Pass paths in its Linux VM namespace.
    for mode in automatic explicit; do
        set --
        if [ "$mode" = explicit ]; then set -- -syslibroot /trial/home/prefix; fi
        out=/trial/home/program-$mode
        echo "package: link with $mode sysroot"
        /usr/bin/xcrun ld -arch x86_64 -platform_version macos 10.15 10.15 "$@" \
            -o "$out" -lSystem "/trial/home/prefix$d/target/program.o"
        "/Volumes/SystemRoot$out" "$mode"
    done
fi
