#!/usr/bin/env python3
"""Network-free controls for the actual checkout worker and bounded diagnostics."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
WORKER = HERE / 'ci-checkout-submodules.sh'
snapshot = runpy.run_path(str(HERE / 'ordinary-fork/diagnostics.py'))['snapshot']


class CheckoutControls(unittest.TestCase):
    def run_worker(self, failure, priority=0, first_timeout=150, workers=4):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            git = root / 'git'
            git.write_text("""#!/bin/bash
set -eu
case "$1" in
    submodule) exit 0 ;;
    ls-files) printf '160000 abc 0\\ta\\000160000 def 0\\tb\\000'; exit 0 ;;
esac
path="${!#}"
printf '%s %s %s\\n' "$path" "$GIT_HTTP_LOW_SPEED_TIME" "$*" >> "$TRACE"
if [[ "$path" == b && ! -e "$TRACE.retry" ]]; then
    touch "$TRACE.retry"
    printf '%s\\n' "$FAILURE" >&2
    exit 1
fi
""")
            sleep = root / 'sleep'
            sleep.write_text('#!/bin/sh\nexit 0\n')
            timeout = root / 'timeout'
            timeout.write_text("""#!/bin/bash
set -eu
printf '%s %s\\n' "${!#}" "$3" >> "$TRACE.deadlines"
shift 3
exec "$@"
""")
            for tool in (git, sleep, timeout):
                tool.chmod(0o755)
            trace = root / 'trace'
            result = subprocess.run(['bash', WORKER, '6'], env={**os.environ,
                'PATH': str(root) + ':' + os.environ['PATH'], 'TRACE': str(trace),
                'GIT_LFS_SKIP_SMUDGE': '1', 'FAILURE': failure, 'CI_SOURCE_PRIORITY': str(priority),
                'CI_SOURCE_FIRST_TIMEOUT': str(first_timeout), 'CI_SOURCE_WORKERS': str(workers)}, capture_output=True, text=True)
            self.deadlines = Path(str(trace) + '.deadlines').read_text().splitlines()
            return result, trace.read_text().splitlines()

    def test_transport_retry_only_failed_module(self):
        for error in ('Connection timed out after 300022 milliseconds',
                      'Could not resolve host: github.com', 'Operation too slow'):
            with self.subTest(error=error):
                result, rows = self.run_worker(error)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(len([row for row in rows if row.startswith('a ')]), 1)
                self.assertEqual(len([row for row in rows if row.startswith('b ')]), 2)
                self.assertIn('--checkout --force -- b', rows[-1])
                self.assertTrue(all(row.split()[1] == '45' for row in rows))

    def test_priority_scheduler_keeps_pin_and_retry_controls(self):
        result, rows = self.run_worker('Operation too slow', priority=1)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len([row for row in rows if row.startswith('a ')]), 1)
        self.assertEqual(len([row for row in rows if row.startswith('b ')]), 2)
        self.assertIn('Pinned submodule b:', result.stderr)
        self.assertIn('2 attempt(s)', result.stderr)
        self.assertEqual(self.run_worker('fatal: reference is not a tree', priority=1)[0].returncode, 123)

    def test_fast_first_timeout_keeps_full_retry_deadline(self):
        result, rows = self.run_worker('Operation too slow', first_timeout=55)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sorted(self.deadlines), ['a 55s', 'b 150s', 'b 55s'])
        self.assertEqual(len(rows), 3)
        result, rows = self.run_worker('fatal: reference is not a tree', first_timeout=55)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(sorted(self.deadlines), ['a 55s', 'b 55s'])

    def test_six_workers_preserve_retry_and_pin_controls(self):
        result, rows = self.run_worker('Operation too slow', workers=6)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len([row for row in rows if row.startswith('a ')]), 1)
        self.assertEqual(len([row for row in rows if row.startswith('b ')]), 2)
        for script in (WORKER, HERE / 'pull-submodule-lfs.sh'):
            result = subprocess.run(['bash', script], env={**os.environ,
                'CI_SOURCE_WORKERS': '99', 'GIT_LFS_SKIP_SMUDGE': '1'}, capture_output=True)
            self.assertEqual(result.returncode, 64)

    def test_no_retry_for_bad_revision(self):
        result, rows = self.run_worker('fatal: reference is not a tree')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(len(rows), 2)
        self.assertNotIn('--force', '\n'.join(rows))

    def test_archive_prefetch_marks_only_completed_downloads(self):
        prefetch = runpy.run_path(str(HERE / 'ci-prefetch-vm.py'))['prefetch']
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def download(work, commands, pins):
                (work / 'downloads').mkdir()
                commands.receipts.append({'status': 'completed'})
            fake = SimpleNamespace(Commands=lambda work: SimpleNamespace(receipts=[]), download_inputs=download)
            prefetch(root / 'success', fake, {})
            self.assertTrue((root / 'success/complete').is_file())
            self.assertTrue((root / 'success/commands.json').is_file())
            def fail(*args):
                raise ValueError('download refused')
            fake.download_inputs = fail
            with self.assertRaises(ValueError):
                prefetch(root / 'failure', fake, {})
            self.assertFalse((root / 'failure/complete').exists())

    def test_crate_prefetch_is_locked_download_only_and_marks_completion(self):
        import hashlib
        prefetch = runpy.run_path(str(HERE / 'ci-prefetch-crates.py'))['prefetch']
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            probe = root / 'module/probe'
            probe.mkdir(parents=True)
            lock = probe / 'Cargo.lock'
            lock.write_text('locked')
            receipts = []
            def run(label, argv, seconds):
                receipts.append(argv)
            def require(condition, message):
                if not condition:
                    raise ValueError(message)
            fake = SimpleNamespace(
                MODULE='module',
                shared=SimpleNamespace(Commands=lambda work: SimpleNamespace(receipts=[], run=run)),
                dependency=SimpleNamespace(stage=lambda *args: (root, {}, {}),
                                           cargo_config=lambda *args: root / 'config'),
                file_digest=lambda path: hashlib.sha256(path.read_bytes()).hexdigest(),
                require=require, write_json=lambda path, data: path.write_text(json.dumps(data)))
            identity = {'root_commit': 'a' * 40, 'github_run_id': '2', 'github_run_attempt': '1'}
            prefetch(root / 'success', root, '/cargo', '/rustc', fake, identity)
            self.assertEqual(receipts[0][4:8], ['fetch', '--locked', '--target', 'x86_64-unknown-linux-gnu'])
            self.assertNotIn('build', receipts[0])
            marker = json.loads((root / 'success/complete.json').read_text())
            self.assertEqual(marker, {**identity, 'lock_sha256': fake.file_digest(lock)})
            def change_lock(*args):
                lock.write_text('changed')
            fake.shared.Commands = lambda work: SimpleNamespace(receipts=[], run=change_lock)
            with self.assertRaisesRegex(ValueError, 'Cargo.lock changed'):
                prefetch(root / 'failure', root, '/cargo', '/rustc', fake, identity)
            self.assertFalse((root / 'failure/complete.json').exists())

    def test_diagnostics_bound_and_no_qualification_claim(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertEqual(snapshot(root, 'skipped')['files'], {})
            (root / 'serial.log').write_bytes(b'a' * 100000 + b'END')
            (root / 'fork-report.json').write_text(json.dumps({'status': 'failed'}))
            (root / 'commands.json').write_bytes(b'x' * (1024 * 1024 + 1))
            (root / 'build.log').symlink_to(root / 'serial.log')
            report = snapshot(root, 'failure')
            self.assertEqual(report['scope'], 'diagnostic-only')
            self.assertEqual(len(report['files']['serial.log']['tail']), 32768)
            self.assertTrue(report['files']['serial.log']['tail'].endswith('END'))
            self.assertNotIn('json', report['files']['commands.json'])
            self.assertNotIn('build.log', report['files'])
            self.assertNotIn('tail', snapshot(root, 'success')['files']['serial.log'])


if __name__ == '__main__':
    unittest.main()
