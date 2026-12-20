#!/bin/sh
set -eu
test "$(id -u)" = 1000
test "$(awk '/^CapEff:/ {print $2}' /proc/self/status)" = 0000000000000000
test "$(awk '/^NoNewPrivs:/ {print $2}' /proc/self/status)" = 1
export DPREFIX=/trial/home/prefix DARLING_NONROOT=1 GUEST_TEST_TIMEOUT=95
guest() { /bin/sh /trial/run-contract.sh /usr/bin/darling "$@"; }
stop() { /usr/bin/timeout -k 5 40 /usr/bin/darling shutdown </dev/null; }
trap 'stop || :' EXIT
guest /usr/bin/id
guest /opt/ownership attached-stat
for phase in prepare verify; do
    if [ "$phase" = verify ]; then
        echo INDEXED_PREPARE_STOPPED
        guest /opt/ownership resumed-stat
    fi
    for file in usr/bin/sudo usr/sbin/visudo usr/bin/cvtsudoers usr/bin/sudoreplay usr/libexec/sudo/libsudo_util.0.dylib; do
        test -f "$DPREFIX/$file" && test ! -L "$DPREFIX/$file" || exit 1
        test ! -u "$DPREFIX/$file"
        test ! -g "$DPREFIX/$file"
        cmp "/usr/libexec/darling/$file" "$DPREFIX/$file"
    done
    policy=/Volumes/SystemRoot/trial/system-policy.dist
    log="$HOME/system-tools.log"
    guest /usr/sbin/visudo -c -f "$policy" >"$log" 2>&1 &&
        grep -Fx "$policy: parsed OK" "$log" || { cat "$log"; exit 1; }
    for tool in cvtsudoers sudoreplay; do
        guest "/usr/bin/$tool" -V >"$log" 2>&1 &&
            grep -Fx "$tool version 1.9.17p2" "$log" || { cat "$log"; exit 1; }
    done
    echo "INDEXED_SYSTEM_TOOLS $phase"
    # Compare the same lower mode with and without a pre-existing mirror.
    # The strict ownership contract below still requires 0:0 on links.
    root=/opt/darling-ownership-contracts
    guest /usr/bin/stat -f "PARENT_VIEW $phase %u:%g:%p %N" "$root/links" "$root/control/links" \
        "$root/control/retry/nested" "$root/fresh/links"
    for case in persistence copy-up copy-up-links fresh-links; do
        case "$case" in
            persistence|copy-up) lower=/opt/darling-ownership-contracts/lower ;;
            copy-up-links) lower=/opt/darling-ownership-contracts/links ;;
            fresh-links) lower=/opt/darling-ownership-contracts/fresh/links ;;
        esac
        guest /opt/ownership "$phase" "$case" /opt/persist "$lower" 1000 1000 0 0
    done
    stop
done
trap - EXIT
echo INDEXED_PROBES_DONE
