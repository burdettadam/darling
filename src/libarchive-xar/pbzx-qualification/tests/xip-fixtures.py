"""Synthetic XIP containers with exact, mixed, malformed and ambiguous Content."""
import pathlib
import struct
import sys
import xml.etree.ElementTree as ET
import zlib
import hashlib
import lzma

root = pathlib.Path(sys.argv[1])
def container(path, members, bad_checksum=False):
    xar = ET.Element("xar")
    toc = ET.SubElement(xar, "toc")
    heap = bytearray()
    for i, (name, data) in enumerate(members, 1):
        f = ET.SubElement(toc, "file", id=str(i))
        ET.SubElement(f, "name").text = name
        ET.SubElement(f, "type").text = "file"
        d = ET.SubElement(f, "data")
        for key, value in (("length", len(data)), ("offset", len(heap)), ("size", len(data))):
            ET.SubElement(d, key).text = str(value)
        ET.SubElement(d, "encoding", style="application/octet-stream")
        ET.SubElement(d, "archived-checksum", style="sha1").text = ("0" * 40 if bad_checksum else hashlib.sha1(data).hexdigest())
        ET.SubElement(d, "extracted-checksum", style="sha1").text = hashlib.sha1(data).hexdigest()
        heap += data
    xml = ET.tostring(xar)
    packed = zlib.compress(xml)
    path.write_bytes(struct.pack(">4sHHQQI", b"xar!", 28, 1, len(packed), len(xml), 0)
                     + packed + heap)

for fmt in ("odc", "newc"):
    payload = (root / (fmt + ".pbzx")).read_bytes()
    container(root / (fmt + ".xip"), [("Metadata", b"fixture"), ("Content", payload)])
    container(root / (fmt + "-trailing.xip"), [("Content", (root / (fmt + ".bad.pbzx")).read_bytes())])
    container(root / (fmt + "-prefix.xip"), [("Content-prefix", payload)])
    container(root / (fmt + "-duplicate.xip"), [("Content", payload), ("Content", payload)])
    container(root / (fmt + "-checksum.xip"), [("Content", payload)], bad_checksum=True)
    compressed = lzma.compress((root / fmt).read_bytes())
    legacy = b"pbzx" + struct.pack(">QQQ", 1 << 24, 0, len(compressed)) + compressed
    container(root / (fmt + "-legacy.xip"), [("Content", legacy)])
