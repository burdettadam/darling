#!/bin/bash
# Guest shell, isolated prefix and empty fixture directory supplied by the job.
set -euo pipefail
writer=$1
cd "$2"
for codec in none gzip bzip2 lzma; do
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

cp sample second
/usr/bin/xar -cf - sample | /usr/bin/xar -tf - > pipe.list
for option in link-same coalesce-heap distribution prop-exclude=mode no-compress=second; do
    /usr/bin/xar -cf "$option.xar" "--$option" sample second
    mkdir "$option"
    (cd "$option" && /usr/bin/xar -xf "../$option.xar")
done

/usr/bin/xar -cf sample.xip sample Content
/usr/libexec/xip_extract_cpio sample.xip > actual.cpio
cmp expected.cpio actual.cpio
echo 'PASS: xip_extract_cpio verified and unpacked the PBZX member'
