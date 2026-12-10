#!/usr/bin/env python3
"""Check lifecycle evidence and bounded protocol handling without native mounts."""
import copy
import importlib.util
import json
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
