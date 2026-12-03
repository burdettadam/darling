#!/usr/bin/env python3
"""Host parser/guard controls and ordinary native helpers; no mounted experiment."""
import contextlib
import copy
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('managed_volume_runner', HERE / 'run.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def synthetic_receipt(root, pin=(55, 900), profile=runner.DEFAULT_PROFILE):
    """Explicitly invented parser input, never a native mount observation."""
    recorded = {'native_uid': 1000, 'native_gid': 1000}
    selected = runner.profile_spec(profile)
    if profile != runner.DEFAULT_PROFILE:
        recorded['profile'] = profile
    outer = {'mount_namespace': [4, 101], 'pid_namespace': [4, 102], 'user_namespace': [4, 103]}
    raw = {'lower': [55, 1001], 'upper': [55, 2001], 'work': [55, 3001], 'merged': [55, 4001]}

    def item(path, ino, *, kind='regular', data=b'', mode=0o666, links=1, uid=0, gid=0, dev=55):
        return {'path': path, 'errno': 0, 'dev': dev, 'ino': ino, 'uid': uid, 'gid': gid,
                'mode': mode, 'nlink': links, 'rdev': 0, 'size': len(data),
                'mtime_ns': 1000000, 'ctime_ns': 1000001, 'kind': kind, 'data_hex': data.hex()}

    lower = [item('', 1001, kind='directory', mode=0o700), item('links', 1002, kind='directory', mode=0o777),
             item('links/source', 1003, data=runner.LOWER, links=2), item('links/alias', 1003, data=runner.LOWER, links=2),
             item('links/directory', 1004, kind='directory', mode=0o777),
             item('links/directory/leaf', 1005, data=runner.LEAF, mode=0o444),
             item('links/symlink', 1006, kind='symlink', data=runner.SYMLINK, mode=0o777),
             item('links/orphan', 1007, data=runner.ORPHAN)]
    upper = [item('', 2001, kind='directory', mode=0o700, uid=1000, gid=1000)]
    encoded = upper + [item('links', 2002, kind='directory', mode=0o777),
                       item('links/directory', 2004, kind='directory', mode=0o777)]
    stopped = upper + [item('links', 2002, kind='directory', mode=0o777),
                       item('links/source', 2003, data=runner.CHANGED, links=3),
                       item('links/renamed', 2003, data=runner.CHANGED, links=3),
                       item('links/directory-renamed', 2004, kind='directory', mode=0o777),
                       item('links/directory-renamed/created', 2008, data=runner.CREATED, mode=0o600, uid=1000, gid=1000),
                       item('links/symlink-renamed', 2006, kind='symlink', data=runner.SYMLINK, mode=0o777),
                       item('links/orphan', 2009, data=runner.REUSED, mode=0o600, uid=1000, gid=1000)]

    def mount(label):
        number = 20 if label == 'lower-readonly' else 30 if label == 'overlay-1' else 31 if label == 'overlay-2' else 10
        overlay = label.startswith('overlay-')
        target = root / ('merged' if overlay else 'lower-ro' if label == 'lower-readonly' else label)
        identity = [77, 5001] if overlay else raw['lower' if label == 'lower-readonly' else label]
        mount_point = str(target) if overlay or label == 'lower-readonly' else '/'
        options = 'ro' if label == 'lower-readonly' else 'rw'
        filesystem, source = ('overlay', 'overlay') if overlay else ('ext4', '/dev/synthetic')
        return {'event': 'mount-observation', 'label': label, 'mount_id': number,
                'filesystem_magic': 0x794c7630 if overlay else 0xef53, 'filesystem_id': [1, -2], 'object': identity,
                'mountinfo': f'{number} 1 0:55 / {mount_point} {options},relatime - {filesystem} {source} rw' +
                             (selected['options'] if overlay else '') + '\n'}

    def snapshot(phase):
        values = lower if phase.startswith('lower-') else upper if phase == 'upper-before' else encoded if phase == 'upper-after-handles' else stopped
        return {'event': 'backing-snapshot', 'phase': phase, 'mount_id': 10, 'entries': copy.deepcopy(values)}

    def attempt(cycle):
        result = {'event': 'mount-attempt', 'cycle': cycle, 'source': 'overlay', 'type': 'overlay', 'flags': 0,
                'target': '/proc/self/fd/13', 'lower_object': raw['lower'], 'upper_object': raw['upper'],
                'work_object': raw['work'], 'target_object': raw['merged'],
                'attempts': [{'options': 'lowerdir=/proc/self/fd/14,upperdir=/proc/self/fd/11,workdir=/proc/self/fd/12' + selected['options'],
                              'errno': 0}]}
        if profile != runner.DEFAULT_PROFILE:
            result['profile'] = profile
        return result

    def actor(cycle):
        result = {'event': 'actor', 'cycle': cycle, 'inner_pid': cycle + 1, 'host_pid': cycle + 501,
                  'parent_host_pid': 500, 'drop_observed_before_open': True, 'terminal_observed': True, 'reaped': True,
                  'uids': [1000] * 4, 'gids': [1000] * 4, 'groups': 0, 'capabilities_zero': True,
                  'no_new_privs': 1, 'death_signal': 9, 'wait_status': 0, 'errno': 0, 'protocol_errno': 0,
                  'raw_lower_errno': 13, 'readonly_lower_errno': 13, 'observation_count': 28 if cycle == 1 else 10,
                  'remount_observed': cycle == 2}
        for field in ('write_completed', 'rename_completed', 'directory_completed', 'symlink_completed',
                      'unlink_reuse_completed', 'initial_handshake_observed', 'upper_observed_before_write'):
            result[field] = cycle == 1
        return result

    def observation(phase, name):
        if (phase, name) in runner.MISSING_NAMES:
            value = {'path': name, 'errno': 2}
        else:
            key, ino, data, kind, mode, links, uid, gid = 1, 5003, runner.CHANGED, 'regular', 0o666, 2, 0, 0
            if name == 'directory':
                key, ino, data, kind, mode, links = 2, 5004, b'', 'directory', 0o777, 2
            elif name == 'leaf':
                key, ino, data, mode, links = 3, 5005, runner.LEAF, 0o444, 1
            elif name == 'symlink':
                key, ino, data, kind, mode, links = 4, 5006, runner.SYMLINK, 'symlink', 0o777, 1
            elif name == 'created':
                key, ino, data, mode, links, uid, gid = 6, 5008, runner.CREATED, 0o600, 1, 1000, 1000
            elif (phase, name) in (('name-reused', 'name'), ('remounted', 'orphan')):
                key, ino, data, mode, links, uid, gid = 7, 5009, runner.REUSED, 0o600, 1, 1000, 1000
            elif name in ('orphan', 'held', 'held-old'):
                key, ino, data, links = 5, 5007, runner.ORPHAN if phase == 'initial' else runner.ORPHAN_CHANGED, 1
                if (phase, name) in runner.OPTIONAL_HANDLES:
                    links = 0
            elif phase == 'initial':
                data = runner.LOWER
            value = item(name, ino, data=data, kind=kind, mode=mode, links=links, uid=uid, gid=gid, dev=77)
            value['before_handle'] = {field: value[field] for field in
                                      ('kind', 'dev', 'ino', 'uid', 'gid', 'mode', 'nlink', 'rdev', 'size', 'mtime_ns', 'ctime_ns')}
            value['handle'] = {'errno': 0, 'flags': selected['handle_flags'], 'type': 42, 'bytes': 4, 'reported_bytes': 4,
                               'requested_bytes': 128, 'abi_max_handle_bytes': 128,
                               'hex': key.to_bytes(4, 'big').hex(), 'mount_id': 31 if phase == 'remounted' else 30}
        return {'event': 'object-observation', 'phase': phase, 'object': name, 'entry': value}

    records = []
    for signature in runner.EXPECTED_ORDER:
        event = signature[0]
        if event == 'mount-observation':
            value = mount(signature[1])
        elif event == 'backing-snapshot':
            value = snapshot(signature[1])
        elif event == 'mount-attempt':
            value = attempt(signature[1])
        elif event == 'actor':
            value = actor(signature[1])
        elif event == 'object-observation':
            value = observation(*signature[1:])
        elif event == 'unmount':
            value = {'event': event, 'cycle': signature[1], 'flags': 8, 'errno': 0}
        elif event == 'lower-unmount':
            value = {'event': event, 'flags': 8, 'errno': 0}
        elif event == 'lower-bind':
            value = {'event': event, 'source': '/proc/self/fd/10', 'target': '/proc/self/fd/15',
                     'bind_flags': 4096, 'remount_flags': 4129, 'bind_errno': 0, 'remount_errno': 0,
                     'retained_lower_identity': raw['lower']}
        else:
            value = {'event': 'supervisor', 'status': 'completed', 'stage': 'native-measurement',
                     'child_started': True, 'child_stage': 11, 'child_errno': 0, 'init_host_pid': 500, 'init_inner_pid': 1,
                     'mount_namespace': [4, 201], 'pid_namespace': [4, 202], 'user_namespace': [4, 103],
                     'namespace_boundaries_observed': True, 'init_alive_before_teardown': True, 'teardown_signal': 9,
                     'init_terminal_observed': True, 'init_reaped': True, 'init_wait_status': 9,
                     'init_killed_by_sigkill': True, 'no_children': True, 'outer_mounts_unchanged': True,
                     'cleanup_observed': True, 'removed_objects': 24, 'root': list(pin)}
        records.append(value)
    command = {'command': runner.native_command(root, recorded), 'status': 0, 'timeout_seconds': 90,
               'log': 'native.jsonl', 'log_sha256': 'a' * 64, 'stderr': 'native.stderr', 'stderr_sha256': 'b' * 64}
    return records, command, recorded, list(pin), outer, root


class ProtocolControls(unittest.TestCase):
    """Synthetic protocol cases exercise classification, not kernel support."""

    def setUp(self):
        self.args = synthetic_receipt(Path('/tmp/managed-volume-backend-123-1/fixture'))

    def observation(self, phase, name):
        return next(row['entry'] for row in self.args[0] if
                    row.get('event') == 'object-observation' and row.get('phase') == phase and row.get('object') == name)

    def row(self, event, field=None, value=None):
        return next(row for row in self.args[0] if row['event'] == event and (field is None or row[field] == value))

    def verify(self):
        return runner.verify_native(*self.args)

    def test_complete_synthetic_receipt_exercises_every_required_feature(self):
        value = self.verify()
        self.assertEqual(value['status'], 'completed')
        self.assertEqual(value['features'], dict.fromkeys(runner.FEATURE_NAMES, True))
        self.assertTrue(value['support_observed'])
        self.assertFalse(value['inode_number_reuse_tested'])
        self.assertEqual(len(set(value['lower_snapshot_sha256'].values())), 1)

    def test_stale_pre_copy_descriptor_is_preserved_then_failed_even_with_equal_handle(self):
        entry = self.observation('copied', 'held-before-copy')
        entry['data_hex'] = runner.LOWER.hex()
        self.assertNotEqual(len(bytes.fromhex(entry['data_hex'])), entry['size'])
        value = self.verify()
        self.assertEqual(value['status'], 'failed')
        self.assertTrue(value['features']['regular_handles_survive_copy_up'])
        self.assertFalse(value['features']['pre_copy_read_descriptor_data_coherent'])
        self.assertFalse(value['support_observed'])

    def test_missing_required_handles_block_and_never_compare_equal(self):
        for row in self.args[0]:
            if row['event'] == 'object-observation' and 'handle' in row['entry']:
                row['entry']['handle'] = {'errno': 95, 'flags': 4096, 'type': 0, 'bytes': 0,
                                         'reported_bytes': 128, 'requested_bytes': 128,
                                         'abi_max_handle_bytes': 128, 'hex': '', 'mount_id': 0}
        value = self.verify()
        self.assertEqual(value['status'], 'blocked')
        self.assertIsNone(value['features']['initial_regular_alias_handles'])
        self.assertIsNone(value['features']['required_handles_preserved_across_remount'])
        self.assertFalse(value['measurement_completed'])
        self.assertFalse(value['support_observed'])

    def test_post_unlink_reencoding_is_optional_and_not_a_required_feature(self):
        for phase, name in runner.OPTIONAL_HANDLES:
            self.observation(phase, name)['handle'] = {'errno': 75, 'flags': 4096, 'type': 0, 'bytes': 0,
                                                      'reported_bytes': 256, 'requested_bytes': 128,
                                                      'abi_max_handle_bytes': 128, 'hex': '', 'mount_id': 30}
        value = self.verify()
        self.assertEqual(value['status'], 'completed')
        self.assertEqual(value['missing_required_handles'], [])
        self.assertTrue(value['features']['held_unlinked_object_preserved'])
        self.assertTrue(all(item['required'] is False and item['matches_pre_unlink_key'] is None
                            for item in value['post_unlink_reencoding']))

    def test_optional_successful_reencoding_divergence_is_recorded_separately(self):
        self.observation('orphan-unlinked', 'held')['handle']['hex'] = '000000ff'
        value = self.verify()
        self.assertEqual(value['status'], 'completed')
        self.assertIn(False, [item['matches_pre_unlink_key'] for item in value['post_unlink_reencoding']])

    def test_encoding_metadata_changes_remain_observed_without_stat_identity_inference(self):
        entry = self.observation('initial', 'directory')
        entry['before_handle']['dev'] = 55
        entry['before_handle']['ino'] = 1004
        entry['before_handle']['ctime_ns'] -= 1
        value = self.verify()
        self.assertEqual(value['status'], 'completed')
        self.assertEqual(value['handle_encoding_metadata_changes'][0]['changed']['ino'], {'before': 1004, 'after': 5004})

    def test_symlink_link_count_change_across_remount_remains_a_required_failure(self):
        self.observation('remounted', 'symlink')['nlink'] = 2
        value = self.verify()
        self.assertEqual(value['status'], 'failed')
        self.assertFalse(value['support_observed'])
        self.assertEqual(set(value['failed_features']), {
            'native_modes_and_owners_preserved_across_remount',
            'native_object_metadata_matches_fixed_operations'})
        self.assertTrue(value['features']['pre_copy_read_descriptor_data_coherent'])
        self.assertTrue(value['features']['required_handles_preserved_across_remount'])

    def test_required_keys_ignore_mount_id_only_across_remount(self):
        self.assertNotEqual(self.observation('renamed', 'source')['handle']['mount_id'],
                            self.observation('remounted', 'source')['handle']['mount_id'])
        self.assertTrue(self.verify()['features']['required_handles_preserved_across_remount'])
        self.observation('copied', 'alias')['handle']['mount_id'] = 31
        with self.assertRaises(ValueError):
            self.verify()

    def test_alias_and_created_object_handle_collisions_cannot_pass(self):
        changes = ((('copied', 'alias'), '00000009', 'regular_handles_survive_copy_up'),
                   (('directory-copied', 'created'), '00000001', 'all_created_objects_have_distinct_handles'),
                   (('name-reused', 'name'), '00000005', 'replacement_name_has_distinct_handle'),
                   (('remounted', 'symlink'), '00000001', 'required_handles_preserved_across_remount'))
        for (phase, name), value, feature in changes:
            self.setUp()
            self.observation(phase, name)['handle']['hex'] = value
            result = self.verify()
            self.assertEqual(result['status'], 'failed')
            self.assertFalse(result['features'][feature])

    def test_held_identity_data_and_unlink_count_are_each_required(self):
        for field, value in (('ino', 9999), ('nlink', 1), ('data_hex', runner.REUSED.hex()), ('kind', 'symlink')):
            self.setUp()
            self.observation('name-reused', 'held-old')[field] = value
            result = self.verify()
            self.assertEqual(result['status'], 'failed')
            self.assertFalse(result['features']['held_unlinked_object_preserved'])

    def test_precopy_upper_regular_object_invalidates_writable_copy_up_control(self):
        entry = copy.deepcopy(self.row('backing-snapshot', 'phase', 'lower-before')['entries'][2])
        self.row('backing-snapshot', 'phase', 'upper-after-handles')['entries'].append(entry)
        value = self.verify()
        self.assertEqual(value['status'], 'failed')
        self.assertFalse(value['features']['no_regular_copy_up_during_initial_handle_capture'])

    def test_lower_bytes_or_metadata_changes_invalidate_immutable_lower(self):
        for field, value in (('data_hex', runner.CHANGED.hex()), ('ctime_ns', 99999), ('ino', 1009)):
            self.setUp()
            self.row('backing-snapshot', 'phase', 'lower-after-remount')['entries'][2][field] = value
            with self.assertRaises(ValueError):
                self.verify()

    def test_omitted_observed_defaults_stay_null_but_contradictions_fail(self):
        for cycle in (1, 2):
            row = self.row('mount-observation', 'label', 'overlay-' + str(cycle))
            row['mountinfo'] = row['mountinfo'].replace(runner.OPTIONS, '')
        result = self.verify()
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(set(result['mounts']['overlay-1']['observed_options'].values()), {None})
        row['mountinfo'] = row['mountinfo'].rstrip('\n') + ',index=off\n'
        with self.assertRaises(ValueError):
            self.verify()

    def test_attempt_fallback_changed_recipe_or_wrong_retained_pin_is_rejected(self):
        for change in ('fallback', 'weaker', 'pin', 'different-fd'):
            self.setUp()
            row = self.row('mount-attempt', 'cycle', 2)
            if change == 'fallback':
                row['attempts'].append(copy.deepcopy(row['attempts'][0]))
            elif change == 'weaker':
                row['attempts'][0]['options'] = row['attempts'][0]['options'].replace('index=on', 'index=off')
            elif change == 'pin':
                row['lower_object'] = [55, 9000]
            else:
                row['attempts'][0]['options'] = row['attempts'][0]['options'].replace('/fd/14', '/fd/18')
            with self.assertRaises(ValueError):
                self.verify()

    def test_missing_duplicate_reordered_and_extra_events_are_rejected(self):
        original = copy.deepcopy(self.args[0])
        for rows in (original[:-1], original + [original[-1]], original[:5] + original[6:],
                     original[:8] + [original[9], original[8]] + original[10:]):
            self.args[0][:] = copy.deepcopy(rows)
            with self.assertRaises(ValueError):
                self.verify()

    def test_actor_parent_protocol_denials_and_cleanup_are_required(self):
        changes = (('actor', 'protocol_errno', 71), ('actor', 'raw_lower_errno', 0),
                   ('actor', 'readonly_lower_errno', 0), ('actor', 'observation_count', 27),
                   ('actor', 'upper_observed_before_write', False), ('actor', 'groups', 1),
                   ('actor', 'parent_host_pid', 999), ('supervisor', 'cleanup_observed', False),
                   ('supervisor', 'no_children', False), ('supervisor', 'init_wait_status', 0))
        for event, field, value in changes:
            self.setUp()
            self.row(event)[field] = value
            with self.subTest(event=event, field=field), self.assertRaises(ValueError):
                self.verify()

    def test_readonly_clone_and_nonlazy_no_follow_unmount_are_required(self):
        for event, field, value in (('lower-bind', 'remount_flags', 4096), ('lower-bind', 'bind_errno', 1),
                                    ('unmount', 'flags', 2), ('lower-unmount', 'errno', 16)):
            self.setUp()
            self.row(event)[field] = value
            with self.assertRaises(ValueError):
                self.verify()
        self.setUp()
        self.row('mount-observation', 'label', 'lower-readonly')['mountinfo'] = self.row(
            'mount-observation', 'label', 'lower-readonly')['mountinfo'].replace('ro,relatime', 'rw,relatime')
        with self.assertRaises(ValueError):
            self.verify()

    def test_exact_native_command_deadline_and_output_files_are_required(self):
        for field, value in (('status', 1), ('status', True), ('timeout_seconds', 0), ('log', 'other.jsonl'),
                             ('stderr', None), ('command', ['arbitrary-command'])):
            self.setUp()
            self.args[1][field] = value
            with self.assertRaises(ValueError):
                self.verify()

    def test_failed_handles_keep_size_errno_but_cannot_carry_keys(self):
        value = {'errno': 75, 'flags': 4096, 'type': 0, 'bytes': 0, 'reported_bytes': 512,
                 'requested_bytes': 128, 'abi_max_handle_bytes': 128, 'hex': '', 'mount_id': 0}
        self.assertIsNone(runner.handle(value))
        for field, bad in (('type', 42), ('bytes', 4), ('hex', '00000001'), ('errno', True), ('reported_bytes', -1)):
            malformed = dict(value, **{field: bad})
            with self.assertRaises(ValueError):
                runner.handle(malformed)

    def test_handle_requests_obey_both_recorded_abi_limit_and_receipt_cap(self):
        original = self.observation('initial', 'source')['handle']
        for limit in (64, 128, 512):
            value = dict(original, requested_bytes=min(limit, 256), abi_max_handle_bytes=limit)
            self.assertEqual(runner.handle(value), (42, 4, original['hex']))
        for requested in (0, 64, 129, 256, 257, True):
            with self.subTest(requested=requested), self.assertRaises(ValueError):
                runner.handle(dict(original, requested_bytes=requested))
        for limit in (0, True, 2 ** 32):
            with self.subTest(abi_max=limit), self.assertRaises(ValueError):
                runner.handle(dict(original, abi_max_handle_bytes=limit))
        with self.assertRaises(ValueError):
            runner.handle(dict(original, bytes=129, reported_bytes=129, hex='00' * 129))
        with self.assertRaises(ValueError):
            runner.handle(dict(original, errno=22, bytes=0, reported_bytes=256, hex='',
                               requested_bytes=256, mount_id=0, type=0))

    def test_native_capability_block_requires_observed_cleanup_and_exact_error(self):
        self.args[1]['status'] = 2
        supervisor = self.args[0][-1]
        supervisor.update(status='blocked', child_stage=5, child_errno=95)
        self.assertTrue(runner.unavailable_native(*self.args))
        supervisor['child_stage'] = 6
        self.assertFalse(runner.unavailable_native(*self.args))
        supervisor.update(child_stage=5, cleanup_observed=False)
        self.assertFalse(runner.cleanup_evidence(*self.args))


class FixedProfileControls(unittest.TestCase):
    """Invented protocol variants verify strict profile separation, not support."""

    def receipt(self, profile='indexed-fid'):
        return synthetic_receipt(Path('/tmp/managed-volume-backend-123-1/fixture'), profile=profile)

    def test_fid_profile_uses_all_original_feature_predicates(self):
        args = self.receipt()
        result = runner.verify_native(*args)
        self.assertEqual(result['features'], dict.fromkeys(runner.FEATURE_NAMES, True))
        self.assertEqual(len(result['features']), 27)
        self.assertEqual(args[1]['command'][-2:], ['--profile', 'indexed-fid'])
        self.assertEqual(result['mounts']['overlay-1']['observed_options']['nfs_export'], 'off')
        self.assertTrue(result['support_observed'])  # Synthetic parser result only.

    def test_fid_profile_rejects_missing_wrong_or_inconsistent_native_selection(self):
        for profile in (None, 'indexed-export', 'other', True):
            args = self.receipt()
            row = next(row for row in args[0] if row['event'] == 'mount-attempt' and row['cycle'] == 2)
            if profile is None:
                del row['profile']
            else:
                row['profile'] = profile
            with self.subTest(profile=profile), self.assertRaises(ValueError):
                runner.verify_native(*args)

    def test_fid_capture_flags_are_required_on_success_and_failure(self):
        for flags in (4096, 512, 0, 4609, '4608', True):
            for failed in (False, True):
                args = self.receipt()
                value = next(row['entry']['handle'] for row in args[0] if
                             row.get('phase') == 'initial' and row.get('object') == 'source')
                value['flags'] = flags
                if failed:
                    value.update(errno=95, type=0, bytes=0, reported_bytes=128, hex='', mount_id=0)
                with self.subTest(flags=flags, failed=failed), self.assertRaises(ValueError):
                    runner.verify_native(*args)

    def test_fid_profile_rejects_export_recipe_observed_export_or_fallback(self):
        for change in ('request', 'observation', 'retry'):
            args = self.receipt()
            row = next(row for row in args[0] if row['event'] == 'mount-attempt' and row['cycle'] == 1)
            if change == 'request':
                row['attempts'][0]['options'] = row['attempts'][0]['options'].replace('nfs_export=off', 'nfs_export=on')
            elif change == 'observation':
                row = next(row for row in args[0] if row.get('label') == 'overlay-1')
                row['mountinfo'] = row['mountinfo'].replace('nfs_export=off', 'nfs_export=on')
            else:
                row['attempts'].append(copy.deepcopy(row['attempts'][0]))
            with self.subTest(change=change), self.assertRaises(ValueError):
                runner.verify_native(*args)

    def test_fid_preserves_the_historical_metadata_failure_and_precopy_data_requirement(self):
        args = self.receipt()
        entry = next(row['entry'] for row in args[0] if
                     row.get('phase') == 'remounted' and row.get('object') == 'symlink')
        entry['nlink'] = entry['before_handle']['nlink'] = 2
        result = runner.verify_native(*args)
        self.assertEqual(set(result['failed_features']), {
            'native_modes_and_owners_preserved_across_remount', 'native_object_metadata_matches_fixed_operations'})
        self.assertFalse(result['support_observed'])
        args = self.receipt()
        entry = next(row['entry'] for row in args[0] if
                     row.get('phase') == 'copied' and row.get('object') == 'held-before-copy')
        entry['data_hex'] = runner.LOWER.hex()
        result = runner.verify_native(*args)
        self.assertTrue(result['features']['regular_handles_survive_copy_up'])
        self.assertFalse(result['features']['pre_copy_read_descriptor_data_coherent'])
        self.assertEqual(result['status'], 'failed')

    def test_profiles_cannot_be_relabelled_and_unknown_profiles_refuse_before_work(self):
        for original, changed in (('indexed-export', 'indexed-fid'), ('indexed-fid', 'indexed-export')):
            args = self.receipt(original)
            args[2]['profile'] = changed
            args[1]['command'] = runner.native_command(args[-1], args[2])
            with self.subTest(original=original), self.assertRaises(ValueError):
                runner.verify_native(*args)
        with tempfile.TemporaryDirectory(prefix='managed-volume-profile-control-') as temporary:
            work = Path(temporary) / 'not-created'
            for profile in ('other', '', None, [], {}, True):
                with self.subTest(profile=profile), self.assertRaises(ValueError):
                    runner.run(work, {'profile': profile})
                self.assertFalse(work.exists())


class SourceControls(unittest.TestCase):
    """Actual private Git objects exercise source binding without a remote."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='managed-volume-source-control-')
        self.addCleanup(self.temporary.cleanup)
        self.checkout = Path(self.temporary.name).resolve()
        self.here = self.checkout / runner.MODULE_PATH
        self.all_source_files = sorted({path for profile in runner.PROFILES for path in runner.source_files(profile)})
        for relative in self.all_source_files:
            path = self.checkout / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('Synthetic source-binding control: ' + relative + '\n')
        self.git('init', '--quiet', '--template=')
        self.git('add', '--', *self.all_source_files)
        self.git('commit', '--quiet', '-m', 'Private source-binding control')
        self.sha = self.git('rev-parse', 'HEAD').strip()

    def git(self, *args):
        return subprocess.check_output([
            '/usr/bin/git', '-c', 'core.hooksPath=/dev/null', '-c', 'commit.gpgsign=false',
            '-c', 'user.name=Native control', '-c', 'user.email=native-control@example.invalid',
            '-C', str(self.checkout), *args], text=True, stderr=subprocess.STDOUT, timeout=10)

    def bound(self, sha=None, profile=runner.DEFAULT_PROFILE):
        with mock.patch.object(runner, 'HERE', self.here):
            return runner.source_identity(self.checkout, self.sha if sha is None else sha, profile)

    def test_actual_git_objects_bind_every_module_and_workflow_file(self):
        value = self.bound()
        self.assertEqual(value['commit'], self.sha)
        self.assertEqual(set(value['files']), set(runner.SOURCE_FILES))
        self.assertIn(runner.WORKFLOW_PATH, value['files'])
        self.assertIn('.gitmodules', value['files'])
        self.assertNotIn('reviewed_recipe', value)

    def test_each_bound_source_change_is_rejected(self):
        for relative in runner.SOURCE_FILES:
            path = self.checkout / relative
            original = path.read_bytes()
            try:
                path.write_bytes(original + b'changed\n')
                with self.subTest(path=relative), self.assertRaises(ValueError):
                    self.bound()
            finally:
                path.write_bytes(original)

    def test_fid_source_binding_requires_its_actual_combined_workflow(self):
        profile = 'indexed-fid'
        value = self.bound(profile=profile)
        workflow = runner.profile_spec(profile)['workflow_path']
        self.assertEqual(set(value['files']), set(runner.source_files(profile)))
        self.assertEqual(value['profile'], profile)
        self.assertIn(workflow, value['files'])
        self.assertNotIn(runner.WORKFLOW_PATH, value['files'])
        path = self.checkout / workflow
        path.write_text(path.read_text() + 'changed workflow\n')
        with self.assertRaises(ValueError):
            self.bound(profile=profile)

    def test_source_symlink_and_wrong_candidate_are_rejected(self):
        with self.assertRaises(ValueError):
            self.bound('0' * 40)
        path = self.here / 'probe.c'
        saved = self.here / 'probe.saved'
        path.rename(saved)
        path.symlink_to(saved.name)
        with self.assertRaises(ValueError):
            self.bound()

    def test_source_must_belong_to_the_requested_checkout(self):
        with mock.patch.object(runner, 'HERE', self.checkout), self.assertRaises(ValueError):
            runner.source_identity(self.checkout, self.sha)


class ControllerControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='managed-volume-controller-control-')
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()

    def test_unapproved_context_is_refused_before_any_write(self):
        work = self.base / 'uncreated'
        with self.assertRaises(runner.Unavailable):
            runner.context({}, work)
        self.assertFalse(work.exists())

    def test_profile_context_binds_exact_branch_name_and_workflow_ref(self):
        # These are invented GitHub guard inputs; no hosted or root execution.
        event = self.base / 'event.json'
        event.write_text(json.dumps({'repository': {'full_name': runner.REPOSITORY, 'private': False}}))
        work = self.base / 'managed-volume-backend-123-1'
        environment = {'GITHUB_ACTIONS': 'true', 'RUNNER_ENVIRONMENT': 'github-hosted',
                       'GITHUB_REPOSITORY': runner.REPOSITORY, 'GITHUB_SHA': 'a' * 40,
                       'GITHUB_RUN_ID': '123', 'GITHUB_RUN_ATTEMPT': '1', 'GITHUB_EVENT_NAME': 'push',
                       'GITHUB_EVENT_PATH': str(event), 'GITHUB_WORKSPACE': str(self.base),
                       'RUNNER_TEMP': str(self.base)}
        original_read = Path.read_text
        def read(path, *args, **kwargs):
            return 'ID=ubuntu\nVERSION_ID="26.04"\n' if path == Path('/etc/os-release') else original_read(path, *args, **kwargs)
        with mock.patch.object(Path, 'read_text', new=read), \
                mock.patch.object(runner.platform, 'machine', return_value='x86_64'), \
                mock.patch.object(runner, 'source_identity', return_value={'synthetic_guard_input': True}) as source:
            for profile, selected in runner.PROFILES.items():
                good = dict(environment, GITHUB_REF=selected['ref'], GITHUB_WORKFLOW=selected['workflow'],
                            GITHUB_WORKFLOW_REF=runner.REPOSITORY + '/' + selected['workflow_path'] + '@' + selected['ref'])
                source.reset_mock()
                recorded = runner.context(good, work, profile)
                source.assert_called_once_with(self.base, 'a' * 40, profile)
                self.assertEqual(recorded['profile'], profile)
                other = runner.PROFILES['indexed-fid' if profile == runner.DEFAULT_PROFILE else runner.DEFAULT_PROFILE]
                for key, value in (('GITHUB_REF', other['ref']), ('GITHUB_WORKFLOW', other['workflow']),
                                   ('GITHUB_WORKFLOW_REF', runner.REPOSITORY + '/' + other['workflow_path'] + '@' + selected['ref'])):
                    source.reset_mock()
                    with self.subTest(profile=profile, field=key), self.assertRaises(ValueError):
                        runner.context(dict(good, **{key: value}), work, profile)
                    source.assert_not_called()
        self.assertFalse(work.exists())

    def test_actual_cli_accepts_only_closed_profiles_and_never_uses_an_unapproved_context(self):
        work = self.base / 'not-created'
        command = [sys.executable, '-I', '-B', str(HERE / 'run.py'), '--work', str(work)]
        for suffix in (['--profile', 'indexed-fid'], ['--profile', 'other'], ['--options', 'index=off']):
            result = subprocess.run(command + suffix, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, timeout=5,
                                    env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'})
            self.assertEqual(result.returncode, 2)
            if suffix == ['--profile', 'indexed-fid']:
                value = json.loads(result.stdout)
                self.assertEqual((value['status'], value['profile']), ('blocked', 'indexed-fid'))
                self.assertFalse(value['measurement_completed'])
            else:
                self.assertEqual(result.stdout, '')
            self.assertFalse(work.exists())

    def test_canonical_root_rejects_alias_relative_and_missing_paths(self):
        alias = self.base / 'alias'
        target = self.base / 'target'
        target.mkdir()
        alias.symlink_to(target.name, target_is_directory=True)
        for path in (alias, Path('relative'), self.base / 'missing'):
            with self.subTest(path=path), self.assertRaises((ValueError, OSError)):
                runner.canonical(path)
        self.assertEqual(runner.canonical(target), target)

    def test_loader_inventory_rejects_missing_relative_duplicate_and_malformed_paths(self):
        good = 'linux-vdso.so.1 (0x1234)\nlibc.so.6 => /lib/libc.so.6 (0x2345)\n/lib/ld.so (0x3456)\n'
        self.assertEqual(runner.libraries(good), [Path('/lib/libc.so.6'), Path('/lib/ld.so')])
        for value in ('', 'libc.so.6 => not found\n', 'lib/ld.so (0x3456)\n',
                      '/lib/ld.so (0x1)\n/lib/ld.so (0x2)\n', '/lib/ld.so (0xyz)\n'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                runner.libraries(value)

    def test_jsonl_requires_complete_bounded_unique_object_records(self):
        path = self.base / 'records.jsonl'
        for value in ('', '{"event":"x"}', '{"event":"x","event":"y"}\n', '{"event":NaN}\n', '[]\n', '\n',
                      ('{"event":"x"}\n' * (runner.MAX_RECORDS + 1))):
            path.write_text(value)
            with self.subTest(value=value[:60]), self.assertRaises(ValueError):
                runner.native_records(path)
        path.write_text('{"event":"synthetic-host-control"}\n')
        self.assertEqual(runner.native_records(path), [{'event': 'synthetic-host-control'}])

    def test_jsonl_symlink_is_not_an_observation_file(self):
        target = self.base / 'target'
        target.write_text('{"event":"synthetic-host-control"}\n')
        path = self.base / 'alias.jsonl'
        path.symlink_to(target.name)
        with self.assertRaises(ValueError):
            runner.native_records(path)

    def test_empty_root_removal_requires_the_exact_directory(self):
        root = self.base / 'fixture'
        root.mkdir()
        pin = runner.identity(root)
        (root / 'retained').write_text('inert')
        with self.assertRaises(OSError):
            runner.remove_empty_root(root, pin)
        old = self.base / 'old'
        root.rename(old)
        root.symlink_to(old.name, target_is_directory=True)
        with self.assertRaises(ValueError):
            runner.remove_empty_root(root, pin)
        root.unlink()
        root.mkdir()
        with self.assertRaises(ValueError):
            runner.remove_empty_root(root, pin)
        self.assertEqual((old / 'retained').read_text(), 'inert')

    def test_integer_fields_do_not_accept_booleans_or_floats(self):
        for value in (True, False, 1.0, '1', None, -1):
            self.assertFalse(runner.integer(value))
        self.assertTrue(runner.integer(0))
        self.assertFalse(runner.integer(257, maximum=256))

    def test_fixed_command_keeps_stdout_and_stderr_separate_and_bounds_lifetime(self):
        out, err = self.base / 'out', self.base / 'err'
        command = [sys.executable, '-I', '-B', '-c', 'import sys; print("out"); print("err", file=sys.stderr)']
        result = runner.command(command, out, 5, stderr=err)
        self.assertEqual(result['status'], 0)
        self.assertEqual(out.read_text(), 'out\n')
        self.assertEqual(err.read_text(), 'err\n')
        with self.assertRaises(FileExistsError):
            runner.command(command, out, 5, stderr=err)
        with self.assertRaises(subprocess.TimeoutExpired):
            runner.command([sys.executable, '-I', '-B', '-c', 'import time; time.sleep(10)'],
                           self.base / 'timeout', 0.02)

    def test_suite_preflight_and_skips_cannot_report_a_successful_empty_control_run(self):
        for identity in ((0, (1000, 1000, 1000)), (1000, (1000, 0, 1000))):
            with mock.patch.object(os, 'getgid', return_value=identity[0]), \
                    mock.patch.object(os, 'getresuid', return_value=identity[1]), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(), 2)
        for count, skipped in ((0, []), (1, [('synthetic-host-control', 'unavailable')])):
            result = mock.Mock(testsRun=count, skipped=skipped)
            with mock.patch.object(unittest.TextTestRunner, 'run', return_value=result), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(), 2)


class ControllerLifecycleControls(unittest.TestCase):
    """Mock external commands; exercise actual output and cleanup decisions."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='managed-volume-run-host-control-')
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()
        self.work = self.base / 'managed-volume-backend-123-1'
        self.scenario = 'completed'
        self.tool_calls = {}
        self.commands = []
        self.source = {'commit': 'a' * 40, 'files': dict.fromkeys(runner.SOURCE_FILES, 'b' * 64),
                       'recipe': 'synthetic host controller input'}
        self.recorded = {'checkout': str(self.base), 'source_sha': 'a' * 40, 'source_identity': self.source,
                         'native_uid': 1000, 'native_gid': 1000}

    def source_after(self, checkout, sha, profile=runner.DEFAULT_PROFILE):
        self.assertEqual((checkout, sha), (self.base, 'a' * 40))
        self.assertEqual(profile, self.recorded.get('profile', runner.DEFAULT_PROFILE))
        if self.scenario == 'source-changed':
            raise ValueError('Synthetic changed source')
        return copy.deepcopy(self.source)

    def outer(self, work, phase):
        self.assertEqual(work, self.work)
        (work / ('outer-mounts-' + phase + '.txt')).write_text('synthetic host inventory\n')
        value = {'mount_namespace': [4, 101], 'pid_namespace': [4, 102], 'user_namespace': [4, 103],
                 'mounts_sha256': 'c' * 64, 'package_status_sha256': 'd' * 64}
        if self.scenario == 'outer-changed' and phase == 'after':
            value['mounts_sha256'] = 'e' * 64
        return value

    def tool(self, path, *, system=True):
        name = str(path)
        self.tool_calls[name] = self.tool_calls.get(name, 0) + 1
        changed = self.scenario == 'tool-changed' and name == '/usr/bin/cc' and self.tool_calls[name] > 1
        return {'path': name, 'system': system, 'sha256': ('0' if changed else 'f') * 64}

    def command(self, argv, output, timeout, *, stderr=None):
        self.commands.append(argv)
        if output.name == 'build.log':
            output.write_text('synthetic compiler receipt; no compiler invoked\n')
            (self.work / 'managed-volume-probe').write_bytes(b'inert, never executed')
            status = 1 if self.scenario == 'build-failed' else 0
        elif output.name == 'loader.log':
            output.write_text('/lib/synthetic-loader (0x1234)\n')
            status = 0
        else:
            self.assertEqual(output.name, 'native.jsonl')
            self.assertEqual(stderr, self.work / 'native.stderr')
            self.assertEqual(timeout, 90)
            root = self.work / 'fixture'
            self.assertEqual(argv, runner.native_command(root, self.recorded))
            records, _, _, _, _, _ = synthetic_receipt(root, runner.identity(root),
                                                       profile=self.recorded.get('profile', runner.DEFAULT_PROFILE))
            if self.scenario == 'stale-data':
                next(row['entry'] for row in records if row.get('phase') == 'copied' and
                     row.get('object') == 'held-before-copy')['data_hex'] = runner.LOWER.hex()
            if self.scenario == 'missing-handle':
                next(row['entry'] for row in records if row.get('phase') == 'initial' and
                     row.get('object') == 'source')['handle'] = {
                         'errno': 95, 'flags': 4096, 'type': 0, 'bytes': 0, 'reported_bytes': 128,
                         'requested_bytes': 128, 'abi_max_handle_bytes': 128, 'hex': '', 'mount_id': 0}
            status = 0
            if self.scenario in ('capability-blocked', 'unverified-cleanup'):
                status = 2
                records = [{'event': 'supervisor', 'status': 'blocked', 'stage': 'namespaces',
                            'errno': 1, 'child_started': False,
                            'cleanup_observed': self.scenario != 'unverified-cleanup'}]
            output.write_text(''.join(json.dumps(record) + '\n' for record in records))
            stderr.write_text('')
            if self.scenario == 'timeout':
                output.write_text('{"event":"partial"}\n')
                raise subprocess.TimeoutExpired(argv, timeout)
            if self.scenario == 'malformed':
                output.write_text('{"event":"supervisor"}')
            if self.scenario == 'leftover':
                (root / 'must-remain').write_text('ordinary synthetic fixture')
        result = {'command': argv, 'status': status, 'timeout_seconds': timeout,
                  'log': output.name, 'log_sha256': runner.digest(output)}
        if stderr is not None:
            result.update(stderr=stderr.name, stderr_sha256=runner.digest(stderr))
        return result

    def execute(self, scenario):
        self.scenario = scenario
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(runner, 'command', side_effect=self.command))
            stack.enter_context(mock.patch.object(runner, 'tool', side_effect=self.tool))
            stack.enter_context(mock.patch.object(runner, 'outer_snapshot', side_effect=self.outer))
            stack.enter_context(mock.patch.object(runner, 'source_identity', side_effect=self.source_after))
            stack.enter_context(mock.patch.object(runner.os, 'access', return_value=scenario != 'missing-tool'))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            status = runner.run(self.work, self.recorded)
        report = json.loads((self.work / 'report.json').read_text())
        self.assertEqual({name: report[name] for name in runner.UNQUALIFIED}, runner.UNQUALIFIED)
        return status, report

    def test_completed_synthetic_run_preserves_all_inventories_and_false_qualification_fields(self):
        status, report = self.execute('completed')
        self.assertEqual(status, 0)
        self.assertEqual(report['status'], 'completed')
        self.assertTrue(report['native_cleanup_verified'])
        self.assertTrue(report['private_root_removed'])
        self.assertFalse((self.work / 'fixture').exists())
        for name in ('source-inventory.json', 'tool-inventory.json'):
            value = json.loads((self.work / name).read_text())
            self.assertTrue(value['unchanged'])
            self.assertEqual(value['before'], value['after'])

    def test_fid_synthetic_controller_preserves_profile_flags_and_false_qualifications(self):
        self.recorded['profile'] = 'indexed-fid'
        self.source['files'] = dict.fromkeys(runner.source_files('indexed-fid'), 'b' * 64)
        status, report = self.execute('completed')
        self.assertEqual(status, 0)
        self.assertEqual(report['profile'], 'indexed-fid')
        self.assertEqual(report['handle_flags'], 4608)
        self.assertIn('nfs_export=off', report['requested_options'])
        self.assertEqual(report['commands'][-1]['command'][-2:], ['--profile', 'indexed-fid'])
        self.assertEqual(report['features'], dict.fromkeys(runner.FEATURE_NAMES, True))

    def test_measured_stale_data_returns_failed_after_verified_cleanup(self):
        status, report = self.execute('stale-data')
        self.assertEqual(status, 1)
        self.assertFalse(report['features']['pre_copy_read_descriptor_data_coherent'])
        self.assertTrue(report['private_root_removed'])
        self.assertFalse(report['support_observed'])

    def test_required_handle_unavailable_returns_blocked_after_verified_cleanup(self):
        status, report = self.execute('missing-handle')
        self.assertEqual(status, 2)
        self.assertEqual(report['status'], 'blocked')
        self.assertTrue(report['private_root_removed'])
        self.assertFalse(report['measurement_completed'])

    def test_native_namespace_unavailable_is_blocked_only_after_safe_empty_root_removal(self):
        status, report = self.execute('capability-blocked')
        self.assertEqual(status, 2)
        self.assertTrue(report['native_cleanup_verified'])
        self.assertTrue(report['private_root_removed'])
        self.assertFalse(report['native_protocol_complete'])

    def test_timeout_malformed_receipt_or_unverified_cleanup_retains_the_private_root(self):
        for scenario in ('timeout', 'malformed', 'unverified-cleanup'):
            if scenario != 'timeout':
                self.setUp()
            with self.subTest(scenario=scenario):
                status, report = self.execute(scenario)
                self.assertEqual(status, 1)
                self.assertFalse(report['native_cleanup_verified'])
                self.assertFalse(report['private_root_removed'])
                self.assertTrue((self.work / 'fixture').is_dir())

    def test_source_tool_and_outer_changes_fail_independently_after_native_results(self):
        for index, scenario in enumerate(('source-changed', 'tool-changed', 'outer-changed')):
            if index:
                self.setUp()
            with self.subTest(scenario=scenario):
                status, report = self.execute(scenario)
                self.assertEqual(status, 1)
                self.assertFalse(report['outer_inputs_unchanged'])
                self.assertFalse(report['support_observed'])
                self.assertFalse(report['measurement_completed'])
                self.assertTrue((self.work / 'fixture').is_dir())
                inventory = json.loads((self.work / 'tool-inventory.json').read_text())
                self.assertEqual(len(inventory['before']), len(inventory['after']))
                self.assertIn('outer_after', report)

    def test_missing_required_tool_blocks_before_commands_without_successful_empty_measurement(self):
        status, report = self.execute('missing-tool')
        self.assertEqual(status, 2)
        self.assertEqual(self.commands, [])
        self.assertTrue(report['private_root_removed'])
        self.assertFalse(report['measurement_completed'])
        self.assertFalse(report['native_protocol_complete'])

    def test_build_failure_removes_only_its_empty_fixture_without_native_invocation(self):
        status, report = self.execute('build-failed')
        self.assertEqual(status, 1)
        self.assertEqual(len(self.commands), 1)
        self.assertTrue(report['private_root_removed'])
        self.assertFalse(report['native_cleanup_verified'])

    def test_leftover_objects_fail_empty_root_removal_and_are_not_walked_by_python(self):
        status, report = self.execute('leftover')
        self.assertEqual(status, 1)
        self.assertFalse(report['private_root_removed'])
        self.assertEqual((self.work / 'fixture' / 'must-remain').read_text(), 'ordinary synthetic fixture')


class NativeHelperControls(unittest.TestCase):
    """Compile actual C; execute only ordinary guards and fixture-local helpers."""

    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='managed-volume-native-host-controls-')
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.base = Path(cls.temporary.name).resolve()
        cls.binary, cls.helper = cls.base / 'native-probe', cls.base / 'ordinary-helper'
        common = ['/usr/bin/cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-O2']
        subprocess.run(common + [str(HERE / 'probe.c'), '-o', str(cls.binary)], check=True,
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
        wrapper = cls.base / 'ordinary-helper.c'
        wrapper.write_text('#define main managed_volume_original_main\n'
                           '#define name_to_handle_at test_name_to_handle_at\n'
                           '#include ' + json.dumps(str(HERE / 'probe.c')) + '\n' + r'''
#undef main
#undef name_to_handle_at
static int seam_mode = 0;
static unsigned int seam_calls, seam_requested;
static int seam_flags;
int test_name_to_handle_at(int fd, const char *name, struct file_handle *handle, int *mount, int flags)
{
    ++seam_calls; seam_requested = handle->handle_bytes; seam_flags = flags;
    /* This is the documented ABI rejection that the original observer missed.
     * Keep it independent of the production request-size macro. */
    if (name[0] || (flags != AT_EMPTY_PATH && flags != (AT_EMPTY_PATH | AT_HANDLE_FID)) ||
        handle->handle_bytes > MAX_HANDLE_SZ) { errno = EINVAL; return -1; }
    if (handle->handle_bytes < 4) { handle->handle_bytes = 4; errno = EOVERFLOW; return -1; }
    if (seam_mode == 1) { errno = EOPNOTSUPP; return -1; }
    if (seam_mode == 2) { handle->handle_bytes = 512; errno = EOVERFLOW; return -1; }
    if (seam_mode == 3) { ++handle->handle_bytes; return 0; }
    if (fchmod(fd, 0640)) return -1;
    handle->handle_type = 42; handle->handle_bytes = 4; *mount = 123;
    memcpy(handle->f_handle, "host", 4);
    return 0;
}
int main(int argc, char **argv)
{
    uid_t r, e, s; gid_t gr, ge, gs;
    if ((argc != 3 && argc != 4) || getresuid(&r, &e, &s) || getresgid(&gr, &ge, &gs) ||
        !r || r != e || e != s || !gr || gr != ge || ge != gs) return 2;
    if (argc == 4) {
        char *arguments[] = {argv[0], argv[2], "unused", "unused", "--profile", argv[3]};
        if (!select_profile(6, arguments)) return 2;
    }
    int root = open(argv[2], O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    struct stat root_state;
    if (root < 0 || fstat(root, &root_state) || root_state.st_uid != r) return 3;
    if (!strcmp(argv[1], "abi-bound") || !strcmp(argv[1], "abi-unsupported")) {
        seam_mode = !strcmp(argv[1], "abi-unsupported") ? 1 : 0;
        int fd = openat(root, "file", O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
        struct opaque_handle value;
        if (fd < 0) return 4;
        capture_handle(fd, &value);
        printf("{\"calls\":%u,\"flags\":%d,\"requested_bytes\":%u,\"abi_max_handle_bytes\":%u,"
               "\"record_cap_bytes\":%u,\"errno\":%d,\"bytes\":%u,\"reported_bytes\":%u,\"profile\":",
               seam_calls, seam_flags, seam_requested, (unsigned int)MAX_HANDLE_SZ,
               (unsigned int)HANDLE_BYTES, value.error, value.bytes, value.reported_bytes);
        string(selected_profile->name); printf(",\"options\":"); string(selected_profile->options); puts("}");
        close(fd);
    } else if (!strcmp(argv[1], "capture") || !strcmp(argv[1], "unsupported") ||
               !strcmp(argv[1], "overflow") || !strcmp(argv[1], "oversized-success")) {
        seam_mode = !strcmp(argv[1], "unsupported") ? 1 : !strcmp(argv[1], "overflow") ? 2 :
            !strcmp(argv[1], "oversized-success") ? 3 : 0;
        int fd = openat(root, "file", O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
        struct entry value;
        if (fd < 0 || !capture_fd(fd, "file", true, &value)) return 4;
        print_entry(&value); putchar('\n'); close(fd);
    } else if (!strcmp(argv[1], "unlinked")) {
        int fd = openat(root, "file", O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
        struct entry held, replacement;
        if (fd < 0 || unlinkat(root, "file", 0) || !put_file(root, "file", "new native bytes\n", 0600) ||
            !capture_fd(fd, "held", false, &held) || !capture(root, "file", "name", false, &replacement)) return 5;
        print_entry(&held); putchar('\n'); print_entry(&replacement); putchar('\n'); close(fd);
    } else if (!strcmp(argv[1], "symlink")) {
        struct entry value;
        if (!capture(root, "link", "link", false, &value)) return 6;
        print_entry(&value); putchar('\n');
    } else if (!strcmp(argv[1], "clean") || !strcmp(argv[1], "wrong-mount")) {
        unsigned long mount; size_t count = 0;
        if (!mount_id(root, &mount)) return 7;
        if (!strcmp(argv[1], "wrong-mount")) ++mount;
        errno = 0;
        bool okay = clean_directory(root, mount, 0, &count);
        int error = errno;
        printf("{\"okay\":%s,\"errno\":%d,\"count\":%zu,\"empty\":%s}\n",
               okay ? "true" : "false", error, count, empty_directory(root) ? "true" : "false");
    } else if (!strcmp(argv[1], "groups")) {
        if (!empty_groups("Name:\tx\nGroups:\t\n") || empty_groups("Groups:\t0 1000\n") ||
            empty_groups("Groups:\t\nGroups:\t0\n") || empty_groups("Name:\tx\n")) return 8;
        puts("{\"strict_groups\":true}");
    } else return 9;
    close(root);
    return 0;
}
''')
        subprocess.run(common + [str(wrapper), '-o', str(cls.helper)], check=True,
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)

    def setUp(self):
        self.temporary_case = tempfile.TemporaryDirectory(prefix='ordinary-case-', dir=self.base)
        self.addCleanup(self.temporary_case.cleanup)
        self.root = Path(self.temporary_case.name)

    def invoke(self, case, profile=None):
        command = [str(self.helper), case, str(self.root)] + ([] if profile is None else [profile])
        result = subprocess.run(command, check=True,
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, timeout=5)
        self.assertEqual(result.stderr, '')
        return [json.loads(line) for line in result.stdout.splitlines()]

    def file(self):
        path = self.root / 'file'
        path.write_bytes(b'old ordinary host bytes\n')
        path.chmod(0o600)
        return path

    def test_actual_native_main_refuses_ordinary_identity_before_mutation(self):
        self.file()
        before = sorted((path.name, path.stat().st_ino, path.stat().st_mode, path.read_bytes())
                        for path in self.root.iterdir())
        result = subprocess.run([str(self.binary), str(self.root), str(os.getuid()), str(os.getgid())],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, timeout=5)
        self.assertEqual(result.returncode, 2)
        value = json.loads(result.stdout)
        self.assertEqual(value['status'], 'blocked')
        self.assertEqual(value['stage'], 'privilege-or-arguments')
        self.assertFalse(value['child_started'])
        self.assertEqual(before, sorted((path.name, path.stat().st_ino, path.stat().st_mode, path.read_bytes())
                                        for path in self.root.iterdir()))

    def test_capture_fd_preserves_metadata_before_and_after_encoding_syscall_seam(self):
        self.file()
        value = self.invoke('capture')[0]
        runner.entry(value, require_handle=True)
        self.assertEqual(value['before_handle']['mode'], 0o600)
        self.assertEqual(value['mode'], 0o640)
        self.assertEqual(value['before_handle']['ino'], value['ino'])
        self.assertEqual(value['data_hex'], b'old ordinary host bytes\n'.hex())
        self.assertEqual(runner.handle(value['handle']), (42, 4, b'host'.hex()))

    def test_capture_handle_obeys_native_abi_request_bound_without_retry(self):
        self.file()
        value = self.invoke('abi-bound')[0]
        self.assertEqual(value['calls'], 1, value)
        self.assertEqual(value['flags'], 4096, value)
        self.assertEqual(value['errno'], 0, value)
        self.assertEqual(value['requested_bytes'], min(value['abi_max_handle_bytes'], 256), value)
        self.assertEqual(value['record_cap_bytes'], 256, value)
        self.assertEqual(value['bytes'], 4, value)
        self.assertEqual(value['reported_bytes'], 4, value)
        self.assertEqual(value['profile'], 'indexed-export', value)
        self.assertEqual(value['options'], runner.OPTIONS, value)

    def test_fid_native_capture_uses_actual_fixed_flags_and_never_retries_after_failure(self):
        self.file()
        for case, error in (('abi-bound', 0), ('abi-unsupported', 95)):
            value = self.invoke(case, 'indexed-fid')[0]
            self.assertEqual(value['calls'], 1, value)
            self.assertEqual(value['flags'], 4608, value)
            self.assertEqual(value['errno'], error, value)
            self.assertEqual(value['requested_bytes'], min(value['abi_max_handle_bytes'], 256), value)
            self.assertEqual(value['profile'], 'indexed-fid', value)
            self.assertEqual(value['options'], runner.PROFILES['indexed-fid']['options'], value)
        entry = self.invoke('capture', 'indexed-fid')[0]
        runner.entry(entry, require_handle=True, profile='indexed-fid')
        self.assertEqual(entry['handle']['flags'], 4608)
        with self.assertRaises(ValueError):
            runner.entry(entry, require_handle=True)

    def test_native_profile_selection_rejects_unknown_names_and_keeps_ordinary_guard(self):
        path = self.file()
        before = (path.stat().st_ino, path.stat().st_mode, path.read_bytes())
        for profile in ('indexed-fid', 'indexed-export', 'index=off', 'other'):
            result = subprocess.run([str(self.binary), str(self.root), str(os.getuid()), str(os.getgid()),
                                     '--profile', profile], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, timeout=5)
            self.assertEqual(result.returncode, 2)
            value = json.loads(result.stdout)
            self.assertEqual((value['status'], value['stage']), ('blocked', 'privilege-or-arguments'))
            self.assertFalse(value['child_started'])
        for profile in ('index=off', 'other'):
            result = subprocess.run([str(self.helper), 'abi-bound', str(self.root), profile],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    text=True, timeout=5)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, '')
        self.assertEqual((path.stat().st_ino, path.stat().st_mode, path.read_bytes()), before)

    def test_capture_preserves_unsupported_and_oversized_handle_results(self):
        self.file()
        for case, error in (('unsupported', 95), ('overflow', 75), ('oversized-success', 75)):
            value = self.invoke(case)[0]
            runner.entry(value, require_handle=True)
            self.assertEqual(value['handle']['errno'], error)
            requested = min(value['handle']['abi_max_handle_bytes'], 256)
            reported = requested if case == 'unsupported' else 512 if case == 'overflow' else requested + 1
            self.assertEqual(value['handle']['reported_bytes'], reported)
            self.assertIsNone(runner.handle(value['handle']))
            self.assertEqual(value['before_handle']['mode'], value['mode'])

    def test_actual_ordinary_held_file_survives_unlink_and_name_reuse(self):
        path = self.file()
        identity = path.stat().st_ino
        held, replacement = self.invoke('unlinked')
        runner.entry(held)
        runner.entry(replacement)
        self.assertEqual(held['ino'], identity)
        self.assertEqual(held['nlink'], 0)
        self.assertEqual(held['data_hex'], b'old ordinary host bytes\n'.hex())
        self.assertNotEqual(held['ino'], replacement['ino'])
        self.assertEqual(replacement['data_hex'], b'new native bytes\n'.hex())

    def test_actual_symlink_capture_reads_target_bytes_without_following_it(self):
        outside = self.base / ('outside-' + self.root.name)
        outside.write_text('outside sentinel')
        self.addCleanup(outside.unlink)
        (self.root / 'link').symlink_to(outside)
        value = self.invoke('symlink')[0]
        runner.entry(value)
        self.assertEqual(value['kind'], 'symlink')
        self.assertEqual(value['data_hex'], os.fsencode(outside).hex())
        self.assertEqual(outside.read_text(), 'outside sentinel')

    def test_actual_cleanup_unlinks_pinned_symlink_leaf_and_keeps_its_target(self):
        outside = self.base / ('outside-' + self.root.name)
        outside.write_text('outside sentinel')
        self.addCleanup(outside.unlink)
        (self.root / 'lower').mkdir()
        (self.root / 'lower' / 'link').symlink_to(outside)
        result = self.invoke('clean')[0]
        self.assertTrue(result['okay'])
        self.assertTrue(result['empty'])
        self.assertEqual(result['count'], 2)
        self.assertEqual(outside.read_text(), 'outside sentinel')

    def test_actual_cleanup_refuses_unknown_top_level_and_wrong_mount_identity(self):
        (self.root / 'unexpected').write_text('must remain')
        result = self.invoke('clean')[0]
        self.assertFalse(result['okay'])
        self.assertEqual((self.root / 'unexpected').read_text(), 'must remain')
        (self.root / 'unexpected').unlink()
        (self.root / 'lower').mkdir()
        (self.root / 'lower' / 'file').write_text('must remain')
        result = self.invoke('wrong-mount')[0]
        self.assertFalse(result['okay'])
        self.assertEqual((self.root / 'lower' / 'file').read_text(), 'must remain')

    def test_actual_group_status_parser_requires_one_empty_group_field(self):
        self.assertEqual(self.invoke('groups'), [{'strict_groups': True}])


def main():
    missing = [name for name in ('/usr/bin/cc', '/usr/bin/git') if not os.access(name, os.X_OK)]
    if (os.getuid() <= 0 or os.getgid() <= 0 or len(set(os.getresuid())) != 1 or
            len(set(os.getresgid())) != 1 or missing):
        print(json.dumps({'status': 'BLOCKED', 'scope': 'ordinary host controls',
                          'reason': 'An ordinary user and the required native tools are necessary',
                          'missing_tools': missing}))
        return 2
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    if result.skipped or result.testsRun == 0:
        print(json.dumps({'status': 'BLOCKED', 'scope': 'ordinary host controls',
                          'tests': result.testsRun, 'skipped': len(result.skipped)}))
        return 2
    print(json.dumps({'status': 'passed' if result.wasSuccessful() else 'failed',
                      'scope': 'host parser/guard controls and ordinary native helpers; no mount or guest execution',
                      'tests': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors)}))
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
