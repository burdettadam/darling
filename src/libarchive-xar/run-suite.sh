#!/bin/bash
# Run the installed command and its installed receipt utility in a fresh prefix.
set -eu
fixtures=$1
suite=$2
test /usr/bin/pkgutil -ef /usr/bin/installer
test /usr/sbin/installer -ef /usr/bin/installer
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
# Preserve the absolute fixture paths used when building the packages.
if [ ! -d "$fixtures" ]; then
    cp -R "/Volumes/SystemRoot$fixtures" "$fixtures"
fi
test -f "$fixtures/choices.pkg"
/bin/bash "$suite" run "$fixtures" /usr/sbin/installer "${3:-all}"
