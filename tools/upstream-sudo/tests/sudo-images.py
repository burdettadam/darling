"""Exercise the real signing receipt reader and generation payload recorder."""
import io
import json
from pathlib import Path
import runpy
import shutil
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
api = runpy.run_path(str(HERE / "native-ownership/sudo-images.py"))
fixture = runpy.run_path(str(HERE / "pam-contracts/test-inputs.py"))
parser = runpy.run_path(str(HERE.parents[1] / "cmake/guest-metadata-payloads.py"))


class Images(unittest.TestCase):
    def setUp(self):
        case = fixture["Inputs"]()
        case.setUp()
        self.addCleanup(case.doCleanups)
        self.case = case
        case.stage_protected_images()
        sample = b"# disposable sample\n"
        (case.sudo_stage / api["SAMPLE"]).write_bytes(sample)
        pin = patch.dict(api["profile"], SAMPLE_SHA256=api["digest"](sample))
        pin.start()
        self.addCleanup(pin.stop)
        buf = io.BytesIO()
        api["send"](case.work, case.source_sha, buf)
        self.raw = buf.getvalue()

    def test_reject_changed_stage(self):
        (self.case.sudo_stage / "opt/sudo-upstream/bin/sudo").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            api["send"](self.case.work, self.case.source_sha, io.BytesIO())

    def test_refuse_invalid_stream(self):
        for raw in (self.raw[:-1], self.raw + b"x", b"END\n", self.raw.replace(b"/bin/", b"/../"),
                    self.raw[:-4] + self.raw, self.raw.replace(b"\xcf\xfa", b"xx")):
            with self.assertRaises(ValueError):
                api["receive"](io.BytesIO(raw))

    def test_reserved_links(self):
        for link in api["LINKS"]:
            for path in (link, link + "/child"):
                data = b"\xcf\xfa\xed\xfe"
                record = f"{path} {len(data)} {api['digest'](data)}\n".encode() + data
                with self.assertRaisesRegex(ValueError, "reserved installation link"):
                    api["receive"](io.BytesIO(record + self.raw))
        link = self.case.sudo_stage / "opt/sudo-upstream/bin/sudoedit"
        link.unlink()
        link.symlink_to("visudo")
        with self.assertRaisesRegex(ValueError, "installation link"):
            api["send"](self.case.work, self.case.source_sha, io.BytesIO())

    def test_policy_paths_and_pin(self):
        data = b"\xcf\xfa\xed\xfe"
        for path in (api["POLICY"], api["INCLUDES"], api["INCLUDES"] + "/child", api["SAMPLE"]):
            record = f"{path} {len(data)} {api['digest'](data)}\n".encode() + data
            with self.assertRaisesRegex(ValueError, "reserved|unexpected distribution"):
                api["receive"](io.BytesIO(record + self.raw))

    def prepare(self, declare_service_dir=True):
        images = api["receive"](io.BytesIO(self.raw))
        base = self.case.work
        for name in ("pam_policy.py", "pam.d/sudo"):
            target = base / "program/tools/upstream-sudo" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(HERE / name, target)
        catalog = base / "installed/usr/share/darling/guest-metadata"
        tree = base / "installed/usr/libexec/darling"
        catalog.mkdir(parents=True)
        tree.mkdir(parents=True)
        (tree / "existing").write_bytes(b"base")
        (tree / "private/etc/pam.d").mkdir(parents=True)
        directories = ["private", "private/etc"]
        if declare_service_dir:
            directories.append("private/etc/pam.d")
        data = json.dumps(dict(format=1, kind="darling-guest-metadata-declarations", component="base",
            coverage="partial", runtime_admitted=False, entries=[
                dict(path="existing", type="file", mode="0444", uid=0, gid=0)] + [
                dict(path=name, type="directory", mode="0755", uid=0, gid=0) for name in directories])).encode()
        (catalog / "base.json").write_bytes(data)
        digest = api["digest"]
        manifest = f"darling-guest-metadata-generation 1\n{digest(data)} base.json\n".encode()
        (catalog / "generation.manifest").write_bytes(manifest)
        parser["produce"](tree, catalog, digest(manifest))
        (base / "plan.json").write_text(json.dumps(dict(components=["base"], declarations_sha256=digest(manifest))))
        return base, images, tree, catalog

    def test_occupied_service(self):
        base, images, tree, _ = self.prepare()
        service = tree / api["SERVICE"]
        service.write_bytes(b"existing")
        with self.assertRaises(ValueError):
            api["install"](base, images, parser)
        self.assertEqual(service.read_bytes(), b"existing")
        service.unlink()
        service.symlink_to("missing")
        with self.assertRaises(ValueError):
            api["install"](base, images, parser)
        self.assertTrue(service.is_symlink())
        self.assertFalse((tree / "opt").exists())

    def test_undeclared_service_directory(self):
        base, images, tree, _ = self.prepare(declare_service_dir=False)
        with self.assertRaisesRegex(ValueError, "missing declared PAM"):
            api["install"](base, images, parser)
        self.assertFalse((tree / api["SERVICE"]).exists())

    def test_service_source_is_not_a_stream_input(self):
        base, images, tree, _ = self.prepare()
        data = (HERE / "pam.d/sudo").read_bytes()
        header = f"{api['SERVICE']} {len(data)} {api['digest'](data)}\n".encode()
        with self.assertRaises(ValueError):
            api["receive"](io.BytesIO(header + data + self.raw))
        (base / "program/tools/upstream-sudo/pam.d/sudo").write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "reviewed real-module stack"):
            api["install"](base, images, parser)
        self.assertFalse((tree / api["SERVICE"]).exists())

    def test_combined(self):
        base, images, tree, catalog = self.prepare()
        digest = api["digest"]
        count, selection, payloads = api["install"](base, images, parser)
        self.assertEqual(count, 21)
        self.assertEqual(selection, digest((catalog / "generation.manifest").read_bytes()))
        self.assertEqual(payloads, digest((catalog / "payloads.manifest").read_bytes()))
        rows = json.loads((catalog / "sudo-images.json").read_bytes())["entries"]
        for name, target in api["LINKS"].items():
            self.assertIn(dict(path=name, type="symlink", mode="0777", uid=0, gid=0, target=target), rows)
            self.assertEqual((tree / name).readlink(), Path(target))
        self.assertIn(dict(path=api["SERVICE"], type="file", mode="0644", uid=0, gid=0), rows)
        service = tree / api["SERVICE"]
        self.assertEqual(service.read_bytes(), (HERE / "pam.d/sudo").read_bytes())
        self.assertEqual(service.stat().st_mode & 0o7777, 0o644)
        files = json.loads((catalog / "payloads.manifest").read_bytes())["files"]
        self.assertEqual([row["sha256"] for row in files if row["path"] == api["SERVICE"]],
                         [digest(service.read_bytes())])
        self.assertEqual([(row["path"], row["mode"]) for row in rows if int(row["mode"], 8) & 0o6000],
                         [("opt/sudo-upstream/bin/sudo", "4755")])
        self.assertEqual((tree / api["POLICY"]).read_bytes(), images.pop(api["SAMPLE"]))
        self.assertFalse(any((tree / api["INCLUDES"]).iterdir()))
        for name, kind, mode in ((api["POLICY"], "file", "0440"), (api["INCLUDES"], "directory", "0750")):
            self.assertIn(dict(path=name, type=kind, mode=mode, uid=0, gid=0), rows)
        for name, data in images.items():
            self.assertEqual((tree / name).read_bytes(), data)
            self.assertEqual((tree / name).stat().st_mode & 0o7777, 0o644 if name == api["CONFIG"] else 0o555)
        self.assertEqual((tree / api["CONFIG"]).read_bytes(), self.case.sudo_configuration)


if __name__ == "__main__":
    unittest.main()
