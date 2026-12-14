#!/usr/bin/env python3
"""Recover one installed-selector run using its exact executed Git sources.

Offline only: no log fetch, native execution, repository writes or publication.
Original transported bytes stay compact and unchanged. Only the frozen lifecycle
validator expands its own detail table before provenance and GC inspection.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys


HERE = Path(__file__).resolve().parent
LEGACY = HERE.parent / 'local-evidence/composefs-coordinator-2026-12-04/recovery-tools'
SPEC = importlib.util.spec_from_file_location('composefs_recovery_common', LEGACY / 'verify-composefs-coordinator.py')
common = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(common)
require, sha, load, read_json = common.require, common.sha, common.load, common.read_json
MODULE, SERVER = common.MODULE, common.SERVER
OUTCOMES = (*common.OUTCOMES, 'installed_selector_joined')
CASES = ('normal', 'helper-failure', 'capture-failure', 'parent-kill', 'namespace-pin',
         'unprotected-helper', 'unprotected-ancestry', 'runtime-mismatch', 'selection-mismatch',
         'missing-selection', 'malformed-selection', 'launcher-mismatch', 'helper-hash-mismatch',
         'stale-selection', 'helper-timeout', 'helper-parent-kill')
ORIGINAL_FILES = ('report.json', 'build-report.json', 'guest-input.json', 'probe-runtime.json',
                  'sources-before.json', 'tools-before.json', 'guest/guest-report.json',
                  'guest/native.json', 'guest/native.stderr', 'guest/tools-before.json', 'workflow.json')


def write_once(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    require(not path.is_symlink(), 'generated output is a symlink: ' + str(path))
    if path.exists():
        require(path.read_bytes() == raw, 'generated output already differs: ' + str(path))
    else:
        with path.open('xb') as stream:
            stream.write(raw)


def profile(api, lifecycle):
    require(tuple(api.AUTHORITY_OUTCOMES) == OUTCOMES and tuple(lifecycle.CASES) == CASES,
            'executed source does not declare the six-join, sixteen-case selector profile')
    require(callable(getattr(lifecycle, 'expanded_details', None)) and
            callable(getattr(lifecycle, 'validate_selector', None)),
            'executed source lacks its selector/detail validators')


def freeze(args, contract, inventory):
    """Copy only hash-bound blobs from the requested commits, never HEAD files."""
    freezer = load('composefs_source_git_helpers', common.FREEZER)
    require(contract['root_commit'] == args.root_commit and
            contract['authority']['server_commit'] == args.server_commit, 'executed source tuple differs')
    link = freezer.git(args.checkout, 'ls-tree', args.root_commit, '--', SERVER).decode().split()
    require(link == ['160000', 'commit', args.server_commit, SERVER], 'root/server gitlink differs')
    expected = dict(contract['source_files'])
    expected['authority'] = {key: contract['authority'][key] for key in ('server_commit', 'source_digest', 'source_files')}
    require(inventory == expected, 'preserved source inventory differs from execution input')
    root = args.work / 'frozen-source'
    require(not root.is_symlink(), 'frozen source root is a symlink')
    names, counts = set(), {}
    for kind, mapping, checkout, commit, prefix in (
            ('root', contract['source_files'], args.checkout, args.root_commit, ''),
            ('server', contract['authority']['source_files'], args.checkout / SERVER, args.server_commit, SERVER + '/')):
        counts[kind] = len(mapping)
        for name, digest in mapping.items():
            require(isinstance(name, str) and re.fullmatch('[A-Za-z0-9_./-]+', name) and
                    not name.startswith('/') and all(part not in ('', '.', '..') for part in name.split('/')) and
                    (not prefix or name.startswith(prefix)) and name not in names,
                    'unsafe or overlapping frozen source path')
            require(isinstance(digest, str) and re.fullmatch('[0-9a-f]{64}', digest), 'invalid source digest')
            names.add(name)
            raw = freezer.git(checkout, 'show', commit + ':' + name[len(prefix):])
            require(sha(raw) == digest, 'Git source content differs: ' + name)
            target = root / name
            require(all(not parent.is_symlink() for parent in target.parents if parent != root.parent),
                    'frozen source has a symlink ancestor')
            write_once(target, raw)
    require({path.relative_to(root).as_posix() for path in root.rglob('*') if path.is_file()} == names,
            'frozen source contains undeclared files')
    api = load('selector_frozen_vm', root / MODULE / 'vm-run.py')
    lifecycle = load('selector_frozen_lifecycle', root / MODULE / 'startup.py')
    profile(api, lifecycle)
    api.validate_contract(contract)
    authority = api.authority_controller()
    require(authority.source_files(root) == contract['authority']['source_files'] and
            api.source_inventory(root, committed=False, authority=True) == contract['source_files'],
            'frozen validator source membership differs')
    return root, counts, api, lifecycle, authority


def transport(args, host, extraction):
    """Reconcile preserved and working copies against all seven original hashes."""
    files = host['transport']['files']
    rows = extraction['guest_transport_reconciliation']
    require(len(rows) == len(files) == 7 and {row['guest_file'] for row in rows} == set(files),
            'guest transport membership differs')
    for row in rows:
        name = row['guest_file']
        require(name in ('guest-report.json', 'native.json', 'native.stderr', 'sources-before.json',
                         'sources-after.json', 'tools-before.json', 'tools-after.json'), 'unknown guest output')
        expected_path = 'sources-before.json' if name.startswith('sources-') else \
            'guest/tools-before.json' if name.startswith('tools-') else 'guest/' + name
        require(row['preserved_as'] == expected_path, 'guest output preservation map differs')
        raw = (args.work / 'guest' / name).read_bytes()
        require(raw == (args.evidence / expected_path).read_bytes() and row['transport_match'] is True and
                files[name]['status'] == 'extracted' and
                len(raw) == row['bytes'] == files[name]['bytes'] and
                sha(raw) == row['sha256'] == files[name]['sha256'], 'transported guest bytes changed: ' + name)
    for name in ORIGINAL_FILES[:-1]:
        require((args.work / name).read_bytes() == (args.evidence / name).read_bytes(),
                'preserved original differs from extracted bytes: ' + name)


def policy_binding(expected, independent):
    # Every lifecycle installation copies policy A, even when capture-failure
    # deliberately selects image B. The per-case argv is not its own authority.
    require(isinstance(independent, dict) and all(expected[key] == independent.get(key)
            for key in ('generation_id', 'manifest_sha256')),
            'case authored policy differs from the independent outer selection')


def startup_summary(value, lifecycle, contract, independent_policy):
    if value is None:
        return None, {'present': False, 'validated': False}
    expanded = lifecycle.expanded_details(value)
    require(set(expanded.get('cases', {})).issubset(CASES), 'unexpected startup case')
    completed = expanded.get('status') == 'completed'
    if completed:
        lifecycle.validate_result(value)
        require(set(expanded['cases']) == set(CASES), 'completed startup omitted selector controls')
    else:
        require(all(expanded.get(key) is False for key in OUTCOMES[2:] if key != 'source_fd_contract_joined'),
                'failed startup retained a component join')
    summary = {key: expanded[key] for key in ('status', 'startup_owner_joined', 'startup_coordinator_joined',
        'installed_selector_joined', 'production_startup', 'entry_count', 'all_children_reaped',
        'outer_mounts_unchanged', 'same_existing_namespace_through_capture', 'upstream_gc_lifetime_verified',
        'error') if key in expanded}
    # Older lifecycle sources only emitted plain lists. For a compressed
    # receipt, count entries using its own source revision's decoder.
    table = value.get('detail_table', [])
    if isinstance(table, dict):
        table = lifecycle._decoded_detail_table(value)
    summary.update(present=True, validated=completed, case_count=len(expanded.get('cases', {})),
                   detail_entries=len(table), cases={})
    for name, row in expanded.get('cases', {}).items():
        helper = contract['authority']['consumer_sha256'] if name == 'runtime-mismatch' else contract['mount_helper_sha256']
        if 'installed_helper_sha256' in row:
            require(row['installed_helper_sha256'] == helper, 'case helper digest differs: ' + name)
        if row.get('status') == 'completed':
            lifecycle.validate_selector(row)
            policy_binding(row['selector']['expected'], independent_policy)
            subject, preserved = ('b', 'a') if name == 'capture-failure' else ('a', 'b')
            require(row['collection_subject_generation'] == subject and row['preserved_generation'] == preserved and
                    row['independently_selected_digest'] == row['collection_subject_digest'] ==
                    row['build']['images'][subject]['digest'], 'case GC subject differs from its selected image: ' + name)
            expected = row['selector']['expected']
            require(expected['launcher_uid'] == contract['actor_uid'] and expected['launcher_gid'] == contract['actor_gid'] and
                    expected['helper_sha256'] == helper and expected['image_fsverity_sha256'] == row['independently_selected_digest'],
                    'case installer choice differs from the invocation: ' + name)
            fixture = row['fixture']
            require(Path(fixture['path']).parent == Path('/root') and
                    re.fullmatch('darling-image-control-[a-z0-9_]+', Path(fixture['path']).name) and
                    fixture['uid'] == fixture['gid'] == 0 and fixture['mode'] == 0o700 and
                    fixture['object_limit'] == lifecycle.native.OBJECT_LIMIT and
                    fixture['total_byte_limit'] == lifecycle.native.TOTAL_LIMIT and row['root_fixture_removed'] is True,
                    'case fixture protection, bounds or cleanup differs: ' + name)
        selected = {key: row[key] for key in ('status', 'startup_owner_joined', 'startup_coordinator_joined',
            'installed_selector_joined', 'installed_helper_sha256', 'independently_selected_digest',
            'collection_subject_generation', 'collection_subject_digest', 'preserved_generation',
            'selector', 'selector_publication_failure', 'installation_refusal', 'installation_refused', 'helper_started', 'capture_entered',
            'readiness_published', 'terminal', 'ready', 'observations', 'all_children_reaped',
            'root_fixture_removed', 'namespace_retired', 'outside_mountpoint_empty', 'namespace_pin_outlived_all_processes',
            'namespace_pin_closed', 'error', 'cleanup_error') if key in row}
        for phase in ('live_gc', 'namespace_only_gc', 'retired_gc'):
            if phase not in row:
                continue
            proof = row[phase]
            if row.get('status') == 'completed':
                require(proof['image_lock']['digest'] == row['collection_subject_digest'] and
                        all(item['digest'] == row['collection_subject_digest'] for item in proof['lock_observations']),
                        'GC lock observation differs from its subject: ' + name)
            selected[phase] = {key: proof[key] for key in ('image_lock', 'lock_observations', 'image_presence',
                'presence', 'selected_image_retained', 'selected_unique_retained', 'remaining_generation_preserved',
                'observer_outside_instance') if key in proof}
        summary['cases'][name] = selected
    return expanded, summary


def extract(args):
    require(not args.evidence.exists() or not any(args.evidence.iterdir()), 'extract requires a fresh evidence directory')
    require(not args.work.exists() or not any(args.work.iterdir()), 'extract requires a fresh work directory')
    common.safe_log_groups(args.raw_log.read_bytes())
    recovered = common.run_helper(common.EXTRACTOR, ('--raw-log', args.raw_log, '--work', args.work, '--evidence', args.evidence))
    shutil.copyfile(args.workflow, args.evidence / 'workflow.json')
    print(json.dumps({'stage': 'extracted', 'log_sha256': recovered['log_sha256'],
                      'statuses': recovered['statuses'], 'guest_outputs': recovered['transport_files_reconciled']}), flush=True)


def verify(args):
    require(all(type(value) is int and value > 0 for value in (args.expected_vm_tests,
            args.expected_startup_tests, args.expected_coordinator_checks)), 'explicit reviewed CI counts are required')
    read = lambda name: read_json(args.evidence / name)
    host, guest, native, contract = (read(name) for name in ('report.json', 'guest/guest-report.json', 'guest/native.json', 'guest-input.json'))
    workflow, extraction = read('workflow.json'), read_json(args.work / 'extraction.json')
    require((args.evidence / 'workflow.json').read_bytes() == args.workflow.read_bytes(), 'workflow metadata changed')
    raw_log = args.raw_log.read_bytes()
    require(len(raw_log) == extraction['full_job_log_bytes'] and sha(raw_log) == extraction['full_job_log_sha256'],
            'decoded log changed after extraction')
    transport(args, host, extraction)
    source, counts, api, lifecycle, authority = freeze(args, contract, read('sources-before.json'))
    job = common.workflow_checks(workflow, args, host, native)
    ci = common.ci_checks(raw_log, (args.expected_vm_tests, args.expected_startup_tests,
                                  args.expected_dependency_tests, args.expected_source_fd_tests))
    require(ci['coordinator']['assertions'] == args.expected_coordinator_checks, 'coordinator CI count differs')
    require(read('build-report.json') == contract['build'] == host['build'] == guest['build'], 'helper build binding differs')
    require(sha((args.evidence / 'probe-runtime.json').read_bytes()) == contract['probe_runtime_sha256'],
            'runtime manifest hash differs')
    helper_hash = contract['mount_helper_sha256']
    for report in (host, guest):
        for key in ('nonce', 'root_commit', 'source_digest', 'probe_sha256', 'probe_runtime_sha256',
                    'payload_sha256', 'authority', 'runtime_files', 'actor_uid', 'actor_gid'):
            require(report[key] == contract[key], 'outer report contract differs: ' + key)
        require(report['input_sha256'] == sha((args.evidence / 'guest-input.json').read_bytes()), 'invocation hash differs')
    require(all(report.get('mount_helper_sha256') == helper_hash for report in (host, guest, native)), 'helper digest differs')
    native_error = guest_error = None
    try:
        api.verify_native(native, contract)
    except ValueError as error:
        require(native['status'] == 'failed', 'completed native result failed its frozen validator')
        native_error = type(error).__name__ + ': ' + str(error)
    try:
        verified_guest, verified_native = api.verify_guest(args.work, contract, host['transport'], {})
        require(verified_guest == guest and verified_native == native, 'frozen guest validator returned different reports')
    except ValueError as error:
        guest_error = type(error).__name__ + ': ' + str(error)
        require(native_error is not None and guest_error == native_error, 'unaccounted guest validator refusal: ' + guest_error)
    for report in (host, guest):
        require(all(type(report.get(key)) is bool for key in OUTCOMES), 'outer report join is not boolean')
        if native_error is None:
            require(all(report[key] is native[key] for key in OUTCOMES), 'outer report joins differ')
        else:
            require(report['status'] == 'failed' and report.get('error') == native_error and
                    all(report[key] is False for key in OUTCOMES), 'native refusal was not preserved by outer reports')
    namespace = native.get('authority', {})
    startup, lifecycle_summary = startup_summary(namespace.get('startup'), lifecycle, contract,
                                                 native.get('selections', {}).get('a'))
    faults = load('selector_frozen_source_fd', source / MODULE / 'source-fd.py')
    fault_summary = common.source_fd_summary(namespace.get('source_fd_contract'), faults, helper_hash)
    layers = {'host': host, 'guest': guest, 'native': native, 'namespace': namespace}
    flags = common.qualification_checks(api, layers, startup, namespace.get('source_fd_contract'))
    actors = {}
    for name in ('actor', 'confinement_loss_actor', 'capture_drop_actor'):
        if name in namespace:
            actors[name] = namespace[name]
            if name == 'capture_drop_actor':
                authority.validate_transition_observations(actors[name]['observations'], 12)
            else:
                authority.validate_observations(actors[name]['observations'], [12, 12], withdrawal=name == 'confinement_loss_actor')
    completed = native['status'] == 'completed'
    actors, denials = common.actor_checks({'actors': actors}, startup, completed)
    cleanup = {label: {key: row.get(key) for key in fields} for label, row, fields in (
        ('host', host, common.HOST_CLEANUP), ('native', native, common.NATIVE_CLEANUP), ('namespace', namespace, common.NAMESPACE_CLEANUP))}
    stable = {'host': {key: host.get(key) for key in common.HOST_STABLE},
              'guest': {key: guest.get(key) for key in common.GUEST_STABLE}}
    if completed:
        require(guest_error is None and lifecycle_summary['validated'] and fault_summary['validated'] and
                all(row.get(key) is True for row in layers.values() for key in OUTCOMES), 'completed run lacks six joined components')
        require(all(item is True for row in (*cleanup.values(), *stable.values()) for item in row.values()) and
                extraction['unobserved_inventories'] == [], 'completed cleanup, input stability or inventory is incomplete')
        wrong = namespace.get('wrong_image_actor', {})
        require(wrong.get('returncode') == 71 and wrong.get('child_reaped') is True and
                wrong.get('wrong_image_digest') is True and wrong.get('stdout') == '' and
                wrong.get('production_startup') is False and wrong.get('runtime_admitted') is False,
                'original terminal wrong-image control is incomplete')
    api.dependency.validate_receipt(contract['build']['dependency_patch'], source / MODULE, contract['source_files'], MODULE)
    require({path.relative_to(args.evidence).as_posix() for path in args.evidence.rglob('*') if path.is_file()} -
            {'verification.json'} == set(ORIGINAL_FILES), 'original evidence membership differs')
    files = [{'path': name, 'bytes': (args.evidence / name).stat().st_size, 'sha256': sha((args.evidence / name).read_bytes())}
             for name in ORIGINAL_FILES]
    result = {'format': 1, 'kind': 'darling-composefs-installed-selection-recovery-verification',
        'recovery_verification': 'passed', 'runtime_outcome': native['status'], 'all_component_gates_passed': completed,
        'workflow_run': workflow['run_id'], 'workflow_attempt': workflow['run_attempt'], 'workflow_job': job['id'],
        'root_commit': args.root_commit, 'root_tree': workflow['head_tree'], 'server_commit': args.server_commit,
        'server_tree': workflow['server_tree'], 'root_server_gitlink_matches': True, 'source_hashes_match_commits': True,
        'source_input_counts': counts, 'frozen_validators_only': True, 'ci_contract_checks': ci,
        'native_validator_error': native_error, 'guest_validator_error': guest_error,
        'source_digest': contract['source_digest'], 'authority_source_digest': contract['authority']['source_digest'],
        'consumer_sha256': contract['authority']['consumer_sha256'], 'helper_build': contract['build']['mount_helper'],
        'mount_helper_sha256': helper_hash, 'dependency_patch': contract['build']['dependency_patch'],
        'helper_binary_proof_scope': 'Source-bound build and native readback receipts; binary bytes are not preserved here.',
        'statuses': {name: row.get('status') for name, row in layers.items()},
        'outcomes_by_layer': {name: {key: row.get(key) for key in OUTCOMES} for name, row in layers.items()},
        'cleanup': cleanup, 'stable_inputs': stable, 'source_fd_contract': fault_summary, 'startup': lifecycle_summary,
        'actors': actors, 'same_uid_sibling_denials': denials, 'wrong_image_actor': namespace.get('wrong_image_actor'),
        'qualification_flags': flags, 'sudo_qualification': 'NOT_QUALIFIED',
        'scope': {'production_selection_enabled': False, 'full_server_construction_qualified': False,
                  'actual_launchd_descendants_qualified': False, 'authenticated_guest_routing_qualified': False},
        **{key: extraction[key] for key in ('guest_transport_reconciliation', 'inventory_deduplication',
            'inventory_comparison', 'unobserved_inventories', 'full_job_log_bytes', 'full_job_log_sha256')},
        'recovery_tools_sha256': {path.name: sha(path.read_bytes()) for path in (
            Path(__file__), LEGACY / 'verify-composefs-coordinator.py', common.EXTRACTOR, common.FREEZER)},
        'preserved_files': files, 'full_job_log_preserved_in_evidence': False, 'binaries_preserved': False}
    raw = (json.dumps(result, indent=2, sort_keys=True) + '\n').encode()
    write_once(args.evidence / 'verification.json', raw)
    print(json.dumps({'stage': 'verified', 'verification_sha256': sha(raw), 'runtime_outcome': native['status'],
        'component_gates_passed': completed, 'source_input_counts': counts, 'helper_sha256': helper_hash,
        'startup_case_count': lifecycle_summary.get('case_count', 0), 'outcomes': result['outcomes_by_layer']['native']}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', choices=('all', 'extract', 'verify'), default='all')
    for name in ('raw-log', 'workflow', 'checkout', 'work', 'evidence'):
        parser.add_argument('--' + name, type=Path, required=True)
    for name in ('root-commit', 'server-commit'):
        parser.add_argument('--' + name, required=True)
    for name in ('vm-tests', 'startup-tests', 'coordinator-checks'):
        parser.add_argument('--expected-' + name, type=int)
    parser.add_argument('--expected-dependency-tests', type=int, default=11)
    parser.add_argument('--expected-source-fd-tests', type=int, default=19)
    args = parser.parse_args()
    require(sys.flags.isolated and sys.dont_write_bytecode, 'use python3 -I -B')
    require(all(re.fullmatch('[0-9a-f]{40}', value) for value in (args.root_commit, args.server_commit)), 'full commit IDs required')
    if args.stage in ('all', 'extract'):
        extract(args)
    if args.stage in ('all', 'verify'):
        verify(args)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        print(json.dumps({'recovery_verification': 'refused', 'error': type(error).__name__ + ': ' + str(error)}), file=sys.stderr)
        raise SystemExit(2)
