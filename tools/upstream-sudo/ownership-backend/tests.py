#!/usr/bin/env python3
"""Ordinary controls; synthetic receipts never qualify an OverlayFS run."""
import contextlib
import copy
import importlib.util
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location('ownership_backend_run', HERE / 'run.py')
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


def item(path, *, ino=30, uid=0, gid=0, mode=0o666, nlink=2, data=runner.LOWER, kind='regular'):
    return {'path': path, 'errno': 0, 'kind': kind, 'dev': 100, 'ino': ino, 'uid': uid, 'gid': gid,
            'mode': mode, 'nlink': nlink, 'rdev': 0, 'size': len(data) if kind == 'regular' else 0,
            'mtime_ns': 1000000000, 'ctime_ns': 2000000000, 'data_hex': data.hex() if kind == 'regular' else ''}


def missing(path):
    return {'path': path, 'errno': 2}


def receipt(divergent=False):
    """Synthetic parser input; distinct from every native execution result."""
    root = Path('/tmp/fixed-control/fixture')
    recorded = {'native_uid': 1001, 'native_gid': 1001}
    pin = [100, 1]
    outer = {'mount_namespace': [4, 10], 'pid_namespace': [4, 11], 'user_namespace': [4, 12]}
    records = []
    for label, ino in (('lower', 10), ('upper', 20), ('work', 21), ('merged', 22)):
        records.append({'event': 'mount-observation', 'label': label, 'mount_id': 10,
                        'filesystem_magic': 0xef53, 'filesystem_id': [1, 2], 'object': [100, ino],
                        'mountinfo': '10 1 8:1 / / rw,relatime - ext4 /dev/root rw\n'})
    lower = [item('', ino=10, mode=0o755, kind='directory'), item('links', ino=11, mode=0o777, kind='directory'),
             item('links/source'), item('links/alias')]
    upper = [item('', ino=20, uid=1001, gid=1001, mode=0o700, kind='directory')]
    def backing(phase, values):
        return {'event': 'backing-snapshot', 'phase': phase, 'mount_id': 10, 'entries': copy.deepcopy(values)}
    records.extend((backing('lower-before', lower), backing('upper-before', upper)))
    options = 'lowerdir=' + str(root / 'lower') + ',upperdir=/proc/self/fd/7,workdir=/proc/self/fd/8'
    def mounting(cycle):
        return [{'event': 'mount-attempt', 'cycle': cycle, 'target': str(root / 'merged'), 'source': 'overlay',
                 'type': 'overlay', 'flags': 0, 'attempts': [{'options': options + ',index=off', 'errno': 0}]},
                {'event': 'mount-observation', 'label': 'overlay-' + str(cycle), 'mount_id': 100 + cycle,
                 'filesystem_magic': 0x794c7630, 'filesystem_id': [3, cycle], 'object': [200, 1],
                 'mountinfo': f'{100 + cycle} 10 0:99 / {root}/merged rw,relatime - overlay overlay rw,{options},nouserxattr\n'}]
    def actor(cycle):
        return {'event': 'actor', 'cycle': cycle, 'inner_pid': cycle + 1, 'host_pid': 200 + cycle,
                'parent_host_pid': 200, 'drop_observed_before_open': True, 'terminal_observed': True,
                'reaped': True, 'uids': [1001] * 4, 'gids': [1001] * 4, 'groups': 0,
                'capabilities_zero': True, 'no_new_privs': 1, 'death_signal': int(signal.SIGKILL),
                'wait_status': 0, 'errno': 0, 'write_completed': cycle == 1, 'rename_completed': cycle == 1,
                'remount_observed': cycle == 2}
    def merged(phase, values):
        return {'event': 'merged-snapshot', 'phase': phase,
                'entries': [item('links', ino=11, mode=0o777, kind='directory'), *copy.deepcopy(values)]}
    written_source = item('source', ino=40, data=runner.CHANGED, nlink=1 if divergent else 2)
    written_alias = item('alias', ino=30 if divergent else 40, data=runner.LOWER if divergent else runner.CHANGED,
                         nlink=2)
    renamed_alias = copy.deepcopy(written_alias)
    renamed_alias['path'] = 'renamed'
    after_rename = [written_source, missing('alias'), renamed_alias]
    upper_after = copy.deepcopy(upper) + [item('links', ino=41, mode=0o777, kind='directory'),
                                         {**written_source, 'path': 'links/source'},
                                         {**renamed_alias, 'path': 'links/renamed', 'ino': 42 if divergent else 40},
                                         item('links/alias', ino=50, mode=0, nlink=1, kind='character')]
    records.extend(mounting(1))
    records.extend((actor(1), merged('before-write', [item('source'), item('alias'), missing('renamed')]),
                    merged('after-write', [written_source, written_alias, missing('renamed')]),
                    merged('after-rename', after_rename), {'event': 'unmount', 'cycle': 1, 'flags': 0, 'errno': 0},
                    backing('lower-after-write', lower), backing('upper-after-write', upper_after)))
    records.extend(mounting(2))
    records.extend((actor(2), merged('after-remount', after_rename),
                    {'event': 'unmount', 'cycle': 2, 'flags': 0, 'errno': 0},
                    backing('lower-after-remount', lower), backing('upper-after-remount', upper_after)))
    records.append({'event': 'supervisor', 'status': 'completed', 'stage': 'native-measurement',
                    'child_started': True, 'child_stage': 11, 'child_errno': 0, 'init_host_pid': 200, 'init_inner_pid': 1,
                    'mount_namespace': [4, 20], 'pid_namespace': [4, 21], 'user_namespace': [4, 12],
                    'namespace_boundaries_observed': True, 'init_alive_before_teardown': True,
                    'teardown_signal': int(signal.SIGKILL), 'init_terminal_observed': True, 'init_reaped': True,
                    'init_wait_status': int(signal.SIGKILL), 'init_killed_by_sigkill': True,
                    'no_children': True, 'outer_mounts_unchanged': True, 'cleanup_observed': True,
                    'removed_objects': 12, 'root': pin})
    event = {'status': 0, 'command': ['/usr/bin/sudo', '-n', '--', '/usr/bin/timeout', '-s', 'KILL', '80',
                                    str(root.parent / 'overlay-probe'), str(root), '1001', '1001'],
             'timeout_seconds': 90, 'log': 'native.log'}
    return records, event, recorded, pin, outer, root


def record(values, event, key=None, value=None):
    return next(row for row in values if row['event'] == event and (key is None or row.get(key) == value))


class ReceiptControls(unittest.TestCase):
    def test_complete_synthetic_receipt(self):
        value = runner.verify_native(*receipt())
        self.assertTrue(value['lower_unchanged'])
        self.assertTrue(all(value['features'].values()))

    def test_successful_write_can_measure_alias_divergence(self):
        value = runner.verify_native(*receipt(divergent=True))
        for field in ('alias_content_after_write', 'alias_dev_ino_equal_after_write', 'alias_link_count_after_write',
                      'renamed_alias_content', 'renamed_alias_dev_ino_equal', 'renamed_alias_link_count'):
            self.assertIs(value['features'][field], False)
        self.assertTrue(value['features']['merged_content_preserved_across_remount'])

    def test_absent_observed_index_stays_unknown_despite_request(self):
        value = runner.verify_native(*receipt())
        self.assertIsNone(value['mounts']['overlay-1']['observed_index'])
        args = receipt()
        record(args[0], 'mount-observation', 'label', 'overlay-1')['mountinfo'] = \
            record(args[0], 'mount-observation', 'label', 'overlay-1')['mountinfo'].rstrip('\n') + ',index=off\n'
        self.assertEqual(runner.verify_native(*args)['mounts']['overlay-1']['observed_index'], 'off')

    def test_only_existing_einval_retry_is_accepted(self):
        args = receipt()
        selected = record(args[0], 'mount-attempt', 'cycle', 1)
        selected['attempts'][0]['errno'] = 22
        selected['attempts'].append({'options': selected['attempts'][0]['options'][:-10], 'errno': 0})
        runner.verify_native(*args)
        for error in (1, 5, 95):
            selected['attempts'][0]['errno'] = error
            with self.subTest(error=error), self.assertRaises(ValueError):
                runner.verify_native(*args)

    def test_failed_prerequisite_never_measures_feature_support(self):
        for field, cycle in (('write_completed', 1), ('rename_completed', 1), ('remount_observed', 2)):
            args = receipt()
            record(args[0], 'actor', 'cycle', cycle)[field] = False
            with self.subTest(field=field), self.assertRaises(ValueError):
                runner.verify_native(*args)

    def test_failed_command_or_changed_invocation_is_rejected(self):
        for status in (1, 2, 124, -9, False, '0'):
            args = receipt()
            args[1]['status'] = status
            with self.subTest(status=status), self.assertRaises(ValueError):
                runner.verify_native(*args)
        args = receipt()
        args[1]['command'][-1] = '0'
        with self.assertRaises(ValueError):
            runner.verify_native(*args)

    def test_cleanup_retry_cannot_hide_first_unmount_failure(self):
        args = receipt()
        selected = record(args[0], 'unmount', 'cycle', 1)
        selected['errno'] = 16
        with self.assertRaises(ValueError):
            runner.verify_native(*args)
        args[0].insert(args[0].index(selected) + 1, {**selected, 'errno': 0})
        with self.assertRaises(ValueError):
            runner.verify_native(*args)

    def test_all_observation_phases_must_exist_once_in_order(self):
        for index in range(len(receipt()[0])):
            args = receipt()
            args[0].pop(index)
            with self.subTest(missing=index), self.assertRaises(ValueError):
                runner.verify_native(*args)
            args = receipt()
            args[0].insert(index, copy.deepcopy(args[0][index]))
            with self.subTest(duplicate=index), self.assertRaises(ValueError):
                runner.verify_native(*args)

    def test_actual_actor_and_namespace_lifetimes_are_required(self):
        for field in ('drop_observed_before_open', 'terminal_observed', 'reaped', 'capabilities_zero'):
            args = receipt()
            record(args[0], 'actor', 'cycle', 1)[field] = False
            with self.subTest(field=field), self.assertRaises(ValueError):
                runner.verify_native(*args)
        for field in ('init_alive_before_teardown', 'init_terminal_observed', 'init_reaped',
                      'init_killed_by_sigkill', 'no_children', 'cleanup_observed', 'outer_mounts_unchanged'):
            args = receipt()
            args[0][-1][field] = False
            with self.subTest(field=field), self.assertRaises(ValueError):
                runner.verify_native(*args)

    def test_sent_signal_without_matching_wait_status_is_rejected(self):
        for wait_status in (0, 15, 256, False, None):
            args = receipt()
            args[0][-1]['init_wait_status'] = wait_status
            with self.subTest(wait_status=wait_status), self.assertRaises(ValueError):
                runner.verify_native(*args)

    def test_wrong_ids_groups_caps_parent_or_namespace_are_rejected(self):
        for field, value in (('uids', [0] * 4), ('gids', [0] * 4), ('groups', 1),
                             ('death_signal', 0), ('no_new_privs', 0), ('parent_host_pid', 201)):
            args = receipt()
            record(args[0], 'actor', 'cycle', 1)[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                runner.verify_native(*args)
        for field in ('mount_namespace', 'pid_namespace'):
            args = receipt()
            args[0][-1][field] = args[4][field]
            with self.subTest(field=field), self.assertRaises(ValueError):
                runner.verify_native(*args)

    def test_lower_identity_content_and_non_atime_metadata_are_immutable(self):
        for field in ('dev', 'ino', 'uid', 'gid', 'mode', 'nlink', 'size', 'mtime_ns', 'ctime_ns'):
            args = receipt()
            record(args[0], 'backing-snapshot', 'phase', 'lower-after-remount')['entries'][2][field] += 1
            with self.subTest(field=field), self.assertRaises(ValueError):
                runner.verify_native(*args)
        args = receipt()
        record(args[0], 'backing-snapshot', 'phase', 'lower-after-write')['entries'][2]['data_hex'] = b'X'.hex() * len(runner.LOWER)
        with self.assertRaises(ValueError):
            runner.verify_native(*args)

    def test_observed_merged_identity_changes_are_preserved(self):
        args = receipt()
        selected = record(args[0], 'merged-snapshot', 'phase', 'after-remount')['entries'][1]
        selected['ino'] += 500
        selected['nlink'] += 1
        value = runner.verify_native(*args)
        self.assertFalse(value['features']['merged_dev_ino_equal_across_remount'])
        self.assertFalse(value['features']['merged_link_counts_preserved_across_remount'])

    def test_observed_remount_content_loss_is_preserved(self):
        args = receipt()
        selected = record(args[0], 'merged-snapshot', 'phase', 'after-remount')['entries'][1]
        selected['data_hex'] = runner.LOWER.hex()
        selected['size'] = len(runner.LOWER)
        upper = record(args[0], 'backing-snapshot', 'phase', 'upper-after-remount')['entries'][2]
        upper['data_hex'] = runner.LOWER.hex()
        upper['size'] = len(runner.LOWER)
        self.assertFalse(runner.verify_native(*args)['features']['merged_content_preserved_across_remount'])

    def test_stopped_upper_must_independently_contain_written_and_renamed_objects(self):
        for change in ('empty', 'missing-source', 'old-source', 'lower-object', 'missing-renamed', 'nonregular-renamed'):
            args = receipt(divergent=True)
            for phase in ('upper-after-write', 'upper-after-remount'):
                selected = record(args[0], 'backing-snapshot', 'phase', phase)['entries']
                source = next(entry for entry in selected if entry['path'] == 'links/source')
                renamed = next(entry for entry in selected if entry['path'] == 'links/renamed')
                if change == 'empty': del selected[1:]
                if change == 'missing-source': selected.remove(source)
                if change == 'old-source': source.update(data_hex=runner.LOWER.hex(), size=len(runner.LOWER))
                if change == 'lower-object': source['ino'] = 30
                if change == 'missing-renamed': selected.remove(renamed)
                if change == 'nonregular-renamed': renamed.update(kind='character', data_hex='', size=0)
            with self.subTest(change=change), self.assertRaises(ValueError):
                runner.verify_native(*args)

    def test_renamed_raw_upper_bytes_can_differ_without_assuming_metacopy_off(self):
        args = receipt(divergent=True)
        for phase in ('upper-after-write', 'upper-after-remount'):
            renamed = next(entry for entry in record(args[0], 'backing-snapshot', 'phase', phase)['entries']
                           if entry['path'] == 'links/renamed')
            renamed.update(data_hex='', size=0)
        value = runner.verify_native(*args)
        self.assertFalse(value['features']['stopped_upper_renamed_bytes_equal_merged_after_rename'])
        self.assertFalse(value['features']['stopped_upper_renamed_bytes_equal_merged_after_remount'])

    def test_write_return_without_intended_bytes_is_rejected(self):
        args = receipt()
        selected = record(args[0], 'merged-snapshot', 'phase', 'after-write')['entries'][1]
        selected['data_hex'] = runner.LOWER.hex()
        selected['size'] = len(runner.LOWER)
        with self.assertRaises(ValueError):
            runner.verify_native(*args)

    def test_wrong_mount_identity_propagation_or_options_are_rejected(self):
        for change in ('wrong-id', 'shared', 'wrong-target', 'wrong-type', 'index-change'):
            args = receipt()
            selected = record(args[0], 'mount-observation', 'label', 'overlay-1')
            if change == 'wrong-id': selected['mount_id'] += 1
            if change == 'shared': selected['mountinfo'] = selected['mountinfo'].replace(' - ', ' shared:7 - ')
            if change == 'wrong-target': selected['mountinfo'] = selected['mountinfo'].replace('/merged ', '/elsewhere ')
            if change == 'wrong-type': selected['mountinfo'] = selected['mountinfo'].replace(' - overlay ', ' - tmpfs ')
            if change == 'index-change': record(args[0], 'mount-attempt', 'cycle', 1)['attempts'][0]['options'] += ',index=on'
            with self.subTest(change=change), self.assertRaises(ValueError):
                runner.verify_native(*args)

    def test_inventory_rejects_duplicate_escape_oversize_and_missing_bytes(self):
        for change in ('duplicate', 'escape', 'oversize', 'missing-data'):
            args = receipt()
            selected = record(args[0], 'backing-snapshot', 'phase', 'lower-before')['entries']
            if change == 'duplicate': selected.append(copy.deepcopy(selected[-1]))
            if change == 'escape': selected[-1]['path'] = '../outside'
            if change == 'oversize': selected[-1]['data_hex'] = 'aa' * 513
            if change == 'missing-data': del selected[-1]['data_hex']
            with self.subTest(change=change), self.assertRaises(ValueError):
                runner.verify_native(*args)

    def test_native_record_reader_rejects_duplicate_keys_and_truncation(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'native.log'
            for value in ('{"event":"supervisor","event":"other"}\n', '{"event":"supervisor"}', '[]\n'):
                path.write_text(value)
                with self.subTest(value=value), self.assertRaises(ValueError):
                    runner.native_records(path)


class ControllerControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='overlay-controller-control-')
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()

    def test_actual_context_rejects_unapproved_invocation_without_writes(self):
        work = self.base / 'uncreated'
        with self.assertRaises(ValueError):
            runner.context({}, work)
        self.assertFalse(work.exists())

    def test_source_candidate_and_reviewed_recipe_pin_are_both_bound(self):
        checkout = self.base / 'checkout'
        here = checkout / 'tools/upstream-sudo/ownership-backend'
        here.mkdir(parents=True)
        (here / 'run.py').write_bytes(b'original source\n')
        relative = 'tools/upstream-sudo/ownership-backend/run.py'
        sha = 'a' * 40
        tree = '160000 commit ' + runner.REVIEWED_RECIPE['commit'] + '\t' + runner.REVIEWED_RECIPE['gitlink'] + '\n'
        with mock.patch.object(runner, 'HERE', here), mock.patch.object(runner, 'SOURCE_FILES', (relative,)):
            with mock.patch.object(runner.subprocess, 'check_output', side_effect=[sha + '\n', b'original source\n', tree]):
                value = runner.source_identity(checkout, sha)
            self.assertFalse(value['reviewed_recipe']['component_source_hashed_on_runner'])
            with mock.patch.object(runner.subprocess, 'check_output', side_effect=[sha + '\n', b'original source\n', tree.replace(runner.REVIEWED_RECIPE['commit'], 'b' * 40)]), self.assertRaises(ValueError):
                runner.source_identity(checkout, sha)
            (here / 'run.py').write_bytes(b'changed source\n')
            with mock.patch.object(runner.subprocess, 'check_output', side_effect=[sha + '\n', b'original source\n']), self.assertRaises(ValueError):
                runner.source_identity(checkout, sha)

    def test_loader_closure_rejects_missing_relative_and_duplicate_inputs(self):
        good = 'linux-vdso.so.1 (0x1234)\nlibc.so.6 => /lib/libc.so.6 (0x2345)\n/lib/ld.so (0x3456)\n'
        self.assertEqual(len(runner.libraries(good)), 2)
        for value in ('', 'libc.so.6 => not found\n', 'lib/ld.so (0x3456)\n', '/lib/ld.so (0x1)\n/lib/ld.so (0x2)\n'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                runner.libraries(value)

    def test_cleanup_requires_observed_teardown_and_matching_command_exit(self):
        args = receipt()
        self.assertTrue(runner.cleanup_evidence(args[0], args[1], args[3]))
        for field in ('cleanup_observed', 'init_terminal_observed', 'init_reaped', 'init_killed_by_sigkill', 'no_children'):
            copied = copy.deepcopy(args)
            copied[0][-1][field] = False
            with self.subTest(field=field):
                self.assertFalse(runner.cleanup_evidence(copied[0], copied[1], copied[3]))
        args[1]['status'] = 124
        self.assertFalse(runner.cleanup_evidence(args[0], args[1], args[3]))

    def test_ordinary_removal_rejects_replaced_root_symlink_and_nonempty_root(self):
        root = self.base / 'fixture'
        root.mkdir()
        pin = runner.identity(root)
        (root / 'remaining').write_text('inert')
        with self.assertRaises(OSError):
            runner.remove_empty_root(root, pin)
        old = self.base / 'old'
        root.rename(old)
        root.symlink_to(old, target_is_directory=True)
        with self.assertRaises(ValueError):
            runner.remove_empty_root(root, pin)
        root.unlink()
        root.mkdir()
        with self.assertRaises(ValueError):
            runner.remove_empty_root(root, pin)
        self.assertEqual((old / 'remaining').read_text(), 'inert')

    def simulate_failure(self, *, native_timeout=False, outer_change=False, invalid_cleanup=False):
        work = self.base / 'work'
        recorded = {'checkout': str(self.base), 'source_sha': 'a' * 40, 'source_identity': {'commit': 'a' * 40},
                    'native_uid': os.getuid(), 'native_gid': os.getgid()}
        before = {'mounts_sha256': 'original'}
        after = {'mounts_sha256': 'changed' if outer_change else 'original'}
        def fake_command(argv, output, timeout):
            if output.name == 'build.log':
                (work / 'overlay-probe').write_bytes(b'synthetic parser control')
                output.write_bytes(b'')
            elif output.name == 'loader.log':
                output.write_text('/lib/ld.so (0x1)\n')
            else:
                output.write_text(json.dumps({'event': 'supervisor', 'status': 'blocked', 'stage': 'namespaces',
                                              'child_started': False, 'cleanup_observed': not invalid_cleanup}) + '\n')
                if native_timeout:
                    raise subprocess.TimeoutExpired(argv, timeout)
                return {'command': argv, 'status': 2, 'timeout_seconds': timeout, 'log': output.name}
            return {'command': argv, 'status': 0, 'timeout_seconds': timeout, 'log': output.name}
        def fake_tool(path, system=True):
            return {'path': str(path), 'system': system, 'sha256': 'synthetic'}
        with mock.patch.object(runner, 'command', side_effect=fake_command), \
                mock.patch.object(runner, 'tool', side_effect=fake_tool), \
                mock.patch.object(runner, 'source_identity', return_value=recorded['source_identity']), \
                mock.patch.object(runner, 'outer_snapshot', side_effect=[before, after]), \
                contextlib.redirect_stdout(io.StringIO()):
            status = runner.run(work, recorded)
        return status, json.loads((work / 'report.json').read_text()), work

    def test_unavailable_capability_stays_blocked_and_unqualified(self):
        status, report, work = self.simulate_failure()
        self.assertEqual(status, 2)
        self.assertFalse(report['measurement_completed'])
        self.assertTrue(report['private_root_removed'])
        self.assertFalse((work / 'fixture').exists())
        self.assertTrue(all(value is None for value in report['features'].values()))
        for field in runner.UNQUALIFIED:
            self.assertIs(report[field], False)

    def test_timeout_retains_unverified_fixture_and_fails(self):
        status, report, work = self.simulate_failure(native_timeout=True)
        self.assertEqual(status, 1)
        self.assertFalse(report['private_root_removed'])
        self.assertTrue((work / 'fixture').exists())
        self.assertFalse(report['measurement_completed'])

    def test_changed_outer_inputs_or_cleanup_failure_are_fatal(self):
        status, report, work = self.simulate_failure(outer_change=True)
        self.assertEqual(status, 1)
        self.assertFalse(report['outer_inputs_unchanged'])
        self.assertTrue((work / 'fixture').exists())
        # Independent fresh work directory for the second negative control.
        self.base = self.base / 'second'
        self.base.mkdir()
        status, report, work = self.simulate_failure(invalid_cleanup=True)
        self.assertEqual(status, 1)
        self.assertFalse(report['private_root_removed'])
        self.assertTrue((work / 'fixture').exists())


NATIVE_CONTROL = r'''
#define main fixed_probe_main
#include "probe.c"
#undef main
static int failures, checks;
static void check(bool yes, const char *name) {
    ++checks; printf("%s: %s\n", yes ? "PASS" : "FAIL", name); if (!yes) ++failures;
}
int main(int argc, char **argv) {
    if (argc != 2 || geteuid() == 0) return 2;
    int root = open(argv[1], O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    unsigned long mnt;
    if (root < 0 || !mount_id(root, &mnt)) return 2;
    check(empty_directory(root), "ordinary fresh directory is empty");
    int source = openat(root, "source", O_CREAT | O_EXCL | O_RDWR | O_CLOEXEC, 0600);
    if (source < 0 || write(source, lower_bytes, sizeof(lower_bytes)-1) != (ssize_t)sizeof(lower_bytes)-1 ||
        linkat(root, "source", root, "alias", 0)) return 2;
    close(source);
    struct entry a, b, absent;
    check(capture(root, "source", "source", false, &a) && capture(root, "alias", "alias", false, &b) &&
        same(identity_of(a.state), identity_of(b.state)) && a.state.st_nlink == 2 &&
        a.length == sizeof(lower_bytes)-1 && !memcmp(a.data, lower_bytes, a.length), "actual hardlink identity and bytes");
    check(capture(root, "missing", "missing", true, &absent) && absent.error == ENOENT,
        "actual missing object remains ENOENT");
    struct stat altered = a.state;
    altered.st_atim.tv_sec++;
    check(unchanged(a.state, altered), "read-atime alone is excluded");
    altered.st_ctim.tv_nsec++;
    check(!unchanged(a.state, altered), "ctime change is retained");
    source = openat(root, "source", O_WRONLY | O_TRUNC | O_CLOEXEC);
    if (source < 0 || write(source, changed_bytes, sizeof(changed_bytes)-1) != (ssize_t)sizeof(changed_bytes)-1) return 2;
    close(source);
    check(capture(root, "alias", "alias", false, &b) && b.length == sizeof(changed_bytes)-1 &&
        !memcmp(b.data, changed_bytes, b.length), "ordinary backing hardlink observes actual write");
    check(renameat(root, "alias", root, "renamed") == 0 && capture(root, "renamed", "renamed", false, &b) &&
        capture(root, "alias", "alias", true, &absent) && absent.error == ENOENT, "ordinary rename observes exact names");
    struct tree *tree = calloc(1, sizeof(*tree));
    check(tree && scan_tree(root, "", 0, mnt, tree) && tree->count == 3, "actual bounded tree snapshot");
    memset(tree, 0, sizeof(*tree));
    check(!scan_tree(root, "", 0, mnt + 1, tree), "snapshot rejects wrong mount identity");
    source = openat(root, "oversize", O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
    if (source < 0 || ftruncate(source, DATA_BYTES + 1)) return 2;
    close(source);
    check(!capture(root, "oversize", "oversize", false, &a) && errno == EFBIG, "snapshot rejects oversized real object");
    unlinkat(root, "oversize", 0); unlinkat(root, "source", 0); unlinkat(root, "renamed", 0);
    if (mkdirat(root, "lower", 0700)) return 2;
    int lower = openat(root, "lower", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    if (lower < 0 || symlinkat("/", lower, "escape")) return 2;
    size_t removed = 0;
    check(!clean_directory(root, mnt, 0, &removed) && errno == ELOOP && faccessat(lower, "escape", F_OK, AT_SYMLINK_NOFOLLOW) == 0,
        "cleanup rejects and preserves an escaping symlink");
    unlinkat(lower, "escape", 0);
    source = openat(lower, "inert", O_CREAT | O_EXCL | O_WRONLY | O_CLOEXEC, 0600);
    if (source < 0) return 2;
    close(source); close(lower);
    removed = 0;
    check(!clean_directory(root, mnt + 1, 0, &removed), "cleanup rejects unexpected mount identity");
    removed = 0;
    check(clean_directory(root, mnt, 0, &removed) && removed == 2 && empty_directory(root),
        "cleanup removes only the bounded pinned fixed tree");
    if (mkdirat(root, "unexpected", 0700)) return 2;
    removed = 0;
    check(!clean_directory(root, mnt, 0, &removed) && errno == EINVAL,
        "cleanup rejects unexpected top-level data");
    unlinkat(root, "unexpected", AT_REMOVEDIR);
    removed = 0;
    check(!clean_directory(root, mnt, DEPTH + 1, &removed), "cleanup depth bound fails closed");
    if (mkdirat(root, "lower", 0700)) return 2;
    removed = OBJECTS;
    check(!clean_directory(root, mnt, 0, &removed) && errno == EOVERFLOW, "cleanup object bound fails closed");
    unlinkat(root, "lower", AT_REMOVEDIR);
    struct context ctx = {0}; struct stat root_state;
    if (strlen(argv[1]) >= sizeof(ctx.root) || fstat(root, &root_state)) return 2;
    strcpy(ctx.root, argv[1]); ctx.pinned = identity_of(root_state);
    check(pinned_root(&ctx), "actual canonical pinned-root entry");
    ctx.pinned.ino++;
    check(!pinned_root(&ctx) && errno == ESTALE, "canonical entry rejects a different pinned inode");
    if (chdir("/")) return 2;
    char buffer[4]; int pipes[2];
    if (pipe2(pipes, O_CLOEXEC | O_NONBLOCK)) return 2;
    check(!transfer(pipes[0], buffer, sizeof(buffer), false, 20) && errno == ETIMEDOUT,
        "protocol deadline rejects absent data");
    close(pipes[0]); close(pipes[1]);
    pid_t parent = getpid(), child = fork();
    if (!child) {
        if (prctl(PR_SET_PDEATHSIG, SIGKILL) || getppid() != parent) _exit(2);
        for (;;) pause();
    }
    int fd = child > 0 ? lifetime(child) : -1, status = 0;
    bool live = fd >= 0 && running(fd);
    check(live, "actual retained child pidfd is nonterminal");
    bool killed = live && kill_lifetime(fd) && terminal(fd, 2000);
    check(killed && !running(fd), "actual pidfd observes exit transition");
    bool waited = killed && waitpid(child, &status, 0) == child;
    check(waited && WIFSIGNALED(status) && WTERMSIG(status) == SIGKILL && terminal(fd, 100) && !running(fd),
        "actual wait status and reaped pidfd retain teardown evidence");
    if (!waited && child > 0) { kill(child, SIGKILL); waitpid(child, &status, 0); }
    if (fd >= 0) close(fd);
    const char *empty_status[] = {"Name:\tcontrol\nGroups:\t\n", "Name:\tcontrol\nGroups:\t \n",
        "Name:\tcontrol\nGroups: \t \t\n"};
    for (size_t i = 0; i < sizeof(empty_status) / sizeof(empty_status[0]); ++i)
        check(empty_groups(empty_status[i]), "empty supplementary groups permit only horizontal whitespace");
    const char *invalid_status[] = {"Name:\tcontrol\nGroups:\t0\n", "Name:\tcontrol\nGroups:\t 27 \n",
        "Name:\tcontrol\nGroups:\tx\n", "Name:\tcontrol\nGroups:\t\v\n", "Name:\tcontrol\nGroups:\t\r\n",
        "Name:\tcontrol\nGroups:\t ", "Name:\tcontrol\nUid:\t1000\n",
        "Name:\tcontrol\nGroups:\t\nGroups:\t\n", "Name:\tcontrol\nXGroups:\t\n"};
    for (size_t i = 0; i < sizeof(invalid_status) / sizeof(invalid_status[0]); ++i)
        check(!empty_groups(invalid_status[i]), "nonempty malformed missing or duplicate supplementary groups fail closed");
    free(tree); close(root);
    printf("Native ordinary controls: %d checks, %d failures\n", checks, failures);
    return failures ? 1 : 0;
}
'''


# This control uses the pre-existing process_status interface, so the same
# source can be compiled against the published failing probe and the repair.
# Its positive precondition is observed, never assumed from the host label.
PROCESS_STATUS_CONTROL = r'''
#define main fixed_probe_main
#include "probe.c"
#undef main
int main(void) {
    struct actor_result own = {0};
    if (geteuid() == 0 || !credentials(&own) || !process_status(0, &own, false)) return 2;
    bool expected = own.groups == 0 && own.capabilities_zero == 1 && own.no_new_privs == 1;
    bool observed = process_status(own.host_pid, &own, true);
    printf("{\"uid\":%u,\"gid\":%u,\"groups\":%d,\"capabilities_zero\":%s,\"no_new_privs\":%d,"
           "\"empty_dropped_context\":%s,\"observer_accepted\":%s}\n",
           own.uids[0], own.gids[0], own.groups, own.capabilities_zero ? "true" : "false", own.no_new_privs,
           expected ? "true" : "false", observed ? "true" : "false");
    return observed == expected ? 0 : 1;
}
'''


class NativeControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.geteuid() == 0:
            raise RuntimeError('These controls require the ordinary host user')
        cls.temporary = tempfile.TemporaryDirectory(prefix='overlay-native-control-')
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.base = Path(cls.temporary.name)
        cls.probe = cls.base / 'probe'
        cls.control = cls.base / 'control'
        cls.status_control = cls.base / 'status-control'
        source = cls.base / 'control.c'
        source.write_text(NATIVE_CONTROL)
        status_source = cls.base / 'status-control.c'
        status_source.write_text(PROCESS_STATUS_CONTROL)
        for selected, output in ((HERE / 'probe.c', cls.probe), (source, cls.control), (status_source, cls.status_control)):
            result = subprocess.run(['/usr/bin/cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-O2',
                                     '-I', str(HERE), str(selected), '-o', str(output)],
                                    text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20)
            if result.returncode:
                raise AssertionError(result.stdout)

    def test_actual_helpers_with_real_files_descriptors_and_pidfds(self):
        root = self.base / 'ordinary-root'
        root.mkdir(mode=0o700)
        result = subprocess.run([str(self.control), str(root)], text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('Native ordinary controls: 34 checks, 0 failures', result.stdout)

    def test_existing_observer_interface_against_actual_proc_status(self):
        result = subprocess.run([str(self.status_control)], text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=5)
        self.assertEqual(result.returncode, 0, result.stdout)
        value = json.loads(result.stdout)
        self.assertEqual(value['observer_accepted'], value['empty_dropped_context'])
        self.assertEqual(value['groups'], len(os.getgroups()))
        print('Actual process_status control context: ' + result.stdout.strip())

    def test_actual_probe_blocks_before_any_privileged_operation(self):
        root = self.base / 'not-created'
        result = subprocess.run([str(self.probe), str(root), str(os.getuid()), str(os.getgid())],
                                text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=5)
        self.assertEqual(result.returncode, 2, result.stdout)
        observation = json.loads(result.stdout)
        self.assertEqual(observation['status'], 'blocked')
        self.assertFalse(observation['child_started'])
        self.assertFalse(root.exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
