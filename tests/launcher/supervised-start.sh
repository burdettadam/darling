#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Disposable installed VM only. The fixture controls the policy and service
# state externally. Run as its ordinary login user with a fresh prefix.
set -eu
case "${1-}" in
    unavailable) expected='The Darling startup request could not be sent' ;;
    timeout) expected='The Darling startup request ended without a confirmed result' ;;
    denied) expected='The supervisor denied the Darling startup request' ;;
    challenge) expected='The supervisor requires authentication for Darling startup' ;;
    *) exit 64 ;;
esac
test "$(id -u)" = 1000
test "$(id -g)" = 1000
export DARLING_NONROOT=1 DPREFIX=/trial/home/intake
unset DARLING_JOIN_ONLY
untouched() { test ! -e "$DPREFIX" && test ! -L "$DPREFIX"; }
untouched
rc=0
DARLING_JOIN_ONLY=1 darling shell /usr/bin/true || rc=$?
test "$rc" = 1
untouched
rc=0
message=$(darling shell /usr/bin/true 2>&1) || rc=$?
test "$rc" = 1
test "$message" = "$expected"
untouched
