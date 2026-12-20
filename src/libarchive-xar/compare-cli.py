"""Check actual XAR headers, TOC and member integrity independently of exit status."""
import hashlib
import stat
import struct
import sys
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path


def require(condition, path):
    if not condition:
        raise ValueError(f"Unexpected archive or member metadata in {path}")


def check(path, algorithm, digest, encoding, expected):
    data = path.read_bytes()
    magic, start, version, length, size, kind = struct.unpack(">4sHHQQI", data[:28])
    require((magic, version, kind) == (b"xar!", 1, algorithm), path)
    compressed = data[start:start + length]
    xml = zlib.decompress(compressed)
    require(len(xml) == size, path)
    toc = ET.fromstring(xml).find("toc")
    heap = data[start + length:]
    checksum = toc.find("checksum")
    offset = int(checksum.findtext("offset"))
    stored = heap[offset:offset + int(checksum.findtext("size"))]
    require(checksum.get("style") == digest and stored == hashlib.new(digest, compressed).digest(), path)
    member, = toc.findall("file")
    require(member.findtext("name") == "sample" and member.findtext("type") == "file", path)
    require(int(member.findtext("mode"), 8) == 0o640, path)
    require(member.findtext("mtime") == "2020-09-13T12:26:40Z", path)
    content = member.find("data")
    require(content.find("encoding").get("style") == "application/" + encoding, path)
    require(int(content.findtext("size")) == len(expected), path)
    start = int(content.findtext("offset"))
    packed = heap[start:start + int(content.findtext("length"))]
    for key, value in (("archived", packed), ("extracted", expected)):
        node = content.find(key + "-checksum")
        require(node.get("style") == digest and node.text == hashlib.new(digest, value).hexdigest(), path)


def main(root):
    expected = (root / "sample").read_bytes()
    for codec, encoding in (("none", "octet-stream"), ("gzip", "x-gzip"), ("bzip2", "x-bzip2"), ("lzma", "x-lzma")):
        for algorithm, digest in ((1, "sha1"), (3, "sha256"), (4, "sha512")):
            key = f"{codec}-{digest}"
            for producer in ("cli", "libarchive"):
                check(root / f"{producer}-{key}.xar", algorithm, digest, encoding, expected)
            require((root / f"{key}.list").read_text().splitlines() == ["sample"], key)
            output = root / key / "sample"
            require(output.read_bytes() == expected and stat.S_IMODE(output.stat().st_mode) == 0o640, output)
            print(f"PASS: XAR creation, listing, extraction, metadata and checksums {key}")


    require((root / "pipe.list").read_text().splitlines() == ["sample"], "standard streams")
    for option in ("link-same", "coalesce-heap", "distribution", "prop-exclude=mode", "no-compress=second"):
        first = root / option / "sample"
        second = root / option / "second"
        require(first.read_bytes() == second.read_bytes() == expected, option)
        require(first.samefile(second) == (option == "link-same"), option)
        data = (root / f"{option}.xar").read_bytes()
        toc = ET.fromstring(zlib.decompress(data[28:])).find("toc")
        files = {f.findtext("name"): f for f in toc.findall("file")}
        require(set(files) == {"sample", "second"}, option)
        a, b = files["sample"], files["second"]
        if option == "coalesce-heap":
            require(a.findtext("data/offset") == b.findtext("data/offset"), option)
        elif option == "distribution":
            require(all({n.tag for n in f} == {"type", "name", "mode", "data"} for f in (a, b)), option)
        elif option == "prop-exclude=mode":
            require(all(f.find("mode") is None for f in (a, b)), option)
        elif option == "no-compress=second":
            require(a.find("data/encoding").get("style") == "application/x-gzip", option)
            require(b.find("data/encoding").get("style") == "application/octet-stream", option)
        print(f"PASS: native XAR option {option}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
