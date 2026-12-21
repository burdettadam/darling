#!/usr/bin/env python3
"""Synthetic host controls for unresolved review receipts; no guest execution."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
specification = importlib.util.spec_from_file_location("paired_review", HERE / "review.py")
review = importlib.util.module_from_spec(specification)
specification.loader.exec_module(review)


class ReviewBinding(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="paired-review-control-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for name in review.BOUND_SOURCES | {review.LEDGER, review.REVIEWER}:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, path)
        self.git("init", "-q")
        self.commit()

    def git(self, *arguments):
        return subprocess.run(["git", "-C", str(self.root), *arguments], check=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15).stdout

    def commit(self):
        self.git("add", ".")
        self.git("-c", "user.name=Synthetic host control",
            "-c", "user.email=host-control@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "-qm", "Synthetic review inputs")
        self.sha = self.git("rev-parse", "HEAD").decode().strip()

    def record(self):
        return review.receipt(self.root, self.sha)

    def ledger(self):
        return json.loads((self.root / review.LEDGER).read_text())

    def change_ledger(self, value):
        (self.root / review.LEDGER).write_text(json.dumps(value, sort_keys=True) + "\n")
        self.commit()

    def test_matching_source_emits_only_unresolved_evidence(self):
        result = self.record()
        self.assertEqual(result["source_sha"], self.sha)
        self.assertEqual(result["review_status"], "unresolved")
        self.assertFalse(result["review_qualified"])
        self.assertFalse(result["runtime_qualified"])
        self.assertEqual(set(result["unresolved_questions"]), review.QUESTIONS)
        self.assertEqual(result, self.record())

    def test_wrong_candidate_and_uncommitted_source_are_rejected(self):
        with self.assertRaises(ValueError):
            review.receipt(self.root, "f" * 40)
        path = self.root / review.FIXTURE
        path.write_bytes(path.read_bytes() + b"\n/* unrelated edit */\n")
        with self.assertRaises(ValueError):
            self.record()

    def test_committed_fixture_change_requires_new_review(self):
        path = self.root / review.FIXTURE
        path.write_bytes(path.read_bytes() + b"\n/* changed fixture */\n")
        self.commit()
        with self.assertRaisesRegex(ValueError, "repeat the contract review"):
            self.record()

    def test_committed_document_and_build_mode_changes_are_rejected(self):
        for name in (review.DIRECTORY + "SAVED-ID-REVIEW.md", "tools/upstream-sudo/darling-clang"):
            path = self.root / name
            original = path.read_bytes()
            path.write_bytes(original + b"\nchanged\n")
            self.commit()
            with self.assertRaisesRegex(ValueError, "repeat the contract review"):
                self.record()
            path.write_bytes(original)
            self.commit()

    def test_ledger_cannot_promote_review_or_runtime_qualification(self):
        original = self.ledger()
        for key, value in (("review_status", "approved"), ("review_qualified", True),
                ("runtime_qualified", True), ("security_rule_approved", True)):
            changed = dict(original)
            changed[key] = value
            self.change_ledger(changed)
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.record()

    def test_missing_duplicate_or_approved_case_is_rejected(self):
        original = self.ledger()
        for mutation in ("missing", "duplicate", "approved"):
            changed = json.loads(json.dumps(original))
            if mutation == "missing":
                changed["cases"].pop()
            elif mutation == "duplicate":
                changed["cases"][-1] = changed["cases"][0]
            else:
                changed["cases"][0]["saved_id_expectation"] = "new-effective"
            self.change_ledger(changed)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.record()

    def test_omitted_source_binding_and_open_question_are_rejected(self):
        original = self.ledger()
        for key in ("bound_sources", "unresolved_questions"):
            changed = json.loads(json.dumps(original))
            if key == "bound_sources":
                changed[key].pop(review.FIXTURE)
            else:
                changed[key].pop()
            self.change_ledger(changed)
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.record()

    def test_native_evidence_must_match_the_reviewed_fixture(self):
        changed = self.ledger()
        changed["native_observation"]["fixture_sha256"] = "0" * 64
        self.change_ledger(changed)
        with self.assertRaises(ValueError):
            self.record()

    def test_untracked_symlink_cannot_substitute_for_committed_input(self):
        path = self.root / review.FIXTURE
        saved = self.root / "outside-fixture"
        path.rename(saved)
        path.symlink_to(saved)
        with self.assertRaises(ValueError):
            self.record()

    def test_cli_is_nonzero_for_valid_unresolved_review_and_emits_no_junit(self):
        command = [sys.executable, str(self.root / review.REVIEWER),
            "--source-root", str(self.root), "--source-sha", self.sha]
        result = subprocess.run(command, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertFalse(json.loads(result.stdout)["runtime_qualified"])
        self.assertEqual(result.stderr, "")
        self.assertFalse(list(self.root.rglob("*.xml")))
        command[-1] = "f" * 40
        result = subprocess.run(command, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
