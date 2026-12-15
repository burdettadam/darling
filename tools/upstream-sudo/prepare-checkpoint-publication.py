#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Prepare and verify resumable text-only Git tree payloads; never publish them.

Read payloads in bounded base64 slices without printing them into conversation.
After a successful remote tree creation, advance only with its verified tree.
Version 1 plans remain usable by their original manual workflow, unchanged.
"""
import argparse
import base64
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


MAX_READ_BYTES = 65536


def encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")


def fingerprint(plan):
    return hashlib.sha256(encoded({k: v for k, v in plan.items()
                                  if k != "plan_sha256"})).hexdigest()


def parent_bindings(plan):
    """Normalize legacy single-parent plans and validate ordered merge bindings."""
    if plan["version"] == 2:
        if any(key in plan for key in ("parents", "additional_parent_shas", "parent_trees")):
            raise ValueError("Version 2 plans cannot declare merge parents; prepare a version 3 plan")
        parents = [{"sha": plan["parent"], "tree": plan["base_tree"]}]
    else:
        parents = plan.get("parents")
    if not isinstance(parents, list) or not parents:
        raise ValueError("Prepared plan requires ordered parent commit/tree bindings")
    for parent in parents:
        if (not isinstance(parent, dict) or set(parent) != {"sha", "tree"} or
                any(not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{40}", value)
                    for value in parent.values())):
            raise ValueError("Prepared plan parent binding is invalid")
    if len({parent["sha"] for parent in parents}) != len(parents):
        raise ValueError("Prepared plan repeats a parent")
    if parents[0] != {"sha": plan["parent"], "tree": plan["base_tree"]}:
        raise ValueError("Prepared plan first parent or tree does not match the branch lease")
    return parents


def atomic_json(path, value):
    descriptor, temporary = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(encoded(value) + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def load_plan(directory):
    plan = json.loads((directory / "prepared.json").read_bytes())
    if not isinstance(plan, dict) or plan.get("version") not in (2, 3):
        raise ValueError("Version 1 or unsupported plan: preserve it and use its original manual workflow")
    if plan.get("plan_sha256") != fingerprint(plan):
        raise ValueError("Prepared plan fingerprint mismatch")
    parent_bindings(plan)
    if plan["chunks"] != len(plan["payloads"]):
        raise ValueError("Prepared plan payload count mismatch")
    tree = plan["base_tree"]
    for number, payload in enumerate(plan["payloads"]):
        if payload["file"] != "tree-" + str(number) + ".json" or payload["base_tree"] != tree:
            raise ValueError("Prepared plan payload sequence mismatch")
        tree = payload["expected_tree"]
    if tree != plan["expected_tree"]:
        raise ValueError("Prepared plan final tree mismatch")
    journal = json.loads((directory / "tree-progress.json").read_bytes())
    if not isinstance(journal, dict) or set(journal) != {"version", "plan_sha256", "next", "tree"}:
        raise ValueError("Unexpected journal fields")
    if journal["version"] != plan["version"] or journal["plan_sha256"] != plan["plan_sha256"]:
        raise ValueError("Journal belongs to a different plan")
    number = journal["next"]
    if type(number) is not int or not 0 <= number <= plan["chunks"]:
        raise ValueError("Journal batch number is invalid")
    tree = plan["base_tree"] if number == 0 else plan["payloads"][number - 1]["expected_tree"]
    if journal["tree"] != tree:
        raise ValueError("Journal intermediate tree mismatch")
    return plan, journal


def current_payload(directory, plan, journal, number):
    if number != journal["next"] or not 0 <= number < plan["chunks"]:
        raise ValueError("Requested batch does not match the next journal batch")
    metadata = plan["payloads"][number]
    raw = (directory / metadata["file"]).read_bytes()
    if len(raw) != metadata["bytes"] or hashlib.sha256(raw).hexdigest() != metadata["sha256"]:
        raise ValueError("Payload length or SHA-256 mismatch")
    return metadata, raw


def read_payload(args):
    if not 1 <= args.length <= MAX_READ_BYTES or args.offset < 0:
        raise ValueError("Read length must be 1..65536 bytes and offset nonnegative")
    plan, journal = load_plan(args.directory)
    metadata, raw = current_payload(args.directory, plan, journal, args.batch)
    if args.offset >= len(raw):
        raise ValueError("Read offset is outside the payload")
    part = raw[args.offset:args.offset + args.length]
    return {"plan_sha256": plan["plan_sha256"], "batch": args.batch,
            "offset": args.offset, "bytes": len(part), "next_offset": args.offset + len(part),
            "payload_bytes": len(raw), "payload_sha256": metadata["sha256"],
            "base_tree": metadata["base_tree"], "expected_tree": metadata["expected_tree"],
            "base64": base64.b64encode(part).decode("ascii")}


def advance(args):
    # Refuse legacy or invalid plans before adding even a lock file to them.
    load_plan(args.directory)
    # Serialize validation and replacement so concurrent stale acknowledgments
    # cannot overwrite a later successful journal position.
    with (args.directory / "tree-progress.lock").open("a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        plan, journal = load_plan(args.directory)
        metadata, _ = current_payload(args.directory, plan, journal, args.batch)
        if args.plan_sha256 != plan["plan_sha256"]:
            raise ValueError("Acknowledgment belongs to a different plan")
        if args.tree != metadata["expected_tree"]:
            raise ValueError("Returned remote tree does not match the planned tree")
        journal = dict(journal, next=args.batch + 1, tree=args.tree)
        atomic_json(args.directory / "tree-progress.json", journal)
        return journal


def status(args):
    plan, journal = load_plan(args.directory)
    result = dict(journal, chunks=plan["chunks"], parent=plan["parent"],
                  parents=parent_bindings(plan), local_commit=plan["local_commit"],
                  expected_tree=plan["expected_tree"])
    if journal["next"] < plan["chunks"]:
        metadata, _ = current_payload(args.directory, plan, journal, journal["next"])
        result["next_payload"] = metadata
    return result


def prepare(args):
    if args.output.exists():
        raise ValueError("Output already exists; preserve its publication journal")
    if not 16384 <= args.batch_bytes <= 1000000:
        raise ValueError("Batch target must be between 16384 and 1000000 bytes")
    if args.max_payload_bytes is not None and args.max_payload_bytes < 1:
        raise ValueError("Hard payload cap must be positive")

    def git(*argv, data=None, environment=None):
        return subprocess.check_output(["git", "-C", str(args.repository), *argv],
                                       input=data, env=environment)

    commit = git("rev-parse", args.commit + "^{commit}").decode().strip()
    parent = git("rev-parse", args.parent + "^{commit}").decode().strip()
    parents = git("show", "-s", "--format=%P", commit).decode().split()
    if not parents or parents[0] != parent:
        raise ValueError("Candidate must have the supplied first parent (branch lease)")
    bindings = [{"sha": sha, "tree": git("rev-parse", sha + "^{tree}").decode().strip()}
                for sha in parents]
    base_tree = bindings[0]["tree"]
    expected_tree = git("rev-parse", commit + "^{tree}").decode().strip()

    def entries(revision):
        result = {}
        # Tree objects contain names, modes and IDs. Asking ls-tree for sizes
        # would lazily fetch every unchanged blob in a partial clone.
        for row in git("ls-tree", "-r", "-z", revision).split(b"\0"):
            if row:
                header, path = row.split(b"\t", 1)
                mode, kind, oid = header.decode().split()
                result[path.decode("utf-8")] = (mode, kind, oid)
        return result

    target = entries(commit)
    # Every parent is bound into the plan and must be verified at the destination
    # before transport. Reuse their blobs without decoding binary or large bodies.
    known = {entry[2] for binding in bindings for entry in entries(binding["tree"]).values()
             if entry[1] == "blob"}
    changed = [name.decode("utf-8") for name in
               git("diff-tree", "--no-renames", "--no-commit-id", "--name-only", "-r", "-z", parent, commit).split(b"\0") if name]
    deletions, content_entries, reference_entries = [], [], []
    new_blobs = set()
    blob_sizes = {}
    repeated_content_bytes = transmitted_content_bytes = 0
    for path in changed:
        if path not in target:
            deletions.append({"path": path, "mode": "100644", "type": "blob", "sha": None})
            continue
        mode, kind, oid = target[path]
        entry = {"path": path, "mode": mode, "type": kind}
        if kind == "commit":
            reference_entries.append(dict(entry, sha=oid))
            continue
        if kind != "blob":
            raise ValueError("Unsupported changed Git object kind: " + kind)
        if oid in known or oid in new_blobs:
            if oid not in blob_sizes:
                blob_sizes[oid] = int(git("cat-file", "-s", oid))
            repeated_content_bytes += blob_sizes[oid]
            reference_entries.append(dict(entry, sha=oid))
            continue
        blob = git("cat-file", "blob", oid)
        blob_sizes[oid] = len(blob)
        repeated_content_bytes += len(blob)
        content = blob.decode("utf-8")
        digest = hashlib.sha1(b"blob " + str(len(blob)).encode() + b"\0" + blob).hexdigest()
        if digest != oid:
            raise ValueError("Blob identity changed during preparation: " + path)
        content_entries.append(dict(entry, content=content))
        new_blobs.add(oid)
        transmitted_content_bytes += len(blob)

    chunks = []
    target_bytes = min(args.batch_bytes, args.max_payload_bytes or args.batch_bytes)
    # Delete first for file/directory transitions, then create unique blobs
    # before references to those blobs. A Git blob cannot be split across calls.
    for phase in (deletions, content_entries, reference_entries):
        chunk = []
        size = 2
        for entry in phase:
            length = len(encoded(entry))
            if args.max_payload_bytes is not None and length + 2 > args.max_payload_bytes:
                raise ValueError("Entry exceeds hard payload cap: " + entry["path"] +
                                 " (" + str(length + 2) + " bytes)")
            addition = length + (1 if chunk else 0)
            if chunk and size + addition > target_bytes:
                chunks.append(chunk)
                chunk, size = [], 2
                addition = length
            chunk.append(entry)
            size += addition
        if chunk:
            chunks.append(chunk)

    payloads = []
    with tempfile.TemporaryDirectory(prefix="darling-publication-index-") as scratch:
        environment = dict(os.environ, GIT_INDEX_FILE=str(Path(scratch) / "index"))
        git("read-tree", base_tree, environment=environment)
        available = set(known)
        previous = base_tree
        for number, chunk in enumerate(chunks):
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
                record = ("0 " + "0" * 40 if oid is None else
                          entry["mode"] + " " + entry["type"] + " " + oid)
                records.append((record + "\t" + path + "\0").encode())
            git("update-index", "-z", "--index-info", data=b"".join(records), environment=environment)
            # Parent blobs are bound above and already exist at the destination;
            # their bodies need not exist in this partial clone. Newly authored
            # blobs were read and SHA-verified before entering the replay.
            tree = git("write-tree", "--missing-ok", environment=environment).decode().strip()
            raw = encoded(chunk)
            payloads.append({"file": "tree-" + str(number) + ".json", "bytes": len(raw),
                             "sha256": hashlib.sha256(raw).hexdigest(),
                             "base_tree": previous, "expected_tree": tree})
            previous = tree
        if previous != expected_tree:
            raise ValueError("Prepared payloads do not reconstruct the candidate tree")

    summary = {
        "version": 3, "local_commit": commit, "parent": parent, "base_tree": base_tree,
        "parents": bindings,
        "expected_tree": expected_tree, "files": len(changed), "chunks": len(chunks),
        "message": git("show", "-s", "--format=%B", commit).decode().strip(),
        "payload_bytes": sum(item["bytes"] for item in payloads),
        "largest_payload_bytes": max((item["bytes"] for item in payloads), default=0),
        "batch_bytes": args.batch_bytes, "max_payload_bytes": args.max_payload_bytes,
        "unique_new_blobs": len(new_blobs), "reference_entries": len(reference_entries),
        "content_bytes_without_reuse": repeated_content_bytes,
        "content_bytes_transmitted": transmitted_content_bytes,
        "local_tree_replay_verified": True, "payloads": payloads,
    }
    parent_bindings(summary)
    summary["plan_sha256"] = fingerprint(summary)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=args.output.name + ".prepare-", dir=args.output.parent))
    try:
        for metadata, chunk in zip(payloads, chunks):
            (temporary / metadata["file"]).write_bytes(encoded(chunk))
        atomic_json(temporary / "prepared.json", summary)
        atomic_json(temporary / "tree-progress.json", {
            "version": summary["version"], "plan_sha256": summary["plan_sha256"],
            "next": 0, "tree": base_tree})
        if args.output.exists():
            raise ValueError("Output appeared during preparation; preserve its journal")
        os.rename(temporary, args.output)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
    return {key: value for key, value in summary.items() if key not in ("message", "payloads")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    preparation = commands.add_parser("prepare", help="Freeze payloads and their expected trees")
    preparation.add_argument("repository", type=Path)
    preparation.add_argument("commit")
    preparation.add_argument("parent", help="Candidate's first parent and expected branch head")
    preparation.add_argument("output", type=Path)
    preparation.add_argument("--batch-bytes", type=int, default=65536,
                             help="Soft target; an individual Git blob stays whole")
    preparation.add_argument("--max-payload-bytes", type=int,
                             help="Optional hard JSON payload cap; reject an oversized blob")
    preparation.set_defaults(action=prepare)
    reader = commands.add_parser("read", help="Read a verified bounded base64 slice of the next payload")
    reader.add_argument("directory", type=Path)
    reader.add_argument("--batch", type=int, required=True)
    reader.add_argument("--offset", type=int, required=True)
    reader.add_argument("--length", type=int, default=8192)
    reader.set_defaults(action=read_payload)
    acknowledgment = commands.add_parser("advance", help="Record a matching returned tree atomically")
    acknowledgment.add_argument("directory", type=Path)
    acknowledgment.add_argument("--batch", type=int, required=True)
    acknowledgment.add_argument("--plan-sha256", required=True)
    acknowledgment.add_argument("--tree", required=True)
    acknowledgment.set_defaults(action=advance)
    inspection = commands.add_parser("status", help="Verify and summarize the resume position")
    inspection.add_argument("directory", type=Path)
    inspection.set_defaults(action=status)
    arguments = sys.argv[1:]
    # Preserve the old positional preparation command; existing v1 directories
    # are never converted or overwritten by any operation.
    if arguments and arguments[0] not in {"prepare", "read", "advance", "status", "-h", "--help"}:
        arguments = ["prepare", *arguments]
    args = parser.parse_args(arguments)
    try:
        print(json.dumps(args.action(args), separators=(",", ":")))
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        parser.exit(1, "publication: " + str(error) + "\n")


if __name__ == "__main__":
    main()
