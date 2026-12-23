"""Acceptance authentication evidence. This module does not run guest operations."""

import json
import re
from .inventory import ACCOUNT_IMAGE
from .phase import output_digest


def pam_input_evidence(work, source_sha, runtime_digest):
    """A zero checker status also needs its matching sealed before/after data.

    The input checker owns dependency/file validation. The ledger requires its
    actual output, equality and cohort binding instead of trusting status alone.
    """
    before = "direct-contracts/results/pam-inputs-before.json"
    after = "direct-contracts/results/pam-inputs-after.json"
    stage = "direct-contracts/account-stage/manifest.json"
    checksums = {name: output_digest(work, name) for name in (before, after, stage)}
    if any(value is None for value in checksums.values()):
        raise ValueError("PAM input verification lacks before/after or account-stage evidence")
    first = json.loads((work / before).read_text())
    last = json.loads((work / after).read_text())
    if (not isinstance(first, dict) or first != last or first.get("format") != 1 or
            first.get("kind") != "installed-pam-inputs" or first.get("source_sha") != source_sha or
            first.get("runtime_inputs_sha256") != runtime_digest or
            first.get("account_stage_manifest_sha256") != checksums[stage] or
            not first.get("signed_images") or not first.get("services") or not first.get("modules")):
        raise ValueError("PAM input receipts are incomplete, changed or belong to another cohort")
    return checksums

def account_input_evidence(work):
    """Bind ordinary account results to the real fixture and its dependencies.

    These assertions supplement the shared before/after input validation. They
    do not require privileged metadata or qualify password/session behavior.
    """
    inputs = json.loads((work / "direct-contracts/results/pam-inputs-before.json").read_text())
    entries = inputs.get("entry_images")
    modules = inputs.get("modules")
    image = modules.get(ACCOUNT_IMAGE) if isinstance(modules, dict) else None
    if (not isinstance(entries, list) or entries.count(ACCOUNT_IMAGE) != 1 or
            not isinstance(image, dict) or not isinstance(image.get("sha256"), str) or
            not re.fullmatch(r"[0-9a-f]{64}", image["sha256"])):
        raise ValueError("Ordinary account results lack the bound fixture dependency input")
    return {"account_fixture_sha256": image["sha256"]}
