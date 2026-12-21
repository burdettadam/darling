#!/usr/bin/env python3
"""Read recovered receipts and validate using their exact frozen Git objects.

No native execution, repository mutation, current-tree validator import, or
network operation is performed. Generated receipts stay in the requested evidence
folder; exact source copies stay in the explicitly supplied frozen-source folder.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def git(repo, *arguments):
    return subprocess.check_output(['/usr/bin/git', '--no-lazy-fetch', '--no-optional-locks',
        '--no-replace-objects', '-C', str(repo), *arguments], timeout=20)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--checkout', type=Path, required=True)
    parser.add_argument('--root-commit', required=True)
    parser.add_argument('--server-commit', required=True)
    parser.add_argument('--frozen-source', type=Path, required=True)
    args = parser.parse_args()
    for value in (args.root_commit, args.server_commit):
        require(re.fullmatch('[0-9a-f]{40}', value), 'commit is not a full SHA')
    read = lambda name: json.loads((args.evidence / name).read_bytes())
    contract, inventory = read('guest-input.json'), read('sources-before.json')
    require(contract['root_commit'] == args.root_commit and
            contract['authority']['server_commit'] == args.server_commit,
            'receipt source tuple differs from requested exact source')
    server_path = 'src/external/darlingserver'
    gitlink = git(args.checkout, 'ls-tree', args.root_commit, '--', server_path).decode().split()
    require(gitlink == ['160000', 'commit', args.server_commit, server_path], 'root gitlink mismatch')
    expected_inventory = dict(contract['source_files'])
    expected_inventory['authority'] = {key: contract['authority'][key]
        for key in ('server_commit', 'source_digest', 'source_files')}
    require(inventory == expected_inventory, 'preserved inventory differs from VM input')
    frozen = args.frozen_source
    counts = {}
    for kind, mapping, repo, commit, prefix in (
        ('root', contract['source_files'], args.checkout, args.root_commit, ''),
        ('server', contract['authority']['source_files'], args.checkout / server_path,
         args.server_commit, server_path + '/')):
        counts[kind] = len(mapping)
        for name, digest in mapping.items():
            require(re.fullmatch('[A-Za-z0-9_./-]+', name) and not name.startswith('/') and
                    all(part not in ('', '.', '..') for part in name.split('/')),
                    'unsafe source path')
            require(not prefix or name.startswith(prefix), 'server source path differs')
            raw = git(repo, 'show', commit + ':' + name[len(prefix):])
            require(sha(raw) == digest, 'Git object hash mismatch: ' + name)
            target = frozen / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                require(target.read_bytes() == raw, 'frozen source already differs: ' + name)
            else:
                target.write_bytes(raw)
    api = load('frozen_startup_vm', frozen / 'tools/upstream-sudo/composefs-backing/vm-run.py')
    authority = api.authority_controller()
    lifecycle = load('frozen_startup_lifecycle', frozen / 'tools/upstream-sudo/composefs-backing/startup.py')
    api.validate_contract(contract)
    require(authority.source_files(frozen) == contract['authority']['source_files'],
            'frozen server compilation inventory differs')
    require(api.source_inventory(frozen, committed=False, authority=True) == contract['source_files'],
            'frozen root inventory differs')
    host, guest, native = read('report.json'), read('guest/guest-report.json'), read('guest/native.json')
    native_validator_error = None
    try:
        api.verify_native(native, contract)
    except ValueError as error:
        require(native.get('status') == 'failed', 'unexpected native receipt validator refusal')
        native_validator_error = type(error).__name__ + ': ' + str(error)
    require(read('build-report.json') == contract['build'] == host['build'] == guest['build'],
            'Rust build binding differs across layers')
    require(sha((args.evidence / 'probe-runtime.json').read_bytes()) == contract['probe_runtime_sha256'],
            'runtime loader manifest hash differs')
    for report in (host, guest):
        for key in ('root_commit', 'source_digest', 'probe_sha256', 'probe_runtime_sha256',
                    'payload_sha256', 'authority', 'runtime_files'):
            require(report[key] == contract[key], 'report contract binding differs: ' + key)
        require(all(report.get(key) is False for key in api.UNQUALIFIED), 'wider qualification changed')
        for key in api.AUTHORITY_OUTCOMES:
            require(type(report.get(key)) is bool, 'report component outcome is not a boolean: ' + key)
            if native_validator_error is None:
                require(report[key] is native[key], 'component outcome differs between report layers: ' + key)
        if native_validator_error is not None:
            require(report.get('status') == 'failed' and report.get('error') == native_validator_error and
                    all(report[key] is False for key in api.AUTHORITY_OUTCOMES),
                    'native validator refusal was not preserved by outer report')
    require(sha((args.evidence / 'guest/native.json').read_bytes()) == guest['native_stdout_sha256'] and
            sha((args.evidence / 'guest/native.stderr').read_bytes()) == guest['native_stderr_sha256'],
            'native stdout/stderr hash differs from guest report')
    namespace = native.get('authority', {})
    checks = {'contract_validated': True, 'native_receipt_validated': native_validator_error is None,
              'native_receipt_validator_error': native_validator_error,
              'source_membership_validated': True, 'cross_layer_bindings_validated': True,
              'cross_layer_outcomes_agree': all(report[key] is native[key]
                  for report in (host, guest) for key in api.AUTHORITY_OUTCOMES),
              'native_validator_refusal_preserved': native_validator_error is not None}
    actors = {}
    for name in ('actor', 'confinement_loss_actor', 'capture_drop_actor'):
        if name not in namespace:
            continue
        row = namespace[name]
        observations = row['observations']
        if name == 'capture_drop_actor':
            authority.validate_transition_observations(observations, 12)
        else:
            authority.validate_observations(observations, [12, 12], withdrawal=name == 'confinement_loss_actor')
        checks[name + '_validated'] = True
        actors[name] = row
    startup = namespace.get('startup')
    cases = {}
    if startup is not None:
        if startup.get('status') == 'completed':
            lifecycle.validate_result(startup)
            checks['startup_lifecycle_validated'] = True
        else:
            checks['startup_lifecycle_validated'] = False
        for name, row in startup.get('cases', {}).items():
            case = {key: row.get(key) for key in ('status', 'startup_owner_joined', 'all_children_reaped',
                'namespace_retired', 'outside_mountpoint_empty', 'namespace_pin_outlived_all_processes',
                'namespace_pin_closed', 'capture_entered', 'readiness_published',
                'helper_failure_no_attachment_observed', 'capture_released_after_source_fd_observation',
                'post_mutation_failure_terminal', 'abrupt_parent_death_observed', 'error') if key in row}
            case.update(terminal=row.get('terminal'), observations=row.get('observations'),
                        selected_images={key: value['digest'] for key, value in row.get('build', {}).get('images', {}).items()})
            if 'mount_trace' in row:
                case['mount_transport'] = {key: row['mount_trace'][key]
                    for key in ('source_fd_observed', 'proc_path_fallback_observed', 'sha256')}
            if 'owner' in row:
                case['owner'] = row['owner']
            for phase in ('live_gc', 'namespace_only_gc', 'retired_gc'):
                if phase in row:
                    proof = row[phase]
                    case[phase] = {key: proof[key] for key in ('image_lock', 'lock_observations',
                        'image_presence', 'presence', 'selected_image_retained', 'selected_unique_retained',
                        'remaining_generation_preserved', 'observer_outside_instance')}
            cases[name] = case
    if native['status'] == 'completed':
        require(checks.get('startup_lifecycle_validated') is True, 'completed native run lacks lifecycle validation')
        require(all(native[key] is True for key in api.AUTHORITY_OUTCOMES), 'completed native joins differ')
    result = {'format': 1, 'recovery_checks': checks,
        'root_commit': args.root_commit, 'server_commit': args.server_commit,
        'source_input_counts': counts, 'source_hashes_match_commits': True,
        'root_server_gitlink_matches': True, 'frozen_source_directory': str(frozen),
        'source_digest': contract['source_digest'],
        'authority_source_digest': contract['authority']['source_digest'],
        'consumer_sha256': contract['authority']['consumer_sha256'],
        'statuses': {'host': host['status'], 'guest': guest['status'], 'native': native['status']},
        'outcomes': {key: native[key] for key in api.AUTHORITY_OUTCOMES},
        'outcomes_by_layer': {label: {key: report.get(key) for key in api.AUTHORITY_OUTCOMES}
            for label, report in (('host', host), ('guest', guest), ('native', native), ('namespace', namespace))},
        'qualification_flags': {key: native[key] for key in api.UNQUALIFIED},
        'actors': actors, 'startup_cases': cases, 'wrong_image_actor': namespace.get('wrong_image_actor')}
    (args.evidence / 'frozen-validation.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'counts': counts, 'checks': checks, 'statuses': result['statuses'],
                      'outcomes': result['outcomes'], 'cases': list(cases)}))


if __name__ == '__main__':
    main()
