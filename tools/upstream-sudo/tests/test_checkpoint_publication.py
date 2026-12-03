#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise bounded publication transport and recovery using actual Git objects."""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HELPER = Path(__file__).resolve().parents[1] / "prepare-checkpoint-publication.py"


class CheckpointPublication(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="checkpoint-publication-test-")
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.repo = self.directory / "source"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Publication fixture")
        self.git("config", "user.email", "publication@example.invalid")
        for name in ("known", "gone", "shape", "kind", "executable"):
            (self.repo / name).write_text(name + "\n")
        self.git("add", ".")
        self.git("commit", "-qm", "seed")
        seed = self.git("rev-parse", "HEAD").decode().strip()
        for name in ("module", "removed-module"):
            self.git("update-index", "--add", "--cacheinfo", "160000," + seed + "," + name)
        self.git("commit", "-qm", "baseline gitlinks")
        self.parent = self.git("rev-parse", "HEAD").decode().strip()
        (self.repo / "gone").unlink()
        (self.repo / "shape").unlink()
        (self.repo / "shape").mkdir()
        (self.repo / "shape" / "leaf").write_bytes((self.repo / "known").read_bytes())
        (self.repo / "kind").unlink()
        (self.repo / "kind").symlink_to("known")
        (self.repo / "executable").chmod(0o755)
        for name in ("unicode-a", "unicode-b"):
            (self.repo / name).write_text("héllo ☃ 雪 🙂\n" * 800, encoding="utf-8")
        self.git("add", "--", "gone", "shape", "kind", "executable", "unicode-a", "unicode-b")
        self.git("update-index", "--cacheinfo", "160000," + self.parent + ",module")
        self.git("update-index", "--force-remove", "removed-module")
        self.git("commit", "-qm", "candidate")
        self.commit = self.git("rev-parse", "HEAD").decode().strip()
        self.plan_path = self.directory / "plan"

    def git(self, *args, data=None, directory=None, environment=None):
        return subprocess.check_output(["git", "-C", str(directory or self.repo), *args],
                                       input=data, env=environment, stderr=subprocess.PIPE)

    def cli(self, *args, succeeds=True):
        result = subprocess.run([sys.executable, str(HELPER), *map(str, args)],
                                capture_output=True, text=True)
        if succeeds:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        return result.stderr

    def prepare(self, *options):
        self.cli("prepare", self.repo, self.commit, self.parent, self.plan_path, *options)
        return json.loads((self.plan_path / "prepared.json").read_bytes())

    def acknowledgment(self, plan, number, tree=None, succeeds=True):
        return self.cli("advance", self.plan_path, "--batch", number,
                        "--plan-sha256", plan["plan_sha256"], "--tree",
                        tree or plan["payloads"][number]["expected_tree"], succeeds=succeeds)

    def test_real_tree_transport_and_resume(self):
        plan = self.prepare("--batch-bytes", 16384)
        remote = self.directory / "remote.git"
        subprocess.check_call(["git", "init", "--bare", "-q", str(remote)])
        self.git("fetch", "-q", str(self.repo), self.parent, directory=remote)
        environment = dict(os.environ, GIT_INDEX_FILE=str(self.directory / "remote-index"))
        tree = plan["base_tree"]
        sent_contents = []
        for number, metadata in enumerate(plan["payloads"]):
            status = self.cli("status", self.plan_path)
            self.assertEqual((status["next"], status["tree"]), (number, tree))
            raw, offset = bytearray(), 0
            while offset < metadata["bytes"]:
                part = self.cli("read", self.plan_path, "--batch", number,
                                "--offset", offset, "--length", 8192)
                decoded = base64.b64decode(part["base64"], validate=True)
                self.assertLessEqual(len(decoded), 8192)
                self.assertEqual(len(decoded), part["bytes"])
                self.assertEqual(part["offset"], offset)
                raw.extend(decoded)
                offset = part["next_offset"]
            self.assertEqual(hashlib.sha256(raw).hexdigest(), metadata["sha256"])
            self.assertEqual(bytes(raw), (self.plan_path / metadata["file"]).read_bytes())
            # An actual UTF-8 continuation byte can be transported independently;
            # decoding text only after all slices are joined preserves it.
            if b"\xf0\x9f" in raw:
                start = raw.index(b"\xf0\x9f") + 1
                part = self.cli("read", self.plan_path, "--batch", number,
                                "--offset", start, "--length", 1)
                self.assertEqual(base64.b64decode(part["base64"]), b"\x9f")
            entries = json.loads(raw)
            self.git("read-tree", tree, directory=remote, environment=environment)
            records = []
            for entry in entries:
                if "content" in entry:
                    content = entry["content"].encode("utf-8")
                    sent_contents.append(content)
                    oid = self.git("hash-object", "-w", "--stdin", data=content,
                                   directory=remote).decode().strip()
                else:
                    oid = entry["sha"]
                record = "0 " + "0" * 40 if oid is None else entry["mode"] + " " + entry["type"] + " " + oid
                records.append((record + "\t" + entry["path"] + "\0").encode())
            self.git("update-index", "-z", "--index-info", data=b"".join(records),
                     directory=remote, environment=environment)
            tree = self.git("write-tree", directory=remote, environment=environment).decode().strip()
            self.assertEqual(tree, metadata["expected_tree"])
            before = (self.plan_path / "tree-progress.json").read_bytes()
            self.acknowledgment(plan, number, "0" * 40, succeeds=False)
            self.assertEqual((self.plan_path / "tree-progress.json").read_bytes(), before)
            self.acknowledgment(plan, number, tree)
            after = (self.plan_path / "tree-progress.json").read_bytes()
            self.acknowledgment(plan, number, tree, succeeds=False)
            self.assertEqual((self.plan_path / "tree-progress.json").read_bytes(), after)
        self.assertEqual(tree, self.git("rev-parse", self.commit + "^{tree}").decode().strip())
        self.assertEqual(len(sent_contents), len(set(sent_contents)))
        self.assertNotIn(b"known\n", sent_contents)
        self.assertEqual(self.cli("status", self.plan_path)["next"], plan["chunks"])

    def test_corrupted_plan_journal_and_payload_refuse_without_advancing(self):
        plan = self.prepare()
        journal_path = self.plan_path / "tree-progress.json"
        plan_file = self.plan_path / "prepared.json"
        payload_file = self.plan_path / plan["payloads"][0]["file"]
        original_journal = journal_path.read_bytes()
        original_plan = plan_file.read_bytes()
        original_payload = payload_file.read_bytes()
        for field, value in (("plan_sha256", "0" * 64), ("next", 1), ("tree", "0" * 40)):
            with self.subTest(journal_field=field):
                journal = json.loads(original_journal)
                journal[field] = value
                journal_path.write_text(json.dumps(journal))
                before = journal_path.read_bytes()
                self.cli("status", self.plan_path, succeeds=False)
                self.acknowledgment(plan, 0, succeeds=False)
                self.assertEqual(journal_path.read_bytes(), before)
        journal_path.write_bytes(original_journal)
        plan_file.write_text(original_plan.decode().replace('"files":', '"files":999,"old_files":', 1))
        self.cli("status", self.plan_path, succeeds=False)
        plan_file.write_bytes(original_plan)
        for contents in (original_payload[:-1], b"X" + original_payload[1:]):
            payload_file.write_bytes(contents)
            self.cli("read", self.plan_path, "--batch", 0, "--offset", 0, succeeds=False)
            self.acknowledgment(plan, 0, succeeds=False)
            self.assertEqual(journal_path.read_bytes(), original_journal)
        payload_file.write_bytes(original_payload)
        self.cli("advance", self.plan_path, "--batch", 0, "--plan-sha256", "0" * 64,
                 "--tree", plan["payloads"][0]["expected_tree"], succeeds=False)
        self.cli("read", self.plan_path, "--batch", 0, "--offset", 0, "--length", 65537, succeeds=False)
        self.assertEqual(journal_path.read_bytes(), original_journal)

    def test_large_blob_is_sliced_and_optional_hard_cap_refuses_before_output(self):
        (self.repo / "large").write_text("large blob\n" * 110000)
        self.git("add", "large")
        self.git("commit", "--amend", "--no-edit", "-q")
        self.commit = self.git("rev-parse", "HEAD").decode().strip()
        refusal = self.cli("prepare", self.repo, self.commit, self.parent, self.plan_path,
                           "--max-payload-bytes", 65536, succeeds=False)
        self.assertIn("Entry exceeds hard payload cap", refusal)
        self.assertFalse(self.plan_path.exists())
        plan = self.prepare()
        self.assertGreater(plan["largest_payload_bytes"], 1048576)
        for number, metadata in enumerate(plan["payloads"]):
            if metadata["bytes"] > 1048576:
                joined = bytearray()
                while len(joined) < metadata["bytes"]:
                    part = self.cli("read", self.plan_path, "--batch", number,
                                    "--offset", len(joined), "--length", 65536)
                    decoded = base64.b64decode(part["base64"], validate=True)
                    self.assertLessEqual(len(decoded), 65536)
                    joined.extend(decoded)
                self.assertEqual(hashlib.sha256(joined).hexdigest(), metadata["sha256"])
            self.acknowledgment(plan, number)

    def test_legacy_plan_is_never_rewritten(self):
        self.plan_path.mkdir()
        (self.plan_path / "prepared.json").write_text('{"chunks":1,"base_tree":"legacy"}')
        (self.plan_path / "tree-progress.json").write_text('{"next":0,"tree":"legacy"}')
        before = {p.name: p.read_bytes() for p in self.plan_path.iterdir()}
        message = self.cli("status", self.plan_path, succeeds=False)
        self.assertIn("original manual workflow", message)
        self.cli("read", self.plan_path, "--batch", 0, "--offset", 0, succeeds=False)
        self.cli("advance", self.plan_path, "--batch", 0, "--plan-sha256", "0" * 64,
                 "--tree", "0" * 40, succeeds=False)
        self.cli("prepare", self.repo, self.commit, self.parent, self.plan_path, succeeds=False)
        self.assertEqual({p.name: p.read_bytes() for p in self.plan_path.iterdir()}, before)


if __name__ == "__main__":
    unittest.main()
