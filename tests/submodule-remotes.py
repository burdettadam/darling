#!/usr/bin/env python3
"""Exercise CI URL setup with real local repositories and pinned gitlinks.

No network, authentication, global Git configuration, or Darling build needed.
The public Git submodule contract defines the relative URL, override, and
recorded-commit behavior: https://git-scm.com/docs/git-submodule
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


HELPER = Path(__file__).resolve().parents[1] / 'tools/configure-submodule-remotes.py'


class SubmoduleRemotes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='darling-submodules-')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.upstream = self.root / 'upstream'
        self.fork = self.root / 'fork'
        self.upstream.mkdir()
        self.fork.mkdir()
        # Limit fixture transport to local files. The rewrite maps the helper's
        # production URL to a local mirror without changing its stored value.
        self.env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
        self.env.update({
            'GIT_CONFIG_NOSYSTEM': '1',
            'GIT_CONFIG_GLOBAL': os.devnull,
            'GIT_ALLOW_PROTOCOL': 'file',
            'GIT_CONFIG_COUNT': '1',
            'GIT_CONFIG_KEY_0': 'url.' + self.upstream.as_uri() + '/.insteadOf',
            'GIT_CONFIG_VALUE_0': 'https://github.com/darlinghq/',
            'GIT_AUTHOR_NAME': 'Fixture',
            'GIT_AUTHOR_EMAIL': 'fixture@example.invalid',
            'GIT_COMMITTER_NAME': 'Fixture',
            'GIT_COMMITTER_EMAIL': 'fixture@example.invalid',
        })

    def command(self, directory, *args, check=True):
        result = subprocess.run(args, cwd=directory, env=self.env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if check:
            self.assertEqual(result.returncode, 0, result.stdout)
        return result

    def git(self, directory, *args, check=True):
        return self.command(directory, 'git', *args, check=check)

    def repository(self, path):
        path.mkdir()
        self.git(path, 'init', '-q')
        self.commit(path, 'initial')
        return path

    def commit(self, path, contents):
        (path / 'fixture').write_text(contents)
        self.git(path, 'add', '.')
        self.git(path, 'commit', '-qm', contents)
        return self.git(path, 'rev-parse', 'HEAD').stdout.strip()

    def submodule(self, path, name, url, sha):
        self.git(path, 'config', '-f', '.gitmodules', 'submodule.' + name + '.path', name)
        self.git(path, 'config', '-f', '.gitmodules', 'submodule.' + name + '.url', url)
        self.git(path, 'add', '.gitmodules')
        self.git(path, 'update-index', '--add', '--cacheinfo', '160000,' + sha + ',' + name)
        self.git(path, 'commit', '-qm', 'record dependency')

    def checkout(self, source):
        checkout = self.root / 'checkout with spaces'
        self.git(self.root, 'clone', '-q', str(source), str(checkout))
        return checkout

    def configure(self, checkout, check=True):
        return self.command(checkout, sys.executable, str(HELPER), check=check)

    def update(self, checkout):
        self.git(checkout, 'submodule', 'update', '--init', '--recursive', '--depth', '1', '--jobs', '2')

    def test_fork_without_dependency_uses_pinned_upstream_commit(self):
        dependency = self.repository(self.upstream / 'dependency.git')
        pinned = self.git(dependency, 'rev-parse', 'HEAD').stdout.strip()
        self.commit(dependency, 'newer upstream commit')
        source = self.repository(self.fork / 'darling.git')
        self.submodule(source, 'dependency with spaces', '../dependency.git', pinned)
        checkout = self.checkout(source)
        before = (checkout / '.gitmodules').read_bytes()
        origin = self.git(checkout, 'remote', 'get-url', 'origin').stdout
        self.configure(checkout)
        self.configure(checkout)  # A second invocation preserves local settings.
        self.update(checkout)
        self.assertEqual(self.git(checkout / 'dependency with spaces', 'rev-parse', 'HEAD').stdout.strip(), pinned)
        self.assertEqual(self.git(checkout, 'status', '--porcelain').stdout, '')
        self.assertEqual((checkout / '.gitmodules').read_bytes(), before)
        self.assertEqual(self.git(checkout, 'remote', 'get-url', 'origin').stdout, origin)

    def test_explicit_component_forks_keep_their_commit(self):
        for override in ('local', 'gitmodules'):
            with self.subTest(override=override), tempfile.TemporaryDirectory(dir=self.root) as directory:
                original_root = self.root
                self.root = Path(directory)
                try:
                    dependency = self.repository(self.root / 'component fork.git')
                    pinned = self.commit(dependency, 'commit available only in component fork')
                    source = self.repository(self.root / 'darling.git')
                    url = dependency.as_uri() if override == 'gitmodules' else '../dependency.git'
                    self.submodule(source, 'dependency', url, pinned)
                    checkout = self.checkout(source)
                    if override == 'local':
                        self.git(checkout, 'config', 'submodule.dependency.url', dependency.as_uri())
                    self.configure(checkout)
                    self.update(checkout)
                    self.assertEqual(self.git(checkout / 'dependency', 'rev-parse', 'HEAD').stdout.strip(), pinned)
                    self.assertEqual(self.git(checkout, 'config', '--get', 'submodule.dependency.url').stdout.strip(), dependency.as_uri())
                finally:
                    self.root = original_root

    def test_recursive_checkout_keeps_nested_commit(self):
        nested = self.repository(self.upstream / 'nested.git')
        nested_pin = self.git(nested, 'rev-parse', 'HEAD').stdout.strip()
        self.commit(nested, 'newer nested commit')
        dependency = self.repository(self.upstream / 'dependency.git')
        self.submodule(dependency, 'nested', '../nested.git', nested_pin)
        pinned = self.git(dependency, 'rev-parse', 'HEAD').stdout.strip()
        source = self.repository(self.fork / 'darling.git')
        self.submodule(source, 'dependency', '../dependency.git', pinned)
        checkout = self.checkout(source)
        self.configure(checkout)
        self.update(checkout)
        self.assertEqual(self.git(checkout / 'dependency/nested', 'rev-parse', 'HEAD').stdout.strip(), nested_pin)
        self.assertEqual(self.git(checkout, 'status', '--porcelain').stdout, '')

    def test_other_relative_and_absolute_urls_are_not_rewritten(self):
        checkout = self.repository(self.root / 'checkout')
        for name, url in [('child', './child.git'), ('other', '../../other/dep.git'),
                          ('external', 'https://example.invalid/dependency.git')]:
            self.git(checkout, 'config', '-f', '.gitmodules', 'submodule.' + name + '.url', url)
        self.configure(checkout)
        result = self.git(checkout, 'config', '--get-regexp', r'^submodule\..*\.url$', check=False)
        self.assertEqual(result.returncode, 1, result.stdout)

    def test_invalid_configuration_fails(self):
        checkout = self.repository(self.root / 'checkout')
        (checkout / '.gitmodules').write_text('[unterminated\n')
        result = self.configure(checkout, check=False)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn('bad config line', result.stdout)


if __name__ == '__main__':
    unittest.main()
