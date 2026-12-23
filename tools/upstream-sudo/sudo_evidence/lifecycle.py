"""Acceptance lifecycle evidence. This module does not run guest operations."""

import importlib.util
import json
from pathlib import Path
from .inventory import expected_outputs
from .phase import digest, output_digest


def delivery_runtime_evidence(work, source_sha, run_id, phases):
    """Recompute the result from its real cases, command logs and receipts."""
    checksums = {}
    for relative in expected_outputs('delivery-runtime'):
        checksum = output_digest(work, relative)
        if checksum is None:
            raise ValueError('Normal-path qualification omits required evidence: ' + relative)
        checksums[relative] = checksum
    path = Path(__file__).resolve().parents[1].joinpath('delivery-runtime') / 'results.py'
    spec = importlib.util.spec_from_file_location('normal_path_ledger_results', path)
    producer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(producer)
    expected, unused_junit = producer.produce(work, source_sha, run_id)
    recorded = json.loads((work / 'delivery-runtime/results/report.json').read_text())
    if recorded != expected or expected.get('status') != 'passed' or expected.get('restoration') != 'passed':
        raise ValueError('Normal-path result does not match its actual guest/lifecycle/restoration evidence')
    for phase, checksum in expected['required_phase_seals'].items():
        if phases.get(phase, {}).get('status') != 'passed' or phases[phase].get('sha256') != checksum:
            raise ValueError('Normal-path prerequisites use a different phase invocation: ' + phase)
    checksums.update(expected['evidence'])
    return checksums

def lifecycle_evidence(work, source_sha, run_id, receipt_hash):
    """Require actual startup modes, ordinary identities and both stop boundaries."""
    if (work / "results/lifecycle-build.status").read_text().strip() != "0":
        raise ValueError("Lifecycle fixture/observer build did not pass")
    path = Path(__file__).resolve().parents[1].joinpath('lifecycle') / 'run.py'
    spec = importlib.util.spec_from_file_location('prefix_lifecycle_results', path)
    producer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(producer)
    checksums = producer.verify_evidence(work, source_sha, run_id, receipt_hash)
    checksums['results/lifecycle-build.status'] = digest(work / 'results/lifecycle-build.status')
    return checksums
