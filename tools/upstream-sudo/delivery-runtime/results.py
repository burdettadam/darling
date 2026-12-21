#!/usr/bin/env python3
"""Produce normal-path evidence from observed commands, receipts and guest JUnit.

Missing guest cases are never filled with successful placeholders. The seven
summary assertions report checks of the recorded lifecycle and real suites;
the original 24 guest case nodes per scenario remain visible in the aggregate.
"""
import copy
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import xml.etree.ElementTree as ET

RECIPE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RECIPE))
import acceptance
import delivery
import pam_fixture_metadata

SYSTEM_IMAGES = ('/usr/bin/sudo', '/usr/sbin/visudo', '/usr/libexec/sudo/sudoers.so')
HELPER_MODES = {'/opt/darling-sudo-policy/command': 0o755,
    '/opt/darling-sudo-policy/denied-command': 0o755,
    '/opt/darling-command-contracts/command-contract': 0o755,
    '/opt/darling-command-contracts/command-probe': 0o755,
    '/opt/darling-pam-contracts/pam-contract': 0o4755,
    '/opt/darling-sudo-auth/sudo-auth-contract': 0o4755,
    '/opt/darling-sudo-auth/session-probe': 0o755}
LATER_GATES = {'Normal-path fresh/upgrade/persistence/rollback', 'Package-manager install, upgrade and removal'}


def required_prerequisites(report):
    return [gate for gate in report['gates'] if gate['gate'] not in LATER_GATES]


def state_token(source, run_id, prefix):
    return 'NORMAL_PATH_STATE:' + source + ':' + run_id + ':' + prefix


def metadata_expectations(manifest, inventory):
    entries = pam_fixture_metadata.guest_rows(manifest, include_sudo_service=False)
    for name in (*SYSTEM_IMAGES, '/etc/sudo.conf', *inventory['pam_services']):
        entries.append((name, 0, 0, stat.S_IFREG | inventory['files'][name[1:]]['mode']))
    entries.append(('/etc/sudoers', 0, 0, stat.S_IFREG | 0o440))
    problems = list(delivery.staged_directory_errors(inventory['files']))
    if problems:
        raise ValueError('; '.join(problems))
    entries.extend(('/' + name, 0, 0, stat.S_IFDIR | mode)
                   for name, mode in delivery.SYSTEM_DIRECTORIES.items())
    entries.extend((name, 0, 0, stat.S_IFREG | mode) for name, mode in HELPER_MODES.items())
    return [item[0] for item in entries], ''.join(f'{uid}:{gid}:{mode:o}\n' for unused, uid, gid, mode in entries)


def metadata_difference(expected, observed):
    """Describe a failed byte comparison without copying guest values into reports."""
    rows = expected.splitlines()
    count = observed.count(b'\n')
    if observed and not observed.endswith(b'\n'):
        count += 1
    if count != len(rows):
        return f'expected {len(rows)} stat rows, received {count}'
    if not observed.endswith(b'\n'):
        return 'stat output lacks its final newline'
    for index, (wanted, actual) in enumerate(zip(rows, observed.split(b'\n')), 1):
        if actual == wanted:
            continue
        if not re.fullmatch(rb'[0-9]+:[0-9]+:[0-7]+', actual):
            return f'malformed stat row {index}'
        fields = [name for name, left, right in zip(
            ('UID', 'GID', 'mode'), wanted.split(b':'), actual.split(b':')) if left != right]
        return f'stat row {index} differs in ' + ', '.join(fields)
    return 'stat output differs in line formatting'


def suite_cases(path, expected):
    root = ET.parse(path).getroot()
    cases, problems = acceptance.junit_cases(root)
    names = [case.get('name', '') for case in cases]
    if len(names) != len(set(names)) or set(names) != set(expected):
        problems.append('Guest suite does not contain the exact required case set')
    statuses = {}
    for case in cases:
        failed = any(case.find(tag) is not None for tag in ('failure', 'error', 'skipped'))
        failed = failed or case.get('status', 'run').lower() not in ('run', 'passed')
        statuses[case.get('name', '')] = not failed
    return cases, statuses, problems


def produce(work, source, run_id):
    phase = work / 'delivery-runtime'
    evidence = {}
    problems = []

    def read(relative, kind='json'):
        name = PurePosixPath(relative)
        if name.is_absolute() or '..' in name.parts or str(name) != relative:
            raise ValueError('Normal-path evidence must remain inside the experiment')
        checksum = acceptance.output_digest(work, relative)
        if checksum is None:
            raise ValueError('Missing normal-path evidence: ' + relative)
        evidence[relative] = checksum
        path = work / relative
        return json.loads(path.read_text()) if kind == 'json' else path.read_bytes()

    baseline = acceptance.source_receipt(work, source)
    if baseline['status'] != 'passed':
        raise ValueError('Normal-path results need a matching runtime receipt')
    prerequisites = read('delivery-runtime/results/prerequisites.json')
    required = required_prerequisites(prerequisites)
    expected_prior = {row[0]: acceptance.PHASE_FOR_STATUS[row[2][0]] for row in acceptance.REQUIREMENTS
                      if row[0] not in LATER_GATES}
    if (prerequisites.get('source') != source or prerequisites.get('run_id') != run_id or
            prerequisites.get('receipt', {}).get('sha256') != baseline['sha256'] or
            len(required) != len(expected_prior) or {gate['gate'] for gate in required} != set(expected_prior) or
            any(gate['status'] != 'passed' or gate.get('phase') != expected_prior[gate['gate']]
                for gate in required)):
        raise ValueError('Normal-path prerequisites did not pass for this cohort')
    required_seals = {gate['phase']: gate['phase_seal_sha256'] for gate in required}
    for gate in required:
        phase_receipt = prerequisites.get('phases', {}).get(gate['phase'], {})
        if (not re.fullmatch('[a-f0-9]{64}', gate['phase_seal_sha256']) or
                phase_receipt.get('status') != 'passed' or phase_receipt.get('sha256') != gate['phase_seal_sha256']):
            raise ValueError('A normal-path prerequisite lacks its matching phase seal')
    execution = read('delivery-runtime/results/events.json')
    if (execution.get('format') != 1 or execution.get('source') != source or execution.get('run_id') != run_id or
            execution.get('runtime_inputs_sha256') != baseline['sha256'] or
            type(execution.get('host_uid')) is not int or type(execution.get('host_gid')) is not int or
            execution['host_uid'] <= 0 or execution['host_gid'] <= 0):
        raise ValueError('Normal-path execution record belongs to another invocation')
    events = execution.get('events', [])
    by_name = {}
    for index, event in enumerate(events):
        name = event.get('name')
        if (not isinstance(name, str) or name in by_name or event.get('sequence') != index or
                type(event.get('status')) is not int or
                not re.fullmatch('[a-f0-9]{64}', event.get('command_sha256', ''))):
            raise ValueError('Normal-path command record is incomplete or duplicated')
        for field in ('stdout', 'stderr'):
            item = event.get(field)
            if (not isinstance(item, dict) or not item.get('path', '').startswith('delivery-runtime/') or
                    read(item['path'], 'bytes') is None or evidence[item['path']] != item['sha256']):
                raise ValueError('A normal-path command output changed or is missing')
        by_name[name] = event
        if event['status'] != 0:
            problems.append('Command failed: ' + name)
    lifecycle_problem = execution.get('runtime_failed') is not False or any(
        event.get('kind') in ('start', 'stop') and event['status'] != 0 for event in events)
    if lifecycle_problem:
        problems.append('An earlier startup or shutdown failure remains latched')
    if execution.get('cleanup_success') is not True:
        problems.append('Stopped restoration did not complete successfully')

    def commands(names):
        return [name + ': missing or nonzero' for name in names
                if name not in by_name or by_name[name]['status'] != 0]

    def ordered(names):
        failure = commands(names)
        if not failure and [by_name[name]['sequence'] for name in names] != sorted(by_name[name]['sequence'] for name in names):
            failure.append('Lifecycle order changed: ' + ', '.join(names))
        return failure

    all_context = []
    if lifecycle_problem:
        all_context.append('A startup/shutdown boundary failed')
    all_context.extend(ordered(('existing-initialize-start', 'existing-state-before', 'existing-initialize-stop',
        'system-prepare', 'system-before', 'system-apply', 'system-installed', 'fresh-initialize-start',
        'fresh-state-before', 'fresh-initialize-stop')))
    all_context.extend(commands(('initial-stopped', 'existing-seed-configuration',
        'existing-configuration-upgraded', 'policy-prepare', 'cleanup-stopped')))
    for prefix in ('fresh', 'existing'):
        all_context.extend(commands(tuple(prefix + '-' + name for name in (
            'account-prepare', 'account-install', 'auth-policy-prepare', 'policy-apply'))))
    for name, prefix in (('existing-initialize-start', 'existing'), ('fresh-initialize-start', 'fresh'),
                         ('rollback-start', 'existing')):
        if by_name.get(name, {}).get('prefix') != str(phase / 'prefixes' / prefix / 'prefix'):
            all_context.append('Guest startup used a different prefix: ' + name)
    inventory = read('logs/delivery-inventory.json')
    signed = read('sudo-system-build/signing-manifest.json')
    signed_images = {'/' + item['path']: item['sha256'] for item in signed['images']}
    system = {}
    for name, state in (('before', 'prepared'), ('installed', 'installed'), ('restored', 'restored')):
        try:
            value = read('delivery-runtime/results/system-' + name + '.json')
            if (value.get('format') != 1 or value.get('kind') != 'normal-path-system-state' or
                    value.get('source') != source or value.get('run_id') != run_id or value.get('state') != state or
                    value.get('inventory_sha256') != evidence['logs/delivery-inventory.json']):
                raise ValueError('Invalid system ' + name + ' receipt')
            system[name] = value
        except (OSError, ValueError, KeyError, TypeError) as error:
            problems.append(str(error))
    if 'installed' not in system or not set(SYSTEM_IMAGES).issubset(signed_images):
        all_context.append('Installed normal-path image evidence is incomplete')
    aggregate = ET.Element('testsuites')
    observed = {}
    contexts = {}
    for scenario in acceptance.DELIVERY_SCENARIOS:
        scenario_problems = list(all_context)
        prefix_name = 'fresh' if scenario == 'fresh' else 'existing'
        account_path = 'delivery-runtime/prefixes/' + prefix_name + '/account-stage/manifest.json'
        try:
            manifest = read(account_path)
            unused_paths, text = metadata_expectations(manifest, inventory)
            expected = text.encode()
            if read('delivery-runtime/' + scenario + '/results/metadata-expected.txt', 'bytes') != expected:
                raise ValueError('Guest metadata expectations changed: ' + scenario)
        except (OSError, ValueError, KeyError, TypeError) as error:
            scenario_problems.append(str(error))
            expected = None
        for profile, selection in (('base', acceptance.POLICY_CASES + acceptance.COMMAND_CASES + acceptance.PAM_CASES),
                                   ('auth', acceptance.AUTHENTICATION_CASES)):
            context = list(scenario_problems)
            context.extend(ordered(tuple(scenario + '-' + profile + '-' + step for step in (
                'inputs-before', 'start', 'metadata', 'ctest', 'stop', 'inputs-after'))))
            context.extend(commands((scenario + '-configure', scenario + '-' + profile + '-stopped')))
            for step in ('start', 'metadata', 'ctest', 'stop'):
                name = scenario + '-' + profile + '-' + step
                if by_name.get(name, {}).get('prefix') != str(phase / 'prefixes' / prefix_name / 'prefix'):
                    context.append('Guest operation used a different prefix: ' + name)
            if profile == 'auth':
                context.extend(ordered((scenario + '-base-stop', scenario + '-auth-policy-apply',
                    scenario + '-auth-start', scenario + '-auth-stop', scenario + '-auth-policy-restore')))
            try:
                before_name = 'delivery-runtime/' + scenario + '/results/' + profile + '-inputs-before.json'
                after_name = 'delivery-runtime/' + scenario + '/results/' + profile + '-inputs-after.json'
                before, after = read(before_name), read(after_name)
                if (before != after or before.get('format') != 1 or before.get('kind') != 'normal-path-runtime-inputs' or
                        before.get('source') != source or before.get('run_id') != run_id or
                        before.get('runtime_inputs_sha256') != baseline['sha256'] or
                        before.get('inventory_sha256') != evidence['logs/delivery-inventory.json'] or
                        before.get('system_plan_sha256') != system.get('installed', {}).get('plan_sha256') or
                        before.get('account_stage_manifest_sha256') != evidence.get(account_path) or
                        before.get('signed_images') != signed_images or
                        before.get('sudo_configuration', {}).get('sha256') != inventory['files']['etc/sudo.conf']['sha256'] or
                        not set(HELPER_MODES).issubset(before.get('modules', {})) or
                        set(before.get('services', {})) != set(inventory['pam_services']) or
                        before.get('policy_profile') != ('base' if profile == 'base' else 'authentication')):
                    raise ValueError('Normal-path before/after inputs differ or are incomplete: ' + scenario + '/' + profile)
                mismatch = 'Required guest owner/mode observations did not match: ' + scenario + '/' + profile
                if expected is None:
                    raise ValueError(mismatch)
                observed_metadata = read('delivery-runtime/' + scenario + '/results/' + profile + '-metadata.txt', 'bytes')
                if observed_metadata != expected:
                    raise ValueError(f'{mismatch} ({metadata_difference(expected, observed_metadata)})')
            except (OSError, ValueError, KeyError, TypeError) as error:
                context.append(str(error))
            contexts[(scenario, profile)] = context
            junit = 'delivery-runtime/' + scenario + '/results/' + ('base.xml' if profile == 'base' else 'authentication.xml')
            suite = ET.SubElement(aggregate, 'testsuite', name='normal-path-' + scenario + '-' + profile)
            try:
                read(junit, 'bytes')
                cases, statuses, issues = suite_cases(work / junit, selection)
                context.extend(issues)
                for case in cases:
                    clone = copy.deepcopy(case)
                    original = clone.get('name', '')
                    clone.set('name', 'guest-delivery.' + scenario + '.' + original)
                    suite.append(clone)
                observed.update({(scenario, name): passed for name, passed in statuses.items()})
            except (OSError, ValueError, KeyError, TypeError, ET.ParseError) as error:
                context.append(str(error))
            suite.set('tests', str(len(suite)))

    def cases_ok(scenarios, names):
        return ['Missing or failed guest case: ' + scenario + '/' + name
            for scenario in scenarios for name in names if observed.get((scenario, name)) is not True]

    def saved_state(name, prefix):
        data = read('delivery-runtime/results/' + name + '.txt', 'bytes')
        lines = data.decode().splitlines()
        token = state_token(source, run_id, prefix)
        if (len(lines) != 2 or lines[0] != token or not re.fullmatch(r'[0-9]+:[0-9]+:100600:[0-9]+:[0-9]+', lines[1])):
            raise ValueError('Guest persistence observation is incomplete: ' + name)
        uid, gid, unused_mode, size, unused_mtime = lines[1].split(':')
        if (int(uid), int(gid), int(size)) != (execution['host_uid'], execution['host_gid'], len(token.encode()) + 1):
            raise ValueError('Guest persistence metadata differs: ' + name)
        return data

    persistence = []
    persistence.extend(commands(('existing-state-before', 'existing-state-upgraded', 'existing-state-restarted',
        'existing-state-restored', 'fresh-state-before', 'fresh-state-after')))
    for label, observation in (('existing-initialize', 'existing-state-before'),
            ('fresh-initialize', 'fresh-state-before'), ('existing-base', 'existing-state-upgraded'),
            ('restarted-base', 'existing-state-restarted'), ('fresh-auth', 'fresh-state-after'),
            ('rollback', 'existing-state-restored')):
        persistence.extend(ordered((label + '-start', observation, label + '-stop')))
    try:
        original = saved_state('existing-state-before', 'existing')
        for name in ('existing-state-upgraded', 'existing-state-restarted', 'existing-state-restored'):
            if saved_state(name, 'existing') != original:
                raise ValueError('Existing guest state changed across ' + name)
        if saved_state('fresh-state-before', 'fresh') != saved_state('fresh-state-after', 'fresh'):
            raise ValueError('Fresh-prefix state changed across its profile restart')
    except (OSError, ValueError, KeyError, TypeError) as error:
        persistence.append(str(error))
    configurations = []
    try:
        for name in ('before', 'upgraded', 'restored'):
            configurations.append(read('delivery-runtime/results/existing-configuration-' + name + '.json'))
        if not configurations[0] == configurations[1] == configurations[2]:
            raise ValueError('Existing prefix configuration was not preserved exactly')
        if configurations[0].get('source') != source or configurations[0].get('run_id') != run_id:
            raise ValueError('Existing prefix configuration belongs to another invocation')
    except (OSError, ValueError, KeyError, TypeError) as error:
        persistence.append(str(error))
    rollback = commands(('fresh-policy-restore', 'existing-policy-restore', 'fresh-account-restore',
        'existing-account-restore', 'system-restore', 'system-restored', 'existing-configuration-restored',
        'rollback-start', 'existing-state-restored', 'rollback-stop'))
    rollback.extend(ordered(('system-restore', 'system-restored', 'rollback-start', 'existing-state-restored', 'rollback-stop')))
    if (set(system) != {'before', 'installed', 'restored'} or
            len({value.get('plan_sha256') for value in system.values()}) != 1 or
            system.get('before', {}).get('files') != system.get('restored', {}).get('files') or
            system.get('restored', {}).get('no_effects') is not False):
        rollback.append('Original system objects were not restored by an applied transaction')
    rollback.extend(persistence)
    if lifecycle_problem:
        rollback.append('A startup/shutdown boundary failed')
    checks = {}
    for scenario, summary in (('fresh', 'fresh'), ('existing', 'upgrade'), ('restarted', 'persistence')):
        checks['guest-delivery.' + summary] = (contexts[(scenario, 'base')] + contexts[(scenario, 'auth')] +
            cases_ok((scenario,), acceptance.DELIVERY_CONTRACT_CASES) + persistence)
    checks['guest-delivery.rollback'] = rollback
    for name, selected, profiles in (('policy', acceptance.POLICY_CASES, ('base',)),
            ('commands', acceptance.COMMAND_CASES, ('base',)),
            ('authentication', acceptance.PAM_CASES + acceptance.AUTHENTICATION_CASES, ('base', 'auth'))):
        checks['guest-delivery.' + name] = cases_ok(acceptance.DELIVERY_SCENARIOS, selected)
        for scenario in acceptance.DELIVERY_SCENARIOS:
            for profile in profiles:
                checks['guest-delivery.' + name].extend(contexts[(scenario, profile)])
    summary = ET.SubElement(aggregate, 'testsuite', name='normal-path-lifecycle', tests=str(len(checks)))
    for name, failures in checks.items():
        case = ET.SubElement(summary, 'testcase', name=name)
        if failures:
            ET.SubElement(case, 'failure', message='Normal-path evidence did not satisfy this assertion').text = '\n'.join(dict.fromkeys(failures))
    for failures in checks.values():
        problems.extend(failures)
    if any(passed is not True for passed in observed.values()):
        problems.append('A guest contract failed or was skipped')
    problems = list(dict.fromkeys(problems))
    report = {'format': 1, 'kind': 'normal-path-runtime-results', 'source': source, 'run_id': run_id,
        'runtime_inputs_sha256': baseline['sha256'], 'status': 'failed' if problems else 'passed',
        'restoration': 'failed' if rollback else 'passed', 'required_phase_seals': required_seals,
        'checks': {name: 'failed' if failures else 'passed' for name, failures in checks.items()},
        'observed_guest_cases': len(observed), 'required_guest_cases': len(acceptance.DELIVERY_CONTRACT_CASES) * 3,
        'evidence': evidence, 'problems': problems}
    return report, aggregate
