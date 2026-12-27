#!/usr/bin/env python3
"""Host controls for the ordinary fork diagnostic, never guest evidence."""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import runpy
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
api = runpy.run_path(str(HERE / 'run.py'))
validate = api['validate']
validate_indexed = api['validate_indexed']
report = runpy.run_path(str(HERE / 'failure.py'))['report']
BOOT = {'exit_code': 0, 'process_reaped': True}
DIGEST = 'e' * 64
ROWS = ['FORK_BOOT 7.3.7-070307-generic', 'FORK_IMAGES ' + DIGEST, 'FORK_IDENTITY_COMPLETE',
        *['FORK_WAIT %d %d' % (i, 100 + i) for i in range(1, 33)],
        'FORK_OVERLAP_COMPLETE', 'FORK_SHUTDOWN_COMPLETE', 'FORK_DONE 0',
        '[   6.000] reboot: Power down']


def serial(rows):
    return ('\r\n'.join(rows) + '\r\n').encode()


class ForkTest(unittest.TestCase):
    def test_interrupted_wait_output_precedes_service_checks(self):
        interrupted = ROWS[:3 + 28] + ['echo: write error: Interrupted system call', 'FORK_DONE 1']
        with self.assertRaisesRegex(ValueError, 'fork overlap incomplete.*28/32 waits reported'):
            validate(BOOT, serial(interrupted), DIGEST, prefix=True)

    def test_refusal_requires_matching_launcher_and_guest_exits(self):
        # Exercise the real wrapper, including its normalization of launcher exits.
        with tempfile.TemporaryDirectory() as directory:
            launcher = Path(directory) / 'launcher'
            launcher.write_text(r"""#!/bin/sh
if [ -n "$EXTRA" ]; then echo "$EXTRA"; fi
echo 'sudo: expected refusal'
if [ "$RECORD" != missing ]; then
    echo "$RECORD" >"${6#/Volumes/SystemRoot}"
fi
exit "$RESULT"
""")
            launcher.chmod(0o755)
            def run(status, record, exact, extra=''):
                with self.subTest(status=status, record=record, exact=exact, extra=extra):
                    result = subprocess.run(['/bin/sh', '-ec', """
                        . ./expected-refusal.sh
                        guest() { /bin/sh ../contracts/run-contract.sh "$@"; }
                        log=$1/log launcher=$1/launcher
                        shift
                        expected_refusal "$@" "$log" 'sudo: expected refusal' "$launcher" -V
                    """, 'sh', directory, *(['--exact'] if exact else [])], cwd=HERE, capture_output=True,
                        env=dict(os.environ, RESULT=str(status), RECORD=record, EXTRA=extra))
                    passed = (status, record) == (1, '1') and not extra
                    self.assertEqual(result.returncode, 0 if passed else 1, result.stdout + result.stderr)

            for status, record in [(1, '1'), (124, '1'), (2, '1'), (1, 'missing'), (1, '0'), (0, '1')]:
                for exact in (False, True):
                    run(status, record, exact)
            run(1, '1', True, 'sudo: /etc/sudo.conf is owned by uid 1000, should be 0')
            run(1, '1', True, 'sudo: expected refusal')

    def test_system_recipe_requires_build_inputs_and_both_delivery_statuses(self):
        inspect = api['system_recipe_results']
        cases = runpy.run_path(str(HERE.parent / 'acceptance.py'))['SUDO_RECIPE_CASES']
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            xml = work / 'system-layout/results/ctest.xml'
            xml.parent.mkdir(parents=True)
            (work / 'results').mkdir()
            for phase in ('system-layout', 'delivery-inventory', 'delivery-files'):
                (work / 'results' / (phase + '.status')).write_text('0\n')
            rows = [f'<testcase name="{case}"/>' for case in cases]
            def suite(items):
                xml.write_text('<testsuite>' + ''.join(items) + '</testsuite>')
            suite(rows)
            self.assertEqual(inspect(work)['System layout build']['tests'], len(cases))
            for case in ('upstream_sudo_inputs', 'upstream_sudo_build', 'upstream_sudo_package_isolation'):
                suite([row for row in rows if case not in row])
                with self.assertRaisesRegex(ValueError, 'missing cases'):
                    inspect(work)
            suite(rows)
            (work / 'results/delivery-files.status').write_text('not-run\n')
            with self.assertRaisesRegex(ValueError, 'not-run'):
                inspect(work)

    def test_system_tools_require_matching_install_and_never_replace_the_shim(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, GITHUB_SHA='a' * 40):
            work = Path(directory)
            root = work / 'stage/usr/libexec/darling'
            (root / 'usr/bin').mkdir(parents=True)
            (work / 'stage/trial').mkdir()
            shim = root / 'usr/bin/sudo'
            shim.write_bytes(b'shim')
            source = work / 'sudo-system-stage'
            files = {}
            for name in ('usr/sbin/visudo', 'usr/bin/cvtsudoers', 'usr/bin/sudoreplay',
                         'usr/sbin/sudo_logsrvd', 'usr/sbin/sudo_sendlog', 'usr/libexec/sudo/sudoers.so',
                         'usr/libexec/sudo/audit_json.so', 'usr/libexec/sudo/group_file.so',
                         'usr/libexec/sudo/system_group.so', 'usr/libexec/sudo/libsudo_util.0.dylib',
                         'etc/sudoers.dist', 'usr/bin/sudo'):
                path = source / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(name.encode())
                mode = 0o440 if name == 'etc/sudoers.dist' else 0o755
                if name == 'usr/bin/sudo':
                    mode = 0o4755
                if name.endswith('.so'):
                    mode = 0o644
                path.chmod(mode)
                files[name] = dict(kind='file', mode=mode, sha256=hashlib.sha256(name.encode()).hexdigest())
                for parent in path.relative_to(source).parents:
                    if parent.parts:
                        (source / parent).chmod(0o755)
                        files[str(parent)] = dict(kind='directory', mode=(source / parent).stat().st_mode & 0o7777)
            (source / 'usr/bin/sudoedit').symlink_to('sudo')
            files['usr/bin/sudoedit'] = dict(kind='symlink', mode=0o777, target='sudo')
            alias = 'usr/libexec/sudo/libsudo_util.dylib'
            (source / alias).symlink_to('libsudo_util.0.dylib')
            files[alias] = dict(kind='symlink', mode=0o777, target='libsudo_util.0.dylib')
            inputs = {'darling': {'commit': 'a' * 40}, 'sudo': {'commit': 'd1b48c651cec19fe37d1f0d3299d2283fb0f88e4'}}
            raw = json.dumps(inputs).encode()
            (work / 'logs').mkdir()
            (work / 'logs/delivery-inventory.json').write_text(json.dumps(dict(
                kind='sudo-system-delivery', blockers=[], files=files, source_cohort=inputs,
                build_configuration=dict(inputs_sha256=hashlib.sha256(raw).hexdigest()),
                guest_execution=False, replacement_qualified=False)))
            install = api['install_system_tools']
            (work / 'runtime-inputs.json').write_bytes(raw + b' ')
            with self.assertRaisesRegex(ValueError, 'different build'):
                install(work)
            (work / 'runtime-inputs.json').write_bytes(raw)
            with self.assertRaisesRegex(ValueError, 'command metadata'):
                api['stage_system_command'](work, {**files, 'usr/bin/sudoedit': dict(kind='symlink', mode=0o777, target='/usr/bin/sudo')})
            (root / alias).parent.mkdir(parents=True)
            (root / alias).symlink_to('missing')
            with self.assertRaisesRegex(ValueError, 'occupied utility library link'):
                install(work)
            self.assertEqual(os.readlink(root / alias), 'missing')
            self.assertFalse((root / 'usr/sbin/visudo').exists())
            (root / alias).unlink()
            (root / alias).parent.rmdir()
            (root / 'usr/libexec').chmod(0o700)
            previous = os.umask(0o077)
            try:
                installed, digest = install(work)
            finally:
                os.umask(previous)
            self.assertEqual((root / 'usr/libexec').stat().st_mode & 0o7777, 0o700)
            self.assertEqual((root / 'usr/libexec/sudo').stat().st_mode & 0o7777, 0o755)
            self.assertEqual(os.readlink(root / alias), 'libsudo_util.0.dylib')
            self.assertEqual((root / alias).read_bytes(), b'usr/libexec/sudo/libsudo_util.0.dylib')
            candidate = work / 'stage/trial/system-command'
            self.assertEqual(digest, files['usr/bin/sudo']['sha256'])
            self.assertEqual((candidate / 'sudo').stat().st_mode & 0o7777, 0o755)
            self.assertEqual(os.readlink(candidate / 'sudoedit'), 'sudo')
            self.assertEqual((candidate / 'sudoedit').read_bytes(), b'usr/bin/sudo')
            self.assertEqual(set(installed), {name for name in files if files[name]['kind'] == 'file'} - {'usr/bin/sudo'})
            self.assertEqual(shim.read_bytes(), b'shim')
            self.assertEqual((root / 'usr/libexec/sudo/sudoers.so').stat().st_mode & 0o7777, 0o644)
            self.assertFalse((root / 'etc').exists())
            self.assertEqual((work / 'stage/trial/system-policy.dist').read_bytes(), b'etc/sudoers.dist')
            (root / alias).unlink()
            with self.assertRaisesRegex(ValueError, 'occupied destination'):
                install(work)

    def test_xar_and_fork_require_the_same_complete_signed_package(self):
        xar = runpy.run_path(str(HERE.parents[2] / 'src/libarchive-xar/sudo-stage.py'))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tree = root / 'installed-stage'
            package = tree / 'opt/sudo-upstream'
            (package / 'bin').mkdir(parents=True)
            receipt = root / 'sudo-build/signing-manifest.json'
            receipt.parent.mkdir()
            images = []
            for name in ['sudo', *map(str, range(12))]:
                path = package / 'bin' / name
                data = b'\xcf\xfa\xed\xfe' + name.encode()
                path.write_bytes(data)
                images.append({'path': path.relative_to(tree).as_posix(),
                               'sha256': hashlib.sha256(data).hexdigest()})
            (package / 'bin/sudoedit').symlink_to('sudo')

            def check(entries, valid=False):
                receipt.write_text(json.dumps({'images': entries}))
                for verify in (lambda: api['verify_signed_package'](package, receipt),
                               lambda: xar['check_images'](root, tree, xar['inventory'](tree))):
                    if valid:
                        self.assertEqual(verify(), 13)
                    else:
                        with self.assertRaisesRegex(ValueError, 'signed sudo build'):
                            verify()

            check(images, valid=True)
            check(images[:-1])
            check(images[:-1] + [images[0]])
            last = tree / images[-1]['path']
            original = last.read_bytes()
            last.unlink()
            check(images[:-1])
            last.write_bytes(original + b'changed')
            check(images)
            last.write_bytes(original)
            (package / 'bin/sudo').rename(package / 'bin/other')
            check([dict(images[0], path='opt/sudo-upstream/bin/other'), *images[1:]])

    def test_object_package_is_independent_of_sudo(self):
        # Exercise dispatch without running a guest installer on the host.
        source = (HERE / 'package.sh').read_text()
        source = source[:source.index('install_payload() (')] + """
install_payload() { echo "$1"; }
""" + source[source.index('object=org.darling.project.cli-install'):]
        source = source[:source.index('link_object() (')] + """
link_object() { echo "$prefix"; }
""" + source[source.index('\n)', source.index('link_object() (')) + 2:]
        source = source.replace('/usr/bin/cmp ', 'true ')

        def run(*args):
            return subprocess.run(['/bin/sh', '-c', source, 'package', *args],
                                  text=True, capture_output=True)

        prefix = '/guest with spaces'
        result = run('verify', 'object', prefix)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), ['org.darling.project.cli-install', prefix])
        result = run('verify')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [
            'org.darling.project.cli-install', 'org.darling.project.sudo-ordinary',
            'FORK_PACKAGE_verify', '/trial/home/prefix'])
        for args in [('remove', 'object', prefix), ('verify', 'object'),
                     ('verify', 'object', 'relative'), ('verify', 'unknown')]:
            self.assertEqual(run(*args).returncode, 64)

    def test_package_prefix_preserves_existing_inputs(self):
        source = (HERE / 'check.sh').read_text()
        start = source.index('prepare_package_prefix() (')
        helper = source[start:source.index('\n)', start) + 2]
        script = helper + '\nlauncher() { exit 42; }\nprepare_package_prefix "$1" launcher'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lower = root / 'private/etc/pam.d'
            lower.mkdir(parents=True)
            prefix = root / 'prefix'

            def prepare():
                return subprocess.run(['/bin/sh', '-ec', script, 'test', root],
                                      env=dict(os.environ, DPREFIX=str(prefix))).returncode

            lower.chmod(0o755)
            self.assertEqual(prepare(), 0)  # Normal cold start stays untouched.
            self.assertFalse(prefix.exists())
            lower.chmod(0o555)
            self.assertEqual(prepare(), 42)  # Only the fresh case reaches the launcher.
            prefix.symlink_to('absent')
            self.assertEqual(prepare(), 1)
            self.assertTrue(prefix.is_symlink())
            prefix.unlink()
            lower.chmod(0o755)
            (lower / 'sudo').symlink_to('absent')
            lower.chmod(0o555)
            try:
                self.assertEqual(prepare(), 1)
                self.assertTrue((lower / 'sudo').is_symlink())
                self.assertFalse(prefix.exists())
            finally:
                lower.chmod(0o755)

    def test_entry_probe_preserves_launcher_failure_after_output(self):
        source = (HERE / 'prefix.sh').read_text()
        probe = source[source.index('entry_probe() ('):source.index('\n)', source.index('entry_probe() (')) + 2]
        with tempfile.TemporaryDirectory() as directory:
            for route in ('DIRECT', 'SHELL'):
                for status in (0, 23):
                    script = probe + """
launch() { echo 'ENTRY_PROGRAM 1'; echo 'launcher detail' >&2; return "$1"; }
entry_probe "$1" launch "$2" || exit $?
"""
                    result = subprocess.run(['/bin/sh', '-ec', script, 'test', route, str(status)],
                                            env=dict(os.environ, HOME=directory), capture_output=True)
                    self.assertEqual(result.returncode, status)
                    self.assertEqual(result.stdout.decode(), f'ENTRY_{route} 1\n' +
                                     ('launcher detail\n' if status else ''))

    def test_entry_history_reports_observations_without_assuming_clean_exec(self):
        rows = ['ENTRY_SETUP 0111', 'ENTRY_DIRECT 1', 'ENTRY_SHELL 0']
        report = {}
        self.assertTrue(api['record_entry_history'](report, serial(rows)))
        self.assertEqual(report['ordinary_issetugid'], {
            'before_ids': 0, 'after_ids': 1, 'before_fork': 1, 'child_before_exec': 1,
            'direct_entry': 1, 'shell_entry': 0})
        for bad in (rows[1:], rows + rows, rows[::-1], ['ENTRY_SETUP 01?1', *rows[1:]]):
            report = {}
            self.assertFalse(api['record_entry_history'](report, serial(bad)))
            self.assertNotIn('ordinary_issetugid', report)

    def test_interrupted_launch_retains_only_observed_state(self):
        report = {'status': 'failed'}
        raw = serial(['ENTRY_SETUP 0111', 'ENTRY_DIRECT 1', 'FAIL: shell exit', 'x' * 33000])
        self.assertFalse(api['record_entry_history'](report, raw))
        self.assertEqual(report['ordinary_issetugid'], {
            'before_ids': 0, 'after_ids': 1, 'before_fork': 1, 'child_before_exec': 1,
            'direct_entry': 1})
        self.assertEqual(report['status'], 'failed')

    def test_killed_boot_retains_bounded_evidence_only_after_reap(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'serial.log'
            raw = serial(['ENTRY_SETUP 0111', 'ENTRY_DIRECT 1', 'x' * 33000])
            path.write_bytes(raw)
            report = {'status': 'failed', 'profile': 'fork'}
            boot = dict(label=api['ORDINARY_BOOT'], killed=True, process_reaped=True)
            retain = api['retain_interrupted_boot']
            for ignored in (dict(boot, process_reaped=False), dict(boot, killed=False),
                            dict(boot, label='boot indexed ordinary CLI guest')):
                retain(report, [ignored], path)
                self.assertEqual(report, {'status': 'failed', 'profile': 'fork'})
            retain(report, [boot], path)
            self.assertEqual(report['serial_sha256'], hashlib.sha256(raw).hexdigest())
            self.assertEqual(report['ordinary_issetugid']['direct_entry'], 1)
            self.assertNotIn('shell_entry', report['ordinary_issetugid'])
            self.assertEqual(report['status'], 'failed')
            with path.open('wb') as stream:
                stream.truncate(api['vm'].shared.MAX_SERIAL + 1)
            failed = {'profile': 'fork', 'status': 'failed'}
            retain(failed, [boot], path)
            self.assertTrue(failed['serial_unavailable'])
            self.assertNotIn('serial_sha256', failed)

    def test_interrupted_indexed_boot_preserves_first_guest_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / 'serial.log'
            second = Path(directory) / 'indexed-serial.log'
            raw = serial(['INDEXED_MIRROR_READY', 'ENTRY_SETUP 0111'])
            second.write_bytes(raw)
            report = {'status': 'failed', 'profile': 'fork', 'serial_sha256': 'original'}
            boot = dict(label=api['INDEXED_BOOT'], killed=True, process_reaped=True)
            retain = api['retain_interrupted_boot']
            retain(report, [dict(boot, process_reaped=False)], first, second)
            self.assertNotIn('indexed_serial_sha256', report)
            retain(report, [boot], first, second)
            self.assertEqual(report, dict(status='failed', profile='fork', serial_sha256='original',
                                          indexed_qemu_killed=True, indexed_qemu_process_reaped=True,
                                          indexed_serial_sha256=hashlib.sha256(raw).hexdigest()))

    def test_indexed_guest_requires_mount_and_both_phases(self):
        mount = ('38 2 0:30 / /trial/home/prefix/opt/darling-ownership-contracts rw,relatime '
                 '- overlay overlay rw,lowerdir=/mnt/lo,upperdir=/mnt/upper,workdir=/mnt/work,index=on')
        lower = '49 2 7:0 /lo /mnt/lo ro,relatime - ext4 /dev/loop0 rw'
        records = ['INDEXED_BOOT 7.3.7-070307-generic', 'INDEXED_RUNTIME_INITIAL', 'INDEXED_REFRESH_RETAINED', 'INDEXED_WARM_STOPPED',
                   lower, 'INDEXED_LOWER_READONLY initial',
                   'INDEXED_MIRROR_RETRIED', 'INDEXED_OVERLAY_RESUMED', 'INDEXED_MIRROR_READY']
        for phase in ('prepare', 'verify'):
            if phase == 'verify':
                records.extend(['INDEXED_PREPARE_STOPPED', 'INDEXED_UNMOUNTED prepare',
                                lower, 'INDEXED_LOWER_READONLY prepare', 'INDEXED_RESUME_AFTER_COPY_UP', 'INDEXED_LAYER_CHECK prepare', mount, 'INDEXED_RESUMED_STAT'])
            records.append('INDEXED_SYSTEM_TOOLS ' + phase)
            records.append('INDEXED_SYSTEM_BUNDLES ' + phase)
            if phase == 'verify':
                records.extend(['PASS direct exec preserved opposite SIGTTIN and SIGTTOU dispositions',
                                 'PASS sudo parent received PID, E2BIG, direct and retry exits, and detected monitor EOF'])
            records.append('INDEXED_SYSTEM_XAR_REFUSAL ' + phase)
            records.extend(['INDEXED_RETAINED_CONFIG ' + phase, 'INDEXED_SYSTEM_PACKAGE ' + phase])
            if phase == 'verify':
                records.append('INDEXED_SYSTEM_PBZX_UPGRADE')
                for action in ('upgrade', 'restore', 'remove', 'reinstall', 'reject'):
                    if action == 'reject':
                        records.append('INDEXED_JOURNAL_REMOVAL_REFUSED')
                    records.extend(['INDEXED_RETAINED_CONFIG ' + action, 'INDEXED_SYSTEM_PACKAGE ' + action])
            records.extend([f'PARENT_VIEW {phase} 0:0:40777 /opt/darling-ownership-contracts/links',
                            f'PARENT_VIEW {phase} 1000:1000:40777 /opt/darling-ownership-contracts/control/links',
                            f'PARENT_VIEW {phase} 1000:1000:40750 /opt/darling-ownership-contracts/control/retry/nested',
                            f'PARENT_VIEW {phase} 0:0:40777 /opt/darling-ownership-contracts/fresh/links',
                            f'PARENT_VIEW {phase} 0:0:40777 /opt/darling-ownership-contracts/resume/links'])
            for case in ('persistence', 'copy-up', 'copy-up-links', 'fresh-links', 'resumed-links'):
                records.append('OWNERSHIP_PERSISTENCE_RESULT case=%s phase=%s checks=13 failures=0' %
                               (case, phase))
        complete = serial([*records[:9], mount, 'INDEXED_REFRESH_RETRIED', 'INDEXED_ATTACHED_STAT', *records[9:],
                           'INDEXED_RUNTIME_FINAL', 'INDEXED_PROBES_DONE', 'INDEXED_UNMOUNTED verify',
                           lower, 'INDEXED_LOWER_READONLY verify', 'INDEXED_LAYER_CHECK verify', 'INDEXED_FRESH_PARENT', 'INDEXED_RESUMED_PARENT', 'INDEXED_POLICY_BACKING',
                           'INDEXED_SYSTEM_STATE_BACKING', 'INDEXED_ORDINARY_EDIT', 'INDEXED_PRIVATE_BACKING', 'INDEXED_DONE 0',
                           '[ 37.000] reboot: Power down'])
        # A rejected upgrade stopped the guest before the verify-phase stat.
        # QEMU still powered down normally and returned zero.
        prefix = complete.split(b'INDEXED_JOURNAL_REMOVAL_REFUSED', 1)[0]
        stopped = prefix + b'Guest exit record: 1\r\nINDEXED_DONE 1\r\n[ 15.0] reboot: Power down\r\n'
        with self.assertRaisesRegex(ValueError, 'guest exited 1 before INDEXED_JOURNAL_REMOVAL_REFUSED'):
            validate_indexed(BOOT, stopped)
        for broken in (prefix, complete + b'INDEXED_DONE 1\r\n',
                       prefix + b'INDEXED_DONE 256', prefix + b'INDEXED_DONE 1 trailing',
                       b'INDEXED_DONE 0\r\n' + prefix):
            with self.assertRaisesRegex(ValueError, 'indexed guest exit record'):
                validate_indexed(BOOT, broken)
        with self.assertRaisesRegex(ValueError, 'expected indexed guest marker'):
            validate_indexed(BOOT, stopped.replace(b'INDEXED_DONE 1', b'INDEXED_DONE 0'))
        views = validate_indexed(BOOT, complete)
        self.assertEqual(views['prepare'], {'links': [0, 0], 'control/links': [1000, 1000],
                                           'control/retry/nested': [1000, 1000], 'fresh/links': [0, 0], 'resume/links': [0, 0]})
        for changed in (complete.replace(lower.encode(), lower.replace(' ro,', ' rw,').encode(), 1),
                        complete.replace(lower.encode(), lower.replace('/lo /mnt/lo', '/wrong /mnt/lo').encode(), 1),
                        complete.replace(lower.encode(), lower.replace('49 2', '50 2').encode(), 1),
                        complete.replace(lower.encode(), lower.replace('ro,relatime -', 'ro,relatime shared:7 -').encode(), 1),
                        complete.replace(lower.encode(), b'', 1),
                        complete.replace(b'INDEXED_LOWER_READONLY verify', b'INDEXED_LOWER_READONLY prepare'),
                        complete.replace(lower.encode(), lower.encode() + b'\r\n' + lower.encode(), 1),
                        complete.replace(lower.encode() + b'\r\nINDEXED_LOWER_READONLY initial',
                                         b'INDEXED_LOWER_READONLY initial\r\n' + lower.encode()),
                        complete.replace(b'index=on', b'index=off'),
                        complete.replace(b'index=on', b'index=on,index=off'),
                        complete.replace(b'index=on', b'index=only'),
                        complete.replace(b'lowerdir=/mnt/lo', b'lowerdir=/mnt/lo-old'),
                        complete.replace(b'upperdir=/mnt/upper', b'upperdir=/mnt/upper:extra'),
                        complete.replace(b'workdir=/mnt/work', b'workdir=/mnt/other'),
                        complete.replace(b'INDEXED_MIRROR_READY\r\n' + mount.encode(),
                                         mount.encode() + b'\r\nINDEXED_MIRROR_READY'),
                        complete.replace(b'INDEXED_MIRROR_READY', b''),
                        complete.replace(b'INDEXED_ATTACHED_STAT', b''),
                        complete.replace(b'INDEXED_PREPARE_STOPPED', b''),
                        complete.replace(b'INDEXED_UNMOUNTED prepare', b''),
                        complete.replace(b'INDEXED_RESUME_AFTER_COPY_UP', b''),
                        complete.replace(b'index=on', b'index=on,xino=on', 1),
                        complete.replace(b'INDEXED_LAYER_CHECK verify', b''),
                        complete.replace(b'INDEXED_LAYER_CHECK prepare\r\n' + mount.encode(),
                                         b'INDEXED_LAYER_CHECK prepare'),
                        complete.replace(mount.encode() + b'\r\nINDEXED_RESUMED_STAT',
                                         b'INDEXED_RESUMED_STAT\r\n' + mount.encode()),
                        complete.replace(b'index=on\r\nINDEXED_RESUMED_STAT',
                                         b'index=off\r\nINDEXED_RESUMED_STAT'),
                        complete.replace(b'INDEXED_RESUMED_STAT', b''),
                        complete.replace(b'INDEXED_RESUMED_STAT', b'INDEXED_ATTACHED_STAT'),
                        complete.replace(b'INDEXED_RESUMED_STAT\r\n', b'').replace(
                            b'PARENT_VIEW verify 1000:1000:40750', b'INDEXED_RESUMED_STAT\r\nPARENT_VIEW verify 1000:1000:40750'),
                        complete.replace(b'INDEXED_PRIVATE_BACKING', b''),
                        complete.replace(b'INDEXED_SYSTEM_TOOLS verify', b'INDEXED_SYSTEM_TOOLS prepare'),
                        complete.replace(b'INDEXED_SYSTEM_BUNDLES verify', b''),
                        complete.replace(b'PASS direct exec ', b''),
                        complete.replace(b'E2BIG, direct and retry exits', b'direct exit'),
                        complete.replace(b'PASS sudo parent ', b''),
                        complete.replace(b'INDEXED_SYSTEM_XAR_REFUSAL prepare', b''),
                        complete.replace(b'INDEXED_SYSTEM_PACKAGE restore', b'INDEXED_SYSTEM_PACKAGE upgrade'),
                        complete.replace(b'INDEXED_SYSTEM_PACKAGE verify', b''),
                        complete.replace(b'INDEXED_SYSTEM_PACKAGE remove', b''),
                        complete.replace(b'INDEXED_RETAINED_CONFIG upgrade', b''),
                        complete.replace(b'INDEXED_SYSTEM_PACKAGE reinstall', b''),
                        complete.replace(b'INDEXED_JOURNAL_REMOVAL_REFUSED', b''),
                        complete.replace(b'INDEXED_SYSTEM_PACKAGE reject', b''),
                        complete.replace(b'INDEXED_SYSTEM_PBZX_UPGRADE', b''),
                        complete.replace(b'INDEXED_RETAINED_CONFIG remove', b''),
                        complete.replace(b'INDEXED_REFRESH_RETAINED', b''),
                        complete.replace(b'INDEXED_REFRESH_RETRIED', b''),
                        complete.replace(b'INDEXED_RUNTIME_INITIAL', b''),
                        complete.replace(b'INDEXED_RUNTIME_FINAL', b''),
                        complete.replace(b'INDEXED_SYSTEM_XAR_REFUSAL verify', b'INDEXED_SYSTEM_XAR_REFUSAL prepare'),
                        complete.replace(b'INDEXED_FRESH_PARENT', b''),
                        complete.replace(b'0:0:40777 /opt/darling-ownership-contracts/fresh/links',
                                         b'1000:1000:40777 /opt/darling-ownership-contracts/fresh/links'),
                        complete.replace(b'INDEXED_POLICY_BACKING', b''),
                        complete.replace(b'INDEXED_SYSTEM_STATE_BACKING', b''),
                        complete.replace(b'INDEXED_ORDINARY_EDIT', b''),
                        complete.replace(b'INDEXED_MIRROR_RETRIED', b''),
                        complete.replace(b'INDEXED_OVERLAY_RESUMED', b''),
                        complete.replace(b'0:0:40777 /opt/darling-ownership-contracts/resume/links',
                                         b'1000:1000:40777 /opt/darling-ownership-contracts/resume/links'),
                        complete.replace(b'1000:1000:40750', b'0:0:40750'),
                        complete.replace(b'40750', b'40755', 1),
                        complete.replace(b'PARENT_VIEW verify', b'PARENT_VIEW prepare'),
                        complete.replace(b'1000:1000:', b'0:0:', 1),
                        complete.replace(b' 0:0:', b' 1000:1000:'),
                        complete.replace(b'case=copy-up-links phase=verify', b'case=copy-up phase=verify'),
                        complete.replace(b'checks=13 failures=0', b'checks=13 failures=1', 1),
                        complete.replace(b'INDEXED_DONE 0', b'INDEXED_DONE 1')):
            with self.assertRaises(ValueError):
                validate_indexed(BOOT, changed)

    def test_exact_waits(self):
        self.assertEqual(validate(BOOT, serial(ROWS), DIGEST), list(range(101, 133)))

    def test_missing_duplicate_or_malformed(self):
        for index in range(len(ROWS)):
            with self.subTest(index=index), self.assertRaises(ValueError):
                validate(BOOT, serial(ROWS[:index] + ROWS[index + 1:]), DIGEST)
        for old, new in [('FORK_WAIT 2 102', 'FORK_WAIT 2 101'), ('FORK_WAIT 1 101', 'FORK_WAIT 2 101'),
                         ('FORK_DONE 0', 'FORK_DONE 1'), ('7.3.7', '7.3.8'), (DIGEST, 'a' * 64),
                         ('FORK_BOOT', 'FAIL: wrapper\nFORK_BOOT'), ('FORK_DONE', 'FORK_DONE 0\nFORK_DONE')]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                validate(BOOT, serial(ROWS).replace(old.encode(), new.encode()), DIGEST)

    def test_prefix_requires_restart_and_both_policy_results(self):
        extra = [
            'OWNERSHIP_PERSISTENCE_RESULT case=persistence phase=prepare checks=36 failures=0',
            'FORK_PACKAGE_prepare', 'FORK_SUDO_PACKAGE_prepare', 'FORK_PAM_SERVICE_installed', 'FORK_PREPARE_STOPPED',
            'OWNERSHIP_PERSISTENCE_RESULT case=persistence phase=verify checks=25 failures=0',
            'FORK_UNATTACHED_STAT_REFUSED', 'FORK_NATIVE_OWNER',
            'FORK_PACKAGE_verify', 'FORK_LINKED_automatic', 'FORK_LINKED_explicit',
            'FORK_SUDO_PACKAGE_verify', 'FORK_INSTALLED_COMMAND_STAT',
            'FORK_INSTALLED_SERVICE_STAT', 'FORK_LAUNCHER_PTY_OUTPUT', 'FORK_XAR_CONFIG_ROUNDTRIP',
            'FORK_DESCRIPTOR_proc-info-listfds', 'FORK_DESCRIPTOR_closefrom_test',
            'FORK_TIME_proc-start-cpu-time', 'FORK_TIME_check_starttime',
            'FORK_DARWIN_posix-spawn-exec-complete', 'FORK_DARWIN_mincore-unaligned',
            'FORK_DIRECT_argv', 'FORK_DIRECT_pipe', 'FORK_DIRECT_exit', 'FORK_DIRECT_signal',
            'FORK_DIRECT_signal-pty', 'FORK_DIRECT_pty', 'FORK_DIRECT_pty_exit', 'FORK_TTY_check_ttyname',
            'FORK_VISUDO_EDIT', 'FORK_VISUDO_LOCK_REEDIT',
            'FORK_VISUDO_WRONG_OWNER', 'FORK_VISUDO_WRONG_MODE',
            'FORK_TESTSUDOERS_allowed', 'FORK_TESTSUDOERS_denied', 'FORK_TESTSUDOERS_unmatched',
            'FORK_DIRECTORY checks=21 failures=0', 'FORK_PAM_ACCOUNT checks=18 failures=0',
            'FORK_POLICY_DEPENDENCIES', 'FORK_PLUGIN_EXPORTS audit_json group_file system_group',
            'FORK_POLICY_VALID', 'FORK_POLICY_INVALID', 'FORK_SUDO_REFUSED',
            'FORK_TOOL_cvtsudoers', 'FORK_TOOL_sudoreplay', 'FORK_TOOL_sudo_logsrvd', 'FORK_TOOL_sudo_sendlog',
            'PAM_PTY_ACCOUNTING active=1 close_code=0 retired=1', 'PAM_PTY_SESSION_OK',
            'FORK_ATTRIBUTES_OK', 'FORK_FILE_IDENTITY_OK', 'FORK_OFD_LOCKS_OK', 'FORK_GROUPS_NORMAL_OK',
            'FORK_IPC_payload-trailers-timeouts', 'FORK_IPC_cross-process',
            'FORK_IPC_port-sets', 'FORK_IPC_out-of-line',
            'FORK_PACKAGE_upgrade', 'FORK_SUDO_PACKAGE_upgrade',
            'FORK_PACKAGE_restore', 'FORK_SUDO_PACKAGE_restore',
            'FORK_FORGET_RETAINED_PAYLOAD', 'FORK_PACKAGE_remove', 'FORK_SUDO_PACKAGE_removed', 'FORK_RESTART_STOPPED',
            'FORK_ACCOUNT_lookup', 'FORK_ACCOUNT_groups', 'FORK_ACCOUNT_opendirectory', 'FORK_ACCOUNT_pam-same-user',
            'FORK_ACCOUNT_pam-denied-shell', 'FORK_ACCOUNT_pam-unknown', 'FORK_ACCOUNT_reentrant-concurrent',
            'FORK_ACCOUNT_reentrant-buffers', 'FORK_ACCOUNTS_STOPPED']
        rows = ROWS[:-3] + extra + ROWS[-3:]
        self.assertEqual(validate(BOOT, serial(rows), DIGEST, prefix=True), list(range(101, 133)))
        interrupted = rows[:rows.index('FORK_VISUDO_EDIT')] + ['FORK_DONE 1']
        with self.assertRaisesRegex(ValueError, 'FORK_VISUDO_EDIT$'):
            validate(BOOT, serial(interrupted), DIGEST, prefix=True)
        preserved = serial(rows).replace(b'FORK_PAM_SERVICE_installed', b'FORK_PAM_SERVICE_preserved')
        self.assertEqual(validate(BOOT, preserved, DIGEST, prefix=True), list(range(101, 133)))
        for old, new in (('FORK_PAM_SERVICE_installed', 'FORK_PAM_SERVICE_skipped'),
                         ('FORK_UNATTACHED_STAT_REFUSED', 'FORK_NATIVE_OWNER'),
                         ('FORK_ACCOUNT_pam-denied-shell', 'FORK_ACCOUNT_pam-unknown'),
                         ('FORK_ACCOUNT_reentrant-buffers', 'FORK_ACCOUNTS_STOPPED'),
                         ('FORK_INSTALLED_SERVICE_STAT', 'FORK_INSTALLED_COMMAND_STAT'),
                         ('FORK_XAR_CONFIG_ROUNDTRIP', 'FORK_SUDO_PACKAGE_verify'),
                         ('FORK_DESCRIPTOR_proc-info-listfds', 'FORK_XAR_CONFIG_ROUNDTRIP'),
                         ('FORK_DESCRIPTOR_closefrom_test', 'FORK_DESCRIPTOR_proc-info-listfds'),
                         ('FORK_TIME_proc-start-cpu-time', 'FORK_DESCRIPTOR_closefrom_test'),
                         ('FORK_TIME_check_starttime', 'FORK_TIME_proc-start-cpu-time'),
                         ('FORK_DARWIN_posix-spawn-exec-complete', 'FORK_TIME_check_starttime'),
                         ('FORK_DARWIN_mincore-unaligned', 'FORK_DARWIN_posix-spawn-exec-complete'),
                         ('FORK_TTY_check_ttyname', 'FORK_DIRECT_pty_exit'),
                         ('checks=18', 'checks=17'), ('checks=21', 'checks=20'), ('checks=36', 'checks=30'), ('checks=25', 'checks=19'),
                         ('FORK_IPC_cross-process', 'FORK_IPC_port-sets'),
                         ('FORK_GROUPS_NORMAL_OK', 'FORK_ATTRIBUTES_OK'),
                         ('FORK_TOOL_sudo_sendlog', 'FORK_TOOL_sudo_logsrvd'),
                         ('FORK_VISUDO_LOCK_REEDIT', 'FORK_VISUDO_EDIT'),
                         ('FORK_VISUDO_WRONG_OWNER', 'FORK_VISUDO_WRONG_MODE'),
                         ('FORK_VISUDO_WRONG_MODE', 'FORK_VISUDO_WRONG_OWNER'),
                         ('FORK_TESTSUDOERS_denied', 'FORK_TESTSUDOERS_unmatched'),
                         ('FORK_TESTSUDOERS_allowed', 'FORK_TESTSUDOERS_denied'),
                         ('FORK_VISUDO_EDIT', 'FORK_DIRECT_pty_exit'),
                         ('FORK_PLUGIN_EXPORTS audit_json group_file system_group', 'FORK_PLUGIN_EXPORTS audit_json'),
                         ('FORK_DIRECT_signal', 'FORK_DIRECT_exit'),
                         ('FORK_DIRECT_signal-pty', 'FORK_DIRECT_signal'),
                         ('FORK_DIRECT_pty_exit', 'FORK_DIRECT_pty'),
                         ('FORK_LINKED_explicit', 'FORK_LINKED_automatic'),
                         ('FORK_FORGET_RETAINED_PAYLOAD', ''),
                         ('FORK_PACKAGE_remove', 'FORK_PACKAGE_restore'),
                         ('FORK_PACKAGE_upgrade', 'FORK_PACKAGE_restore'),
                         ('FORK_SUDO_PACKAGE_restore', 'FORK_SUDO_PACKAGE_upgrade'),
                         ('FORK_PACKAGE_verify', 'FORK_PACKAGE_prepare')):
            with self.subTest(old=old), self.assertRaises(ValueError):
                validate(BOOT, serial(rows).replace(old.encode(), new.encode()), DIGEST, prefix=True)
        for field in (b'active=1', b'close_code=0', b'retired=1'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate(BOOT, serial(rows).replace(field, field[:-1] + b'2'), DIGEST, prefix=True)
        for line in extra:
            with self.subTest(line=line), self.assertRaises(ValueError):
                validate(BOOT, serial([r for r in rows if r != line]), DIGEST, prefix=True)
        with self.assertRaises(ValueError):
            validate(BOOT, serial(rows).replace(b'failures=0', b'failures=1'), DIGEST, prefix=True)
        with self.assertRaises(ValueError):
            validate(BOOT, serial(rows), DIGEST)

    def test_failed_qemu(self):
        for change in ({'exit_code': 1}, {'process_reaped': False}):
            with self.assertRaises(ValueError):
                validate(BOOT | change, serial(ROWS), DIGEST)

    def test_complete_failed_build_and_explicit_overflow(self):
        # Parallel make can continue long after another target failed.
        raw = (b'first.cpp:18:2: error: early compiler failure\n::error::literal build output\n'
               + b'other successful compilation\n' * 1800 + b'gmake: *** [Makefile:146: all] Error 2\n')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'build.log'
            path.write_bytes(raw)
            for limit, status in ((len(raw), 0), (16384, 1)):
                with self.subTest(limit=limit):
                    output = io.BytesIO()
                    self.assertEqual(report(path, output, limit), status)
                    body = output.getvalue()
                    token = body.splitlines()[1].removeprefix(b'::stop-commands::')
                    self.assertRegex(token, rb'^[0-9a-f]{32}$')
                    self.assertTrue(body.endswith(b'::' + token + b'::\n::endgroup::\n'))
                    self.assertIn(b'early compiler failure', body)
                    if status:
                        self.assertIn(b'FORK_BUILD_TRUNCATED', body)
                        self.assertNotIn(b'FORK_BUILD_END', body)
                    else:
                        header = f'FORK_BUILD_BEGIN bytes={len(raw)} sha256={hashlib.sha256(raw).hexdigest()}\n'
                        self.assertIn(header.encode() + raw + b'\nFORK_BUILD_END\n', body)

    def test_review_branch_only_accepts_birth_dispatch(self):
        workflow = (HERE.parents[2] / '.github/workflows/managed-exec-validation.yaml').read_text()
        self.assertIn('    branches: [work/sudo-managed-exec, work/sudo-xar-integration, work/disk-image-consolidation]\n', workflow)
        validate_job = workflow.split('\n  validate:\n', 1)[1]
        guard = validate_job.split('    if: >-\n', 1)[1].split('    runs-on:', 1)[0]
        guard = (' '.join(guard.split()).replace('&&', ' and ').replace('||', ' or ')
                 .replace('!cancelled()', 'not cancelled()').replace('needs.selected-route', 'needs.selected_route'))
        branches = ('refs/heads/work/ordinary-birth-integration-20261217',
                    'refs/heads/work/selected-fork-wiring-candidate-20261217')
        xar = 'refs/heads/work/sudo-xar-integration'
        disk = 'refs/heads/work/disk-image-consolidation'
        for ref in (*branches, branches[1] + '-copy', 'refs/heads/work/sudo-managed-exec',
                    xar, xar + '-copy', disk, disk + '-copy'):
            for event in ('push', 'workflow_dispatch'):
                for profile in ('fork', 'birth'):
                    with self.subTest(ref=ref, event=event, profile=profile):
                        expected = ref == 'refs/heads/work/sudo-managed-exec' or (
                            ref in branches and event == 'workflow_dispatch' and profile == 'birth')
                        message = '[ci ordinary-' + profile + ']'
                        if ref == xar and profile == 'fork':
                            message = '[ci managed-exec] [ci xar-qualification]'
                            expected = event == 'push'
                        github = SimpleNamespace(repository='burdettadam/darling', ref=ref, event_name=event,
                            event=SimpleNamespace(repository=SimpleNamespace(private=False),
                                head_commit=SimpleNamespace(message=message)))
                        context = {'__builtins__': {}, 'github': github, 'false': False,
                                   'inputs': SimpleNamespace(profile=profile),
                                   'cancelled': lambda: False,
                                   'needs': SimpleNamespace(selected_route=SimpleNamespace(result='skipped')),
                                   'contains': lambda source, value: value in source}
                        self.assertEqual(eval(guard, context), expected)
                        self.assertEqual(api['admitted'](ref, event, profile), expected)

    def test_fork_account_fixtures_link_shared_posix_group_reader(self):
        build = (HERE / 'build.sh').read_text()
        calls = build.replace('\\\n', ' ').splitlines()
        reader = [row for row in calls if 'credential-boundaries/installed-groups.c' in row]
        self.assertEqual(len(reader), 1)
        for flag in ('-U_DARWIN_C_SOURCE', '-U_DARWIN_UNLIMITED_GETGROUPS', '-c',
                     '"$work/installed-groups.o"'):
            self.assertIn(flag, reader[0])
        for source in ('ordinary-fork/account.c', '{account-contract,account-reentrant'):
            links = [row for row in calls if source in row]
            self.assertEqual(len(links), 1)
            self.assertIn('"$work/installed-groups.o"', links[0])
            self.assertGreater(calls.index(links[0]), calls.index(reader[0]))
        self.assertIn('event-monitor) objects=("$work/installed-groups.o")', build)
        self.assertIn('"$recipe/$probe.c" "${objects[@]}"', build)

    def test_compiled_profiles_require_matching_server_and_xnu(self):
        with tempfile.TemporaryDirectory() as directory:
            build = Path(directory)
            commands = build / 'compile_commands.json'
            for profile in ('fork', 'birth'):
                rows = []
                sources = [('mldr', 'native_fork.c'), ('emulation', 'fork.c'),
                           ('emulation', 'elfcalls_wrapper.c'), ('darlingserver', 'call.cpp')]
                if profile == 'birth':
                    sources.append(('darlingserver', 'native-fork-birth.cpp'))
                else:
                    sources.append(('shellspawn', 'shellspawn.c'))
                for target, name in sources:
                    path = build / f'CMakeFiles/{target}.dir/{name}.o'
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(name.encode())
                    flags = '-DDARLING_TEST_ORDINARY_FORK_OPERATIONS=1' if target == 'emulation' else ''
                    if target == 'shellspawn':
                        flags = '-DDARLING_TEST_SHELLSPAWN_ENTRY=1'
                    if profile == 'birth' and target != 'mldr':
                        flags += ' -DDARLING_TEST_FORK_BIRTH=1'
                    rows.append({'file': name, 'output': str(path.relative_to(build).as_posix()), 'command': flags})
                commands.write_text(json.dumps(rows))
                self.assertEqual(len(api['compiled_profile'](build, profile)), len(sources))
                with self.assertRaises(ValueError):
                    api['compiled_profile'](build, profile, default_fork=True)
                if profile == 'fork':
                    plain = [dict(row, command='') for row in rows]
                    commands.write_text(json.dumps(plain))
                    with self.assertRaisesRegex(ValueError, 'DARLING_TEST_SHELLSPAWN_ENTRY'):
                        api['compiled_profile'](build, profile, default_fork=True)
                    plain[-1] = rows[-1]
                    commands.write_text(json.dumps(plain))
                    self.assertEqual(len(api['compiled_profile'](build, profile, default_fork=True)), len(sources))
                    with self.assertRaisesRegex(ValueError, 'missing ordinary fork object'):
                        api['compiled_profile'](build, profile, default_fork=True, indexed=True)
                    fixture = 'attached-stat-call.cpp'
                    output = f'CMakeFiles/darlingserver.dir/tests/host/{fixture}.o'
                    (build / output).parent.mkdir(parents=True)
                    (build / output).write_bytes(b'fixture')
                    commands.write_text(json.dumps([*plain, dict(file=fixture, output=output, command='')]))
                    with self.assertRaisesRegex(ValueError, 'unexpected private stat fixture'):
                        api['compiled_profile'](build, profile, default_fork=True)
                    indexed = api['compiled_profile'](build, profile, default_fork=True, indexed=True)
                    self.assertEqual(indexed[fixture], hashlib.sha256(b'fixture').hexdigest())
                    plain[1]['command'] = '-DDARLING_TEST_ORDINARY_FORK_OPERATIONS=0'
                    commands.write_text(json.dumps(plain))
                    with self.assertRaises(ValueError):
                        api['compiled_profile'](build, profile, default_fork=True)
                rows[1]['command'] = ''
                commands.write_text(json.dumps(rows))
                with self.assertRaises(ValueError):
                    api['compiled_profile'](build, profile)

    def test_focused_workflow(self):
        workflow = (HERE.parents[2] / '.github/workflows/managed-exec-validation.yaml').read_text()
        self.assertEqual(workflow.count("        if: matrix.profile == 'fork' || matrix.profile == 'birth'\n"), 1)
        self.assertEqual(workflow.count("        if: matrix.profile != 'fork' && matrix.profile != 'birth'\n"), 3)
        self.assertIn("        if: always() && matrix.profile != 'fork' && matrix.profile != 'birth'", workflow)
        self.assertIn('bash tools/upstream-sudo/ordinary-fork/build.sh', workflow)
        self.assertIn("github.event_name == 'workflow_dispatch' && inputs.profile == 'fork' && inputs.default_fork", workflow)
        self.assertIn('DARLING_TEST_ORDINARY_FORK_OPERATIONS:BOOL=OFF', (HERE / 'build.sh').read_text())
        build = (HERE / 'build.sh').read_text()
        for marker in ('fork) birth=OFF ;;', 'birth) birth=ON ;;', 'DARLING_TEST_FORK_BIRTH:BOOL="$birth"',
                       'DARLING_COMPOSEFS_INSTALLATION_ROOT:PATH=', 'DARLING_TEST_PUBLIC_PATH_QUERIES:BOOL=OFF',
                       '-DCOMPONENTS=cli -DDARLING_ARCHS=x86_64', 'trap report_failure EXIT',
                       'ordinary-fork/failure.py', 'DARLING_TEST_ORDINARY_FORK_OPERATIONS:BOOL=ON', 'DARLING_SUDO_PROVIDER:STRING=shim',
                       'DSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION:BOOL=OFF',
                       'cmp "$build/src/startup/mldr/mldr"', 'git rev-parse HEAD:src/external/$module'):
            self.assertIn(marker, build)


if __name__ == '__main__':
    unittest.main()
