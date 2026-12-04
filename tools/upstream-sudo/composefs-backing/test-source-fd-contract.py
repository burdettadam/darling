#!/usr/bin/env python3
"""Check refusal evidence, cleanup ownership and unprivileged injection tooling.

Trace and receipt tests use explicit models; they do not mount or qualify a
Composefs image. The isolated strace control only injects an error into an
invalid-descriptor fsconfig call, so it needs no mount privilege.
"""
import copy
import importlib.util
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('composefs_source_fd_contract_tests', HERE / 'source-fd.py')
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)


def trace(name='EINVAL'):
    return (f'31    close(3) = 0\n'
        '31    flock(6, LOCK_SH) = 0\n'
        '31    fsopen("erofs", FSOPEN_CLOEXEC) = 7\n'
        '31    fsconfig(7, FSCONFIG_SET_FLAG, "ro", NULL, 0) = 0\n'
        f'31    fsconfig(7, FSCONFIG_SET_FD, "source", NULL, 6) = -1 {name} (fixture error) (INJECTED)\n'
        '31    close(7) = 0\n'
        '31    close(6) = 0\n'
        '31    close(4) = 0\n'
        '31    close(3) = 0\n').encode()


def profile():
    return {'erofs_source_fd_required': True, 'proc_source_fallback': False,
            'production_activation': False, 'pre_6_15': False, 'rhel9': False,
            'composefs_optional_features': []}


def model():
    value = {'kind': 'darling-composefs-source-fd-refusals', 'status': 'completed',
        'source_fd_contract_joined': True, 'production_startup': False,
        'installed_helper_qualified': False, 'mount_helper_sha256': 'b' * 64,
        'helper_binary_checked_before_after': True, 'digest': 'a' * 64, 'profile': profile(),
        'cases': {}, **api.backing.UNQUALIFIED}
    for name, number in api.CASES.items():
        lock = {'schema': 1, 'ok': True, 'command': 'object-lock', 'digest': value['digest'], 'locked': False}
        target = {'identity': [1, 2], 'mount_id': 3}
        value['cases'][name] = {'name': name, 'status': 'completed', 'injected_errno': number,
            'target_before': copy.deepcopy(target), 'target_after': copy.deepcopy(target),
            'mounts_unchanged': True, 'target_unchanged': True, 'target_empty': True,
            'image_lock_released': True, 'before_lock': copy.deepcopy(lock), 'after_lock': copy.deepcopy(lock),
            'terminal': {'returncode': 2, 'terminal_observed': True},
            'helper': {'protocol': 'DSCM1', 'record': 'DSCM1 ERR ' + str(number) + '\n', 'ok': False, 'errno': number},
            'trace': api.refusal_trace(trace(name), name)}
    return value


class TraceContract(unittest.TestCase):
    def test_three_source_errors_preserve_the_expected_errno_and_close_ownership(self):
        for name, number in api.CASES.items():
            with self.subTest(name=name):
                value = api.refusal_trace(trace(name), name)
                self.assertEqual(value['injected_errno'], number)
                self.assertTrue(value['source_fd_rejection_observed'])
                self.assertTrue(value['image_descriptor_closed'])
                self.assertTrue(value['filesystem_context_closed'])
                self.assertTrue(value['inherited_directories_closed'])
                self.assertFalse(value['proc_path_fallback_observed'])
                self.assertFalse(value['mount_creation_or_attachment_observed'])

    def test_ordinal_without_exact_injected_source_operation_is_refused(self):
        alterations = (
            (b'(INJECTED)', b''),
            (b'-1 EINVAL (fixture error)', b'-1 EIO (fixture error)'),
            (b'FSCONFIG_SET_FD, "source"', b'FSCONFIG_SET_STRING, "source"'),
            (b'FSCONFIG_SET_FD, "source"', b'FSCONFIG_SET_FD, "lowerdir+"'),
            (b'FSCONFIG_SET_FLAG, "ro", NULL, 0) = 0',
             b'FSCONFIG_SET_FLAG, "ro", NULL, 0) = -1 EINVAL (bad) (INJECTED)'),
        )
        for old, new in alterations:
            with self.subTest(old=old, new=new), self.assertRaises(ValueError):
                api.refusal_trace(trace().replace(old, new), 'EINVAL')

    def test_fallback_and_every_mount_creation_or_attachment_operation_are_refused(self):
        extra = (
            'fsconfig(7, FSCONFIG_SET_STRING, "source", "/proc/self/fd/4", 0) = -1 EINVAL (bad)',
            'fsconfig(7, FSCONFIG_CMD_CREATE, NULL, NULL, 0) = 0',
            'fsmount(6, FSMOUNT_CLOEXEC, 0) = 7',
            'move_mount(7, "", AT_FDCWD, "/test", MOVE_MOUNT_F_EMPTY_PATH) = 0',
            'open_tree(7, "", AT_EMPTY_PATH) = 8',
            'mount_setattr(7, "", AT_EMPTY_PATH, {}, 32) = 0',
            'mount("/proc/self/fd/4", "/test", "erofs", MS_RDONLY, NULL) = 0',
        )
        for line in extra:
            raw = trace().replace(b'31    close(7)', ('31    ' + line + '\n31    close(7)').encode())
            with self.subTest(operation=line), self.assertRaises(ValueError):
                api.refusal_trace(raw, 'EINVAL')

    def test_closed_reused_or_cross_process_context_cannot_authorize_the_fault(self):
        raw = trace()
        alternatives = (
            raw.replace(b'31    fsconfig(7, FSCONFIG_SET_FD', b'32    fsconfig(7, FSCONFIG_SET_FD'),
            raw.replace(b'31    fsconfig(7, FSCONFIG_SET_FD', b'31    close(7) = 0\n31    fsconfig(7, FSCONFIG_SET_FD'),
            raw.replace(b'fsopen("erofs"', b'fsopen("overlay"'),
            raw.replace(b'31    fsconfig(7, FSCONFIG_SET_FD',
                b'31    close(7) = 0\n31    fsopen("overlay", FSOPEN_CLOEXEC) = 7\n31    fsconfig(7, FSCONFIG_SET_FD'),
        )
        for altered in alternatives:
            with self.subTest(trace=altered), self.assertRaises(ValueError):
                api.refusal_trace(altered, 'EINVAL')

    def test_rejected_image_needs_a_live_observed_lock_and_both_closes(self):
        raw = trace()
        alternatives = (
            raw.replace(b'31    flock(6, LOCK_SH) = 0\n', b''),
            raw.replace(b'flock(6, LOCK_SH)', b'flock(5, LOCK_SH)'),
            raw.replace(b'31    fsconfig(7, FSCONFIG_SET_FD', b'31    close(6) = 0\n31    fsconfig(7, FSCONFIG_SET_FD'),
            raw.replace(b'31    close(6) = 0\n', b''),
            raw.replace(b'31    close(7) = 0\n', b''),
            raw.replace(b'31    close(6) = 0', b'32    close(6) = 0'),
        )
        for altered in alternatives:
            with self.subTest(trace=altered), self.assertRaises(ValueError):
                api.refusal_trace(altered, 'EINVAL')

    def test_fixed_directory_slots_must_retire_after_the_fault(self):
        raw = trace()
        for descriptor in (3, 4):
            close = ('31    close(' + str(descriptor) + ') = 0\n').encode()
            # Earlier interpreter/adapter closes do not prove that the helper
            # retired its inherited directory ownership after source rejection.
            altered = close + raw[:raw.rfind(close)] + raw[raw.rfind(close) + len(close):]
            with self.subTest(descriptor=descriptor), self.assertRaises(ValueError):
                api.refusal_trace(altered, 'EINVAL')

    def test_unfinished_malformed_oversized_and_extra_fault_traces_are_refused(self):
        for altered in (b'', b'x' * (api.backing.MAX_TRACE + 1), trace() + b'<... fsconfig resumed>) = 0\n',
                trace().replace(b'close(3) = 0', b'close(3) = -1 EIO (bad) (INJECTED)'),
                trace().replace(b'close(7) = 0', b'close(7) = -1 EBADF (bad)')):
            with self.subTest(size=len(altered)), self.assertRaises(ValueError):
                api.refusal_trace(altered, 'EINVAL')


class ReceiptContract(unittest.TestCase):
    def test_complete_modeled_receipt_retains_only_the_component_join(self):
        value = model()
        api.validate_result(value)
        self.assertTrue(value['source_fd_contract_joined'])
        self.assertFalse(value['installed_helper_qualified'])
        self.assertFalse(value['production_startup'])
        self.assertTrue(all(value[key] is False for key in api.backing.UNQUALIFIED))

    def test_profile_requires_literal_strictness_and_disabled_feature_fallbacks(self):
        substitutions = (('erofs_source_fd_required', False), ('erofs_source_fd_required', 1),
            ('proc_source_fallback', True), ('proc_source_fallback', 0), ('pre_6_15', True),
            ('rhel9', True), ('composefs_optional_features', ['pre-6.15']), ('production_activation', True))
        for key, replacement in substitutions:
            value = model()
            value['profile'][key] = replacement
            with self.subTest(key=key, value=replacement), self.assertRaises(ValueError):
                api.validate_result(value)

    def test_success_wrong_errno_missing_case_and_nonterminal_refusal_are_rejected(self):
        for name in api.CASES:
            value = model()
            del value['cases'][name]
            with self.subTest(name=name, field='missing'), self.assertRaises(ValueError):
                api.validate_result(value)
            for field, substitute in (('ok', True), ('errno', None), ('errno', 1), ('protocol', 'DSCM0'), ('record', 'DSCM1 ERR 22\nextra')):
                value = model()
                value['cases'][name]['helper'][field] = substitute
                with self.subTest(name=name, field=field, value=substitute), self.assertRaises(ValueError):
                    api.validate_result(value)
        value = model()
        value['cases']['EINVAL']['terminal']['terminal_observed'] = 1
        with self.assertRaises(ValueError):
            api.validate_result(value)

    def test_success_flags_do_not_replace_syscall_target_or_lock_evidence(self):
        for key in ('mounts_unchanged', 'target_unchanged', 'target_empty', 'image_lock_released'):
            for replacement in (False, 1, None):
                value = model()
                value['cases']['EINVAL'][key] = replacement
                with self.subTest(key=key, value=replacement), self.assertRaises(ValueError):
                    api.validate_result(value)
        for field, substitute in (('locked', True), ('locked', 0), ('digest', 'b' * 64), ('ok', 1)):
            value = model()
            value['cases']['EINVAL']['after_lock'][field] = substitute
            with self.subTest(lock=field, value=substitute), self.assertRaises(ValueError):
                api.validate_result(value)
        value = model()
        value['cases']['EINVAL']['target_after']['mount_id'] += 1
        with self.assertRaises(ValueError):
            api.validate_result(value)
        value = model()
        value['cases']['EINVAL']['trace']['events'][4]['arguments'] = '7, FSCONFIG_SET_FD, "source", NULL, 5'
        with self.assertRaises(ValueError):
            api.validate_result(value)

    def test_any_wider_qualification_or_false_component_join_is_rejected(self):
        for flag in (*api.backing.UNQUALIFIED, 'production_startup', 'installed_helper_qualified'):
            for replacement in (True, 0, None):
                value = model()
                value[flag] = replacement
                with self.subTest(flag=flag, value=replacement), self.assertRaises(ValueError):
                    api.validate_result(value)
        for replacement in (False, 1, None):
            value = model()
            value['source_fd_contract_joined'] = replacement
            with self.subTest(join=replacement), self.assertRaises(ValueError):
                api.validate_result(value)


class CleanupOwnership(unittest.TestCase):
    def test_wrong_helper_bytes_refuse_before_the_first_native_case(self):
        probe = mock.Mock()
        with mock.patch.object(api.backing, 'read_regular', return_value=b'wrong-helper'), \
                mock.patch.object(api, '_case') as case:
            result = api.run_cases(Path('/unused'), probe, Path('/unused/repository'), {'digest': 'a' * 64}, [],
                mount_helper=Path('/unused/helper'), helper_sha256=api.backing.sha256(b'expected-helper'))
        self.assertEqual(result['status'], 'failed')
        self.assertFalse(result['source_fd_contract_joined'])
        self.assertEqual(result['cases'], {})
        case.assert_not_called()
        probe.call.assert_not_called()

    def test_helper_replacement_after_fault_cases_revokes_the_component_join(self):
        probe = mock.Mock()
        probe.call.return_value = profile()
        models = model()['cases']
        def completed(root, probe, repo, digest, name, mounted, result, helper):
            result.update(copy.deepcopy(models[name]))
        with mock.patch.object(api.backing, 'read_regular', side_effect=[b'expected-helper', b'replaced-helper']), \
                mock.patch.object(api, '_case', side_effect=completed) as case:
            result = api.run_cases(Path('/unused'), probe, Path('/unused/repository'), {'digest': 'a' * 64}, [],
                mount_helper=Path('/unused/helper'), helper_sha256=api.backing.sha256(b'expected-helper'))
        self.assertEqual(case.call_count, 3)
        self.assertEqual(result['status'], 'failed')
        self.assertFalse(result['source_fd_contract_joined'])
        self.assertEqual(set(result['cases']), set(api.CASES))
        self.assertNotIn('helper_binary_checked_before_after', result)

    def test_trace_parser_refusal_retains_bounded_diagnostics_after_fixture_removal(self):
        for malformed in (False, True):
            with self.subTest(malformed=malformed), tempfile.TemporaryDirectory() as directory:
                root, mounted = Path(directory), []
                original = model()['cases']['EINVAL']
                probe = mock.Mock()
                probe.call.return_value = original['before_lock']
                record = {'returncode': 2, 'terminal_observed': True,
                          'stdout': original['helper']['record']}
                raw = trace() + (b'unknown trace event\\\"\n' * 1000 if malformed else b'')
                (root / 'source-fd-EINVAL.strace').write_bytes(raw)
                row = {'name': 'EINVAL', 'status': 'failed', 'injected_errno': api.CASES['EINVAL']}
                with mock.patch.object(api, '_target_identity', return_value=original['target_before']), \
                        mock.patch.object(api, '_invoke', return_value=record):
                    if malformed:
                        with self.assertRaisesRegex(ValueError, 'unrecognized event'):
                            api._case(root, probe, root / 'repository', 'a' * 64, 'EINVAL', mounted, row, root / 'mount-helper')
                    else:
                        api._case(root, probe, root / 'repository', 'a' * 64, 'EINVAL', mounted, row, root / 'mount-helper')
                diagnostic = row['trace_diagnostic']
                self.assertEqual(diagnostic['sha256'], api.backing.sha256(raw))
                self.assertEqual(diagnostic['bytes'], len(raw))
                if malformed:
                    self.assertTrue(diagnostic['text_truncated'])
                    self.assertTrue(raw.decode().startswith(diagnostic['text']))
                    self.assertLessEqual(len(api.encoded(diagnostic['text'])), api.MAX_TRACE_DIAGNOSTIC)
                    self.assertIn('unknown trace event', diagnostic['text'])
                    self.assertNotIn('trace', row)
                else:
                    self.assertFalse(diagnostic['text_truncated'])
                    self.assertNotIn('text', diagnostic)
                    self.assertTrue(row['trace']['source_fd_rejection_observed'])
            # The terminal receipt survives after the temporary trace is gone.
            self.assertFalse(root.exists())
            self.assertEqual(row['trace_diagnostic']['sha256'], api.backing.sha256(raw))

    def test_unexpected_attachment_is_owned_before_invalid_response_validation(self):
        with tempfile.TemporaryDirectory() as directory:
            root, mounted = Path(directory), []
            probe = mock.Mock()
            probe.call.return_value = {'locked': False}
            record = {'returncode': 2, 'terminal_observed': True, 'stdout': 'invalid JSON'}
            row = {'name': 'EINVAL', 'status': 'failed', 'injected_errno': api.CASES['EINVAL']}
            with mock.patch.object(api, '_target_identity', side_effect=[
                    {'identity': [1, 2], 'mount_id': 3}, {'identity': [4, 5], 'mount_id': 6}]), \
                    mock.patch.object(api, '_invoke', return_value=record), self.assertRaises(ValueError):
                api._case(root, probe, root / 'repository', 'a' * 64, 'EINVAL', mounted, row, root / 'mount-helper')
            self.assertEqual(mounted, [root / 'source-fd-EINVAL'])
            self.assertEqual(probe.call.call_count, 2)
            self.assertIn('after_lock', row)

    def test_unexpected_attachment_is_owned_even_when_helper_protocol_raises(self):
        with tempfile.TemporaryDirectory() as directory:
            root, mounted = Path(directory), []
            probe = mock.Mock()
            probe.call.return_value = {'locked': False}
            row = {}
            with mock.patch.object(api, '_target_identity', side_effect=[
                    {'identity': [1, 2], 'mount_id': 3}, {'identity': [4, 5], 'mount_id': 6}]), \
                    mock.patch.object(api, '_invoke', side_effect=ValueError('fixture protocol refusal')), \
                    self.assertRaisesRegex(ValueError, 'fixture protocol refusal'):
                api._case(root, probe, root / 'repository', 'a' * 64, 'EINVAL', mounted, row, root / 'mount-helper')
            self.assertEqual(mounted, [root / 'source-fd-EINVAL'])
            self.assertEqual(probe.call.call_count, 2)

    def test_case_failure_retains_evidence_and_revokes_the_aggregate_join(self):
        probe = mock.Mock()
        probe.call.return_value = profile()
        def failed(*args):
            args[-2]['failure_observed'] = True
            raise ValueError('fixture injected refusal validation failed')
        with mock.patch.object(api, '_case', side_effect=failed), \
                mock.patch.object(api.backing, 'read_regular', return_value=b'bound-helper'):
            value = api.run_cases(Path('/unused'), probe, Path('/unused/repository'), {'digest': 'a' * 64}, [],
                mount_helper=Path('/unused/helper'), helper_sha256=api.backing.sha256(b'bound-helper'))
        self.assertEqual(value['status'], 'failed')
        self.assertFalse(value['source_fd_contract_joined'])
        self.assertTrue(value['cases']['EINVAL']['failure_observed'])
        self.assertEqual(set(value['cases']), {'EINVAL'})


class NativeInjectionTooling(unittest.TestCase):
    @unittest.skipUnless(sys.platform == 'linux' and platform.machine() == 'x86_64' and
        Path('/usr/bin/strace').is_file(), 'requires x86-64 Linux strace; no mount privilege is used')
    def test_strace_injects_the_second_fsconfig_and_preserves_the_first(self):
        # x86-64 public Linux syscall ABI: fsconfig is 431. Both context and
        # source descriptors are invalid. Only the second failure is injected;
        # this validates tooling syntax, not EROFS mounting or RAII behavior.
        code = ('import ctypes,json\n'
            'c=ctypes.CDLL(None,use_errno=True); c.syscall.restype=ctypes.c_long\n'
            'out=[]\n'
            'for cmd,key,aux in [(0,b"ro",0),(5,b"source",-1)]:\n'
            ' ctypes.set_errno(0)\n'
            ' result=c.syscall(ctypes.c_long(431),ctypes.c_int(-1),ctypes.c_uint(cmd),'
            'ctypes.c_char_p(key),ctypes.c_void_p(),ctypes.c_int(aux))\n'
            ' out.append([result,ctypes.get_errno()])\n'
            'print(json.dumps(out))\n')
        with tempfile.TemporaryDirectory() as directory:
            for name, number in api.CASES.items():
                path = Path(directory) / name
                command = ['/usr/bin/strace', '--kill-on-exit', '-qq', '-f', '-s', '256', '-e',
                    'trace=fsconfig', '-e', 'inject=fsconfig:error=' + name + ':when=2', '-o', str(path),
                    sys.executable, '-I', '-B', '-c', code]
                result = subprocess.run(command, capture_output=True, timeout=10)
                if result.returncode and b'PTRACE_TRACEME: Operation not permitted' in result.stderr and \
                        not result.stdout and (not path.exists() or not path.stat().st_size):
                    self.skipTest('local ptrace prerequisite denied (PTRACE_TRACEME EPERM); native VM controls remain mandatory')
                result.check_returncode()
                observed = json.loads(result.stdout)
                with self.subTest(name=name):
                    self.assertEqual(observed[1], [-1, number])
                    self.assertEqual(observed[0][0], -1)
                    lines = path.read_text().splitlines()
                    self.assertEqual(len(lines), 2)
                    self.assertNotIn('(INJECTED)', lines[0])
                    self.assertIn('FSCONFIG_SET_FD, "source", NULL, -1', lines[1])
                    self.assertIn('= -1 ' + name + ' ', lines[1])
                    self.assertTrue(lines[1].endswith('(INJECTED)'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
