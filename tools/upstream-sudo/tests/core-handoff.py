import importlib.util
import io
from pathlib import Path
import tarfile
import tempfile
import shutil

spec = importlib.util.spec_from_file_location("handoff", Path(__file__).resolve().parent.parent / "ci-core-handoff.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
c = m.contract
bound = {"root_commit": "a"*40, "server_commit": "b"*40, "xnu_commit": "c"*40,
         "run_id": "1", "run_attempt": "1", "profile": "selected-fork"}
with tempfile.TemporaryDirectory() as directory:
    parent = Path(directory)
    root = parent / "selected"
    (root / "runtime").mkdir(parents=True)
    (root / "images").mkdir()
    def write(name, raw, mode=0o644):
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw)
        p.chmod(mode)
        return c.reference(raw)
    for name in (c.MLDR, *c.CORE_IMAGES):
        write("runtime/" + name, name.encode())
    (root / "runtime/usr/lib/libSystem.dylib").symlink_to("libSystem.B.dylib")
    manifest = c.tree_manifest(root / "runtime")
    native = write("mldr-native-build", b"native ELF", 0o555)
    guest = c.reference((root / "runtime" / c.MLDR).read_bytes())
    stages = {"built": native, "installed": native, "packaged": guest}
    core = {key: bound[key] for key in ("root_commit", "server_commit", "xnu_commit")}
    core.update(format=1, kind="darling-initial-macho-core-build", status="completed",
                stubs=False, macho_guest_executed=False, selected_fork=True,
                mldr=guest, mldr_stages=stages)
    inventory = {"format": 1, "kind": c.CORE_INVENTORY_KIND, "selected_fork": True,
                 "sources": {"repositories": {".": {"commit": bound["root_commit"]},
                    "src/external/darlingserver": {"commit": bound["server_commit"]},
                    "src/external/xnu": {"commit": bound["xnu_commit"]}}},
                 "mldr_stages": stages}
    core["core_inventory"] = write("core-build-inventory.json", c.pack_core_inventory(inventory))
    core["runtime_manifest"] = write("runtime-manifest.json", c.encoded(manifest))
    core["native_runtime"] = write("native-runtime.json", b"{}")
    core["images"] = {name: write("images/" + name, name.encode(), 0o444) for name in c.CASES}
    write("core-build-receipt.json", c.encoded(core))
    archive = parent / "handoff.tar.gz"
    m.package(root, archive, bound)
    restored = parent / "restored"
    m.restore(archive, restored, bound)
    assert (restored / "runtime/usr/lib/libSystem.dylib").is_symlink()
    assert c.tree_manifest(restored / "runtime") == manifest
    def refusal(path, target, identity):
        try:
            m.restore(path, target, identity)
        except ValueError:
            return
        raise AssertionError("unsafe archive accepted")
    refusal(archive, parent / "wrong-run", {**bound, "run_attempt": "2"})
    refusal(archive, parent / "wrong-profile", {**bound, "profile": "selected-child-exec"})
    primary = parent / "primary"
    shutil.copytree(root, primary, symlinks=True)
    child = {**core, "selected_child_exec": True}
    child["images"] = {**core["images"], c.REPLACEMENT_IMAGE: write("images/" + c.REPLACEMENT_IMAGE, b"child", 0o444)}
    child_inventory = {**inventory, "selected_child_exec": True}
    (root / "core-build-inventory.json").write_bytes(c.pack_core_inventory(child_inventory))
    child["core_inventory"] = c.reference((root / "core-build-inventory.json").read_bytes())
    (root / "core-build-receipt.json").write_bytes(c.encoded(child))
    child_bound = {**bound, "profile": "selected-child-exec"}
    child_archive = parent / "child.tar.gz"
    m.package(root, child_archive, child_bound)
    m.restore(child_archive, parent / "restored-child", child_bound)
    refusal(child_archive, parent / "wrong-parent-profile", bound)
    pair = parent / "pair.tar.gz"
    m.package_pair(primary, root, pair, bound)
    for identity, expected in ((bound, primary), (child_bound, root)):
        target = parent / ("pair-" + identity["profile"])
        m.restore_pair(pair, target, identity)
        assert c.tree_manifest(target / "runtime") == manifest
        assert (target / "core-build-receipt.json").read_bytes() == (expected / "core-build-receipt.json").read_bytes()
        assert (target / "core-build-inventory.json").read_bytes() == (expected / "core-build-inventory.json").read_bytes()
        assert (target / "images" / c.REPLACEMENT_IMAGE).exists() == (identity == child_bound)
    with tarfile.open(pair, "r:gz") as packed:
        names = packed.getnames()
        assert names.count("common/runtime/" + c.MLDR) == 1
        assert not any(n.startswith("selected-fork/runtime/") or n.startswith("selected-child-exec/runtime/") for n in names)
    def pair_refusal(path, target, identity):
        try:
            m.restore_pair(path, target, identity)
        except ValueError:
            return
        raise AssertionError("unsafe paired archive accepted")
    pair_refusal(pair, parent / "wrong-pair-run", {**bound, "run_attempt": "2"})
    pair_refusal(pair, parent / "invalid-pair-profile", {**bound, "profile": "unknown"})
    bad_pair = parent / "bad-pair.tar.gz"
    with tarfile.open(pair, "r:gz") as original, tarfile.open(bad_pair, "w:gz") as out:
        for member in original:
            source = original.extractfile(member) if member.isfile() else None
            if member.name == "selected-child-exec/images/" + c.REPLACEMENT_IMAGE:
                source = io.BytesIO(b"wrong")
            out.addfile(member, source)
    pair_refusal(bad_pair, parent / "corrupt-other-profile", bound)
    split = parent / "split"
    m.package_split(primary, root, split, bound)
    common = split / "common.tar.gz"
    for identity, expected in ((bound, primary), (child_bound, root)):
        overlay = split / (identity["profile"] + ".tar.gz")
        target = parent / ("split-" + identity["profile"])
        m.restore_split(common, overlay, target, identity)
        assert c.tree_manifest(target / "runtime") == manifest
        assert (target / "core-build-receipt.json").read_bytes() == (expected / "core-build-receipt.json").read_bytes()
        assert (target / "core-build-inventory.json").read_bytes() == (expected / "core-build-inventory.json").read_bytes()
        assert (target / "images" / c.REPLACEMENT_IMAGE).exists() == (identity == child_bound)
        with tarfile.open(overlay, "r:gz") as packed:
            assert not any("/runtime/" in name for name in packed.getnames())
    def split_refusal(common, overlay, target, identity):
        try:
            m.restore_split(common, overlay, target, identity)
        except ValueError:
            return
        raise AssertionError("unsafe split archive accepted")
    split_refusal(common, split / "selected-child-exec.tar.gz", parent / "cross-overlay", bound)
    split_refusal(common, split / "selected-fork.tar.gz", parent / "wrong-split-attempt", {**bound, "run_attempt": "2"})
    corrupt = parent / "corrupt-split.tar.gz"
    with tarfile.open(common, "r:gz") as original, tarfile.open(corrupt, "w:gz") as out:
        for member in original:
            source = original.extractfile(member) if member.isfile() else None
            if member.name == "common/runtime/" + c.MLDR:
                source = io.BytesIO(b"x" * member.size)
            out.addfile(member, source)
    split_refusal(corrupt, split / "selected-fork.tar.gz", parent / "bad-common", bound)
    bad = parent / "bad.tar.gz"
    with tarfile.open(archive, "r:gz") as original, tarfile.open(bad, "w:gz") as out:
        for member in original:
            out.addfile(member, original.extractfile(member) if member.isfile() else None)
        item=tarfile.TarInfo("../outside")
        item.size=1
        out.addfile(item, io.BytesIO(b"x"))
    refusal(bad, parent / "unsafe", bound)
    assert not (parent / "outside").exists()
print("selected core handoff boundaries passed")
