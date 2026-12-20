#!/bin/bash
# Guest shell, isolated prefix and empty fixture directory supplied by the job.
set -euo pipefail
writer=$1
cd "$2"
for codec in none gzip bzip2; do
    for digest in sha1 sha256 sha512; do
        key="$codec-$digest"
        /usr/bin/xar --compression="$codec" --toc-cksum="$digest" --file-cksum="$digest" \
            -cf "cli-$key.xar" sample
        "$writer" "cli-$key.xar"
        "$writer" "libarchive-$key.xar" "$codec" "$digest"
        /usr/bin/xar -tf "libarchive-$key.xar" > "$key.list"
        mkdir "$key"
        (cd "$key" && /usr/bin/xar -xf "../libarchive-$key.xar")
    done
done
