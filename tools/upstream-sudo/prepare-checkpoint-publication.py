#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Prepare resumable text-only Git tree payloads without repeating blob contents.

This command does not publish anything. Apply numbered payloads sequentially,
starting at base_tree; persist the returned tree and next number after each
success. Large individual payloads still need bounded transport reads. Verify
expected_tree before creating a commit and updating a leased branch ref.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("commit")
    parser.add_argument("parent")
    parser.add_argument("output", type=Path)
    parser.add_argument("--batch-bytes", type=int, default=400000,
                        help="Soft payload target; a single Git blob stays whole")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output already exists; preserve its publication journal")
    if not 16384 <= args.batch_bytes <= 1000000:
        parser.error("Batch target must be between 16384 and 1000000 bytes")

    def git(*argv, data=None, environment=None):
        return subprocess.check_output(["git", "-C", str(args.repository), *argv],
                                       input=data, env=environment)

    commit = git("rev-parse", args.commit + "^{commit}").decode().strip()
    parent = git("rev-parse", args.parent + "^{commit}").decode().strip()
    if git("show", "-s", "--format=%P", commit).decode().split() != [parent]:
        parser.error("Candidate must have exactly the supplied parent")
    base_tree = git("rev-parse", parent + "^{tree}").decode().strip()
    expected_tree = git("rev-parse", commit + "^{tree}").decode().strip()

    def entries(revision):
        result = {}
        for row in git("ls-tree", "-r", "-z", "--long", revision).split(b"\0"):
            if not row:
                continue
            header, path = row.split(b"\t", 1)
            mode, kind, oid, size = header.decode().split()
            result[path.decode("utf-8")] = (mode, kind, oid, int(size) if size != "-" else 0)
        return result

    base = entries(parent)
    target = entries(commit)
    known = {entry[2] for entry in base.values() if entry[1] == "blob"}
    changed = [name.decode("utf-8") for name in
               git("diff-tree", "--no-renames", "--no-commit-id", "--name-only", "-r", "-z", parent, commit).split(b"\0") if name]
    deletions, content_entries, reference_entries = [], [], []
    new_blobs = set()
    repeated_content_bytes = 0
    transmitted_content_bytes = 0
    for path in changed:
        if path not in target:
            deletions.append({"path": path, "mode": "100644", "type": "blob", "sha": None})
            continue
        mode, kind, oid, size = target[path]
        entry = {"path": path, "mode": mode, "type": kind}
        if kind == "commit":
            reference_entries.append(dict(entry, sha=oid))
            continue
        if kind != "blob":
            parser.error("Unsupported changed Git object kind: " + kind)
        repeated_content_bytes += size
        if oid in known or oid in new_blobs:
            reference_entries.append(dict(entry, sha=oid))
            continue
        blob = git("cat-file", "blob", oid)
        content = blob.decode("utf-8")
        digest = hashlib.sha1(b"blob " + str(len(blob)).encode() + b"\0" + blob).hexdigest()
        if digest != oid:
            raise ValueError("Blob identity changed during preparation: " + path)
        content_entries.append(dict(entry, content=content))
        new_blobs.add(oid)
        transmitted_content_bytes += len(blob)

    # Finish creating unique new blobs before sending references to them. This
    # makes every numbered payload independently resumable from the prior tree.
    chunks = []
    # Clear obsolete paths first so file/directory transitions cannot conflict
    # with the base tree while new contents are being introduced.
    for phase in (deletions, content_entries, reference_entries):
        chunk = []
        size = 2
        for entry in phase:
            length = len(json.dumps(entry, separators=(",", ":")).encode()) + 1
            if chunk and size + length > args.batch_bytes:
                chunks.append(chunk)
                chunk, size = [], 2
            chunk.append(entry)
            size += length
        if chunk:
            chunks.append(chunk)

    # Replay the plan into a private index. No working tree, branch or normal
    # index is modified. Its result must equal the immutable candidate tree.
    with tempfile.TemporaryDirectory(prefix="darling-publication-index-") as scratch:
        environment = dict(os.environ, GIT_INDEX_FILE=str(Path(scratch) / "index"))
        git("read-tree", base_tree, environment=environment)
        available = set(known)
        for chunk in chunks:
            records = []
            for entry in chunk:
                path = entry["path"]
                if "content" in entry:
                    oid = target[path][2]
                    available.add(oid)
                else:
                    oid = entry["sha"]
                    if oid is not None and entry["type"] == "blob" and oid not in available:
                        raise ValueError("Blob reference precedes its publication: " + path)
                if oid is None:
                    records.append(("0 " + "0" * 40 + "\t" + path + "\0").encode())
                else:
                    records.append((entry["mode"] + " " + entry["type"] + " " + oid + "\t" + path + "\0").encode())
            git("update-index", "-z", "--index-info", data=b"".join(records), environment=environment)
        if git("write-tree", environment=environment).decode().strip() != expected_tree:
            raise ValueError("Prepared payloads do not reconstruct the candidate tree")

    args.output.mkdir(parents=True, exist_ok=False)
    payload_bytes = 0
    for number, chunk in enumerate(chunks):
        payload = json.dumps(chunk, separators=(",", ":")).encode()
        (args.output / ("tree-" + str(number) + ".json")).write_bytes(payload)
        payload_bytes += len(payload)
    summary = {
        "local_commit": commit, "parent": parent, "base_tree": base_tree,
        "expected_tree": expected_tree, "files": len(changed), "chunks": len(chunks),
        "message": git("show", "-s", "--format=%B", commit).decode().strip(),
        "payload_bytes": payload_bytes, "unique_new_blobs": len(new_blobs),
        "reference_entries": len(reference_entries),
        "content_bytes_without_reuse": repeated_content_bytes,
        "content_bytes_transmitted": transmitted_content_bytes,
        "local_tree_replay_verified": True,
    }
    (args.output / "prepared.json").write_text(json.dumps(summary, indent=2) + "\n")
    (args.output / "tree-progress.json").write_text(json.dumps({"next": 0, "tree": base_tree}) + "\n")
    print(json.dumps({key: value for key, value in summary.items() if key != "message"}))


if __name__ == "__main__":
    main()
