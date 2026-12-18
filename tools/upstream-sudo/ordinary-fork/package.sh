#!/bin/sh
# Run in the ordinary Darwin shell. The linked output stays in the disposable VM.
set -eu
umask 022
d=/opt/cli-install
id=org.darling.project.cli-install
case "$1" in
    prepare)
        mkdir "$d" "$d/files" "$d/package" "$d/target"
        /bin/cp /Volumes/SystemRoot/trial/program.o "$d/files/program.o"
        (cd "$d/files"; printf '%s\n' program.o | /usr/bin/cpio -o -H odc) >"$d/archive"
        echo "package: compress payload"
        /usr/bin/gzip -c "$d/archive" >"$d/package/Payload"
        printf '<pkg-info format-version="2" identifier="%s" version="1" install-location="/" auth="none"><payload installKBytes="1" numberOfFiles="1"/></pkg-info>\n' "$id" >"$d/package/PackageInfo"
        echo "package: create XAR"
        (cd "$d/package"; /usr/bin/xar -cf "$d/application.pkg" PackageInfo Payload)
        echo "package: run installer"
        /usr/sbin/installer -pkg "$d/application.pkg" -target "$d/target"
        ;;
    verify) ;;
    *) exit 64 ;;
esac
echo "package: verify installed object and receipt"
/usr/bin/cmp /Volumes/SystemRoot/trial/program.o "$d/target/program.o"
/usr/bin/pkgutil --pkg-info "$id" >"$d/receipt"
for field in "package-id: $id" "version: 1" "location: $d/target/"; do
    /usr/bin/grep -Fx "$field" "$d/receipt"
done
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
