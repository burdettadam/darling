#!/usr/bin/env python3
"""Local cleanup checks in private user/mount namespaces; no guest execution.

The runner gives real temporary files a private /root and mapped uid/gid 0.
It does not model ownership, bypass cleanup guards, or qualify native authority.
"""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('composefs_cleanup_checks', HERE / 'authority.py')
authority = importlib.util.module_from_spec(spec)
spec.loader.exec_module(authority)
native = authority.native
fixture = authority.backing.fixture_module
PAYLOAD = b'inert local cleanup payload'
OPTIONS = {'regular_file_read': True, 'directory_enumeration': True}


class CleanupBudgetTests(unittest.TestCase):
    def test_path_query_budget_covers_dangling_link_and_tmp_layout_per_tree(self):
        options = dict(OPTIONS, path_queries=True)
        limit = authority.cleanup_object_limit(PAYLOAD, **options)
        self.assertEqual(limit, 1072 + 8 * 3)
        for index, generation in enumerate(('a', 'a', 'a', 'b', 'b', 'b', 'a', 'a')):
            _, contents, expected = fixture.authored(PAYLOAD, generation, authority=True, **options)
            fixture.project(self.root / ('copy-' + str(index)), contents, expected)
        self.assertEqual(len(native.inventory(self.root, object_limit=limit)), 945 + 8 * 3)
        native.cleanup(self.root, self.pin, object_limit=limit)
        self.assertFalse(self.root.exists())

    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix='darling-image-control-', dir='/root')
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.pin = os.open(self.root, native.DIRECTORY)
        self.addCleanup(os.close, self.pin)

    def authored_copies(self, count=8):
        # Three stage/published/projection copies for a and b; policy-only has
        # a stage and publication but no projection. Hardlinks count as paths.
        for index, generation in enumerate(('a', 'a', 'a', 'b', 'b', 'b', 'a', 'a')[:count]):
            _, contents, expected = fixture.authored(PAYLOAD, generation, authority=True, **OPTIONS)
            fixture.project(self.root / ('copy-' + str(index)), contents, expected)

    def test_default_limit_still_refuses_large_fixture_before_removal(self):
        self.authored_copies()
        before = set(self.root.rglob('*'))
        self.assertEqual(len(before) + 1, 945)
        with self.assertRaisesRegex(ValueError, 'fixture object bound exceeded'):
            native.cleanup(self.root, self.pin)
        self.assertEqual(set(self.root.rglob('*')), before)

    def test_budget_tracks_authored_profile_growth(self):
        self.assertEqual(native.OBJECT_LIMIT, 256)
        for regular_file_read in (False, True):
            with self.subTest(regular_file_read=regular_file_read):
                self.assertEqual(authority.cleanup_object_limit(PAYLOAD,
                    regular_file_read=regular_file_read), 256)
        self.assertEqual(authority.cleanup_object_limit(PAYLOAD, **OPTIONS), 1072)

    def test_repository_growth_counts_distinct_new_bytes_once_across_images(self):
        image = b'ordinary replacement' * 256
        options = dict(OPTIONS, path_queries=True, replacement_image=image)
        limit = authority.cleanup_object_limit(PAYLOAD, **options)
        self.assertEqual(limit, 1096 + 8 + 2)
        rows = [fixture.shared.spec.entry('bin/extra')]
        for data, extra in ((image, 0), (PAYLOAD, 0), (b'different' * 512, 2)):
            with self.subTest(extra=extra, size=len(data)):
                self.assertEqual(authority.cleanup_object_limit(
                    PAYLOAD, installed_library=(rows, data), **options), limit + 8 + extra)

    def test_expanded_budget_removes_complete_and_partial_fixtures(self):
        limit = authority.cleanup_object_limit(PAYLOAD, **OPTIONS)
        for count in (0, 1, 3, 7, 8):
            with self.subTest(authored_copies=count):
                with tempfile.TemporaryDirectory(prefix='darling-image-control-', dir='/root') as name:
                    original = self.root
                    self.root = Path(name)
                    try:
                        self.authored_copies(count)
                        pin = os.open(self.root, native.DIRECTORY)
                        try:
                            native.cleanup(self.root, pin, object_limit=limit)
                        finally:
                            os.close(pin)
                        self.assertFalse(self.root.exists())
                    finally:
                        self.root = original

    def test_expanded_limit_is_exact_and_overflow_keeps_fixture(self):
        limit = authority.cleanup_object_limit(PAYLOAD, **OPTIONS)
        for index in range(limit - 1):
            (self.root / ('item-' + str(index))).touch()
        self.assertEqual(len(native.inventory(self.root, object_limit=limit)), limit)
        excess = self.root / 'excess'
        excess.touch()
        before = set(self.root.iterdir())
        with self.assertRaisesRegex(ValueError, 'fixture object bound exceeded'):
            native.cleanup(self.root, self.pin, object_limit=limit)
        self.assertEqual(set(self.root.iterdir()), before)
        excess.unlink()
        native.cleanup(self.root, self.pin, object_limit=limit)
        self.assertFalse(self.root.exists())

    def test_install_roots_share_one_object_budget_and_keep_per_root_byte_checks(self):
        with tempfile.TemporaryDirectory(prefix='darling-image-control-', dir='/root') as name:
            generations = Path(name)
            generation_pin = os.open(generations, native.DIRECTORY)
            self.addCleanup(os.close, generation_pin)
            for tree in (self.root, generations):
                for index in range(3):
                    with (tree / str(index)).open('xb') as stream:
                        stream.truncate(native.FILE_LIMIT)
            with self.assertRaisesRegex(ValueError, 'fixture object bound exceeded'):
                authority.cleanup_roots(self.root, self.pin, generations, generation_pin, 6)
            self.assertEqual(len(list(generations.iterdir())), 3)
            for index in (3, 4):
                with (generations / str(index)).open('xb') as stream:
                    stream.truncate(native.FILE_LIMIT)
            with self.assertRaisesRegex(ValueError, 'fixture byte bound exceeded'):
                authority.cleanup_roots(self.root, self.pin, generations, generation_pin, 9)
            self.assertEqual(len(list(self.root.iterdir())), 3)
            (generations / '4').unlink()
            authority.cleanup_roots(self.root, self.pin, generations, generation_pin, 8)
            self.assertFalse(self.root.exists() or generations.exists())

    def test_invalid_limits_are_refused_before_inventory(self):
        for limit in (True, False, 0, -1, 1.5, '1072', None):
            with self.subTest(limit=limit):
                with self.assertRaisesRegex(ValueError, 'invalid fixture object limit'):
                    native.inventory(self.root / 'absent', object_limit=limit)
                with self.assertRaisesRegex(ValueError, 'invalid fixture object limit'):
                    native.cleanup(self.root, self.pin, object_limit=limit)
                self.assertTrue(self.root.is_dir())

    def test_expanded_budget_keeps_pin_and_symlink_boundaries(self):
        limit = authority.cleanup_object_limit(PAYLOAD, **OPTIONS)
        with tempfile.TemporaryDirectory(prefix='darling-cleanup-outside-', dir='/root') as name:
            outside = Path(name)
            target = outside / 'retained'
            target.write_bytes(b'outside fixture')
            (self.root / 'link').symlink_to(target)
            wrong_pin = os.open(outside, native.DIRECTORY)
            try:
                with self.assertRaisesRegex(ValueError, 'cleanup root protection or identity changed'):
                    native.cleanup(self.root, wrong_pin, object_limit=limit)
            finally:
                os.close(wrong_pin)
            self.assertTrue((self.root / 'link').is_symlink())
            native.cleanup(self.root, self.pin, object_limit=limit)
            self.assertFalse(self.root.exists())
            self.assertEqual(target.read_bytes(), b'outside fixture')


if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == '--namespace-root':
        root = Path(sys.argv[2])
        # Namespace setup is only a local test adapter. Keep all production
        # path, ownership, mount, descriptor and membership checks active.
        mapping = Path('/proc/self/uid_map').read_text().split()
        if os.getuid() != 0 or os.getgid() != 0 or len(mapping) != 3 or mapping[2] != '1':
            raise SystemExit('cleanup tests require their private single-user namespace')
        subprocess.run(['mount', '--bind', '/proc', str(root / 'proc')], check=True)
        os.chroot(root)
        os.chdir('/')
        del sys.argv[1:3]
        unittest.main()
    else:
        with tempfile.TemporaryDirectory(prefix='darling-cleanup-tests-') as name:
            root = Path(name)
            (root / 'root').mkdir(mode=0o700)
            (root / 'proc').mkdir()
            result = subprocess.run(['unshare', '--user', '--map-root-user', '--mount',
                '--propagation', 'private', sys.executable, '-I', '-B', str(Path(__file__).resolve()),
                '--namespace-root', str(root), *sys.argv[1:]])
        raise SystemExit(result.returncode)
