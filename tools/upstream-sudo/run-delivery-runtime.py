#!/usr/bin/env python3
"""Qualify the exact system sudo stage on a disposable, prerequisite-ready runner.

Run only through run-phase.py --phase delivery-runtime. Prerequisites are
checked before any guest is started or installation changed. The owner of the
workflow remains the executor; this entry point adds no credentials, backend
changes, guest-success substitutions or permission bypasses.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
RECIPE = Path(__file__).resolve().parent
sys.path.insert(0, str(RECIPE))
import acceptance

spec = importlib.util.spec_from_file_location('normal_path_results', RECIPE / 'delivery-runtime/results.py')
results = importlib.util.module_from_spec(spec)
spec.loader.exec_module(results)

SUDO_ENVIRONMENT = ('GITHUB_ACTIONS', 'RUNNER_ENVIRONMENT', 'GITHUB_REPOSITORY', 'RUNNER_TEMP',
    'DARLING_SRC', 'SUDO_SRC', 'DARLING_PREFIX', 'INPUT_MANIFEST', 'SUDO_DARLING_EXPERIMENT')
STATE_PATH = '/var/tmp/darling-sudo-delivery-state'
STATE_READ = '/bin/cat "$1" && /usr/bin/stat -f "%u:%g:%p:%z:%m" "$1"'
STATE_CREATE = 'umask 077; test ! -e "$1" && printf "%s\\n" "$2" > "$1" && ' + STATE_READ


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.new')
    with temporary.open('x') as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write('\n')
    temporary.replace(path)


class Runner:
    def __init__(self, work, source, run_id, environment, executor=None):
        self.work, self.source, self.run_id = work, source, run_id
        self.phase = work / 'delivery-runtime'
        self.phase.mkdir(mode=0o700)
        (self.phase / 'logs').mkdir()
        (self.phase / 'results').mkdir()
        self.env = dict(environment)
        for name in ('DARLING_NONROOT', 'DARLING_ROOTLESS', 'LD_PRELOAD', 'LD_LIBRARY_PATH'):
            self.env.pop(name, None)
        self.executor = executor or subprocess.run
        self.launcher = '/usr/bin/darling'
        self.runtime = '/usr/libexec/darling'
        self.prefixes = {name: self.phase / 'prefixes' / name / 'prefix' for name in ('fresh', 'existing')}
        self.current_prefix = None
        self.started = False
        self.stopped = False
        self.system_attempted = False
        self.system_applied = False
        self.accounts_attempted = set()
        self.policy_attempted = []
        self.policy_restored = set()
        self.failures = []
        self.execution = {'format': 1, 'kind': 'normal-path-execution', 'source': source, 'run_id': run_id,
            'runtime_inputs_sha256': acceptance.source_receipt(work, source).get('sha256'),
            'host_uid': os.getuid(), 'host_gid': os.getgid(), 'runtime_failed': False,
            'events': [], 'cleanup_success': False}

    def save_events(self):
        write_json(self.phase / 'results/events.json', self.execution)

    def sudo(self, command):
        return ['sudo', '-n', 'env', *(name + '=' + self.env[name] for name in SUDO_ENVIRONMENT), *command]

    def invoke(self, name, command, *, kind='host', prefix=None, output=None, required=True,
               timeout=120, show=False):
        if any(event['name'] == name for event in self.execution['events']):
            raise ValueError('An execution step cannot be repeated: ' + name)
        stdout = output or self.phase / 'logs' / (name + '.stdout')
        stderr = self.phase / 'logs' / (name + '.stderr')
        stdout.parent.mkdir(parents=True, exist_ok=True)
        environment = dict(self.env)
        if prefix is not None:
            environment['DPREFIX'] = str(prefix)
        status = 127
        with stdout.open('xb') as out, stderr.open('xb') as err:
            try:
                status = self.executor(command, env=environment, stdin=subprocess.DEVNULL,
                    stdout=out, stderr=err, timeout=timeout, check=False).returncode
            except subprocess.TimeoutExpired:
                status = 124
                err.write(b'Bounded normal-path operation timed out.\n')
            except OSError as error:
                err.write((str(error) + '\n').encode())
        event = {'sequence': len(self.execution['events']), 'name': name, 'kind': kind,
            'status': status, 'command_sha256': hashlib.sha256(json.dumps(command).encode()).hexdigest(),
            'prefix': str(prefix) if prefix else None,
            'stdout': {'path': str(stdout.relative_to(self.work)), 'sha256': acceptance.digest(stdout)},
            'stderr': {'path': str(stderr.relative_to(self.work)), 'sha256': acceptance.digest(stderr)}}
        self.execution['events'].append(event)
        if status != 0:
            self.failures.append(name)
            if kind in ('start', 'stop'):
                self.execution['runtime_failed'] = True
        self.save_events()
        print(name + ': ' + str(status), flush=True)
        if show:
            for path in (stdout, stderr):
                print(path.read_text(errors='replace'), end='', flush=True)
        elif status != 0:
            print(stderr.read_text(errors='replace'), end='', file=sys.stderr, flush=True)
        if required and status != 0:
            raise RuntimeError('Normal-path operation failed: ' + name)
        return status

    def assert_stopped(self, name):
        status = self.invoke(name, ['sudo', '-n', 'python3', str(RECIPE / 'runtime-stopped.py'),
            self.runtime, self.launcher], kind='stop', required=False)
        self.stopped = status == 0
        return self.stopped

    def guest(self, name, prefix, command, **options):
        return self.invoke(name, [str(RECIPE / 'contracts/run-contract.sh'), self.launcher, *command],
            prefix=prefix, timeout=75, show=True, **options)

    def start(self, label, prefix):
        if self.started or not self.stopped:
            raise RuntimeError('A new prefix may start only after verified shutdown')
        self.current_prefix, self.started, self.stopped = prefix, True, False
        # Keep the original id output. Numeric queries also catch a successful
        # start with different real and effective IDs, regardless of name lookup.
        self.guest(label + '-start', prefix, ['/bin/sh', '-c', """
            /usr/bin/id &&
            real_uid=$(/usr/bin/id -ru) && [ "$real_uid" = "$1" ] &&
            effective_uid=$(/usr/bin/id -u) && [ "$effective_uid" = "$1" ] &&
            real_gid=$(/usr/bin/id -rg) && [ "$real_gid" = "$2" ] &&
            effective_gid=$(/usr/bin/id -g) && [ "$effective_gid" = "$2" ]
        """, 'sh', str(self.execution['host_uid']), str(self.execution['host_gid'])], kind='start')

    def stop(self, label, *, required=True):
        prefix = self.current_prefix
        shutdown = self.invoke(label + '-stop', ['timeout', '-s', 'KILL', '30', self.launcher, 'shutdown'],
            kind='stop', prefix=prefix, required=False, timeout=45, show=True)
        stopped = self.assert_stopped(label + '-stopped')
        if stopped:
            self.started = False
        if required and (shutdown != 0 or not stopped):
            raise RuntimeError('A normal-path shutdown boundary failed: ' + label)
        return shutdown == 0 and stopped

    def support(self, name, command, *, prefix=None, journal=None, fixture=None, profile=None,
                state=None, output=None, required=True):
        args = ['python3', str(RECIPE / 'delivery-runtime/support.py'), command,
            '--work', str(self.work), '--source-sha', self.source, '--run-id', self.run_id]
        for option, value in (('prefix', prefix), ('transaction', journal), ('fixture', fixture),
                              ('profile', profile), ('state', state)):
            if value is not None:
                args.extend(['--' + option, str(value)])
        return self.invoke(name, self.sudo(args), output=output, required=required)

    def system_transaction(self, operation, *, required=True):
        args = ['python3', str(RECIPE / 'delivery-transaction.py'), operation,
            '--work', str(self.work), '--transaction', str(self.phase / 'system-transaction'),
            '--source-sha', self.source, '--run-id', self.run_id]
        if operation == 'prepare':
            args.extend(['--stage', str(self.work / 'sudo-system-stage'),
                         '--build', str(self.work / 'sudo-system-build')])
        return self.invoke('system-' + operation, self.sudo(args), required=required)

    def state(self, name, prefix_name, *, create=False):
        prefix = self.prefixes[prefix_name]
        command = ['/bin/sh', '-c', STATE_CREATE if create else STATE_READ, 'sh', STATE_PATH]
        if create:
            command.append(results.state_token(self.source, self.run_id, prefix_name))
        self.guest(name, prefix, command, output=self.phase / 'results' / (name + '.txt'))

    def apply_policy(self, label, prefix, fixture, journal, profile):
        self.policy_attempted.append((label, prefix, journal))
        self.support(label + '-policy-apply', 'apply-policy', prefix=prefix, fixture=fixture,
            journal=journal, profile=profile)

    def restore_policy(self, label, prefix, journal, *, required=True):
        if journal in self.policy_restored:
            return 0
        name = label + '-policy-restore'
        if any(event['name'] == name for event in self.execution['events']):
            name = label + '-cleanup-policy-restore'
        status = self.support(name, 'restore-policy', prefix=prefix,
            journal=journal, required=required)
        if status == 0:
            self.policy_restored.add(journal)
        return status

    def prepare_prefix(self, name):
        prefix = self.prefixes[name]
        directory = prefix.parent
        self.invoke(name + '-account-prepare', ['python3', str(RECIPE / 'pam-contracts/prepare-account.py'),
            '--prefix', str(prefix), '--output', str(directory / 'account-stage'),
            '--uid', '60010', '--gid', '60020'])
        self.accounts_attempted.add(name)
        self.invoke(name + '-account-install', self.sudo(['python3', str(RECIPE / 'pam-contracts/install-account.py'),
            'apply', '--work', str(self.work), '--prefix', str(prefix), '--stage', str(directory / 'account-stage'),
            '--transaction', str(directory / 'account-transaction'), '--source-sha', self.source, '--run-id', self.run_id]))
        self.invoke(name + '-auth-policy-prepare', ['python3', str(RECIPE / 'sudo-authentication/prepare-policy.py'),
            '--account-manifest', str(directory / 'account-stage/manifest.json'),
            '--output', str(directory / 'auth-policy'), '--pam-service', 'sudo'])
        self.apply_policy(name, prefix, self.phase / 'policy-fixtures', directory / 'policy-transaction', 'base')

    def scenario(self, name):
        prefix_name = 'fresh' if name == 'fresh' else 'existing'
        prefix = self.prefixes[prefix_name]
        directory = self.phase / name
        output = directory / 'results'
        output.mkdir(parents=True)
        self.invoke(name + '-configure', ['cmake', '-S', str(RECIPE / 'delivery-runtime'),
            '-B', str(directory / 'ctest'), '-DDELIVERY_SCENARIO=' + name,
            '-DGUEST_RUNNER=' + str(RECIPE / 'contracts/run-contract.sh') + ';' + self.launcher,
            '-DGUEST_REAL_UID=' + str(os.getuid()), '-DGUEST_REAL_GID=' + str(os.getgid()),
            '-DCOMMAND_CONTRACT_GUEST_BINARY=/opt/darling-command-contracts/command-contract',
            '-DCOMMAND_PROBE_GUEST_BINARY=/opt/darling-command-contracts/command-probe',
            '-DPAM_GUEST_BINARY=/opt/darling-pam-contracts/pam-contract',
            '-DSUDO_AUTH_GUEST_BINARY=/opt/darling-sudo-auth/sudo-auth-contract',
            '-DSUDO_AUTH_PROBE_GUEST_BINARY=/opt/darling-sudo-auth/session-probe',
            '-DPAM_FIXTURE_USER=darling-sudo-test-auth', '-DPAM_FIXTURE_UID=60010', '-DPAM_FIXTURE_GID=60020',
            '-DPAM_UNKNOWN_UID=60013', '-DPAM_CORRECT_PASSWORD_FILE=/opt/darling-pam-contracts/correct-password',
            '-DPAM_WRONG_PASSWORD_FILE=/opt/darling-pam-contracts/wrong-password'])
        manifest = json.loads((prefix.parent / 'account-stage/manifest.json').read_text())
        inventory = json.loads((self.work / 'logs/delivery-inventory.json').read_text())
        paths, expected = results.metadata_expectations(manifest, inventory)
        (output / 'metadata-expected.txt').write_text(expected)
        for profile in ('base', 'auth'):
            journal = prefix.parent / 'policy-transaction'
            if profile == 'auth':
                journal = directory / 'auth-policy-transaction'
                self.apply_policy(name + '-auth', prefix, prefix.parent / 'auth-policy', journal, 'authentication')
            before, after = output / (profile + '-inputs-before.json'), output / (profile + '-inputs-after.json')
            self.support(name + '-' + profile + '-inputs-before', 'snapshot', prefix=prefix,
                journal=journal, output=before)
            self.start(name + '-' + profile, prefix)
            if profile == 'base' and name in ('existing', 'restarted'):
                self.state('existing-state-' + ('upgraded' if name == 'existing' else 'restarted'), 'existing')
            if name == 'fresh' and profile == 'auth':
                self.state('fresh-state-after', 'fresh')
            metadata = output / (profile + '-metadata.txt')
            status = self.guest(name + '-' + profile + '-metadata', prefix,
                ['/usr/bin/stat', '-f', '%u:%g:%p %N', *paths], output=metadata, required=False)
            valid_metadata = status == 0 and metadata.read_bytes() == expected.encode('utf-8')
            if not valid_metadata:
                self.failures.append(name + '-' + profile + '-guest-metadata')
            if profile == 'base' or valid_metadata:
                expression = '^guest-sudo-auth\\.' if profile == 'auth' else '^guest-(sudo-policy|sudo-command)\\.'
                selection = ['-R', expression] if profile == 'auth' or not valid_metadata else ['-E', '^guest-sudo-auth\\.']
                self.invoke(name + '-' + profile + '-ctest', ['ctest', '--test-dir', str(directory / 'ctest'),
                    '-j', '1', '--verbose', '--output-on-failure', '--no-tests=error', *selection,
                    '--output-junit', str(output / ('authentication.xml' if profile == 'auth' else 'base.xml'))],
                    kind='suite', prefix=prefix, required=False, timeout=2100, show=True)
            self.stop(name + '-' + profile)
            self.support(name + '-' + profile + '-inputs-after', 'snapshot', prefix=prefix,
                journal=journal, output=after)
            if json.loads(before.read_text()) != json.loads(after.read_text()):
                raise RuntimeError('Normal-path inputs changed during ' + name + '/' + profile)
            if profile == 'auth':
                self.restore_policy(name + '-auth', prefix, journal)

    def execute(self):
        if not self.assert_stopped('initial-stopped'):
            raise RuntimeError('The runtime is not initially stopped')
        existing = self.prefixes['existing']
        existing.parent.mkdir(parents=True)
        self.start('existing-initialize', existing)
        self.state('existing-state-before', 'existing', create=True)
        self.stop('existing-initialize')
        self.support('existing-seed-configuration', 'seed-existing', prefix=existing,
            output=self.phase / 'results/existing-configuration-before.json')
        self.system_attempted = True
        self.system_transaction('prepare')
        self.support('system-before', 'system-state', state='prepared', output=self.phase / 'results/system-before.json')
        self.system_transaction('apply')
        self.system_applied = True
        self.support('system-installed', 'system-state', state='installed', output=self.phase / 'results/system-installed.json')
        self.support('existing-configuration-upgraded', 'configuration', prefix=existing,
            output=self.phase / 'results/existing-configuration-upgraded.json')
        fresh = self.prefixes['fresh']
        fresh.parent.mkdir(parents=True)
        self.start('fresh-initialize', fresh)
        self.state('fresh-state-before', 'fresh', create=True)
        self.stop('fresh-initialize')
        self.invoke('policy-prepare', ['python3', str(RECIPE / 'policy/prepare-fixtures.py'),
            '--output', str(self.phase / 'policy-fixtures'), '--uid', str(os.getuid()), '--gid', str(os.getgid()),
            '--visudo', '/usr/sbin/visudo', '--command-probe', '/opt/darling-command-contracts/command-probe'])
        for name in ('fresh', 'existing'):
            self.prepare_prefix(name)
        for name in acceptance.DELIVERY_SCENARIOS:
            self.scenario(name)

    def cleanup(self):
        cleanup_ok = True
        if self.started:
            cleanup_ok = self.stop('cleanup', required=False)
        elif not self.assert_stopped('cleanup-stopped'):
            cleanup_ok = False
        if not self.stopped:
            self.execution['cleanup_success'] = False
            self.save_events()
            return
        for label, prefix, journal in reversed(self.policy_attempted):
            if journal not in self.policy_restored:
                cleanup_ok = self.restore_policy(label, prefix, journal, required=False) == 0 and cleanup_ok
        for name in ('fresh', 'existing'):
            if name in self.accounts_attempted:
                cleanup_ok = self.support(name + '-account-restore', 'restore-account',
                    prefix=self.prefixes[name], required=False) == 0 and cleanup_ok
        if self.system_attempted:
            restored = self.support('system-restore', 'restore-system', required=False) == 0
            cleanup_ok = restored and cleanup_ok
            if restored:
                restoration = json.loads((self.phase / 'logs/system-restore.stdout').read_text())
                if restoration.get('status') == 'restored':
                    cleanup_ok = self.support('system-restored', 'system-state', state='restored',
                        output=self.phase / 'results/system-restored.json', required=False) == 0 and cleanup_ok
                elif self.system_applied:
                    cleanup_ok = False
        if cleanup_ok and self.system_applied:
            try:
                self.start('rollback', self.prefixes['existing'])
                self.state('existing-state-restored', 'existing')
            except RuntimeError as error:
                self.failures.append(str(error))
                cleanup_ok = False
            finally:
                if self.started:
                    cleanup_ok = self.stop('rollback', required=False) and cleanup_ok
            if self.stopped:
                cleanup_ok = self.support('existing-configuration-restored', 'configuration',
                    prefix=self.prefixes['existing'], output=self.phase / 'results/existing-configuration-restored.json',
                    required=False) == 0 and cleanup_ok
        self.execution['cleanup_success'] = cleanup_ok and self.stopped
        self.save_events()
        if self.execution['cleanup_success'] and not self.execution['runtime_failed']:
            with open(self.env['GITHUB_OUTPUT'], 'a') as stream:
                stream.write('runtime_stopped=true\n')


def main():
    if len(sys.argv) != 1:
        raise ValueError('The normal-path runner takes its explicit workflow inputs from the environment')
    environment = dict(os.environ)
    if (environment.get('GITHUB_ACTIONS') != 'true' or environment.get('RUNNER_ENVIRONMENT') != 'github-hosted' or
            environment.get('GITHUB_REPOSITORY') != 'burdettadam/darling' or os.getuid() == 0 or
            environment.get('DARLING_ROOT') != '/usr/libexec/darling' or environment.get('DARLING_PREFIX') != '/usr'):
        raise ValueError('Normal-path execution requires the ordinary user on the public disposable hosted runner')
    for name in (*SUDO_ENVIRONMENT, 'GITHUB_SHA', 'GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT', 'GITHUB_OUTPUT'):
        if not environment.get(name):
            raise ValueError(name + ' is required')
    source = environment['GITHUB_SHA']
    run_id = environment['GITHUB_RUN_ID'] + ':' + environment['GITHUB_RUN_ATTEMPT']
    if not re.fullmatch('[a-f0-9]{40}', source) or not re.fullmatch(r'[0-9]+:[0-9]+', run_id):
        raise ValueError('Expected the full candidate SHA and GitHub run:attempt')
    work = Path(environment['SUDO_DARLING_EXPERIMENT'])
    if (not work.is_absolute() or work.resolve() != work or Path(environment['RUNNER_TEMP']).resolve() not in work.parents or
            Path(environment['DARLING_SRC']).resolve() / 'tools/upstream-sudo' != RECIPE):
        raise ValueError('Normal-path inputs must belong to the same canonical experiment and source')
    os.umask(0o077)
    prerequisites = acceptance.collect(work, source, run_id)
    runner = Runner(work, source, run_id, environment)
    write_json(runner.phase / 'results/prerequisites.json', prerequisites)
    missing = [gate['gate'] for gate in results.required_prerequisites(prerequisites) if gate['status'] != 'passed']
    if prerequisites['receipt']['status'] != 'passed' or missing:
        runner.save_events()
        write_json(runner.phase / 'results/report.json', {'format': 1, 'kind': 'normal-path-runtime-results',
            'source': source, 'run_id': run_id, 'status': 'blocked', 'restoration': 'not-started',
            'runtime_inputs_sha256': prerequisites['receipt'].get('sha256'), 'problems': missing,
            'guest_execution': False, 'installation_changed': False})
        for name in ('delivery-runtime', 'delivery-restoration'):
            (work / 'results' / (name + '.status')).write_text('blocked\n')
        print('Normal-path phase blocked by: ' + ', '.join(missing), flush=True)
        return 1
    for name in ('delivery-runtime', 'delivery-restoration'):
        (work / 'results' / (name + '.status')).write_text('not-run\n')
    try:
        runner.execute()
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as error:
        runner.failures.append(str(error))
        print(str(error), file=sys.stderr, flush=True)
    finally:
        try:
            runner.cleanup()
        except (OSError, ValueError, RuntimeError, KeyError, TypeError) as error:
            runner.failures.append('Cleanup: ' + str(error))
            runner.execution['cleanup_success'] = False
            runner.save_events()
            print('Cleanup: ' + str(error), file=sys.stderr, flush=True)
    try:
        report, junit = results.produce(work, source, run_id)
        if runner.failures:
            report['status'] = 'failed'
            report['problems'].extend(runner.failures)
        ET.ElementTree(junit).write(runner.phase / 'results/ctest.xml', encoding='unicode')
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError) as error:
        report = {'format': 1, 'kind': 'normal-path-runtime-results', 'source': source, 'run_id': run_id,
            'status': 'failed', 'restoration': 'failed', 'problems': [str(error), *runner.failures]}
    write_json(runner.phase / 'results/report.json', report)
    status = 0 if report['status'] == 'passed' else 1
    (work / 'results/delivery-runtime.status').write_text(str(status) + '\n')
    (work / 'results/delivery-restoration.status').write_text('0\n' if report['restoration'] == 'passed' else '1\n')
    print('Normal-path qualification: ' + report['status'], flush=True)
    return status


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(str(error))
