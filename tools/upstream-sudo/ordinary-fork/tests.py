#!/usr/bin/env python3
"""Host controls for the ordinary fork diagnostic, never guest evidence."""
from pathlib import Path
import runpy
import unittest

HERE = Path(__file__).resolve().parent
validate = runpy.run_path(str(HERE / 'run.py'))['validate']
BOOT = {'exit_code': 0, 'process_reaped': True}
DIGEST = 'e' * 64
ROWS = ['FORK_BOOT 7.3.7-070307-generic', 'FORK_IMAGES ' + DIGEST, 'FORK_IDENTITY_COMPLETE',
        *['FORK_WAIT %d %d' % (i, 100 + i) for i in range(1, 33)],
        'FORK_OVERLAP_COMPLETE', 'FORK_SHUTDOWN_COMPLETE', 'FORK_DONE 0',
        '[   6.000] reboot: Power down']


def serial(rows):
    return ('\r\n'.join(rows) + '\r\n').encode()


class ForkTest(unittest.TestCase):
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

    def test_failed_qemu(self):
        for change in ({'exit_code': 1}, {'process_reaped': False}):
            with self.assertRaises(ValueError):
                validate(BOOT | change, serial(ROWS), DIGEST)

    def test_focused_workflow(self):
        workflow = (HERE.parents[2] / '.github/workflows/managed-exec-validation.yaml').read_text()
        self.assertEqual(workflow.count("        if: matrix.profile == 'fork'\n"), 1)
        self.assertEqual(workflow.count("        if: matrix.profile != 'fork'\n"), 3)
        self.assertIn("        if: always() && matrix.profile != 'fork'", workflow)
        self.assertIn('bash tools/upstream-sudo/ordinary-fork/build.sh', workflow)
        build = (HERE / 'build.sh').read_text()
        for marker in ('DARLING_TEST_ORDINARY_FORK_OPERATIONS:BOOL=ON', 'DARLING_SUDO_PROVIDER:STRING=shim',
                       'DSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION:BOOL=OFF',
                       'cmp "$build/src/startup/mldr/mldr"', 'git rev-parse HEAD:src/external/$module'):
            self.assertIn(marker, build)


if __name__ == '__main__':
    unittest.main()
