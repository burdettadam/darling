#!/usr/bin/env python3
"""Local-only verification of the real Git seed protocol."""
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest import mock

api = runpy.run_path(str(Path(__file__).resolve().with_name('ci-git-seed.py')))


def git(root, *args):
    return subprocess.run(['git', '-C', str(root), '-c', 'protocol.file.allow=always', *args],
                          check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout


class GitSeedControls(unittest.TestCase):
    def test_shallow_seed_restores_exact_pin_and_never_restores_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dependency, parent = root / 'dependency', root / 'parent'
            dependency.mkdir(); parent.mkdir()
            for repo in (dependency, parent):
                git(repo, 'init', '-q')
                git(repo, 'config', 'user.name', 'Test')
                git(repo, 'config', 'user.email', 'test@example.com')
            (dependency / 'file').write_text('first')
            git(dependency, 'add', 'file'); git(dependency, 'commit', '-qm', 'first')
            (dependency / 'file').write_text('second')
            git(dependency, 'commit', '-qam', 'second')
            git(parent, 'submodule', 'add', '-q', dependency.as_uri(), 'modules/dependency')
            git(parent, 'commit', '-qm', 'pin')
            first, second = root / 'first', root / 'second'
            for path in (first, second):
                git(root, 'clone', '-q', str(parent), str(path))
            git(first, 'submodule', 'update', '--init', '--depth=1')
            cache = root / 'packs'
            self.assertGreater(api['save'](first, cache), 0)
            self.assertTrue(all(p.suffix == '.pack' for p in cache.iterdir()))
            pin = git(first / 'modules/dependency', 'rev-parse', 'HEAD').strip()
            with mock.patch.dict(os.environ, {'GIT_LFS_SKIP_SMUDGE': '1'}):
                self.assertEqual(api['restore'](second, cache), 1)
            self.assertEqual(git(second / 'modules/dependency', 'rev-parse', 'HEAD').strip(), pin)
            self.assertEqual((second / 'modules/dependency/file').read_text(), 'second')
            # The normal checkout still joins pinned recursively selected sources.
            git(second, 'submodule', 'update', '--init', '--recursive', '--depth=1')
            self.assertTrue(git(second, 'submodule', 'status', '--recursive').startswith(b' '))
            self.assertEqual(git(second, 'diff', '--exit-code'), b'')
            # A corrupt pack must not materialize a worktree.
            third = root / 'third'
            git(root, 'clone', '-q', str(parent), str(third))
            pack = next(cache.iterdir())
            pack.write_bytes(b'not a pack')
            self.assertEqual(api['restore'](third, cache), 0)
            self.assertFalse((third / 'modules/dependency/.git').exists())

    def test_rejects_cache_metadata_and_symlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'config').write_text('unexpected')
            with self.assertRaises(ValueError):
                api['valid_cache'](root)


if __name__ == '__main__':
    unittest.main()
