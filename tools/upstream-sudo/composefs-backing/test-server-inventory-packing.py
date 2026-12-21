#!/usr/bin/env python3
"""Offline byte-transport controls; these execute no native build or guest."""
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
PROGRAM = HERE / 'pack-server-inventory.py'
SPEC = importlib.util.spec_from_file_location('server_inventory_packing', PROGRAM)
packing = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(packing)


def json_bytes(length):
    return b'{"x":"' + b'A' * (length - 8) + b'"}'


class InventoryPacking(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='darling-inventory-chunks-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / 'build-inventory.json'
        self.bundle = self.root / 'chunks'

    def make_bundle(self):
        # Distinct payload bytes expose accidental chunk reordering.
        raw = b'{\n\t"first":"' + b'A' * 70000 + b'",\r\n"second":"' + b'B' * 70000 + b'"}\n'
        self.source.write_bytes(raw)
        index = packing.pack(self.source, self.bundle)
        return raw, index

    def write_index(self, index, bundle=None):
        (bundle or self.bundle).joinpath('index.json').write_text(json.dumps(index), encoding='ascii')

    def clone(self, name):
        return Path(shutil.copytree(self.bundle, self.root / name))

    def test_cli_exact_round_trip_and_read_only_verification(self):
        raw = (b'{\r\n\t"escaped":"\\u00e9", "first":"' + b'A' * 70000 +
               b'", "second":"' + b'B' * 70000 + b'"}\r\n')
        self.source.write_bytes(raw)
        expected = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

        def run(*arguments):
            result = subprocess.run([sys.executable, '-I', '-B', str(PROGRAM), *map(str, arguments)],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
            return json.loads(result.stdout)

        self.assertEqual(run('pack', self.source, self.bundle)['file'], expected)
        before = {path.name: (path.read_bytes(), path.stat().st_mtime_ns)
                  for path in self.bundle.iterdir()}
        options = ('--expected-bytes', len(raw), '--expected-sha256', expected['sha256'])
        self.assertTrue(run('verify', self.bundle, *options)['independent_reference_matched'])
        self.assertEqual(before, {path.name: (path.read_bytes(), path.stat().st_mtime_ns)
                                  for path in self.bundle.iterdir()})
        restored = self.root / 'restored.json'
        self.assertEqual(run('reassemble', self.bundle, restored, *options)['file'], expected)
        self.assertEqual(restored.read_bytes(), raw)
        self.assertEqual(self.source.read_bytes(), raw)
        for path in self.bundle.iterdir():
            self.assertLessEqual(path.stat().st_size, 65536)
            path.read_bytes().decode('utf-8')

    def test_chunk_and_sixteen_mib_boundaries(self):
        for size in (2, 65535, 65536, 65537, 131072, 16 * 1024 * 1024):
            with self.subTest(size=size):
                raw = b'{}' if size == 2 else json_bytes(size)
                self.source.write_bytes(raw)
                directory = self.root / ('size-' + str(size))
                index = packing.pack(self.source, directory)
                self.assertEqual(index['file']['bytes'], size)
                self.assertEqual(len(index['chunks']), (size + 65535) // 65536)
                self.assertEqual(packing.read_verified(directory)[1], raw)
        self.source.write_bytes(json_bytes(16 * 1024 * 1024 + 1))
        with self.assertRaises(packing.PackingError):
            packing.pack(self.source, self.bundle)
        self.assertFalse(self.bundle.exists())

    def test_non_ascii_invalid_json_and_special_inputs_refused(self):
        for number, raw in enumerate((b'', b'{"x":"\xc3\xa9"}', b'{"x":"\x7f"}', b'{}\x00',
                                     b'\xef\xbb\xbf{}', b'not json', b'{"x":NaN}',
                                     b'{"x":1,"x":2}', b'[]', b'[' * 2000 + b']' * 2000)):
            with self.subTest(raw=raw[:32]):
                self.source.write_bytes(raw)
                destination = self.root / ('invalid-' + str(number))
                with self.assertRaises(packing.PackingError):
                    packing.pack(self.source, destination)
                self.assertFalse(destination.exists())
        self.source.write_bytes(b'{}')
        link = self.root / 'input-link.json'
        link.symlink_to(self.source)
        fifo = self.root / 'input-pipe'
        os.mkfifo(fifo)
        for path in (link, fifo, self.root):
            with self.subTest(path=path.name):
                with self.assertRaises(packing.PackingError):
                    packing.pack(path, self.bundle)
        self.assertFalse(self.bundle.exists())

    def test_exact_directory_membership_and_regular_chunks_required(self):
        self.make_bundle()
        mutations = {
            'missing': lambda directory: (directory / 'part-0000.txt').unlink(),
            'extra': lambda directory: (directory / 'extra.txt').write_bytes(b'extra'),
            'subdirectory': lambda directory: (directory / 'extra').mkdir(),
            'chunk-symlink': lambda directory: self.replace_with_link(directory / 'part-0000.txt',
                                                                     self.bundle / 'part-0000.txt'),
            'index-symlink': lambda directory: self.replace_with_link(directory / 'index.json',
                                                                     self.bundle / 'index.json'),
        }
        for name, mutation in mutations.items():
            with self.subTest(name=name):
                directory = self.clone(name)
                mutation(directory)
                output = self.root / (name + '.json')
                with self.assertRaises(packing.PackingError):
                    packing.reassemble(directory, output)
                self.assertFalse(output.exists())
        link = self.root / 'directory-link'
        link.symlink_to(self.bundle, target_is_directory=True)
        with self.assertRaises(packing.PackingError):
            packing.verify(link)

    @staticmethod
    def replace_with_link(path, target):
        path.unlink()
        path.symlink_to(target)

    def test_index_order_paths_offsets_and_exact_schema_refused(self):
        _, original = self.make_bundle()
        mutations = {
            'reordered': lambda index: index['chunks'].reverse(),
            'offset': lambda index: index['chunks'][1].update(offset=1),
            'short-length': lambda index: index['chunks'][0].update(bytes=65535),
            'duplicate-name': lambda index: index['chunks'][1].update(file='part-0000.txt'),
            'parent-path': lambda index: index['chunks'][0].update(file='../outside'),
            'absolute-path': lambda index: index['chunks'][0].update(file='/tmp/outside'),
            'boolean-length': lambda index: index['file'].update(bytes=True),
            'boolean-format': lambda index: index.update(format=True),
            'foreign-field': lambda index: index.update(extra=True),
            'foreign-chunk-field': lambda index: index['chunks'][0].update(extra=True),
            'missing-chunk': lambda index: index['chunks'].pop(),
            'invalid-digest': lambda index: index['chunks'][0].update(sha256='G' * 64),
            'oversized-total': lambda index: index['file'].update(bytes=16 * 1024 * 1024 + 1),
        }
        for name, mutation in mutations.items():
            with self.subTest(name=name):
                index = copy.deepcopy(original)
                mutation(index)
                self.write_index(index)
                with self.assertRaises(packing.PackingError):
                    packing.verify(self.bundle)
        (self.bundle / 'index.json').write_text('{"format":1,"format":1}', encoding='ascii')
        with self.assertRaises(packing.PackingError):
            packing.verify(self.bundle)

    def test_chunk_truncation_content_reordering_and_whole_hash_refused(self):
        _, original = self.make_bundle()
        for name in ('truncate', 'same-size-tamper', 'swap-content', 'whole-hash'):
            with self.subTest(name=name):
                directory = self.clone(name)
                first = directory / 'part-0000.txt'
                second = directory / 'part-0001.txt'
                if name == 'truncate':
                    first.write_bytes(first.read_bytes()[:-1])
                elif name == 'same-size-tamper':
                    first.write_bytes(b'X' + first.read_bytes()[1:])
                elif name == 'swap-content':
                    first_raw, second_raw = first.read_bytes(), second.read_bytes()
                    first.write_bytes(second_raw)
                    second.write_bytes(first_raw)
                else:
                    index = copy.deepcopy(original)
                    index['file']['sha256'] = '0' * 64
                    self.write_index(index, directory)
                with self.assertRaises(packing.PackingError):
                    packing.verify(directory)

    def test_no_overwrite_and_independent_binding_before_output(self):
        raw, index = self.make_bundle()
        original = {path.name: path.read_bytes() for path in self.bundle.iterdir()}
        with self.assertRaises(packing.PackingError):
            packing.pack(self.source, self.bundle)
        self.assertEqual(original, {path.name: path.read_bytes() for path in self.bundle.iterdir()})
        existing = self.root / 'existing.json'
        existing.write_bytes(b'{"retain":true}')
        link = self.root / 'existing-link.json'
        link.symlink_to(existing)
        for destination in (existing, link):
            with self.assertRaises(packing.PackingError):
                packing.reassemble(self.bundle, destination)
        self.assertEqual(existing.read_bytes(), b'{"retain":true}')
        with self.assertRaises(packing.PackingError):
            packing.reassemble(self.bundle, self.bundle / 'extra-output.json')
        self.assertEqual(original, {path.name: path.read_bytes() for path in self.bundle.iterdir()})
        # A coherently replaced bundle is internally valid. Only an independent
        # original receipt can distinguish it, so that reference is checked too.
        self.source.write_bytes(raw.replace(b'A', b'C'))
        replacement = self.root / 'replacement'
        packing.pack(self.source, replacement)
        packing.verify(replacement)
        output = self.root / 'must-not-exist.json'
        with self.assertRaises(packing.PackingError):
            packing.reassemble(replacement, output, expected=index['file'])
        self.assertFalse(output.exists())
        with self.assertRaises(packing.PackingError):
            packing.verify(self.bundle, expected={'bytes': len(raw), 'sha256': 'f' * 64})
        self.assertEqual(packing.verify(self.bundle, expected=index['file']), index)


if __name__ == '__main__':
    unittest.main()
