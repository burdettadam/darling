"""Generate deterministic nested XAR inputs for the isolated guest probe."""

import bz2
import gzip
import struct
import sys
import zlib
from pathlib import Path


def make_package():
    # A compressed outer member must preserve the inner gzip stream verbatim.
    payload = gzip.compress(bytes(range(256)) * 512, mtime=0)
    heap = bytearray()
    nodes = []

    def member(number, name, mode, data, encoding, pack):
        raw = pack(data)
        nodes.append(
            f'<file id="{number}"><name>{name}</name><type>file</type>'
            f'<mode>{mode}</mode><data><length>{len(raw)}</length>'
            f'<offset>{len(heap)}</offset><size>{len(data)}</size>'
            f'<encoding style="application/{encoding}"/></data></file>'
        )
        heap.extend(raw)

    member(1, 'PackageInfo', '0644', b'<pkg-info/>', 'octet-stream', bytes)
    nodes.append('<file id="2"><name>Contents</name><type>directory</type><mode>0755</mode>')
    member(3, 'Payload', '0640', payload, 'x-gzip', zlib.compress)
    member(4, 'Scripts', '0750', payload, 'x-bzip2', bz2.compress)
    nodes.append('</file>')
    xml = ('<?xml version="1.0"?><xar><toc>' + ''.join(nodes) + '</toc></xar>').encode()
    toc = zlib.compress(xml)
    return struct.pack('>4sHHQQI', b'xar!', 28, 1, len(toc), len(xml), 0) + toc + heap


if __name__ == '__main__':
    Path(sys.argv[1]).write_bytes(make_package())
