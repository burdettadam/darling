#!/usr/bin/env python3
"""Native fixture and backing-receipt controls; never guest acceptance."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('ownership_backing', ROOT / 'backing.py')
backing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backing)


class HelperImports(unittest.TestCase):
    def test_fixture_directory_does_not_shadow_standard_library_inspect(self):
        # Python 3.14's unittest/argparse import path uses inspect through
        # dataclasses. A fresh interpreter also exposes the collision on older
        # Python versions, independently of unittest's prior imports here.
        result = subprocess.run([sys.executable, '-c',
            "import inspect; assert str(inspect.signature(lambda value: value)) == '(value)'; "
            "import argparse, unittest"], cwd=ROOT, text=True, capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_backing_helper_cli_can_load_its_argument_parser(self):
        result = subprocess.run([sys.executable, str(ROOT / 'backing.py'), '--help'],
            cwd=ROOT, text=True, capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('{snapshot,select-mode,verify}', result.stdout)


class Fixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='ownership-fixture-')
        cls.work = Path(cls.temporary.name)
        cls.work.chmod(0o755)
        cls.binary = cls.work / 'fixture'
        subprocess.run([os.environ.get('CC', 'cc'), '-std=c11', '-Wall', '-Wextra', '-Werror',
                        str(ROOT / 'ownership-persistence.c'), '-o', str(cls.binary)], check=True)
        cls.uid, cls.gid = (65534, 65534) if os.geteuid() == 0 else (os.getuid(), os.getgid())

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.case = Path(tempfile.mkdtemp(dir=self.work))
        if os.geteuid() == 0:
            os.chown(self.case, self.uid, self.gid)
        self.case.chmod(0o755)
        self.root = self.case / 'persistent'
        self.lower = self.case / 'copy-up'
        self.lower.write_bytes(backing.LOWER)
        self.lower.chmod(0o666)
        info = self.lower.stat()
        self.lower_owner = (info.st_uid, info.st_gid)

    def invoke(self, phase, case, passes=True, uid=None):
        def ordinary_child():
            os.setgroups([])
            os.setgid(self.gid)
            os.setuid(self.uid)
        result = subprocess.run([str(self.binary), phase, case, str(self.root), str(self.lower),
            str(self.uid if uid is None else uid), str(self.gid), *map(str, self.lower_owner)],
            text=True, capture_output=True, timeout=5,
            preexec_fn=ordinary_child if os.geteuid() == 0 else None)
        output = result.stdout + result.stderr
        if passes:
            self.assertEqual(result.returncode, 0, output)
            self.assertRegex(output, rf'case={case} phase={phase} checks=[1-9][0-9]* failures=0')
            self.assertNotIn('FAIL:', output)
        else:
            self.assertNotEqual(result.returncode, 0, output)
            self.assertIn('FAIL:', output)
        return result

    def test_real_native_prepare_and_verify(self):
        for case in ('persistence', 'copy-up'):
            self.invoke('prepare', case)
            self.invoke('verify', case)

    def test_missing_preparation_is_not_success(self):
        for case in ('persistence', 'copy-up'):
            self.invoke('verify', case, False)

    def test_wrong_entry_identity_stops_before_mutation(self):
        self.invoke('prepare', 'persistence', False, uid=self.uid + 1)
        self.assertFalse(self.root.exists())

    def test_existing_persistence_root_is_not_overwritten(self):
        self.invoke('prepare', 'persistence')
        self.invoke('prepare', 'persistence', False)
        self.invoke('verify', 'persistence')

    def test_changed_mode_is_detected(self):
        self.invoke('prepare', 'persistence')
        (self.root / 'renamed').chmod(0o600)
        self.invoke('verify', 'persistence', False)

    def test_split_hardlink_identity_is_detected(self):
        self.invoke('prepare', 'persistence')
        alias = self.root / 'alias'
        alias.unlink()
        shutil.copyfile(self.root / 'renamed', alias)
        if os.geteuid() == 0:
            os.chown(alias, self.uid, self.gid)
        alias.chmod(0o440)
        self.invoke('verify', 'persistence', False)

    def test_corrupt_copy_up_bytes_are_detected(self):
        self.invoke('prepare', 'copy-up')
        self.lower.write_bytes(b'wrong bytes\n')
        self.invoke('verify', 'copy-up', False)

    def test_copy_up_does_not_follow_a_symlink(self):
        original = self.lower.with_name('original')
        self.lower.rename(original)
        self.lower.symlink_to(original.name)
        self.invoke('prepare', 'copy-up', False)
        self.assertEqual(original.read_bytes(), backing.LOWER)


class BackingReceipts(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='ownership-backing-')
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.runtime = self.work / 'runtime'
        self.prefix = self.work / 'prefix'
        self.guest = '/opt/ownership/lower'
        self.lower = self.runtime / self.guest.lstrip('/')
        self.upper = self.prefix / self.guest.lstrip('/')
        self.lower.parent.mkdir(parents=True)
        self.upper.parent.mkdir(parents=True)
        self.lower.write_bytes(backing.LOWER)
        self.lower.chmod(0o666)
        (self.prefix / '.darling-fsmode').write_text('overlayfs\n')
        info = self.lower.stat()
        self.owner = (info.st_uid, info.st_gid)
        self.receipt = backing.snapshot(self.runtime, self.guest, expected_owner=self.owner)
        self.selection = backing.select_mode(self.runtime, self.prefix, self.guest,
                                             self.receipt, expected_owner=self.owner)
        self.upper.write_bytes(backing.CHANGED)

    def verify(self):
        return backing.verify(self.runtime, self.prefix, self.guest, self.receipt, self.selection,
                              expected_owner=self.owner)

    def test_distinct_upper_and_unchanged_lower(self):
        value = self.verify()
        self.assertTrue(value['lower_unchanged'])
        self.assertTrue(value['distinct_upper_present'])
        self.assertFalse(value['guest_ownership_qualified'])

    def test_lower_mutation_is_rejected(self):
        self.lower.write_bytes(backing.CHANGED)
        with self.assertRaises(ValueError):
            self.verify()

    def test_lower_inode_replacement_is_rejected(self):
        data = self.lower.read_bytes()
        self.lower.rename(self.lower.with_name('original'))
        self.lower.write_bytes(data)
        self.lower.chmod(0o666)
        with self.assertRaises(ValueError):
            self.verify()

    def test_upper_alias_or_unchanged_content_is_rejected(self):
        self.upper.write_bytes(backing.LOWER)
        with self.assertRaises(ValueError):
            self.verify()
        self.upper.unlink()
        os.link(self.lower, self.upper)
        with self.assertRaises(ValueError):
            self.verify()

    def test_symlink_components_are_rejected(self):
        self.upper.unlink()
        self.upper.symlink_to(self.lower)
        with self.assertRaises(ValueError):
            self.verify()

    def test_copy_mode_or_missing_mode_cannot_claim_copy_up(self):
        mode = self.prefix / '.darling-fsmode'
        mode.write_text('copy\n')
        with self.assertRaises(ValueError):
            self.verify()
        mode.unlink()
        with self.assertRaises(OSError):
            self.verify()

    def test_another_fixture_receipt_is_rejected(self):
        self.receipt['guest'] = '/opt/different/lower'
        with self.assertRaises(ValueError):
            self.verify()

    def test_default_prefix_gets_explicit_selection_before_preparation(self):
        self.upper.unlink()
        mode = self.prefix / '.darling-fsmode'
        mode.unlink()
        result = backing.select_mode(self.runtime, self.prefix, self.guest, self.receipt,
                                     expected_owner=self.owner)
        self.assertEqual(mode.read_text(), 'overlayfs\n')
        self.assertEqual(result['selected_mode'], 'overlayfs')
        self.assertTrue(result['upper_absent_before_preparation'])
        self.assertFalse(result['guest_ownership_qualified'])

    def test_mode_selection_rejects_an_eagerly_copied_upper(self):
        with self.assertRaisesRegex(ValueError, 'absent upper'):
            backing.select_mode(self.runtime, self.prefix, self.guest, self.receipt,
                                expected_owner=self.owner)

    def test_existing_copy_preference_is_preserved_and_rejected(self):
        self.upper.unlink()
        mode = self.prefix / '.darling-fsmode'
        mode.write_text('copy\n')
        with self.assertRaisesRegex(ValueError, 'non-overlay'):
            backing.select_mode(self.runtime, self.prefix, self.guest, self.receipt,
                                expected_owner=self.owner)
        self.assertEqual(mode.read_text(), 'copy\n')

    def test_selection_from_another_prefix_is_rejected(self):
        self.selection['prefix'] = str(self.work / 'other-prefix')
        with self.assertRaises(ValueError):
            self.verify()


class Sequence(unittest.TestCase):
    """Execute the actual shell orchestration with named native test doubles."""
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='ownership-sequence-')
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        for name in ('logs', 'results', 'contracts'):
            (self.work / name).mkdir()
        runner = self.work / 'contracts/run-contract.sh'
        runner.write_text('''#!/bin/bash
set -eu
if [[ $2 == /usr/bin/id ]]; then
    printf 'restart\\n' >>"$EVENTS"
    if [[ -v DARLING_NOOVERLAYFS ]]; then exit 99; fi
    exit "${RESTART_FAILURE:-0}"
fi
printf 'prepare:%s\\n' "$4" >>"$EVENTS"
if [[ $4 == copy-up ]]; then exit "${PREPARE_FAILURE:-0}"; fi
''')
        runner.chmod(0o755)
        source = (ROOT.parent / 'run-privilege-contracts.sh').read_text()
        self.functions = source[source.index('stop_ownership() {'):source.index('\nownership_status=0\n')]
        self.unset = next(line for line in source.splitlines() if line.startswith('unset '))

    def run_sequence(self, **faults):
        script = self.work / 'sequence.sh'
        script.write_text('''#!/bin/bash
set -euo pipefail
work=$1
SUDO_DARLING_EXPERIMENT=$work
contracts=$work/contracts
recipe=$work/recipe
DARLING_ROOT=$work/runtime
DPREFIX=$work/prefix
launcher=/native-test-double
ownership_guest_dir=/opt/ownership
ownership_root=/private/var/tmp/ownership
host_uid=101
host_gid=202
ownership_build_status=0
started=true
backing_calls=0
timeout() { printf 'stop\\n' >>"$EVENTS"; return "${STOP_FAILURE:-0}"; }
assert_stopped() { printf 'survivors\\n' >>"$EVENTS"; return "${SURVIVOR_FAILURE:-0}"; }
python3() {
    if [[ $2 == select-mode ]]; then
        printf 'mode-selection\\n' >>"$EVENTS"
        return "${SELECTION_FAILURE:-0}"
    fi
    printf 'backing\\n' >>"$EVENTS"
    backing_calls=$((backing_calls + 1))
    if (( backing_calls == 1 )); then return "${BACKING_FAILURE:-0}"; fi
}
cmake() { printf 'configure\\n' >>"$EVENTS"; return "${CONFIGURE_FAILURE:-0}"; }
ctest() { printf 'ctest\\n' >>"$EVENTS"; return "${CTEST_FAILURE:-0}"; }
''' + self.unset + '\n' + self.functions + '''
result=0
run_ownership_sequence || result=$?
printf '%s\\n' "$started" >"$work/started"
exit "$result"
''')
        environment = {key: value for key, value in os.environ.items() if not key.endswith('_FAILURE')}
        environment.update({key.upper() + '_FAILURE': str(value) for key, value in faults.items()})
        environment['EVENTS'] = str(self.work / 'events')
        environment['DARLING_NOOVERLAYFS'] = '1'
        result = subprocess.run(['bash', str(script), str(self.work)], text=True,
                                capture_output=True, env=environment, timeout=5)
        self.events = (self.work / 'events').read_text().splitlines()
        self.started = (self.work / 'started').read_text().strip()
        return result

    def test_exact_preparation_stop_restart_verification_order(self):
        result = self.run_sequence()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.events, ['stop', 'survivors', 'mode-selection', 'restart',
            'prepare:persistence', 'prepare:copy-up', 'stop', 'survivors',
            'backing', 'restart', 'configure', 'ctest', 'stop', 'survivors', 'backing'])
        self.assertEqual(self.started, 'false')

    def test_failed_preparation_is_retained_after_later_success(self):
        self.assertNotEqual(self.run_sequence(prepare=1).returncode, 0)
        self.assertIn('ctest', self.events)
        self.assertEqual(self.started, 'false')

    def test_failed_mode_selection_prevents_preparation_and_startup(self):
        self.assertNotEqual(self.run_sequence(selection=1).returncode, 0)
        self.assertNotIn('restart', self.events)
        self.assertNotIn('prepare:persistence', self.events)
        self.assertEqual(self.started, 'false')

    def test_failed_shutdown_prevents_host_prefix_inspection_and_restart(self):
        self.assertNotEqual(self.run_sequence(stop=1).returncode, 0)
        self.assertNotIn('backing', self.events)
        self.assertNotIn('restart', self.events)
        self.assertEqual(self.started, 'true')

    def test_survivors_prevent_restart(self):
        self.assertNotEqual(self.run_sequence(survivor=1).returncode, 0)
        self.assertNotIn('restart', self.events)
        self.assertEqual(self.started, 'true')

    def test_failed_startup_prevents_guest_tests_and_keeps_cleanup_armed(self):
        self.assertNotEqual(self.run_sequence(restart=1).returncode, 0)
        self.assertNotIn('ctest', self.events)
        self.assertEqual(self.started, 'true')

    def test_failed_backing_check_is_not_erased_by_later_success(self):
        self.assertNotEqual(self.run_sequence(backing=1).returncode, 0)
        self.assertEqual(self.events.count('backing'), 2)
        self.assertEqual(self.started, 'false')

    def test_failed_ctest_still_stops_and_preserves_failure(self):
        self.assertNotEqual(self.run_sequence(ctest=8).returncode, 0)
        self.assertEqual(self.events[-3:], ['stop', 'survivors', 'backing'])
        self.assertEqual(self.started, 'false')

    def test_failed_configuration_records_ctest_not_run(self):
        self.assertNotEqual(self.run_sequence(configure=1).returncode, 0)
        self.assertNotIn('ctest', self.events)
        self.assertEqual((self.work / 'results/ownership-ctest.status').read_text(), 'not-run\n')
        self.assertEqual(self.started, 'false')


if __name__ == '__main__':
    unittest.main()
