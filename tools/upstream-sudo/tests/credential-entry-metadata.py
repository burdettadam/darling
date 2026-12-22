#!/usr/bin/env python3
"""Host-only controls for the credential entry metadata observer."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location(
    'observer', Path(__file__).resolve().parent.parent / 'credential-entry-metadata.py')
observer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(observer)


class Observation(unittest.TestCase):
    def setUp(self):
        self.rows = [f'{uid}:{gid}:{mode:o} {path}\n'
                     for path, (uid, gid, mode) in observer.FIXTURES.items()]

    def report(self, rows=None, status=0):
        result = observer.observe(''.join(self.rows if rows is None else rows), status)
        self.assertFalse(result['qualifies_credential_entry'])
        return result

    def test_exact_rows(self):
        self.assertTrue(self.report()['complete_match'])

    def test_reordered_rows_are_identified_by_path(self):
        self.assertTrue(self.report(list(reversed(self.rows)))['complete_match'])

    def test_mapping_mismatch(self):
        rows = self.rows.copy()
        rows[1] = rows[1].replace('0:0:', '1001:1001:', 1)
        report = self.report(rows)
        self.assertFalse(report['complete_match'])
        self.assertEqual(report['observations'][1]['differences'], ['uid', 'gid'])

    def test_mode_mismatch(self):
        rows = self.rows.copy()
        rows[1] = rows[1].replace(':104755 ', ':100755 ')
        self.assertEqual(self.report(rows)['observations'][1]['differences'], ['mode'])

    def test_duplicate_and_missing(self):
        rows = self.rows.copy()
        rows[1] = rows[0]
        report = self.report(rows)
        self.assertFalse(report['complete_match'])
        self.assertEqual(len(report['issues']), 2)
        self.assertIsNone(report['observations'][1]['observed'])

    def test_malformed_and_foreign_rows(self):
        report = self.report(self.rows + ['unexpected\n', '0:0:100755 /foreign\n'])
        self.assertFalse(report['complete_match'])
        self.assertEqual(len(report['issues']), 2)

    def test_command_failure_is_not_a_match(self):
        self.assertFalse(self.report(status=1)['complete_match'])

    def test_missing_final_newline(self):
        self.assertFalse(self.report(self.rows[:-1] + [self.rows[-1].rstrip()])['complete_match'])


if __name__ == '__main__':
    unittest.main()
