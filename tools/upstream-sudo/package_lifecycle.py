#!/usr/bin/env python3
"""Prepare exact package lifecycle inputs without running a package transaction.

The live entry point uses the existing acceptance and archive inspectors. This
module has no executor, privileged command, phase-sealing path or lifecycle
success producer. A prepared plan always remains NOT_EXECUTED.
"""
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import tarfile
import zipfile

import acceptance
import package_artifacts as artifacts
import package_baseline as baseline
import package_producer as producer

RECIPE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    'package_lifecycle_artifact_reader', RECIPE / 'run-package-artifacts.py')
artifact_reader = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(artifact_reader)

OUTPUT_DIRECTORY = 'package-lifecycle-preparation'
MAX_JSON_BYTES = 128 * 1024 ** 2
MAX_ARCHIVES = 64
MAX_ARCHIVE_BYTES = 1024 ** 3
MAX_TOTAL_ARCHIVE_BYTES = 8 * 1024 ** 3
BASELINE_PACKAGES = frozenset((
    'darling-cli', 'darling-core', 'darling-system',
    'darling-cli-gui-common', 'darling-cli-python2-common'))
NATIVE_PACKAGE = 'darling-core-native'
TRANSFERRED_NATIVE_PATHS = (
    'usr/bin/darling', 'usr/bin/darlingserver',
    'usr/libexec/darling/usr/libexec/darling/mldr')
EXECUTION_BLOCKERS = (
    ('private_package_root',
     'A transaction-capable private root with actual native dependency installation, '
     'bounded process teardown and unchanged outer runtime has not been qualified.'),
    ('installed_metadata_finalization',
     'Normal package metadata finalization exists, but a real target dependency/runtime '
     'installation with settled package states and the exact installed generations '
     'has not been qualified.'),
    ('packaged_runtime_witness',
     'Independent baseline/candidate guest runtime, package-state and rollback '
     'observations have not been implemented and qualified.'),
)
UNQUALIFIED = {name: False for name in (
    'execution_ready', 'guest_execution', 'installation_changed',
    'package_manager_qualified', 'native_dependency_resolution_qualified',
    'runtime_qualified', 'rollback_qualified',
    'original_runtime_restoration_qualified')}


class Blocked(ValueError):
    """Required earlier execution evidence is absent or has not passed."""


def load_json(path):
    artifacts.regular(path)
    with path.open('rb') as stream:
        data = stream.read(MAX_JSON_BYTES + 1)
    if len(data) > MAX_JSON_BYTES:
        raise ValueError('Package preparation JSON exceeds its inspection bound')
    return json.loads(data)


def file_record(path):
    artifacts.regular(path)
    return {'path': str(path), 'size': path.stat().st_size,
            'sha256': artifacts.digest(path)}


def write_new(path, value):
    data = (json.dumps(value, indent=2, sort_keys=True) + '\n').encode()
    if len(data) > MAX_JSON_BYTES:
        raise ValueError('Package preparation output exceeds its size bound')
    # The enclosing output directory is created exclusively by prepare().
    with path.open('xb') as stream:
        stream.write(data)


def require_prerequisites(value, source_sha, run_id):
    if (value.get('source') != source_sha or value.get('run_id') != run_id or
            value.get('receipt', {}).get('status') != 'passed' or
            not re.fullmatch('[0-9a-f]{64}', value.get('receipt', {}).get('sha256', ''))):
        raise Blocked('A passing matching source/runtime receipt is required')
    required = {item[0] for item in acceptance.REQUIREMENTS} - {producer.PACKAGE_GATE}
    gates = value.get('gates', [])
    names = [item.get('gate') for item in gates]
    if len(names) != len(set(names)):
        raise Blocked('The prerequisite ledger has duplicate gate identities')
    by_name = {item.get('gate'): item for item in gates}
    missing = [name for name in sorted(required)
               if by_name.get(name, {}).get('status') != 'passed']
    if missing:
        raise Blocked('Earlier package prerequisites have not passed: ' + ', '.join(missing))
    return value['receipt']['sha256']


def require_artifact_phase(work, source_sha, run_id, runtime_digest):
    phase = acceptance.inspect_phase(work, 'package-artifacts', source_sha,
                                     run_id, runtime_digest)
    if phase.get('status') != 'passed' or phase.get('command_status') != 0:
        raise Blocked('The same-run Debian artifact phase has not passed: ' +
                      phase.get('reason', 'nonzero command status'))
    if (work / 'results/package-artifacts.status').read_text() != '0\n':
        raise Blocked('The actual Debian archive preparation status is not zero')
    report = load_json(work / 'package-artifacts/results/report.json')
    if (report.get('status') != 'inspected' or report.get('source_sha') != source_sha or
            report.get('run_id') != run_id or
            report.get('runtime_receipt_sha256') != runtime_digest or
            report.get('archives_receipt_sha256') != artifacts.digest(
                work / 'package-artifacts/results/archives.json')):
        raise ValueError('The sealed archive report does not bind this preparation')
    return phase


def reinspect_candidate(work, source_sha, run_id, runtime_digest):
    directory = work / 'package-artifacts'
    saved = load_json(directory / 'results/archives.json')
    records = saved.get('archives', [])
    if not isinstance(records, list) or not 0 < len(records) <= MAX_ARCHIVES:
        raise ValueError('An explicit bounded candidate archive set is required')
    paths = [Path(item['path']) for item in records]
    if len(paths) != len(set(paths)) or any(path.parent != directory for path in paths):
        raise ValueError('Candidate archives must be distinct direct artifact outputs')
    total = 0
    for path in paths:
        record = file_record(path)
        if record['size'] > MAX_ARCHIVE_BYTES:
            raise ValueError('A candidate archive exceeds its inspection bound')
        total += record['size']
    if total > MAX_TOTAL_ARCHIVE_BYTES:
        raise ValueError('The candidate archive set exceeds its aggregate bound')
    changes_paths = list(directory.glob('*.changes'))
    if len(changes_paths) != 1 or file_record(changes_paths[0])['size'] > MAX_JSON_BYTES:
        raise ValueError('Expected one bounded actual Debian changes file')
    actual_paths, metadata = artifact_reader.changed_archives(directory)
    if sorted(paths) != actual_paths or saved.get('debian_build_metadata') != metadata:
        raise ValueError('The candidate archive set differs from the actual Debian build outputs')
    selection = directory / 'source/debbuild/sudo-package-selection.json'
    # This reuses real dpkg tar readers, live source/selection checks and the
    # native version/relationship resolver for the concrete CLI closure.
    current = artifacts.inspect_artifacts(selection, paths)
    extra = {'debian_build_metadata', 'source_copy'}
    if (set(saved) != set(current) | extra or
            {key: saved[key] for key in current} != current or
            current.get('source_sha') != source_sha or current.get('run_id') != run_id or
            current.get('runtime_receipt_sha256') != runtime_digest):
        raise ValueError('Candidate reinspection differs from the sealed archive receipt')
    return saved, selection, changes_paths[0]


def make_plan(candidate_receipt, baseline_receipt, source_sha, run_id, runtime_digest):
    selected = candidate_receipt['candidate_set']
    candidates = {item['package']: item for item in selected['cli_closure']['packages']}
    old_names = set(baseline_receipt['cli_closure']['packages'])
    if (old_names != BASELINE_PACKAGES or
            set(candidates) != BASELINE_PACKAGES | {NATIVE_PACKAGE}):
        raise ValueError('Unsupported baseline or candidate CLI package migration')
    old = {}
    for name in sorted(old_names):
        value = baseline_receipt['packages'][name]
        fields = value['control']
        if fields['architecture'] != 'amd64':
            raise ValueError('Historical package architecture differs from the reviewed migration')
        old[name] = {'package': name, 'version': fields['version'],
            'architecture': fields['architecture'], 'archive_member': value['archive_member'],
            'archive_sha256': value['sha256'], 'archive_size': value['size']}
    for name, value in candidates.items():
        if value['architecture'] != ('amd64' if name == NATIVE_PACKAGE else 'all'):
            raise ValueError('Candidate package architecture differs from the reviewed migration')
    comparison = baseline_receipt.get('candidate_version_comparison')
    if (not comparison or comparison.get('strictly_older') is not True or
            comparison.get('status') != 0 or comparison.get('candidate') != candidates['darling-cli'] or
            comparison.get('baseline_version') != old['darling-cli']['version']):
        raise ValueError('The actual candidate CLI lacks matching native version comparison')
    transfers = []
    projected = selected['runtime_projection']['files']
    anchors = baseline_receipt['anchor_projection']['files']
    for path in TRANSFERRED_NATIVE_PATHS:
        before, after = anchors[path], projected[path.removeprefix('usr/')]
        if before['package'] != 'darling-core' or after['package'] != NATIVE_PACKAGE:
            raise ValueError('A native runtime anchor has an unexpected package owner')
        transfers.append({'path': '/' + path, 'baseline_owner': before['package'],
            'candidate_owner': after['package'], 'baseline_sha256': before['file']['sha256'],
            'candidate_sha256': after['file']['sha256'],
            'required_rollback_owner': before['package']})
    return {'format': 1, 'kind': 'darling-package-lifecycle-plan',
        'source_sha': source_sha, 'run_id': run_id, 'runtime_receipt_sha256': runtime_digest,
        'execution_status': 'NOT_EXECUTED', **UNQUALIFIED,
        'candidate_packages': [candidates[name] for name in sorted(candidates)],
        'baseline_packages': [old[name] for name in sorted(old)],
        'excluded_candidate_packages': selected['cli_closure']['excluded_packages'],
        'version_comparison': comparison,
        'architecture_transitions': [{'package': name, 'baseline': 'amd64', 'candidate': 'all'}
                                     for name in sorted(old)],
        'native_ownership_transfers': transfers,
        'rollback_removes': [NATIVE_PACKAGE],
        'native_dependency_clauses': {
            'baseline': baseline_receipt['cli_closure']['external_dependencies'],
            'candidate': selected['cli_closure']['external_dependencies']},
        'candidate_runtime_projection': selected['runtime_projection'],
        'baseline_runtime_anchors': baseline_receipt['anchor_projection'],
        'baseline_provenance_scope': baseline_receipt['provenance_scope'],
        'required_cases': {
            'guest-packages.install': ['candidate-native-install', 'configured-package-state',
                'installed-image-and-metadata', 'ordinary-fresh-prefix', 'verified-shutdown'],
            'guest-packages.upgrade': ['baseline-native-install', 'baseline-existing-prefix',
                'retained-state-before', 'verified-shutdown', 'native-package-migration',
                'candidate-runtime-with-existing-prefix', 'retained-state-after', 'verified-shutdown'],
            'guest-packages.remove': ['candidate-native-remove', 'package-database-state',
                'removed-executables', 'retained-conffiles-and-prefix', 'no-surviving-runtime'],
            'guest-packages.rollback': ['verified-shutdown', 'native-baseline-downgrade',
                'candidate-native-owner-removal', 'baseline-package-state-and-anchors',
                'baseline-runtime-with-retained-state', 'verified-shutdown']},
        'execution_blockers': [{'id': key, 'reason': reason} for key, reason in EXECUTION_BLOCKERS]}


def prepare(work, checkout, source_sha, run_id, baseline_archive):
    """Write one fresh preparation result; no package lifecycle outputs are written."""
    producer.canonical(work)
    producer.canonical(checkout)
    if (not re.fullmatch('[0-9a-f]{40}', source_sha) or
            not re.fullmatch('[0-9]+:[0-9]+', run_id) or checkout == work or
            checkout in work.parents or work in checkout.parents):
        raise ValueError('Distinct canonical inputs and an exact source/run are required')
    phase = work / OUTPUT_DIRECTORY
    phase.mkdir(mode=0o700)
    report = {'format': 1, 'kind': 'darling-package-lifecycle-preparation',
        'source_sha': source_sha, 'run_id': run_id, 'status': 'failed',
        'execution_status': 'NOT_EXECUTED', **UNQUALIFIED, 'problems': [],
        'execution_blockers': [{'id': key, 'reason': reason} for key, reason in EXECUTION_BLOCKERS]}
    prerequisites = captured = plan = None
    runtime_digest = None
    checks_started = False
    try:
        prerequisites = acceptance.collect(work, source_sha, run_id)
        write_new(phase / 'prerequisites.json', prerequisites)
        runtime_digest = require_prerequisites(prerequisites, source_sha, run_id)
        report['runtime_receipt_sha256'] = runtime_digest
        artifact_phase = require_artifact_phase(work, source_sha, run_id, runtime_digest)
        report['artifact_phase_sha256'] = artifact_phase['sha256']
        checks_started = True
        unused, inventory_digest, checked_runtime = producer.qualified_inventory(
            work, checkout, checkout, source_sha, run_id)
        if checked_runtime != runtime_digest:
            raise ValueError('Live package selection uses another runtime receipt')
        report['system_inventory_sha256'] = inventory_digest
        current, selection, changes = reinspect_candidate(work, source_sha, run_id, runtime_digest)
        if current['system_inventory_sha256'] != inventory_digest:
            raise ValueError('Candidate archives use another sealed system inventory')
        candidate_cli = next(item for item in current['candidate_set']['cli_closure']['packages']
                             if item['package'] == 'darling-cli')
        historical = baseline.inspect_baseline(baseline_archive, Path(candidate_cli['archive_path']))
        plan = make_plan(current, historical, source_sha, run_id, runtime_digest)
        inputs = [work / 'runtime-inputs.json', selection, changes, baseline_archive, baseline.SPEC,
            work / 'package-artifacts/results/archives.json',
            work / 'package-artifacts/results/report.json',
            work / acceptance.phase_record_path('package-artifacts'),
            work / acceptance.phase_record_path('package-artifacts', started=True)]
        inputs.extend(Path(item['path']) for item in current['archives'])
        captured = [file_record(path) for path in inputs]
        expected = {str(work / 'runtime-inputs.json'): runtime_digest,
            str(selection): current['selection_sha256'],
            str(changes): current['debian_build_metadata']['sha256'],
            str(baseline_archive): historical['archive']['sha256'],
            str(baseline.SPEC): historical['specification_sha256']}
        expected.update({item['path']: item['sha256'] for item in current['archives']})
        if any(item['path'] in expected and item['sha256'] != expected[item['path']]
               for item in captured):
            raise ValueError('An input changed after its inspection and before capture')
        report['inputs'] = captured
        report['baseline_specification_sha256'] = historical['specification_sha256']
        report['baseline_archive_sha256'] = historical['archive']['sha256']
        report['candidate_archive_count'] = len(current['archives'])
        report['status'] = 'prepared'
    except Blocked as error:
        report.update(status='blocked', problems=[str(error)])
    except TimeoutError as error:
        # The command's deadline may interrupt archive inspection. Do not start
        # another lengthy live verification after that deadline has expired.
        # No plan is published and no final identity observation is claimed.
        report.update(status='failed', timed_out=True, identity_rechecked=False)
        report['problems'].append(str(error))
    except (OSError, ValueError, KeyError, TypeError, StopIteration,
            subprocess.SubprocessError, tarfile.TarError, zipfile.BadZipFile) as error:
        report['problems'].append(str(error))
    finally:
        if checks_started and not report.get('timed_out'):
            try:
                unused, inventory_digest, checked_runtime = producer.qualified_inventory(
                    work, checkout, checkout, source_sha, run_id)
                if (checked_runtime != runtime_digest or
                        report.get('system_inventory_sha256', inventory_digest) != inventory_digest):
                    raise ValueError('Live source/runtime or selected inventory changed during preparation')
                if acceptance.collect(work, source_sha, run_id) != prerequisites:
                    raise ValueError('The prerequisite evidence changed during preparation')
                if captured and [file_record(Path(item['path'])) for item in captured] != captured:
                    raise ValueError('A package preparation input changed before publication')
                report['identity_rechecked'] = True
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
                report['status'] = 'failed'
                report['problems'].append('Final input verification failed: ' + str(error))
    if report['status'] == 'prepared':
        write_new(phase / 'plan.json', plan)
        report['plan_sha256'] = artifacts.digest(phase / 'plan.json')
    write_new(phase / 'report.json', report)
    return report
