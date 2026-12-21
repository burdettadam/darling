#!/usr/bin/env python3
"""Stopped-prefix transactions and input receipts for normal-path qualification.

The CLI is restricted to the same disposable public runner as the system
transaction. It never starts a guest. Account/password contents and individual
credential hashes are never included in its public receipts.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import posixpath
import re
import shutil
import stat
import sys

sys.dont_write_bytecode = True
RECIPE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RECIPE))
import acceptance
import delivery


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


engine = load_module('normal_delivery_transaction', RECIPE / 'delivery-transaction.py')
accounts = load_module('normal_delivery_accounts', RECIPE / 'pam-contracts/install-account.py')
pam_inputs = load_module('normal_delivery_pam_inputs', RECIPE / 'pam-contracts/inputs.py')

SYSTEM_IMAGES = ('/usr/bin/sudo', '/usr/sbin/visudo', '/usr/libexec/sudo/sudoers.so')
HELPER_IMAGES = ('/opt/darling-sudo-policy/command', '/opt/darling-sudo-policy/denied-command',
    '/opt/darling-command-contracts/command-contract', '/opt/darling-command-contracts/command-probe',
    '/opt/darling-pam-contracts/pam-contract', '/opt/darling-sudo-auth/sudo-auth-contract',
    '/opt/darling-sudo-auth/session-probe')
POLICY_NAMES = ('sudoers', 'valid.sudoers', 'invalid.sudoers', 'wrong-owner.sudoers', 'wrong-mode.sudoers')
RUNTIME = Path('/usr/libexec/darling')
LAUNCHER = Path('/usr/bin/darling')


def journal_plan(journal, source, run_id, root, kind=None):
    if journal.resolve() != journal:
        raise ValueError('Transaction journal aliases are not permitted')
    info = journal.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or stat.S_IMODE(info.st_mode) != 0o700:
        raise ValueError('A transaction journal must remain private and native-root owned')
    plan = accounts.json_file(journal / 'plan.json', private=True, owner=0)
    receipt = accounts.json_file(journal / 'plan.sha256.json', private=True, owner=0)
    if delivery.digest(journal / 'plan.json') != receipt.get('sha256'):
        raise ValueError('Transaction plan differs from its receipt')
    if (plan.get('source') != source or plan.get('run_id') != run_id or
            plan.get('runtime_root') != str(root) or (kind and plan.get('kind') != kind)):
        raise ValueError('Transaction belongs to another source, run or destination')
    state = accounts.json_file(journal / 'state.json', private=True, owner=0)
    return plan, state, receipt['sha256']


def check_file_state(plan, state, root, expected_state):
    """Return actual public object receipts only after checking every object."""
    if state.get('status') != expected_state:
        raise ValueError('Transaction has not reached ' + expected_state)
    files = engine.existing_directory_receipts(plan, root)
    for item in plan['directories']:
        if item['guest'] not in delivery.SYSTEM_DIRECTORIES:
            continue
        path = engine.destination(root, item['guest'], follow_final=True)
        if str(path.relative_to(root)) != item['native']:
            raise ValueError('System directory destination moved: ' + item['guest'])
        retained = expected_state == 'restored' and item['native'] in state.get('retained_state_directories', [])
        if expected_state != 'installed' and not retained:
            if os.path.lexists(path):
                raise ValueError('Unexpected system directory: ' + item['guest'])
            continue
        recorded = state.get('directory_receipts', {}).get(item['native'])
        if (not recorded or not os.path.lexists(path) or
                engine.stable_directory(engine.object_receipt(path)) != engine.stable_directory(recorded)):
            raise ValueError('Installed system directory changed: ' + item['guest'])
        # Retained guest state is checked above but was never an original object.
        if not retained:
            files[item['guest']] = engine.stable_directory(recorded)
    for item in plan['files'] + plan['preserved']:
        path = engine.destination(root, item['guest'])
        if str(path.relative_to(root)) != item['native']:
            raise ValueError('Transaction destination has moved')
        actual = engine.object_receipt(path) if os.path.lexists(path) else None
        if expected_state == 'installed' and item in plan['files']:
            comparable = None if actual is None else {key: value for key, value in actual.items()
                if key not in ('device', 'inode', 'links')}
            if comparable != item['installed']:
                raise ValueError('Installed transaction payload changed: ' + item['guest'])
        elif actual != item['before']:
            raise ValueError('Original transaction object changed: ' + item['guest'])
        files[item['guest']] = actual
    return files


def system_state(work, source, run_id, expected_state):
    journal = work / 'delivery-runtime/system-transaction'
    plan, state, checksum = journal_plan(journal, source, run_id, RUNTIME)
    files = check_file_state(plan, state, RUNTIME, expected_state)
    if plan.get('stage') != str(work / 'sudo-system-stage') or plan.get('build') != str(work / 'sudo-system-build'):
        raise ValueError('System transaction does not use the canonical build and stage')
    return {'format': 1, 'kind': 'normal-path-system-state', 'source': source, 'run_id': run_id,
        'state': expected_state, 'plan_sha256': checksum,
        'inventory_sha256': plan['inventory_sha256'], 'files': files,
        'no_effects': state.get('no_effects', False),
        'retained_state_directories': state.get('retained_state_directories', [])}


def restore_system(work, source, run_id):
    journal = work / 'delivery-runtime/system-transaction'
    if not os.path.lexists(journal / 'state.json'):
        return {'format': 1, 'status': 'not-applied', 'no_effects': True}
    plan, state, checksum = journal_plan(journal, source, run_id, RUNTIME)
    if state['status'] != 'restored':
        state = engine.restore_plan(plan, journal)
    check_file_state(plan, state, RUNTIME, 'restored')
    return {'format': 1, 'status': state['status'], 'plan_sha256': checksum,
        'no_effects': state.get('no_effects', False)}


def prefix_path(work, prefix):
    allowed = {work / 'delivery-runtime/prefixes' / name / 'prefix' for name in ('fresh', 'existing')}
    if prefix not in allowed or prefix.resolve() != prefix or not prefix.is_dir():
        raise ValueError('Expected one of this phase\'s initialized disposable prefixes')


def seed_existing(work, prefix, source, run_id):
    if prefix != work / 'delivery-runtime/prefixes/existing/prefix':
        raise ValueError('Only the pre-upgrade prefix may receive the retained configuration fixture')
    path = accounts.plain_path(prefix, 'private/etc/sudoers', absent=True)
    content = ('# Retained normal-path upgrade configuration.\n# ' + source + ' ' + run_id + '\n').encode()
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o440)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(content)
        os.fchown(stream.fileno(), 0, 0)
        os.fchmod(stream.fileno(), 0o440)
    return configuration(prefix, source, run_id)


def configuration(prefix, source, run_id):
    path = accounts.plain_path(prefix, 'private/etc/sudoers')
    return {'format': 1, 'kind': 'normal-path-existing-configuration', 'source': source,
        'run_id': run_id, 'prefix': str(prefix), 'file': engine.object_receipt(path)}


def stage_policy(fixture, stage, profile, uid, gid):
    """Copy the generated public policy into a private, explicitly owned plan."""
    manifest = accounts.json_file(fixture / 'manifest.json')
    owners = {}
    if profile == 'base':
        if (manifest.get('schema') != 1 or manifest.get('profile') != 'policy-only-no-authentication' or
                manifest.get('ordinary_uid') != uid or manifest.get('ordinary_gid') != gid or
                manifest.get('guest_dir') != '/opt/darling-sudo-policy'):
            raise ValueError('Unexpected normal-path policy fixture')
        wanted = [{'name': name, 'uid': uid if name == 'wrong-owner.sudoers' else 0,
                   'gid': gid if name == 'wrong-owner.sudoers' else 0,
                   'mode': '0666' if name == 'wrong-mode.sudoers' else '0440'} for name in POLICY_NAMES]
        if manifest.get('files') != wanted:
            raise ValueError('Policy fixture owner/mode inventory changed')
        for item in wanted:
            name = item['name']
            relative = 'private/etc/sudoers' if name == 'sudoers' else 'opt/darling-sudo-policy/' + name
            target = stage / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            source = accounts.plain_path(fixture, name)
            if not stat.S_ISREG(source.lstat().st_mode):
                raise ValueError('Expected a regular policy fixture')
            shutil.copyfile(source, target)
            target.chmod(int(item['mode'], 8))
            owners[relative] = (item['uid'], item['gid'])
    elif profile == 'authentication':
        policy = manifest.get('policy', {})
        if (manifest.get('format') != 1 or manifest.get('profile') != 'password-authentication-required' or
                manifest.get('installed') is not False or manifest.get('authentication_qualified') is not False or
                manifest.get('pam_service') != 'sudo' or
                manifest.get('command') != '/opt/darling-sudo-auth/session-probe' or
                policy != {'path': 'sudoers', 'sha256': delivery.digest(fixture / 'sudoers'),
                           'guest_uid': 0, 'guest_gid': 0, 'mode': '0440'}):
            raise ValueError('Expected the production-service authenticated policy fixture')
        target = stage / 'private/etc/sudoers'
        target.parent.mkdir(parents=True)
        source = accounts.plain_path(fixture, 'sudoers')
        if not stat.S_ISREG(source.lstat().st_mode):
            raise ValueError('Expected a regular authenticated policy')
        shutil.copyfile(source, target)
        target.chmod(0o440)
        owners['private/etc/sudoers'] = (0, 0)
    else:
        raise ValueError('Unknown policy profile')
    for path in stage.rglob('*'):
        if path.is_dir():
            path.chmod(0o755)
    return owners


def apply_policy(work, prefix, fixture, journal, profile, source, run_id):
    if os.path.lexists(journal):
        raise ValueError('A policy transaction cannot be reused')
    accounts.owned_paths(work, prefix, journal, fixture)
    engine.verify_live_sources(work, source)
    native_owner = accounts.native_prefix_owner(prefix)
    journal.mkdir(mode=0o700)
    stage = journal / 'stage'
    stage.mkdir(mode=0o700)
    owners = stage_policy(fixture, stage, profile, *native_owner)
    for name in delivery.inventory(stage):
        accounts.plain_path(prefix, name)
    plan = engine.make_plan(stage, prefix, owner=native_owner,
        required_files=tuple(owners), preserve_configuration=False, entry_owners=owners)
    plan.update(kind='normal-path-fixture-policy', source=source, run_id=run_id,
        prefix_identity=accounts.directory_identity(prefix), profile=profile,
        fixture_manifest_sha256=delivery.digest(fixture / 'manifest.json'))
    engine.save(journal / 'plan.json', plan)
    engine.save(journal / 'plan.sha256.json', {'sha256': delivery.digest(journal / 'plan.json')})
    engine.save(journal / 'state.json', {'format': 1, 'status': 'prepared'})
    state = engine.apply_plan(plan, journal)
    return {'format': 1, 'status': state['status'], 'profile': profile,
        'plan_sha256': delivery.digest(journal / 'plan.json'), 'guest_ownership_qualified': False}


def restore_policy(prefix, journal, source, run_id):
    if not os.path.lexists(journal / 'state.json'):
        return {'format': 1, 'status': 'not-applied', 'no_effects': True}
    plan, state, checksum = journal_plan(journal, source, run_id, prefix, 'normal-path-fixture-policy')
    if plan.get('prefix_identity') != accounts.directory_identity(prefix):
        raise ValueError('Policy prefix object changed')
    if state['status'] != 'restored':
        state = engine.restore_plan(plan, journal)
    check_file_state(plan, state, prefix, 'restored')
    return {'format': 1, 'status': state['status'], 'plan_sha256': checksum,
        'no_effects': state.get('no_effects', False)}


def account_state(prefix, stage, journal, source, run_id):
    plan = accounts.load_transaction(journal, prefix, source, run_id)
    state = accounts.json_file(journal / 'state.json', private=True, owner=0)
    manifest, checksum = pam_inputs.json_input(stage / 'manifest.json', private=True)
    if checksum != plan.get('account_manifest_sha256') or manifest.get('include_sudo_service') is not False:
        raise ValueError('Normal-path accounts must preserve the production PAM service')
    # Check private contents/metadata in memory. Only the aggregate manifest
    # digest is returned; individual password and master.passwd hashes stay private.
    check_file_state(plan, state, prefix, 'installed')
    if delivery.inventory(stage / 'stage') != plan['stage_inventory']:
        raise ValueError('The prepared account stage changed')
    for item in plan['directories']:
        path = accounts.plain_path(prefix, item['native'])
        actual = engine.object_receipt(path)
        if (actual['kind'] != 'directory' or actual['mode'] != item['mode'] or
                [actual['uid'], actual['gid']] != item['native_owner']):
            raise ValueError('Installed fixture home metadata changed')
    return checksum


def restore_account(prefix, source, run_id):
    journal = prefix.parent / 'account-transaction'
    if not os.path.lexists(journal / 'state.json'):
        return {'format': 1, 'status': 'not-applied', 'no_effects': True}
    plan = accounts.load_transaction(journal, prefix, source, run_id)
    state = accounts.json_file(journal / 'state.json', private=True, owner=0)
    if state['status'] != 'restored':
        state = accounts.restore_transaction(plan, journal)
    check_file_state(plan, state, prefix, 'restored')
    return accounts.public_summary(plan, state)


def snapshot(work, prefix, policy_journal, source, run_id):
    report = engine.prerequisite_report(work, source, run_id)
    inspection, inventory_digest = engine.verified_system_inventory(
        work, work / 'sudo-system-stage', RUNTIME, work / 'sudo-system-build', report)
    system = system_state(work, source, run_id, 'installed')
    if system['inventory_sha256'] != inventory_digest:
        raise ValueError('Installed system transaction has a different sealed inventory')
    account_digest = account_state(prefix, prefix.parent / 'account-stage',
        prefix.parent / 'account-transaction', source, run_id)
    policy_plan, policy_state, policy_plan_digest = journal_plan(
        policy_journal, source, run_id, prefix, 'normal-path-fixture-policy')
    check_file_state(policy_plan, policy_state, prefix, 'installed')
    roots = [('prefix', prefix), ('runtime', RUNTIME)]
    config_path, sudo_configuration = pam_inputs.public_file(roots, '/etc/sudo.conf')
    if delivery.entry(config_path) != inspection['files'].get('etc/sudo.conf'):
        raise ValueError('Guest-visible sudo.conf must match the exact reviewed staged default plugin configuration')
    signed = json.loads((work / 'sudo-system-build/signing-manifest.json').read_text())
    signed_images = {'/' + item['path']: item['sha256'] for item in signed['images']}
    if not set(SYSTEM_IMAGES).issubset(signed_images):
        raise ValueError('The system image set omits sudo, visudo or the sudoers plugin')
    direct = json.loads((work / 'direct-contracts/results/pam-inputs-before.json').read_text())
    services = inspection.get('pam_services', {})
    selected = inspection.get('production_pam', {}).get('configured_services')
    if (not isinstance(selected, list) or 'sudo' not in selected or
            set(services) != {'/etc/pam.d/' + name for name in selected}):
        raise ValueError('The sealed production PAM service selection is incomplete')
    expected = {name: item['sha256'] for name, item in inspection['dependencies'].items()}
    expected.update(signed_images)
    for name in HELPER_IMAGES:
        if name not in direct.get('entry_images', []) or name not in direct.get('modules', {}):
            raise ValueError('The direct phase did not qualify a required fixture image')
        expected[name] = direct['modules'][name]['sha256']
    result_services = {}
    pending = [*signed_images, *HELPER_IMAGES, '/usr/lib/libpam.2.dylib']
    for name, wanted in services.items():
        path, actual = pam_inputs.public_file(roots, name)
        if actual['sha256'] != wanted['sha256'] or delivery.entry(path)['mode'] & 0o022:
            raise ValueError('The guest-visible production PAM service changed: ' + name)
        result_services[name] = actual
        pending.extend(pam_inputs.service_modules(roots, name))
    modules = {}
    while pending:
        name = pending.pop(0)
        if name in modules:
            continue
        if len(modules) >= 4096:
            raise ValueError('Normal-path dependency closure exceeds the input bound')
        path, record = pam_inputs.public_file(roots, name)
        wanted = expected.get(name)
        if wanted is None:
            wanted = direct.get('modules', {}).get(name, {}).get('sha256')
        if wanted is None or record['sha256'] != wanted:
            raise ValueError('A guest-visible image lacks matching earlier evidence: ' + name)
        record['loads'] = delivery.linked_images(path)
        modules[name] = record
        for dependency in record['loads']:
            if dependency.startswith('@loader_path/'):
                dependency = posixpath.normpath(posixpath.dirname(record['path']) + '/' + dependency[13:])
            elif dependency.startswith('@'):
                raise ValueError('Unresolved normal-path dependency: ' + dependency)
            pending.append(dependency)
    active, policy = pam_inputs.public_file(roots, '/etc/sudoers')
    if delivery.entry(active)['mode'] != 0o440:
        raise ValueError('The active normal-path fixture policy mode changed')
    unused_script, script = pam_inputs.public_file(roots, '/opt/darling-sudo-policy/check-policy.sh')
    if script['sha256'] != delivery.digest(RECIPE / 'policy/check-policy.sh'):
        raise ValueError('The installed policy checker differs from the exact candidate source')
    return {'format': 1, 'kind': 'normal-path-runtime-inputs', 'source': source, 'run_id': run_id,
        'runtime_inputs_sha256': report['receipt']['sha256'], 'inventory_sha256': inventory_digest,
        'system_plan_sha256': system['plan_sha256'], 'account_stage_manifest_sha256': account_digest,
        'signed_images': signed_images, 'entry_images': list(HELPER_IMAGES),
        'services': result_services, 'modules': modules, 'active_policy': policy,
        'sudo_configuration': sudo_configuration,
        'policy_profile': policy_plan['profile'], 'policy_plan_sha256': policy_plan_digest,
        'policy_fixture_manifest_sha256': policy_plan['fixture_manifest_sha256'], 'policy_checker': script,
        'guest_ownership_qualified': False, 'authentication_qualified': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('system-state', 'restore-system', 'seed-existing', 'configuration',
        'apply-policy', 'restore-policy', 'restore-account', 'snapshot'))
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--source-sha', required=True)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--prefix', type=Path)
    parser.add_argument('--transaction', type=Path)
    parser.add_argument('--fixture', type=Path)
    parser.add_argument('--profile', choices=('base', 'authentication'))
    parser.add_argument('--state', choices=('prepared', 'installed', 'restored'))
    args = parser.parse_args()
    if not re.fullmatch('[a-f0-9]{40}', args.source_sha) or not re.fullmatch(r'[0-9]+:[0-9]+', args.run_id):
        parser.error('Use the exact candidate SHA and GitHub run:attempt identity')
    work = args.work
    if work.resolve() != work or os.environ.get('SUDO_DARLING_EXPERIMENT') != str(work):
        parser.error('--work must be the canonical overall experiment')
    engine.check_runner(work, RUNTIME, LAUNCHER)
    if args.command in ('system-state', 'restore-system'):
        if args.command == 'restore-system':
            result = restore_system(work, args.source_sha, args.run_id)
        else:
            if args.state is None:
                parser.error('system-state requires --state')
            result = system_state(work, args.source_sha, args.run_id, args.state)
    else:
        if args.prefix is None:
            parser.error('This operation requires --prefix')
        prefix_path(work, args.prefix)
        journal = args.transaction or args.prefix.parent / 'policy-transaction'
        accounts.owned_paths(work, args.prefix, journal,
            args.fixture if args.command == 'apply-policy' else None)
        if args.command == 'apply-policy':
            if args.fixture is None or args.profile is None:
                parser.error('apply-policy requires --fixture and --profile')
            result = apply_policy(work, args.prefix, args.fixture, journal, args.profile, args.source_sha, args.run_id)
        elif args.command == 'restore-policy':
            result = restore_policy(args.prefix, journal, args.source_sha, args.run_id)
        elif args.command == 'restore-account':
            result = restore_account(args.prefix, args.source_sha, args.run_id)
        elif args.command == 'seed-existing':
            engine.verify_live_sources(work, args.source_sha)
            result = seed_existing(work, args.prefix, args.source_sha, args.run_id)
        elif args.command == 'configuration':
            result = configuration(args.prefix, args.source_sha, args.run_id)
        else:
            result = snapshot(work, args.prefix, journal, args.source_sha, args.run_id)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(str(error))
