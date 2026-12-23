#!/usr/bin/env python3
"""Independent ownership observation controls, including a native ordinary caller."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

RECIPE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RECIPE))
from ownership_observations import compare
from sudo_evidence.diagnostics import ownership_diagnostics


def log(rows):
    lines = []
    for i, (result, path, descriptor) in enumerate(rows, 1):
        lines.extend((f'INSTALLED_METADATA row={i} result={result}',
                      f'INSTALLED_METADATA_VALUES row={i} path={path} descriptor={descriptor}'))
    matched = sum(row[0] == 'matched' for row in rows)
    refused = sum(row[0] == 'open-refused' for row in rows)
    lines.append(f'INSTALLED_METADATA_RESULT matched={matched} refused={refused} errors={len(rows)-matched-refused}')
    return ('\n'.join(lines) + '\n').encode()


class ObservationControls(unittest.TestCase):
    def setUp(self):
        self.expected = b'0:0:100644 /fixture\n60010:60020:40700 /home\n1000:1000:100644 /control\n'
        self.rows = [('matched', '0:0:100644', '0:0:100644'),
                     ('matched', '60010:60020:40700', '60010:60020:40700'),
                     ('matched', '1000:1000:100644', '1000:1000:100644')]

    def test_all_match_still_not_runtime_qualification(self):
        result = compare(self.expected, log(self.rows))
        self.assertTrue(result['api_agreement_passed'])
        self.assertTrue(result['all_expected_metadata_observed'])
        self.assertFalse(result['guest_ownership_qualified'])

    def test_agreement_on_wrong_owner(self):
        rows = [('matched', '1000:1000:100644', '1000:1000:100644'),
                ('matched', '1000:1000:40700', '1000:1000:40700'), self.rows[2]]
        result = compare(self.expected, log(rows))
        self.assertTrue(result['api_agreement_passed'])
        self.assertFalse(result['all_expected_metadata_observed'])
        self.assertEqual(result['agree_but_wrong_rows'], [1, 2])
        self.assertEqual(result['path_mismatch_rows'], [1, 2])
        self.assertEqual(result['descriptor_mismatch_rows'], [1, 2])

    def test_one_matching_control_does_not_hide_wrong_owners(self):
        expected = b''.join(f'0:0:100644 /fixture{i}\n'.encode() for i in range(10))
        expected += b'1000:1000:100644 /control\n'
        rows = [('matched', '1000:1000:100644', '1000:1000:100644')] * 11
        result = compare(expected, log(rows))
        self.assertEqual(result['matched'], 11)
        self.assertEqual(result['agree_but_wrong_rows'], list(range(1, 11)))
        self.assertFalse(result['all_expected_metadata_observed'])

    def test_refusal_is_distinct_from_agreement(self):
        rows = list(self.rows)
        rows[0] = ('open-refused', '0:0:100644', '-')
        result = compare(self.expected, log(rows))
        self.assertTrue(result['api_agreement_passed'])
        self.assertFalse(result['all_expected_metadata_observed'])
        self.assertEqual(result['descriptor_unavailable_rows'], [1])
        self.assertEqual(result['matched'], 2)
        self.assertEqual(result['refused'], 1)

    def test_real_disagreement(self):
        rows = list(self.rows)
        rows[0] = ('mismatch', '0:0:100644', '1000:1000:100644')
        result = compare(self.expected, log(rows))
        self.assertFalse(result['api_agreement_passed'])
        self.assertEqual(result['path_mismatch_rows'], [])
        self.assertEqual(result['descriptor_mismatch_rows'], [1])

    def test_malformed_missing_duplicate_and_conflicting_records(self):
        clean = log(self.rows)
        for bad in (clean.replace(b'matched=3', b'matched=2'),
                    clean + clean.splitlines(keepends=True)[0],
                    clean.replace(b'row=2 path=', b'row=1 path='),
                    clean.replace(b'result=matched', b'result=unknown', 1),
                    clean.replace(b'descriptor=0:0:100644', b'descriptor=-', 1),
                    clean.replace(b'path=0:0:100644', b'path=9999999999:0:100644', 1),
                    clean[0:-1],
                    b'\n'.join(clean.splitlines()[1:]) + b'\n'):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    compare(self.expected, bad)

    def test_sealed_report_diagnostic_requires_matching_raw_observations(self):
        rows = [('matched', '1000:1000:100644', '1000:1000:100644'),
                ('matched', '1000:1000:40700', '1000:1000:40700'), self.rows[2]]
        observed = log(rows)
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            base = work / 'direct-contracts'
            (base / 'results').mkdir(parents=True)
            (base / 'logs').mkdir()
            (base / 'results/pam-metadata-expected.txt').write_bytes(self.expected)
            (base / 'logs/pam-installed-descriptor-metadata.log').write_bytes(observed)
            record = base / 'results/pam-installed-descriptor-comparison.json'
            record.write_text(json.dumps(compare(self.expected, observed)))
            self.assertIn('2/3', ownership_diagnostics(work, {'status': 'passed'})[0])
            self.assertEqual(ownership_diagnostics(work, {'status': 'failed'}), [])
            record.write_text('{}')
            self.assertEqual(ownership_diagnostics(work, {'status': 'passed'}), [])

    def test_native_producer(self):
        self.assertNotEqual(os.getuid(), 0, 'The native fixture must run as an ordinary caller')
        self.assertNotEqual(os.getgid(), 0, 'The native fixture must have an ordinary group')
        compiler = shutil.which('cc')
        self.assertIsNotNone(compiler, 'A host C compiler is required')
        with tempfile.TemporaryDirectory(prefix='sudo-ownership-observation-') as temp:
            root = Path(temp)
            binary = root / 'probe'
            subprocess.run([compiler, '-std=c11', '-Wall', '-Wextra', '-Werror',
                            str(RECIPE / 'ownership-persistence/ownership-persistence.c'),
                            '-o', str(binary)], check=True)
            file = root / 'file'
            file.write_text('fixture')
            home = root / 'home'
            home.mkdir(mode=0o700)
            control = root / 'control'
            control.write_text('control')
            paths = (file, home, control)
            expected = b''.join(f'{p.stat().st_uid}:{p.stat().st_gid}:{p.stat().st_mode:o} {p}\n'.encode()
                                for p in paths)
            for _ in range(2):
                completed = subprocess.run([str(binary), 'installed-metadata', str(os.getuid()),
                                            str(os.getgid()), *map(str, paths)],
                                           check=True, capture_output=True)
                result = compare(expected, completed.stdout)
                self.assertTrue(result['all_expected_metadata_observed'])
                self.assertTrue(result['api_agreement_passed'])
            # This is a negative expectation test, with no privileged chown.
            incorrect = expected.replace(f'{os.getuid()}:{os.getgid()}:'.encode(), b'0:0:', 2)
            result = compare(incorrect, completed.stdout)
            self.assertEqual(result['agree_but_wrong_rows'], [1, 2])
            self.assertFalse(result['all_expected_metadata_observed'])


if __name__ == '__main__':
    unittest.main()
