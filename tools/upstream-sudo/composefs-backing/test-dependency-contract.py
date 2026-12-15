#!/usr/bin/env python3
"""Exercise actual Git input binding and Cargo graph refusals without mounting."""
import copy
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('composefs_dependency_test', HERE / 'dependency.py')
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)


class PatchContractTests(unittest.TestCase):
    def test_published_patch_and_exact_change_membership(self):
        value, _ = api.contract(HERE)
        self.assertEqual(value['changed_paths'], ['crates/composefs/src/mount.rs'])
        self.assertTrue(value['erofs_source_fd_required'])

    def test_changed_pin_policy_membership_or_patch_refuses(self):
        original, _ = api.contract(HERE)
        variants = [('upstream_revision', '0' * 40), ('upstream_url', 'https://example.invalid'),
            ('erofs_source_fd_required', 1), ('optional_features', ['pre-6.15']),
            ('changed_paths', ['../mount.rs']), ('original_files', {}), ('patched_tree', original['upstream_tree'])]
        for field, replacement in variants:
            value = copy.deepcopy(original)
            value[field] = replacement
            with self.subTest(field=field), self.assertRaises(ValueError):
                api.validate_contract(value)
        with tempfile.TemporaryDirectory() as name:
            here = Path(name)
            (here / 'patches').mkdir()
            (here / api.CONTRACT).write_bytes((HERE / api.CONTRACT).read_bytes())
            (here / api.PATCH).write_bytes((HERE / api.PATCH).read_bytes() + b'altered\n')
            with self.assertRaisesRegex(ValueError, 'patch bytes differ'):
                api.contract(here)

    def test_receipt_requires_literal_policy_and_exact_patch_bytes(self):
        value, contract_sha = api.contract(HERE)
        files = {'module/' + api.CONTRACT: contract_sha, 'module/' + api.PATCH: value['patch_sha256']}
        receipt = {'contract_sha256': contract_sha, 'patch_sha256': value['patch_sha256'],
            'upstream_tree': value['upstream_tree'], 'patched_tree': value['patched_tree'],
            **{key: value[key] for key in ('source_digest', 'tracked_files', 'source_bytes')}}
        api.validate_receipt(receipt, HERE, files, 'module')
        for field, replacement in (('patch_sha256', 'b' * 64), ('patched_tree', 'b' * 40),
                ('contract_sha256', 'b' * 64), ('tracked_files', True), ('source_bytes', 0),
                ('source_digest', 'invalid')):
            with self.subTest(field=field), self.assertRaises(ValueError):
                api.validate_receipt({**receipt, field: replacement}, HERE, files, 'module')


class GitBindingTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name).resolve()
        self.directory = self.root / 'upstream'
        self.directory.mkdir()
        subprocess.run(['/usr/bin/git', 'init', '-q', str(self.directory)], check=True)
        self.path = self.directory / 'source.rs'
        self.path.write_bytes(b'pub fn required() -> bool { false }\n')
        (self.directory / 'unchanged.rs').write_bytes(b'unchanged\n')
        # Do not follow this target. Upstream examples also contain symlinks
        # whose literal bytes, rather than target contents, belong to its tree.
        (self.directory / 'external-link').symlink_to('/no-such-composefs-dependency-target')
        api.git(self.directory, 'add', '.')
        api.git(self.directory, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                'commit', '-qm', 'test upstream')
        self.value = {'upstream_revision': api.git(self.directory, 'rev-parse', 'HEAD').decode().strip(),
            'upstream_tree': api.git(self.directory, 'rev-parse', 'HEAD^{tree}').decode().strip(),
            'changed_paths': ['source.rs'], 'original_files': {'source.rs': api.digest(self.path.read_bytes())}}
        self.path.write_bytes(b'pub fn required() -> bool { true }\n')
        api.git(self.directory, 'add', 'source.rs')
        self.value.update(patched_tree=api.git(self.directory, 'write-tree').decode().strip(),
                          patched_files={'source.rs': api.digest(self.path.read_bytes())})

    def tearDown(self):
        self.temporary.cleanup()

    def test_actual_index_and_every_working_input_are_bound(self):
        value = api.inspect(self.directory, self.value, patched=True)
        self.assertEqual(value['tracked_files'], 3)
        self.assertGreater(value['source_bytes'], 0)
        self.assertEqual(value, api.inspect(self.directory, self.value, patched=True))

    def test_altered_untouched_source_refuses(self):
        (self.directory / 'unchanged.rs').write_bytes(b'altered\n')
        with self.assertRaisesRegex(ValueError, 'unstaged or untracked'):
            api.inspect(self.directory, self.value, patched=True)

    def test_extra_staged_source_refuses(self):
        (self.directory / 'added.rs').write_bytes(b'extra\n')
        api.git(self.directory, 'add', 'added.rs')
        with self.assertRaisesRegex(ValueError, 'index tree differs'):
            api.inspect(self.directory, self.value, patched=True)

    def test_untracked_cargo_configuration_refuses(self):
        (self.directory / '.cargo').mkdir()
        (self.directory / '.cargo/config.toml').write_text('[build]\nrustflags = ["--cfg=unexpected"]\n')
        with self.assertRaisesRegex(ValueError, 'unstaged or untracked'):
            api.inspect(self.directory, self.value, patched=True)

    def test_ignored_configuration_also_refuses(self):
        (self.directory / '.git/info/exclude').write_text('.cargo/\n')
        (self.directory / '.cargo').mkdir()
        (self.directory / '.cargo/config.toml').write_text('[build]\nrustflags = ["--cfg=unexpected"]\n')
        with self.assertRaisesRegex(ValueError, 'unstaged or untracked'):
            api.inspect(self.directory, self.value, patched=True)

    def test_skip_worktree_flag_cannot_hide_changed_bytes(self):
        api.git(self.directory, 'update-index', '--skip-worktree', 'unchanged.rs')
        (self.directory / 'unchanged.rs').write_bytes(b'hidden input\n')
        with self.assertRaisesRegex(ValueError, 'working file differs'):
            api.inspect(self.directory, self.value, patched=True)

    def test_symlink_substitution_refuses_without_reading_target(self):
        self.path.unlink()
        self.path.symlink_to('/no-such-composefs-dependency-target')
        with self.assertRaises(ValueError):
            api.inspect(self.directory, self.value, patched=True)


class CargoResolutionTests(unittest.TestCase):
    def test_resolves_only_exact_path_packages_without_features(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name).resolve()
            packages, nodes = [], []
            for package in api.PACKAGES:
                path = root / 'crates' / package / 'Cargo.toml'
                path.parent.mkdir(parents=True)
                path.write_text('[package]\n')
                packages.append({'id': package, 'name': package, 'source': None, 'version': '0.10.1',
                                 'manifest_path': str(path)})
                nodes.append({'id': package, 'features': []})
            metadata = {'packages': packages, 'resolve': {'nodes': nodes}}
            actual = api.resolved_packages(metadata, root)
            self.assertTrue(all(item['source'] is None and item['features'] == [] for item in actual.values()))
            for change in ('original-git', 'unbound-path', 'features', 'duplicate', 'missing-source', 'version'):
                edited = copy.deepcopy(metadata)
                if change == 'original-git':
                    edited['packages'][0]['source'] = 'git+' + api.UPSTREAM_URL
                elif change == 'unbound-path':
                    edited['packages'][0]['manifest_path'] = str(root / 'elsewhere/Cargo.toml')
                elif change == 'features':
                    edited['resolve']['nodes'][0]['features'] = ['pre-6.15']
                elif change == 'duplicate':
                    edited['packages'].append(copy.deepcopy(edited['packages'][0]))
                elif change == 'missing-source':
                    del edited['packages'][0]['source']
                else:
                    edited['packages'][0]['version'] = '0.10.2'
                with self.subTest(change=change), self.assertRaises(ValueError):
                    api.resolved_packages(edited, root)
            config = api.cargo_config(root, root)
            text = config.read_text()
            self.assertIn('[patch."' + api.UPSTREAM_URL + '"]', text)
            for package in api.PACKAGES:
                self.assertIn(str(root / 'crates' / package), text)


if __name__ == '__main__':
    unittest.main(verbosity=2)
