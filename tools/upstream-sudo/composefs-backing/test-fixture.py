#!/usr/bin/env python3
"""Ordinary parser and authored-input checks; no simulated native success."""
import importlib.util
from pathlib import Path
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('composefs_fixture_checks', HERE / 'run.py')
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


class AuthoredPolicy(unittest.TestCase):
    def test_shared_native_bytes_have_independent_guest_declarations(self):
        a, ca, ea = run.fixture_module.authored(b'inert-test-payload', 'a')
        b, cb, eb = run.fixture_module.authored(b'inert-test-payload', 'b')
        self.assertEqual(ca['data/partial'], cb['data/partial'])
        self.assertEqual(ca['private/config'], cb['private/config'])
        self.assertEqual(ea['private/config']['guest_mode'], '0000')
        self.assertEqual(eb['private/config']['guest_mode'], '0000')
        self.assertNotEqual(ea['private/config']['guest_uid'], eb['private/config']['guest_uid'])
        self.assertEqual(ea['private/config']['native_mode'], eb['private/config']['native_mode'])
        for policy, expected in ((a, ea), (b, eb)):
            row = next(row for row in policy['entries'] if row['path'] == 'private/config')
            self.assertEqual(row['uid'], expected['private/config']['guest_uid'])
            self.assertEqual(policy['regular_aliases'], [['bin/task', 'bin/task-alias']])
            self.assertFalse(policy['runtime_admitted'])
        self.assertEqual(len(ca['data/a-only']), 3 * 1024**2 + 4096)
        self.assertEqual(len(cb['data/b-only']), 128 * 1024)
        self.assertNotIn('data/a-only', cb)
        self.assertNotIn('data/b-only', ca)


class SourceFdTrace(unittest.TestCase):
    def observe(self, lines):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'observation.strace'
            path.write_text('\n'.join(lines) + '\n')
            return run.trace_observation(path)

    def test_overlay_source_and_reused_fd_are_not_erofs_fallback(self):
        observed = self.observe([
            '74  fsopen("erofs", FSOPEN_CLOEXEC) = 5',
            '74  fsconfig(5, FSCONFIG_SET_FD, "source", NULL, 4) = 0',
            '74  close(5) = 0',
            '74  fsopen("overlay", FSOPEN_CLOEXEC) = 5',
            '74  fsconfig(5, FSCONFIG_SET_STRING, "source", "composefs:digest", 0) = 0',
        ])
        self.assertTrue(observed['source_fd_observed'])
        self.assertFalse(observed['proc_path_fallback_observed'])
        self.assertEqual([row['filesystem'] for row in observed['source_options']], ['erofs', 'overlay'])

    def test_proc_path_fallback_is_retained_and_refused(self):
        observed = self.observe([
            '74  fsopen("erofs", FSOPEN_CLOEXEC) = 5',
            '74  fsconfig(5, FSCONFIG_SET_FD, "source", NULL, 4) = -1 EINVAL (Invalid argument)',
            '74  fsconfig(5, FSCONFIG_SET_STRING, "source", "/proc/self/fd/4", 0) = 0',
        ])
        self.assertFalse(observed['source_fd_observed'])
        self.assertTrue(observed['proc_path_fallback_observed'])

    def test_unobserved_context_is_not_source_evidence(self):
        observed = self.observe(['74  fsconfig(5, FSCONFIG_SET_FD, "source", NULL, 4) = 0'])
        self.assertFalse(observed['source_fd_observed'])
        self.assertTrue(observed['unknown_source_contexts'])

    def test_context_from_other_pid_cannot_authorize_source(self):
        observed = self.observe([
            '74  fsopen("erofs", FSOPEN_CLOEXEC) = 5',
            '75  fsconfig(5, FSCONFIG_SET_FD, "source", NULL, 4) = 0',
        ])
        self.assertFalse(observed['source_fd_observed'])

    def test_close_retires_the_observed_context(self):
        observed = self.observe([
            '74  fsopen("erofs", FSOPEN_CLOEXEC) = 5',
            '74  close(5) = 0',
            '74  fsconfig(5, FSCONFIG_SET_FD, "source", NULL, 4) = 0',
        ])
        self.assertFalse(observed['source_fd_observed'])


class NegativeClassification(unittest.TestCase):
    def test_wrong_image_requires_actual_digest_comparison(self):
        a, b = 'a' * 64, 'b' * 64
        self.assertFalse(run.image_selection_refused({'ok': True}, 'different-valid-verity-image', a, b))
        self.assertFalse(run.image_selection_refused({'ok': False, 'error': 'No such file or directory'},
                         'different-valid-verity-image', a, b))
        self.assertFalse(run.image_selection_refused({'ok': False, 'error': 'Permission denied'},
                         'different-valid-verity-image', a, b))
        value = {'ok': False, 'error': 'opening selected image by digest: Verifying fs-verity digest of image ' +
                 a + ': Expected digest ' + a + ' but found ' + b, 'errno': None}
        self.assertTrue(run.image_selection_refused(value, 'different-valid-verity-image', a, b))

    def test_missing_verity_is_not_generic_ioctl_failure(self):
        self.assertTrue(run.object_verity_absent({'ok': False, 'errno': None, 'error':
            'measuring fs-verity: FS_IOC_MEASURE_VERITY: fs-verity is not enabled on file'}))
        for reason in ('Permission denied', 'fs-verity is not supported by filesystem', 'invalid descriptor'):
            self.assertFalse(run.object_verity_absent({'ok': False, 'error': reason, 'errno': None}))

    def test_compaction_keeps_only_exact_duplicate_json(self):
        first = {'ok': True, 'schema': 1, 'command': 'profile'}
        second = {'ok': False, 'schema': 1, 'command': 'mount', 'errno': None, 'error': 'example'}
        result = {'profile': first, 'commands': [
            {'stdout': run.encoded(first).decode('ascii'), 'stderr': ''},
            {'stdout': run.encoded(second).decode('ascii'), 'stderr': ''}]}
        run.compact_command_duplicates(result)
        duplicate, retained = result['commands']
        self.assertEqual(duplicate['stdout_json_at'], ['profile'])
        self.assertEqual(duplicate['stdout_sha256'], run.sha256(run.encoded(first)))
        self.assertNotIn('stdout', duplicate)
        self.assertEqual(retained['stdout'], run.encoded(second).decode('ascii'))


if __name__ == '__main__':
    unittest.main()
