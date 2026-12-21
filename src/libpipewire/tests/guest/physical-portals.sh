#!/usr/bin/env bash
# Run from the graphical Linux session with a matching PipeWire-enabled
# Darling GUI build installed. Supply the path to darling-skills guest-cc.sh.
set -euo pipefail
if [[ $# != 1 || ! -x $1 || ! -t 0 ]]; then
    echo "Usage from an interactive desktop: bash $0 /path/to/guest-cc.sh" >&2
    exit 2
fi
if [[ -z ${WAYLAND_DISPLAY:-}${DISPLAY:-} || -z ${XDG_RUNTIME_DIR:-} || ! -S $XDG_RUNTIME_DIR/pipewire-0 ]]; then
    echo "A graphical desktop and its PipeWire server are required." >&2
    exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
"$1" -o "$work/camera" "$here/avcapture_camera.m" -fblocks -lobjc \
    -framework Foundation -framework AVFoundation -framework CoreMedia -framework CoreVideo
"$1" -o "$work/display" "$here/screen_capture.m" -lobjc \
    -framework Foundation -framework CoreGraphics -framework CoreFoundation

echo "Use a physical camera as the first video source. Verify the device name after capture."
echo "Show a non-uniform test pattern on the main display and hide private content."
echo "Frames stay in memory. Approve the camera and main display prompts yourself."
read -r -p "Confirm this setup and start capture [yes/no] " answer
[[ $answer == yes ]] || exit 2
run_probe() {
    local probe=$1 expectation=$2
    timeout -k 5 120 darling shell env "XDG_RUNTIME_DIR=$XDG_RUNTIME_DIR" \
        "DBUS_SESSION_BUS_ADDRESS=${DBUS_SESSION_BUS_ADDRESS:-unix:path=$XDG_RUNTIME_DIR/bus}" \
        "/Volumes/SystemRoot$work/$probe" "$expectation" </dev/null | tr -d '\r' | tee "$work/$probe.log"
    grep -qx PASS "$work/$probe.log"
}
run_probe camera expect-cameras
read -r -p "Was the listed device the physical camera [yes/no]? " answer
[[ $answer == yes ]] || exit 2
run_probe display expect-image
grep -qx 'non-uniform 1' "$work/display.log"
echo "PASS: physical camera frames and non-uniform display capture"
