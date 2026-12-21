#!/bin/bash
# Only run on the disposable hosted runner. The UI test sends keystrokes.
set -euo pipefail
[[ "$RUNNER_ENVIRONMENT" == github-hosted ]]
export DPREFIX="$RUNNER_TEMP/xar-gui-prefix" DARLING_APPKIT_BACKEND=x11
unset DISPLAY WAYLAND_DISPLAY XAUTHORITY
display=$(mktemp "$RUNNER_TEMP/xar-display.XXXXXX")
Xvfb -displayfd 3 -screen 0 1920x1080x24 -nolisten tcp +extension RANDR 3>"$display" &
server=$!
cleanup() {
    if [[ -n ${DISPLAY:-} ]]; then timeout 30 darling shutdown || true; fi
    if [[ -n ${wm:-} ]]; then kill "$wm" 2>/dev/null || true; fi
    kill "$server" 2>/dev/null || true
}
trap cleanup EXIT
for i in {1..100}; do
    [[ -s "$display" ]] && break
    kill -0 "$server"
    sleep .1
done
grep -Eq '^[0-9]+$' "$display"
export DISPLAY=":$(cat "$display")"
openbox --sm-disable &
wm=$!
for i in {1..100}; do
    if xprop -root _NET_SUPPORTING_WM_CHECK | grep -q 'window id'; then break; fi
    sleep .1
done
xprop -root _NET_SUPPORTING_WM_CHECK | grep -q 'window id'
timeout -k 10s 180 bash tests/installer-ui.sh | tee "$RUNNER_TEMP/gui.log"
grep -Fx 'all passed' "$RUNNER_TEMP/gui.log"
