#!/usr/bin/env python3
"""Check lifecycle evidence and bounded protocol handling without native mounts."""
import copy
import ctypes
import errno
import importlib.util
import json
import os
from pathlib import Path
import signal
import stat
import sys
import socket
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('composefs_startup_contract', HERE / 'startup.py')
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)


def model_selector(name, image='a' * 64, root=None):
    expected = api.selector_author.authored('a' * 32, 'b' * 64, image, api.VOLUME_ID, 'f' * 64, 1001, 1001,
        guest_device=301, guest_stat_source='backing-observation',
        guest_stat_flags=0, guest_stat_generation=57)
    path = (root or '/root/darling-image-control-' + name) + '/installed/selection.json'
    published = {'status': 'selection-published-unadmitted', 'publication_attempted': True,
        'selection_published': True, 'native_root_protection_observed': True, 'development_untrusted': False,
        'image_fsverity_measured': True, 'pending_cleanup': 'published-retained',
        'selection_sha256': api.backing.sha256(api.encoded(expected)), 'selection_path': path,
        'trusted_selection_qualified': False, **api.selector_author.contract.FALSE_QUALIFICATIONS}
    record = dict(expected)
    if name == 'selection-mismatch':
        record['volume_id'] = '0' * 32
    elif name == 'launcher-mismatch':
        record['launcher_uid'] += 1
    elif name == 'helper-hash-mismatch':
        record['helper_sha256'] = '1' + record['helper_sha256'][1:]
    raw = b'{invalid-selection\n' if name == 'malformed-selection' else api.encoded(record)
    before = {'present': True, 'path': path, 'identity': [10, 20], 'uid': 0, 'gid': 0,
        'mode': 0o600, 'links': 1, 'bytes': len(raw), 'sha256': api.backing.sha256(raw),
        'record': None if name == 'malformed-selection' else record}
    if name == 'missing-selection':
        before = {'present': False, 'path': path}
    after = copy.deepcopy(before)
    if name == 'stale-selection':
        after['identity'][1] += 1
    return {'expected': expected, 'publication': published, 'before': before, 'after': after}


def model():
    # Deliberately modeled receipt; acceptance tests cannot qualify native mounts.
    value = {'kind': 'darling-composefs-startup-lifecycle', 'status': 'completed',
        'startup_owner_joined': True, 'startup_coordinator_joined': True, 'installed_selector_joined': True,
        'production_startup': False, 'entry_count': 12,
        'all_children_reaped': True, 'outer_mounts_unchanged': True,
        'same_existing_namespace_through_capture': True, 'upstream_gc_lifetime_verified': True,
        'cases': {}, **api.backing.UNQUALIFIED}
    for name in api.CASES:
        row = {'name': name, 'status': 'completed', 'startup_owner_joined': True,
            'startup_coordinator_joined': True, 'installed_selector_joined': True, 'all_children_reaped': True,
            'namespace_retired': True, 'outside_mountpoint_empty': True, 'root_fixture_removed': True,
            'production_startup': False, 'retired_gc': {'selected_unique_retained': False,
                'selected_image_retained': False, 'remaining_generation_preserved': True}, **api.backing.UNQUALIFIED}
        subject = 'b' if name == 'capture-failure' else 'a'
        row.update(independently_selected_digest=subject * 64, collection_subject_digest=subject * 64,
            collection_subject_generation=subject, preserved_generation='a' if subject == 'b' else 'b')
        row.update(selector=model_selector(name, subject * 64), installed_helper_sha256='f' * 64,
                   fixture={'path': '/root/darling-image-control-' + name})
        installed = row['fixture']['path'] + '/installed'
        row['command'] = ['/modeled-consumer', '--startup-owner', installed + '/generation', 'a' * 32,
            'b' * 64, installed + '/image', subject * 64, installed + '/mount', '1001', '1001',
            installed, '/modeled-lower', '/modeled-prefix']
        row['terminal'] = {'returncode': 72 if name in api.FACTORY_ERRORS else
            71 if name in ('helper-failure', 'capture-failure', 'helper-timeout') else
            -signal.SIGKILL if name in ('parent-kill', 'helper-parent-kill') else 0,
            'parent_reaped': True, 'terminal_stdout_empty': True, 'launchd': {'reaped': True}}
        if name in api.FACTORY_ERRORS:
            row.update(installation_refused=True, capture_entered=False, readiness_published=False,
                helper_started=False, installation_refusal={'phase': 'installation-refused',
                    'error': api.FACTORY_ERRORS[name], 'child_reaped': True, 'capture_entered': False,
                    'helper_started': False, 'startup_coordinator_joined': True, 'installed_selector_joined': True,
                    'selector_invoked': True, 'descriptors_retired': True,
                    'selector_record_replaced': name == 'stale-selection'})
        elif name == 'helper-failure':
            row.update(helper_failure_refused=True, capture_entered=False, readiness_published=False,
                helper_failure_uses_real_binary=True, repository_metadata_restored=True)
            row['terminal']['stderr'] = 'Cannot complete protected Composefs startup: helper: Invalid argument (errno=22)\n'
        elif name in api.BLOCKED_HELPER_CASES:
            row.update(capture_entered=False, readiness_published=False, observer_repository_lock_retired=True,
                blocked_helper={key: True for key in ('blocked_on_real_repository_lock', 'fixed_abi_only',
                    'legacy_and_control_references_not_inherited', 'inheritable_and_ambient_capabilities_empty',
                    'namespace_unchanged')})
            row['terminal']['observed_helper'] = {'reaped': True,
                'adopted_by_observer': name == 'helper-parent-kill',
                'returncode': -signal.SIGKILL if name == 'helper-parent-kill' else None}
            if name == 'helper-timeout':
                row['bounded_helper_timeout_observed'] = True
                row['terminal']['stderr'] = 'Cannot complete protected Composefs startup: helper: Connection timed out (errno=110)\n'
            else:
                row['helper_parent_death_observed'] = True
        elif name == 'capture-failure':
            row.update(post_mutation_failure_terminal=True, capture_entered=True, readiness_published=False,
                mounted_image_policy_mismatch=True)
        else:
            row.update(live_gc={'selected_unique_retained': True, 'selected_image_retained': True},
                ready={'startup_coordinator_joined': True, 'strict_helper_policy_enforced': True,
                       'installed_selector_joined': True, 'selector_invoked': True,
                       'startup_filesystem_prepared': True, 'legacy_declarations_unused': True,
                       'launchd_pid': 41, 'child_guard_fds': [7], 'startup_process_fds': [8]},
                owner={key: True for key in ('namespace_unchanged', 'no_data_descriptor_before_release',
                    'real_startup_directories_preserved', 'ready_child_guard_retained', 'initial_process_lifetime_retained',
                    'namespace_reservation_exclusive')})
            row['initial'] = {'launchd_pid': 41}
            row['owner']['pidfd_processes'] = {'7': 41, '8': 41}
            if name == 'parent-kill':
                row['abrupt_parent_death_observed'] = True
            else:
                row['observations'] = {'checks': 1, 'entry_count': 12, 'child_status': 0,
                    'runtime_admitted': False, 'production_startup': False,
                    **{key: True for key in ('child_reaped', 'typed_handoff_completed',
                        'startup_owner_consumed', 'native_transition_completed', 'descriptors_retired',
                        'explicit_guest_policy_enforced', 'shared_paths_and_descriptions',
                        'signal_mask_restored', 'launchd_access_denied', 'instance_mount_namespace_preserved',
                        'startup_coordinator_joined', 'real_startup_directories_preserved',
                        'coordinator_ready_guard_completed', 'installed_selector_joined', 'selector_invoked',
                        'startup_filesystem_prepared', 'legacy_declarations_unused', 'initial_process_lifetime_verified',
                        'namespace_reservation_exclusive')}}
        if name == 'namespace-pin':
            row.update(namespace_only_gc={'selected_unique_retained': True, 'selected_image_retained': True},
                namespace_pin_outlived_all_processes=True, namespace_pin_closed=True)
        value['cases'][name] = row
    return value


class EvidenceContract(unittest.TestCase):
    def test_complete_lifecycle_has_only_bounded_component_join(self):
        value = model()
        api.validate_result(value)
        self.assertEqual(set(value['cases']), set(api.CASES))
        self.assertEqual(len(value['cases']), 16)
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

    def test_coordinator_join_requires_literal_true_at_both_levels(self):
        for replacement in (False, 1, None):
            value = model()
            value['startup_coordinator_joined'] = replacement
            with self.subTest(level='overall', replacement=replacement), self.assertRaises(ValueError):
                api.validate_result(value)
            for name in api.CASES:
                value = model()
                value['cases'][name]['startup_coordinator_joined'] = replacement
                with self.subTest(case=name, replacement=replacement), self.assertRaises(ValueError):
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

    def test_ready_requires_strict_coordinator_and_preserved_namespace_owners(self):
        for name in ('normal', 'parent-kill', 'namespace-pin'):
            for section, key in (('ready', 'strict_helper_policy_enforced'), ('ready', 'startup_coordinator_joined'),
                    ('ready', 'installed_selector_joined'), ('ready', 'selector_invoked'),
                    ('ready', 'startup_filesystem_prepared'), ('ready', 'legacy_declarations_unused'),
                    ('owner', 'namespace_unchanged'), ('owner', 'real_startup_directories_preserved'),
                    ('owner', 'ready_child_guard_retained'), ('owner', 'initial_process_lifetime_retained'),
                    ('owner', 'namespace_reservation_exclusive')):
                value = model()
                value['cases'][name][section][key] = False
                with self.subTest(case=name, section=section, key=key), self.assertRaises(ValueError):
                    api.validate_result(value)

    def test_selected_process_pidfd_must_bind_original_waiting_child(self):
        for name in ('normal', 'parent-kill', 'namespace-pin'):
            for change in ('missing', 'wrong-child', 'alias', 'initial-child'):
                value = model()
                row = value['cases'][name]
                if change == 'missing':
                    row['ready'].pop('startup_process_fds')
                elif change == 'wrong-child':
                    row['owner']['pidfd_processes']['8'] = 42
                elif change == 'alias':
                    row['ready']['startup_process_fds'] = [7]
                else:
                    row['initial']['launchd_pid'] = 42
                with self.subTest(case=name, change=change), self.assertRaises(ValueError):
                    api.validate_result(value)

    def test_terminal_failure_never_publishes_owner_readiness(self):
        for name in ('helper-failure', 'capture-failure', *api.FACTORY_ERRORS, *api.BLOCKED_HELPER_CASES):
            value = model()
            value['cases'][name]['readiness_published'] = True
            with self.subTest(case=name), self.assertRaises(ValueError):
                api.validate_result(value)

    def test_gc_and_reaping_are_required_even_after_successful_handoff(self):
        for key in ('all_children_reaped', 'namespace_retired', 'outside_mountpoint_empty'):
            value = model()
            value['cases']['normal'][key] = False
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.validate_result(value)
        for phase in ('live_gc', 'retired_gc'):
            for key in ('selected_image_retained', 'selected_unique_retained'):
                value = model()
                value['cases']['normal'][phase][key] = phase != 'live_gc'
                with self.subTest(phase=phase, key=key), self.assertRaises(ValueError):
                    api.validate_result(value)

    def test_gc_subject_must_follow_actual_selected_image_including_capture_refusal(self):
        for name in api.CASES:
            for key, replacement in (('collection_subject_digest', 'f' * 64),
                    ('collection_subject_generation', 'a' if name == 'capture-failure' else 'b'),
                    ('preserved_generation', 'b' if name == 'capture-failure' else 'a')):
                value = model()
                value['cases'][name][key] = replacement
                with self.subTest(case=name, key=key), self.assertRaises(ValueError):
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
                                ('launchd_access_denied', False), ('typed_handoff_completed', False),
                                ('coordinator_ready_guard_completed', False)):
            value = model()
            value['cases']['normal']['observations'][key] = substitute
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.validate_result(value)

    def test_installation_refusal_requires_exact_errno_and_reaped_child(self):
        for name in api.FACTORY_ERRORS:
            phase = model()['cases'][name]['installation_refusal']
            api.installation_refusal(phase, name)
            for key, substitute in (('child_reaped', False), ('helper_started', True),
                    ('capture_entered', True), ('error', 0), ('error', False),
                    ('startup_coordinator_joined', False), ('installed_selector_joined', False),
                    ('descriptors_retired', False), ('selector_invoked', False),
                    ('selector_record_replaced', name != 'stale-selection')):
                with self.subTest(case=name, key=key), self.assertRaises(ValueError):
                    api.installation_refusal({**phase, key: substitute}, name)

    def test_native_helper_errno_and_terminal_boundary_cannot_be_masked(self):
        for name in ('helper-failure', 'helper-timeout'):
            for text in ('', 'Cannot complete protected Composefs startup: capture: failure (errno=22)\n',
                    'Cannot complete protected Composefs startup: helper: failure (errno=5)\n'):
                value = model()
                value['cases'][name]['terminal']['stderr'] = text
                with self.subTest(case=name, diagnostic=text), self.assertRaises(ValueError):
                    api.validate_result(value)
        value = model()
        value['cases']['helper-failure']['repository_metadata_restored'] = False
        with self.assertRaises(ValueError):
            api.validate_result(value)

    def test_blocked_real_helper_requires_fixed_abi_caps_and_exact_retirement(self):
        for name in api.BLOCKED_HELPER_CASES:
            for key in model()['cases'][name]['blocked_helper']:
                value = model()
                value['cases'][name]['blocked_helper'][key] = False
                with self.subTest(case=name, key=key), self.assertRaises(ValueError):
                    api.validate_result(value)
            for key in ('reaped', 'adopted_by_observer'):
                value = model()
                value['cases'][name]['terminal']['observed_helper'][key] = not value['cases'][name]['terminal']['observed_helper'][key]
                with self.subTest(case=name, key=key), self.assertRaises(ValueError):
                    api.validate_result(value)
            value = model()
            value['cases'][name]['observer_repository_lock_retired'] = False
            with self.subTest(case=name, key='lock'), self.assertRaises(ValueError):
                api.validate_result(value)


class InstalledSelectorEvidence(unittest.TestCase):
    def test_selector_join_requires_literal_true_at_both_levels(self):
        for substitute in (False, 1, None):
            for level in ('overall', 'case'):
                value = model()
                target = value if level == 'overall' else value['cases']['normal']
                target['installed_selector_joined'] = substitute
                with self.subTest(level=level, value=substitute), self.assertRaises(ValueError):
                    api.validate_result(value)

    def test_publication_requires_native_measurement_and_no_guest_qualification(self):
        for key, substitute in (('publication_attempted', False), ('selection_published', False),
                ('native_root_protection_observed', False), ('image_fsverity_measured', False),
                ('development_untrusted', True), ('trusted_selection_qualified', True),
                ('selection_sha256', '0' * 64), ('pending_cleanup', 'unknown')):
            row = model()['cases']['normal']
            row['selector']['publication'][key] = substitute
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.validate_selector(row)

    def test_record_bytes_and_protection_cannot_be_replaced_by_a_success_flag(self):
        for key, substitute in (('sha256', '0' * 64), ('bytes', 0), ('uid', 1001),
                ('mode', 0o666), ('links', 2), ('path', '/tmp/selection.json'), ('record', None)):
            row = model()['cases']['normal']
            row['selector']['before'][key] = substitute
            row['selector']['after'][key] = substitute
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.validate_selector(row)

    def test_installed_choice_remains_bound_to_the_independent_actor_arguments(self):
        for index, substitute in ((3, 'c' * 32), (4, 'c' * 64), (6, 'c' * 64),
                (8, '1002'), (9, '1002'), (10, '/different-installation')):
            row = model()['cases']['normal']
            row['command'][index] = substitute
            with self.subTest(index=index), self.assertRaises(ValueError):
                api.validate_selector(row)

    def test_selector_refusals_require_the_controlled_file_observations(self):
        for name in ('missing-selection', 'malformed-selection', 'launcher-mismatch',
                     'helper-hash-mismatch', 'selection-mismatch', 'stale-selection'):
            row = model()['cases'][name]
            api.validate_selector(row)
            del row['selector']['before']
            with self.subTest(case=name), self.assertRaises(ValueError):
                api.validate_selector(row)

    def test_stale_refusal_requires_only_the_protected_inode_to_change(self):
        for change in ('same-inode', 'different-bytes', 'different-mode'):
            row = model()['cases']['stale-selection']
            after = row['selector']['after']
            if change == 'same-inode':
                after['identity'] = row['selector']['before']['identity']
            elif change == 'different-bytes':
                after['sha256'] = '0' * 64
            else:
                after['mode'] = 0o666
            with self.subTest(change=change), self.assertRaises(ValueError):
                api.validate_selector(row)


class ExactDetailCompaction(unittest.TestCase):
    def test_flat_trials_measure_nested_choices_without_reencoding_receipts(self):
        # Cross both index-width boundaries, including escaped JSON, and
        # hide each repeated leaf behind a candidate parent.
        leaves = [str(i) + '"\n\u2603' * 35 for i in range(101)]
        parents = [{'arg': leaf} for leaf in leaves]
        source = {'cases': {'normal': {'build': parents + copy.deepcopy(parents),
                                       'commands': leaves + leaves}}}
        encode = api.encoded
        receipts = 0

        def counted(item):
            nonlocal receipts
            if isinstance(item, dict) and 'detail_table' in item:
                receipts += 1
            return encode(item)

        with mock.patch.object(api, 'encoded', counted):
            packed = api.compact_details(dict(source))
        self.assertEqual([entry['value'] for entry in packed['detail_table']], leaves)
        self.assertEqual(api.expanded_details(packed), source)
        self.assertLessEqual(receipts, 2)

    def test_packing_trials_reuse_source_encodings(self):
        first = {'argv': ['probe', 'x' * 240], 'ok': True}
        second = copy.deepcopy(first)
        source = {'cases': {'normal': {'commands': [first, second, {'ok': False}]}}}
        expected = api.encoded(source)
        encode = api.encoded
        calls = []

        def counted(item):
            if item is first or item is second:
                calls.append(id(item))
            return encode(item)

        with mock.patch.object(api, 'encoded', counted):
            packed = api.compact_details(dict(source))
        self.assertCountEqual(calls, [id(first), id(second)])
        commands = packed['cases']['normal']['commands']
        self.assertEqual(commands[:2], [{'detail_ref': 0}, {'detail_ref': 0}])
        self.assertEqual(api.encoded(api.expanded_details(packed)), expected)
        self.assertEqual(api.encoded(source), expected)

    def transport_envelope(self, table=None, *, raw=None, packed=None):
        if raw is None:
            raw = api.encoded(table)
        if packed is None:
            packed = api.zlib.compress(raw)
        return {'format': 1, 'encoding': 'zlib-base64', 'raw_bytes': len(raw),
            'sha256': api.backing.sha256(raw), 'data': api.base64.b64encode(packed).decode('ascii')}

    def source_shaped_receipt(self, object_count=5, retired_attempts=1):
        # Modeled metadata, not a native receipt. Match probe build/import_tree,
        # run.partition, startup.gc_observation and Probe's stdout_json_at
        # records. Distinct hashes and case roots avoid repetitive-hash filler.
        # The final unlocked observation can follow 25 delayed observations.
        self.assertTrue(2 <= object_count <= 32)
        original = model()
        if isinstance(retired_attempts, int):
            retired_attempts = [retired_attempts] * len(original['cases'])
        self.assertEqual(len(retired_attempts), len(original['cases']))
        self.assertTrue(all(1 <= count <= 26 for count in retired_attempts))
        digest = lambda label: api.backing.sha256(label.encode())
        image_digests = {name: digest('image-' + name) for name in ('a', 'b')}
        shared = [digest('shared-' + str(index)) for index in range(object_count - 1)]
        unique = {name: digest('unique-' + name) for name in ('a', 'b')}
        runtime = ['/root/darling-image-control-runtime/runtime/ld-linux-x86-64.so.2',
            '--library-path', '/root/darling-image-control-runtime/runtime/lib',
            '/root/darling-image-control-runtime/composefs-probe']
        for index, (name, row) in enumerate(original['cases'].items()):
            root = '/root/darling-image-control-' + digest(name)[:8]
            installed, repo = root + '/installed', root + '/installed/repo'
            object_path = lambda item: repo + '/objects/' + item[:2] + '/' + item[2:]
            objects = {generation: [{'digest': item, 'path': object_path(item), 'size': 131089}
                for item in sorted(shared + [unique[generation]])] for generation in ('a', 'b')}
            images = {generation: {'digest': image_digests[generation], 'ref': generation,
                'object_path': object_path(image_digests[generation]), 'objects': objects[generation],
                'format': {'composefs_version': 1, 'erofs_block_size': 4096},
                'verity': {'digest': image_digests[generation], 'descriptor_version': 1,
                    'hash_algorithm': 'sha256', 'block_size': 4096, 'salt_size': 0,
                    'descriptor_digest_matches': True}, 'build_elapsed_ms': 10 + index}
                for generation in ('a', 'b')}
            inventory = {'logical_bytes': 131089 * (object_count + 3), 'allocated_bytes': 4096 * (object_count + 3),
                'files': object_count + 3, 'unique_files': object_count + 3}
            row['build'] = {'schema': 1, 'command': 'build', 'ok': True, 'repository': repo,
                'profile': {'composefs_version': '0.10.1', 'composefs_commit': api.backing.vm.UPSTREAM_REV,
                    'composefs_optional_features': [], 'target': 'x86_64-unknown-linux-gnu',
                    'image_format': 'v1', 'fsverity_algorithm': 'fsverity-sha256-12', 'fsverity_block_size': 4096,
                    'integrity_policy': 'explicit-enabled', 'content_verity': 'require', 'hardlinks': 'tracked',
                    'pre_6_15': False, 'rhel9': False, 'erofs_source_fd_required': True,
                    'proc_source_fallback': False, 'production_activation': False},
                'images': images, 'storage_after_a': inventory, 'storage_after_b': dict(inventory)}
            rows = {item['digest']: item for items in objects.values() for item in items}
            row['external_objects'] = {'a_only': rows[unique['a']], 'b_only': rows[unique['b']],
                'shared': [rows[item] for item in sorted(shared)],
                'distinct_external_objects': object_count + 1,
                'per_generation_external_objects': {'a': object_count, 'b': object_count}}
            subject = row['collection_subject_generation']
            selected = image_digests[subject]
            row.update(independently_selected_digest=selected, collection_subject_digest=selected,
                fixture={'path': root}, selector=model_selector(name, selected, root))
            row['command'] = runtime[:3] + [root + '/consumer', '--startup-owner',
                installed + '/generation', 'a' * 32, 'b' * 64, object_path(selected), selected,
                installed + '/mount', '1001', '1001', installed, root + '/tree-a', root + '/legacy-prefix']
            row['initial'] = {'phase': 'instance', 'host_pid': 100 + index, 'launchd_pid': 41,
                'launchd_waiting': True, 'real_startup_directories': True, 'protocol_fds': [5],
                'startup_directory_fds': [6, 7], 'child_control_fd': 5}
            events = [('build', [repo, root + '/tree-a', root + '/tree-b'], row['build'])]
            row['remove_ref'] = {'schema': 1, 'command': 'remove-ref', 'ok': True,
                'ref': subject, 'previous_target': '../' + selected, 'removed': True}
            events.append(('remove-ref', [repo, subject], row['remove_ref']))
            for field in ('live_gc', 'namespace_only_gc', 'retired_gc'):
                if field not in row:
                    continue
                retained = field != 'retired_gc'
                attempts = [True] if retained else [True] * (retired_attempts[index] - 1) + [False]
                locks = [{'schema': 1, 'command': 'object-lock', 'ok': True,
                    'digest': selected, 'locked': locked} for locked in attempts]
                collected = {'schema': 1, 'command': 'gc', 'ok': True, 'objects_removed': 0 if retained else 1,
                    'objects_bytes': 0 if retained else 131089, 'images_pruned': 0 if retained else 1,
                    'streams_pruned': 0, 'storage': dict(inventory)}
                row[field].update(image_lock=locks[-1], lock_observations=locks, gc=collected,
                    presence={item: retained if item == unique[subject] else True for item in rows},
                    image_presence={'a': {'object': retained, 'registration': retained},
                        'b': {'object': True, 'registration': True}}, observer_outside_instance=True)
                events.extend(('object-lock', [repo, selected], lock) for lock in locks)
                events.append(('gc', [repo], collected))
            row['commands'] = [{'label': f'composefs-{number}-{command}', 'argv': runtime + [command] + args,
                'returncode': 0, 'stdout': api.encoded(event).decode(), 'stderr': '',
                'terminal_observed': True, 'elapsed_ms': index + number / 10}
                for number, (command, args, event) in enumerate(events, 1)]
            api.backing.compact_command_duplicates(row)
            self.assertTrue(all('stdout_json_at' in record and 'stdout' not in record
                                for record in row['commands']))
        api.validate_result(original)
        return original

    def receipt(self):
        original = model()
        for row in original['cases'].values():
            row['build'] = {'objects': [{'path': '/protected/' + 'd' * 96, 'size': 4096}] * 5}
            row['external_objects'] = copy.deepcopy(row['build']['objects'])
        return original, api.compact_details(copy.deepcopy(original))

    def test_roundtrip_keeps_every_observation_and_validates_the_restored_receipt(self):
        original, compact = self.receipt()
        self.assertLess(len(api.encoded(compact)), len(api.encoded(original)))
        self.assertEqual(api.expanded_details(compact), original)
        api.validate_result(compact)
        self.assertIs(compact['cases']['normal']['ready']['installed_selector_joined'], True)

    def test_shared_object_metadata_fits_the_existing_transport_allowance(self):
        # Authored metadata only: each case observes two image object lists and
        # their shared partition. Repeated parent lists must not prevent their
        # common descendants from sharing space in the existing flat format.
        original = model()
        for index, row in enumerate(original['cases'].values()):
            objects = [{'digest': f'{item:064x}',
                'path': f'/protected/instance-{index}/objects/{item:064x}', 'size': 131089}
                for item in range(16)]
            row['build'] = {'images': {'a': {'objects': copy.deepcopy(objects)},
                                       'b': {'objects': copy.deepcopy(objects)}}}
            row['external_objects'] = {'shared': copy.deepcopy(objects)}
        compact = api.compact_details(copy.deepcopy(original))
        self.assertLessEqual(len(api.encoded(compact)), api.MAX_RESULT)
        self.assertEqual(api.expanded_details(compact), original)
        self.assertEqual(api.compact_details(copy.deepcopy(original)), compact)
        api.validate_result(compact)

    def test_newly_exposed_children_share_details_and_overflow_stays_bounded(self):
        # The initial parent and leaf hide a repeated child. Removing the
        # parent exposes that child; a second pass can share its leaf too.
        leaf = 'x' * 512
        child = {'payload': leaf}
        parent = {'child': child, 'shared': leaf}
        original = {'cases': {'normal': {'build': [parent, parent],
                                         'external_objects': [leaf, leaf]}}}
        compact = api.compact_details(copy.deepcopy(original))
        self.assertEqual([entry['value'] for entry in compact['detail_table']], [leaf])
        self.assertEqual(api.expanded_details(compact), original)
        self.assertEqual(api.compact_details(copy.deepcopy(original)), compact)
        self.assertIs(api.require_result_size(compact), compact)

        # A remaining overflow still fails at the same bound and reports only
        # sizes plus a bounded prefix of the earlier failure, not raw details.
        overflow = copy.deepcopy(compact)
        overflow.update(status='failed', error='earlier startup failure: ' + '\u2603' * 1000,
                        observations='private-provenance-' + 'z' * api.MAX_RESULT)
        with self.assertRaises(ValueError) as caught:
            api.require_result_size(overflow)
        message = str(caught.exception)
        self.assertIn(f'{len(api.encoded(overflow))} > {api.MAX_RESULT} bytes', message)
        context = json.loads(message.split('; diagnostics=', 1)[1])
        self.assertEqual(context['prior_status'], 'failed')
        self.assertTrue(context['prior_error_prefix'].startswith('earlier startup failure: '))
        self.assertLessEqual(len(context['prior_error_prefix'].encode()), 256)
        self.assertEqual(context['cases_bytes'], len(api.encoded(overflow['cases'])))
        self.assertEqual(context['detail_table_bytes'], len(api.encoded(overflow['detail_table'])))
        self.assertEqual(set(context['case_bytes']), set(api.CASES))
        self.assertEqual(context['case_bytes']['normal'], len(api.encoded(overflow['cases']['normal'])))
        self.assertTrue(all(size == 0 for name, size in context['case_bytes'].items() if name != 'normal'))
        self.assertNotIn('private-provenance-', message)
        self.assertLess(len(message.encode()), 4096)

    def test_table_transport_preserves_fitting_source_shaped_receipts(self):
        original = self.source_shaped_receipt()
        flat = api.compact_details(copy.deepcopy(original))
        before = copy.deepcopy(flat)
        self.assertLessEqual(len(api.encoded(flat)), api.MAX_RESULT)
        self.assertIs(api.compact_detail_table(flat), flat)
        self.assertEqual(flat, before)
        self.assertIsInstance(flat['detail_table'], list)
        self.assertEqual(api.expanded_details(flat), original)
        api.validate_result(flat)

    def test_namespace_overflow_regroups_commands_without_changing_evidence(self):
        authority = api.load('receipt_authority', HERE / 'authority.py')
        original = self.source_shaped_receipt()
        startup = api.compact_details(copy.deepcopy(original))
        api.compact_detail_table(startup, budget=len(api.encoded(startup)) - 1)
        self.assertIsInstance(startup['detail_table'], dict)
        # Model a full aggregate. The outer failure and all case outcomes
        # must survive even when provenance needs a smaller representation.
        receipt = {'startup': startup, 'status': 'failed', 'initial_macho_joined': False,
                   'initial_macho': {'status': 'failed'}, 'padding': ''}
        receipt['padding'] = 'x' * (250 * 1024 - len(api.encoded(receipt)))
        before = api.encoded(receipt)
        self.assertEqual(len(before), 256000)
        self.assertEqual(api.encoded(authority.bounded_namespace_result(receipt, api)), before)
        receipt['padding'] += 'y' * 8192
        expected = api.encoded({**receipt, 'startup': original})
        smaller = authority.bounded_namespace_result(receipt, api)
        self.assertLessEqual(len(api.encoded(smaller)), 256000)
        wire = json.loads(api.encoded(smaller))
        api.validate_result(wire['startup'])
        wire['startup'] = api.expanded_details(wire['startup'])
        self.assertEqual(api.encoded(wire), expected)

    def test_namespace_refusal_measures_the_smallest_verified_attempt(self):
        authority = api.load('receipt_authority', HERE / 'authority.py')
        original = self.publication_receipt(range(26, 26 - len(api.CASES), -1))
        startup = api.bounded_startup_result(original)
        layouts = api._startup_layouts(startup, api.expanded_details(startup), 1)
        minimum = min(len(api.encoded(layout)) for layout in layouts)
        self.assertLess(minimum, len(api.encoded(startup)))
        receipt = {'status': 'failed', 'initial_macho_joined': False,
                   'startup': startup, 'error': 'private-text'}
        other_bytes = len(api.encoded(receipt)) - len(api.encoded(startup))
        receipt['error'] += 'x' * (256000 - minimum - other_bytes)
        fitted = authority.bounded_namespace_result(dict(receipt), api)
        self.assertEqual(len(api.encoded(fitted)), 256000)
        self.assertEqual(api.encoded(api.expanded_details(fitted['startup'])), api.encoded(original))

        receipt['error'] += 'x'
        before = api.encoded(receipt)
        with self.assertRaisesRegex(ValueError, 'namespace receipt exceeds') as error:
            authority.bounded_namespace_result(receipt, api)
        self.assertEqual(api.encoded(receipt), before)
        frame = authority.native.namespace_failure_frame(error.exception)
        self.assertFalse(frame['truncated'])
        self.assertNotIn('private-text', frame['error'])
        self.assertIn(f'{len(before)} > 256000 bytes', frame['error'])
        context = json.loads(frame['error'].split('diagnostics=', 1)[1])
        self.assertEqual(context['component_bytes']['startup'], len(api.encoded(startup)))
        self.assertEqual(context['smallest_attempt_bytes'], 256001)

    def test_namespace_overflow_still_refuses_unrepresentable_results(self):
        authority = api.load('receipt_authority', HERE / 'authority.py')
        for extra, length in (({}, 256000), ({'startup': self.receipt()[1]}, 255000)):
            receipt = {'status': 'failed', 'padding': 'private-text' + 'x' * length, **extra}
            with self.assertRaisesRegex(ValueError, 'namespace receipt exceeds transport bound') as error:
                authority.bounded_namespace_result(receipt, api)
            self.assertNotIn('private-text', str(error.exception))
            self.assertLess(len(str(error.exception)), 1024)
            context = json.loads(str(error.exception).split('diagnostics=', 1)[1])
            self.assertEqual(context['component_bytes']['startup'],
                             len(api.encoded(extra['startup'])) if extra else None)

    def test_namespace_child_state_survives_later_cleanup_failure_and_overflow(self):
        authority = api.load('receipt_authority', HERE / 'authority.py')
        fixture = {'probe': None, 'runtime': None, 'server_startup': {}, 'initial_macho': {}}
        for waited, expected in (((0, 0), 'no-status-ready'), ((42, 0), 'status-collected'),
                                 (ChildProcessError(), None)):
            with self.subTest(expected=expected), \
                    mock.patch.object(authority, 'os') as system, \
                    mock.patch.object(authority.backing, 'private_proc', return_value=(90, 91)), \
                    mock.patch.object(authority.backing, 'Probe', side_effect=ValueError('fixture failed')), \
                    mock.patch.object(authority.native, 'LIBC') as libc:
                system.waitpid.side_effect = [waited]
                libc.umount2.side_effect = OSError('cleanup refused')
                result = authority.namespace_run(Path('/unused'), fixture, 1001, 1001)
                system.waitpid.assert_called_once_with(-1, system.WNOHANG)
                system.close.assert_called_once_with(90)
                self.assertEqual(result['status'], 'failed')
                self.assertEqual(result['error'], 'ValueError: fixture failed')
                self.assertEqual(result['cleanup_error'], 'private procfs: cleanup refused')
                self.assertIs(result['all_children_reaped'], expected is None)
                self.assertFalse(result['initial_macho_joined'])
                self.assertEqual('unexpected_child_state' in result, expected is not None)
                self.assertEqual(result.get('unexpected_child_state'), expected)

                result['initial_macho'] = {'error': 'x' * 256000}
                with self.assertRaisesRegex(ValueError, 'namespace receipt exceeds') as error:
                    authority.bounded_namespace_result(result, None)
                frame = authority.native.namespace_failure_frame(error.exception)
                self.assertFalse(frame['truncated'])
                self.assertNotIn('cleanup refused', frame['error'])
                context = json.loads(frame['error'].split('diagnostics=', 1)[1])
                self.assertEqual('unexpected_child_state' in context, expected is not None)
                self.assertEqual(context.get('unexpected_child_state'), expected)

    def test_namespace_overflow_frame_retains_only_bounded_measurements(self):
        authority = api.load('receipt_authority', HERE / 'authority.py')
        native = authority.native
        receipt = {'initial_macho': {'error': 'private-text' * 24000},
                   'server_startup': {}, 'source_fd_contract': {'path': 'private-text'},
                   'all_children_reaped': True, 'mounts_removed': False, 'private_proc_removed': 1,
                   'initial_macho_joined': 'private-text', 'cleanup_error': 'private-text',
                   'unexpected_child_state': 'private-text'}
        for status in ('completed', 'failed', 'blocked', 'private-text'):
            receipt['status'] = status
            with self.assertRaises(ValueError) as error:
                authority.bounded_namespace_result(receipt, None)
            frame = native.namespace_failure_frame(error.exception)
            self.assertFalse(frame['truncated'])
            self.assertNotIn('private-text', frame['error'])
            self.assertIn(f'{len(api.encoded(receipt))} > 256000 bytes', frame['error'])
            self.assertIn('diagnostics=', frame['error'])
            self.assertEqual(json.loads(frame['error'].split('diagnostics=', 1)[1]), {
                'prior_status': status if status != 'private-text' else None,
                'component_bytes': {'startup': None, **{
                    key: len(api.encoded(receipt[key]))
                    for key in ('initial_macho', 'server_startup', 'source_fd_contract')}},
                'all_children_reaped': True, 'mounts_removed': False,
                'private_proc_removed': None, 'initial_macho_joined': None})
            with self.assertRaisesRegex(ValueError, 'namespace supervisor failed'):
                native.checked_namespace_result(frame, 1)
            with self.assertRaisesRegex(ValueError, 'failure frame cannot qualify'):
                native.checked_namespace_result(frame, 0)

    def test_delayed_retirement_leaves_room_for_a_full_returning_result(self):
        authority = api.load('receipt_authority', HERE / 'authority.py')
        original = self.source_shaped_receipt(retired_attempts=10)
        expected = api.encoded(original)
        startup = api.bounded_startup_result(original)
        # Model growth from a previous 34,405-byte result in a 246,987-byte
        # namespace to the full 48 KiB format-15 allowance. No guest replay.
        receipt = {'startup': startup, 'status': 'failed', 'initial_macho_joined': False,
                   'initial_macho': {'format': 15, 'padding': ''}, 'padding': ''}
        initial = receipt['initial_macho']
        initial['padding'] = 'x' * (34405 - len(api.encoded(initial)))
        receipt['padding'] = 'y' * (246987 - len(api.encoded(receipt)))
        initial['padding'] += 'x' * (48 * 1024 - 34405)
        self.assertEqual(len(api.encoded(receipt)), 256000 + 5734)
        outer = api.encoded({**receipt, 'startup': original})
        wire = api.encoded(authority.bounded_namespace_result(receipt, api))
        self.assertLessEqual(len(wire), 256000)
        restored = json.loads(wire)
        partial = restored['startup']
        self.assertLessEqual(partial['detail_table']['raw_bytes'], api.MAX_RESULT)
        lists = [row['commands'] for row in partial['cases'].values()]
        self.assertTrue(any(isinstance(item, list) for item in lists))
        self.assertTrue(any(isinstance(item, dict) and 'detail_ref' in item for item in lists))
        api.validate_result(partial)
        restored['startup'] = api.expanded_details(partial)
        self.assertEqual(api.encoded(restored['startup']), expected)
        self.assertEqual(api.encoded(restored), outer)

    def test_full_retirement_and_returning_failure_fit_the_same_namespace(self):
        # With one more shared object the original flat estimate left too
        # little space for launch commands, even after their children moved.
        # Seven objects also need publication records grouped before lists.
        for count in (5, 6, 7):
            with self.subTest(objects=count):
                self.check_full_retirement_namespace(count)

    def test_frequent_probe_details_fit_with_millisecond_fractions(self):
        self.check_full_retirement_namespace(7, precise_timings=True)

    @staticmethod
    def add_process_records(row, index):
        # Include the per-case fixture, instance_observation and Actor.finish
        # shapes omitted from the smaller provenance-only transport models.
        initial = row['initial']
        root = row['fixture']['path']
        row['fixture'].update(identity=[2049, 120001 + index], uid=0, gid=0, mode=0o700,
                              object_limit=api.native.OBJECT_LIMIT, total_byte_limit=api.native.TOTAL_LIMIT)
        if row['name'] != 'normal':
            row['command'].append('--' + row['name'])
        terminal = row['terminal']
        terminal.setdefault('observed_helper', None)
        terminal.setdefault('stderr', '')
        terminal['stdout_records'] = 2
        terminal['launchd'].update(pid=initial['launchd_pid'], adopted_by_observer=False, returncode=None)

        def identity(uid):
            return {'uids': [uid] * 4, 'gids': [uid] * 4, 'groups': [uid],
                    'capabilities': dict.fromkeys(('CapInh', 'CapPrm', 'CapEff', 'CapAmb'), 0),
                    'no_new_privileges': int(uid != 0)}

        def descriptors(owner):
            targets = {str(i): f'pipe:[{51000 + index * 10 + i}]' for i in range(3)}
            targets['5'] = f'socket:[{52000 + index * 2 + int(owner)}]'
            flags = {}
            if owner:
                targets.update({'6': root + '/tree-a', '7': root + '/legacy-prefix'})
                flags = dict.fromkeys(('6', '7'), os.O_CLOEXEC | os.O_PATH | os.O_DIRECTORY)
            return {'descriptors': list(map(int, targets)), 'targets': targets, 'flags': flags}

        row['instance'] = {'namespace': {'device': 4, 'inode': 4026533000 + index},
            'owner_credentials': identity(0), 'launchd_credentials': identity(1001),
            'owner_descriptors': descriptors(True), 'launchd_descriptors': descriptors(False),
            'launchd_waiting_before_mount': True, 'child_pid_namespace_init': True,
            'real_startup_directories': True, 'slave_transition_in_existing_instance': True,
            'shared_master_topology_reproduced': False}

    def test_retirement_with_process_records_fits_both_transports(self):
        self.check_full_retirement_namespace(7, precise_timings=True, processes=True)

    def test_short_command_lists_leave_room_for_peer_receipts(self):
        original = self.source_shaped_receipt(object_count=6, retired_attempts=1)
        for index, row in enumerate(original['cases'].values()):
            self.add_process_records(row, index)
        # Keep the historical outer fields and reserve the full source-FD
        # and Server budgets alongside the 48 KiB initial Mach-O failure.
        self.check_namespace_roundtrip(original, other=27708 + (48 + 28) * 1024, expect_overflow=True)

    def publication_receipt(self, retired_attempts):
        original = self.source_shaped_receipt(object_count=6, retired_attempts=retired_attempts)
        for index, row in enumerate(original['cases'].values()):
            self.add_process_records(row, index)
            # Match publish_native's per-installation pending name. Keep the
            # entire publication receipt alongside the retirement probes.
            suffix = api.backing.sha256(row['name'].encode())[:32]
            row['selector']['publication'].update(format=1, kind='darling-composefs-selection-result',
                pending_name='.selection-pending-' + suffix)
        return original

    def test_partly_grouped_commands_fit_alongside_publication_records(self):
        original = self.publication_receipt(7)
        self.check_namespace_roundtrip(original, other=27708 + (48 + 28) * 1024, expect_overflow=True)

    def test_mixed_retirement_preserves_launch_and_probe_commands(self):
        # Different lock histories compete with the launch argument vectors
        # for the flat table. Reserve both peer budgets and the failed return.
        original = self.publication_receipt(range(27 - len(api.CASES), 27))
        for index, row in enumerate(original['cases'].values()):
            for number, command in enumerate(row['commands']):
                command['elapsed_ms'] = round(4.003 + index * 0.057 + number / 100, 3)
            if 'ready' not in row:
                continue
            instance = row['instance']
            credentials = instance['launchd_credentials']
            row['owner'].update(independent_credentials=credentials, launchd_credentials=credentials,
                pidfd_processes=dict.fromkeys(('8', '9'), row['initial']['launchd_pid']),
                launchd_descriptors=instance['launchd_descriptors'],
                same_uid_sibling={'denials': dict.fromkeys(('direct_tree', 'direct_payload',
                    'broker_root_fd', 'broker_proc_root'), errno.EACCES),
                    'identity': dict(credentials, dumpable=0, securebits=0, bounding_capabilities=0)})
            row['ready'].update(ready=True, startup_owner=True, native_transition=True,
                typed_handoff_completed=True, startup_owner_consumed=True, launchd_waiting=True,
                host_pid=row['initial']['host_pid'], dumpable=0, retained_descriptors=1,
                root_fds=[10], root_fd=10, protocol_fds=row['initial']['protocol_fds'],
                startup_directory_fds=row['initial']['startup_directory_fds'],
                child_guard_fds=[8], startup_process_fds=[9])
        self.check_namespace_roundtrip(original, other=27708 + (48 + 28) * 1024, expect_overflow=True)

    def test_final_probe_envelope_fits_a_tight_namespace(self):
        original = self.publication_receipt(range(27 - len(api.CASES), 27))
        for index, row in enumerate(original['cases'].values()):
            for number, command in enumerate(row['commands']):
                command['elapsed_ms'] = round(10.003 + index * 0.057 + number / 100, 3)
        # Measure the last layout with the ordinary command compressor.
        # Reserve one more byte for failure details than that layout permits.
        launch = api.compact_details(dict(original), grouping='launches')
        api.compact_detail_table(launch, budget=0, level=api.zlib.Z_BEST_COMPRESSION)
        ordinary = api._pack_inline_commands(launch, probe_rows=True)
        self.assertIn('command_lists', ordinary)
        size = len(api.encoded(ordinary))
        self.assertEqual(api._pack_inline_commands(launch, probe_rows=True, retry_budget=size), ordinary)
        self.check_namespace_roundtrip(original, other=250 * 1024 - 48 * 1024 - (size - 1), expect_overflow=True)

    def test_build_records_fit_alongside_mixed_retirement_probes(self):
        # Vary list sizes in reverse order so different cases compete for the
        # flat table. Leave 90 KiB for startup after the other failure records.
        original = self.publication_receipt(range(26, 26 - len(api.CASES), -1))
        self.check_namespace_roundtrip(original, other=(250 - 48 - 90) * 1024, expect_overflow=True)

    def check_full_retirement_namespace(self, count, *, precise_timings=False, processes=False):
        original = self.source_shaped_receipt(object_count=count, retired_attempts=26)
        if processes:
            for index, row in enumerate(original['cases'].values()):
                self.add_process_records(row, index)
        if precise_timings:
            for index, row in enumerate(original['cases'].values()):
                for number, command in enumerate(row['commands']):
                    command['elapsed_ms'] = round(4.003 + index * 0.057 + number / 100, 3)
        # Keep the historical non-startup, non-initial component bytes.
        self.check_namespace_roundtrip(original, other=243085 - 162019 - 9782, expect_overflow=not processes)

    def check_namespace_roundtrip(self, original, *, other, expect_overflow):
        authority = api.load('receipt_authority', HERE / 'authority.py')
        source = api.encoded(original)
        startup = api.bounded_startup_result(original)
        before = api.encoded(startup)
        self.assertLessEqual(len(before), api.MAX_RESULT)
        self.assertLessEqual(startup['detail_table']['raw_bytes'], api.MAX_RESULT)
        self.assertEqual(api.encoded(api.expanded_details(startup)), source)
        self.assertEqual(api.encoded(original), source)
        initial = {'format': 15, 'status': 'failed', 'cleanup_error': 'actor not retired',
                   'all_children_reaped': False, 'padding': ''}
        initial['padding'] = 'x' * (48 * 1024 - len(api.encoded(initial)))
        receipt = {'status': 'failed', 'initial_macho_joined': False, 'all_children_reaped': False,
                   'initial_macho': initial, 'startup': startup, 'padding': ''}
        receipt['padding'] = 'y' * (other + len(before) + len(api.encoded(initial)) - len(api.encoded(receipt)))
        if expect_overflow:
            self.assertGreater(len(api.encoded(receipt)), 250 * 1024)
        expected = api.encoded({**receipt, 'startup': original})
        wire = api.encoded(authority.bounded_namespace_result(receipt, api))
        self.assertLessEqual(len(wire), 250 * 1024)
        self.assertEqual(api.encoded(startup), before)
        restored = json.loads(wire)
        api.validate_result(restored['startup'])
        restored['startup'] = api.expanded_details(restored['startup'])
        self.assertEqual(api.encoded(restored), expected)

    def test_inline_command_lists_restore_only_their_own_provenance(self):
        names = api.CASES[:2]
        base = {'status': 'failed', 'detail_table': [], 'cases': {
            name: {'status': 'failed', 'cleanup_error': 'actor not retired'} for name in names}}
        commands = [{'label': 'probe', 'elapsed_ms': 0.1}]
        pairs = [[name, commands] for name in names]
        packed = dict(base, command_lists=self.transport_envelope(pairs))
        restored = api.expanded_details(packed)
        self.assertEqual(restored, {'status': 'failed', 'cases': {
            name: dict(row, commands=commands) for name, row in base['cases'].items()}})
        for invalid in ([], ['invalid'], [pairs[0], pairs[0]], pairs[::-1],
                        [['unknown', commands]], [[api.CASES[2], commands]],
                        [[names[0], {'status': 'completed'}]], [[names[0], [{'detail_ref': 0}]]],
                        [[names[0], [{'detail_table': []}]]]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                api.expanded_details(dict(base, command_lists=self.transport_envelope(invalid)))
        collision = copy.deepcopy(packed)
        collision['cases'][names[0]]['commands'] = []
        with self.assertRaisesRegex(ValueError, 'repeated'):
            api.expanded_details(collision)
        with self.assertRaisesRegex(ValueError, 'digest'):
            api.expanded_details(dict(base, command_lists=dict(packed['command_lists'], sha256='0' * 64)))

    def test_inline_command_bounds_precede_table_expansion(self):
        commands = [['normal', [{'label': 'x' * 4096}]]]
        packed = {'cases': {'normal': {}}, 'command_lists': self.transport_envelope(commands),
                  'detail_table': self.transport_envelope([])}
        with mock.patch.object(api.zlib, 'decompressobj') as inflate, self.assertRaisesRegex(ValueError, 'wire bound'):
            api.expanded_details(dict(packed, padding='x' * api.MAX_RESULT))
        inflate.assert_not_called()
        with mock.patch.object(api, '_decoded_detail_table') as table, self.assertRaisesRegex(ValueError, 'wire bound'):
            api.expanded_details(dict(packed, padding='x' * (api.MAX_RESULT - 2048)))
        table.assert_not_called()
        text = 'x' * 4096
        packed['detail_table'] = self.transport_envelope([
            {'sha256': api.backing.sha256(api.encoded(text)), 'value': text}])
        packed['command_lists'] = self.transport_envelope([['normal', [{'detail_ref': 0}] * 300]])
        with mock.patch.object(api.copy, 'deepcopy') as copying, self.assertRaisesRegex(ValueError, 'allocation bound'):
            api.expanded_details(packed)
        copying.assert_not_called()

    def test_probe_rows_preserve_exact_fields_and_preflight(self):
        record = {'argv': ['probe', 'object-lock'], 'label': 'composefs-4-object-lock',
                  'stderr': '', 'returncode': 0, 'terminal_observed': True, 'elapsed_ms': 1.375,
                  'stdout_bytes': 137, 'stdout_sha256': 'a' * 64, 'stdout_json_at': ['retired_gc', 'image_lock']}
        cases = {'normal': {'commands': [record] * api.MAX_PROBE_ROWS},
                 'helper-failure': {'commands': [dict(record, extra='keep me')]}}
        # Give every packed row a real table reference so the preflight
        # failure below can prove that no referenced data was copied.
        argv = record['argv']
        entry = {'value': argv, 'sha256': api.backing.sha256(api.encoded(argv))}
        source = {'detail_table': [entry], 'cases': {
            **cases, 'normal': {'commands': [dict(record, argv={'detail_ref': 0})] * api.MAX_PROBE_ROWS}}}
        packed = api._pack_inline_commands(source, probe_rows=True)
        self.assertEqual(packed['cases']['helper-failure'], cases['helper-failure'])
        self.assertEqual(api.expanded_details(packed), {'cases': cases})
        raw = api._decoded_list(packed, packed['command_lists'])
        rows = raw[0][1]['probe_rows_v1']
        self.assertEqual(rows[0], [source['cases']['normal']['commands'][0][key] for key in api.PROBE_FIELDS])
        for bad in ([], rows + rows[:1], [rows[0][:-1]], [rows[0] + [False]], [None]):
            frame = self.transport_envelope([['normal', {'probe_rows_v1': bad}]])
            with self.assertRaisesRegex(ValueError, 'invalid startup probe rows'):
                api.expanded_details(dict(packed, command_lists=frame))
        with mock.patch.object(api, 'MAX_EXPANDED_DETAILS', len(api.encoded({'cases': cases})) - 1), \
                mock.patch.object(api.copy, 'deepcopy') as copying, self.assertRaisesRegex(ValueError, 'bound'):
            api.expanded_details(packed)
        copying.assert_not_called()
        rows[0][0] = {'detail_ref': 1}
        with self.assertRaisesRegex(ValueError, 'reference'):
            api.expanded_details(dict(packed, command_lists=self.transport_envelope(raw)))

    def test_last_retirement_observation_fits_before_namespace_assembly(self):
        original = self.source_shaped_receipt(retired_attempts=26)
        expected = api.encoded(original)
        packed = api.bounded_startup_result(original)
        self.assertLessEqual(len(api.encoded(packed)), api.MAX_RESULT)
        self.assertLessEqual(packed['detail_table']['raw_bytes'], api.MAX_RESULT)
        api.validate_result(packed)
        self.assertEqual(api.encoded(api.expanded_details(packed)), expected)
        self.assertEqual(api.encoded(original), expected)

    def test_producer_rejects_oversize_even_after_regrouping(self):
        value = model()
        value['observations'] = 'x' * api.MAX_RESULT
        with self.assertRaisesRegex(ValueError, 'startup lifecycle receipt exceeds'):
            api.bounded_startup_result(value)

    def test_namespace_repacking_rejects_changed_source_detail(self):
        authority = api.load('receipt_authority', HERE / 'authority.py')
        _, startup = self.receipt()
        startup['detail_table'][0]['sha256'] = '0' * 64
        receipt = {'startup': startup, 'padding': 'x' * (256000 - len(api.encoded(startup)))}
        with self.assertRaisesRegex(ValueError, 'content digest differs'):
            authority.bounded_namespace_result(receipt, api)

    def test_table_transport_fits_the_observed_budget_with_source_shaped_details(self):
        # This is a deterministic transport-budget model, not a replay of the
        # unavailable seventh-run body. Its 16 cases and five-object image lists
        # come from the source-shaped model; only uncompressed stderr lengths
        # are apportioned to the observed 124655-byte inline-case budget.
        source = self.source_shaped_receipt()
        original = model()
        for name, row in original['cases'].items():
            for key in ('independently_selected_digest', 'collection_subject_digest',
                        'fixture', 'selector', 'command'):
                row[key] = copy.deepcopy(source['cases'][name][key])
            row['build'] = {'images': copy.deepcopy(source['cases'][name]['build']['images'])}
            row['terminal'].setdefault('stderr', '')
        flat = copy.deepcopy(original)
        table = []
        for index, (name, row) in enumerate(flat['cases'].items()):
            for generation in ('a', 'b'):
                image = row['build']['images'][generation]
                # Both are existing legal flat-table subtree choices. Mixing
                # them gives a source-shaped table close to the observed 43 KiB
                # without relying on the compactor's candidate heuristics.
                value = image if index < 4 else image['objects']
                reference = {'detail_ref': len(table)}
                table.append({'sha256': api.backing.sha256(api.encoded(value)), 'value': value})
                if index < 4:
                    row['build']['images'][generation] = reference
                else:
                    image['objects'] = reference
        flat['detail_table'] = table
        remaining = 124655 - len(api.encoded(flat['cases']))
        self.assertGreater(remaining, 0)
        for index, name in enumerate(api.CASES):
            length = remaining // len(api.CASES) + (index < remaining % len(api.CASES))
            text = ''.join(api.backing.sha256(f'{name}-stderr-{item}'.encode())
                           for item in range((length + 63) // 64))[:length]
            flat['cases'][name]['terminal']['stderr'] += text
            original['cases'][name]['terminal']['stderr'] += text
        self.assertEqual(len(api.encoded(flat['cases'])), 124655)
        self.assertEqual(api.MAX_RESULT, 160 * 1024)
        table_bytes, before_bytes = len(api.encoded(table)), len(api.encoded(flat))
        self.assertTrue(40 * 1024 <= table_bytes <= 44 * 1024)
        self.assertGreater(before_bytes, api.MAX_RESULT)
        cases_before = api.encoded(flat['cases'])
        packed = api.compact_detail_table(copy.deepcopy(flat))
        after_bytes = len(api.encoded(packed))
        self.assertIsInstance(packed['detail_table'], dict)
        self.assertLess(after_bytes, before_bytes)
        self.assertLessEqual(after_bytes, api.MAX_RESULT)
        self.assertGreaterEqual(before_bytes - after_bytes, 4766)
        self.assertEqual(api.encoded(packed['cases']), cases_before)
        self.assertEqual(api.expanded_details(packed), original)
        self.assertEqual(api.compact_detail_table(copy.deepcopy(flat)), packed)
        api.validate_result(packed)
        print('STARTUP_TABLE_TRANSPORT_MODEL ' + api.encoded({
            'cases_bytes': 124655, 'flat_table_bytes': table_bytes,
            'flat_receipt_bytes': before_bytes, 'packed_receipt_bytes': after_bytes,
            'transport_limit_bytes': api.MAX_RESULT, 'native_receipt_replay': False}).decode().strip())

    def test_compressed_table_envelope_and_wire_bounds_precede_inflation(self):
        unused, flat = self.receipt()
        envelope = self.transport_envelope(flat['detail_table'])
        changes = ({'format': True}, {'format': 2}, {'encoding': 'gzip-base64'},
            {'raw_bytes': True}, {'raw_bytes': 0}, {'raw_bytes': -1},
            {'raw_bytes': api.MAX_RESULT + 1}, {'sha256': 'G' * 64},
            {'extra': 0}, {'data': 'A' * (api.MAX_RESULT + 1)})
        for changeset in changes:
            candidate = {**flat, 'detail_table': {**envelope, **changeset}}
            with self.subTest(changes=tuple(changeset)), mock.patch.object(api.zlib, 'decompressobj') as inflate:
                with self.assertRaises(ValueError):
                    api.expanded_details(candidate)
                inflate.assert_not_called()
        candidate = {**flat, 'detail_table': {**envelope, 'data': 'A' * api.MAX_RESULT}}
        with mock.patch.object(api.zlib, 'decompressobj') as inflate, self.assertRaisesRegex(ValueError, 'wire bound'):
            api.expanded_details(candidate)
        inflate.assert_not_called()

    def test_compressed_table_streams_are_exact_and_output_bounded(self):
        unused, flat = self.receipt()
        raw = api.encoded(flat['detail_table'])
        compressed = api.zlib.compress(raw)
        for packed in (b'not-zlib', compressed[:-1], compressed + b'trailing',
                       compressed + compressed, api.zlib.compress(b'x' * (len(raw) + 1))):
            candidate = {**flat, 'detail_table': self.transport_envelope(raw=raw, packed=packed)}
            with self.subTest(packed_bytes=len(packed)), mock.patch.object(api.json, 'loads') as parse:
                with self.assertRaises(ValueError):
                    api.expanded_details(candidate)
                parse.assert_not_called()
        for declared in (len(raw) - 1, len(raw) + 1):
            candidate = {**flat, 'detail_table': {**self.transport_envelope(raw=raw), 'raw_bytes': declared}}
            with self.subTest(raw_bytes=declared), mock.patch.object(api.json, 'loads') as parse:
                with self.assertRaises(ValueError):
                    api.expanded_details(candidate)
                parse.assert_not_called()
        candidate = {**flat, 'detail_table': self.transport_envelope(
            raw=b'x' * api.MAX_RESULT, packed=api.zlib.compress(b'x' * (api.MAX_RESULT + 1)))}
        with mock.patch.object(api.json, 'loads') as parse, self.assertRaises(ValueError):
            api.expanded_details(candidate)
        parse.assert_not_called()

    def test_compressed_table_base64_digest_and_json_are_canonical(self):
        unused, flat = self.receipt()
        envelope = self.transport_envelope(flat['detail_table'])
        for data in ('!', '\u2603', envelope['data'] + '\n'):
            with self.subTest(base64=data[:8]), self.assertRaises(ValueError):
                api.expanded_details({**flat, 'detail_table': {**envelope, 'data': data}})
        with self.assertRaisesRegex(ValueError, 'canonical'):
            api.expanded_details({**flat, 'detail_table': {**envelope, 'data': 'eB=='}})
        with self.assertRaisesRegex(ValueError, 'digest'):
            api.expanded_details({**flat, 'detail_table': {**envelope, 'sha256': '0' * 64}})
        raw_values = (b'[]', b'[] \n', b'{}\n', b'[]\n[]\n', b'\xff',
            b'[{"value":NaN}]\n', b'[{"value":Infinity}]\n', b'[{"value":-Infinity}]\n',
            b'[{"value":1,"value":2}]\n')
        for raw in raw_values:
            candidate = {**flat, 'detail_table': self.transport_envelope(raw=raw)}
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                api.expanded_details(candidate)

    def test_compressed_table_keeps_flat_reference_and_allocation_guards(self):
        for change in ('digest', 'orphan', 'nested-reference', 'nested-table', 'outside-provenance'):
            unused, flat = self.receipt()
            table = flat['detail_table']
            if change == 'digest':
                table[0]['sha256'] = '0' * 64
            elif change == 'orphan':
                table.append(copy.deepcopy(table[0]))
            elif change in ('nested-reference', 'nested-table'):
                table[0]['value'] = {'detail_ref': 0} if change == 'nested-reference' else {'detail_table': []}
                table[0]['sha256'] = api.backing.sha256(api.encoded(table[0]['value']))
            else:
                flat['cases']['normal']['ready'] = {'detail_ref': 0}
            flat['detail_table'] = self.transport_envelope(table)
            with self.subTest(change=change), mock.patch.object(api.copy, 'deepcopy') as copying:
                with self.assertRaises(ValueError):
                    api.expanded_details(flat)
                copying.assert_not_called()
        text = 'x' * 4096
        table = [{'sha256': api.backing.sha256(api.encoded(text)), 'value': text}]
        compact = {'cases': {'normal': {'owner': [{'detail_ref': 0}] * 300}},
            'detail_table': self.transport_envelope(table)}
        with mock.patch.object(api.copy, 'deepcopy') as copying, self.assertRaisesRegex(ValueError, 'allocation bound'):
            api.expanded_details(compact)
        copying.assert_not_called()

    def test_compressed_table_depth_scan_preserves_strings_and_exact_depth_guards(self):
        def receipt(value):
            table = [{'sha256': api.backing.sha256(api.encoded(value)), 'value': value}]
            return {'cases': {'normal': {'owner': {'detail_ref': 0}}},
                    'detail_table': self.transport_envelope(table)}
        text = r'braces {[[]]} with escaped quote \" and backslash \\ end'
        self.assertEqual(api.expanded_details(receipt(text))['cases']['normal']['owner'], text)
        nested = 0
        for unused in range(api.MAX_DETAIL_DEPTH - 3):
            nested = [nested]
        self.assertEqual(api.expanded_details(receipt(nested))['cases']['normal']['owner'], nested)
        with mock.patch.object(api.copy, 'deepcopy') as copying, self.assertRaisesRegex(ValueError, 'nesting'):
            api.expanded_details(receipt([nested]))
        copying.assert_not_called()
        # The parser's lexical cap includes the table+entry wrappers. The old
        # exact entry check permits this empty-ended shape; reference placement
        # remains subject to the separate unchanged expanded-depth check.
        empty = []
        for unused in range(api.MAX_DETAIL_DEPTH - 1):
            empty = [empty]
        candidate = receipt(empty)
        self.assertEqual(api._decoded_detail_table(candidate)[0]['value'], empty)
        candidate = receipt([empty])
        with mock.patch.object(api.json, 'loads') as parse, self.assertRaisesRegex(ValueError, 'nesting'):
            api.expanded_details(candidate)
        parse.assert_not_called()

    def test_table_transport_never_relaxes_an_uncompressible_overflow(self):
        value = {'cases': {}, 'observations': 'x' * api.MAX_RESULT, 'detail_table': []}
        before = copy.deepcopy(value)
        self.assertIs(api.compact_detail_table(value), value)
        self.assertEqual(value, before)
        with self.assertRaisesRegex(ValueError, 'transport allowance'):
            api.require_result_size(value)

    def test_table_digest_and_reference_bounds_cannot_be_bypassed(self):
        for change in ('digest', 'negative', 'boolean', 'past-end', 'orphan'):
            unused, compact = self.receipt()
            if change == 'digest':
                compact['detail_table'][0]['sha256'] = '0' * 64
            elif change == 'orphan':
                compact['detail_table'].append(copy.deepcopy(compact['detail_table'][0]))
            else:
                index = {'negative': -1, 'boolean': True, 'past-end': len(compact['detail_table'])}[change]
                compact['cases']['normal']['build'] = {'detail_ref': index}
            with self.subTest(change=change), self.assertRaises(ValueError):
                api.expanded_details(compact)

    def test_references_are_forbidden_outside_provenance_fields(self):
        for key in ('ready', 'observations', 'installed_selector_joined'):
            unused, compact = self.receipt()
            compact['cases']['normal'][key] = {'detail_ref': 0}
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.expanded_details(compact)

    def test_nested_references_and_detail_tables_are_forbidden(self):
        for nested in ({'detail_ref': 0}, {'detail_table': []}):
            compact = {'cases': {'normal': {'owner': {'detail_ref': 0}}},
                'detail_table': [{'sha256': api.backing.sha256(api.encoded(nested)), 'value': nested}]}
            with self.subTest(nested=nested), self.assertRaises(ValueError):
                api.expanded_details(compact)

    def test_reference_amplification_is_refused_before_any_copy(self):
        text = 'x' * 4096
        compact = {'cases': {'normal': {'owner': [{'detail_ref': 0}] * 300}},
            'detail_table': [{'sha256': api.backing.sha256(api.encoded(text)), 'value': text}]}
        self.assertLess(len(api.encoded(compact)), api.MAX_RESULT)
        with mock.patch.object(api.copy, 'deepcopy') as copy_value:
            with self.assertRaisesRegex(ValueError, 'allocation bound'):
                api.expanded_details(compact)
            copy_value.assert_not_called()

    def test_depth_limit_includes_the_references_placement(self):
        nested = 0
        for unused in range(api.MAX_DETAIL_DEPTH - 2):
            nested = [nested]
        compact = {'cases': {'normal': {'owner': {'detail_ref': 0}}},
            'detail_table': [{'sha256': api.backing.sha256(api.encoded(nested)), 'value': nested}]}
        with mock.patch.object(api.copy, 'deepcopy') as copy_value:
            with self.assertRaisesRegex(ValueError, 'nesting'):
                api.expanded_details(compact)
            copy_value.assert_not_called()

    def test_invalid_top_level_and_uncompacted_reference_are_value_errors(self):
        for value in (None, [], True, {'cases': {'normal': {'owner': {'detail_ref': 0}}}}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                api.expanded_details(value)


class BoundedProtocol(unittest.TestCase):
    def launch(self, body):
        return api.Actor([sys.executable, '-I', '-B', '-c', body], instance=False)

    def test_selector_failure_does_not_start_an_unsupervised_actor(self):
        with mock.patch.object(api.selectors, 'DefaultSelector', side_effect=OSError('selector unavailable')), \
                mock.patch.object(api.subprocess, 'Popen') as spawn:
            with self.assertRaisesRegex(OSError, 'selector unavailable'):
                self.launch('pass')
            spawn.assert_not_called()

    def test_failed_spawn_closes_the_reserved_selector(self):
        selector = mock.Mock()
        with mock.patch.object(api.selectors, 'DefaultSelector', return_value=selector), \
                mock.patch.object(api.subprocess, 'Popen', side_effect=OSError('spawn failed')):
            with self.assertRaisesRegex(OSError, 'spawn failed'):
                self.launch('pass')
        selector.close.assert_called_once_with()

    def test_failed_observer_retirement_still_reaps_the_actor(self):
        actor = self.launch("import time; time.sleep(30)")
        actor._native_exec_observer = mock.Mock(active=False)
        actor._native_exec_key = actor.process.stdout
        try:
            with mock.patch.object(actor.selector, 'unregister', side_effect=OSError('unregister failed')):
                with self.assertRaisesRegex(OSError, 'unregister failed'):
                    actor.close()
            self.assertTrue(actor.reaped)
            self.assertEqual(actor.process.returncode, -signal.SIGKILL)
            with self.assertRaises(ChildProcessError):
                os.waitpid(actor.pid, os.WNOHANG)
            with self.assertRaisesRegex(OSError, 'unregister failed'):
                actor.close()
            actor._native_exec_observer.close.assert_called_once_with()
        finally:
            if actor.process.returncode is None:
                actor.process.kill()
                actor.process.wait(timeout=5)

    def test_failed_launchd_wait_still_reaps_helper_and_instance_group(self):
        # Adopt the two ordinary children when their session leader exits,
        # as the namespace supervisor would. Restore the runner's setting.
        libc = ctypes.CDLL(None)
        previous = ctypes.c_int()
        self.assertEqual(libc.prctl(37, ctypes.byref(previous), 0, 0, 0), 0)  # PR_GET_CHILD_SUBREAPER
        self.assertEqual(libc.prctl(36, 1, 0, 0, 0), 0)  # PR_SET_CHILD_SUBREAPER
        self.addCleanup(lambda: self.assertEqual(libc.prctl(36, previous.value, 0, 0, 0), 0))
        actor = self.launch("import json, os, time\n"
                            "children = []\n"
                            "for _ in range(2):\n"
                            "    pid = os.fork()\n"
                            "    if not pid:\n"
                            "        time.sleep(10); os._exit(0)\n"
                            "    children.append(pid)\n"
                            "print(json.dumps({'children': children}), flush=True)\n"
                            "time.sleep(10)")
        try:
            launchd, helper = actor.receive(seconds=2)['children']
            actor.bind_launchd(launchd)
            actor.helper_pidfd, actor.helper_pid = os.pidfd_open(helper), helper
            result = {'status': 'completed', 'all_children_reaped': False}
            with mock.patch.object(actor, '_reap_launchd', side_effect=OSError('launchd wait failed')):
                api.close_case_actor(result, actor)
                with self.assertRaisesRegex(OSError, 'launchd wait failed'):
                    actor.close()
            self.assertEqual(result['cleanup_error'], 'OSError: launchd wait failed')
            self.assertEqual(result['status'], 'failed')
            self.assertFalse(result['all_children_reaped'])
            self.assertTrue(actor.helper_reaped)
            with self.assertRaises(ChildProcessError):
                os.waitpid(-actor.pid, os.WNOHANG)
        finally:
            if actor.pidfd is not None:
                actor.close()
            # Collect any children left behind by a regression.
            while True:
                try:
                    os.waitpid(-actor.pid, 0)
                except ChildProcessError:
                    break

    def test_secondary_close_error_cannot_replace_observer_failure(self):
        actor = self.launch("import time; time.sleep(30)")
        actor._native_exec_observer = mock.Mock(active=False)
        actor._native_exec_observer.close.side_effect = ValueError('observer close failed')
        descriptor, real_close = actor.pidfd, os.close

        def close(fd):
            real_close(fd)
            if fd == descriptor:
                raise OSError('pidfd close failed')

        with mock.patch.object(api.os, 'close', side_effect=close) as release:
            for _ in range(2):
                with self.assertRaisesRegex(ValueError, 'observer close failed'):
                    actor.close()
        self.assertEqual(release.call_args_list.count(mock.call(descriptor)), 1)
        self.assertTrue(actor.reaped)
        self.assertTrue(actor.process.stderr.closed)

    def test_selector_close_failure_does_not_strand_handles(self):
        actor = self.launch("import time; time.sleep(30)")
        descriptor = actor.pidfd
        try:
            with mock.patch.object(actor.selector, 'close', side_effect=OSError('selector close failed')):
                with self.assertRaisesRegex(OSError, 'selector close failed'):
                    actor.close()
            self.assertTrue(actor.reaped)
            self.assertIsNone(actor.pidfd)
            with self.assertRaises(OSError):
                os.fstat(descriptor)
            self.assertTrue(all(stream.closed for stream in
                                (actor.process.stdin, actor.process.stdout, actor.process.stderr)))
        finally:
            actor.selector.close()
            if actor.pidfd is not None:
                os.close(actor.pidfd)
            for stream in (actor.process.stdin, actor.process.stdout, actor.process.stderr):
                stream.close()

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

    def test_explicit_memory_owner_channel_does_not_admit_other_inherited_fds(self):
        parent, channel = api.socket.socketpair(api.socket.AF_UNIX,
            api.socket.SOCK_SEQPACKET | api.socket.SOCK_CLOEXEC)
        channel.setsockopt(api.socket.SOL_SOCKET, api.socket.SO_PASSCRED, 1)
        extra = os.open('/proc/self/ns/mnt', os.O_RDONLY)
        os.set_inheritable(extra, True)
        actor = None
        try:
            body = ("import json, os, socket\n"
                f"channel=socket.socket(fileno={channel.fileno()})\n"
                "other=False\n"
                "try:\n"
                f"    os.fstat({extra}); other=True\n"
                "except OSError:\n"
                "    pass\n"
                "print(json.dumps({'type':channel.getsockopt(socket.SOL_SOCKET,socket.SO_TYPE),"
                "'passcred':channel.getsockopt(socket.SOL_SOCKET,socket.SO_PASSCRED),"
                "'other':other}), flush=True)\n")
            actor = api.Actor([sys.executable, '-I', '-B', '-c', body],
                              instance=False, memory_owner_socket=channel)
            self.assertEqual(actor.receive(seconds=2), {
                'type': api.socket.SOCK_SEQPACKET, 'passcred': 1, 'other': False})
            self.assertTrue(actor.finish(0, seconds=2)['parent_reaped'])
        finally:
            if actor is not None:
                actor.close()
            parent.close()
            channel.close()
            os.close(extra)

    def test_terminal_stdout_is_not_silently_ignored(self):
        actor = self.launch("import os; os.write(1,b'not a terminal receipt')")
        try:
            with self.assertRaises(ValueError):
                actor.finish(71, seconds=2)
        finally:
            actor.close()
        self.assertTrue(actor.reaped)

    def test_stdout_eof_ends_record_wait_even_with_stderr_open(self):
        for fragment in (b'', b'{"phase":'):
            with self.subTest(fragment=fragment):
                actor = self.launch(f"import os; os.write(1, {fragment!r}); os.close(1); os.read(0,1)")
                try:
                    with self.assertRaisesRegex(ValueError, 'stdout closed before a complete record'):
                        actor.receive(seconds=1)
                    self.assertEqual(actor.pending, fragment)
                    self.assertEqual(actor.records, [])
                    self.assertIsNone(actor.process.poll())
                finally:
                    actor.close()
                self.assertTrue(actor.reaped)

    def test_terminal_drain_accepts_stdout_eof_before_stderr(self):
        actor = self.launch("import os; os.write(1,b'{}\\n'); os.close(1); "
                            "os.read(0,1); os.write(2,b'final note')")
        try:
            self.assertEqual(actor.receive(seconds=2), {})
            actor.release(b'G')
            self.assertEqual(actor.finish(0, seconds=2)['stderr'], 'final note')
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

    def test_parser_refusal_keeps_bounded_actor_diagnostics(self):
        actor = self.launch("import os; os.write(2,b'failure detail\\n'); os.write(1,b'not-json\\n')")
        try:
            with self.assertRaises(ValueError):
                actor.receive(seconds=2)
            diagnostics = actor.diagnostics()
            self.assertEqual(diagnostics['pending_stdout']['text'], '')
            self.assertEqual(diagnostics['last_record']['text'], 'not-json')
            self.assertFalse(diagnostics['last_record']['truncated'])
            self.assertGreater(diagnostics['output_bytes_observed'], 0)
            actor.error.extend(b'x' * 9000)
            diagnostics = actor.diagnostics()
            self.assertTrue(diagnostics['stderr']['truncated'])
            self.assertEqual(len(diagnostics['stderr']['text']), 8192)
            self.assertEqual(diagnostics['stderr']['sha256'], api.backing.sha256(bytes(actor.error)))
        finally:
            actor.close()

    def test_refusal_collects_queued_stderr_without_resuming_protocol(self):
        actor = self.launch("import os; os.write(2,b'native failure'); "
                            "os.write(1,b'invalid\\n'); os.read(0,1)")
        try:
            # Both pipes are ready. Model a short stderr read in the same
            # selector pass as the malformed stdout record.
            self.assertTrue(api.select.select([actor.process.stdout], [], [], 2)[0])
            read, stderr = os.read, actor.process.stderr.fileno()
            with mock.patch.object(api.os, 'read', side_effect=lambda fd, n: read(fd, 6 if fd == stderr else n)):
                with self.assertRaises(json.JSONDecodeError):
                    actor.receive(seconds=2)
            self.assertEqual(actor.diagnostics()['stderr']['text'], 'native')
            with mock.patch.object(actor.selector, 'select', side_effect=AssertionError):
                snapshot = actor.diagnostics(collect_stderr=True)
                self.assertEqual(actor.diagnostics(collect_stderr=True), snapshot)
            self.assertEqual(snapshot['stderr']['sha256'], api.backing.sha256(b'native failure'))
            self.assertEqual(snapshot['output_bytes_observed'], len(b'native failureinvalid\n'))
            self.assertEqual(snapshot['last_record']['text'], 'invalid')
            self.assertEqual(snapshot['records_received'], 0)
            self.assertIsNone(actor.process.poll())
        finally:
            actor.close()
        self.assertEqual(actor.diagnostics(collect_stderr=True), snapshot)

    def test_failure_read_respects_shared_output_limit_and_read_errors(self):
        actor = self.launch("import os; os.write(2,b'abcdef'); os.read(0,1)")
        try:
            self.assertTrue(api.select.select([actor.process.stderr], [], [], 2)[0])
            actor.output_bytes = api.MAX_OUTPUT - 3
            before = actor.diagnostics()
            with mock.patch.object(api.os, 'read', side_effect=OSError('unavailable')):
                self.assertEqual(actor.diagnostics(collect_stderr=True), before)
            snapshot = actor.diagnostics(collect_stderr=True)
            self.assertEqual(snapshot['output_bytes_observed'], api.MAX_OUTPUT)
            self.assertEqual(snapshot['stderr']['text'], 'abc')
            self.assertEqual(actor.diagnostics(collect_stderr=True), snapshot)
            self.assertEqual(os.read(actor.process.stderr.fileno(), 3), b'def')
        finally:
            actor.close()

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
        self.actor.diagnostics.return_value = {'modeled': True}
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
            installation_fixture=mock.Mock(side_effect=self.installation),
            selector_observation=mock.Mock(side_effect=lambda path: copy.deepcopy(self.selector['after'])),
            restore_installation=mock.Mock(), gc_observation=mock.Mock(return_value={}),
            namespace_identity=mock.Mock(return_value=self.outer)))
        self.probe_factory = mock.Mock(return_value=self.probe)
        self.enterContext(mock.patch.multiple(api.backing, Probe=self.probe_factory,
            partition=mock.Mock(return_value={}), object_path=mock.Mock(return_value=Path('/modeled-image')),
            trace_observation=mock.Mock(return_value={'events': []})))
        self.target = target
        self.fixture = {'probe': '/modeled-probe', 'consumer': '/modeled-consumer',
            'runtime': {'loader': '/modeled-loader', 'library_path': '/modeled-runtime'},
            'generations': {'a': {'tree': '/modeled-a', 'selection': {'directory': '/modeled-generation',
                'generation_id': 'a' * 32, 'manifest_sha256': 'b' * 64}}, 'b': {'tree': '/modeled-b'}}}

    def installation(self, root, fixture, probe, name, uid=1001, gid=1001):
        image = {'digest': 'a' * 64, 'object_path': '/modeled-image'}
        self.selector = model_selector(name, image['digest'], str(root))
        return {'target': self.target, 'repo': Path('/modeled-repository'),
            'built': {'images': {'a': image, 'b': image}}, 'parts': {}, 'image': image,
            'selection': fixture['generations']['a']['selection'], 'image_path': Path('/modeled-image'),
            'generation': Path('/modeled-generation'), 'helper_sha256': 'f' * 64,
            'installed': Path(str(root)) / 'installed', 'legacy_lower': Path('/modeled-lower'),
            'selector': copy.deepcopy(self.selector),
            'legacy_prefix': Path('/modeled-prefix'), 'metadata_original': {'identity': [1, 2], 'sha256': 'c' * 64},
            'metadata_restored': True}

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

    def test_capture_failure_collects_mounted_b_and_preserves_a(self):
        inputs = self.installation(self.root, self.fixture, self.probe, 'capture-failure')
        image_a = inputs['built']['images']['a']
        image_b = {'digest': 'b' * 64, 'object_path': '/modeled-image-b'}
        parts = {'a_only': {'digest': '1' * 64}, 'b_only': {'digest': '2' * 64},
                 'shared': [{'digest': '3' * 64}]}
        inputs.update(built={'images': {'a': image_a, 'b': image_b}}, parts=parts,
            image=image_b, image_path=Path('/modeled-image-b'), metadata_original=None)
        self.selector = model_selector('capture-failure', image_b['digest'], str(self.root))
        inputs['selector'] = copy.deepcopy(self.selector)
        api.installation_fixture.side_effect = None
        api.installation_fixture.return_value = inputs
        self.actor.finish.return_value = {**model()['cases']['capture-failure']['terminal'],
            'stderr': 'Cannot complete protected generation startup: modeled native refusal\n'}
        result = self.case('capture-failure')
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(result['collection_subject_digest'], result['independently_selected_digest'])
        self.assertEqual(result['collection_subject_digest'], image_b['digest'])
        self.assertEqual((result['collection_subject_generation'], result['preserved_generation']), ('b', 'a'))
        self.probe.call.assert_called_once_with('remove-ref', inputs['repo'], 'b')
        api.gc_observation.assert_called_once_with(self.probe, inputs['repo'], image_b['digest'],
            {'a_only': parts['b_only'], 'b_only': parts['a_only'], 'shared': parts['shared']},
            {'a': image_b, 'b': image_a}, retained=False)
        self.assertEqual(parts['a_only']['digest'], '1' * 64)
        self.assertEqual(self.events, ['actor-close', 'cleanup', ('close', 90)])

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
        self.assertEqual(result['error'], 'ValueError: interrupted before mount')
        self.assertEqual(result['cleanup_error'], 'ValueError: actor not retired')
        self.assertIs(result['all_children_reaped'], False)
        self.assertIs(result['startup_owner_joined'], False)
        self.assertIs(result['root_fixture_removed'], False)
        self.cleanup.assert_not_called()
        self.assertEqual(self.events, [('close', 91), ('close', 90)])

    def test_failed_terminal_close_is_not_retried_as_a_success(self):
        self.actor.close.side_effect = [OSError('terminal close failed'), None]
        result = self.case()
        self.assertEqual(result['status'], 'failed')
        self.assertFalse(result['all_children_reaped'])
        self.assertEqual(result['cleanup_error'], 'OSError: terminal close failed')
        self.assertEqual(result['actor_diagnostics'], {'modeled': True})
        self.actor.close.assert_called_once_with()
        self.cleanup.assert_not_called()

    def test_namespace_close_failure_is_not_retried_or_treated_as_cleanup(self):
        self.close.side_effect = [OSError('namespace close failed'), None]
        self.fixture['generations']['a']['published_manifest'] = '{"entries":[]}'
        with mock.patch.object(api, 'owner_observation', return_value={}), \
                mock.patch.object(api, 'validate_owner_final', return_value={}):
            result = self.case('namespace-pin')
        self.assertTrue(result['namespace_pin_outlived_all_processes'])
        self.assertEqual(result['status'], 'failed')
        self.assertIn('namespace close failed', result['cleanup_error'])
        self.assertNotIn('namespace_pin_closed', result)
        self.assertEqual(self.close.call_args_list, [mock.call(91), mock.call(90)])
        self.cleanup.assert_not_called()

    def test_final_pin_failure_revokes_the_completed_case(self):
        self.close.side_effect = OSError('root pin close failed')
        result = self.case()
        self.assertEqual(result['status'], 'failed')
        self.assertFalse(result['startup_owner_joined'])
        self.assertTrue(result['root_fixture_removed'])
        self.assertEqual(result['cleanup_error'], 'OSError: root pin close failed')
        self.close.assert_called_once_with(90)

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

    def test_failed_native_publication_keeps_receipt_before_fixture_cleanup(self):
        receipt = {'status': 'selection-refused', 'selection_published': False,
                   'pending_cleanup': 'not-created'}
        api.installation_fixture.side_effect = api.selector_author.SelectionError('publication refused', receipt)
        result = self.case()
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['selector_publication_failure'], receipt)
        self.assertIs(result['installed_selector_joined'], False)
        self.assertIs(result['root_fixture_removed'], True)
        self.actor_factory.assert_not_called()
        self.assertEqual(self.events, ['cleanup', ('close', 90)])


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

    def disk_inputs(self):
        inputs = self.inputs(True)
        for index, label in enumerate(('a', 'b')):
            _, _, expected = api.backing.fixture_module.authored(b'inert partition fixture', label,
                authority=True, regular_file_read=True, directory_enumeration=True, path_queries=True,
                disk_image_parser=True)
            inputs[2]['generations'][label]['expected'] = expected
            corpus = sorted(name for name in expected if name.startswith('data/selected-disk-'))
            self.assertEqual(len(corpus), 3)
            for offset, name in enumerate(corpus):
                digest = format(4 + index * 3 + offset, 'x') * 64
                path = str(inputs[0] / 'objects' / digest[:2] / digest[2:])
                size = expected[name]['size']
                inputs[1]['images'][label]['objects'].append(dict(digest=digest, path=path, size=size))
                inputs[3][path] = size
        return inputs

    def test_disk_corpus_has_three_additional_unique_objects_per_generation(self):
        result = self.partition(self.disk_inputs())
        self.assertEqual(result['distinct_external_objects'], 9)
        self.assertEqual(result['per_generation_external_objects'], {'a': 5, 'b': 5})
        self.assertEqual([row['size'] for row in result['a_additional']], [131072] * 3)
        self.assertEqual([row['size'] for row in result['b_additional']], [131072] * 3)
        self.assertEqual([row['size'] for row in api.backing.unique_rows(result, 'a')],
                         [4096, 131072, 131072, 131072])
        with mock.patch.object(Path, 'is_file', return_value=True):
            self.assertEqual(len(api.backing.object_presence(result)), 9)

    def test_disk_corpus_missing_object_is_rejected(self):
        inputs = self.disk_inputs()
        inputs[1]['images']['a']['objects'].pop()
        with self.assertRaisesRegex(ValueError, 'external object sharing partition differs'):
            self.partition(inputs)

    def test_disk_corpus_extra_or_wrong_size_is_rejected(self):
        inputs = self.disk_inputs()
        row = inputs[1]['images']['a']['objects'][-1]
        row['size'] += 1
        inputs[3][row['path']] = row['size']
        with self.assertRaisesRegex(ValueError, 'selected disk external object sizes differ'):
            self.partition(inputs)

    def test_disk_corpus_declaration_must_match_independent_authorship(self):
        inputs = self.disk_inputs()
        expected = inputs[2]['generations']['b']['expected']
        path = next(name for name in expected if name.startswith('data/selected-disk-'))
        expected[path]['sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'selected disk object declaration differs'):
            self.partition(inputs)

    def test_disk_corpus_collection_roles_include_all_unique_objects(self):
        parts = self.partition(self.disk_inputs())
        images = {'a': {'digest': 'a'}, 'b': {'digest': 'b'}}
        other, _ = api.collection_view('b', 'a', parts, images)
        self.assertEqual(api.backing.unique_rows(other, 'a'), api.backing.unique_rows(parts, 'b'))
        self.assertEqual(api.backing.unique_rows(other, 'b'), api.backing.unique_rows(parts, 'a'))
        self.assertEqual(other['shared'], parts['shared'])

    def test_gc_does_not_overlook_additional_selected_or_preserved_objects(self):
        inputs = self.disk_inputs()
        parts = self.partition(inputs)
        images = inputs[1]['images']
        for subject, preserved in (('a', 'b'), ('b', 'a')):
            selected, selected_images = api.collection_view(subject, preserved, parts, images)
            for retained in (True, False):
                probe = mock.Mock()
                probe.call.side_effect = [{'locked': retained}, {}]
                presence = {row['digest']: retained for row in api.backing.unique_rows(selected, 'a')}
                presence.update({row['digest']: True for row in
                    api.backing.unique_rows(selected, 'b') + selected['shared']})
                selected_path = selected_images['a']['object_path']
                selected_registration = inputs[0] / 'images' / selected_images['a']['digest']
                def observed(path):
                    return retained if str(path) == selected_path else True
                def registered(path):
                    return retained if path == selected_registration else True
                with mock.patch.object(Path, 'is_file', observed), \
                     mock.patch.object(api.os.path, 'lexists', registered), \
                     mock.patch.object(api.backing, 'object_presence', return_value=presence):
                    api.gc_observation(probe, inputs[0], selected_images['a']['digest'],
                                       selected, selected_images, retained=retained)
                    for label in ('a', 'b'):
                        for row in selected[label + '_additional']:
                            digest = row['digest']
                            presence[digest] = not presence[digest]
                            probe.call.side_effect = [{'locked': retained}, {}]
                            with self.assertRaisesRegex(ValueError, 'upstream GC did not follow'):
                                api.gc_observation(probe, inputs[0], selected_images['a']['digest'],
                                                   selected, selected_images, retained=retained)
                            presence[digest] = not presence[digest]

    def test_one_unique_object_per_generation_remains_required(self):
        inputs = self.inputs(True)
        extra = copy.deepcopy(inputs[1]['images']['a']['objects'][0])
        extra.update(digest='4' * 64, path=str(inputs[0] / 'objects' / '44' / ('4' * 62)))
        inputs[1]['images']['a']['objects'].append(extra)
        inputs[3][extra['path']] = extra['size']
        with self.assertRaisesRegex(ValueError, 'external object sharing partition differs'):
            self.partition(inputs)


class SelectedForkActorHandoffTests(unittest.TestCase):
    def test_exact_child_endpoints_reach_actor(self):
        pairs = [socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET | socket.SOCK_CLOEXEC)
                 for unused in range(2)]
        try:
            for pair in pairs:
                for endpoint in pair:
                    endpoint.setsockopt(socket.SOL_SOCKET, socket.SO_PASSCRED, 1)
            program = ('import os, socket; '
                'assert os.environ["DARLING_TEST_SELECTED_FORK_CHANNELS"]=="1"; '
                'keys=("DARLING_SELECTED_FORK_INITIAL_MEMORY_OWNER_FD", '
                '"DARLING_SELECTED_FORK_REPLACEMENT_MEMORY_OWNER_FD"); '
                'fds=[int(os.environ[k]) for k in keys]; '
                'assert len(set(fds))==2; '
                'assert all(socket.socket(fileno=fd).getsockopt(socket.SOL_SOCKET, socket.SO_TYPE)=='
                'socket.SOCK_SEQPACKET for fd in fds)')
            actor = api.Actor([sys.executable, '-c', program], instance=False,
                              selected_fork_sockets=(pairs[0][1], pairs[1][1]))
            output, error = actor.process.communicate(timeout=5)
            self.assertEqual((actor.process.returncode, output, error), (0, b'', b''))

            ordinary = api.Actor([sys.executable, '-c',
                'import os; assert "DARLING_TEST_SELECTED_FORK_CHANNELS" not in os.environ; '
                'assert "DARLING_SELECTED_FORK_INITIAL_MEMORY_OWNER_FD" not in os.environ; '
                'assert "DARLING_SELECTED_FORK_REPLACEMENT_MEMORY_OWNER_FD" not in os.environ'],
                instance=False)
            output, error = ordinary.process.communicate(timeout=5)
            self.assertEqual((ordinary.process.returncode, output, error), (0, b'', b''))
        finally:
            for pair in pairs:
                for endpoint in pair:
                    endpoint.close()



class SelectedGenerationRoles(unittest.TestCase):
    def test_normal_selection_pairs_policy_and_image(self):
        self.assertEqual(api.fixture_generation_roles('normal'), ('a', 'a', 'b'))
        self.assertEqual(api.fixture_generation_roles('normal', 'b'), ('b', 'b', 'a'))

    def test_negative_control_remains_a_policy_with_b_image(self):
        self.assertEqual(api.fixture_generation_roles('capture-failure'), ('a', 'b', 'a'))
        for name, label in (('capture-failure', 'b'), ('missing-selection', 'b'),
                            ('normal', 'unknown'), ('normal', 'policy-only')):
            with self.subTest(name=name, label=label), self.assertRaises(ValueError):
                api.fixture_generation_roles(name, label)

    def test_b_installation_uses_the_b_policy_and_b_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            generations, images = {}, {}
            for label in ('a', 'b'):
                directory = root / label
                directory.mkdir()
                (directory / 'metadata').mkdir()
                (directory / 'metadata/core.json').write_bytes(b'{}')
                raw = label.encode()
                (directory / 'generation.json').write_bytes(raw)
                (directory / 'input.json').write_bytes(raw)
                selection = {'directory': directory, 'generation_id': label * 32,
                             'manifest_sha256': api.backing.sha256(raw)}
                generations[label] = {'tree': directory, 'selection': selection}
                images[label] = {'digest': label * 64, 'object_path': label}
            helper = root / 'helper'
            helper.write_bytes(b'inert-helper')
            fixture = {'generations': generations, 'mount_helper': helper,
                       'mount_helper_sha256': api.backing.sha256(helper.read_bytes())}
            probe = mock.Mock()
            probe.call.return_value = {'images': images}

            def publish(installed, choice):
                raw = api.encoded(choice)
                (installed / 'selection.json').write_bytes(raw)
                return {'status': 'selection-published-unadmitted',
                        'selection_published': True, 'image_fsverity_measured': True,
                        'selection_sha256': api.backing.sha256(raw)}

            with mock.patch.object(api.selector_author, 'publish_native', side_effect=publish), \
                 mock.patch.object(api, 'selector_observation', return_value={}), \
                 mock.patch.object(api.backing, 'partition', return_value={}), \
                 mock.patch.object(api.backing, 'object_path', side_effect=lambda repo, name: repo / name):
                result = api.installation_fixture(root, fixture, probe, 'normal', 1001, 1001,
                                                  generation_label='b')
            self.assertEqual(result['selection'], generations['b']['selection'])
            self.assertEqual(result['image'], images['b'])
            self.assertEqual(result['legacy_lower'], generations['b']['tree'])
            self.assertEqual((result['generation'] / 'generation.json').read_bytes(), b'b')
            self.assertEqual(result['selector']['expected']['generation_id'], 'b' * 32)
            self.assertEqual(result['selector']['expected']['image_fsverity_sha256'], 'b' * 64)

    def test_collection_roles_swap_objects_without_changing_shared_inputs(self):
        parts = {'a_only': {'digest': 'a'}, 'b_only': {'digest': 'b'},
                 'shared': [{'digest': 'shared'}]}
        images = {'a': {'digest': 'image-a'}, 'b': {'digest': 'image-b'}}
        original = copy.deepcopy((parts, images))
        self.assertEqual(api.collection_view('a', 'b', parts, images), (parts, images))
        view, image_view = api.collection_view('b', 'a', parts, images)
        self.assertEqual(view['a_only'], parts['b_only'])
        self.assertEqual(view['b_only'], parts['a_only'])
        self.assertEqual(view['shared'], parts['shared'])
        self.assertEqual(image_view, {'a': images['b'], 'b': images['a']})
        self.assertEqual((parts, images), original)
        with self.assertRaises(ValueError):
            api.collection_view('b', 'b', parts, images)


if __name__ == '__main__':
    if sys.argv[1:] in (['--packing-even'], ['--packing-odd']):
        # Split the discovered class, so new tests are included automatically.
        names = unittest.defaultTestLoader.getTestCaseNames(ExactDetailCompaction)
        offset = int(sys.argv[1] == '--packing-odd')
        if len(names) < 2:
            raise SystemExit('expected two nonempty packing groups')
        sys.argv[1:] = ['ExactDetailCompaction.' + name for name in names[offset::2]]
    unittest.main()
