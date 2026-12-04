#!/usr/bin/env python3
"""Actual ordinary launch refusals; no simulated successful native receipts."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


class LaunchRefusal(unittest.TestCase):
    def setUp(self):
        self.assertNotEqual(os.getuid(), 0, 'ordinary launch controls require actual nonzero IDs')
        self.temporary = tempfile.TemporaryDirectory(prefix='capture-launch-control-')
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name) / 'not-created'

    def test_controller_refuses_outside_approved_runner_before_writes(self):
        result = subprocess.run([sys.executable, '-I', '-B', str(HERE / 'transition.py'), '--work', str(self.work)],
            env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'}, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 2, result.stderr)
        observed = json.loads(result.stdout)
        self.assertEqual(observed['status'], 'blocked')
        self.assertFalse(observed['native_launched'])
        self.assertFalse(observed['native_capture_observed'])
        self.assertFalse(self.work.exists())

    def test_native_entry_refuses_actual_ordinary_caller_before_input_reads(self):
        result = subprocess.run([sys.executable, '-I', '-B', str(HERE / 'transition.py'), '--native',
            '--checkout', str(ROOT), '--consumer', str(self.work), '--consumer-hash', '0' * 64,
            '--actor-uid', str(os.getuid()), '--actor-gid', str(os.getgid()), '--nonce', 'a' * 32,
            '--source-digest', '0' * 64], capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 1, result.stderr)
        observed = json.loads(result.stdout)
        self.assertIn('actual native root IDs', observed['error'])
        self.assertFalse(observed['native_capture_observed'])
        self.assertFalse(observed['root_fixture_removed'])
        self.assertNotIn('source_files', observed)
        self.assertFalse(self.work.exists())


if __name__ == '__main__':
    unittest.main()
