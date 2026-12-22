import importlib.util
import io
from pathlib import Path
import tarfile
import tempfile

spec = importlib.util.spec_from_file_location("proof", Path(__file__).resolve().parent.parent / "ci-server-handoff.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
with tempfile.TemporaryDirectory() as d:
    base = Path(d)
    producer = base / "producer"; producer.mkdir()
    names = ["server-startup/darlingserver", "server-startup-build/build/compile_commands.json"]
    rows = {}
    for name in names:
        path = producer / name; path.parent.mkdir(parents=True, exist_ok=True)
        data = name.encode(); path.write_bytes(data)
        rows[name] = {**m.ref(data), "mode": 0o555 if name.endswith("darlingserver") else 0o444}
    bound = {"source": "a"*40, "run": "1", "attempt": "1", "profile": "selected-native-server",
             "work": "/test"}
    archive = base / "proof.tar.gz"; m.write_bundle(producer, archive, bound, rows)
    restored = base / "restored"; restored.mkdir()
    assert m.read_bundle(restored, archive, bound) == rows
    assert (restored / names[0]).stat().st_mode & 0o777 == 0o555
    def refused(archive, new, identity):
        dest = base / new; dest.mkdir()
        try:
            m.read_bundle(dest, archive, identity)
        except ValueError:
            return
        raise AssertionError("unsafe proof accepted")
    refused(archive, "wrong", {**bound, "attempt": "2"})
    bad = base / "bad.tar.gz"
    with tarfile.open(archive, "r:gz") as src, tarfile.open(bad, "w:gz") as dst:
        for item in src:
            dst.addfile(item, src.extractfile(item))
        item = tarfile.TarInfo("../escape"); item.size = 1
        dst.addfile(item, io.BytesIO(b"x"))
    refused(bad, "bad", bound)
    assert not (base / "escape").exists()
print("native proof artifact boundaries passed")
