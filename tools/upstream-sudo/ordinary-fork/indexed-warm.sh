#!/bin/sh
set -eu
export DPREFIX=/trial/home/prefix DARLING_NONROOT=1 GUEST_TEST_TIMEOUT=95
/bin/sh /trial/run-contract.sh /usr/bin/darling /usr/bin/id
/usr/bin/timeout -k 5 40 /usr/bin/darling shutdown </dev/null
/bin/sh /trial/copied-runtime.sh
echo INDEXED_RUNTIME_INITIAL
test ! -L "$DPREFIX/opt"
mkdir -p "$DPREFIX/opt/darling-ownership-contracts"
cp /trial/ownership "$DPREFIX/opt/ownership"
cp /trial/pam-tty "$DPREFIX/opt/pam-tty"
echo INDEXED_WARM_STOPPED
