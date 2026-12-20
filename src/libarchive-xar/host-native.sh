#!/bin/bash
# Exercise native filesystem metadata on the runner's temporary filesystem.
set -euo pipefail
upstream=$1
host=$2
src=src/external/xar
cc -std=gnu11 -D_GNU_SOURCE -Wall -Wextra -Werror -Wno-deprecated-declarations \
    -I"$src/gen/include" -I"$upstream/libarchive" -I/usr/include/libxml2 \
    -fPIC -shared "$src"/compat/*.c -L"$host/libarchive" -Wl,-rpath,"$host/libarchive" \
    -Wl,-z,defs -larchive -lresolv -lxml2 -lacl -o "$host/libxar.so"
cc -std=gnu11 -D_GNU_SOURCE -I"$src/gen/include" "$src/xar/src/xar.c" \
    -L"$host" -Wl,-rpath,"$host" -lxar -o "$host/xar"
cc -I"$src/darling/include" src/libarchive-xar/libxar-test.c \
    -L"$host" -Wl,-rpath,"$host" -lxar -o "$host/api-test"
"$host/api-test" "$host/api.xar"
cd "$(mktemp -d "$host/fs.XXXXXX")"
mkdir input out
printf '#!/bin/sh\nexit 0\n' > input/script
touch input/empty
ln input/script input/hard
ln -s script input/symbolic
setfacl -m u:65534:r-- input/script
python3 - <<'PY'
import os
for member in ['input/script', 'input/empty']:
    os.setxattr(member, 'user.fixture', b'x' * 2048)
PY
"$host/xar" -cf tree.xar input
(cd out && "$host/xar" -xf ../tree.xar)
cmp input/script out/input/script
test out/input/script -ef out/input/hard
test "$(readlink out/input/symbolic)" = script
getfacl -cn input/script > before
getfacl -cn out/input/script > after
diff -u before after
python3 - <<'PY'
import os
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path
for member in ['input/script', 'input/empty']:
    if os.getxattr('out/' + member, 'user.fixture') != b'x' * 2048:
        raise ValueError(member)
data = Path('tree.xar').read_bytes()
toc = ET.fromstring(zlib.decompress(data[28:]))
if toc.findtext('.//data/contents/interpreter') != '/bin/sh':
    raise ValueError('Missing script metadata')
for entry in toc.findall('.//file'):
    if entry.find('ea') is not None and entry.findall('.//name')[-1] != entry.find('name'):
        raise ValueError('Legacy reader would select the attribute name')
PY
"$host/xar" --toc-cksum=none -cf unsigned.xar input/script
if "$host/xar" -tf unsigned.xar; then exit 1; fi
echo 'PASS: native ACLs, extended attributes, links, script metadata and unhashed TOC rejection'

"$host/xar" -cf implicit.xar input/script
mkdir implicit
(cd implicit && umask 027 && "$host/xar" -xf ../implicit.xar)
test "$(stat -c %a implicit/input)" = 750
cmp input/script implicit/input/script
echo 'PASS: implicit parent directory honors umask'

if "$host/xar" -cf /dev/full input/script; then exit 1; fi
echo 'PASS: native writer reports output failure'
