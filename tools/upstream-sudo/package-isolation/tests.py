#!/usr/bin/env python3
"""Ordinary host controls only; these never qualify namespace/package execution."""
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
SPEC = importlib.util.spec_from_file_location('package_isolation_run', HERE / 'run.py')
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)
inventory = runner.inventory_module


def observation():
    """Synthetic parser control, never a native execution receipt."""
    private = {'root': [11, 101], 'usr': [11, 102], 'etc': [11, 103], 'database': [11, 104]}
    outer = {'usr': [12, 102], 'etc': [12, 103], 'database': [12, 104],
             'mount_namespace': [4, 201], 'pid_namespace': [4, 202], 'user_namespace': [4, 203]}
    native = {'format': 1, 'kind': 'native-package-isolation-control', 'status': 'passed',
              'child_started': True, 'cleanup_observed': True, 'outer_mount_namespace_unchanged': True,
              'detached_worker_observed': True, 'lifetimes_live_before_teardown': True,
              'child_stage': 12, 'child_errno': 0, 'inner_pid': 1, 'private_proc_count': 2,
              'inherited_pipe_descriptors': 5, 'query_status': 0, 'query_output_bytes': 0,
              'teardown_signal': int(signal.SIGKILL), 'init_host_pid': 1234, 'worker_host_pid': 1235,
              'worker_inner_pid': 3, 'mount_namespace': [4, 204], 'pid_namespace': [4, 205],
              'user_namespace': [4, 203], **private}
    return native, {'status': 0}, private, outer


class EvidenceControls(unittest.TestCase):
    def test_complete_parser_fixture(self):
        runner.verify_native(*observation())

    def test_missing_or_terminal_lifetime_is_rejected(self):
        for value in (None, False, 0, 'true'):
            with self.subTest(value=value):
                native, event, private, outer = observation()
                native['lifetimes_live_before_teardown'] = value
                with self.assertRaises(ValueError):
                    runner.verify_native(native, event, private, outer)

    def test_missing_cleanup_or_detachment_is_rejected(self):
        for field in ('cleanup_observed', 'outer_mount_namespace_unchanged', 'detached_worker_observed'):
            with self.subTest(field=field):
                native, event, private, outer = observation()
                del native[field]
                with self.assertRaises(ValueError):
                    runner.verify_native(native, event, private, outer)

    def test_failed_command_cannot_publish_a_pass(self):
        for status in (1, 2, 124, -9, False, '0'):
            with self.subTest(status=status):
                native, event, private, outer = observation()
                event['status'] = status
                with self.assertRaises(ValueError):
                    runner.verify_native(native, event, private, outer)

    def test_exact_query_and_namespace_observations_are_required(self):
        for field in ('child_stage', 'child_errno', 'inner_pid', 'private_proc_count',
                      'inherited_pipe_descriptors', 'query_status', 'query_output_bytes', 'teardown_signal'):
            with self.subTest(field=field):
                native, event, private, outer = observation()
                native[field] += 1
                with self.assertRaises(ValueError):
                    runner.verify_native(native, event, private, outer)

    def test_same_outer_namespace_or_directory_is_rejected(self):
        for field in ('usr', 'etc', 'database', 'mount_namespace', 'pid_namespace'):
            with self.subTest(field=field):
                native, event, private, outer = observation()
                native[field] = outer[field]
                if field in private:
                    private[field] = outer[field]
                with self.assertRaises(ValueError):
                    runner.verify_native(native, event, private, outer)

    def test_another_root_or_user_namespace_is_rejected(self):
        for field in ('root', 'user_namespace'):
            with self.subTest(field=field):
                native, event, private, outer = observation()
                native[field] = [98, 99]
                with self.assertRaises(ValueError):
                    runner.verify_native(native, event, private, outer)

    def test_process_ids_and_identity_numbers_are_strict(self):
        for field, value in (('worker_host_pid', 1234), ('worker_inner_pid', True),
                             ('root', [11, True]), ('format', True)):
            with self.subTest(field=field):
                native, event, private, outer = observation()
                native[field] = value
                with self.assertRaises(ValueError):
                    runner.verify_native(native, event, private, outer)

    def test_cleanup_requires_matching_exit_and_explicit_observation(self):
        blocked = {'format': 1, 'kind': 'native-package-isolation-control', 'status': 'blocked',
                   'child_started': False, 'cleanup_observed': True, 'stage': 'namespaces'}
        self.assertTrue(runner.cleanup_evidence(blocked, {'status': 2}))
        self.assertFalse(runner.cleanup_evidence(blocked, {'status': 0}))
        blocked['child_started'] = True
        self.assertFalse(runner.cleanup_evidence(blocked, {'status': 2}))
        blocked['cleanup_observed'] = False
        self.assertFalse(runner.cleanup_evidence(blocked, {'status': 2}))


class PreparationControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='darling-isolation-control-')
        self.base = Path(self.temporary.name).resolve()
        self.addCleanup(self.temporary.cleanup)

    def test_unapproved_context_does_not_create_work(self):
        work = self.base / 'uncreated'
        with self.assertRaises(ValueError):
            runner.context({}, work)
        self.assertFalse(work.exists())

    def test_actual_context_requires_fresh_direct_canonical_child(self):
        environment = {'GITHUB_ACTIONS': 'true', 'RUNNER_ENVIRONMENT': 'github-hosted',
                       'GITHUB_REPOSITORY': 'burdettadam/darling', 'GITHUB_SHA': 'a' * 40,
                       'GITHUB_RUN_ID': '1', 'GITHUB_RUN_ATTEMPT': '1',
                       'GITHUB_WORKSPACE': str(self.base), 'RUNNER_TEMP': str(self.base)}
        alias = self.base / 'alias'
        alias.symlink_to(self.base, target_is_directory=True)
        existing = self.base / 'existing'
        existing.mkdir()
        with mock.patch.object(runner.os, 'getuid', return_value=1000), \
                mock.patch.object(runner.os, 'getgid', return_value=1000), \
                mock.patch.object(runner.platform, 'machine', return_value='x86_64'), \
                mock.patch.object(runner.Path, 'read_text', return_value='ID=ubuntu\nVERSION_ID="26.04"\n'), \
                mock.patch.object(runner, 'source_identity', return_value={}):
            self.assertEqual(runner.context(environment, self.base / 'fresh')['native_uid'], 1000)
            for invalid in (existing, self.base, self.base / 'nested' / 'work', alias / 'work'):
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    runner.context(environment, invalid)

    def test_production_package_root_guard_rejects_outer_usr(self):
        selected = {'work': str(self.base), 'verified_checkout': str(HERE.parents[2]),
                    'source': str(HERE.parents[2])}
        with self.assertRaises(ValueError):
            runner.producer.package_root(Path('/usr'), selected)
        root = self.base / 'root'
        root.mkdir(mode=0o700)
        self.assertEqual(runner.producer.package_root(root, selected), root)

    def test_loader_resolution_requires_complete_unique_absolute_paths(self):
        text = ('linux-vdso.so.1 (0x1234)\nlibc.so.6 => /lib/x86_64-linux-gnu/libc.so.6 (0x2345)\n'
                '/lib64/ld-linux-x86-64.so.2 (0x3456)\n')
        self.assertEqual(len(runner.library_paths(text)), 2)
        for invalid in ('', 'libc.so.6 => not found\n', '/lib/a.so (0x1)\n/lib/a.so (0x2)\n',
                        'libc.so.6 => ../libc.so.6 (0x1234)\n'):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                runner.library_paths(invalid)

    def test_native_tool_rejects_non_system_inputs(self):
        outside = self.base / 'query'
        outside.write_bytes(b'fixture')
        for path in (Path('relative'), Path('/dev/null'), outside):
            with self.subTest(path=path), self.assertRaises(ValueError):
                runner.native_tool(path)

    def test_tracked_source_change_is_rejected(self):
        checkout = self.base / 'checkout'
        recipe = checkout / 'tools/upstream-sudo'
        here = recipe / 'package-isolation'
        here.mkdir(parents=True)
        tracked = b'original source\n'
        (here / 'run.py').write_bytes(tracked)
        source_sha = 'a' * 40
        with mock.patch.object(runner, 'HERE', here), mock.patch.object(runner, 'RECIPE', recipe), \
                mock.patch.object(runner, 'SOURCE_FILES', ('package-isolation/run.py',)), \
                mock.patch.object(runner.subprocess, 'check_output', side_effect=[source_sha + '\n', tracked]):
            receipt = runner.source_identity(checkout, source_sha)
        self.assertEqual(receipt['commit'], source_sha)
        (here / 'run.py').write_bytes(b'changed source\n')
        with mock.patch.object(runner, 'HERE', here), mock.patch.object(runner, 'RECIPE', recipe), \
                mock.patch.object(runner, 'SOURCE_FILES', ('package-isolation/run.py',)), \
                mock.patch.object(runner.subprocess, 'check_output', side_effect=[source_sha + '\n', tracked]), \
                self.assertRaises(ValueError):
            runner.source_identity(checkout, source_sha)

    def test_inventory_hashes_files_without_following_links(self):
        root = self.base / 'database'
        root.mkdir()
        (root / 'status').write_bytes(b'synthetic control data\n')
        (root / 'link').symlink_to('/does-not-exist')
        value = inventory.inventory(root)
        self.assertEqual(value['object_count'], 3)
        self.assertEqual(value['entries']['link']['target'], '/does-not-exist')
        self.assertNotIn('synthetic control data', json.dumps(value))
        self.assertEqual(value['entries_sha256'], inventory.digest_record(value['entries']))
        (root / 'status').write_bytes(b'changed control data\n')
        self.assertNotEqual(value['entries_sha256'], inventory.inventory(root)['entries_sha256'])

    def test_inventory_bounds_fail_closed(self):
        root = self.base / 'database'
        root.mkdir()
        (root / 'status').write_bytes(b'12345')
        for setting, bound in (('MAX_OBJECTS', 1), ('MAX_FILE_BYTES', 4), ('MAX_TOTAL_BYTES', 4), ('MAX_DEPTH', 0)):
            with self.subTest(setting=setting), mock.patch.object(inventory, setting, bound), self.assertRaises(ValueError):
                inventory.inventory(root)

    def test_inventory_detects_change_between_stat_and_open(self):
        root = self.base / 'database'
        root.mkdir()
        target = root / 'status'
        target.write_bytes(b'original')
        original_open = os.open
        changed = False

        def change_before_open(path, *args, **kwargs):
            nonlocal changed
            if path == 'status' and not changed:
                changed = True
                target.write_bytes(b'changed content')
            return original_open(path, *args, **kwargs)

        with mock.patch.object(inventory.os, 'open', side_effect=change_before_open), self.assertRaises(ValueError):
            inventory.inventory(root)
        self.assertTrue(changed)

    def simulate_failed_run(self, *, preparation_failure=False, native_timeout=False,
                            changed_outer=False, aliased_root=False):
        """Exercise failure handling with no sudo, namespace or package command."""
        work = self.base / 'work'
        source = {'commit': 'a' * 40, 'files': {}}
        recorded = {'checkout': str(self.base), 'source_sha': 'a' * 40,
                    'native_uid': os.getuid(), 'source_identity': source}
        snapshot = {'source_runtime': {'present': True, 'sha256': 'original'}, 'database_entries_sha256': 'original'}
        after = copy.deepcopy(snapshot)
        if changed_outer:
            after['source_runtime']['sha256'] = 'changed'

        def prepare(root, *unused):
            if aliased_root:
                root.rename(root.parent / 'retained-original-root')
                root.symlink_to(root.parent / 'missing-target')
                raise ValueError('intentional root alias control')
            if preparation_failure:
                (root / 'partial').write_bytes(b'partial preparation')
                raise ValueError('intentional preparation failure control')
            for name in ('usr', 'etc', 'var/lib/dpkg', 'proc', '.old-root'):
                (root / name).mkdir(parents=True, exist_ok=True)
            (root / 'var/lib/dpkg/status').write_bytes(b'')
            return {'root': runner.identity(root), 'files': []}

        def command(argv, output, *, timeout):
            status = 0
            if output.name == 'loader.log':
                output.write_text('/lib64/ld-linux-x86-64.so.2 (0x1234)\n')
            elif output.name == 'build.log':
                output.write_text('')
                Path(argv[-1]).write_bytes(b'nonexecutable simulation fixture')
            elif output.name == 'native.log':
                if native_timeout:
                    output.write_text('')
                    raise subprocess.TimeoutExpired(argv, timeout)
                output.write_text(json.dumps({'format': 1, 'kind': 'native-package-isolation-control',
                                             'status': 'blocked', 'stage': 'namespaces',
                                             'child_started': False, 'cleanup_observed': True}))
                status = 2
            else:
                self.fail('Unexpected command in failure control')
            return {'command': argv, 'status': status, 'timeout_seconds': timeout,
                    'log': output.name, 'log_sha256': runner.digest(output)}

        with mock.patch.object(runner, 'outer_snapshot', side_effect=[snapshot, after]), \
                mock.patch.object(runner, 'source_identity', return_value=source), \
                mock.patch.object(runner, 'stage_root', side_effect=prepare), \
                mock.patch.object(runner, 'command', side_effect=command), contextlib.redirect_stdout(io.StringIO()):
            code = runner.run(work, recorded, {})
        report = json.loads((work / 'report.json').read_text())
        self.assertFalse(report['separation_observed'])
        for key in ('general_security_sandbox_qualified', 'guest_execution', 'package_installation',
                    'package_manager_qualified', 'runtime_qualified', 'rollback_qualified',
                    'original_runtime_restoration_qualified'):
            self.assertIs(report[key], False)
        self.assertFalse((work / 'package-lifecycle.status').exists())
        return code, report, work

    def test_partial_preparation_is_removed_without_success(self):
        code, report, work = self.simulate_failed_run(preparation_failure=True)
        self.assertEqual(code, 1)
        self.assertTrue(report['private_root_removed'])
        self.assertFalse((work / 'root').exists())

    def test_unavailable_namespace_stays_blocked_after_cleanup(self):
        code, report, work = self.simulate_failed_run()
        self.assertEqual(code, 2)
        self.assertEqual(report['status'], 'blocked')
        self.assertTrue(report['private_root_removed'])
        self.assertFalse((work / 'root').exists())

    def test_broken_root_alias_cannot_be_reported_as_removed(self):
        code, report, work = self.simulate_failed_run(aliased_root=True)
        self.assertEqual(code, 1)
        self.assertFalse(report['private_root_removed'])
        self.assertTrue((work / 'root').is_symlink())
        self.assertTrue((work / 'retained-original-root').is_dir())

    def test_missing_teardown_evidence_prevents_removal_and_success(self):
        code, report, work = self.simulate_failed_run(native_timeout=True)
        self.assertEqual(code, 1)
        self.assertFalse(report['private_root_removed'])
        self.assertTrue((work / 'root').exists())

    def test_original_runtime_change_preserves_failure(self):
        code, report, work = self.simulate_failed_run(changed_outer=True)
        self.assertEqual(code, 1)
        self.assertFalse(report['outer_inputs_unchanged'])
        self.assertFalse(report['private_root_removed'])
        self.assertTrue((work / 'root').exists())


# Compile the production static helpers into an ordinary-user control. No
# namespace/mount function is called by this separate main function.
NATIVE_CONTROL = r'''
#define main production_probe_main
#include "probe.c"
#undef main

static int child_lifetime(bool force)
{
    int ready[2], release[2];
    if (pipe2(ready, O_CLOEXEC) || pipe2(release, O_CLOEXEC)) return 1;
    pid_t parent = getpid(), child = fork();
    if (child == 0) {
        close(ready[0]); close(release[1]);
        if (prctl(PR_SET_PDEATHSIG, SIGKILL) || getppid() != parent) _exit(3);
        char okay = 'R';
        if (!transfer(ready[1], &okay, 1, true, 1000)) _exit(4);
        close(ready[1]);
        if (!transfer(release[0], &okay, 1, false, 3000)) _exit(5);
        _exit(0);
    }
    close(ready[1]); close(release[0]);
    if (child < 0) return 2;
    char okay = 0;
    int lifetime = pidfd_open_native(child), status = 0;
    bool passed = transfer(ready[0], &okay, 1, false, 2000) && okay == 'R' &&
                  lifetime >= 0 && still_running(lifetime);
    if (passed) {
        if (force) passed = pidfd_kill(lifetime) == 0;
        else passed = transfer(release[1], &okay, 1, true, 1000);
    }
    if (passed) passed = wait_dead(lifetime, 3000) && !still_running(lifetime);
    if (!passed) (void)kill(child, SIGKILL); /* only our unreaped direct child */
    if (waitpid(child, &status, 0) != child) passed = false;
    else if (force) passed = passed && WIFSIGNALED(status) && WTERMSIG(status) == SIGKILL;
    else passed = passed && WIFEXITED(status) && WEXITSTATUS(status) == 0;
    if (passed) {
        struct pollfd reaped = { .fd = lifetime, .events = POLLIN };
        int count = poll(&reaped, 1, 0);
        passed = count > 0 && (reaped.revents & POLLHUP) &&
                 wait_dead(lifetime, 1000) && !still_running(lifetime);
        if (!passed)
            fprintf(stderr, "reaped pidfd: force=%d poll=%d revents=%#x required POLLHUP=%#x\n",
                    force, count, (unsigned)reaped.revents, (unsigned)POLLHUP);
    }
    close(ready[0]); close(release[1]);
    if (lifetime >= 0) close(lifetime);
    return passed ? 0 : 3;
}

int main(int argc, char **argv)
{
    if (argc != 2 || still_running(-1)) return 10;
    if (child_lifetime(false)) return 11; /* dead-but-unreaped pidfd must fail live check */
    if (child_lifetime(true)) return 12;
    struct identity expected;
    if (!identify(argv[1], &expected)) return 13;
    mode_t original = umask(077);
    bool created = create_canary(argv[1], expected, "ordinary-control-marker");
    umask(original);
    if (!created) return 14;
    char path[PATH_MAX];
    if (snprintf(path, sizeof(path), "%s/ordinary-control-marker", argv[1]) >= (int)sizeof(path)) return 15;
    struct stat state;
    if (stat(path, &state) || (state.st_mode & 07777) != 0644 || state.st_uid != getuid()) return 16;
    expected.inode++;
    if (create_canary(argv[1], expected, "wrong-object-marker")) return 17;
    puts("PASS ordinary pidfd transitions, zombie/reaped rejection, explicit marker mode and pinned directory");
    return 0;
}
'''


# Exercise the production init's path selection up to the bind boundary. Only
# mount() is replaced: it performs no mutation and always stops before pivot.
# Real ordinary directories, retained descriptors, renames, cwd and metadata
# checks provide the path/stale-object controls; this is not namespace evidence.
ROOT_ENTRY_CONTROL = r'''
#define main production_probe_main
#define mount control_mount
#include "probe.c"
#undef mount
#undef main

static char selected_root[PATH_MAX];

int control_mount(const char *source, const char *target, const char *type,
                  unsigned long flags, const void *data)
{
    if (!source && !strcmp(target, "/") && !type && flags == (MS_REC | MS_PRIVATE) && !data)
        return 0; /* ordinary control: no propagation operation */
    char current[PATH_MAX];
    if (source && !strcmp(source, ".") && !strcmp(target, ".") && !type &&
            flags == (MS_BIND | MS_REC) && !data && getcwd(current, sizeof(current)) &&
            !strcmp(current, selected_root)) {
        errno = EIO; /* reached the intended root; stop before any mount/pivot */
        return -1;
    }
    errno = EINVAL;
    return -1;
}

static bool check_root_entry(const char *base, const char *name, int variant, int expected)
{
    struct context context = { .root_fd = -1 };
    char retained[PATH_MAX];
    if (snprintf(context.root_path, sizeof(context.root_path), "%s/%s", base, name) >= (int)sizeof(context.root_path) ||
            snprintf(retained, sizeof(retained), "%s/%s-retained", base, name) >= (int)sizeof(retained) ||
            mkdir(context.root_path, 0700)) return false;
    context.root_fd = open(context.root_path, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    if (context.root_fd < 0 || !identify_fd(context.root_fd, &context.root)) return false;
    memcpy(selected_root, context.root_path, strlen(context.root_path) + 1);
    /* The retained descriptor still names the original directory. The
     * canonical name now names another inode, or is absent entirely. */
    if (variant && rename(context.root_path, retained)) return false;
    if (variant == 1 && mkdir(context.root_path, 0700)) return false;
    int message[2], control[2];
    if (pipe2(message, O_CLOEXEC) || pipe2(control, O_CLOEXEC)) return false;
    context.message_fd = message[1]; context.control_fd = control[0];
    context.parent_message_fd = message[0]; context.parent_control_fd = control[1];
    pid_t child = fork();
    if (child == 0) _exit(namespace_init(&context));
    close(message[1]); close(control[0]); close(context.root_fd);
    if (child < 0) { close(message[0]); close(control[1]); return false; }
    struct observed ready = { 0 }, result = { 0 };
    bool passed = transfer(message[0], &ready, sizeof(ready), false, 2000) &&
                  ready.magic == MAGIC && ready.stage == READY;
    char acknowledgement = 'G';
    if (passed) passed = transfer(control[1], &acknowledgement, 1, true, 1000) &&
                         transfer(message[0], &result, sizeof(result), false, 2000) &&
                         result.magic == MAGIC && result.stage == ROOT_MOUNT && result.error == expected;
    if (!passed) (void)kill(child, SIGKILL); /* only our own unreaped direct child */
    int status = 0;
    if (waitpid(child, &status, 0) != child || !WIFEXITED(status) || WEXITSTATUS(status) != 1) passed = false;
    close(message[0]); close(control[1]);
    printf("%s ordinary root-entry %s stage=%d errno=%d expected=%d\n",
           passed ? "PASS" : "FAIL", name, result.stage, result.error, expected);
    return passed;
}

int main(int argc, char **argv)
{
    if (argc != 2 || geteuid() == 0) return 2;
    bool unchanged = check_root_entry(argv[1], "unchanged", 0, EIO);
    bool replaced = check_root_entry(argv[1], "replaced", 1, ESTALE);
    bool missing = check_root_entry(argv[1], "missing", 2, ENOENT);
    return unchanged && replaced && missing ? 0 : 1;
}
'''


class NativeControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='darling-isolation-native-control-')
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.base = Path(cls.temporary.name)
        cls.probe = cls.base / 'probe'
        cls.helper = cls.base / 'helper'
        cls.root_entry = cls.base / 'root-entry'
        source = cls.base / 'helper.c'
        source.write_text(NATIVE_CONTROL)
        root_entry_source = cls.base / 'root-entry.c'
        root_entry_source.write_text(ROOT_ENTRY_CONTROL)
        for input_path, output_path in ((HERE / 'probe.c', cls.probe), (source, cls.helper),
                                        (root_entry_source, cls.root_entry)):
            subprocess.run(['/usr/bin/cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-O2',
                            '-I', str(HERE), str(input_path), '-o', str(output_path)],
                           check=True, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, timeout=30)

    def test_actual_unprivileged_probe_is_blocked_before_child_creation(self):
        self.assertNotEqual(os.geteuid(), 0, 'Run these host controls as the ordinary native user')
        nonexistent = self.base / 'must-not-exist'
        result = subprocess.run([str(self.probe), str(nonexistent), str(os.getuid()), 'a' * 64],
                                stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 2)
        value = json.loads(result.stdout)
        self.assertEqual(value['stage'], 'privilege')
        self.assertIs(value['child_started'], False)
        self.assertFalse(nonexistent.exists())

    def test_actual_pidfd_transitions_and_readable_canary(self):
        result = subprocess.run([str(self.helper), str(self.base)], stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=12)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('PASS ordinary pidfd transitions', result.stdout)
        self.assertEqual((self.base / 'ordinary-control-marker').read_text(), 'ordinary-control-marker')
        self.assertFalse((self.base / 'wrong-object-marker').exists())

    def test_production_root_entry_uses_current_path_and_rejects_stale_object(self):
        result = subprocess.run([str(self.root_entry), str(self.base)], stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.count('PASS ordinary root-entry'), 3)

    def test_actual_controller_without_runner_context_stays_unqualified(self):
        nonexistent = self.base / 'controller-must-not-exist'
        result = subprocess.run([sys.executable, '-I', '-B', str(HERE / 'run.py'), '--work', str(nonexistent)],
                                env={'PATH': '/usr/bin:/bin'}, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        value = json.loads(result.stdout)
        self.assertEqual(value['status'], 'blocked')
        self.assertIs(value['separation_observed'], False)
        for key in runner.UNQUALIFIED:
            self.assertIs(value[key], False)
        self.assertFalse(nonexistent.exists())


if __name__ == '__main__':
    unittest.main()
