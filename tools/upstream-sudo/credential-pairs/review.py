#!/usr/bin/env python3
"""Emit source-bound unresolved review evidence, never a passing guest result."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import subprocess
import sys

sys.dont_write_bytecode = True
DIRECTORY = "tools/upstream-sudo/credential-pairs/"
LEDGER = DIRECTORY + "saved-id-review.json"
REVIEWER = DIRECTORY + "review.py"
FIXTURE = "tools/darwin-credential-contracts/credential-pairs.c"
BOUND_SOURCES = {
    FIXTURE,
    "tools/darwin-credential-contracts/CMakeLists.txt",
    "tools/darwin-credential-contracts/OBSERVATIONS.md",
    DIRECTORY + "CMakeLists.txt",
    DIRECTORY + "SAVED-ID-REVIEW.md",
    "tools/upstream-sudo/darling-clang",
}
QUESTIONS = {
    "target-scope", "saved-id-transition-formula", "paired-permissions",
    "failure-atomicity", "runtime-qualification",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(root, *arguments):
    return subprocess.run(["git", "-C", str(root), *arguments], check=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15).stdout


def committed_bytes(root, source_sha, name):
    path = root
    for part in Path(name).parts:
        path /= part
        if path.is_symlink():
            raise ValueError("Review inputs cannot traverse symbolic links: " + name)
    if not stat.S_ISREG(path.lstat().st_mode) or path.stat().st_size > 1024 * 1024:
        raise ValueError("Expected a bounded regular review input: " + name)
    actual = path.read_bytes()
    if actual != git(root, "show", source_sha + ":" + name):
        raise ValueError("Review input differs from the exact committed source: " + name)
    return actual


def receipt(root, source_sha):
    if (not re.fullmatch("[a-f0-9]{40}", source_sha) or not root.is_absolute() or
            root.resolve() != root or not root.is_dir()):
        raise ValueError("Use the canonical source checkout and its complete commit SHA")
    if (git(root, "rev-parse", "--show-toplevel").decode().strip() != str(root) or
            git(root, "rev-parse", "HEAD").decode().strip() != source_sha):
        raise ValueError("Review source does not match the supplied candidate")
    reviewer = committed_bytes(root, source_sha, REVIEWER)
    if reviewer != Path(__file__).read_bytes():
        raise ValueError("The executing review producer belongs to another source")
    data = committed_bytes(root, source_sha, LEDGER)
    review = json.loads(data)
    if (review.get("format") != 1 or review.get("kind") != "darwin-paired-id-contract-review" or
            review.get("review_status") != "unresolved" or
            any(review.get(key) is not False for key in
                ("review_qualified", "runtime_qualified", "security_rule_approved"))):
        raise ValueError("This producer cannot approve a saved-ID rule or guest result")
    bindings = review["bound_sources"]
    if not isinstance(bindings, dict) or set(bindings) != BOUND_SOURCES:
        raise ValueError("Review source bindings are incomplete or unexpected")
    sources = {}
    for name, expected in bindings.items():
        content = committed_bytes(root, source_sha, name)
        if not re.fullmatch("[a-f0-9]{64}", expected) or digest(content) != expected:
            raise ValueError("Reviewed source changed; repeat the contract review: " + name)
        sources[name] = content
    questions = review["unresolved_questions"]
    if (not isinstance(questions, list) or len(questions) != len(QUESTIONS) or
            {item["id"] for item in questions} != QUESTIONS or
            any(not isinstance(item.get("evidence_needed"), str) or not item["evidence_needed"]
                for item in questions)):
        raise ValueError("The unresolved contract questions must remain explicit")
    fixture_names = re.findall(r'^\s*\{"([^"]+)",\s*(?:KEEP|ID_A|ID_B|real),',
                               sources[FIXTURE].decode(), re.MULTILINE)
    cases = review["cases"]
    if (len(fixture_names) != 15 or len(set(fixture_names)) != 15 or
            not isinstance(cases, list) or [item["name"] for item in cases] != fixture_names or
            any(item.get("saved_id_expectation") != "unresolved" for item in cases)):
        raise ValueError("Every exact fixture case needs its unresolved saved-ID decision")
    observed = review["native_observation"]
    if (observed.get("fixture_sha256") != bindings[FIXTURE] or
            observed.get("interpretation") != "bounded-native-observations-only" or
            observed.get("cases") != 30 or observed.get("challenges") != 120 or
            observed.get("domains") != ["uid", "gid"] or
            not re.fullmatch("[a-f0-9]{40}", observed.get("source_sha", "")) or
            not re.fullmatch("[a-f0-9]{64}", observed.get("decoded_log_sha256", ""))):
        raise ValueError("The bounded native evidence does not match this fixture")
    return {
        "format": 1, "kind": "paired-id-review", "source_sha": source_sha,
        "review_status": "unresolved", "review_qualified": False, "runtime_qualified": False,
        "review_ledger_sha256": digest(data), "review_producer_sha256": digest(reviewer),
        "bound_sources": bindings, "unresolved_questions": sorted(QUESTIONS),
        "native_evidence": {key: observed[key] for key in
            ("source_sha", "run_id", "job_id", "decoded_log_sha256", "fixture_sha256")},
        "required_guest_test": "guest-credentials.saved-ids",
        "required_gate": "Reviewed saved-ID transition rules",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    args = parser.parse_args()
    result = receipt(args.source_root, args.source_sha)
    print(json.dumps(result, indent=2, sort_keys=True))
    # A valid unresolved receipt must never look like a successful gate.
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
