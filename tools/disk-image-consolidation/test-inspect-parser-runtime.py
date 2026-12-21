#!/usr/bin/env python3
"""Regression tests for the disk parser dependency inventory."""
import importlib.util
from pathlib import Path
import struct
import tempfile
from types import SimpleNamespace
import unittest

spec = importlib.util.spec_from_file_location('disk_inventory', Path(__file__).with_name('inspect-parser-runtime.py'))
inventory = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inventory)


def command(kind, name):
    offset = 12 if kind in (14, 15) else 24
    value = name.encode() + b'\0'
    size = (offset + len(value) + 7) & ~7
    return struct.pack('<III', kind, size, offset) + bytes(offset - 12) + value.ljust(size - offset, b'\0')


def image(kind, *commands):
    body = b''.join(commands)
    return struct.pack('<8I', 0xfeedfacf, 0x01000007, 3, kind, len(commands), len(body), 0, 0) + body


class DependencyInventory(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'root'
        self.root.mkdir()
        self.parser = Path(self.tmp.name) / 'parser'
        self.dmg, self.wrapper = inventory.GUEST_IMAGES
        self.dep = '/usr/lib/libfixture.dylib'
        self.target = '/usr/lib/libfixture.1.dylib'
        self.parser.write_bytes(image(2, command(14, '/usr/lib/dyld'),
                                       command(12, self.dmg), command(12, self.wrapper)))
        self.write('/usr/lib/dyld', image(7, command(15, '/usr/lib/dyld')))
        self.write(self.dmg, image(6, command(13, self.dmg), command(12, self.dep)))
        self.write(self.wrapper, image(6, command(13, self.wrapper)))
        self.write(self.target, image(6, command(13, self.dep)))
        (self.root / self.dep[1:]).symlink_to(self.target)

    def write(self, name, data):
        path = self.root / name[1:]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_transitive_absolute_guest_alias(self):
        result = inventory.inspect_guest(self.root, self.parser)
        self.assertTrue(result['complete'], result['unresolved'])
        self.assertEqual(result['aliases'][self.dep], self.target)
        row = result['dependencies'][self.dep]
        self.assertEqual(row['path'], self.target)
        self.assertEqual(row['bytes'], (self.root / self.target[1:]).stat().st_size)
        self.assertEqual(result['parser']['sha256'], inventory.record(self.parser)['sha256'])
        self.assertIn('/usr/lib/dyld', result['dependencies'])

    def test_missing_transitive_dependency(self):
        (self.root / self.target[1:]).unlink()
        result = inventory.inspect_guest(self.root, self.parser)
        self.assertFalse(result['complete'])
        self.assertTrue(any(self.dep in s for s in result['unresolved']))

    def test_unresolved_contextual_dependency(self):
        self.write(self.wrapper, image(6, command(13, self.wrapper), command(12, '@rpath/unknown.dylib')))
        result = inventory.inspect_guest(self.root, self.parser)
        self.assertFalse(result['complete'])
        self.assertTrue(any('@rpath/unknown.dylib' in s for s in result['unresolved']))

    def test_guest_alias_cannot_escape(self):
        alias = self.root / self.dep[1:]
        alias.unlink()
        alias.symlink_to('../../../../outside')
        result = inventory.inspect_guest(self.root, self.parser)
        self.assertFalse(result['complete'])
        self.assertTrue(any('escapes its root' in s for s in result['unresolved']))

    def test_wrong_parser_rejected(self):
        self.parser.write_bytes(image(2, command(14, '/usr/lib/dyld')))
        with self.assertRaisesRegex(ValueError, 'actual guest disk parser'):
            inventory.inspect_guest(self.root, self.parser)

    def test_host_mismatch_rejected_before_inspector(self):
        self.write(inventory.HOST_BRIDGE, b'installed')
        with self.assertRaisesRegex(ValueError, 'differs'):
            inventory.inspect_host(self.root, self.parser, SimpleNamespace())

    def test_non_elf_rejected_before_inspector(self):
        bridge = self.write(inventory.HOST_BRIDGE, b'not an ELF')
        with self.assertRaisesRegex(ValueError, 'ELF'):
            inventory.inspect_host(self.root, bridge, SimpleNamespace())


if __name__ == '__main__':
    unittest.main()
