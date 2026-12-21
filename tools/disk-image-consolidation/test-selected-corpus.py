#!/usr/bin/env python3
"""Selected input authoring and exact receipt controls; no VM or admission."""
import importlib.util
import json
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



class SelectedParserTranscript(unittest.TestCase):
    @staticmethod
    def transcript(generation):
        return [corpus.CASE_PREFIX + b'\t'.join((
            path.encode('ascii'), str(row['returncode']).encode('ascii'),
            row['stdout'].hex().encode('ascii'), row['stderr'].hex().encode('ascii')))
            for path, row in corpus.declarations(generation).items()]

    def test_exact_receipts_and_cross_generation_controls(self):
        a, b = self.transcript('a'), self.transcript('b')
        for generation, lines in (('a', a), ('b', b)):
            self.assertEqual(len(corpus.validate_transcript(generation, lines)), 3)
        for lines in (a[:2], a + a[:1], [a[1], a[0], a[2]],
                      [a[0], a[0], a[2]], [a[0], a[1], a[2] + b'00'],
                      [a[0].replace(b'\t0\t', b'\t2\t'), *a[1:]],
                      [a[0] + b' ', *a[1:]], b):
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                corpus.validate_transcript('a', lines)

    def test_observer_accepts_only_explicit_selected_generation(self):
        f = load('disk_initial_observer', HERE.parent / 'upstream-sudo/initial-macho/fixture.py')
        prefix = [getattr(f, key).encode('ascii') for key in
                  ('POLICY', 'MEMORY', 'STAT', 'STREAMS', 'FILES', 'DIRECTORIES',
                   'ENUMERATION', 'PATH_QUERIES')]
        final = b'{"observed":true}'
        lines = self.transcript('a')

        def receive(records, generation):
            actor = object.__new__(f.InitialActor)
            actor.pending = bytearray(b'\n'.join(records) + b'\n')
            actor.records = []
            return actor.receive_execution(startup_streams=True, regular_file_read=True,
                directory_descriptions=True, directory_enumeration=True, path_queries=True,
                disk_generation=generation)

        output = receive(prefix + lines + [final], 'a')
        self.assertEqual(output[0], json.loads(final))
        self.assertEqual(output[-1], [line.decode('ascii') for line in lines])
        for records, generation in ((prefix + lines + [final], None),
                                    (prefix + lines + [final], 'b'),
                                    (prefix + lines[:2] + [final], 'a'),
                                    (prefix[:-1] + lines + [prefix[-1], final], 'a'),
                                    (prefix + lines + lines[:1] + [final], 'a')):
            with self.assertRaises(ValueError):
                receive(records, generation)

    def test_native_stdout_join_binds_the_exact_transcript(self):
        f = load('disk_initial_stream_observer', HERE.parent / 'upstream-sudo/initial-macho/fixture.py')
        prefix = [getattr(f, key).encode('ascii') for key in
                  ('POLICY', 'MEMORY', 'STAT', 'STREAMS', 'FILES', 'DIRECTORIES',
                   'ENUMERATION', 'PATH_QUERIES')]
        lines = self.transcript('a')
        stdout = b'\n'.join(prefix + lines) + b'\n'
        value = {key: True for key in ('stdin_payload_sent', 'stdin_peer_closed',
                     'stdout_eof', 'stderr_eof', 'guest_contract_completed')}
        for channel, raw in (('stdout', stdout), ('stderr', f.STREAM_STDERR)):
            value.update({channel + '_bytes': len(raw),
                          channel + '_sha256': f.reference(raw)['sha256']})
        options = dict(regular_file_read=True, directory_descriptions=True,
                       directory_enumeration=True, path_queries=True)
        output = [line.decode('ascii') for line in lines]
        self.assertEqual(f.validate_native_streams(value, 'signed', f.STREAMS, **options,
                         disk_generation='a', disk_output=output), value)
        for generation, receipt in ((None, output), ('a', None), ('b', output),
                                    ('a', output[:-1])):
            with self.assertRaises(ValueError):
                f.validate_native_streams(value, 'signed', f.STREAMS, **options,
                    disk_generation=generation, disk_output=receipt)
        bad = dict(value, stdout_sha256='0'*64)
        with self.assertRaises(ValueError):
            f.validate_native_streams(bad, 'signed', f.STREAMS, **options,
                disk_generation='a', disk_output=output)


if __name__ == '__main__':
    unittest.main()
