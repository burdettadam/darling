#!/usr/bin/env python3
"""Synthetic receipt controls; never selected VM evidence."""
import copy
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
VERIFY = runpy.run_path(str(HERE / 'selected-receipt.py'))
CORPUS = VERIFY['CORPUS']
SOURCE = 'a' * 40


def sample(generation):
    # Independent fixture declarations, not fabricated runtime evidence.
    lines = []
    for path, expected in CORPUS['declarations'](generation).items():
        lines.append(CORPUS['CASE_PREFIX'].decode('ascii') +
                     '\t'.join((path, str(expected['returncode']),
                                expected['stdout'].hex(), expected['stderr'].hex())))
    report = dict(status='completed', root_commit=SOURCE,
                  macho_initial_execution_qualified=True, initial_macho_joined=True)
    result = dict(disk_image_generation=generation, disk_image_parser_qualified=True,
                  cases=[dict(name=name, status='completed',
                              disk_output=lines if name == 'signed' else None)
                         for name in ('signed', 'unsigned', 'tampered')])
    return report, dict(authority=dict(initial_macho=result))


def serialized(native):
    return json.dumps(native).encode('utf-8')


class SelectedReceipt(unittest.TestCase):
    def verify(self, report, native, generation='a', source=SOURCE):
        return VERIFY['verify'](report, serialized(native), source, generation)

    def test_both_generation_transcripts_are_exact_and_digest_bound(self):
        receipts = []
        for generation in ('a', 'b'):
            report, native = sample(generation)
            receipt = self.verify(report, native, generation)
            self.assertEqual(receipt, dict(generation=generation, source=SOURCE,
                selected_disk_parser_qualified=True,
                native_receipt_sha256=hashlib.sha256(serialized(native)).hexdigest()))
            receipts.append(receipt)
        self.assertNotEqual(receipts[0]['native_receipt_sha256'],
                            receipts[1]['native_receipt_sha256'])

    def test_missing_or_mismatched_candidate_join(self):
        report, native = sample('a')
        for field, value in (('root_commit', 'b'*40), ('status', 'failed'),
                             ('macho_initial_execution_qualified', 1),
                             ('initial_macho_joined', False)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.verify(dict(report, **{field: value}), native)
        with self.assertRaises(ValueError):
            self.verify(report, native, source='branch')
        with self.assertRaises(ValueError):
            self.verify(report, native, generation='c')

    def test_flags_alone_cannot_qualify_missing_or_false_native_data(self):
        report, native = sample('a')
        for raw in (b'not JSON', b'null', b'{}', b'{"authority":null}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                VERIFY['verify'](report, raw, SOURCE, 'a')
        native['authority']['initial_macho']['disk_image_parser_qualified'] = 1
        with self.assertRaises(ValueError):
            self.verify(report, native)

    def test_reordered_incomplete_and_refusal_output(self):
        report, native = sample('a')
        cases = native['authority']['initial_macho']['cases']
        for bad in (cases[:2], cases + cases[:1], [cases[1], cases[0], cases[2]],
                    [dict(cases[0], status='failed'), *cases[1:]],
                    [cases[0], dict(cases[1], disk_output=[]), cases[2]],
                    [cases[0], dict(name='unsigned', status='completed'), cases[2]]):
            altered = copy.deepcopy(native)
            altered['authority']['initial_macho']['cases'] = bad
            with self.subTest(cases=bad), self.assertRaises(ValueError):
                self.verify(report, altered)

    def test_exact_transcript_rejects_three_wrong_rows_and_cross_generation(self):
        report, native = sample('a')
        cases = native['authority']['initial_macho']['cases']
        output = cases[0]['disk_output']
        other = sample('b')[1]['authority']['initial_macho']['cases'][0]['disk_output']
        for bad in (None, output[:2], output + output[:1], other,
                    [output[1], output[0], output[2]],
                    [output[0] + '00', *output[1:]],
                    ['not a receipt', *output[1:]],
                    [123, *output[1:]]):
            cases[0]['disk_output'] = bad
            with self.subTest(output=bad), self.assertRaises(ValueError):
                self.verify(report, native)
        cases[0]['disk_output'] = output
        with self.assertRaises(ValueError):
            self.verify(report, native, 'b')

    def test_command_has_nonzero_status_and_no_receipt_on_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            (work / 'guest').mkdir()
            report, native = sample('b')
            (work / 'report.json').write_bytes(serialized(report))
            (work / 'guest/native.json').write_bytes(serialized(native))
            command = [sys.executable, '-I', '-B', str(HERE / 'selected-receipt.py'),
                       '--work', str(work), '--source', SOURCE, '--generation']
            good = subprocess.run([*command, 'b'], capture_output=True, text=True)
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertEqual(json.loads(good.stdout)['generation'], 'b')
            bad = subprocess.run([*command, 'a'], capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertEqual(bad.stdout, '')


if __name__ == '__main__':
    unittest.main()
