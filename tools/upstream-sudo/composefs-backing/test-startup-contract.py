#!/usr/bin/env python3
"""Check lifecycle evidence and bounded protocol handling without native mounts."""
import copy
import importlib.util
import os
from pathlib import Path
import signal
import stat
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('composefs_startup_contract', HERE / 'startup.py')
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)


def model():
    value = {'kind': 'darling-composefs-startup-lifecycle', 'status': 'completed',
        'startup_owner_joined': True, 'production_startup': False, 'entry_count': 12,
        'all_children_reaped': True, 'outer_mounts_unchanged': True,
        'same_existing_namespace_through_capture': True, 'upstream_gc_lifetime_verified': True,
        'cases': {}, **api.backing.UNQUALIFIED}
    for name in api.CASES:
        row = {'name': name, 'status': 'completed', 'startup_owner_joined': True,
            'all_children_reaped': True, 'namespace_retired': True, 'outside_mountpoint_empty': True,
            'root_fixture_removed': True,
            'production_startup': False, 'retired_gc': {'selected_unique_retained': False,
                'selected_image_retained': False, 'remaining_generation_preserved': True}, **api.backing.UNQUALIFIED}
        row['terminal'] = {'returncode': 72 if name == 'helper-failure' else 71 if name == 'capture-failure'
            else -signal.SIGKILL if name == 'parent-kill' else 0, 'parent_reaped': True,
            'terminal_stdout_empty': True, 'launchd': {'reaped': True}}
        if name == 'helper-failure':
            row.update(helper_failure_refused=True, capture_entered=False, readiness_published=False,
                helper_failure_no_attachment_observed=True)
        else:
            row.update(capture_released_after_source_fd_observation=True,
                mount_trace={'source_fd_observed': True, 'proc_path_fallback_observed': False})
            if name == 'capture-failure':
                row.update(post_mutation_failure_terminal=True, capture_entered=True, readiness_published=False)
            else:
                row.update(live_gc={'selected_unique_retained': True, 'selected_image_retained': True},
                    owner={'namespace_unchanged': True, 'no_data_descriptor_before_release': True})
                if name == 'parent-kill':
                    row['abrupt_parent_death_observed'] = True
                else:
                    row['observations'] = {'checks': 1, 'entry_count': 12, 'child_status': 0,
                        'runtime_admitted': False, 'production_startup': False,
                        **{key: True for key in ('child_reaped', 'typed_handoff_completed',
                            'startup_owner_consumed', 'native_transition_completed', 'descriptors_retired',
                            'explicit_guest_policy_enforced', 'shared_paths_and_descriptions',
                            'signal_mask_restored', 'launchd_access_denied', 'instance_mount_namespace_preserved')}}
        if name == 'namespace-pin':
            row.update(namespace_only_gc={'selected_unique_retained': True, 'selected_image_retained': True},
                namespace_pin_outlived_all_processes=True, namespace_pin_closed=True)
        value['cases'][name] = row
    return value


class EvidenceContract(unittest.TestCase):
    def test_startup_requires_strict_helper_contract_before_handoff(self):
        target, selected = Path('/unused-composefs-target'), 'a' * 64
        value = {'schema': 1, 'command': 'mount', 'ok': True, 'digest': selected,
            'target': str(target), 'userspace_handles_closed': True,
            'erofs_source_fd_required': True, 'proc_source_fallback': False}
        phase = {'helper': value, 'helper_reaped': True, 'phase': 'mounted'}
        self.assertEqual(api.helper_value(phase, selected, target), value)
        for field in ('erofs_source_fd_required', 'proc_source_fallback'):
            for replacement in (None, 0, 1, 'true', not value[field]):
                changed = {**phase, 'helper': {**value, field: replacement}}
                with self.subTest(field=field, replacement=replacement), self.assertRaises(ValueError):
                    api.helper_value(changed, selected, target)
        legacy = {key: item for key, item in value.items() if key not in
                  ('erofs_source_fd_required', 'proc_source_fallback')}
        legacy['source_fd_path_requires_external_observation'] = True
        with self.assertRaises(ValueError):
            api.helper_value({**phase, 'helper': legacy}, selected, target)

    def test_complete_lifecycle_has_only_bounded_component_join(self):
        value = model()
        api.validate_result(value)
        self.assertEqual(set(value['cases']), set(api.CASES))
        self.assertFalse(value['production_startup'])
        self.assertTrue(all(value[key] is False for key in api.backing.UNQUALIFIED))

    def test_missing_case_and_wrong_terminal_status_are_refused(self):
        for name in api.CASES:
            value = model()
            del value['cases'][name]
            with self.subTest(case=name, change='missing'), self.assertRaises(ValueError):
                api.validate_result(value)
            value = model()
            value['cases'][name]['terminal']['returncode'] = 1
            with self.subTest(case=name, change='status'), self.assertRaises(ValueError):
                api.validate_result(value)

    def test_qualification_fields_require_literal_false_at_both_levels(self):
        for flag in api.backing.UNQUALIFIED:
            for substitute in (True, 0, None):
                value = model()
                value[flag] = substitute
                with self.subTest(flag=flag, value=substitute, level='overall'), self.assertRaises(ValueError):
                    api.validate_result(value)
                value = model()
                value['cases']['normal'][flag] = substitute
                with self.subTest(flag=flag, value=substitute, level='case'), self.assertRaises(ValueError):
                    api.validate_result(value)

    def test_namespace_pin_cannot_be_treated_as_retired_while_open(self):
        for key in ('namespace_pin_outlived_all_processes', 'namespace_pin_closed'):
            value = model()
            value['cases']['namespace-pin'][key] = False
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.validate_result(value)
        value = model()
        value['cases']['namespace-pin']['namespace_only_gc']['selected_unique_retained'] = False
        with self.assertRaises(ValueError):
            api.validate_result(value)

    def test_capture_requires_source_fd_gate_and_namespace_continuity(self):
        for name in ('normal', 'capture-failure', 'parent-kill', 'namespace-pin'):
            for key, substitute in (('source_fd_observed', False), ('proc_path_fallback_observed', True)):
                value = model()
                value['cases'][name]['mount_trace'][key] = substitute
                with self.subTest(case=name, flag=key), self.assertRaises(ValueError):
                    api.validate_result(value)
        value = model()
        value['cases']['normal']['owner']['namespace_unchanged'] = False
        with self.assertRaises(ValueError):
            api.validate_result(value)

    def test_terminal_failure_never_publishes_owner_readiness(self):
        for name in ('helper-failure', 'capture-failure'):
            value = model()
            value['cases'][name]['readiness_published'] = True
            with self.subTest(case=name), self.assertRaises(ValueError):
                api.validate_result(value)

    def test_gc_and_reaping_are_required_even_after_successful_handoff(self):
        changes = (('all_children_reaped', False), ('namespace_retired', False),
                   ('outside_mountpoint_empty', False))
        for key, substitute in changes:
            value = model()
            value['cases']['normal'][key] = substitute
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.validate_result(value)

        value = model()
        value['cases']['normal']['retired_gc']['selected_unique_retained'] = True
        with self.assertRaises(ValueError):
            api.validate_result(value)
        for phase in ('live_gc', 'retired_gc'):
            value = model()
            value['cases']['normal'][phase]['selected_image_retained'] = phase != 'live_gc'
            with self.subTest(phase=phase, target='image'), self.assertRaises(ValueError):
                api.validate_result(value)

    def test_each_case_requires_literal_fixture_removal_evidence(self):
        for name in api.CASES:
            for substitute in (None, False, 1):
                value = model()
                if substitute is None:
                    del value['cases'][name]['root_fixture_removed']
                else:
                    value['cases'][name]['root_fixture_removed'] = substitute
                with self.subTest(case=name, evidence=substitute), self.assertRaises(ValueError):
                    api.validate_result(value)

    def test_selected_entry_count_and_real_child_denial_cannot_be_dropped(self):
        for key, substitute in (('entry_count', 11), ('checks', True), ('child_status', False),
                                ('launchd_access_denied', False), ('typed_handoff_completed', False)):
            value = model()
            value['cases']['normal']['observations'][key] = substitute
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.validate_result(value)

    def test_helper_refusal_requires_exact_closed_child_receipt(self):
        phase = {'phase': 'helper-refused', 'helper_reaped': True, 'helper_returncode': 2,
            'helper': {'schema': 1, 'command': 'mount', 'ok': False},
            'child_reaped': True, 'child_status': 0}
        api.helper_value(phase, 'a' * 64, Path('/unused'), refused=True)
        for key, substitute in (('helper_reaped', False), ('child_reaped', False), ('helper_returncode', 1)):
            changed = copy.deepcopy(phase)
            changed[key] = substitute
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.helper_value(changed, 'a' * 64, Path('/unused'), refused=True)


class BoundedProtocol(unittest.TestCase):
    def launch(self, body):
        return api.Actor([sys.executable, '-I', '-B', '-c', body], instance=False)

    def test_staged_exchange_and_terminal_reap(self):
        actor = self.launch("import os; os.write(1,b'{\"phase\":\"instance\"}\\n'); "
            "assert os.read(0,1)==b'M'; os.write(1,b'{\"phase\":\"mounted\"}\\n')")
        try:
            self.assertEqual(actor.receive(seconds=2), {'phase': 'instance'})
            actor.release(b'M')
            self.assertEqual(actor.receive(seconds=2), {'phase': 'mounted'})
            terminal = actor.finish(0, seconds=2)
            self.assertTrue(terminal['parent_reaped'])
            self.assertTrue(terminal['terminal_stdout_empty'])
        finally:
            actor.close()

    def test_terminal_stdout_is_not_silently_ignored(self):
        actor = self.launch("import os; os.write(1,b'not a terminal receipt')")
        try:
            with self.assertRaises(ValueError):
                actor.finish(71, seconds=2)
        finally:
            actor.close()
        self.assertTrue(actor.reaped)

    def test_deadline_kills_and_reaps_unresponsive_actor(self):
        actor = self.launch("import time; time.sleep(30)")
        try:
            with self.assertRaises(ValueError):
                actor.receive(seconds=0.05)
        finally:
            actor.close()
        self.assertTrue(actor.reaped)
        self.assertEqual(actor.process.returncode, -signal.SIGKILL)

    def test_output_bound_also_covers_stderr(self):
        actor = self.launch("import os; os.write(2,b'x' * (256 * 1024)); os.read(0,1)")
        try:
            with self.assertRaises(ValueError):
                actor.receive(seconds=2)
        finally:
            actor.close()
        self.assertTrue(actor.reaped)

    def test_actor_does_not_inherit_directory_or_namespace_pins(self):
        with tempfile.TemporaryDirectory() as directory:
            pins = [os.open(directory, os.O_RDONLY | os.O_DIRECTORY),
                    os.open('/proc/self/ns/mnt', os.O_RDONLY)]
            try:
                for descriptor in pins:
                    os.set_inheritable(descriptor, True)
                actor = self.launch("import json, os\n"
                    "inherited = []\n"
                    "for descriptor in " + repr(pins) + ":\n"
                    "    try:\n"
                    "        os.fstat(descriptor)\n"
                    "    except OSError:\n"
                    "        continue\n"
                    "    inherited.append(descriptor)\n"
                    "print(json.dumps({'inherited': inherited}), flush=True)\n")
                try:
                    self.assertEqual(actor.receive(seconds=2), {'inherited': []})
                    self.assertTrue(actor.finish(0, seconds=2)['parent_reaped'])
                finally:
                    actor.close()
            finally:
                for descriptor in pins:
                    os.close(descriptor)


class CaseFixtureCleanup(unittest.TestCase):
    def setUp(self):
        # These are synthetic protected metadata and phase observations. The
        # real _case control flow runs, but no native mount or root cleanup does.
        self.events = []
        self.state = SimpleNamespace(st_dev=10, st_ino=20, st_uid=0, st_gid=0,
                                     st_mode=stat.S_IFDIR | 0o700)
        self.root = mock.MagicMock(spec=Path)
        self.root.parent, self.root.name = Path('/root'), 'darling-image-control-modeled'
        self.root.__str__.return_value = '/root/' + self.root.name
        self.root.lstat.return_value = self.state
        self.root.exists.return_value = True
        target = mock.MagicMock(spec=Path)
        target.__str__.return_value = str(self.root) + '/mounted'
        target.iterdir.return_value = iter(())
        self.root.__truediv__.side_effect = lambda name: target if name == 'mounted' else Path(str(self.root)) / name
        self.actor = mock.Mock()
        self.actor.close.side_effect = lambda: self.events.append('actor-close')
        self.actor.receive.return_value = {}
        self.actor.finish.return_value = model()['cases']['helper-failure']['terminal']
        self.probe = mock.Mock()
        self.probe.call.return_value = {'images': {'a': {'digest': 'a' * 64, 'object_path': '/modeled-image'}}}
        self.cleanup = mock.Mock(side_effect=self.remove_root)
        self.open = mock.Mock(side_effect=lambda path, flags: 91 if str(path).startswith('/proc/') else 90)
        self.close = mock.Mock(side_effect=lambda descriptor: self.events.append(('close', descriptor)))
        self.mkdir = mock.Mock(return_value=str(self.root))
        self.outer, self.namespace = {'device': 1, 'inode': 2}, {'device': 3, 'inode': 4}
        self.enterContext(mock.patch.multiple(api.os, open=self.open, close=self.close,
            fstat=mock.Mock(side_effect=lambda descriptor: self.state if descriptor == 90 else
                SimpleNamespace(st_dev=3, st_ino=4))))
        self.enterContext(mock.patch.object(api.tempfile, 'mkdtemp', self.mkdir))
        self.enterContext(mock.patch.object(api.native, 'cleanup', self.cleanup))
        self.actor_factory = mock.Mock(return_value=self.actor)
        self.enterContext(mock.patch.multiple(api,
            Path=mock.Mock(side_effect=lambda value: self.root if str(value) == str(self.root) else Path(value)),
            Actor=self.actor_factory, instance_observation=mock.Mock(return_value={'namespace': self.namespace}),
            helper_value=mock.Mock(return_value={'ok': False}), gc_observation=mock.Mock(return_value={}),
            namespace_identity=mock.Mock(return_value=self.outer)))
        self.probe_factory = mock.Mock(return_value=self.probe)
        self.enterContext(mock.patch.multiple(api.backing, Probe=self.probe_factory,
            partition=mock.Mock(return_value={}), object_path=mock.Mock(return_value=Path('/modeled-image')),
            trace_observation=mock.Mock(return_value={'events': []})))
        self.fixture = {'probe': '/modeled-probe', 'consumer': '/modeled-consumer',
            'runtime': {'loader': '/modeled-loader', 'library_path': '/modeled-runtime'},
            'generations': {'a': {'tree': '/modeled-a', 'selection': {'directory': '/modeled-generation',
                'generation_id': 'a' * 64, 'manifest_sha256': 'b' * 64}}, 'b': {'tree': '/modeled-b'}}}

    def remove_root(self, root, pin):
        self.assertIs(root, self.root)
        self.assertEqual(pin, 90)
        self.events.append('cleanup')
        self.root.exists.return_value = False

    def case(self, name='helper-failure'):
        return api._case(Path('/root/darling-image-control-outer'), self.fixture, 1001, 1001, name, self.outer)

    def test_case_delegates_cleanup_to_original_pinned_root(self):
        result = self.case()
        self.assertEqual(result['status'], 'completed')
        self.assertIs(result['startup_owner_joined'], True)
        self.assertIs(result['root_fixture_removed'], True)
        self.mkdir.assert_called_once_with(prefix='darling-image-control-', dir='/root')
        self.open.assert_called_once_with(self.root, api.native.DIRECTORY)
        self.cleanup.assert_called_once_with(self.root, 90)
        self.assertEqual(self.events, ['actor-close', 'cleanup', ('close', 90)])
        self.assertEqual(result['fixture'], {'path': str(self.root), 'identity': [10, 20],
            'uid': 0, 'gid': 0, 'mode': 0o700, 'object_limit': 256, 'total_byte_limit': 64 * 1024**2})

    def test_namespace_pin_and_actor_retire_before_failed_case_fixture(self):
        self.actor.release.side_effect = ValueError('interrupted before mount')
        result = self.case('namespace-pin')
        self.assertEqual(result['status'], 'failed')
        self.assertIs(result['startup_owner_joined'], False)
        self.assertIs(result['namespace_pin_closed'], True)
        self.assertIs(result['root_fixture_removed'], True)
        self.assertEqual(self.events, ['actor-close', ('close', 91), 'cleanup', ('close', 90)])

    def test_actor_cleanup_failure_prevents_fixture_removal(self):
        self.actor.release.side_effect = ValueError('interrupted before mount')
        self.actor.close.side_effect = ValueError('actor not retired')
        result = self.case('namespace-pin')
        self.assertEqual(result['status'], 'failed')
        self.assertIs(result['all_children_reaped'], False)
        self.assertIs(result['startup_owner_joined'], False)
        self.assertIs(result['root_fixture_removed'], False)
        self.cleanup.assert_not_called()
        self.assertEqual(self.events, [('close', 91), ('close', 90)])

    def test_cleanup_failure_revokes_completed_case_join(self):
        self.cleanup.side_effect = ValueError('fixture object bound exceeded')
        result = self.case()
        self.assertIs(result['namespace_retired'], True)
        self.assertIs(result['all_children_reaped'], True)
        self.assertEqual(result['status'], 'failed')
        self.assertIs(result['startup_owner_joined'], False)
        self.assertIs(result['root_fixture_removed'], False)
        self.assertIn('fixture object bound exceeded', result['cleanup_error'])
        self.assertEqual(self.events, ['actor-close', ('close', 90)])

    def test_cleanup_success_requires_observed_root_removal(self):
        self.cleanup.side_effect = None
        result = self.case()
        self.assertIs(result['namespace_retired'], True)
        self.assertEqual(result['status'], 'failed')
        self.assertIs(result['startup_owner_joined'], False)
        self.assertIs(result['root_fixture_removed'], False)
        self.assertIn('survived bounded cleanup', result['cleanup_error'])

    def test_foreign_fixture_owner_is_refused_before_build_or_actor(self):
        self.state.st_uid = 1000
        self.cleanup.side_effect = ValueError('modeled native cleanup ownership refusal')
        result = self.case()
        self.assertEqual(result['status'], 'failed')
        self.assertIn('fixture protection or identity differs', result['error'])
        self.assertIs(result['root_fixture_removed'], False)
        self.probe_factory.assert_not_called()
        self.actor_factory.assert_not_called()
        self.assertEqual(self.events, [('close', 90)])


class AuthoredObjectPartition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Use the actual authorship sizes for both existing profiles. Only the
        # protected native file observation is modeled: these tests do not
        # qualify root ownership, fs-verity, Composefs or upstream collection.
        cls.fixtures = {}
        for authority in (False, True):
            rows = {}
            for generation in ('a', 'b'):
                unused_policy, unused_bytes, expected = api.backing.fixture_module.authored(
                    b'inert partition fixture', generation, authority=authority)
                rows[generation] = {'expected': expected}
            cls.fixtures[authority] = {'generations': rows}

    def inputs(self, authority):
        fixture = copy.deepcopy(self.fixtures[authority])
        repo = Path('/model-composefs-repository')
        images, native_sizes = {}, {}
        for generation, unique_digest, unique_path in (
                ('a', '1' * 64, api.backing.fixture_module.A_ONLY),
                ('b', '2' * 64, api.backing.fixture_module.B_ONLY)):
            expected = fixture['generations'][generation]['expected']
            objects = []
            for digest, relative in ((unique_digest, unique_path), ('3' * 64, api.backing.fixture_module.SHARED)):
                path = str(repo / 'objects' / digest[:2] / digest[2:])
                objects.append({'digest': digest, 'path': path, 'size': expected[relative]['size']})
                native_sizes[path] = expected[relative]['size']
            digest = generation * 64
            images[generation] = {'digest': digest, 'ref': generation,
                'format': {'composefs_version': 1, 'erofs_block_size': 4096},
                'object_path': str(repo / 'objects' / digest[:2] / digest[2:]), 'objects': objects,
                'verity': {'digest': digest, 'descriptor_version': 1, 'hash_algorithm': 'sha256',
                    'block_size': 4096, 'salt_size': 0, 'descriptor_digest_matches': True}}
        return repo, {'images': images}, fixture, native_sizes

    def partition(self, inputs):
        repo, built, fixture, native_sizes = inputs
        def observed(unused_repo, path):
            return SimpleNamespace(lstat=lambda: SimpleNamespace(st_size=native_sizes[path]))
        with mock.patch.object(api.backing, 'object_path', side_effect=observed):
            return api.backing.partition(repo, built, fixture)

    def test_both_actual_authorship_profiles_keep_exact_shared_size(self):
        for authority, expected in ((False, 4 * 1024**2), (True, 64 * 1024)):
            with self.subTest(authority=authority):
                result = self.partition(self.inputs(authority))
                self.assertEqual([row['size'] for row in result['shared']], [expected])
                self.assertEqual(result['distinct_external_objects'], 3)
                self.assertEqual(result['per_generation_external_objects'], {'a': 2, 'b': 2})

    def test_authored_generations_must_agree_before_shared_size_is_accepted(self):
        for authority in (False, True):
            inputs = self.inputs(authority)
            inputs[2]['generations']['b']['expected'][api.backing.fixture_module.SHARED]['size'] += 1
            with self.subTest(authority=authority), self.assertRaisesRegex(ValueError, 'authored shared fixture sizes differ'):
                self.partition(inputs)

    def test_other_profile_size_is_not_an_allowlist_fallback(self):
        for authority, wrong_size in ((False, 64 * 1024), (True, 4 * 1024**2)):
            inputs = self.inputs(authority)
            for generation in ('a', 'b'):
                inputs[2]['generations'][generation]['expected'][api.backing.fixture_module.SHARED]['size'] = wrong_size
            with self.subTest(authority=authority), self.assertRaisesRegex(ValueError, 'external fixture object sizes differ'):
                self.partition(inputs)

    def test_shared_expectations_must_be_positive_integers(self):
        for substitute in (0, -1, True, '65536'):
            inputs = self.inputs(True)
            for generation in ('a', 'b'):
                inputs[2]['generations'][generation]['expected'][api.backing.fixture_module.SHARED]['size'] = substitute
            with self.subTest(value=substitute), self.assertRaisesRegex(ValueError, 'authored shared fixture sizes differ'):
                self.partition(inputs)

    def test_reported_object_size_still_requires_matching_native_observation(self):
        inputs = self.inputs(True)
        common = inputs[1]['images']['a']['objects'][1]
        inputs[3][common['path']] += 1
        with self.assertRaisesRegex(ValueError, 'external object size differs'):
            self.partition(inputs)

    def test_one_unique_object_per_generation_remains_required(self):
        inputs = self.inputs(True)
        extra = copy.deepcopy(inputs[1]['images']['a']['objects'][0])
        extra.update(digest='4' * 64, path=str(inputs[0] / 'objects' / '44' / ('4' * 62)))
        inputs[1]['images']['a']['objects'].append(extra)
        inputs[3][extra['path']] = extra['size']
        with self.assertRaisesRegex(ValueError, 'external object sharing partition differs'):
            self.partition(inputs)


if __name__ == '__main__':
    unittest.main()
