#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent tests for installed coverage diagnostics, not authority."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / 'tools/install/image-coverage.py'
spec = importlib.util.spec_from_file_location('image_coverage', SOURCE)
coverage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(coverage)


def entry(path, kind='file', mode='0644', **fields):
    return dict(path=path, type=kind, uid=0, gid=0, mode=mode, **fields)


class Coverage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.prefix = Path(self.tmp.name)
        self.tree = self.prefix / 'libexec/darling'
        self.tree.mkdir(mode=0o755, parents=True)
        self.tree.chmod(0o755)
        self.metadata = self.prefix / 'share/darling/guest-metadata'
        self.metadata.mkdir(mode=0o755, parents=True)
        self.dir = self.tree / 'dir'
        self.dir.mkdir(mode=0o755)
        self.dir.chmod(0o755)
        self.file = self.dir / 'file'
        self.file.write_bytes(b'payload')
        self.file.chmod(0o644)
        self.link = self.dir / 'link'
        self.link.symlink_to('file')
        self.entries = [entry('dir', 'directory', '0755'), entry('dir/file'),
                        entry('dir/link', 'symlink', '0777', target='file')]
        self.plan_path = self.prefix / 'plan.json'

    def write_catalog(self, aliases=()):
        data = json.dumps(dict(format=1, kind='darling-guest-metadata-declarations',
                               component='cli', coverage='partial', runtime_admitted=False,
                               entries=self.entries)).encode()
        (self.metadata / 'cli.json').write_bytes(data)
        raw = ('darling-guest-metadata-generation 1\n' + hashlib.sha256(data).hexdigest() +
               ' cli.json\n').encode()
        (self.metadata / 'generation.manifest').write_bytes(raw)
        self.plan = dict(format=1, kind='darling-complete-image-declarations', coverage='unverified',
                         installation_complete=False, runtime_admitted=False,
                         root=dict(uid=0, gid=0, mode='0755'), components=['cli'],
                         declarations_sha256=hashlib.sha256(raw).hexdigest(),
                         regular_aliases=list(aliases))
        self.plan_path.write_text(json.dumps(self.plan))

    def inspect(self, plan=True):
        return coverage.inspect(self.prefix, self.plan_path if plan else None,
                                owner=(os.getuid(), os.getgid()))

    @unittest.skipUnless(os.getuid() and os.getgid(), 'requires an ordinary installation owner')
    def test_ordinary_prefix_is_explicit_and_advisory(self):
        self.write_catalog()
        command = [sys.executable, '-IB', SOURCE, '--prefix', self.prefix, '--plan', self.plan_path]
        default = subprocess.run(command, stdout=subprocess.PIPE)
        self.assertEqual(default.returncode, 2)
        self.assertEqual(json.loads(default.stdout)['status'], 'unavailable')
        command.append('--ordinary-prefix')
        report = json.loads(subprocess.check_output(command))
        self.assertTrue(report['development_untrusted'])
        self.assertEqual(self.inspect(), {k: v for k, v in report.items() if k != 'development_untrusted'})
        (self.tree / 'unlisted').touch()
        changed = subprocess.run(command, stdout=subprocess.PIPE)
        self.assertEqual(changed.returncode, 2)
        self.assertEqual(json.loads(changed.stdout)['graph']['unlisted_physical']['count'], 1)

    def test_complete_graph_is_not_publication_or_runtime_authority(self):
        self.write_catalog()
        report = self.inspect()
        self.assertTrue(report['public_projection_structural_candidate_only'])
        for key in ('payload_bytes_verified', 'generation_published', 'runtime_admitted'):
            self.assertFalse(report[key])
        self.assertFalse(self.inspect(False)['structural_candidate_only'])

    def test_missing_and_extra_names_and_ancestors_are_separate(self):
        self.entries = [entry('dir/file'), entry('missing')]
        self.write_catalog()
        graph = self.inspect()['graph']
        self.assertEqual(graph['unlisted_physical']['sample'], ['dir', 'dir/link'])
        self.assertEqual(graph['missing_declared_ancestors']['sample'], ['dir'])
        self.assertEqual(graph['declared_missing']['sample'], ['missing'])

    def test_aliases_must_be_authored_instead_of_inferred(self):
        os.link(self.file, self.dir / 'alias')
        self.entries.append(entry('dir/alias'))
        self.write_catalog()
        report = self.inspect()
        self.assertEqual(report['observed_alias_groups'], 1)
        self.assertFalse(report['authored_aliases_match_observation'])
        self.write_catalog([['dir/alias', 'dir/file']])
        self.assertTrue(self.inspect()['public_projection_structural_candidate_only'])
        os.link(self.file, self.prefix / 'outside')
        self.assertEqual(self.inspect()['graph']['external_regular_links']['count'], 2)

    def test_private_mode_does_not_qualify_public_projection(self):
        self.entries[1]['mode'] = '0440'
        self.write_catalog()
        report = self.inspect()
        self.assertTrue(report['structural_candidate_only'])
        self.assertFalse(report['public_projection_structural_candidate_only'])
        self.assertEqual(report['private_or_partial_execute_declarations']['sample'], ['dir/file'])

    def test_private_ancestor_keeps_public_mode_descendants_out_of_public_partition(self):
        self.entries[0]['mode'] = '0700'
        self.write_catalog()
        features = self.inspect()['projection_privacy_partition']
        self.assertEqual(features['restricted_roots']['sample'], ['dir'])
        self.assertEqual(features['restricted_paths_including_descendants']['sample'],
                         ['dir', 'dir/file', 'dir/link'])
        self.assertFalse(features['runtime_partition_admitted'])

    def test_private_authored_root_covers_every_path(self):
        self.write_catalog()
        self.plan['root']['mode'] = '0700'
        self.plan_path.write_text(json.dumps(self.plan))
        features = self.inspect()['projection_privacy_partition']
        self.assertEqual(features['restricted_roots']['sample'], ['.'])
        self.assertEqual(features['restricted_paths_including_descendants']['count'], 3)
        self.assertFalse(features['runtime_partition_admitted'])

    def test_projected_native_mode_pairs_report_only_public_candidates(self):
        self.entries[1]['mode'] = '0755'
        self.write_catalog()
        features = self.inspect()['projection_privacy_partition']
        self.assertEqual(features['public_path_native_mode_pairs'],
                         [dict(type='file', authored_mode='0755', native_mode='0644',
                               count=1, sample=['dir/file'])])
        self.entries[0]['mode'] = '0700'
        self.write_catalog()
        self.assertEqual(self.inspect()['projection_privacy_partition']['public_path_native_mode_pairs'], [])

    def test_diagnostic_flags_alias_group_crossing_private_ancestor(self):
        (self.tree / 'public').mkdir(mode=0o755)
        os.link(self.file, self.tree / 'public/alias')
        self.entries += [entry('public', 'directory', '0755'), entry('public/alias')]
        self.entries[0]['mode'] = '0700'
        self.write_catalog([['dir/file', 'public/alias']])
        alias = self.inspect()['projection_privacy_partition']['cross_partition_authored_alias_groups']
        self.assertEqual(alias, {'count': 1, 'sample': [{'count': 2, 'sample': ['dir/file', 'public/alias']}]})
        (self.prefix / 'output').mkdir(mode=0o700)
        with self.assertRaisesRegex(ValueError, 'privacy boundary'):
            self.project()

    def project(self):
        projector = coverage.load('project_cli', SOURCE.with_name('project-cli-image.py'))
        aliases = {name: tuple(group) for group in self.plan['regular_aliases'] for name in group}
        entries = {row['path']: row for row in self.entries}
        payloads = {name: dict(size='7', sha256=hashlib.sha256(b'payload').hexdigest())
                    for name, row in entries.items() if row['type'] == 'file'}
        bundle = dict(entries=entries, envelope=self.plan, aliases=aliases, metadata={}, payloads=payloads)
        contract = projector.contract
        with contract.opened(self.tree, contract.DIRECTORY) as source, \
                contract.opened(self.prefix / 'output', contract.DIRECTORY) as output:
            return projector.build_view(source, output, bundle, (os.getuid(), os.getgid()))

    def test_copy_preserves_public_aliases_and_omits_private_descendants(self):
        output = self.prefix / 'output'
        output.mkdir(mode=0o700)
        (self.tree / 'hidden').mkdir()
        (self.tree / 'hidden/data').write_bytes(b'payload')
        (self.tree / 'data').write_bytes(b'payload')
        os.link(self.file, self.tree / 'alias')
        self.entries[1]['mode'] = '6755'
        self.entries += [entry('alias', mode='6755'), entry('hidden', 'directory', '0700'),
                         entry('hidden/data'), entry('data')]
        self.write_catalog([['alias', 'dir/file']])
        self.assertEqual(self.project(), dict(public_entries=5, restricted_entries=2,
                                              restricted_roots=1, runtime_admitted=False))
        tree = output / 'tree'
        self.addCleanup((tree / 'dir').chmod, 0o700)
        self.addCleanup(tree.chmod, 0o700)
        self.assertFalse(os.path.lexists(tree / 'hidden'))
        self.assertEqual(os.readlink(tree / 'dir/link'), 'file')
        self.assertTrue((tree / 'alias').samefile(tree / 'dir/file'))
        self.assertFalse((tree / 'alias').samefile(self.file))
        for path in (tree, tree / 'dir', tree / 'alias'):
            self.assertEqual(path.stat().st_mode & 0o7777, 0o555)
        self.assertEqual((tree / 'data').stat().st_mode & 0o7777, 0o444)
        self.assertEqual(self.file.stat().st_mode & 0o7777, 0o644)
        self.assertEqual(self.file.stat().st_nlink, 2)

    def test_projection_refuses_overwrite_and_changed_source(self):
        output = self.prefix / 'output'
        output.mkdir(mode=0o700)
        self.write_catalog()
        (output / 'existing').write_bytes(b'keep')
        with self.assertRaisesRegex(ValueError, 'empty private destination'):
            self.project()
        self.assertEqual((output / 'existing').read_bytes(), b'keep')
        (output / 'existing').unlink()
        self.file.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'payload differs'):
            self.project()
        self.assertEqual(list(output.iterdir()), [])

    def test_native_write_and_symlink_mismatch_detected_without_following(self):
        self.file.chmod(0o666)
        self.link.unlink()
        self.link.symlink_to('/etc/shadow')
        self.write_catalog()
        report = self.inspect()
        self.assertEqual(report['graph']['link_target_mismatch']['sample'], ['dir/link'])
        self.assertEqual(report['native_public_mode_mismatches']['sample'], ['dir/file'])
        self.assertFalse(report['public_projection_structural_candidate_only'])

    def test_changed_catalog_or_tree_type_does_not_succeed(self):
        self.write_catalog()
        self.file.unlink()
        self.file.mkdir()
        report = self.inspect()
        self.assertEqual(report['graph']['type_mismatch']['sample'], ['dir/file'])
        self.assertFalse(report['structural_candidate_only'])
        (self.metadata / 'cli.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'digest mismatch'):
            self.inspect()

    def test_native_stage_and_public_projection_have_different_sticky_leaf_requirements(self):
        sticky = self.tree / 'tmp'
        sticky.mkdir(mode=0o755)
        sticky.chmod(0o1777)
        self.entries.append(entry('tmp', 'directory', '1777'))
        self.write_catalog()
        report = self.inspect()
        self.assertEqual(report['native_stage_empty_sticky_leaves']['sample'], ['tmp'])
        self.assertEqual(report['native_stage_writable_blockers']['count'], 0)
        self.assertFalse(report['public_projection_structural_candidate_only'])
        (sticky / 'unknown').write_bytes(b'extra')
        report = self.inspect()
        self.assertEqual(report['native_stage_writable_blockers']['sample'], ['tmp'])
        self.assertEqual(report['native_stage_empty_sticky_leaves']['count'], 0)

    def test_plan_must_bind_observed_catalog(self):
        self.write_catalog()
        self.plan['declarations_sha256'] = '0' * 64
        self.plan_path.write_text(json.dumps(self.plan))
        self.assertFalse(self.inspect()['authored_plan_matches_catalogs'])


if __name__ == '__main__':
    unittest.main()
