"""Acceptance phase evidence. This module does not run guest operations."""

import hashlib
import json
import re
from .inventory import expected_outputs, SUDO_COMMIT


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def output_digest(work, relative):
    """Hash a regular in-work result, rejecting aliases to previous evidence."""
    path = work / relative
    for component in (path, *path.parents):
        if component == work:
            break
        if component.is_symlink():
            raise ValueError("Result path is a symlink: " + relative)
    if not path.exists():
        return None
    if not path.is_file():
        raise ValueError("Result path is not a regular file: " + relative)
    return digest(path)

def phase_record_path(phase, started=False):
    return "results/phases/" + phase + (".started.json" if started else ".json")

def inspect_phase(work, phase, source_sha, run_id, runtime_digest):
    relative = phase_record_path(phase)
    start_relative = phase_record_path(phase, started=True)
    try:
        if output_digest(work, relative) is None:
            if output_digest(work, start_relative) is not None:
                raise ValueError("Phase started but has no completed seal")
            return {"status": "not_run", "reason": "Phase was not invoked"}
        seal = json.loads((work / relative).read_text())
        start_hash = output_digest(work, start_relative)
        if start_hash is None or start_hash != seal.get("started_sha256"):
            raise ValueError("Phase start record differs from the sealed invocation")
        start = json.loads((work / start_relative).read_text())
        identity = {"format": 1, "phase": phase, "source": source_sha, "run_id": run_id}
        if any(seal.get(key) != value or start.get(key) != value for key, value in identity.items()):
            raise ValueError("Phase belongs to another candidate, run/attempt, or schema")
        if (not isinstance(seal.get("invocation"), str) or
                not re.fullmatch(r"[0-9a-f]{32}", seal["invocation"]) or
                start.get("invocation") != seal["invocation"] or
                start.get("command_sha256") != seal.get("command_sha256")):
            raise ValueError("Phase invocation identity is incomplete or changed")
        status = seal.get("command_status")
        if (seal.get("completed") is not True or type(status) is not int or
                not 0 <= status < 124 or seal.get("problems") != []):
            raise ValueError("Phase did not finish normally")
        if not runtime_digest or seal.get("runtime_after") != runtime_digest:
            raise ValueError("Phase used a different source/runtime receipt")
        before = None if phase == "build" else runtime_digest
        if seal.get("runtime_before") != before or start.get("runtime_before") != before:
            raise ValueError("Source/runtime receipt changed during the phase")
        if (seal.get("verified_runtime_before") != before or
                start.get("verified_runtime_before") != before or
                seal.get("verified_runtime_after") != runtime_digest):
            raise ValueError("Phase lacks matching live source/runtime verification")
        outputs = seal.get("outputs")
        if not isinstance(outputs, dict) or set(outputs) != set(expected_outputs(phase)):
            raise ValueError("Phase output inventory is incomplete or differs from this candidate")
        for name, expected in outputs.items():
            if expected is not None and (not isinstance(expected, str) or
                                        not re.fullmatch(r"[0-9a-f]{64}", expected)):
                raise ValueError("Invalid sealed output digest: " + name)
            if output_digest(work, name) != expected:
                raise ValueError("Phase output changed or appeared after completion: " + name)
        return {"status": "passed", "sha256": digest(work / relative),
                "command_status": status, "invocation": seal["invocation"]}
    except (OSError, ValueError, KeyError, TypeError) as error:
        return {"status": "failed", "reason": str(error)}

def source_receipt(work, source_sha, sudo_commit=SUDO_COMMIT):
    path = work / "runtime-inputs.json"
    expected_digest = work / "results/runtime-inputs.sha256"
    try:
        receipt = json.loads(path.read_text())
        checksum = digest(path)
        if not re.fullmatch(r"[0-9a-f]{40}", source_sha):
            raise ValueError("expected source must be a full commit SHA")
        if receipt["format"] != 1 or receipt["darling"]["commit"] != source_sha:
            raise ValueError("runtime receipt does not identify this candidate")
        if receipt["sudo"]["commit"] != sudo_commit:
            raise ValueError("upstream sudo revision differs from the pinned source")
        if expected_digest.read_text().split()[0] != checksum:
            raise ValueError("runtime receipt differs from the build checksum")
        revisions = receipt["darling"]["submodules"]
        files = receipt["runtime"]["files"]
        required = {"src/external/darlingserver", "src/external/xnu",
                    "src/external/libc", "src/external/libutil"}
        if not isinstance(revisions, dict) or not required.issubset(revisions):
            raise ValueError("runtime receipt omits a required component revision")
        if any(not re.fullmatch(r"[0-9a-f]{40}", value) for value in revisions.values()):
            raise ValueError("runtime receipt contains an invalid component revision")
        # The build's manifest verifier is the authority for the complete file
        # list; the ledger additionally requires the principal credential paths.
        required_files = {"bin/darling", "bin/darlingserver", "libexec/darling/bin/sh",
            "libexec/darling/usr/lib/dyld", "libexec/darling/usr/lib/libpam.2.dylib",
            "libexec/darling/usr/lib/system/libsystem_kernel.dylib",
            "libexec/darling/usr/lib/system/libsystem_c.dylib"}
        if not isinstance(files, dict) or not required_files.issubset(files):
            raise ValueError("runtime receipt omits a required installed image")
        if any(not re.fullmatch(r"[0-9a-f]{64}", value) for value in files.values()):
            raise ValueError("runtime receipt contains an invalid image checksum")
        return {"status": "passed", "sha256": checksum, "components": revisions}
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        return {"status": "failed", "reason": str(error)}
