#!/usr/bin/env python3
"""Summarize one sudo replacement run without treating absent evidence as a pass.

This is a coverage ledger for the exact source/runtime receipt. It does not
attest a build or authorize publication. Host controls never fill guest gates.
Each phase runs once through run-phase.py. Its start record and final seal bind
the candidate, run/attempt ID, runtime receipt and every expected output hash.
The wrapper verifies live sources and installed images at the phase boundaries.
An ordinary nonzero phase exit can retain another gate's complete evidence;
signals, incomplete phases, missing outputs and changed receipts cannot pass.
"""
import argparse
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

# Also support callers loading this entry point by filename with Python -I.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from sudo_evidence.inventory import (
    SUDO_COMMIT,
    BASELINE_HOST_CASES,
    COMPONENT_HOST_CASES,
    ASTC_RETIRED_INTERNAL_CASES,
    ASTC_PUBLIC_CASES,
    REQUIRED_HOST_CASES,
    SUDO_RECIPE_CASES,
    POLICY_CASES,
    COMMAND_CASES,
    AUTHENTICATION_CASES,
    PAM_CASES,
    ACCOUNT_CASES,
    ACCOUNT_IMAGE,
    DELIVERY_SCENARIOS,
    DELIVERY_CONTRACT_CASES,
    DELIVERY_SUMMARY_CASES,
    DELIVERY_CASES,
    REQUIREMENTS,
    PHASE_FOR_STATUS,
    SERVER_CACHE,
    PHASE_EXTRA_OUTPUTS,
    expected_outputs,
)
from sudo_evidence.phase import digest, output_digest, phase_record_path, inspect_phase
from sudo_evidence.phase import source_receipt as _source_receipt
from sudo_evidence.execution import inspect_execution
from sudo_evidence.gate import junit_cases, inspect_gate
from sudo_evidence.credentials import saved_id_evidence
from sudo_evidence.ownership import guest_stat_evidence, ownership_evidence
from sudo_evidence.authentication import pam_input_evidence, account_input_evidence
from sudo_evidence.lifecycle import delivery_runtime_evidence, lifecycle_evidence
from sudo_evidence.diagnostics import server_build_notes, entry_diagnostics, ownership_diagnostics


def source_receipt(work, source_sha):
    return _source_receipt(work, source_sha, SUDO_COMMIT)


def collect(work, source_sha, run_id):
    receipt = source_receipt(work, source_sha)
    phases = {phase: inspect_phase(work, phase, source_sha, run_id, receipt.get("sha256"))
              for phase in PHASE_EXTRA_OUTPUTS}
    gates = []
    for requirement in REQUIREMENTS:
        gate = inspect_gate(work, requirement)
        phase = PHASE_FOR_STATUS[requirement[2][0]]
        gate["phase"] = phase
        evidence = phases[phase]
        if evidence["status"] != "passed":
            if evidence["status"] == "failed" or gate["evidence"]:
                gate["status"] = "failed"
            elif gate["status"] == "passed":
                gate["status"] = "not_run"
            gate["problems"].append("phase " + phase + ": " + evidence["reason"])
        else:
            gate["phase_seal_sha256"] = evidence["sha256"]
        if "groups" in requirement[2]:
            inspect_execution(work, gate)
        if "credential-saved-ids" in requirement[2] and gate["status"] == "passed":
            try:
                gate["evidence"].update(saved_id_evidence(work, source_sha, receipt))
            except (OSError, ValueError, KeyError, TypeError) as error:
                gate["status"] = "failed"
                gate["problems"].append(str(error))
        if "pam-inputs" in requirement[2] and gate["status"] == "passed":
            try:
                gate["evidence"].update(pam_input_evidence(work, source_sha, receipt.get("sha256")))
            except (OSError, ValueError, KeyError, TypeError) as error:
                gate["status"] = "failed"
                gate["problems"].append(str(error))
        if ("pam-guest-metadata" in requirement[2] and evidence["status"] == "passed" and
                gate["status"] != "not_run"):
            try:
                gate["evidence"].update(guest_stat_evidence(work))
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
                gate["status"] = "failed"
                gate["problems"].append(str(error))
        if "account-contracts" in requirement[2] and gate["status"] == "passed":
            try:
                gate["evidence"].update(account_input_evidence(work))
            except (OSError, ValueError, KeyError, TypeError) as error:
                gate["status"] = "failed"
                gate["problems"].append(str(error))
        if requirement[0] == 'Persistent ownership and copy-up' and gate['status'] == 'passed':
            try:
                gate['evidence'].update(ownership_evidence(work, source_sha, run_id, receipt.get('sha256')))
            except (OSError, ValueError, KeyError, TypeError) as error:
                gate['status'] = 'failed'
                gate['problems'].append(str(error))
        if requirement[0] == 'Prefix lifecycle and shutdown' and gate['status'] == 'passed':
            try:
                gate['evidence'].update(lifecycle_evidence(work, source_sha, run_id, receipt.get('sha256')))
            except (OSError, ValueError, KeyError, TypeError) as error:
                gate['status'] = 'failed'
                gate['problems'].append(str(error))
        gates.append(gate)
    # A rejection is meaningful only after the same candidate's direct positive
    # profile has worked. Do not rely on workflow ordering to enforce this when
    # reading retained results or an interrupted run.
    by_name = {gate["gate"]: gate for gate in gates}
    active = by_name["Active policy rejection"]
    positive = by_name["Direct sudo and policy"]
    if positive["status"] != "passed":
        if active["status"] == "passed":
            active["status"] = "failed"
        active["problems"].append("Required same-cohort direct positive policy gate is " + positive["status"])
    else:
        active["positive_phase_seal_sha256"] = positive["phase_seal_sha256"]
    normal = by_name['Normal-path fresh/upgrade/persistence/rollback']
    prior = [gate for gate in gates if gate['gate'] not in (
        'Normal-path fresh/upgrade/persistence/rollback', 'Package-manager install, upgrade and removal')]
    if normal['status'] == 'passed':
        try:
            if any(gate['status'] != 'passed' for gate in prior):
                raise ValueError('Required same-cohort prerequisites did not all pass before normal-path acceptance')
            normal['evidence'].update(delivery_runtime_evidence(work, source_sha, run_id, phases))
        except (OSError, ValueError, KeyError, TypeError, ET.ParseError) as error:
            normal['status'] = 'failed'
            normal['problems'].append(str(error))
    complete = receipt["status"] == "passed" and all(g["status"] == "passed" for g in gates)
    return {"format": 1, "source": source_sha, "run_id": run_id, "sudo_source": SUDO_COMMIT,
            "diagnostics": server_build_notes(work, phases["build"]) + entry_diagnostics(work, by_name) +
                           ownership_diagnostics(work, phases["direct"]),
            "declared_scope": {"guest_architecture": "x86_64", "launcher_mode_target": "Root",
                "other_launcher_modes": "not_evaluated_by_this_workflow"},
            "receipt": receipt, "phases": phases, "gates": gates,
            "conclusion": "ACCEPTANCE_PASSED" if complete else "NOT_QUALIFIED",
            "publication": "Separate PR-series review and owner authorization are required."}


def markdown(report):
    lines = ["## Sudo replacement: " + report["conclusion"], "",
        "Candidate: `" + report["source"] + "`.", "",
        "Declared target: x86_64 with Root launcher startup and an ordinary guest caller. "
        "Launcher mode needs its own runtime observation; overlay selection does not establish it. "
        "Rootless and NonRoot need separate qualification.", "",
        "| Milestone | Required evidence | Result | Cases | Skipped |",
        "|---|---|---|---:|---:|"]
    for gate in report["gates"]:
        lines.append(f"| {gate['milestone']} | {gate['gate']} | "
                     f"{gate['status'].upper().replace('_', ' ')} | {gate['tests']} | {gate.get('skipped', 'â€”')} |")
    for gate in report["gates"]:
        if "execution_entry" in gate:
            lines.extend(["", "### Guest execution identity", "", "| Probe | Entry IDs |", "|---|---|"])
            for lane, status in gate["execution_entry"].items():
                lines.append(f"| {lane} | {status} |")
    for note in report.get("diagnostics", []):
        lines.extend(["", note])
    if report["receipt"]["status"] != "passed":
        lines += ["", "Source/runtime receipt failed validation."]
    lines += ["", "Missing, skipped, malformed or incomplete results cannot pass. "
        "Host controls, policy-only authentication bypasses, saved-ID observations "
        "and shim bootstrap results do not qualify the corresponding guest gates. "
        "Ordinary account/account-only PAM checks do not qualify passwords, credential "
        "establishment, sessions or sudo authentication. Package archives do not qualify "
        "package-manager lifecycle operations.",
        "", report["publication"], ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--run-id", required=True, help="Unique run and attempt, e.g. GITHUB_RUN_ID:GITHUB_RUN_ATTEMPT")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--markdown", type=Path)
    args = parser.parse_args()
    report = collect(args.work.resolve(), args.source_sha, args.run_id)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps(report, indent=2, sort_keys=True))
    if args.markdown:
        with args.markdown.open("a") as stream:
            stream.write(markdown(report))
    return 0 if report["conclusion"] == "ACCEPTANCE_PASSED" else 1


if __name__ == "__main__":
    sys.exit(main())
