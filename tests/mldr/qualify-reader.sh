#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Test one unprivileged, unstripped Linux install in an isolated prefix.
set -eu
case ${1:-} in c|rust) ;; *) echo "usage: $0 c|rust /absolute/install/prefix [samples]" >&2; exit 2 ;; esac
case ${2:-} in /*) ;; *) echo "expected an absolute install prefix" >&2; exit 2 ;; esac
reader=$1
launcher=$2/bin/darling
loader=$2/libexec/darling/usr/libexec/darling/mldr
samples=${3:-10}
case $samples in ''|*[!0-9]*) exit 2 ;; esac
[ "$samples" -ge 1 ] && [ "$samples" -le 1000 ] || exit 2
if [ "$(id -u)" = 0 ] || [ -u "$launcher" ] || [ ! -x "$launcher" ] || [ ! -x "$loader" ]; then
	echo "Use a private, non-setuid installation as a regular user" >&2
	exit 2
fi

symbols=$(nm --defined-only "$loader")
printf '%s\n' "$symbols" | grep -q ' main$' || { echo "need unstripped mldr" >&2; exit 2; }
actual=c
if printf '%s\n' "$symbols" | grep -q ' bm_inspect_v1$'; then actual=rust; fi
[ "$reader" = "$actual" ] || { echo "requested $reader but found $actual" >&2; exit 2; }
unset symbols

work=$(mktemp -d /tmp/mldr.XXXXXXXX)
export HOME="$work/home" DPREFIX="$work/prefix"
mkdir "$HOME"
cd "$HOME"
if [ "${DARLING_ROOTLESS:-0}" = 1 ]; then
	unset DARLING_NONROOT
else
	export DARLING_NONROOT=1
fi

shutdown() {
	result=$?
	trap - EXIT HUP INT TERM
	if ! timeout -s KILL 40 "$launcher" shutdown </dev/null >"$work/stop" 2>&1; then
		cat "$work/stop" >&2
		echo "Shutdown failed. Retained $work" >&2
		exit 1
	fi
	cd /
	# OverlayFS can leave a private work directory after shutdown.
	if [ -d "$DPREFIX.workdir" ] && ! timeout -s KILL 40 "$launcher" remove-workdir </dev/null; then
		echo "Cannot remove the overlay work directory. Retained $work" >&2
		exit 1
	fi
	if ! rm -rf "$work"; then
		echo "Cannot clean up $work" >&2
		exit 1
	fi
	exit "$result"
}
trap shutdown EXIT
trap 'exit 1' HUP INT TERM

run() {
	expected=$1
	shift
	rc=0
	timeout -s KILL 120 "$launcher" shell "$@" </dev/null >"$work/out" 2>"$work/err" || rc=$?
	cat "$work/err" >&2
	cat "$work/out"
	if [ "$rc" -ne "$expected" ]; then
		echo "$* returned $rc, expected $expected" >&2
		exit 1
	fi
}

echo "reader $reader"
read -r start _ </proc/uptime
run 0 /bin/echo mldr-ready
read -r end _ </proc/uptime
grep -qx mldr-ready "$work/out"
awk -v a="$start" -v b="$end" 'BEGIN { printf "fresh prefix %.2f s\n", b-a }'

# Identify this prefix's launchd, even if other containers are running.
verified=false
for proc in /proc/[0-9]*; do
	[ "$(tr '\000' '\n' 2>/dev/null <"$proc/cmdline" | head -1)" = /sbin/launchd ] || continue
	grep -Fq "$DPREFIX/usr/lib/system/libsystem_kernel.dylib" "$proc/maps" || continue
	cmp "$loader" "$proc/exe"
	sha256sum "$proc/exe"
	grep '^VmHWM:' "$proc/status"
	verified=true
	break
done
$verified || { echo "cannot verify running mldr" >&2; exit 1; }

run 0 /usr/local/bin/reader-guest "$samples"
grep -qx PASS "$work/out"
run 0 /usr/local/bin/hashes
grep -Eq '^[0-9a-f]{40} [0-9a-f]{40}$' "$work/out"
run 3 /usr/local/bin/hashes --unsigned
run 0 /usr/local/bin/unsigned --unsigned
run 4 /usr/local/bin/unsigned
run 0 /usr/local/bin/shared 2
grep -q '^PASS' "$work/out"
run 1 /usr/bin/false
run 0 /bin/echo mldr-complete
grep -qx mldr-complete "$work/out"
