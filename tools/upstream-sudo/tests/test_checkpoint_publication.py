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
FACTORY = HELPER.with_name("publish-checkpoint.js")
DRIVER = Path(__file__).with_name("checkpoint_publication_driver.js")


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

    def merge_candidate(self, zero_change=False):
        # Put the earlier file/directory transition in shared history; this
        # fixture tests merge transport, not Git's octopus strategy for D/F conflicts.
        fork = self.commit
        (self.repo / "active-branch-note").write_text("First-parent work.\n")
        self.git("add", "--", "active-branch-note")
        self.git("commit", "-qm", "active branch")
        first = self.git("rev-parse", "HEAD").decode().strip()
        incoming = []
        for number in range(2):
            self.git("checkout", "-qb", "incoming-" + str(number), fork)
            if number == 0:
                (self.repo / "upstream-binary").write_bytes(b"\xff\x00\x80upstream\n" * 64)
                (self.repo / "upstream-large").write_bytes(b"upstream large body\n" * 70000)
                self.git("add", "--", "upstream-binary", "upstream-large")
            else:
                (self.repo / "second-parent-only").write_text("Only the third parent has this blob.\n")
                self.git("add", "--", "second-parent-only")
            self.git("commit", "-qm", "upstream " + str(number))
            incoming.append(self.git("rev-parse", "HEAD").decode().strip())
        self.git("checkout", "-qb", "active", first)
        strategy = ["-s", "ours"] if zero_change else []
        self.git("merge", "--no-ff", "-qm", "Merge upstream parents", *strategy, *incoming)
        if not zero_change:
            (self.repo / "merge-note").write_text("Authored merge resolution.\n")
            self.git("add", "merge-note")
            self.git("commit", "--amend", "--no-edit", "-q")
        self.parent = first
        self.commit = self.git("rev-parse", "HEAD").decode().strip()
        self.assertEqual(self.git("show", "-s", "--format=%P", self.commit).decode().split(), [first, *incoming])
        return incoming

    def remote(self, plan, all_parents=True):
        remote = self.directory / "remote.git"
        subprocess.check_call(["git", "init", "--bare", "-q", str(remote)])
        self.git("config", "user.name", "Publication remote", directory=remote)
        self.git("config", "user.email", "remote@example.invalid", directory=remote)
        parents = plan.get("parents", [{"sha": plan["parent"]}])
        for parent in parents if all_parents else parents[:1]:
            self.git("fetch", "-q", str(self.repo), parent["sha"], directory=remote)
        self.git("update-ref", "refs/heads/active", plan["parent"], directory=remote)
        return remote

    def orchestrate(self, remote, plan, fault=None):
        parents = plan.get("parents", [])
        config = {"repository": "fixture/publication", "branch": "active",
                  "directory": str(self.plan_path), "remote": str(remote),
                  "helper": str(HELPER), "factory": str(FACTORY), "fault": fault}
        if len(parents) > 1:
            config.update(extraParent=parents[1]["sha"], extraTree=parents[1]["tree"])
        filename = self.directory / "driver-config.json"
        filename.write_text(json.dumps(config))
        result = subprocess.run(["node", str(DRIVER), str(filename)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def replace_plan(self, plan):
        plan.pop("plan_sha256", None)
        raw = json.dumps(plan, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
        plan["plan_sha256"] = hashlib.sha256(raw).hexdigest()
        (self.plan_path / "prepared.json").write_text(json.dumps(plan))
        journal_path = self.plan_path / "tree-progress.json"
        journal = json.loads(journal_path.read_bytes())
        journal.update(version=plan["version"], plan_sha256=plan["plan_sha256"])
        journal_path.write_text(json.dumps(journal))

    def assert_no_mutations(self, result):
        self.assertFalse(result["ok"], result)
        self.assertFalse([call for call in result["calls"] if call["kind"] != "fetch"], result)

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

    def test_partial_clone_does_not_fetch_unchanged_blobs(self):
        (self.repo / "unchanged-large").write_bytes(b"Unrelated promised blob.\n" * 65536)
        (self.repo / "changed-small").write_text("Before.\n")
        self.git("add", "--", "unchanged-large", "changed-small")
        self.git("commit", "-qm", "partial clone baseline")
        self.parent = self.git("rev-parse", "HEAD").decode().strip()
        (self.repo / "changed-small").write_text("Authored changed content.\n")
        self.git("add", "--", "changed-small")
        self.git("commit", "-qm", "partial clone candidate")
        self.commit = self.git("rev-parse", "HEAD").decode().strip()
        expected = self.prepare()

        self.git("config", "uploadpack.allowFilter", "true")
        partial = self.directory / "partial"
        subprocess.run(["git", "clone", "-q", "--filter=blob:none", "--no-checkout",
                        self.repo.as_uri(), str(partial)], check=True, capture_output=True)
        self.assertEqual(self.git("config", "--get", "remote.origin.promisor", directory=partial).strip(), b"true")
        changed = self.git("rev-parse", self.commit + ":changed-small").decode().strip()
        unchanged = self.git("rev-parse", self.commit + ":unchanged-large").decode().strip()
        # Materialize only the authored content that transport must read. The
        # remaining promised blobs must stay absent even while replaying trees.
        self.assertEqual(self.git("cat-file", "blob", changed, directory=partial), b"Authored changed content.\n")
        missing_before = self.git("rev-list", "--objects", "--all", "--missing=print", directory=partial)
        self.assertIn(b"?" + unchanged.encode() + b"\n", missing_before)
        self.git("remote", "set-url", "origin", str(self.directory / "unavailable-promisor.git"), directory=partial)
        output, trace = self.directory / "partial-plan", self.directory / "git-trace.json"
        result = subprocess.run([sys.executable, str(HELPER), "prepare", str(partial),
                                 self.commit, self.parent, str(output)], capture_output=True, text=True,
                                env=dict(os.environ, GIT_TRACE2_EVENT=str(trace)))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        actual = json.loads((output / "prepared.json").read_bytes())
        self.assertEqual(actual, expected)
        for item in expected["payloads"]:
            self.assertEqual((output / item["file"]).read_bytes(), (self.plan_path / item["file"]).read_bytes())
        self.assertEqual((output / "tree-progress.json").read_bytes(),
                         (self.plan_path / "tree-progress.json").read_bytes())
        self.assertEqual(self.git("rev-list", "--objects", "--all", "--missing=print", directory=partial), missing_before)
        events = [json.loads(line) for line in trace.read_text().splitlines()]
        self.assertFalse([event for event in events if event.get("event") == "start" and
                          "fetch" in event.get("argv", [])], "preparation attempted a lazy fetch")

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

    def test_merge_reuses_all_parent_blobs_and_publishes_ordered_parents(self):
        self.merge_candidate()
        plan = self.prepare("--max-payload-bytes", 16384)
        self.assertEqual(plan["version"], 3)
        self.assertEqual(len(plan["parents"]), 3)
        self.assertGreater(plan["content_bytes_without_reuse"], 1048576)
        self.assertEqual(plan["unique_new_blobs"], 1)
        self.assertEqual(plan["content_bytes_transmitted"], len(b"Authored merge resolution.\n"))
        contents = [entry["path"] for payload in plan["payloads"]
                    for entry in json.loads((self.plan_path / payload["file"]).read_bytes()) if "content" in entry]
        self.assertEqual(contents, ["merge-note"])
        remote = self.remote(plan)
        result = self.orchestrate(remote, plan)
        self.assertTrue(result["ok"], result)
        sha = result["value"]["published"]
        self.assertEqual(self.git("rev-parse", sha + "^{tree}", directory=remote).decode().strip(), plan["expected_tree"])
        self.assertEqual(self.git("show", "-s", "--format=%P", sha, directory=remote).decode().split(),
                         [parent["sha"] for parent in plan["parents"]])
        self.assertEqual(self.git("show", sha + ":upstream-binary", directory=remote), b"\xff\x00\x80upstream\n" * 64)
        self.assertEqual(result["value"]["parents"], plan["parents"])
        receipt = json.loads((self.plan_path / "remote-commit.json").read_bytes())
        self.assertEqual(receipt["parents"], plan["parents"])
        self.assertEqual([call["expected_sha"] for call in result["calls"] if call["kind"] == "ref"], [plan["parent"]])
        resumed = self.orchestrate(remote, plan)
        self.assertTrue(resumed["ok"], resumed)
        self.assertTrue(all(call["kind"] == "fetch" for call in resumed["calls"]), resumed)

    def test_wrong_first_parent_refuses_before_creating_plan(self):
        incoming = self.merge_candidate()
        message = self.cli("prepare", self.repo, self.commit, incoming[0], self.plan_path, succeeds=False)
        self.assertIn("supplied first parent", message)
        self.assertFalse(self.plan_path.exists())

    def test_zero_change_merge_creates_commit_without_tree_transfer(self):
        self.merge_candidate(zero_change=True)
        plan = self.prepare()
        self.assertEqual((plan["files"], plan["chunks"], plan["payload_bytes"]), (0, 0, 0))
        self.assertEqual(plan["base_tree"], plan["expected_tree"])
        remote = self.remote(plan)
        result = self.orchestrate(remote, plan)
        self.assertTrue(result["ok"], result)
        self.assertFalse(any(call["kind"] == "tree" for call in result["calls"]), result)
        self.assertEqual([call["parents"] for call in result["calls"] if call["kind"] == "commit"],
                         [[parent["sha"] for parent in plan["parents"]]])

    def test_parent_binding_tamper_and_structural_errors_refuse(self):
        self.merge_candidate()
        plan = self.prepare()
        original = json.dumps(plan)
        changed = json.loads(original)
        changed["parents"][1:] = reversed(changed["parents"][1:])
        (self.plan_path / "prepared.json").write_text(json.dumps(changed))
        self.assertIn("fingerprint", self.cli("status", self.plan_path, succeeds=False))
        variants = [None, [], list(reversed(plan["parents"])),
                    [plan["parents"][0], plan["parents"][0]],
                    [{"sha": plan["parent"]}],
                    [dict(plan["parents"][0], tree="0" * 40)]]
        for bindings in variants:
            with self.subTest(bindings=bindings):
                changed = json.loads(original)
                if bindings is None:
                    changed.pop("parents")
                else:
                    changed["parents"] = bindings
                self.replace_plan(changed)
                before = (self.plan_path / "tree-progress.json").read_bytes()
                self.cli("status", self.plan_path, succeeds=False)
                self.acknowledgment(changed, 0, succeeds=False)
                self.assertEqual((self.plan_path / "tree-progress.json").read_bytes(), before)
        changed = json.loads(original)
        changed["version"] = 2
        self.replace_plan(changed)
        self.assertIn("cannot declare merge parents", self.cli("status", self.plan_path, succeeds=False))

    def test_destination_parent_preflight_precedes_every_mutation(self):
        self.merge_candidate()
        plan = self.prepare()
        remote = self.remote(plan, all_parents=False)
        journal = (self.plan_path / "tree-progress.json").read_bytes()
        self.assert_no_mutations(self.orchestrate(remote, plan))
        for parent in plan["parents"][1:]:
            self.git("fetch", "-q", str(self.repo), parent["sha"], directory=remote)
        for fault in ("parent-tree", "missing-tree"):
            with self.subTest(fault=fault):
                self.assert_no_mutations(self.orchestrate(remote, plan, fault))
        self.git("update-ref", "refs/heads/active", plan["parents"][1]["sha"], directory=remote)
        self.assert_no_mutations(self.orchestrate(remote, plan))
        self.assertEqual((self.plan_path / "tree-progress.json").read_bytes(), journal)
        self.assertFalse((self.plan_path / "remote-commit.json").exists())

    def test_commit_readback_and_receipt_require_exact_ordered_parents(self):
        self.merge_candidate()
        plan = self.prepare()
        remote = self.remote(plan)
        receipt_file = self.plan_path / "remote-commit.json"
        for fault in ("reordered-readback", "missing-readback", "wrong-readback"):
            with self.subTest(fault=fault):
                receipt_file.unlink(missing_ok=True)
                result = self.orchestrate(remote, plan, fault)
                self.assertFalse(result["ok"], result)
                self.assertIn("ordered parents", result["error"])
                self.assertFalse(any(call["kind"] == "ref" for call in result["calls"]), result)
                self.assertEqual(self.git("rev-parse", "refs/heads/active", directory=remote).decode().strip(), plan["parent"])
        receipt = json.loads(receipt_file.read_bytes())
        for bindings in (None, [receipt["parents"][0], *reversed(receipt["parents"][1:])]):
            changed = dict(receipt)
            if bindings is None:
                changed.pop("parents")
            else:
                changed["parents"] = bindings
            receipt_file.write_text(json.dumps(changed))
            self.assert_no_mutations(self.orchestrate(remote, plan))
        receipt_file.write_text(json.dumps(receipt))
        result = self.orchestrate(remote, plan)
        self.assertTrue(result["ok"], result)
        self.assertFalse(any(call["kind"] in ("tree", "commit") for call in result["calls"]), result)

    def test_legacy_v2_plan_and_receipt_resume_without_rewriting_plan(self):
        plan = self.prepare()
        plan["version"] = 2
        plan.pop("parents")
        self.replace_plan(plan)
        original = (self.plan_path / "prepared.json").read_bytes()
        remote = self.remote(plan)
        result = self.orchestrate(remote, plan, "update")
        self.assertFalse(result["ok"], result)
        receipt_path = self.plan_path / "remote-commit.json"
        receipt = json.loads(receipt_path.read_bytes())
        receipt.pop("parents")  # Exact shape written by the previous v2 factory.
        receipt_path.write_text(json.dumps(receipt))
        result = self.orchestrate(remote, plan)
        self.assertTrue(result["ok"], result)
        self.assertFalse(any(call["kind"] in ("tree", "commit") for call in result["calls"]), result)
        self.assertEqual((self.plan_path / "prepared.json").read_bytes(), original)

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
