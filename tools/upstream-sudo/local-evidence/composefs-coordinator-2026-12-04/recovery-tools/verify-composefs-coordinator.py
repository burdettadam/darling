#!/usr/bin/env python3
"""Recover one decoded CI log and verify coordinator receipts against exact Git objects.

This offline driver does not fetch logs, mutate source repositories, execute native
mounts, or publish artifacts. The adjacent extractor owns exact log-byte recovery;
the adjacent source freezer reconstructs and validates the requested Git inputs.
The additional checks here join the dedicated helper, five component outcomes,
native source-FD faults, eleven lifecycle cases, and ordinary CI test summaries.

Use --stage extract for an early compact native summary, then --stage verify to
finish without repeating extraction. --stage all performs both once. Failed native
outcomes remain failed; successful recovery never promotes component qualification.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys


HERE = Path(__file__).resolve().parent
EXTRACTOR = HERE / 'recover-composefs-attempt3.py'
FREEZER = HERE / 'verify-startup-recovery.py'
MODULE = 'tools/upstream-sudo/composefs-backing'
SERVER = 'src/external/darlingserver'
OUTCOMES = ('authority_joined', 'capture_drop_joined', 'startup_owner_joined',
            'source_fd_contract_joined', 'startup_coordinator_joined')
STARTUP_CASES = ('normal', 'helper-failure', 'capture-failure', 'parent-kill', 'namespace-pin',
                 'unprotected-helper', 'unprotected-ancestry', 'runtime-mismatch',
                 'selection-mismatch', 'helper-timeout', 'helper-parent-kill')
HOST_STABLE = ('authority_source_stable', 'base_and_boot_artifacts_stable',
               'consumer_stable', 'mount_helper_stable', 'source_stable', 'tools_stable')
GUEST_STABLE = ('authority_source_stable', 'consumer_stable', 'mount_helper_stable',
                'kernel_artifacts_stable', 'runtime_stable', 'source_stable', 'tools_stable')
NATIVE_CLEANUP = ('root_fixture_removed', 'all_children_reaped', 'outer_mounts_unchanged',
                  'private_proc_verified', 'private_proc_removed')
NAMESPACE_CLEANUP = ('all_children_reaped', 'mounts_removed', 'namespace_reaped',
                     'private_proc_verified', 'private_proc_removed')
HOST_CLEANUP = ('host_mounts_unchanged', 'preparation_cleanup_observed', 'qemu_process_reaped')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_bytes())


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_helper(script, arguments):
    process = subprocess.run([sys.executable, '-I', '-B', str(script), *map(str, arguments)],
                             capture_output=True, text=True, timeout=120)
    require(process.returncode == 0,
            script.name + ' refused: ' + process.stderr[-6000:])
    # These maintained helpers print one bounded JSON summary, never raw logs.
    return json.loads(process.stdout)


def git(checkout, *arguments):
    return subprocess.check_output(['/usr/bin/git', '--no-lazy-fetch', '--no-optional-locks',
        '--no-replace-objects', '-C', str(checkout), *arguments], timeout=20).decode().strip()


def strip_timestamps(raw):
    require(len(raw) <= 128 * 1024**2, 'decoded job log exceeds recovery bound')
    return re.sub(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z ', '',
                  raw.decode('utf-8'), flags=re.MULTILINE)


def safe_log_groups(raw):
    # Treat log names as data before the older extractor writes their paths.
    names = re.findall(r'^(?:##\[group\]|::group::)composefs-authority-linux73/([^\r\n]+)',
                       strip_timestamps(raw), re.MULTILINE)
    require(names, 'decoded log has no evidence groups')
    for name in names:
        require(len(name) <= 256 and re.fullmatch('[A-Za-z0-9_./-]+', name) and
                not name.startswith('/') and
                all(part not in ('', '.', '..') for part in name.split('/')),
                'unsafe evidence group path in decoded log')


def ci_checks(raw, expected):
    log = strip_timestamps(raw)
    found = re.findall(r'^Ran (\d+) tests in ([0-9.]+)s\n\s*\n(OK[^\n]*)\n', log, re.MULTILINE)
    require(len(found) == 4, 'CI must report exactly four Python contract suites')
    names = ('vm', 'startup', 'dependency', 'source-fd')
    checks = {}
    for name, row, count in zip(names, found, expected):
        require(int(row[0]) == count, 'unexpected CI contract count: ' + name)
        allowed = ('OK', 'OK (skipped=1)') if name == 'source-fd' else ('OK',)
        require(row[2] in allowed, 'CI contract suite failed or skipped a required check: ' + name)
        checks[name] = {'tests': int(row[0]), 'elapsed_seconds': float(row[1]),
                        'result': row[2], 'skipped': int(row[2] != 'OK'),
                        'command': 'python3 -I -B ' + MODULE + '/test-' + name + '-contract.py'}
    skip_lines = [line for line in log.splitlines() if line.startswith('test_') and ' ... skipped ' in line]
    require(len(skip_lines) == checks['source-fd']['skipped'], 'CI prerequisite skip observations differ')
    if skip_lines:
        require(any(word in skip_lines[0] for word in ('strace', 'ptrace')),
                'only the optional local injection-tool prerequisite may skip')
        checks['source-fd']['skip_observations'] = skip_lines
        checks['source-fd']['native_cases_must_not_skip'] = True
    assertions = re.findall(r'^([1-9][0-9]*) coordinator checks passed\s*$', log, re.MULTILINE)
    require(len(assertions) == 1, 'CI must report one coordinator mechanics assertion summary')
    count = int(assertions[0])
    passes = re.findall(r'^PASS: [^\n]+$', log, re.MULTILINE)
    require(len(passes) == count, 'coordinator assertion summary differs from observed pass lines')
    checks['coordinator'] = {'assertions': count, 'passed': count, 'failed': 0,
        'command': 'timeout -s KILL 60 sh ' + SERVER + '/tests/run-startup-composefs-coordinator.sh',
        'scope': 'Ordinary fixed-exec/child mechanics with a test-only static executable and model capture refusal.'}
    return checks


def workflow_checks(value, args, host, native):
    require(value.get('format') == 1 and value.get('repository') == 'burdettadam/darling' and
            value.get('workflow') == 'Composefs authority on Linux 7.3' and
            value.get('head_branch') == 'test/sudo-composefs-authority-linux73',
            'workflow repository, branch or workflow name differs')
    require(value.get('head_sha') == args.root_commit and value.get('server_commit') == args.server_commit,
            'workflow source tuple differs')
    require(type(value.get('run_id')) is int and value['run_id'] > 0 and
            type(value.get('run_attempt')) is int and value['run_attempt'] > 0 and
            value['run_id'] == int(host['github_run_id']) and
            value['run_attempt'] == int(host['github_run_attempt']), 'workflow invocation differs')
    require(value.get('status') == 'completed' and value.get('conclusion') in ('success', 'failure') and
            isinstance(value.get('jobs'), list) and len(value['jobs']) == 1,
            'workflow must contain one completed native investigation job')
    job = value['jobs'][0]
    require(type(job.get('id')) is int and job['id'] > 0 and job.get('status') == 'completed' and
            job.get('conclusion') == value['conclusion'] and
            job.get('name') == 'linux73_composefs_authority', 'job identity or completion differs')
    if native['status'] == 'completed':
        require(value['conclusion'] == 'success' and
                all(step.get('status') == 'completed' and step.get('conclusion') == 'success'
                    for step in job.get('steps', [])), 'completed native result lacks successful workflow steps')
    for label, checkout, commit in (('root', args.checkout, args.root_commit),
                                    ('server', args.checkout / SERVER, args.server_commit)):
        require(git(checkout, 'rev-parse', commit + '^{tree}') ==
                value['head_tree' if label == 'root' else 'server_tree'], label + ' tree differs')
    return job


def source_fd_summary(value, validator, helper_hash):
    require(validator.CASES == {'EINVAL': 22, 'EOPNOTSUPP': 95, 'EIO': 5},
            'frozen native errno control membership differs')
    if value is None:
        return {'present': False, 'validated': False}
    result = {key: value[key] for key in ('status', 'source_fd_contract_joined', 'mount_helper_sha256',
        'helper_binary_checked_before_after', 'production_startup', 'installed_helper_qualified',
        'profile', 'digest', 'error') if key in value}
    result['present'] = True
    if 'mount_helper_sha256' in value:
        require(value['mount_helper_sha256'] == helper_hash, 'native refusal helper digest differs')
    require(set(value.get('cases', {})).issubset(validator.CASES), 'unexpected native source-FD case')
    result['cases'] = {}
    for name, row in value.get('cases', {}).items():
        if row.get('status') == 'completed':
            validator.validate_case(row, name, value['digest'])
            diagnostic, trace = row['trace_diagnostic'], row['trace']
            require(diagnostic['sha256'] == trace['sha256'] and diagnostic['bytes'] == trace['bytes'] and
                    'text' not in diagnostic, 'successful fault trace diagnostics were not compacted')
        result['cases'][name] = {key: row[key] for key in ('name', 'status', 'injected_errno', 'helper',
            'terminal', 'before_lock', 'after_lock', 'target_before', 'target_after', 'mounts_unchanged',
            'target_unchanged', 'target_empty', 'image_lock_released', 'error', 'cleanup_error') if key in row}
        if 'trace' in row:
            result['cases'][name]['trace'] = {key: row['trace'][key] for key in ('sha256', 'bytes',
                'injected_errno', 'injected_name', 'source_fd', 'filesystem_context_fd',
                'source_fd_rejection_observed', 'proc_path_fallback_observed',
                'mount_creation_or_attachment_observed', 'image_descriptor_closed',
                'filesystem_context_closed', 'inherited_directories_closed') if key in row['trace']}
    if value.get('status') == 'completed':
        validator.validate_result(value)
        require(len(value['cases']) == 3, 'strict helper must provide all three actual native errno controls')
        result['validated'] = True
    else:
        require(value.get('source_fd_contract_joined') is False, 'failed native refusals retain a component join')
        result['validated'] = False
    return result


def startup_summary(value, lifecycle, contract):
    if value is None:
        return {'present': False, 'validated': False}
    require(tuple(lifecycle.CASES) == STARTUP_CASES, 'frozen native lifecycle case contract differs')
    require(set(value.get('cases', {})).issubset(STARTUP_CASES), 'unexpected native lifecycle case')
    result = {key: value[key] for key in ('status', 'startup_owner_joined', 'startup_coordinator_joined',
        'production_startup', 'entry_count', 'same_existing_namespace_through_capture',
        'upstream_gc_lifetime_verified', 'all_children_reaped', 'outer_mounts_unchanged', 'error') if key in value}
    result.update(present=True, case_count=len(value.get('cases', {})), cases={})
    for name, row in value.get('cases', {}).items():
        expected_hash = contract['authority']['consumer_sha256'] if name == 'runtime-mismatch' else contract['mount_helper_sha256']
        if 'installed_helper_sha256' in row:
            require(row['installed_helper_sha256'] == expected_hash, 'installed case executable differs: ' + name)
        if row.get('status') == 'completed':
            require(row.get('installed_helper_sha256') == expected_hash, 'completed case lacks executable identity: ' + name)
            selected_digest = row.get('independently_selected_digest')
            subject, preserved = ('b', 'a') if name == 'capture-failure' else ('a', 'b')
            require(isinstance(selected_digest, str) and re.fullmatch('[0-9a-f]{64}', selected_digest) and
                    selected_digest == row.get('collection_subject_digest') and
                    selected_digest == row['build']['images'][subject]['digest'] and
                    row.get('collection_subject_generation') == subject and row.get('preserved_generation') == preserved,
                    'case GC subject is not its actual independently selected image: ' + name)
            fixture = row['fixture']
            require(Path(fixture['path']).parent == Path('/root') and
                    re.fullmatch('darling-image-control-[a-z0-9_]+', Path(fixture['path']).name) and
                    isinstance(fixture['identity'], list) and len(fixture['identity']) == 2 and
                    all(type(part) is int for part in fixture['identity']) and
                    fixture['uid'] == fixture['gid'] == 0 and fixture['mode'] == 0o700 and
                    fixture['object_limit'] == lifecycle.native.OBJECT_LIMIT and
                    fixture['total_byte_limit'] == lifecycle.native.TOTAL_LIMIT and
                    row['root_fixture_removed'] is True,
                    'case fixture protection, bound or retirement differs: ' + name)
        selected = {key: row[key] for key in ('status', 'startup_owner_joined', 'startup_coordinator_joined',
            'production_startup', 'installed_helper_sha256', 'independently_selected_digest',
            'collection_subject_digest', 'collection_subject_generation', 'preserved_generation',
            'all_children_reaped', 'root_fixture_removed', 'namespace_retired',
            'outside_mountpoint_empty', 'namespace_pin_outlived_all_processes', 'namespace_pin_closed',
            'capture_entered', 'readiness_published', 'helper_started', 'helper_failure_refused',
            'helper_failure_uses_real_binary', 'repository_metadata_restored', 'installation_refused',
            'installation_refusal', 'bounded_helper_timeout_observed', 'helper_parent_death_observed',
            'observer_repository_lock_retired', 'post_mutation_failure_terminal', 'mounted_image_policy_mismatch',
            'abrupt_parent_death_observed', 'terminal', 'observations', 'owner', 'fixture', 'instance', 'ready',
            'blocked_helper', 'failure', 'error', 'cleanup_error') if key in row}
        selected['selected_images'] = {label: image['digest'] for label, image in row.get('build', {}).get('images', {}).items()}
        for phase in ('live_gc', 'namespace_only_gc', 'retired_gc'):
            if phase in row:
                if row.get('status') == 'completed':
                    proof = row[phase]
                    require(proof['image_lock'].get('digest') == row['collection_subject_digest'] and
                            all(observation.get('digest') == row['collection_subject_digest']
                                for observation in proof['lock_observations']),
                            'GC image-lock observations differ from their collection subject: ' + name)
                selected[phase] = {key: row[phase][key] for key in ('image_lock', 'lock_observations',
                    'image_presence', 'presence', 'selected_image_retained', 'selected_unique_retained',
                    'remaining_generation_preserved', 'observer_outside_instance') if key in row[phase]}
        result['cases'][name] = selected
    if value.get('status') == 'completed':
        lifecycle.validate_result(value)
        require(len(value['cases']) == 11, 'completed lifecycle must include eleven native cases')
        result['validated'] = True
    else:
        require(value.get('startup_owner_joined') is False and value.get('startup_coordinator_joined') is False,
                'failed lifecycle retains a component join')
        result['validated'] = False
    return result


def qualification_checks(api, layers, startup, source_fd):
    rows = [(name, row) for name, row in layers.items() if name != 'namespace' or row]
    if startup is not None:
        rows += [('startup', startup), *[('startup/' + name, row) for name, row in startup.get('cases', {}).items()]]
    if source_fd is not None:
        rows.append(('source_fd', source_fd))
    for name, row in rows:
        require(all(row.get(key) is False for key in api.UNQUALIFIED), 'wider qualification changed: ' + name)
    return {key: False for key in api.UNQUALIFIED}


def sibling_denials(sibling):
    require(sibling.get('reaped') is True, 'same-UID sibling was not reaped')
    denials = sibling['observations']['denials']
    require(set(denials) == {'direct_tree', 'direct_payload', 'broker_root_fd', 'broker_proc_root'} and
            all(type(number) is int and number == 13 for number in denials.values()),
            'same-UID sibling denial evidence differs')
    return denials


def actor_checks(frozen, startup, completed):
    actors, original_count, startup_count = {}, 0, 0
    for name, actor in frozen['actors'].items():
        require(actor.get('reaped') is True and actor['initial']['dumpable'] == 0 and
                actor['sibling'].get('no_data_descriptor_before_release') is True,
                'original actor retirement or descriptor confinement differs')
        denials = [sibling_denials(sibling) for sibling in actor['sibling']['siblings']]
        original_count += sum(map(len, denials))
        actors[name] = {'observations': actor['observations'],
            'independent_credentials': actor['independent_credentials'],
            'dumpable': actor['initial']['dumpable'], 'retained_descriptors': actor['initial']['retained_descriptors'],
            'same_uid_siblings': len(denials), 'sibling_denials': denials,
            'no_data_descriptor_before_release': True, 'all_actor_and_sibling_processes_reaped': True}
    if startup:
        for row in startup.get('cases', {}).values():
            if 'owner' in row:
                startup_count += len(sibling_denials(row['owner']['same_uid_sibling']))
    if completed:
        require(set(actors) == {'actor', 'confinement_loss_actor', 'capture_drop_actor'} and
                original_count == 20 and startup_count == 12,
                'completed native run omitted original or lifecycle sibling controls')
    return actors, {'original_authority_and_capture_drop': original_count,
                    'startup': startup_count, 'total': original_count + startup_count}


def extract(args):
    require(not args.evidence.exists() or not any(args.evidence.iterdir()), 'extract requires a fresh evidence directory')
    require(not args.work.exists() or not any(args.work.iterdir()), 'extract requires a fresh recovery work directory')
    safe_log_groups(args.raw_log.read_bytes())
    summary = run_helper(EXTRACTOR, ('--raw-log', args.raw_log, '--work', args.work, '--evidence', args.evidence))
    shutil.copyfile(args.workflow, args.evidence / 'workflow.json')
    native = read_json(args.evidence / 'guest/native.json')
    print(json.dumps({'stage': 'extracted', 'full_job_log_sha256': summary['log_sha256'],
        'statuses': summary['statuses'], 'guest_outputs': summary['transport_files_reconciled'],
        'outcomes': {key: native.get(key) for key in OUTCOMES},
        'startup_cases': {key: row.get('status') for key, row in native.get('authority', {}).get('startup', {}).get('cases', {}).items()}}), flush=True)


def verify(args):
    require(args.expected_vm_tests is not None and args.expected_startup_tests is not None and
            args.expected_coordinator_checks is not None,
            'verification requires explicit final VM, startup and coordinator test counts')
    read = lambda name: read_json(args.evidence / name)
    host, guest, native = read('report.json'), read('guest/guest-report.json'), read('guest/native.json')
    contract, workflow = read('guest-input.json'), read('workflow.json')
    require((args.evidence / 'workflow.json').read_bytes() == args.workflow.read_bytes(), 'workflow metadata changed')
    extraction = read_json(args.work / 'extraction.json')
    raw_log = args.raw_log.read_bytes()
    require(len(raw_log) == extraction['full_job_log_bytes'] and sha(raw_log) == extraction['full_job_log_sha256'],
            'decoded job log changed after extraction')
    run_helper(FREEZER, ('--evidence', args.evidence, '--checkout', args.checkout,
        '--root-commit', args.root_commit, '--server-commit', args.server_commit,
        '--frozen-source', args.work / 'frozen-source'))
    frozen = read('frozen-validation.json')
    source = Path(frozen['frozen_source_directory'])
    api = load('coordinator_frozen_vm', source / MODULE / 'vm-run.py')
    lifecycle = load('coordinator_frozen_lifecycle', source / MODULE / 'startup.py')
    faults = load('coordinator_frozen_source_fd', source / MODULE / 'source-fd.py')
    require(tuple(api.AUTHORITY_OUTCOMES) == OUTCOMES, 'frozen component outcome contract differs')
    api.validate_contract(contract)
    job = workflow_checks(workflow, args, host, native)
    ci = ci_checks(raw_log, (args.expected_vm_tests, args.expected_startup_tests,
                              args.expected_dependency_tests, args.expected_source_fd_tests))
    require(ci['coordinator']['assertions'] == args.expected_coordinator_checks,
            'coordinator CI assertion count differs from the final reviewed count')
    require(read('build-report.json') == contract['build'] == host['build'] == guest['build'], 'build binding differs')
    helper_hash = contract['mount_helper_sha256']
    require(all(report.get('mount_helper_sha256') == helper_hash for report in (host, guest, native)),
            'dedicated helper identity differs across report layers')
    namespace = native.get('authority', {})
    startup, source_fd = namespace.get('startup'), namespace.get('source_fd_contract')
    fault_summary = source_fd_summary(source_fd, faults, helper_hash)
    lifecycle_summary = startup_summary(startup, lifecycle, contract)
    layers = {'host': host, 'guest': guest, 'native': native, 'namespace': namespace}
    flags = qualification_checks(api, layers, startup, source_fd)
    full_guest_error = None
    try:
        verified_guest, verified_native = api.verify_guest(args.work, contract, host['transport'], {})
        require(verified_guest == guest and verified_native == native, 'frozen guest validator changed source reports')
    except ValueError as error:
        full_guest_error = type(error).__name__ + ': ' + str(error)
        require(native['status'] == 'failed' and
                full_guest_error == frozen['recovery_checks']['native_receipt_validator_error'],
                'full guest validator refused for an unaccounted reason: ' + full_guest_error)
    require(host['input_sha256'] == guest['input_sha256'] == sha((args.evidence / 'guest-input.json').read_bytes()),
            'invocation input hash differs')
    cleanup = {label: {key: report.get(key) for key in names} for label, report, names in (
        ('host', host, HOST_CLEANUP), ('native', native, NATIVE_CLEANUP), ('namespace', namespace, NAMESPACE_CLEANUP))}
    stable = {'host': {key: host.get(key) for key in HOST_STABLE},
              'guest': {key: guest.get(key) for key in GUEST_STABLE}}
    completed = native['status'] == 'completed'
    if completed:
        require(full_guest_error is None and fault_summary['validated'] and lifecycle_summary['validated'],
                'completed native run lacks complete helper/fault/lifecycle validation')
        require(all(report.get(key) is True for report in layers.values() for key in OUTCOMES),
                'completed native run lacks all five joins across every layer')
        require(all(item is True for row in cleanup.values() for item in row.values()) and
                all(item is True for row in stable.values() for item in row.values()),
                'completed native run lacks cleanup or input stability')
        require(extraction['unobserved_inventories'] == [], 'completed run omitted a final inventory')
    actors, denials = actor_checks(frozen, startup, completed)
    patch_contract = read_json(source / MODULE / 'patches/composefs-source-fd.json')
    patch_receipt = contract['build']['dependency_patch']
    api.dependency.validate_receipt(patch_receipt, source / MODULE, contract['source_files'], MODULE)
    files = []
    for path in sorted(args.evidence.rglob('*')):
        if path.is_file() and path.name not in ('verification.json', 'frozen-validation.json'):
            relative, raw = path.relative_to(args.evidence).as_posix(), path.read_bytes()
            files.append({'path': relative, 'bytes': len(raw), 'sha256': sha(raw)})
    require(len(files) == 11, 'compact original evidence membership differs')
    result = {
        'format': 1, 'kind': 'darling-composefs-coordinator-recovery-verification',
        'recovery_verification': 'passed', 'runtime_outcome': native['status'],
        'all_component_gates_passed': completed,
        'workflow_run': workflow['run_id'], 'workflow_attempt': workflow['run_attempt'], 'workflow_job': job['id'],
        'root_commit': args.root_commit, 'root_tree': workflow['head_tree'],
        'server_commit': args.server_commit, 'server_tree': workflow['server_tree'],
        'root_server_gitlink_matches': frozen['root_server_gitlink_matches'],
        'source_hashes_match_commits': frozen['source_hashes_match_commits'], 'source_input_counts': frozen['source_input_counts'],
        **{key: contract[key] for key in ('source_digest', 'probe_sha256', 'probe_runtime_sha256',
                                          'payload_sha256', 'mount_helper_sha256')},
        'authority_source_digest': contract['authority']['source_digest'],
        'consumer_sha256': contract['authority']['consumer_sha256'],
        'statuses': frozen['statuses'], 'outcomes_by_layer': {name: {key: row.get(key) for key in OUTCOMES}
                                                            for name, row in layers.items()},
        'frozen_validator_checks': {**frozen['recovery_checks'], 'full_guest_receipt_validated': full_guest_error is None,
                                   'full_guest_validator_error': full_guest_error},
        'ci_contract_checks': ci, 'stable_inputs': stable, 'cleanup': cleanup,
        'guest_stdout_and_stderr_match_report': True,
        **{key: extraction[key] for key in ('guest_transport_reconciliation', 'inventory_deduplication',
                                           'inventory_comparison', 'unobserved_inventories',
                                           'full_job_log_bytes', 'full_job_log_sha256')},
        'helper_build': contract['build']['mount_helper'],
        'helper_binary_proof_scope': 'Hash-bound build and protected staging/VM readback receipts; binaries are not copied into recovered evidence.',
        'dependency_patch': {**patch_receipt, 'upstream_revision': patch_contract['upstream_revision'],
                            'changed_paths': patch_contract['changed_paths'],
                            'resolved_composefs': contract['build']['resolved_composefs']},
        'source_fd_contract': fault_summary, 'startup': lifecycle_summary,
        'actors': actors, 'same_uid_sibling_denials': denials,
        'wrong_image_actor': namespace.get('wrong_image_actor'),
        'qualification_flags': flags,
        'scope': {'sudo_qualification': 'NOT_QUALIFIED', 'production_selection_enabled': False,
                  'installed_production_helper_qualified': False, 'authenticated_guest_routing_qualified': False,
                  'cold_or_first_access_qualified': False, 'full_server_construction_qualified': False,
                  'actual_launchd_descendants_qualified': False,
                  'native_refusals_use_test_only_syscall_injection': True,
                  'default_compatibility_native_path_qualified': False},
        'recovery_tools_sha256': {path.name: sha(path.read_bytes()) for path in (EXTRACTOR, FREEZER, Path(__file__))},
        'full_job_log_preserved_in_evidence': False, 'binaries_preserved': False, 'preserved_files': files,
    }
    raw = (json.dumps(result, indent=2, sort_keys=True) + '\n').encode()
    output = args.evidence / 'verification.json'
    if output.exists():
        require(output.read_bytes() == raw, 'generated verification already differs; preserve it before revising')
    else:
        output.write_bytes(raw)
    # The final compact verification subsumes this generated intermediate.
    (args.evidence / 'frozen-validation.json').unlink()
    print(json.dumps({'stage': 'verified', 'verification_sha256': sha(raw),
        'runtime_outcome': native['status'], 'component_gates_passed': completed,
        'source_input_counts': frozen['source_input_counts'], 'helper_sha256': helper_hash,
        'native_errno_cases': {name: row.get('helper', {}).get('errno') for name, row in fault_summary.get('cases', {}).items()},
        'startup_case_count': lifecycle_summary.get('case_count', 0), 'preserved_files': len(files) + 1,
        'outcomes': {key: native.get(key) for key in OUTCOMES}}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', choices=('all', 'extract', 'verify'), default='all')
    for name in ('raw-log', 'workflow', 'checkout', 'work', 'evidence'):
        parser.add_argument('--' + name, type=Path, required=True)
    for name in ('root-commit', 'server-commit'):
        parser.add_argument('--' + name, required=True)
    parser.add_argument('--expected-vm-tests', type=int)
    parser.add_argument('--expected-startup-tests', type=int)
    parser.add_argument('--expected-dependency-tests', type=int, default=11)
    parser.add_argument('--expected-source-fd-tests', type=int, default=19)
    parser.add_argument('--expected-coordinator-checks', type=int)
    args = parser.parse_args()
    require(sys.flags.isolated and sys.dont_write_bytecode, 'use isolated Python without bytecode writes')
    require(all(re.fullmatch('[0-9a-f]{40}', value) for value in (args.root_commit, args.server_commit)),
            'source commits must be full lowercase Git object IDs')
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
