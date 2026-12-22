#!/usr/bin/env python3
"""Native driver/control checks, never real account, OD, PAM or guest evidence."""
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
CMAKE, CTEST = sys.argv[1:3] if len(sys.argv) == 3 else (shutil.which('cmake'), shutil.which('ctest'))
CASES = ('lookup', 'groups', 'opendirectory', 'pam-same-user', 'pam-denied-shell', 'pam-unknown',
         'reentrant-concurrent', 'reentrant-buffers')


class Driver(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='ordinary-account-controls-')
        cls.root = Path(cls.temporary.name)
        cls.binary = cls.root / 'account-contract'
        subprocess.run([os.environ.get('CC_FOR_BUILD', 'cc'), '-std=c11', '-Wall', '-Wextra', '-Werror', '-pthread',
            '-DDARLING_ACCOUNT_CONTROL=1', '-DDARLING_PAM_DRIVER_CONTROL=1',
            '-I' + str(ROOT.parent / 'pam-contracts/tests/include'),
            str(ROOT / 'account-contract.c'), str(ROOT / 'account-pam.c'), str(ROOT / 'installed-groups.c'), str(ROOT / 'account-reentrant.c'),
            str(ROOT.parent / 'credential-boundaries/installed-groups.c'),
            str(ROOT / 'tests/backend.c'), '-o', str(cls.binary)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def command(self, case, *extra):
        return [str(self.binary), case, 'darling-sudo-test', 'darling-sudo-test-auth',
                '60010', '60020', '60013', '1001', '1001', *extra]

    def invoke(self, case, control='', passing=False):
        result = subprocess.run(self.command(case), env=dict(os.environ, ACCOUNT_CONTROL=control),
                                text=True, capture_output=True, timeout=5)
        text = result.stdout + result.stderr
        self.assertNotIn('DO_NOT_EMIT', text)
        if passing:
            self.assertEqual(result.returncode, 0, text)
            self.assertRegex(text, rf'ACCOUNT_CONTRACT_RESULT case={case} checks=[1-9][0-9]* failures=0')
            self.assertNotIn('FAIL:', text)
        else:
            self.assertNotEqual(result.returncode, 0, text)
            self.assertIn('FAIL:', text)
        return text

    def test_eight_driver_paths_accept_only_the_controlled_expected_results(self):
        for case in CASES:
            with self.subTest(case=case):
                self.invoke(case, passing=True)

    def test_nonordinary_entry_stops_before_account_calls(self):
        for control in ('root-entry', 'changed-egid'):
            text = self.invoke('pam-same-user', control)
            self.assertNotIn('ACCOUNT_PAM', text)

    def test_installed_groups_are_observed_before_and_after_every_case(self):
        for case in CASES:
            with self.subTest(case=case):
                self.invoke(case, 'installed-group-drift')
                text = self.invoke(case, 'groups-unavailable')
                self.assertNotIn('ACCOUNT_PAM', text)

    def test_public_lookup_errors_mismatch_and_enumeration_loss_or_duplicates_fail(self):
        for control in ('wrong-user-fields', 'uid-lookup-drift', 'lookup-error',
                        'missing-enumeration', 'duplicate-enumeration'):
            with self.subTest(control=control):
                self.invoke('lookup', control)

    def test_group_identity_and_directory_discovery_errors_fail(self):
        for control in ('wrong-group-fields', 'directory-group-drift', 'directory-group-error',
                        'directory-base-only'):
            with self.subTest(control=control):
                self.invoke('groups', control)

    def test_short_buffer_status_and_both_outside_guards_are_required(self):
        for control in ('range-wrong-status', 'range-prefix-write', 'range-suffix-write'):
            with self.subTest(control=control):
                self.invoke('reentrant-buffers', control)

    def test_unspecified_error_record_fields_are_not_examined(self):
        self.invoke('reentrant-buffers', 'range-record-clobber', passing=True)

    def test_reentrant_results_require_caller_storage_and_bounded_public_fields(self):
        for case in ('reentrant-concurrent', 'reentrant-buffers'):
            for control in ('reentrant-foreign-user', 'reentrant-foreign-members',
                            'reentrant-shared-result', 'reentrant-unterminated-user',
                            'reentrant-short-vector', 'reentrant-unaligned-members', 'full-suffix-write'):
                with self.subTest(case=case, control=control):
                    self.invoke(case, control)

    def test_concurrent_lookup_failures_are_aggregated_after_every_worker_joins(self):
        for control in ('wrong-user-fields', 'uid-lookup-drift', 'wrong-group-fields', 'lookup-error'):
            with self.subTest(control=control):
                text = self.invoke('reentrant-concurrent', control)
                self.assertIn('PASS: every created concurrent caller is joined before aggregation', text)
                self.assertIn('PASS: all concurrent rounds complete within the rendezvous deadline', text)
                self.assertLess(len(text.splitlines()), 24)

    def test_directory_failure_cannot_become_a_passing_receipt(self):
        self.invoke('opendirectory', 'od-failure')

    def test_same_user_is_the_actual_current_uid_record_with_consistent_name_lookup(self):
        text = self.invoke('pam-same-user', passing=True)
        self.assertIn('CONTROL_ACCOUNT_TARGET ordinary-caller', text)
        self.assertNotIn('CONTROL_ACCOUNT_TARGET darling-sudo-test-', text)
        for control in ('caller-name-drift', 'uid-lookup-drift'):
            text = self.invoke('pam-same-user', control)
            self.assertNotIn('ACCOUNT_PAM', text)

    def test_pam_setup_backend_conversation_identity_and_teardown_errors_fail(self):
        for control in ('pam-start-error', 'pam-set-error', 'pam-backend-error', 'pam-conversation',
                        'pam-user-drift', 'pam-end-error'):
            for case in ('pam-same-user', 'pam-denied-shell', 'pam-unknown'):
                with self.subTest(case=case, control=control):
                    self.invoke(case, control)

    def test_negative_account_cases_require_a_successful_positive_control_first(self):
        for case in ('pam-denied-shell', 'pam-unknown'):
            text = self.invoke(case, 'positive-rejected')
            self.assertEqual(text.count('CONTROL_ACCOUNT_TARGET '), 1)
            self.assertIn('CONTROL_ACCOUNT_TARGET darling-sudo-test-auth\n', text)
            self.invoke(case, 'wrong-rejection')

    def test_ignored_callback_errors_fail_positive_negative_and_end_transactions(self):
        for phase, cases in (('positive', ('pam-same-user',)),
                             ('negative', ('pam-denied-shell', 'pam-unknown')),
                             ('end', ('pam-same-user',))):
            for case in cases:
                for fault in ('zero-count', 'large-count', 'null-messages', 'null-message',
                              'null-responses', 'unsupported-style'):
                    with self.subTest(phase=phase, case=case, fault=fault):
                        self.invoke(case, 'pam-ignored-' + phase + '-' + fault)

    def test_bad_case_or_invalid_identity_cannot_emit_success(self):
        for position, value in ((1, 'unknown-case'), (2, '../service'), (3, 'host-user'),
                                (4, '0'), (6, '60014'), (7, '0'), (8, '-1')):
            command = self.command('lookup')
            command[position] = value
            result = subprocess.run(command, text=True, capture_output=True, timeout=5)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn('failures=0', result.stdout)

    @unittest.skipUnless(CMAKE and CTEST, 'CMake and CTest are required for discovery controls')
    def test_actual_ctest_registration_discovers_and_executes_all_eight_control_cases(self):
        build = self.root / 'ctest'
        arguments = ['-DGUEST_RUNNER=' + str(shutil.which('env')), '-DACCOUNT_GUEST_BINARY=' + str(self.binary),
            '-DACCOUNT_CALLER_UID=1001', '-DACCOUNT_CALLER_GID=1001',
            '-DACCOUNT_FIXTURE_USER=darling-sudo-test-auth', '-DACCOUNT_FIXTURE_UID=60010',
            '-DACCOUNT_FIXTURE_GID=60020', '-DACCOUNT_UNKNOWN_UID=60013', '-DPAM_SERVICE=darling-sudo-test']
        result = subprocess.run([CMAKE, '-S', str(ROOT), '-B', str(build), *arguments],
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        # -N/-V and a working directory also support the recipe's CMake 3.13 minimum.
        result = subprocess.run([CTEST, '-N', '-V'], cwd=build, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        names = re.findall(r'Test\s+#\d+: (guest-accounts\.[^\n]+)', result.stdout)
        commands = re.findall(r'Test command: ([^\n]+)', result.stdout)
        self.assertEqual(names, ['guest-accounts.' + case for case in CASES])
        self.assertEqual(len(commands), len(CASES))
        for command, case in zip(commands, CASES):
            self.assertEqual(shlex.split(command)[1:], self.command(case))
        result = subprocess.run([CTEST, '-V', '--output-on-failure'], cwd=build,
            env=dict(os.environ, ACCOUNT_CONTROL=''), text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('100% tests passed', result.stdout)
        self.assertEqual(result.stdout.count('Test timeout computed to be: 90'), len(CASES))
        result = subprocess.run([CTEST, '--output-on-failure'], cwd=build,
            env=dict(os.environ, ACCOUNT_CONTROL='root-entry'), text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f'{len(CASES)} tests failed out of {len(CASES)}', result.stdout)

    @unittest.skipUnless(CMAKE, 'CMake is required for configuration controls')
    def test_missing_registration_inputs_fail(self):
        result = subprocess.run([CMAKE, '-S', str(ROOT), '-B', str(self.root / 'missing-inputs')],
                                text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('GUEST_RUNNER is required', result.stdout + result.stderr)


class OpenDirectoryHashComparison(unittest.TestCase):
    def test_native_libc_comparison_matches_exact_string_equality(self):
        # Exercise the real OD comparison wrapper and the selected Libc
        # implementation on synthetic inputs. No account lookup or auth call.
        repo = ROOT.parents[2]
        source_dir = repo / 'src/frameworks/OpenDirectory/CFOpenDirectory/src'
        source = source_dir / 'od_account_verify.h'
        self.assertIn('#include "od_account_verify.h"', (source_dir / 'CFOpenDirectoryLocal.c').read_text())
        libc = repo / 'src/external/libc/string/FreeBSD/timingsafe_bcmp.c'
        function = re.search(r'^static bool constantTimeEquals\([^\n]+\)\n\{\n.*?^\}',
                             source.read_text(), re.MULTILINE | re.DOTALL)
        self.assertIsNotNone(function, 'OD hash comparison wrapper not found')
        with tempfile.TemporaryDirectory(prefix='od-hash-comparison-') as directory:
            work = Path(directory)
            control = work / 'control.c'
            control.write_text(
                '#include <assert.h>\n#include <stdbool.h>\n#include <string.h>\n'
                'int timingsafe_bcmp(const void *, const void *, size_t);\n'
                + function.group(0) + r"""
int main(void) {
    char a[65], b[65];
    for (size_t n = 0; n < sizeof(a); ++n) {
        memset(a, 'a', n);
        a[n] = '\0';
        memcpy(b, a, n + 1);
        assert(constantTimeEquals(a, b));
        for (size_t i = 0; i < n; ++i) {
            b[i] = 'b';
            assert(!constantTimeEquals(a, b));
            assert(!constantTimeEquals(b, a));
            b[i] = 'a';
        }
        if (n) {
            b[n - 1] = '\0';
            assert(!constantTimeEquals(a, b));
            assert(!constantTimeEquals(b, a));
        }
    }
    return 0;
}
""")
            compiler = os.environ.get('CC_FOR_BUILD', 'cc')
            adapter = work / 'timingsafe.o'
            # The selected BSD source uses a source-identification macro
            # absent in Linux cdefs; this supplies only that host build shim.
            subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror',
                            '-D__FBSDID(x)=', '-c', str(libc), '-o', str(adapter)], check=True)
            binary = work / 'control'
            subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror',
                            str(control), str(adapter), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
