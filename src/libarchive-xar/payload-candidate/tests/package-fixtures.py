"""Generate script-free XAR packages from independent CPIO/PBZX fixtures."""
import pathlib
import struct
import sys
import xml.etree.ElementTree as ET
import zlib


def flat_package(path, payload, identifier, files=4):
    info = (f'<?xml version="1.0" encoding="utf-8"?>'
            f'<pkg-info format-version="2" identifier="{identifier}" version="1.0" '
            f'install-location="/" auth="root"><payload installKBytes="1" '
            f'numberOfFiles="{files}"/></pkg-info>').encode()
    xar = ET.Element("xar")
    toc = ET.SubElement(xar, "toc")
    for i, (name, data, offset) in enumerate(
            (("PackageInfo", info, len(payload)), ("Payload", payload, 0)), 1):
        f = ET.SubElement(toc, "file", id=str(i))
        ET.SubElement(f, "name").text = name
        ET.SubElement(f, "type").text = "file"
        entry = ET.SubElement(f, "data")
        for key, value in (("length", len(data)), ("offset", offset), ("size", len(data))):
            ET.SubElement(entry, key).text = str(value)
        ET.SubElement(entry, "encoding", style="application/octet-stream")
    xml = ET.tostring(xar)
    packed = zlib.compress(xml)
    path.write_bytes(struct.pack(">4sHHQQI", b"xar!", 28, 1, len(packed), len(xml), 0)
                     + packed + payload + info)


def generate(root):
    for fmt in ("odc", "newc"):
        for kind, suffix in (("plain", ""), ("gzip", ".gz"), ("pbzx", ".pbzx")):
            stem = f"{fmt}-{kind}"
            flat_package(root / (stem + ".pkg"),
                         (root / (fmt + ".link-last" + suffix)).read_bytes(),
                         "org.darling.test.archive." + stem)
        for kind, suffix in (("conflict", ".link-conflict"), ("badpbzx", ".link-last.bad.pbzx")):
            stem = f"{fmt}-{kind}"
            flat_package(root / (stem + ".pkg"), (root / (fmt + suffix)).read_bytes(),
                         "org.darling.test.archive." + stem)


if __name__ == "__main__":
    generate(pathlib.Path(sys.argv[1]))
