#!/usr/bin/env python3
"""Ordinary actual-helper and receipt controls; no local privileged measurement."""
import copy
import importlib.util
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
SPEC = importlib.util.spec_from_file_location('native_backing_run', HERE / 'run.py')
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


def item(path, ino, *, uid=0, gid=0, mode=0o400, data=runner.LOWER, directory=False):
    return {'path': path, 'errno': 0, 'kind': 'directory' if directory else 'regular',
            'dev': 10, 'ino': ino, 'uid': uid, 'gid': gid, 'mode': mode,
            'nlink': 2 if directory else 1, 'rdev': 0, 'size': 0 if directory else len(data),
            'mtime_ns': 1000000000, 'ctime_ns': 2000000000, 'data_hex': '' if directory else data.hex()}


def receipt(lane='mapped-lower'):
    """Synthetic parser input, never native mount evidence."""
    mapped = lane == 'mapped-lower'
    root = Path('/tmp/fixed-native-backing/' + lane + '-fixture')
    recorded = {'native_uid': 1001, 'native_gid': 1001}
    pin = [10, 1]
    outer = {'mount_namespace': [4, 10], 'pid_namespace': [4, 11], 'user_namespace': [4, 12]}
    records = [{'event': 'uapi', 'stage': 'mount-private', 'errno': 0}]
    def mount(label, ino, number=50, kind='ext4', ro=False):
        at = str(root / label) if number != 50 else '/'
        options = 'ro,relatime' if ro else 'rw,relatime'
        return {'event': 'mount-observation', 'label': label, 'mount_id': number,
                'filesystem_magic': 0x794c7630 if kind == 'overlay' else 0xef53, 'filesystem_id': [1, 2],
                'object': [10 if kind == 'ext4' else 20, ino],
                'mountinfo': f'{number} 1 8:1 / {at} {options} - {kind} /dev/root rw\n'}
    for label, ino in (('lower', 10), ('upper', 20), ('work', 21), ('merged', 22), ('host', 30)):
        records.append(mount(label, ino))
    lower = [item('', 10, mode=0o755, directory=True), item('search', 11, mode=0o700, directory=True),
             item('search/secret', 12), item('read', 13), item('write', 14, mode=0o600), item('zero', 15, mode=0),
             item('other', 16, uid=65534, gid=65534), item('public', 17, mode=0o444, data=runner.PUBLIC)]
    upper = [item('', 20, uid=1001, gid=1001, mode=0o700, directory=True),
             item('existing', 23, uid=1001, gid=1001, mode=0o600, data=runner.UPPER)]
    host = [item('', 30, mode=0o755, directory=True), item('restricted', 31, data=runner.HOST),
            item('public', 32, mode=0o444, data=runner.PUBLIC)]
    def backing(name, phase, values):
        return {'event': 'backing-snapshot', 'phase': name + '-' + phase, 'mount_id': 50, 'entries': copy.deepcopy(values)}
    for name, values in (('lower', lower), ('upper', upper), ('host', host)):
        records.append(backing(name, 'before', values))
    if mapped:
        records += [{'event': 'uapi', 'stage': name, 'errno': 0} for name in ('unshare-user-namespace', 'uid_map', 'setgroups', 'gid_map')]
        records.append({'event': 'mapping-namespace', 'host_pid': 202, 'terminal_observed': True, 'reaped': True,
                        'wait_status': 0, 'errno': 0, 'namespace': [4, 24], 'uid_map': '         0       1001          1\n',
                        'gid_map': '0 1001 1\n'})
    records += [{'event': 'uapi', 'stage': 'open_tree-lower-clone', 'errno': 0},
                {'event': 'lower-attributes', 'readonly_requested': True, 'idmap_requested': mapped, 'errno': 0},
                {'event': 'uapi', 'stage': 'mount_setattr-lower', 'errno': 0},
                {'event': 'uapi', 'stage': 'move_mount-lower', 'errno': 0}, mount('lower-view', 10, 60, ro=True),
                {'event': 'lower-binding', 'source_object': [10, 10], 'view_object': [10, 10],
                 'source_mount_id': 50, 'view_mount_id': 60, 'view_fd': 8, 'readonly_observed': True,
                 'source_uid': 0, 'source_gid': 0, 'view_uid': 1001 if mapped else 0, 'view_gid': 1001 if mapped else 0}]
    options = 'lowerdir=/proc/self/fd/8,upperdir=/proc/self/fd/9,workdir=/proc/self/fd/10'
    records.append({'event': 'mount-attempt', 'target': str(root / 'merged'), 'source': 'overlay', 'type': 'overlay', 'flags': 0,
                    'lower_fd': 8, 'upper_fd': 9, 'work_fd': 10, 'attempts': [{'options': options + ',index=off', 'errno': 0}]})
    records.append(mount('overlay', 55, 70, 'overlay'))
    records.append({'event': 'actor', 'inner_pid': 3 if mapped else 2, 'host_pid': 203, 'parent_host_pid': 200,
                    'drop_observed_before_open': True, 'terminal_observed': True, 'reaped': True,
                    'uids': [1001] * 4, 'gids': [1001] * 4, 'groups': 0, 'capabilities_zero': True,
                    'no_new_privs': 1, 'death_signal': int(signal.SIGKILL), 'wait_status': 0, 'errno': 0,
                    'user_namespace': [4, 12]})
    positives = {'merged-public': runner.PUBLIC, 'existing-upper': runner.UPPER, 'host-public': runner.PUBLIC}
    if mapped:
        positives.update({'merged-read': runner.LOWER, 'merged-search': runner.LOWER, 'merged-write': runner.CHANGED,
                          'merged-after-write': runner.CHANGED, 'lower-view-read': runner.LOWER})
    for name in runner.ACCESS_NAMES:
        okay = name in positives
        records.append({'event': 'access', 'name': name, 'attempted': True, 'stage': 0 if okay else 1,
                        'errno': 0 if okay else 30 if name == 'lower-view-write' else 13,
                        'object': item('', 150, uid=1001, gid=1001, mode=0o600, data=positives[name]) if okay else None})
    records += [{'event': 'unmount', 'label': name, 'flags': 0, 'errno': 0} for name in ('overlay', 'lower-view')]
    upper_after = copy.deepcopy(upper)
    if mapped:
        upper_after.append(item('write', 150, uid=1001, gid=1001, mode=0o600, data=runner.CHANGED))
    for name, values in (('lower', lower), ('upper', upper_after), ('host', host)):
        records.append(backing(name, 'after', values))
    records.append({'event': 'supervisor', 'status': 'completed', 'stage': 'native-measurement', 'child_started': True,
                    'child_stage': 13, 'child_errno': 0, 'init_host_pid': 200, 'init_inner_pid': 1,
                    'mount_namespace': [4, 20], 'pid_namespace': [4, 21], 'user_namespace': [4, 12],
                    'namespace_boundaries_observed': True, 'init_alive_before_teardown': True,
                    'teardown_signal': int(signal.SIGKILL), 'init_terminal_observed': True, 'init_reaped': True,
                    'init_wait_status': int(signal.SIGKILL), 'init_killed_by_sigkill': True, 'no_children': True,
                    'outer_mounts_unchanged': True, 'cleanup_observed': True, 'removed_objects': 21, 'root': pin})
    event = {'status': 0, 'command': runner.invocation(root, recorded, lane), 'timeout_seconds': 90, 'log': lane + '-native.log'}
    return records, event, recorded, pin, outer, root, lane


def get(args, event, **fields):
    return next(row for row in args[0] if row['event'] == event and all(row.get(key) == value for key, value in fields.items()))


class ReceiptControls(unittest.TestCase):
    def test_synthetic_baseline_and_mapped_are_separate(self):
        baseline = runner.verify_lane(*receipt('baseline'))
        mapped = runner.verify_lane(*receipt())
        self.assertTrue(baseline['controls_passed'])
        self.assertFalse(baseline['features']['lower_root_read'])
        self.assertTrue(mapped['controls_passed'])
        self.assertTrue(all(mapped['features'].values()))

    def test_native_qualifications_always_false(self):
        self.assertGreaterEqual(len(runner.UNQUALIFIED), 7)
        self.assertTrue(all(value is False for value in runner.UNQUALIFIED.values()))

    def test_valid_measurement_can_report_mapped_access_denial(self):
        args = receipt()
        for name in ('merged-read', 'merged-search', 'merged-write', 'merged-after-write', 'lower-view-read'):
            get(args, 'access', name=name).update(errno=13, stage=1, object=None)
        get(args, 'backing-snapshot', phase='upper-after')['entries'] = copy.deepcopy(get(args, 'backing-snapshot', phase='upper-before')['entries'])
        result = runner.verify_lane(*args)
        self.assertTrue(result['measurement_completed'])
        self.assertTrue(result['controls_passed'])
        self.assertFalse(result['features']['copy_up_write'])
        self.assertFalse(result['features']['lower_root_read'])

    def test_host_access_or_source_mutation_is_failed_control(self):
        for name in ('host-restricted', 'merged-zero', 'merged-unmapped-owner', 'original-lower-read'):
            args = receipt()
            get(args, 'access', name=name).update(errno=0, stage=0, object=item('', 99))
            self.assertEqual(runner.verify_lane(*args)['status'], 'failed-controls')
        for phase in ('host-after', 'lower-after'):
            args = receipt()
            get(args, 'backing-snapshot', phase=phase)['entries'][0]['ctime_ns'] += 1
            self.assertEqual(runner.verify_lane(*args)['status'], 'failed-controls')

    def test_public_file_failures_are_not_valid_negative_controls(self):
        for name in ('host-public', 'merged-public', 'existing-upper'):
            args = receipt()
            get(args, 'access', name=name).update(errno=13, stage=1, object=None)
            self.assertFalse(runner.verify_lane(*args)['controls_passed'])

    def test_unavailable_idmap_retains_exact_error_and_null_features(self):
        args = receipt()
        attrs = get(args, 'lower-attributes')
        attrs['errno'] = 95
        failed = get(args, 'uapi', stage='mount_setattr-lower')
        failed['errno'] = 95
        tail = [row for row in args[0] if row['event'] == 'backing-snapshot' and row['phase'].endswith('-after')]
        supervisor = copy.deepcopy(args[0][-1])
        supervisor.update(status='blocked', child_stage=6, child_errno=95)
        # No actor ran and no upper copy-up occurred in this synthetic blocked lane.
        tail[1]['entries'] = copy.deepcopy(get(args, 'backing-snapshot', phase='upper-before')['entries'])
        args[0][:] = args[0][:args[0].index(failed) + 1] + tail + [supervisor]
        args[1]['status'] = 2
        result = runner.verify_lane(*args)
        self.assertEqual(result['status'], 'blocked')
        self.assertEqual(result['capability']['errno'], 95)
        self.assertTrue(all(value is None for value in result['features'].values()))
        supervisor['child_errno'] = 22
        with self.assertRaises(ValueError):
            runner.verify_lane(*args)

    def test_only_einval_allows_existing_overlay_retry(self):
        args = receipt()
        attempt = get(args, 'mount-attempt')
        options = attempt['attempts'][0]['options'][:-10]
        attempt['attempts'] = [{'options': options + ',index=off', 'errno': 22}, {'options': options, 'errno': 0}]
        runner.verify_lane(*args)
        for error in (1, 5, 95):
            attempt['attempts'][0]['errno'] = error
            with self.subTest(error=error), self.assertRaises(ValueError):
                runner.verify_lane(*args)

    def test_fd_binding_must_refer_to_readonly_clone(self):
        for field, value in (('source_object', [10, 99]), ('view_object', [10, 99]), ('view_mount_id', 50),
                             ('readonly_observed', False), ('view_fd', 99)):
            args = receipt()
            get(args, 'lower-binding')[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                runner.verify_lane(*args)
        args = receipt()
        get(args, 'mount-observation', label='lower-view')['mountinfo'] = get(args, 'mount-observation', label='lower-view')['mountinfo'].replace(' ro,', ' rw,')
        with self.assertRaises(ValueError):
            runner.verify_lane(*args)

    def test_actor_handshake_and_native_namespace_are_required(self):
        for field, value in (('drop_observed_before_open', False), ('uids', [0] * 4), ('gids', [0] * 4), ('groups', 1),
                             ('capabilities_zero', False), ('no_new_privs', 0), ('death_signal', 0), ('user_namespace', [4, 24]),
                             ('parent_host_pid', 999), ('wait_status', 1), ('errno', 5)):
            args = receipt()
            get(args, 'actor')[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                runner.verify_lane(*args)

    def test_map_is_one_exact_entry_and_helper_reaped(self):
        for field, value in (('uid_map', '0 1001 2\n'), ('gid_map', '0 1001 1\n2 2 1\n'), ('uid_map', '0 0 1\n'),
                             ('reaped', False), ('wait_status', 9), ('namespace', [4, 12])):
            args = receipt()
            get(args, 'mapping-namespace')[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                runner.verify_lane(*args)

    def test_fixed_original_metadata_is_precondition_not_inferred(self):
        for phase in ('lower-before', 'upper-before', 'host-before'):
            for field in ('uid', 'gid', 'mode'):
                args = receipt()
                get(args, 'backing-snapshot', phase=phase)['entries'][0][field] += 1
                with self.subTest(phase=phase, field=field), self.assertRaises(ValueError):
                    runner.verify_lane(*args)

    def test_failed_access_cannot_publish_data(self):
        args = receipt()
        get(args, 'access', name='host-restricted')['object'] = item('', 99)
        with self.assertRaises(ValueError):
            runner.verify_lane(*args)
        args = receipt()
        get(args, 'access', name='merged-read')['attempted'] = False
        with self.assertRaises(ValueError):
            runner.verify_lane(*args)

    def test_missing_duplicate_reordered_records_reject(self):
        args = receipt()
        args[0].pop(0)
        with self.assertRaises(ValueError):
            runner.verify_lane(*args)
        args = receipt()
        args[0].insert(1, copy.deepcopy(args[0][0]))
        with self.assertRaises(ValueError):
            runner.verify_lane(*args)
        args = receipt()
        args[0][0], args[0][1] = args[0][1], args[0][0]
        with self.assertRaises(ValueError):
            runner.verify_lane(*args)

    def test_cleanup_requires_forced_terminal_and_exact_root(self):
        for field, value in (('init_killed_by_sigkill', False), ('init_wait_status', 0), ('outer_mounts_unchanged', False),
                             ('no_children', False), ('root', [10, 2]), ('cleanup_observed', False)):
            args = receipt()
            args[0][-1][field] = value
            self.assertFalse(runner.cleanup_evidence(args[0], args[1], args[3], args[4]))
            with self.subTest(field=field), self.assertRaises(ValueError):
                runner.verify_lane(*args)

    def test_actual_mount_options_only_report_index_when_present(self):
        args = receipt()
        self.assertIsNone(runner.verify_lane(*args)['mounts']['overlay']['observed_index'])
        row = get(args, 'mount-observation', label='overlay')
        row['mountinfo'] = row['mountinfo'].rstrip('\n') + ',index=off\n'
        self.assertEqual(runner.verify_lane(*args)['mounts']['overlay']['observed_index'], 'off')

    def test_wrong_command_exit_or_timeout_reject(self):
        for key, value in (('status', False), ('status', 124), ('timeout_seconds', 120), ('command', ['/bin/true']), ('log', 'native.log')):
            args = receipt()
            args[1][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                runner.verify_lane(*args)

    def test_native_json_duplicate_or_truncated_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'native.log'
            for text in ('{"event":"one","event":"two"}\n', '{}', '[]\n'):
                path.write_text(text)
                with self.assertRaises(ValueError):
                    runner.native_records(path)

    def test_context_refuses_local_or_private_execution(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp) / 'work'
            with self.assertRaises(ValueError):
                runner.context({}, work)
            self.assertFalse(work.exists())


NATIVE_CONTROL = r'''
#define _GNU_SOURCE
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mount.h>
#include <sys/syscall.h>
#include <unistd.h>
#define main measured_native_main
#include "PROBE_SOURCE"
#undef main

static int checks, failures;
static void check(bool value, const char *label) {
    ++checks; if (!value) ++failures;
    printf("%s: %s\n", value ? "PASS" : "FAIL", label);
}
static int tree_failure, attr_failure, move_failure, cloned_fd = -1;
static int tree_calls, attr_calls, move_calls, lower_expected, namespace_expected;
static bool mapped_expected, uapi_arguments;
long __real_syscall(long number, ...);
long __wrap_syscall(long number, ...) {
    va_list args; va_start(args, number);
    long result = -1;
    if (number == SYS_open_tree) {
        int fd = va_arg(args, int); const char *name = va_arg(args, const char *); unsigned flags = va_arg(args, unsigned);
        ++tree_calls;
        uapi_arguments = uapi_arguments && fd == lower_expected && !*name && flags == (OPEN_TREE_CLONE | OPEN_TREE_CLOEXEC | AT_EMPTY_PATH);
        if (tree_failure) errno = tree_failure;
        else result = cloned_fd = fcntl(fd, F_DUPFD_CLOEXEC, 20);
    } else if (number == SYS_mount_setattr) {
        int fd = va_arg(args, int); const char *name = va_arg(args, const char *); unsigned flags = va_arg(args, unsigned);
        const struct mount_attr *attr = va_arg(args, const struct mount_attr *); size_t length = va_arg(args, size_t);
        ++attr_calls;
        uapi_arguments = uapi_arguments && fd == cloned_fd && !*name && flags == AT_EMPTY_PATH && length == sizeof(*attr) &&
            attr->attr_set == (MOUNT_ATTR_RDONLY | (mapped_expected ? MOUNT_ATTR_IDMAP : 0)) &&
            !attr->attr_clr && !attr->propagation && attr->userns_fd == (mapped_expected ? (uint64_t)namespace_expected : 0);
        if (attr_failure) errno = attr_failure; else result = 0;
    } else if (number == SYS_move_mount) {
        int fd = va_arg(args, int); const char *source = va_arg(args, const char *); int targetfd = va_arg(args, int);
        const char *target = va_arg(args, const char *); unsigned flags = va_arg(args, unsigned);
        ++move_calls;
        uapi_arguments = uapi_arguments && fd == cloned_fd && !*source && targetfd == AT_FDCWD &&
            !strcmp(target, "/fixed/lower-view") && flags == MOVE_MOUNT_F_EMPTY_PATH;
        if (move_failure) errno = move_failure; else result = 0;
    } else if (number == SYS_close_range) {
        unsigned first = va_arg(args, unsigned), last = va_arg(args, unsigned), flags = va_arg(args, unsigned);
        result = __real_syscall(number, first, last, flags);
    } else { errno = ENOSYS; }
    va_end(args); return result;
}
static int mount_calls, first_error, second_error;
static char mount_options[2][512];
int __wrap_mount(const char *source, const char *target, const char *type, unsigned long flags, const void *data) {
    if (mount_calls >= 2 || strcmp(source, "overlay") || strcmp(target, "/fixed/merged") || strcmp(type, "overlay") || flags) {
        errno = EINVAL; return -1;
    }
    snprintf(mount_options[mount_calls], sizeof(mount_options[0]), "%s", (const char *)data);
    int error = mount_calls++ ? second_error : first_error;
    if (error) { errno = error; return -1; }
    return 0;
}

int main(int argc, char **argv) {
    if (argc != 2 || getuid() == 0 || geteuid() == 0) return 2;
    setvbuf(stdout, NULL, _IONBF, 0);
    check(chdir(argv[1]) == 0, "ordinary private test directory");
    int root = open(".", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    check(root >= 0, "real directory descriptor");
    check(make_directory(root, "lower", 0700, getuid(), getgid()) && make_directory(root, "upper", 0700, getuid(), getgid()) &&
          make_directory(root, "work", 0700, getuid(), getgid()), "actual fixture creation without privilege");
    int lower = open("lower", O_PATH | O_DIRECTORY | O_CLOEXEC);
    lower_expected = lower;
    struct context ctx = {0}; strcpy(ctx.view, "/fixed/lower-view"); strcpy(ctx.merged, "/fixed/merged");
    for (int mapped = 0; mapped < 2; ++mapped) {
        ctx.mapped = mapped != 0; mapped_expected = ctx.mapped; namespace_expected = 42;
        tree_calls = attr_calls = move_calls = 0; uapi_arguments = true;
        check(attach_lower(&ctx, lower, 42) && uapi_arguments && tree_calls == 1 && attr_calls == 1 && move_calls == 1,
              mapped ? "actual mapped clone function uses exact fixed IDMAP and readonly attributes" : "actual baseline clone function has readonly only");
        check(fcntl(cloned_fd, F_GETFD) == -1 && errno == EBADF && fcntl(lower, F_GETFD) >= 0, "clone closes once and borrowed lower survives");
    }
    for (int stage = 0; stage < 3; ++stage) {
        tree_failure = stage == 0 ? ENOSYS : 0; attr_failure = stage == 1 ? EOPNOTSUPP : 0; move_failure = stage == 2 ? EPERM : 0;
        tree_calls = attr_calls = move_calls = 0; uapi_arguments = true; errno = 0;
        int wanted = stage == 0 ? ENOSYS : stage == 1 ? EOPNOTSUPP : EPERM;
        check(!attach_lower(&ctx, lower, 42) && errno == wanted && tree_calls == 1 &&
              attr_calls == (stage > 0) && move_calls == (stage > 1), "UAPI failure preserves exact errno and prevents later stage");
        if (stage) check(fcntl(cloned_fd, F_GETFD) == -1 && errno == EBADF, "failed detached clone is retired");
    }
    tree_failure = attr_failure = move_failure = 0;
    const int attempts[][3] = {{0, 0, 1}, {EINVAL, 0, 2}, {EPERM, 0, 1}, {EINVAL, EOPNOTSUPP, 2}};
    for (size_t i = 0; i < sizeof(attempts) / sizeof(attempts[0]); ++i) {
        first_error = attempts[i][0]; second_error = attempts[i][1]; mount_calls = 0;
        bool actual = mount_overlay(&ctx, lower);
        check(actual == (i < 2) && mount_calls == attempts[i][2], "actual overlay recipe preserves only EINVAL retry");
        char prefix[96]; snprintf(prefix, sizeof(prefix), "lowerdir=/proc/self/fd/%d,upperdir=/proc/self/fd/", lower);
        check(!strncmp(mount_options[0], prefix, strlen(prefix)) && strstr(mount_options[0], ",index=off") != NULL &&
              (mount_calls == 1 || strstr(mount_options[1], ",index=") == NULL), "actual overlay request uses borrowed lower FD and exact option distinction");
    }
    check(make_file(root, "payload", 0600, getuid(), getgid(), lower_bytes), "actual ordinary data fixture");
    struct access_result observed_access;
    access_object("payload", false, &observed_access);
    check(!observed_access.error && !observed_access.stage && observed_access.attempted && observed_access.object.length == sizeof(lower_bytes) - 1 &&
          !memcmp(observed_access.object.data, lower_bytes, sizeof(lower_bytes) - 1), "actual read helper records native bytes and metadata");
    ino_t original = observed_access.object.state.st_ino;
    access_object("payload", true, &observed_access);
    check(!observed_access.error && observed_access.object.state.st_ino == original && observed_access.object.length == sizeof(changed_bytes) - 1 &&
          !memcmp(observed_access.object.data, changed_bytes, sizeof(changed_bytes) - 1), "actual write helper performs fixed pwrite truncate fsync readback");
    check(chmod("payload", 0000) == 0, "ordinary mode-zero fixture");
    access_object("payload", false, &observed_access);
    check(observed_access.error == EACCES && observed_access.stage == 1 && !observed_access.object.length, "actual mode-zero denial does not report data");
    check(chmod("payload", 0600) == 0 && symlink("payload", "link") == 0, "ordinary final-link fixture");
    access_object("link", false, &observed_access);
    check(observed_access.error == ELOOP && observed_access.stage == 1, "actual final symlink is not followed");
    access_object("absent", false, &observed_access);
    check(observed_access.error == ENOENT && observed_access.stage == 1, "actual missing-file errno is retained");
    access_object("lower", false, &observed_access);
    check(observed_access.error == EINVAL && observed_access.stage == 2, "actual data reader rejects directories");
    struct stat before, after;
    check(stat("payload", &before) == 0 && stat("payload", &after) == 0 && unchanged(before, after), "actual immutable metadata comparison");
    after.st_ctim.tv_nsec ^= 1;
    check(!unchanged(before, after), "ctime mutation is not excluded with read-atime");
    const char *empty[] = {"Name:\tx\nGroups:\t\n", "Groups:\t \n", "Groups: \t  \nUid:\t1\n"};
    const char *invalid[] = {"Groups:\t0\n", "Groups:\t1 2\n", "Groups:\r\n", "Groups:\t", "Name:\tx\n", "Groups:\nGroups:\n", "xGroups:\n"};
    for (size_t i = 0; i < sizeof(empty)/sizeof(empty[0]); ++i) check(empty_groups(empty[i]), "actual proc parser admits whitespace-only empty groups");
    for (size_t i = 0; i < sizeof(invalid)/sizeof(invalid[0]); ++i) check(!empty_groups(invalid[i]), "actual proc parser rejects nonempty or malformed groups");
    struct actor_result observed = {0};
    check(process_status(0, &observed, false) && observed.host_pid > 1 && observed.parent_host_pid > 1,
          "actual proc status identifies ordinary process and parent");
    int pipes[2], controls[2];
    check(pipe2(pipes, O_CLOEXEC) == 0 && pipe2(controls, O_CLOEXEC) == 0, "real scrub-handshake descriptors");
    int data = open("payload", O_RDONLY | O_CLOEXEC);
    pid_t child = fork();
    if (!child) {
        int inherited = fcntl(data, F_DUPFD_CLOEXEC, 50);
        bool okay = inherited >= 0 && actor_descriptors(pipes[1], controls[0]);
        struct stat m, c;
        okay = okay && fcntl(inherited, F_GETFD) == -1 && errno == EBADF && fstat(3, &m) == 0 && fstat(4, &c) == 0 &&
            S_ISFIFO(m.st_mode) && S_ISFIFO(c.st_mode) && fcntl(0, F_GETFD) == -1 && fcntl(1, F_GETFD) == -1 && fcntl(2, F_GETFD) == -1;
        _exit(okay ? 0 : 1);
    }
    int status = 0;
    check(child > 0 && waitpid(child, &status, 0) == child && WIFEXITED(status) && WEXITSTATUS(status) == 0,
          "actual descriptor scrub leaves only protocol pipes and closes inherited data");
    close(pipes[0]); close(pipes[1]); close(controls[0]); close(controls[1]); close(data);
    check(unlink("link") == 0 && unlink("payload") == 0, "ordinary data cleanup");
    unsigned long mount_number = 0;
    check(mount_id(root, &mount_number), "actual held-FD mount identity");
    size_t count = 0;
    check(!clean_directory(root, mount_number + 1, 0, &count) && errno == EXDEV, "actual cleanup refuses another mount ID");
    check(symlink("/", "lower/escape") == 0, "ordinary cleanup symlink control");
    count = 0;
    check(!clean_directory(root, mount_number, 0, &count) && errno == ELOOP && access("lower/escape", F_OK) == 0,
          "actual cleanup refuses a symlink without following its target");
    check(unlink("lower/escape") == 0, "remove only our refused link");
    count = 0;
    check(clean_directory(root, mount_number, 0, &count) && empty_directory(root), "actual bounded FD-relative cleanup removes only owned fixture");
    close(lower); close(root);
    printf("NATIVE_CHECKS=%d FAILURES=%d\n", checks, failures);
    return failures ? 1 : 0;
}
'''


class NativeControls(unittest.TestCase):
    def test_actual_native_helpers_without_mount_or_privilege(self):
        if os.getuid() == 0 or os.geteuid() == 0:
            self.fail('BLOCKED: actual ordinary controls require an unprivileged caller')
        with tempfile.TemporaryDirectory(prefix='native-backing-controls-') as temp:
            temp = Path(temp)
            source = temp / 'control.c'
            source.write_text(NATIVE_CONTROL.replace('PROBE_SOURCE', str(HERE / 'probe.c')))
            binary = temp / 'control'
            # Linker-only wrappers are used in this single compile-and-link invocation.
            build = subprocess.run(['/usr/bin/cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-O2', str(source),
                                    '-Wl,--wrap=syscall', '-Wl,--wrap=mount', '-o', str(binary)],
                                   text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
            self.assertEqual(build.returncode, 0, build.stdout)
            fixture = temp / 'fixture'
            fixture.mkdir(mode=0o700)
            value = subprocess.run([str(binary), str(fixture)], text=True, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, timeout=10, stdin=subprocess.DEVNULL)
            print(value.stdout, end='')
            self.assertEqual(value.returncode, 0, value.stdout)
            self.assertIn('FAILURES=0', value.stdout)
            self.assertFalse(any(fixture.iterdir()))


if __name__ == '__main__':
    unittest.main(verbosity=2)
