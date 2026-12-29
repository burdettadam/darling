#!/usr/bin/env python3
"""Synthetic normal-path controls; no command here starts or qualifies a guest."""
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
RECIPE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RECIPE))
import acceptance


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


runner = module('normal_runner_control', RECIPE / 'run-delivery-runtime.py')
producer = runner.results
support = module('normal_support_control', RECIPE / 'delivery-runtime/support.py')
SOURCE, RUN = 'a' * 40, '46800000000:1'


def write(work, name, value):
    path = work / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True) if isinstance(value, (dict, list)) else value)
    return path


def receipt(work):
    value = {'format': 1, 'darling': {'commit': SOURCE, 'submodules': {
        'src/external/' + name: 'b' * 40 for name in ('darlingserver', 'xnu', 'libc', 'libutil')}},
        'sudo': {'commit': acceptance.SUDO_COMMIT}, 'runtime': {'files': {name: 'c' * 64 for name in (
            'bin/darling', 'bin/darlingserver', 'libexec/darling/bin/sh', 'libexec/darling/usr/lib/dyld',
            'libexec/darling/usr/lib/libpam.2.dylib', 'libexec/darling/usr/lib/system/libsystem_kernel.dylib',
            'libexec/darling/usr/lib/system/libsystem_c.dylib')}}}
    path = write(work, 'runtime-inputs.json', value)
    checksum = acceptance.digest(path)
    write(work, 'results/runtime-inputs.sha256', checksum + '\n')
    return checksum


class ResultsControls(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='normal-evidence-control-')
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.runtime_digest = receipt(self.work)
        gates = [{'gate': row[0], 'status': 'passed', 'phase': acceptance.PHASE_FOR_STATUS[row[2][0]],
                  'phase_seal_sha256': 'd' * 64} for row in acceptance.REQUIREMENTS
                 if row[0] not in producer.LATER_GATES]
        self.prior = {'source': SOURCE, 'run_id': RUN, 'receipt': {'sha256': self.runtime_digest},
            'gates': gates, 'phases': {gate['phase']: {'status': 'passed', 'sha256': 'd' * 64} for gate in gates}}
        write(self.work, 'delivery-runtime/results/prerequisites.json', self.prior)
        files = {name[1:]: {'kind': 'file', 'mode': 0o4755 if name == '/usr/bin/sudo' else 0o755,
                           'sha256': hashlib.sha256(name.encode()).hexdigest()} for name in producer.SYSTEM_IMAGES}
        files['etc/pam.d'] = {'kind': 'directory', 'mode': 0o755}
        files['etc/sudoers.d'] = {'kind': 'directory', 'mode': 0o750}
        files['var/db/sudo'] = {'kind': 'directory', 'mode': 0o711}
        files['var/db/sudo/lectured'] = {'kind': 'directory', 'mode': 0o700}
        files['var/run/sudo'] = {'kind': 'directory', 'mode': 0o711}
        files['etc/sudo.conf'] = {'kind': 'file', 'mode': 0o644, 'sha256': 'e' * 64}
        files['etc/pam.d/sudo'] = {'kind': 'file', 'mode': 0o644, 'sha256': 'f' * 64}
        self.inventory = {'files': files, 'pam_services': {'/etc/pam.d/sudo': {'sha256': 'f' * 64}}}
        inventory_path = write(self.work, 'logs/delivery-inventory.json', self.inventory)
        self.inventory_digest = acceptance.digest(inventory_path)
        signed = {'images': [{'path': name[1:], 'sha256': files[name[1:]]['sha256']} for name in producer.SYSTEM_IMAGES]}
        write(self.work, 'sudo-system-build/signing-manifest.json', signed)
        self.system = {'format': 1, 'kind': 'normal-path-system-state', 'source': SOURCE, 'run_id': RUN,
            'plan_sha256': '1' * 64, 'inventory_sha256': self.inventory_digest,
            'files': {'usr/bin/sudo': {'sha256': '2' * 64, 'mode': 0o755}}, 'no_effects': False}
        for name, state in (('before', 'prepared'), ('installed', 'installed'), ('restored', 'restored')):
            write(self.work, 'delivery-runtime/results/system-' + name + '.json', dict(self.system, state=state))
        configuration = {'format': 1, 'kind': 'normal-path-existing-configuration', 'source': SOURCE,
            'run_id': RUN, 'prefix': str(self.work / 'delivery-runtime/prefixes/existing/prefix'),
            'file': {'sha256': '3' * 64, 'mode': 0o440}}
        for name in ('before', 'upgraded', 'restored'):
            write(self.work, 'delivery-runtime/results/existing-configuration-' + name + '.json', configuration)
        manifests = {}
        for prefix in ('fresh', 'existing'):
            # Deliberately synthetic metadata, never an account installation.
            user = 'darling-sudo-test-auth'
            accounts = {'valid': user, 'locked': user + '-locked', 'denied_shell': user + '-shell',
                        'unknown': user + '-unknown'}
            entries = [{'path': path, 'mode': mode, 'guest_uid': 0, 'guest_gid': 0} for path, mode in (
                ('private/etc/passwd', '0644'), ('private/etc/master.passwd', '0600'),
                ('private/etc/group', '0644'), ('private/etc/pam.d/darling-sudo-test', '0644'),
                ('opt/darling-pam-contracts/correct-password', '0600'),
                ('opt/darling-pam-contracts/wrong-password', '0600'))]
            for offset, role in enumerate(('valid', 'locked', 'denied_shell')):
                entries.append({'path': 'Users/' + accounts[role], 'kind': 'directory', 'mode': '0700',
                                'guest_uid': 60010 + offset, 'guest_gid': 60020})
            manifests[prefix] = {'first_uid': 60010, 'gid': 60020, 'unknown_uid': 60013, 'accounts': accounts,
                                 'include_sudo_service': False, 'files': entries}
            self.manifest = manifests[prefix]
            write(self.work, 'delivery-runtime/prefixes/' + prefix + '/account-stage/manifest.json', manifests[prefix])
        self.events = []

        def event(name, prefix=None, kind='host'):
            paths = {}
            for field in ('stdout', 'stderr'):
                path = write(self.work, 'delivery-runtime/logs/' + name + '.' + field, '')
                paths[field] = {'path': str(path.relative_to(self.work)), 'sha256': acceptance.digest(path)}
            self.events.append(dict(sequence=len(self.events), name=name, kind=kind, status=0,
                command_sha256='4' * 64, prefix=str(self.work / 'delivery-runtime/prefixes' / prefix / 'prefix') if prefix else None,
                **paths))
        event('initial-stopped')
        event('existing-initialize-start', 'existing', 'start')
        event('existing-state-before', 'existing')
        event('existing-initialize-stop', 'existing', 'stop')
        for name in ('existing-seed-configuration', 'system-prepare', 'system-before', 'system-apply',
                     'system-installed', 'existing-configuration-upgraded'):
            event(name)
        event('fresh-initialize-start', 'fresh', 'start')
        event('fresh-state-before', 'fresh')
        event('fresh-initialize-stop', 'fresh', 'stop')
        event('policy-prepare')
        for prefix in ('fresh', 'existing'):
            for name in ('account-prepare', 'account-install', 'auth-policy-prepare', 'policy-apply'):
                event(prefix + '-' + name)
        for scenario in acceptance.DELIVERY_SCENARIOS:
            prefix = 'fresh' if scenario == 'fresh' else 'existing'
            event(scenario + '-configure')
            unused, expected = producer.metadata_expectations(manifests[prefix], self.inventory)
            write(self.work, 'delivery-runtime/' + scenario + '/results/metadata-expected.txt', expected)
            for profile, selected in (('base', acceptance.POLICY_CASES + acceptance.COMMAND_CASES + acceptance.PAM_CASES),
                                      ('auth', acceptance.AUTHENTICATION_CASES)):
                if profile == 'auth':
                    event(scenario + '-auth-policy-apply')
                for step in ('inputs-before', 'start', 'metadata', 'ctest', 'stop', 'stopped', 'inputs-after'):
                    event(scenario + '-' + profile + '-' + step, prefix,
                          step if step in ('start', 'stop') else 'host')
                    if step == 'start' and profile == 'base' and scenario in ('existing', 'restarted'):
                        event('existing-state-' + ('upgraded' if scenario == 'existing' else 'restarted'), 'existing')
                    if step == 'start' and profile == 'auth' and scenario == 'fresh':
                        event('fresh-state-after', 'fresh')
                if profile == 'auth':
                    event(scenario + '-auth-policy-restore')
                suite = ET.Element('testsuite', tests=str(len(selected)))
                for name in selected:
                    ET.SubElement(suite, 'testcase', name=name)
                path = self.work / 'delivery-runtime' / scenario / 'results' / ('base.xml' if profile == 'base' else 'authentication.xml')
                ET.ElementTree(suite).write(path, encoding='unicode')
                write(self.work, 'delivery-runtime/' + scenario + '/results/' + profile + '-metadata.txt', expected)
                inputs = {'format': 1, 'kind': 'normal-path-runtime-inputs', 'source': SOURCE, 'run_id': RUN,
                    'runtime_inputs_sha256': self.runtime_digest, 'inventory_sha256': self.inventory_digest,
                    'system_plan_sha256': self.system['plan_sha256'],
                    'account_stage_manifest_sha256': acceptance.digest(self.work / 'delivery-runtime/prefixes' / prefix / 'account-stage/manifest.json'),
                    'signed_images': {'/' + item['path']: item['sha256'] for item in signed['images']},
                    'sudo_configuration': {'sha256': files['etc/sudo.conf']['sha256']},
                    'modules': {name: {'sha256': '5' * 64} for name in producer.HELPER_MODES},
                    'services': self.inventory['pam_services'], 'policy_profile': 'base' if profile == 'base' else 'authentication'}
                for position in ('before', 'after'):
                    write(self.work, 'delivery-runtime/' + scenario + '/results/' + profile + '-inputs-' + position + '.json', inputs)
        event('cleanup-stopped')
        for name in ('fresh-policy-restore', 'existing-policy-restore', 'fresh-account-restore',
                     'existing-account-restore', 'system-restore', 'system-restored'):
            event(name)
        event('rollback-start', 'existing', 'start')
        event('existing-state-restored', 'existing')
        event('rollback-stop', 'existing', 'stop')
        event('existing-configuration-restored')
        self.execution = {'format': 1, 'source': SOURCE, 'run_id': RUN, 'runtime_inputs_sha256': self.runtime_digest,
            'host_uid': os.getuid(), 'host_gid': os.getgid(), 'runtime_failed': False,
            'cleanup_success': True, 'events': self.events}
        self.save_execution()
        for name in ('existing-state-before', 'existing-state-upgraded', 'existing-state-restarted',
                     'existing-state-restored', 'fresh-state-before', 'fresh-state-after'):
            token = producer.state_token(SOURCE, RUN, name.split('-')[0])
            write(self.work, 'delivery-runtime/results/' + name + '.txt',
                  token + f'\n{os.getuid()}:{os.getgid()}:100600:{len(token) + 1}:12345\n')

    def save_execution(self):
        write(self.work, 'delivery-runtime/results/events.json', self.execution)

    def produce(self):
        return producer.produce(self.work, SOURCE, RUN)

    def test_direct_guest_stat_uses_exact_stage_order_and_guest_ids(self):
        manifest = dict(self.manifest, include_sudo_service=True)
        manifest['files'] = manifest['files'] + [
            {'path': 'private/etc/pam.d/sudo', 'mode': '0644', 'guest_uid': 0, 'guest_gid': 0}]
        write(self.work, 'direct-contracts/account-stage/manifest.json', manifest)
        paths, expected = producer.pam_fixture_metadata.direct_stat_request(manifest)
        self.assertEqual(paths[-2:], ['/private/etc/pam.d/sudo', '/opt/sudo-upstream/etc/sudo.conf'])
        self.assertIn('60012:60020:40700 /Users/darling-sudo-test-auth-shell\n', expected)
        inputs = write(self.work, 'direct-contracts/results/pam-metadata-paths.txt', '\n'.join(paths) + '\n')
        wanted = write(self.work, 'direct-contracts/results/pam-metadata-expected.txt', expected)
        actual = write(self.work, 'direct-contracts/logs/pam-metadata.log', expected)
        self.assertEqual(len(acceptance.guest_stat_evidence(self.work)), 4)
        for replacement, reason in (('1001:1001:100644', 'UID, GID'), ('0:0:100600', 'mode'),
                                    ('invalid', 'malformed stat row')):
            actual.write_text(expected.replace('0:0:100644', replacement, 1))
            with self.assertRaisesRegex(ValueError, reason):
                acceptance.guest_stat_evidence(self.work)
        actual.write_text(expected[:-1])
        with self.assertRaisesRegex(ValueError, 'final newline'):
            acceptance.guest_stat_evidence(self.work)
        actual.write_text(expected.replace(paths[-1], paths[0]))
        with self.assertRaisesRegex(ValueError, 'path differs'):
            acceptance.guest_stat_evidence(self.work)
        wanted.write_text(actual.read_text())
        with self.assertRaisesRegex(ValueError, 'expectations differ'):
            acceptance.guest_stat_evidence(self.work)
        inputs.write_text('\n'.join(reversed(paths)) + '\n')
        with self.assertRaisesRegex(ValueError, 'paths differ'):
            acceptance.guest_stat_evidence(self.work)

    def test_complete_synthetic_evidence_retains_all_seventy_two_guest_nodes(self):
        report, junit = self.produce()
        self.assertEqual(report['status'], 'passed', report['problems'])
        self.assertEqual(report['restoration'], 'passed')
        cases, problems = acceptance.junit_cases(junit)
        self.assertEqual(problems, [])
        self.assertEqual({case.get('name') for case in cases}, set(acceptance.DELIVERY_CASES))
        self.assertEqual(len(cases), 79)

    def test_missing_actual_authentication_case_cannot_be_replaced_by_summary(self):
        path = self.work / 'delivery-runtime/fresh/results/authentication.xml'
        tree = ET.parse(path)
        tree.getroot().remove(tree.getroot()[0])
        tree.getroot().set('tests', '4')
        tree.write(path)
        report, junit = self.produce()
        self.assertEqual(report['status'], 'failed')
        self.assertEqual(report['checks']['guest-delivery.authentication'], 'failed')
        self.assertEqual(len(junit.findall('.//testcase')), 78)

    def test_actual_case_failure_is_preserved_in_aggregate(self):
        path = self.work / 'delivery-runtime/existing/results/base.xml'
        tree = ET.parse(path)
        ET.SubElement(tree.getroot()[0], 'failure', message='synthetic guest failure')
        tree.write(path)
        report, junit = self.produce()
        self.assertEqual(report['status'], 'failed')
        name = 'guest-delivery.existing.' + acceptance.POLICY_CASES[0]
        case = next(case for case in junit.findall('.//testcase') if case.get('name') == name)
        self.assertEqual(case.find('failure').get('message'), 'synthetic guest failure')

    def test_historical_stop_failure_survives_later_cleanup_success(self):
        next(event for event in self.events if event['name'] == 'existing-base-stop')['status'] = 1
        self.save_execution()
        report, unused = self.produce()
        self.assertEqual(report['status'], 'failed')
        self.assertIn('An earlier startup or shutdown failure remains latched', report['problems'])

    def test_wrong_prefix_cannot_pass(self):
        start = next(event for event in self.events if event['name'] == 'fresh-initialize-start')
        start['prefix'] = str(self.work / 'delivery-runtime/prefixes/existing/prefix')
        self.save_execution()
        self.assertEqual(self.produce()[0]['status'], 'failed')

    def test_same_passed_inputs_from_another_cohort_are_rejected(self):
        for position in ('before', 'after'):
            name = 'delivery-runtime/restarted/results/auth-inputs-' + position + '.json'
            value = json.loads((self.work / name).read_text())
            value['source'] = 'b' * 40
            write(self.work, name, value)
        self.assertEqual(self.produce()[0]['status'], 'failed')

    def test_changed_original_restoration_is_not_a_pass(self):
        name = 'delivery-runtime/results/system-restored.json'
        value = json.loads((self.work / name).read_text())
        value['files']['usr/bin/sudo']['mode'] = 0o4755
        write(self.work, name, value)
        self.assertEqual(self.produce()[0]['restoration'], 'failed')

    def test_missing_prerequisite_is_rejected(self):
        self.prior['gates'].pop()
        write(self.work, 'delivery-runtime/results/prerequisites.json', self.prior)
        with self.assertRaises(ValueError):
            self.produce()

    def test_changed_command_log_fails(self):
        (self.work / self.events[0]['stdout']['path']).write_text('unsealed replacement')
        with self.assertRaises(ValueError):
            self.produce()

    def test_delivery_requires_the_requested_guest_account_metadata(self):
        for index, field, value in ((0, 'guest_uid', 1001), (-1, 'guest_gid', 1001), (1, 'mode', '0644')):
            with self.subTest(index=index, field=field):
                item = self.manifest['files'][index]
                old, item[field] = item[field], value
                with self.assertRaises(ValueError):
                    producer.metadata_expectations(self.manifest, self.inventory)
                item[field] = old
        self.manifest['files'].pop()
        with self.assertRaises(ValueError):
            producer.metadata_expectations(self.manifest, self.inventory)

    def test_shared_pam_directory_is_required_in_stage(self):
        files = self.inventory['files']
        files.pop('etc/pam.d')
        with self.assertRaisesRegex(ValueError, 'Expected staged directory /etc/pam.d with mode 0755'):
            producer.metadata_expectations(self.manifest, self.inventory)
        files['etc/pam.d'] = {'kind': 'directory', 'mode': 0o700}
        with self.assertRaisesRegex(ValueError, 'Expected staged directory /etc/pam.d with mode 0755'):
            producer.metadata_expectations(self.manifest, self.inventory)

    def test_guest_sudo_configuration_is_in_required_metadata(self):
        paths, unused = producer.metadata_expectations(self.manifest, self.inventory)
        self.assertIn('/etc/sudo.conf', paths)

    def test_policy_directory_requires_guest_ownership_even_with_matching_mode(self):
        paths, rows = producer.metadata_expectations(self.manifest, self.inventory)
        self.assertEqual(rows.splitlines()[paths.index('/usr/bin/sudo')], '0:0:104755 /usr/bin/sudo')
        index = paths.index('/etc/sudoers.d')
        self.assertEqual(rows.splitlines()[index], '0:0:40750 /etc/sudoers.d')
        path = self.work / 'delivery-runtime/existing/results/base-metadata.txt'
        original = path.read_bytes()
        self.assertEqual(original.count(b'0:0:40750 /etc/sudoers.d\n'), 1)
        path.write_bytes(original.replace(b'0:0:40750 /etc/sudoers.d\n', b'1000:1000:40750 /etc/sudoers.d\n'))
        report, unused = self.produce()
        self.assertEqual(report['status'], 'failed')
        self.assertTrue(any('differs in UID, GID' in reason for reason in report['problems']))

    def test_state_directories_require_installer_modes_and_guest_owners(self):
        paths, rows = producer.metadata_expectations(self.manifest, self.inventory)
        for name, mode in (('/var/db/sudo', '40711'), ('/var/db/sudo/lectured', '40700'), ('/var/run/sudo', '40711')):
            self.assertEqual(rows.splitlines()[paths.index(name)], f'0:0:{mode} {name}')
        path = self.work / 'delivery-runtime/restarted/results/auth-metadata.txt'
        original = path.read_bytes().splitlines(keepends=True)
        original[paths.index('/var/run/sudo')] = b'1000:1000:40711 /var/run/sudo\n'
        path.write_bytes(b''.join(original))
        report, unused = self.produce()
        self.assertEqual(report['status'], 'failed')
        self.assertTrue(any('differs in UID, GID' in reason for reason in report['problems']))
        self.inventory['files']['var/db/sudo']['mode'] = 0o755
        with self.assertRaises(ValueError):
            producer.metadata_expectations(self.manifest, self.inventory)

    def test_stat_diagnostics_distinguish_fields_and_incomplete_output(self):
        path = self.work / 'delivery-runtime/existing/results/base-metadata.txt'
        original = path.read_bytes()
        first, second, rest = original.split(b'\n', 2)
        self.assertEqual(first, b'0:0:100644 /private/etc/passwd')
        self.assertEqual(second, b'0:0:100600 /private/etc/master.passwd')
        sudo_row = original.splitlines().index(b'0:0:104755 /usr/bin/sudo') + 1
        for data, reason in (
                (original.replace(first, b'1000:1000:100644 /private/etc/passwd', 1), 'stat row 1 differs in UID, GID (account database)'),
                (original.replace(b'0:0:104755 /usr/bin/sudo', b'0:0:100755 /usr/bin/sudo', 1),
                 f'stat row {sudo_row} differs in mode (other)'),
                (second + b'\n' + second + b'\n' + rest, 'path differs in stat row 1'),
                (rest, f'expected {len(original.splitlines())} stat rows, received {len(rest.splitlines())}'),
                (original[:-1], 'stat output lacks its final newline'),
                (b'private\xff\x00\n' + second + b'\n' + rest, 'malformed stat row 1'),
                (original.replace(b'\n', b'\r\n'), 'malformed stat row 1')):
            with self.subTest(reason=reason):
                path.write_bytes(data)
                report, junit = self.produce()
                self.assertEqual(report['status'], 'failed')
                message = f'Required guest owner/mode observations did not match: existing/base ({reason})'
                self.assertEqual(report['problems'], [message])
                parsed = ET.fromstring(ET.tostring(junit))
                self.assertTrue(any(node.text == message for node in parsed.findall('.//failure')))


class RunnerControls(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='normal-runner-control-')
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        receipt(self.work)
        environment = {name: 'synthetic-control' for name in runner.SUDO_ENVIRONMENT}
        environment['GITHUB_OUTPUT'] = str(self.work / 'outputs')
        self.calls, self.statuses = [], []

        def execute(command, **options):
            self.calls.append((command, options))
            if 'restore-system' in command:
                options['stdout'].write(b'{"status":"not-applied","no_effects":true}\n')
            return SimpleNamespace(returncode=self.statuses.pop(0) if self.statuses else 0)

        self.runner = runner.Runner(self.work, SOURCE, RUN, environment, execute)

    def quiet(self):
        return contextlib.redirect_stdout(io.StringIO())

    def test_nonzero_shutdown_remains_latched_after_successful_cleanup(self):
        self.runner.current_prefix = self.runner.prefixes['existing']
        self.runner.started = True
        self.statuses = [1, 0, 0]
        with self.quiet():
            self.assertFalse(self.runner.stop('failed', required=False))
            self.runner.cleanup()
        self.assertTrue(self.runner.execution['runtime_failed'])
        self.assertTrue(self.runner.execution['cleanup_success'])
        self.assertFalse((self.work / 'outputs').exists())

    def test_surviving_runtime_prevents_all_restoration_mutations(self):
        self.runner.current_prefix = self.runner.prefixes['existing']
        self.runner.started = True
        self.runner.system_attempted = True
        self.statuses = [0, 1]
        with self.quiet(), mock.patch.object(self.runner, 'support') as support_call:
            self.runner.cleanup()
        support_call.assert_not_called()
        self.assertFalse(self.runner.execution['cleanup_success'])

    def test_preparation_without_effects_can_finish_cleanup(self):
        self.runner.system_attempted = True
        with self.quiet():
            self.runner.cleanup()
        self.assertTrue(self.runner.execution['cleanup_success'])
        self.assertFalse(any('system-state' in command for command, unused in self.calls))

    def test_policy_restore_retry_keeps_both_results(self):
        prefix = self.runner.prefixes['fresh']
        journal = prefix.parent / 'policy-transaction'
        self.runner.policy_attempted.append(('fresh', prefix, journal))
        self.statuses = [1, 0, 0]
        with self.quiet():
            self.assertEqual(self.runner.restore_policy('fresh', prefix, journal, required=False), 1)
            self.runner.cleanup()
        statuses = {item['name']: item['status'] for item in self.runner.execution['events']}
        self.assertEqual(statuses['fresh-policy-restore'], 1)
        self.assertEqual(statuses['fresh-cleanup-policy-restore'], 0)
        self.assertIn('fresh-policy-restore', self.runner.failures)

    def test_start_is_serial_bounded_and_noninteractive(self):
        self.runner.stopped = True
        with self.quiet():
            self.runner.start('first', self.runner.prefixes['fresh'])
            with self.assertRaises(RuntimeError):
                self.runner.start('second', self.runner.prefixes['existing'])
        self.assertEqual(len(self.calls), 1)
        command, options = self.calls[0]
        self.assertEqual(command[0], str(RECIPE / 'contracts/run-contract.sh'))
        self.assertEqual(options['stdin'], subprocess.DEVNULL)
        self.assertEqual(options['timeout'], 75)
        self.assertEqual(options['env']['DPREFIX'], str(self.runner.prefixes['fresh']))

    def test_start_checks_real_and_effective_ids(self):
        self.runner.stopped = True
        self.runner.execution.update(host_uid=503, host_gid=504)
        with self.quiet():
            self.runner.start('first', self.runner.prefixes['fresh'])
        command = self.calls[0][0][2:]
        # Exercise the guest shell predicate with controlled id responses.
        command[2] = """
            fake_id() {
                case "$1" in
                    "") return 0 ;;
                    -u|-ru) value=503 ;;
                    -g|-rg) value=504 ;;
                    *) return 2 ;;
                esac
                if [ "$1" = "$WRONG" ]; then value=0; fi
                echo "$value"
            }
        """ + command[2].replace('/usr/bin/id', 'fake_id')
        for wrong in ('', '-ru', '-u', '-rg', '-g'):
            with self.subTest(wrong=wrong):
                result = subprocess.run(command, env={'WRONG': wrong}, check=False)
                self.assertEqual(result.returncode == 0, not wrong)

    def test_cli_refuses_local_guest_execution(self):
        environment = dict(os.environ)
        environment.pop('GITHUB_ACTIONS', None)
        result = subprocess.run([sys.executable, str(RECIPE / 'run-delivery-runtime.py')],
            env=environment, text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('public disposable hosted runner', result.stderr)

    def test_missing_prerequisites_record_blocked_without_guest_or_cleanup_calls(self):
        work = self.work / 'blocked'
        work.mkdir()
        checksum = receipt(work)
        environment = {name: 'synthetic-control' for name in runner.SUDO_ENVIRONMENT}
        environment.update(GITHUB_ACTIONS='true', RUNNER_ENVIRONMENT='github-hosted',
            GITHUB_REPOSITORY='burdettadam/darling', RUNNER_TEMP=str(self.work),
            DARLING_ROOT='/usr/libexec/darling', DARLING_PREFIX='/usr', DARLING_SRC=str(RECIPE.parents[1]),
            SUDO_DARLING_EXPERIMENT=str(work), GITHUB_SHA=SOURCE, GITHUB_RUN_ID=RUN.split(':')[0],
            GITHUB_RUN_ATTEMPT='1', GITHUB_OUTPUT=str(work / 'outputs'))
        prior = {'receipt': {'status': 'passed', 'sha256': checksum},
                 'gates': [{'gate': 'Real PAM and account/session', 'status': 'failed'}]}
        with mock.patch.dict(os.environ, environment, clear=True), mock.patch.object(sys, 'argv', ['runner']), \
                mock.patch.object(runner.acceptance, 'collect', return_value=prior), \
                mock.patch.object(runner.Runner, 'execute') as execute, \
                mock.patch.object(runner.Runner, 'cleanup') as cleanup, self.quiet():
            self.assertEqual(runner.main(), 1)
        execute.assert_not_called()
        cleanup.assert_not_called()
        self.assertEqual((work / 'results/delivery-runtime.status').read_text().strip(), 'blocked')
        self.assertFalse((work / 'delivery-runtime/results/ctest.xml').exists())
        self.assertFalse((work / 'delivery-runtime/prefixes').exists())


class InputControls(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='normal-input-control-')
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.prefix = self.work / 'prefix'
        self.runtime = self.work / 'runtime'
        (self.prefix / 'private/etc').mkdir(parents=True)
        (self.runtime / 'private/etc').mkdir(parents=True)
        (self.runtime / 'etc').symlink_to('private/etc')
        config = self.runtime / 'private/etc/sudo.conf'
        config.write_text('# reviewed default plugin configuration\n')
        config.chmod(0o644)
        self.inspection = {'files': {'etc/sudo.conf': support.delivery.entry(config)}}

    def test_prefix_sudo_conf_cannot_select_an_alternate_plugin_or_options(self):
        override = self.prefix / 'private/etc/sudo.conf'
        override.write_text('Plugin sudoers_policy /opt/sudo-upstream/libexec/sudo/sudoers.so sudoers_file=/etc/sudoers\n')
        override.chmod(0o644)
        with mock.patch.object(support.engine, 'prerequisite_report', return_value={'receipt': {'sha256': 'a' * 64}}), \
                mock.patch.object(support.engine, 'verified_system_inventory', return_value=(self.inspection, 'b' * 64)), \
                mock.patch.object(support, 'system_state', return_value={'inventory_sha256': 'b' * 64, 'plan_sha256': 'c' * 64}), \
                mock.patch.object(support, 'account_state', return_value='d' * 64), \
                mock.patch.object(support, 'journal_plan', return_value=({'profile': 'base'}, {}, 'e' * 64)), \
                mock.patch.object(support, 'check_file_state'), mock.patch.object(support, 'RUNTIME', self.runtime):
            with self.assertRaisesRegex(ValueError, 'Guest-visible sudo.conf'):
                support.snapshot(self.work, self.prefix, self.work / 'policy-journal', SOURCE, RUN)

    def test_state_directory_identity_survives_child_changes_and_rollback(self):
        stage, journal = self.work / 'stage', self.work / 'journal'
        (stage / 'var/db/sudo/lectured').mkdir(parents=True, mode=0o700)
        journal.mkdir()
        (self.prefix / 'var').symlink_to('private/var')
        parent = self.prefix / 'private/var/db/sudo'
        parent.mkdir(parents=True, mode=0o711)
        plan = support.engine.make_plan(stage, self.prefix, owner=(os.getuid(), os.getgid()), required_files=())
        before = support.check_file_state(plan, {'status': 'prepared'}, self.prefix, 'prepared')
        self.assertIn('var/db/sudo', before)
        parent.chmod(0o755)
        with self.assertRaisesRegex(ValueError, 'Existing system directory changed'):
            support.engine.verify_plan(plan, stage, self.prefix)
        parent.chmod(before['var/db/sudo']['mode'])
        state = support.engine.apply_plan(plan, journal)
        marker = parent / 'local-state'
        marker.write_text('preserve me')
        current = support.check_file_state(plan, state, self.prefix, 'installed')
        self.assertEqual(current['var/db/sudo'], before['var/db/sudo'])
        child = parent / 'lectured'
        child.chmod(0o755)
        with self.assertRaisesRegex(ValueError, 'Installed system directory changed'):
            support.check_file_state(plan, state, self.prefix, 'installed')
        child.chmod(0o700)
        (child / 'record').write_text('retained')
        restored = support.engine.restore_plan(plan, journal)
        self.assertEqual(support.check_file_state(plan, restored, self.prefix, 'restored'), before)
        self.assertEqual(marker.read_text(), 'preserve me')
        self.assertEqual((child / 'record').read_text(), 'retained')
        with self.assertRaisesRegex(ValueError, 'Unexpected system directory'):
            support.check_file_state(plan, dict(restored, retained_state_directories=[]), self.prefix, 'restored')
        child.chmod(0o755)
        with self.assertRaisesRegex(ValueError, 'Installed system directory changed'):
            support.check_file_state(plan, restored, self.prefix, 'restored')
        child.chmod(0o700)
        parent.rename(parent.with_name('original'))
        parent.mkdir(mode=0o711)
        with self.assertRaisesRegex(ValueError, 'Existing system directory changed'):
            support.check_file_state(plan, restored, self.prefix, 'restored')

    def test_original_object_metadata_is_required_for_restoration_receipt(self):
        stage, journal = self.work / 'stage', self.work / 'journal'
        stage.mkdir()
        journal.mkdir()
        (stage / 'program').write_text('new')
        original = self.prefix / 'program'
        original.write_text('old')
        plan = support.engine.make_plan(stage, self.prefix, owner=(os.getuid(), os.getgid()), required_files=('program',))
        before = support.check_file_state(plan, {'status': 'prepared'}, self.prefix, 'prepared')
        support.engine.apply_plan(plan, journal)
        support.engine.restore_plan(plan, journal)
        self.assertEqual(support.check_file_state(plan, {'status': 'restored'}, self.prefix, 'restored'), before)
        original.chmod(0o640)
        with self.assertRaises(ValueError):
            support.check_file_state(plan, {'status': 'restored'}, self.prefix, 'restored')


if __name__ == '__main__':
    # The registered control accepts CMake/CTest paths for the adjacent recipe
    # convention; all operations here remain synthetic host controls.
    unittest.main(argv=[sys.argv[0]])
