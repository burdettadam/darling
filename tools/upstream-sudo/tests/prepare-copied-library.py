#!/usr/bin/env python3
"""Linux integration check in an isolated ordinary-user process namespace."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import delivery as fixtures

RECIPE = fixtures.RECIPE


class CopiedLibrary(unittest.TestCase):
    def test_prepare_refresh_preserves_the_previous_library_and_user_files(self):
        fixture = fixtures.Delivery()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        copy = fixture.root / 'copy'
        shutil.copytree(fixture.runtime, copy, symlinks=True)
        copy.chmod(0o700)
        name = '/usr/lib/libSystem.B.dylib'
        installed, stale = fixture.runtime / name[1:], copy / name[1:]
        previous = fixture.root / 'previous'
        shutil.copy2(stale, previous)
        installed.write_bytes(installed.read_bytes() + b'new')
        for path in (stale, installed):
            os.utime(path, (0, 0))
        command = [sys.executable, '-I', '-B', str(RECIPE / 'prepare-copied-library.py'),
                   '--runtime-root', str(fixture.runtime), '--copied-runtime-root', str(copy),
                   '--library', name, '--previous-library', str(previous)]

        def run():
            return subprocess.run(command, capture_output=True, text=True)

        edited = previous.read_bytes() + b'edited'
        stale.write_bytes(edited)
        os.utime(stale, (0, 0))
        refused = run()
        self.assertEqual(refused.returncode, 1)
        self.assertIn('differs from previous installation', refused.stderr)
        self.assertEqual(stale.read_bytes(), edited)
        shutil.copy2(previous, stale)
        os.utime(stale, (0, 0))
        other = copy / 'peer'
        os.link(stale, other)
        refused = run()
        self.assertEqual(refused.returncode, 1)
        self.assertIn('single-link library metadata', refused.stderr)
        other.unlink()
        stale.chmod(0o600)
        self.assertEqual(run().returncode, 1)
        self.assertEqual(stale.stat().st_mode & 0o777, 0o600)
        stale.chmod(0o644)
        # The stopped-runtime guard must refuse a surviving prefix process.
        sleeper = copy / 'bin/fixture-sleep'
        shutil.copy2('/bin/sleep', sleeper)
        with subprocess.Popen([sleeper, '30']) as live:
            try:
                refused = run()
                self.assertEqual(refused.returncode, 1)
                self.assertIn('survived shutdown', refused.stderr)
                self.assertEqual(stale.read_bytes(), previous.read_bytes())
            finally:
                live.terminate()
                live.wait()
        before = stale.stat()
        result = run()
        self.assertEqual(result.returncode, 0, result.stderr)
        backup = stale.with_name(json.loads(result.stdout)['backup'])
        self.assertFalse(stale.exists())
        self.assertEqual(backup.stat().st_ino, before.st_ino)
        self.assertEqual(backup.read_bytes(), previous.read_bytes())
        shutil.copy2(backup, stale)
        self.assertEqual(run().returncode, 1)
        self.assertEqual(stale.read_bytes(), backup.read_bytes())


if __name__ == '__main__':
    unittest.main()
