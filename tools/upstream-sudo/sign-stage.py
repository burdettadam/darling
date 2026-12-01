#!/usr/bin/env python3
"""Sign staged Mach-O files without executing them; record signature load commands."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys

signer, stage = sys.argv[1], Path(sys.argv[2]).resolve()
images = []
for path in sorted(stage.rglob("*")):
    if not path.is_file() or path.is_symlink():
        continue
    with path.open("rb") as stream:
        magic = stream.read(4)
    if magic == b"\xcf\xfa\xed\xfe":
        images.append(path)
if not images:
    raise SystemExit("No thin x86_64 Mach-O images found in staged installation")
subprocess.run([signer, *map(str, images)], check=True)
manifest = []
for path in images:
    data = path.read_bytes()
    header = struct.unpack_from("<8I", data)
    if header[1] != 0x01000007:
        raise SystemExit(f"Unexpected target architecture: {path}")
    offset = 32
    signature = None
    for _ in range(header[4]):
        command, length = struct.unpack_from("<II", data, offset)
        if command == 0x1D:
            _, _, signature_offset, signature_size = struct.unpack_from("<IIII", data, offset)
            signature = {"offset": signature_offset, "size": signature_size}
        offset += length
    if not signature or not signature["size"]:
        raise SystemExit(f"Missing LC_CODE_SIGNATURE after signing: {path}")
    manifest.append({"path": str(path.relative_to(stage)), "sha256": hashlib.sha256(data).hexdigest(), "code_signature": signature})
print(json.dumps({"target": "x86_64-apple-macos10.15", "guest_execution": False, "images": manifest}, indent=2))
