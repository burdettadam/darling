"""Generate a script-free flat package with a large gzip-compressed odc payload."""
import gzip
import lzma
import random
import struct
import sys
import zlib
from pathlib import Path


def odc(name, data, inode):
    path = name.encode() + b'\0'
    header = '070707' + ''.join(f'{x:06o}' for x in (0, inode, 0o100644, 0, 0, 1, 0))
    header += f'{0:011o}{len(path):06o}{len(data):011o}'
    return header.encode() + path + data


def xip_fixture(root):
    data = random.Random(87).randbytes(32763)
    cpio = odc('example.bin', data, 1) + odc('TRAILER!!!', b'', 0)
    block = lzma.compress(cpio, format=lzma.FORMAT_XZ)
    (root / 'expected.cpio').write_bytes(cpio)
    (root / 'Content').write_bytes(b'pbzx' + struct.pack('>QQQ', 1 << 24, 0, len(block)) + block)


def generate(root):
    data = random.Random(731).randbytes(24 * 1024 * 1024 + 71)
    (root / 'expected.bin').write_bytes(data)
    payload = gzip.compress(odc('example.bin', data, 1) + odc('TRAILER!!!', b'', 0), mtime=0)
    (root / 'expected.gz').write_bytes(payload)
    info = (b'<?xml version="1.0" encoding="utf-8"?>'
            b'<pkg-info format-version="2" identifier="org.darling.test.xarreader" '
            b'version="1.0" install-location="/" auth="root">'
            b'<payload installKBytes="24577" numberOfFiles="1"/></pkg-info>')
    compressed = zlib.compress(payload)
    # Put metadata last in the heap to require a backward seek to Payload.
    xml = (f'<xar><toc><file id="1"><name>PackageInfo</name><type>file</type>'
           f'<data><length>{len(info)}</length><offset>{len(compressed)}</offset>'
           f'<size>{len(info)}</size><encoding style="application/octet-stream"/></data></file>'
           f'<file id="2"><name>Payload</name><type>file</type><mode>0640</mode>'
           f'<data><length>{len(compressed)}</length><offset>0</offset>'
           f'<size>{len(payload)}</size><encoding style="application/x-gzip"/></data>'
           f'</file>'
           f'<file id="3"><name>Explicit</name><type>file</type><mode>0777</mode></file>'
           f'<file id="4"><name>Zero</name><type>file</type><mode>0000</mode></file>'
           f'</toc></xar>').encode()
    toc = zlib.compress(xml)
    with (root / 'large.pkg').open('wb') as out:
        out.write(struct.pack('>4sHHQQI', b'xar!', 28, 1, len(toc), len(xml), 0))
        out.write(toc)
        out.write(compressed)
        out.write(info)


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--xip':
        xip_fixture(Path(sys.argv[2]))
    else:
        generate(Path(sys.argv[1]))
