"""Acceptance credentials evidence. This module does not run guest operations."""

import importlib.util
import json
from pathlib import Path
import re
import stat
from .phase import digest, output_digest


def saved_id_evidence(work, source_sha, runtime_receipt):
    """Require approved source inputs and an unchanged installed probe.

    The separate guest status/XML remains mandatory. These receipts cannot
    themselves establish that a public credential call executed or succeeded.
    """
    prefix = 'privilege-contracts/results/'
    names = [prefix + 'credential-saved-id-decision.json',
             prefix + 'credential-saved-ids-before.json', prefix + 'credential-saved-ids-after.json',
             prefix + 'credential-saved-id-review.json', prefix + 'probes.sha256',
             'results/credential-saved-id-review.status', 'results/credential-saved-ids-build.status']
    checksums = {name: output_digest(work, name) for name in names}
    if any(value is None for value in checksums.values()):
        raise ValueError('Saved-ID evidence lacks its decision, history or before/after probe inputs')
    if ((work / names[-2]).read_text().strip() != '2' or
            (work / names[-1]).read_text().strip() != '0'):
        raise ValueError('Saved-ID history verification or probe build did not complete')
    directory = Path(__file__).resolve().parents[1].joinpath('credential-saved-ids')
    approved_path = directory / 'development-decision.json'
    approved = json.loads(approved_path.read_text())
    historical_path = directory.parent / 'credential-pairs/saved-id-review.json'
    historical_source = json.loads(historical_path.read_text())
    native = {key: historical_source['native_observation'][key] for key in
              ('source_sha', 'run_id', 'job_id', 'decoded_log_sha256', 'fixture_sha256')}
    decision = json.loads((work / names[0]).read_text())
    expected_heads = {name: runtime_receipt.get('components', {}).get(name)
                      for name in ('src/external/darlingserver', 'src/external/xnu')}
    if (not isinstance(decision, dict) or decision.get('format') != 1 or
            decision.get('kind') != 'paired-id-development-decision' or
            decision.get('source_sha') != source_sha or
            decision.get('review_status') != 'approved-development' or
            decision.get('development_rule_approved') is not True or
            decision.get('runtime_qualified') is not False or decision.get('native_target_qualified') is not False or
            decision.get('decision_sha256') != digest(approved_path) or
            decision.get('bound_sources') != approved.get('bound_sources') or
            decision.get('component_bound_sources') != approved.get('component_bound_sources') or
            decision.get('component_heads') != expected_heads or any(value is None for value in expected_heads.values()) or
            decision.get('historical_review_sha256') != approved.get('historical_review_sha256') or
            decision.get('historical_review_sha256') != digest(historical_path) or
            decision.get('native_evidence') != native or
            decision.get('required_guest_test') != 'guest-credentials.saved-ids' or
            decision.get('required_gate') != 'Reviewed saved-ID transition rules'):
        raise ValueError('Saved-ID development decision differs from the source/runtime cohort')
    historical = json.loads((work / names[3]).read_text())
    if (not isinstance(historical, dict) or historical.get('source_sha') != source_sha or
            historical.get('kind') != 'paired-id-review' or historical.get('review_status') != 'unresolved' or
            historical.get('review_qualified') is not False or historical.get('runtime_qualified') is not False or
            historical.get('review_ledger_sha256') != decision['historical_review_sha256'] or
            historical.get('native_evidence') != decision.get('native_evidence')):
        raise ValueError('Saved-ID development must preserve the bounded historical observation record')
    before = json.loads((work / names[1]).read_text())
    after = json.loads((work / names[2]).read_text())
    image = '/opt/darling-privilege-contracts/credential-saved-ids'
    built = str(work / 'privilege-contracts/bin/credential-saved-ids')
    if (not isinstance(before, dict) or before != after or before.get('format') != 1 or
            before.get('kind') != 'saved-id-probe-inputs' or before.get('source_sha') != source_sha or
            before.get('runtime_inputs_sha256') != runtime_receipt.get('sha256') or
            before.get('decision_receipt_sha256') != checksums[names[0]] or
            before.get('guest_image') != image or before.get('built_path') != built or
            before.get('installed_path') != '/usr/libexec/darling' + image or
            before.get('guest_executed') is not False or before.get('runtime_qualified') is not False or
            not isinstance(before.get('image_sha256'), str) or
            not re.fullmatch('[a-f0-9]{64}', before['image_sha256'])):
        raise ValueError('Saved-ID probe inputs changed or belong to another source/runtime cohort')
    identities = [before.get(name) for name in ('built_identity', 'installed_identity')]
    fields = {'dev', 'ino', 'mode', 'uid', 'gid', 'size', 'mtime_ns', 'ctime_ns'}
    if any(not isinstance(value, dict) or set(value) != fields or
           any(type(number) is not int or number < 0 for number in value.values()) or
           not stat.S_ISREG(value['mode']) or not 4 <= value['size'] <= 32 * 1024 * 1024
           for value in identities):
        raise ValueError('Saved-ID probe input identity is incomplete or nonregular')
    original, installed = identities
    if ((installed['uid'], installed['gid'], stat.S_IMODE(installed['mode'])) != (0, 0, 0o6755) or
            original['size'] != installed['size'] or
            (original['dev'], original['ino']) == (installed['dev'], installed['ino'])):
        raise ValueError('Saved-ID installed probe lacks distinct protected backing')
    if (work / names[4]).read_text().splitlines().count(before['image_sha256'] + '  ' + built) != 1:
        raise ValueError('Saved-ID probe hash is absent or duplicated in the signed build inventory')
    return checksums
