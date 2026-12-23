#!/usr/bin/env python3
import importlib.util
import io
from pathlib import Path
import tarfile
import tempfile

spec = importlib.util.spec_from_file_location("rust_handoff", Path(__file__).resolve().parent.parent / "ci-rust-helper-handoff.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
with tempfile.TemporaryDirectory() as d:
    root = Path(d)
    bound = {"sha": "a"*40, "run": "1", "attempt": "2", "work": "/tmp/fixture"}
    raw = {name: b"\x7fELF" + name.encode() for name in m.NAMES}
    receipt = {"format": 1, "identity": bound, "sources": {}, "tools": {}, "build": {},
               "static_inputs": {}, "binaries": {name:m.reference(data) for name,data in raw.items()}}
    archive = root / "valid.tar.gz"
    m.pack(root, archive, receipt, raw)
    assert m.unpack(archive, bound) == (receipt, raw)
    def rejects(path, identity):
        try: m.unpack(path, identity)
        except ValueError: return
        raise AssertionError("unsafe helper archive accepted")
    rejects(archive, {**bound, "attempt": "3"})
    for variant in ("traversal", "corrupt", "hardlink"):
        bad = root / (variant + ".tar.gz")
        with tarfile.open(archive, "r:gz") as source, tarfile.open(bad, "w:gz") as out:
            for member in source:
                data = source.extractfile(member)
                if member.name == m.NAMES[0]:
                    if variant == "corrupt": data = io.BytesIO(b"x"*member.size)
                    elif variant == "hardlink":
                        member.type, member.linkname, member.size = tarfile.LNKTYPE, m.NAMES[1], 0
                        data = None
                out.addfile(member, data)
            if variant == "traversal":
                member=tarfile.TarInfo("../escape")
                member.size=1
                out.addfile(member,io.BytesIO(b"x"))
        rejects(bad,bound)
print("Rust helper transport boundaries passed")
