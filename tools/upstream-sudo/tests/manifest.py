#!/usr/bin/env python3
"""Test build receipts with temporary Git repositories and installed-file fixtures."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


sys.dont_write_bytecode = True
SCRIPT = Path(__file__).resolve().parents[1] / 'manifest.py'
spec = importlib.util.spec_from_file_location('recipe_manifest', SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class Manifest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='sudo-receipt-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
        self.env.update({
            'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': os.devnull,
            'GIT_ALLOW_PROTOCOL': 'file',
            'GIT_AUTHOR_NAME': 'Fixture', 'GIT_AUTHOR_EMAIL': 'fixture@example.invalid',
            'GIT_COMMITTER_NAME': 'Fixture', 'GIT_COMMITTER_EMAIL': 'fixture@example.invalid',
        })
        self.darling, self.darling_commit = self.repository('darling')
        self.sudo, self.sudo_commit = self.repository('sudo')
        self.prefix = self.root / 'install'
        for name in module.RUNTIME_FILES:
            path = self.prefix / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'installed guest image' if name in module.LOADER_PATHS
                             else ('installed fixture: ' + name).encode())
        self.receipt = self.root / 'receipt.json'

    def run_command(self, *args, cwd=None, check=True):
        result = subprocess.run(args, cwd=cwd, env=self.env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if check:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def git(self, directory, *args):
        return self.run_command('git', '-C', str(directory), *args).stdout.strip()

    def repository(self, name):
        path = self.root / name
        path.mkdir()
        self.git(path, 'init', '-q')
        (path / 'fixture').write_text(name)
        self.git(path, 'add', '.')
        self.git(path, 'commit', '-qm', 'fixture')
        return path, self.git(path, 'rev-parse', 'HEAD')

    def invoke(self, mode, *extra, check=True):
        return self.run_command(sys.executable, str(SCRIPT), mode,
                                '--darling-source', str(self.darling), '--sudo-source', str(self.sudo),
                                '--prefix', str(self.prefix), *extra, check=check)

    def create(self):
        result = self.invoke('create', '--darling-commit', self.darling_commit,
                             '--sudo-commit', self.sudo_commit)
        self.receipt.write_text(result.stdout)
        return json.loads(result.stdout)

    def verify(self, check=True):
        return self.invoke('verify', '--manifest', str(self.receipt), check=check)

    def test_receipt_records_and_verifies_recursive_gitlinks(self):
        child, revision = self.repository('component')
        self.git(self.darling, 'submodule', 'add', '-q', child.as_uri(), 'component with spaces')
        self.git(self.darling, 'commit', '-qam', 'pin component')
        self.darling_commit = self.git(self.darling, 'rev-parse', 'HEAD')
        receipt = self.create()
        self.assertEqual(receipt['darling']['submodules'], {'component with spaces': revision})
        self.assertEqual(receipt['sudo']['commit'], self.sudo_commit)
        self.assertEqual(receipt['runtime']['files']['bin/darling'],
                         hashlib.sha256((self.prefix / 'bin/darling').read_bytes()).hexdigest())
        self.verify()
        (self.darling / 'component with spaces/fixture').write_text('unrecorded change')
        self.assertNotEqual(self.verify(check=False).returncode, 0)

    def test_changed_source_or_runtime_is_rejected(self):
        self.create()
        for path in (self.sudo / 'fixture', self.darling / 'fixture', self.prefix / 'bin/darlingserver'):
            with self.subTest(path=path):
                original = path.read_bytes()
                path.write_bytes(b'changed after build')
                self.assertNotEqual(self.verify(check=False).returncode, 0)
                path.write_bytes(original)
        self.verify()

    def test_changed_runtime_names_only_affected_required_paths(self):
        self.create()
        for name in ('libexec/darling/usr/lib/dyld', 'bin/darlingserver'):
            (self.prefix / name).write_bytes(b'changed after build')
        result = self.verify(check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stderr.strip(),
                         'Runtime hash mismatch for bin/darlingserver, libexec/darling/usr/lib/dyld')

    def test_non_file_receipt_difference_still_fails(self):
        receipt = self.create()
        receipt['runtime']['unexpected'] = True
        self.receipt.write_text(json.dumps(receipt))
        result = self.verify(check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Source or installed runtime differs', result.stderr)

    def test_missing_file_incomplete_receipt_and_path_escape_fail(self):
        receipt = self.create()
        file = self.prefix / module.RUNTIME_FILES[-1]
        original = file.read_bytes()
        file.unlink()
        self.assertNotEqual(self.verify(check=False).returncode, 0)
        file.write_bytes(original)
        for change in ('omit', 'escape'):
            with self.subTest(change=change):
                malformed = json.loads(json.dumps(receipt))
                if change == 'omit':
                    del malformed['runtime']['files']['bin/darling']
                else:
                    malformed['runtime']['files']['../outside'] = '0' * 64
                self.receipt.write_text(json.dumps(malformed))
                self.assertNotEqual(self.verify(check=False).returncode, 0)

    def test_create_requires_expected_full_revisions_and_all_files(self):
        for revision in (self.darling_commit[:12], '0' * 40):
            result = self.invoke('create', '--darling-commit', revision,
                                 '--sudo-commit', self.sudo_commit, check=False)
            self.assertNotEqual(result.returncode, 0)
        (self.prefix / 'bin/darling').unlink()
        result = self.invoke('create', '--darling-commit', self.darling_commit,
                             '--sudo-commit', self.sudo_commit, check=False)
        self.assertNotEqual(result.returncode, 0)

    def test_create_requires_guest_shell(self):
        shell = self.prefix / 'libexec/darling/bin/sh'
        if shell.exists():
            shell.unlink()
        result = self.invoke('create', '--darling-commit', self.darling_commit,
                             '--sudo-commit', self.sudo_commit, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(str(shell), result.stderr)

    def test_guest_shell_changes_and_receipt_omission_are_rejected(self):
        self.check_required_image('libexec/darling/bin/sh')

    def test_login_shell_and_transitive_charset_are_required(self):
        for name in ('bin/zsh', 'usr/lib/libiconv.2.dylib', 'usr/lib/libcharset.1.dylib'):
            with self.subTest(name=name):
                self.check_required_image('libexec/darling/' + name)

    def test_shellspawn_service_changes_and_receipt_omission_are_rejected(self):
        self.check_required_image('libexec/darling/System/Library/LaunchDaemons/org.darlinghq.shellspawn.plist')

    def test_mirrored_loader_is_required_and_must_match_on_create(self):
        name = 'libexec/darling/bin/mldr'
        self.check_required_image(name)
        (self.prefix / name).write_bytes(b'different loader')
        result = self.invoke('create', '--darling-commit', self.darling_commit,
                             '--sudo-commit', self.sudo_commit, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('loader copies differ', result.stderr)

    def test_vchroot_changes_and_receipt_omission_are_rejected(self):
        self.check_required_image('libexec/darling/usr/libexec/darling/vchroot')

    def test_launchd_changes_and_receipt_omission_are_rejected(self):
        self.check_required_image('libexec/darling/sbin/launchd')

    def test_launchctl_and_transitive_icu_are_required(self):
        for name in ('bin/launchctl', 'usr/lib/libicucore.A.dylib'):
            with self.subTest(name=name):
                self.check_required_image('libexec/darling/' + name)

    def test_shellspawn_changes_and_receipt_omission_are_rejected(self):
        self.check_required_image('libexec/darling/usr/libexec/shellspawn')

    def test_launchd_library_is_required_even_when_sudo_does_not_load_it(self):
        self.check_required_image('libexec/darling/usr/lib/libbsm.0.dylib')

    def test_guest_id_changes_and_receipt_omission_are_rejected(self):
        self.check_required_image('libexec/darling/usr/bin/id')

    def test_guest_cat_changes_and_receipt_omission_are_rejected(self):
        self.check_required_image('libexec/darling/bin/cat')

    def test_guest_stat_changes_and_receipt_omission_are_rejected(self):
        self.check_required_image('libexec/darling/usr/bin/stat')

    def test_shell_library_is_required_even_when_sudo_does_not_load_it(self):
        self.check_required_image('libexec/darling/usr/lib/libncurses.5.4.dylib')

    def test_sudoers_zlib_changes_and_receipt_omission_are_rejected(self):
        # sudoers.so loads this exact guest install name in both layouts.
        self.check_required_image('libexec/darling/usr/lib/libz.1.dylib')

    def test_transitive_guest_images_are_required(self):
        # libSystem reexports libdyld. libutil also loads the C++ runtime.
        for path in ('system/libdyld.dylib', 'libc++.1.dylib'):
            with self.subTest(path=path):
                self.check_required_image('libexec/darling/usr/lib/' + path)

    def check_required_image(self, name):
        image = self.prefix / name
        image.parent.mkdir(parents=True, exist_ok=True)
        original = b'installed guest image'
        image.write_bytes(original)
        receipt = self.create()
        self.assertEqual(receipt['runtime']['files'].get(name), hashlib.sha256(original).hexdigest())
        for change in ('replace', 'remove', 'omit from receipt'):
            image.write_bytes(original)
            self.receipt.write_text(json.dumps(receipt))
            with self.subTest(change=change):
                if change == 'replace':
                    image.write_bytes(b'different guest image')
                elif change == 'remove':
                    image.unlink()
                else:
                    incomplete = json.loads(json.dumps(receipt))
                    del incomplete['runtime']['files'][name]
                    self.receipt.write_text(json.dumps(incomplete))
                result = self.verify(check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('omits required runtime files' if change == 'omit from receipt' else name,
                              result.stderr)
        image.write_bytes(original)
        self.receipt.write_text(json.dumps(receipt))
        self.verify()

    def test_guest_shell_symlink_records_and_verifies_in_prefix_target(self):
        name = 'libexec/darling/bin/sh'
        shell = self.prefix / name
        shell.parent.mkdir(parents=True, exist_ok=True)
        if shell.exists():
            shell.unlink()
        target = shell.with_name('bash')
        original = b'installed guest shell target'
        target.write_bytes(original)
        shell.symlink_to(target.name)
        receipt = self.create()
        with self.subTest(change='record target hash'):
            self.assertEqual(receipt['runtime']['files'].get(name),
                             hashlib.sha256(original).hexdigest())
        self.verify()
        for change in ('replace target', 'remove target'):
            target.write_bytes(original)
            with self.subTest(change=change):
                if change == 'replace target':
                    target.write_bytes(b'different guest shell target')
                else:
                    target.unlink()
                result = self.verify(check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(name, result.stderr)
        target.write_bytes(original)
        self.verify()


if __name__ == '__main__':
    unittest.main()
