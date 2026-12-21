#!/bin/sh
# Shared host and guest payload qualification. Fixture generation is separate.
set -eu
probe=$1
fixtures=$2
run_probe() {
    if [ "${PAYLOAD_GUEST:-0}" = 1 ]; then
        timeout -k 5s 120 darling shell "/Volumes/SystemRoot$probe" "/Volumes/SystemRoot$1" "$2" </dev/null
    else
        "$probe" "$1" "$2"
    fi
}
for f in odc newc odc.gz newc.gz odc.concat.gz newc.concat.gz; do
    run_probe "$fixtures/$f" accept
done
for f in odc.cut newc.cut; do
    run_probe "$fixtures/$f" reject
done
echo "Passed eight positive/truncated CPIO checks"
for fmt in odc newc; do
    for suffix in "" .gz; do
        for kind in first last both; do
            run_probe "$fixtures/$fmt.link-$kind$suffix" links
        done
        run_probe "$fixtures/$fmt.link-empty$suffix" empty-links
        for kind in conflict size-conflict; do
            run_probe "$fixtures/$fmt.link-$kind$suffix" reject-early
        done
    done
    run_probe "$fixtures/$fmt.link-metadata-conflict" reject-early
done
echo "Passed 26 hardlink group checks"
# These are release gates, not expected-failure tests: fail until integrity
# is preserved by the selected backend.
failed=0
for f in odc.bad-crc.gz newc.bad-crc.gz odc.bad-size.gz newc.bad-size.gz odc.concat-bad.gz newc.concat-bad.gz odc.late-bad.gz newc.late-bad.gz; do
    if ! run_probe "$fixtures/$f" reject-early; then
        echo "BLOCKED: accepted invalid gzip trailer in $f" >&2
        failed=1
    fi
done
if [ "${PBZX_EXPERIMENTAL:-0}" = 1 ]; then
    for fmt in odc newc; do
        run_probe "$fixtures/$fmt.pbzx" accept
        run_probe "$fixtures/$fmt.link-last.pbzx" links
        run_probe "$fixtures/$fmt.bad.pbzx" reject-early
        run_probe "$fixtures/$fmt.link-last.bad.pbzx" reject-early
    done
    echo "Passed eight PBZX/CPIO integration checks"
fi
exit "$failed"
