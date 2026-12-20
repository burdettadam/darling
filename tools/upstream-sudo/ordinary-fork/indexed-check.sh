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
