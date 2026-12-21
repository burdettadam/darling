#!/bin/bash
# Run from the Darling root with the patched release and host build paths.
set -euo pipefail
upstream=$1 host=$2 fixtures=$3
installer=src/external/installer
port="$installer/src/archive"
checks=src/libarchive-xar
compile() {
    c++ -std=c++11 -Wall -Wextra -Werror -I"$port" -I"$installer/src" -I"$upstream/libarchive" \
        "$port"/{XARArchive,FileReader}.cpp "$@" -L"$host/libarchive" \
        -Wl,-rpath,"$host/libarchive" -larchive
}
python3 -c 'import gzip,sys; sys.stdout.buffer.write(gzip.compress(bytes(range(256))*512,mtime=0))' > "$host/nested-expected.gz"
compile "$checks/nested-reader-test.cpp" -o "$host/nested"
"$host/nested" "$fixtures/nested.xar" "$host/nested-expected.gz"
compile "$checks/reader-test.cpp" -o "$host/reader"
(ulimit -v 49152; "$host/reader" "$fixtures/large.pkg" "$fixtures/expected.gz" "$fixtures/cut.pkg")
compile "$checks/storage-test.cpp" -Wl,--wrap=tmpfile -o "$host/storage"
"$host/storage" "$fixtures/large.pkg"
