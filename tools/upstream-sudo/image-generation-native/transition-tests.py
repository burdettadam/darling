#!/usr/bin/env python3
"""Real driver/link and ordinary refusal controls; no synthetic native success."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


class CompilerDriver(unittest.TestCase):
    def test_cpp_driver_alias_links_the_standard_library(self):
        description = importlib.util.spec_from_file_location('capture_transition', HERE / 'transition.py')
        transition = importlib.util.module_from_spec(description)
        description.loader.exec_module(transition)
        compiler = Path(os.environ.get('CXX', '/usr/bin/clang++')).resolve(strict=True)
        with tempfile.TemporaryDirectory(prefix='capture-cxx-control-') as directory:
            root = Path(directory)
            driver = root / 'clang++'
            driver.symlink_to(compiler)
            identity = transition.compiler_identity(driver)
            program = root / 'linked-cxx'
            linked = subprocess.run([identity['path'], '-std=c++17', '-x', 'c++', '-', '-o', str(program)],
                input=b'#include <iostream>\nint main() { std::cout << "cxx-driver\\n"; }\n',
                capture_output=True, timeout=15)
            self.assertEqual(linked.returncode, 0, linked.stderr.decode())
            observed = subprocess.run([str(program)], capture_output=True, check=True, timeout=5)
            self.assertEqual(observed.stdout, b'cxx-driver\n')
            self.assertEqual(identity['resolved_path'], str(compiler))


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
