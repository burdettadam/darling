#!/usr/bin/env python3
"""Regression tests for the disk parser dependency inventory."""
import argparse
import importlib.util
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
from types import SimpleNamespace
import unittest

spec = importlib.util.spec_from_file_location('disk_inventory', Path(__file__).with_name('inspect-parser-runtime.py'))
ACTUAL_BRIDGE = None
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

    def test_inventory_rejects_nonregular_inputs(self):
        directory = Path(self.tmp.name)
        alias = directory / 'parser-link'
        alias.symlink_to(self.parser)
        fifo = directory / 'pipe'
        os.mkfifo(fifo)
        empty = directory / 'empty'
        empty.touch()
        for path in (alias, fifo, empty, directory):
            with self.subTest(path=path), self.assertRaises((OSError, ValueError)):
                inventory.record(path)

    def test_wrong_parser_rejected(self):
        self.parser.write_bytes(image(2, command(14, '/usr/lib/dyld')))
        with self.assertRaisesRegex(ValueError, 'actual guest disk parser'):
            inventory.inspect_guest(self.root, self.parser)

    def test_stage_guest_closure_and_alias(self):
        observed = inventory.inspect_guest(self.root, self.parser)
        destination = Path(self.tmp.name) / 'candidate'
        result = inventory.stage_guest(self.root, self.parser, observed, destination)
        self.assertEqual(result['files'], 5)
        self.assertEqual(result['aliases'], 1)
        self.assertEqual(inventory.inspect_guest(destination, destination / inventory.PARSER[1:]), observed)
        self.assertEqual((destination / self.dep[1:]).readlink().as_posix(), self.target)
        self.assertEqual((destination.stat().st_mode & 0o777), 0o700)

    def test_incomplete_closure_refuses_staging(self):
        (self.root / self.target[1:]).unlink()
        observed = inventory.inspect_guest(self.root, self.parser)
        destination = Path(self.tmp.name) / 'candidate'
        with self.assertRaisesRegex(ValueError, 'Incomplete guest'):
            inventory.stage_guest(self.root, self.parser, observed, destination)
        self.assertFalse(destination.exists())

    def test_changed_input_refuses_staging(self):
        observed = inventory.inspect_guest(self.root, self.parser)
        self.write(self.target, image(6, command(13, self.dep), command(12, self.wrapper)))
        destination = Path(self.tmp.name) / 'candidate'
        with self.assertRaisesRegex(ValueError, 'differs from inventory'):
            inventory.stage_payload(self.root, self.parser, observed, {}, destination)
        self.assertFalse(destination.exists())

    def test_alias_mutation_refuses_staging(self):
        observed = inventory.inspect_guest(self.root, self.parser)
        alias = self.root / self.dep[1:]
        alias.unlink()
        alias.symlink_to(self.wrapper)
        destination = Path(self.tmp.name) / 'candidate'
        with self.assertRaisesRegex(ValueError, 'Guest alias changed'):
            inventory.stage_payload(self.root, self.parser, observed, {}, destination)
        self.assertFalse(destination.exists())

    def test_existing_destination_is_not_overwritten(self):
        observed = inventory.inspect_guest(self.root, self.parser)
        destination = Path(self.tmp.name) / 'candidate'
        destination.mkdir()
        (destination / 'sentinel').write_text('keep')
        with self.assertRaises(FileExistsError):
            inventory.stage_payload(self.root, self.parser, observed, {}, destination)
        self.assertEqual((destination / 'sentinel').read_text(), 'keep')

    def test_incomplete_native_closure_refuses_whole_payload(self):
        observed = inventory.inspect_guest(self.root, self.parser)
        host = {'needed': ['libblkid.so.1'], 'closure': {'libraries': {}}}
        destination = Path(self.tmp.name) / 'candidate'
        with self.assertRaisesRegex(ValueError, 'Incomplete native'):
            inventory.stage_payload(self.root, self.parser, observed, host, destination)
        self.assertFalse(destination.exists())

    def test_guest_directory_alias_chain(self):
        physical = self.root / 'usr/lib/physical'
        physical.mkdir()
        self.write('/usr/lib/physical/libfixture.1.dylib', image(6, command(13, self.dep)))
        (self.root / 'usr/lib/alias').symlink_to('physical')
        alias = self.root / self.dep[1:]
        alias.unlink()
        alias.symlink_to('alias/libfixture.1.dylib')
        observed = inventory.inspect_guest(self.root, self.parser)
        destination = Path(self.tmp.name) / 'candidate'
        result = inventory.stage_guest(self.root, self.parser, observed, destination)
        self.assertEqual(result['aliases'], 2)
        self.assertEqual((destination / 'usr/lib/alias').readlink().as_posix(), 'physical')
        self.assertEqual(inventory.inspect_guest(destination, destination / inventory.PARSER[1:]), observed)

    def test_actual_host_bridge_stages_exact_closure(self):
        if ACTUAL_BRIDGE is None:
            self.skipTest('requires the real freshly built host bridge and protected system libraries')
        bridge = self.root / inventory.HOST_BRIDGE[1:]
        bridge.parent.mkdir()
        shutil.copyfile(ACTUAL_BRIDGE, bridge)
        observed = inventory.inspect_host(self.root, ACTUAL_BRIDGE, inventory.load_native())
        destination = Path(self.tmp.name) / 'candidate'
        result = inventory.stage_host(self.root, observed, destination)
        self.assertEqual(result['files'], len(observed['closure']['libraries']) + 1)
        self.assertEqual(inventory.record(destination / bridge.name), observed['bridge'])
        for name, row in observed['closure']['libraries'].items():
            self.assertEqual(inventory.record(destination / name),
                             {key: row[key] for key in ('bytes', 'sha256')})

    def test_noncanonical_payload_path_refused(self):
        for name in ('../outside', '/usr/../outside', '/usr//lib', '/usr/./lib', '/'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                inventory.staged_path(self.root, name)

    def test_host_mismatch_rejected_before_inspector(self):
        self.write(inventory.HOST_BRIDGE, b'installed')
        with self.assertRaisesRegex(ValueError, 'differs'):
            inventory.inspect_host(self.root, self.parser, SimpleNamespace())

    def test_non_elf_rejected_before_inspector(self):
        bridge = self.write(inventory.HOST_BRIDGE, b'not an ELF')
        with self.assertRaisesRegex(ValueError, 'ELF'):
            inventory.inspect_host(self.root, bridge, SimpleNamespace())



class PinnedDiskSource(unittest.TestCase):
    @staticmethod
    def git(directory, *args):
        return subprocess.check_output(['git', '-C', str(directory), *args],
                                       stderr=subprocess.STDOUT, text=True).strip()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.checkout = Path(tmp.name)
        self.disk = self.checkout / 'src/external/darling-dmg'
        self.disk.mkdir(parents=True)
        for root in (self.checkout, self.disk):
            self.git(root, 'init', '-q')
            self.git(root, 'config', 'user.name', 'Disk Test')
            self.git(root, 'config', 'user.email', 'disk-test@example.invalid')
        (self.disk / 'parser.cpp').write_text('source\n')
        self.git(self.disk, 'add', 'parser.cpp')
        self.git(self.disk, 'commit', '-qm', 'pinned source')
        self.pin = self.git(self.disk, 'rev-parse', 'HEAD')
        self.git(self.checkout, 'update-index', '--add', '--cacheinfo',
                 '160000,' + self.pin + ',src/external/darling-dmg')
        self.git(self.checkout, 'commit', '-qm', 'pinned gitlink')

    def test_clean_pin_binds_commit_and_tree(self):
        self.assertEqual(inventory.pinned_disk_source(self.checkout),
                         {'disk_source_sha': self.pin,
                          'disk_source_tree': self.git(self.disk, 'rev-parse', 'HEAD^{tree}')})

    def test_modified_source_refused(self):
        (self.disk / 'parser.cpp').write_text('changed\n')
        with self.assertRaisesRegex(ValueError, 'clean pinned'):
            inventory.pinned_disk_source(self.checkout)

    def test_different_clean_commit_refused(self):
        (self.disk / 'parser.cpp').write_text('new source\n')
        self.git(self.disk, 'add', 'parser.cpp')
        self.git(self.disk, 'commit', '-qm', 'unselected source')
        with self.assertRaisesRegex(ValueError, 'clean pinned'):
            inventory.pinned_disk_source(self.checkout)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--host-bridge', type=Path)
    args, remaining = parser.parse_known_args()
    ACTUAL_BRIDGE = args.host_bridge.resolve(strict=True) if args.host_bridge else None
    unittest.main(argv=[__file__, *remaining])
