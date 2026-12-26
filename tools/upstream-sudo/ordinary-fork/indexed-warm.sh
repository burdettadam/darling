#!/bin/sh
set -eu
export DPREFIX=/trial/home/prefix DARLING_NONROOT=1 GUEST_TEST_TIMEOUT=95
/bin/sh /trial/run-contract.sh /usr/bin/darling /usr/bin/id
/usr/bin/timeout -k 5 40 /usr/bin/darling shutdown </dev/null
/bin/sh /trial/copied-runtime.sh
echo INDEXED_RUNTIME_INITIAL
# Age only the ordinary disposable copy. Keep the signed bytes intact.
tool="$DPREFIX/usr/bin/cvtsudoers"
installed=/usr/libexec/darling/usr/bin/cvtsudoers
test -f "$tool" && test ! -L "$tool" || exit 1
test "$(stat -c '%u:%g:%a:%h' "$tool")" = 1000:1000:755:1
cmp "$installed" "$tool"
mkdir "$HOME/update"
cp "$installed" "$HOME/update/cvtsudoers"
touch -t 200001010000 "$tool"
test "$installed" -nt "$tool"
before=$(stat -c '%d:%i:%a:%Y:%Z' "$tool")
/trial/mirror interrupt-refresh
test "$(stat -c '%d:%i:%a:%Y:%Z' "$tool")" = "$before"
cmp "$installed" "$tool"
echo INDEXED_REFRESH_RETAINED
test ! -L "$DPREFIX/opt"
mkdir -p "$DPREFIX/opt/darling-ownership-contracts"
cp /trial/ownership "$DPREFIX/opt/ownership"
cp /trial/event-monitor /trial/event-relay /trial/event-nopty /trial/event-conversation "$DPREFIX/opt/"
cp /trial/pam-tty "$DPREFIX/opt/pam-tty"
echo INDEXED_WARM_STOPPED
