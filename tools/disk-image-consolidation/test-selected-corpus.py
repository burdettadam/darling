#!/usr/bin/env python3
"""Selected input authoring and exact receipt controls; no VM or admission."""
import importlib.util
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


corpus = load('selected_disk_fixture_inputs', HERE / 'selected-corpus.py')
authority = load('disk_fixture_authority', HERE.parent / 'upstream-sudo/composefs-backing/authority.py')
fixture = authority.backing.fixture_module
PROFILE = dict(regular_file_read=True, directory_enumeration=True, path_queries=True)
PAYLOAD = b'inert executable fixture'


class SelectedCorpus(unittest.TestCase):
    def test_selected_declarations(self):
        inputs = {}
        for generation in ('a', 'b'):
            policy, contents, expected = fixture.authored(PAYLOAD, generation, authority=True,
                disk_image_parser=True, **PROFILE)
            baseline, original, previous = fixture.authored(PAYLOAD, generation, authority=True, **PROFILE)
            wanted = corpus.declarations(generation)
            self.assertEqual(set(contents) - set(original), set(wanted))
            self.assertEqual(set(expected) - set(previous), set(wanted))
            self.assertEqual({k: contents[k] for k in original}, original)
            self.assertEqual({k: expected[k] for k in previous}, previous)
            self.assertFalse(policy['runtime_admitted'])
            self.assertEqual(len(policy['entries']) - len(baseline['entries']), len(wanted))
            for path, evidence in wanted.items():
                row = expected[path]
                self.assertEqual((row['guest_mode'], row['native_mode']), ('0444', '0444'))
                self.assertEqual((row['size'], row['sha256']), (evidence['bytes'], evidence['sha256']))
                self.assertEqual(row['sha256'], fixture.sha256(contents[path]))
                self.assertLessEqual(row['size'], 128*1024)
            inputs[generation] = wanted
        for path in inputs['a']:
            self.assertNotEqual(inputs['a'][path]['sha256'], inputs['b'][path]['sha256'])
        self.assertEqual(authority.cleanup_object_limit(PAYLOAD, disk_image_parser=True, **PROFILE) -
                         authority.cleanup_object_limit(PAYLOAD, **PROFILE), 36)

    def test_scope_rejected(self):
        for options in ({}, {'authority': True}, {'authority': True, 'regular_file_read': True},
                        dict(PROFILE, authority=True, replacement_image=b'X'*64)):
            with self.assertRaises(ValueError):
                fixture.authored(PAYLOAD, 'a', disk_image_parser=True, **options)
        with self.assertRaises(ValueError):
            corpus.cases('unknown')

    def test_exact_generation_rows_and_errors(self):
        a, b = corpus.declarations('a'), corpus.declarations('b')
        for path, row in a.items():
            corpus.validate_result('a', path, row['returncode'], row['stdout'], row['stderr'])
            for status, stdout, stderr in ((2, row['stdout'], row['stderr']),
                (row['returncode'], row['stdout'] + b'extra\n', row['stderr']),
                (row['returncode'], row['stdout'], b'loader failed\n')):
                with self.assertRaises(ValueError):
                    corpus.validate_result('a', path, status, stdout, stderr)
            if row['returncode'] == 0:
                with self.assertRaises(ValueError):
                    corpus.validate_result('b', path, row['returncode'], row['stdout'], row['stderr'])
                self.assertNotEqual(row['stdout'], b[path]['stdout'])
        with self.assertRaises(ValueError):
            corpus.validate_result('a', 'other.img', 0, b'', b'')


if __name__ == '__main__':
    unittest.main()
