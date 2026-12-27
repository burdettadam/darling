#!/usr/bin/env python3
"""Offline controls for actual-Server evidence; modeled records execute nothing.

The synthetic acceptance model only tests the verifier's shape and joins. It
cannot qualify Server startup, native mounting, launchd, or a Darwin guest.
"""
import copy
from contextlib import contextmanager, nullcontext
import errno
import importlib.util
from pathlib import Path
import shutil
import signal
import socket
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


api = load('composefs_server_contract', HERE / 'server.py')
selector_controls = load('composefs_server_selector_model', HERE / 'test-startup-contract.py')


def build_model():
    receipt = {'format': 1, 'kind': 'actual-native-server-build',
        'root_commit': '1' * 40, 'server_commit': '2' * 40, 'bootstrap_commit': '3' * 40,
        'source_digest': '4' * 64, 'build_inventory': {'bytes': 4096, 'sha256': '5' * 64},
        'runtime_manifest': {'bytes': 512, 'sha256': '6' * 64},
        'binaries': {name: {'built': {'bytes': 2 * 1024**2, 'sha256': '7' * 64},
                            'packaged': {'bytes': 1024**2, 'sha256': '8' * 64}}
                     for name in ('darlingserver', 'server-startup-test')},
        'source_files': 100, 'compiled_project_inputs': 80, 'generated_inputs': 10,
        'system_inputs': 20, 'production_sources': 40, 'elapsed_seconds': 1.0,
        'stubs': False, 'runtime_executed': False, 'darwin_guest_qualified': False,
        'launchd_qualified': False}
    return {'receipt': receipt, 'receipt_file': api.reference(api.encoded(receipt)),
            'fixture_binary': copy.deepcopy(receipt['binaries']['server-startup-test']['packaged'])}


def binding_model(build):
    receipt = build['receipt']
    binding = {key: receipt[key] for key in ('root_commit', 'server_commit', 'bootstrap_commit',
        'source_digest', 'build_inventory', 'runtime_manifest')}
    binding.update(format=1, build_receipt=build['receipt_file'],
                   binaries={name: row['packaged'] for name, row in receipt['binaries'].items()})
    return copy.deepcopy(binding)


def model(*, counted_read=False):
    """A deliberately invented record, never a replacement for a VM receipt."""
    selected = 'a' * 64
    root = '/root/darling-image-control-server-normal'
    installed = root + '/installed'
    lower = {'path': root + '/legacy-lower', 'identity': [10, 21],
             'uid': 0, 'gid': 0, 'mode': 0o700, 'entries': []}
    initial = {'phase': 'instance', 'host_pid': 40, 'launchd_pid': 41, 'native_client_pid': 41,
               'protocol_fds': [4], 'child_control_fd': 5, 'startup_directory_fds': [5, 6]}
    ready = {key: True for key in ('ready', 'native_transition', 'startup_owner',
        'typed_handoff_completed', 'startup_owner_consumed', 'startup_coordinator_joined',
        'installed_selector_joined', 'selector_invoked', 'strict_helper_policy_enforced',
        'launchd_waiting', 'single_native_thread_before_owner', 'prefix_writable_overlay',
        'namespace_reservation_held')}
    ready.update(phase='server-ready', source_mode='composefs', dumpable=0, retained_descriptors=1,
        prefix_native_uid=1001, prefix_native_gid=1001, prefix_native_mode=0o700,
        host_pid=40, launchd_pid=41, native_client_pid=41, root_fd=3, root_fds=[3], protocol_fds=[4],
        startup_directory_fds=[5, 6], child_guard_fds=[7], startup_process_fds=[8],
        namespace_reservation_fds=[13], server_fds=[9, 10, 11, 12])
    credentials = {'uids': [1001] * 4, 'gids': [1001] * 4, 'groups': [1001],
        'no_new_privileges': 1, 'capabilities': {'effective': 0, 'permitted': 0, 'inheritable': 0,
                                               'ambient': 0, 'bounding': 0}}
    owner = {key: True for key in ('namespace_unchanged', 'initial_process_lifetime_retained',
        'legacy_directories_separate_from_private_image', 'client_has_no_backing_descriptor',
        'legacy_prefix_has_no_private_payload', 'namespace_reservation_exclusive')}
    owner.update(independent_credentials=copy.deepcopy(credentials), client_credentials=copy.deepcopy(credentials),
        prefix={'uid': 1001, 'gid': 1001, 'mode': 0o700, 'socket_mode': 0o600},
        pidfd_processes={'7': 41, '8': 41}, legacy_lower_identity=list(lower['identity']),
        descriptors={'descriptors': list(range(14)), 'targets': {'5': lower['path'], '9': 'socket:[100]',
            '10': 'anon_inode:[eventfd]', '11': 'anon_inode:[eventpoll]', '12': 'anon_inode:[timerfd]',
            '13': 'mnt:[4026531840]'}},
        same_uid_sibling={'observations': {'denials': {name: errno.EACCES for name in
            ('direct_tree', 'direct_payload', 'broker_root_fd', 'broker_proc_root')}}})
    value = {'kind': 'darling-composefs-actual-native-server', 'name': 'server-normal', 'status': 'completed',
        'server_startup_joined': True, **api.QUALIFICATIONS,
        **{key: True for key in ('all_children_reaped', 'namespace_retired', 'root_fixture_removed',
            'prefix_fixture_removed', 'outside_mountpoint_empty', 'outer_mounts_unchanged',
            'executables_unchanged', 'supervisor_teardown_observed', 'legacy_lower_unchanged')},
        'build': build_model(), 'initial': initial, 'ready': ready, 'owner': owner,
        'legacy_lower': lower,
        'observations': {**{key: True for key in api.OBSERVATIONS},
                         **{key: False for key in api.FINAL_FALSE}, 'checks': 40, 'client_status': 0,
                         'readonly_transport': {**api.READONLY_PROTOCOL, 'typed_owned_pipe_classification': True,
                             **{key: True for key in api.READONLY_OBSERVATIONS},
                             **{key: False for key in api.READONLY_UNQUALIFIED},
                             'regular_stat': {
                                 'selection_format': 2, 'source': 'backing-observation',
                                 'present': 31, 'device': 301, 'inode': 2, 'links': 1,
                                 'size': 42,
                                 'blocks512': 1, 'block_size': 4096, 'uid': 999, 'gid': 888,
                                 'permissions': 0, 'flags': 0, 'generation': 57,
                                 'access': {'seconds': 1, 'nanoseconds': 2},
                                 'modification': {'seconds': 3, 'nanoseconds': 4},
                                 'change': {'seconds': 5, 'nanoseconds': 6},
                                 'birth': {'seconds': 0, 'nanoseconds': 0}}}},
        'fixture': {'path': root}, 'selector': selector_controls.model_selector('server-normal'),
        'independently_selected_digest': selected, 'installed_helper_sha256': 'f' * 64,
        'build_images': {'images': {'a': {'digest': selected}, 'b': {'digest': 'b' * 64}}},
        'command': ['/modeled-loader', '--library-path', '/modeled-runtime', '/modeled-fixture', '--installed',
            installed + '/generation', 'a' * 32, 'b' * 64, installed + '/image', selected,
            installed + '/mount', '1001', '1001', installed, lower['path'], '/modeled-prefix'],
        'terminal': {'returncode': -signal.SIGKILL, 'parent_reaped': True, 'terminal_stdout_empty': True,
                     'stdout_records': 3, 'launchd': {'pid': 41, 'reaped': True,
                         'adopted_by_observer': False, 'returncode': None}},
        'prefix_cleanup': {'exact_root_retired': True}}
    for name, retained in (('live_gc', True), ('retired_gc', False)):
        lock = {'digest': selected, 'locked': retained}
        value[name] = {'selected_unique_retained': retained, 'selected_image_retained': retained,
            'remaining_generation_preserved': True, 'observer_outside_instance': True,
            'image_lock': lock, 'lock_observations': [copy.deepcopy(lock)]}
    if counted_read:
        value['command'].extend(['--memory-owner-fd', '14', '--counted-read-fixture'])
        initial['memory_owner_channel_fds'] = ready['memory_owner_channel_fds'] = [14]
        owner['descriptors']['descriptors'].append(14)
        owner['descriptors']['targets']['14'] = 'socket:[104]'
        value['memory_owner_handoff'] = {'format': 1, 'scope': 'fixture-anonymous',
            'supervisor_pid': 1, 'actor_pid': 40, 'child_pid': 41, 'channel_fd': 14, 'channel_inode': 104,
            'request': {'format': 1, 'child_pid': 41, 'process_identity': 7, 'image_sequence': 0},
            'request_credentials': {'pid': 40, 'uid': 1001, 'gid': 1001},
            'outer_actor_pid': 540, 'outer_child_pid': 541, 'child_native_ids': [1001] * 4,
            'memory_identity': [11, 105], 'memory_access': 'write-only',
            **{key: True for key in ('original_child_pidfd_bound', 'held_image_unchanged',
                'private_proc_readonly', 'one_response_sent', 'supervisor_memory_retired',
                'supervisor_channel_retired', 'actor_channel_retired', 'actor_memory_retired')}}
        value['observations']['counted_read_delivery'] = {
            'format': 1, 'scope': 'fixture-anonymous',
            **{key: True for key in api.COUNTED_READ_OBSERVATIONS},
            **{key: False for key in api.COUNTED_READ_UNQUALIFIED},
            'full_requested': 6, 'full_delivered': 6, 'full_offset': 6,
            'short_requested': 16, 'short_delivered': 8, 'short_offset': 14,
            'zero_delivered': 0, 'zero_offset': 14,
            'fault_errno': errno.EFAULT, 'fault_offset': 14,
            'eof_delivered': 0, 'eof_offset': 42, 'source_size': 42}
    return value


class AdmitStandardSlotObservation(unittest.TestCase):
    """Real native slots and sockets; no VM, loader-source or memory qualification."""
    @staticmethod
    @contextmanager
    def held_child():
        reader, writer = api.os.pipe2(api.os.O_CLOEXEC)
        parent, child = api.socket.socketpair(api.socket.AF_UNIX, api.socket.SOCK_SEQPACKET | api.socket.SOCK_CLOEXEC)
        pid = directory = None
        try:
            pid = api.os.fork()
            if pid == 0:
                try:
                    parent.close()
                    api.os.dup2(reader, 0)
                    null = api.os.open('/dev/null', api.os.O_RDWR | api.os.O_CLOEXEC)
                    api.os.dup2(null, 1, inheritable=False)
                    for descriptor in (reader, writer, null):
                        if descriptor > 2: api.os.close(descriptor)
                    api.os.close(2)
                    child.send(b'R')
                    while True:
                        command = child.recv(1)
                        if command == b'P':
                            path = api.os.open('/dev/null', api.os.O_PATH | api.os.O_CLOEXEC)
                            api.os.dup2(path, 1, inheritable=False)
                            if path != 1: api.os.close(path)
                        elif command == b'S':
                            api.os.dup2(child.fileno(), 1)
                        else:
                            break
                        child.send(command)
                    api.os._exit(0)
                except BaseException:
                    api.os._exit(2)
            child.close(); parent.settimeout(5)
            if parent.recv(1) != b'R': raise AssertionError('held native child did not prepare its slots')
            directory = api.os.open('/proc/' + str(pid), api.native.DIRECTORY)
            yield SimpleNamespace(pid=pid, directory=directory, control=parent, pipe=api.os.fstat(reader))
        finally:
            parent.close(); child.close()
            if pid not in (None, 0):
                try: api.os.kill(pid, signal.SIGKILL)
                except ProcessLookupError: pass
                api.os.waitpid(pid, 0)
            for descriptor in (directory, reader, writer):
                if descriptor is not None: api.os.close(descriptor)

    @staticmethod
    @contextmanager
    def channel(held, *, enabled=True, disposition=False):
        # Only native transport is exercised. The private source/proc guard is
        # separately substituted in these tests; no target memory is opened.
        owner = api.ReplacementImageMemoryOwner.__new__(api.ReplacementImageMemoryOwner)
        api.FixtureMemoryOwner.__init__(owner, 99, 1001, 1001)
        owner._paired_memory = False
        owner.uid, owner.gid = api.os.getuid(), api.os.getgid()
        owner.source_fd = api.os.open('/dev/null', api.os.O_RDONLY | api.os.O_CLOEXEC)
        owner.source_identity = list(api.shared.identity(api.os.fstat(owner.source_fd)))
        owner.source_reference = api.reference(b'modeled retained loader source')
        owner._process_identity = 7; owner._last_sequence = owner._standard_sequence = 0
        owner._observe_standard_descriptors = enabled; owner._dispose_standard_descriptors = disposition
        owner._confirmed_standard_sequence = 0
        owner.standard_slots = owner.confirmed_standard_slots = None
        actor = SimpleNamespace(pid=api.os.getpid(), launchd_pid=held.pid,
            pidfd=api.os.pidfd_open(api.os.getpid()), launchd_pidfd=api.os.pidfd_open(held.pid))
        owner._actor = actor
        owner.proof = {'format': 2, 'scope': 'replacement-selected-image', 'capture_count': 0,
            'last_capture': None, 'actor_channel_eof': False, 'supervisor_memory_retired': True,
            'supervisor_source_retired': False, 'supervisor_channel_retired': False, 'runtime_qualified': False}
        try:
            yield owner, actor
        finally:
            owner.close(); api.os.close(actor.pidfd); api.os.close(actor.launchd_pidfd)

    def memory_capture(self, owner, actor, held, sequence=1):
        # This write-only local file exercises SCM_RIGHTS ownership only. It
        # deliberately does not stand in for a source-bound guest memory proof.
        with tempfile.TemporaryDirectory() as directory:
            descriptor = api.os.open(Path(directory) / 'local-write-only',
                api.os.O_CREAT | api.os.O_EXCL | api.os.O_WRONLY | api.os.O_CLOEXEC, 0o600)
            try:
                metadata = api.os.fstat(descriptor)
                frame = api.MEMORY_OWNER_FRAME.pack(2, held.pid, 7, sequence)
                owner.child.send(frame)
                with patch.object(owner, '_open_image_memory', return_value=(descriptor, actor.pid,
                        held.pid, {'uids': [owner.uid] * 4}, metadata, True, None)):
                    self.assertTrue(owner.dispatch(actor))
                descriptor = None  # dispatch consumed the temporary response owner
                raw, controls, flags, unused = owner.child.recvmsg(160, 128, api.socket.MSG_CMSG_CLOEXEC)
                rights = []
                for level, kind, data in controls:
                    if level == api.socket.SOL_SOCKET and kind == api.socket.SCM_RIGHTS:
                        values = api.array.array('i'); values.frombytes(data); rights.extend(values)
                try:
                    self.assertEqual(raw, frame)
                    self.assertFalse(flags & (api.socket.MSG_TRUNC | api.socket.MSG_CTRUNC))
                    self.assertEqual(len(rights), 1)
                finally:
                    for received in rights: api.os.close(received)
            finally:
                if descriptor is not None:
                    try: api.os.close(descriptor)
                    except OSError as error:
                        if error.errno != errno.EBADF: raise

    def slot_reply(self, owner, actor, held, phase, sequence=1):
        request = api.STANDARD_SLOT_REQUEST.pack(3, held.pid, 7, sequence, sequence, phase, 0)
        owner.child.send(request)
        selected = (held.directory, actor.pid, held.pid, {'uids': [owner.uid] * 4}, True)
        with patch.object(owner, '_bound_image_directory', return_value=nullcontext(selected)), \
                patch.object(owner, '_open_image_memory') as capture:
            self.assertTrue(owner.dispatch(actor)); capture.assert_not_called()
        raw, controls, flags, unused = owner.child.recvmsg(161, 128, api.socket.MSG_CMSG_CLOEXEC)
        rights = []
        for level, kind, data in controls:
            if level == api.socket.SOL_SOCKET and kind == api.socket.SCM_RIGHTS:
                values = api.array.array('i'); values.frombytes(data); rights.extend(values)
        for received in rights: api.os.close(received)
        self.assertFalse(rights)
        self.assertFalse(flags & (api.socket.MSG_TRUNC | api.socket.MSG_CTRUNC))
        self.assertEqual(len(raw), 160); self.assertEqual(raw[:40], request)
        receipt = owner.standard_slots if phase == 2 else owner.confirmed_standard_slots
        self.assertEqual([api.STANDARD_SLOT_ROW.unpack_from(raw, 40 + slot * 40) for slot in range(3)],
            [tuple(row[key] for key in api.STANDARD_SLOT_FIELDS) for row in receipt['slots']])
        return receipt

    def test_disposition_is_default_off_and_requires_observation_opt_in(self):
        with patch.object(api.InitialImageMemoryOwner, '__init__', return_value=None):
            owner = api.ReplacementImageMemoryOwner(99, 1001, 1001, None, None)
            self.assertIs(owner._observe_standard_descriptors, False)
            self.assertIs(owner._dispose_standard_descriptors, False)
        for observe, dispose in ((False, False), (True, False), (True, True)):
            with self.subTest(observe=observe, dispose=dispose), \
                    patch.object(api.InitialImageMemoryOwner, '__init__', return_value=None):
                owner = api.ReplacementImageMemoryOwner(99, 1001, 1001, None, None,
                    observe_standard_descriptors=observe, dispose_standard_descriptors=dispose)
                self.assertIs(owner._observe_standard_descriptors, observe)
                self.assertIs(owner._dispose_standard_descriptors, dispose)
                self.assertIsNone(owner.standard_slots); self.assertIsNone(owner.confirmed_standard_slots)
        for observe, dispose in ((False, True), (1, False), (True, 1), (True, None)):
            with self.subTest(observe=observe, dispose=dispose), \
                    patch.object(api.InitialImageMemoryOwner, '__init__', return_value=None) as initialize, \
                    self.assertRaises(ValueError):
                api.ReplacementImageMemoryOwner(99, 1001, 1001, None, None,
                    observe_standard_descriptors=observe, dispose_standard_descriptors=dispose)
            initialize.assert_not_called()

    def test_confirm_samples_separate_rows_without_changing_memory_capture_proof(self):
        with self.held_child() as held, self.channel(held, disposition=True) as (owner, actor):
            self.memory_capture(owner, actor, held)
            memory = copy.deepcopy(owner.proof)
            with patch.object(api, 'native_standard_slot_observation',
                              wraps=api.native_standard_slot_observation) as sample:
                before = self.slot_reply(owner, actor, held, 2)
                saved = copy.deepcopy(before)
                after = self.slot_reply(owner, actor, held, 3)
            self.assertEqual(sample.call_count, 2)
            self.assertEqual(before, saved); self.assertIs(owner.standard_slots, before)
            self.assertIs(owner.confirmed_standard_slots, after)
            self.assertIsNot(before, after); self.assertIsNot(before['slots'], after['slots'])
            self.assertEqual(before['slots'], after['slots'])
            self.assertEqual(after['slots'][2], dict.fromkeys(api.STANDARD_SLOT_FIELDS, 0))
            self.assertEqual((before['phase'], after['phase']), (2, 3))
            self.assertEqual(after['scope'], 'replacement-confirm-standard-slots')
            self.assertFalse(after['quiescence_qualified']); self.assertFalse(after['restricted_startup_qualified'])
            self.assertEqual(owner.proof, memory); self.assertEqual(owner._last_sequence, 1)
            owner.child.close(); self.assertFalse(owner.dispatch(actor))
            self.assertEqual(owner.proof['capture_count'], 1)
            self.assertEqual(owner.proof['last_capture'], memory['last_capture'])
            self.assertTrue(owner.proof['actor_channel_eof'])
            self.assertTrue(owner.proof['supervisor_source_retired'])
            self.assertTrue(owner.proof['supervisor_channel_retired'])

    def test_confirm_observes_actual_changed_slot_instead_of_copying_admit(self):
        with self.held_child() as held, self.channel(held, disposition=True) as (owner, actor):
            self.memory_capture(owner, actor, held)
            before = self.slot_reply(owner, actor, held, 2)
            saved = copy.deepcopy(before)
            held.control.send(b'P'); self.assertEqual(held.control.recv(1), b'P')
            after = self.slot_reply(owner, actor, held, 3)
            self.assertEqual(before, saved)
            self.assertFalse(before['slots'][1]['status_flags'] & api.os.O_PATH)
            self.assertTrue(after['slots'][1]['status_flags'] & api.os.O_PATH)
            self.assertNotEqual(before['slots'], after['slots'])
            self.assertEqual(owner.proof['capture_count'], 1)

    def test_confirm_requires_enabled_exact_prior_admit_and_is_not_replayed(self):
        descriptors_before = len(list(Path('/proc/self/fd').iterdir()))
        with self.held_child() as held:
            for case in ('observe-only', 'missing-admit', 'new-image', 'prior-attempt',
                         'prior-source', 'prior-not-sent', 'replay', 'wrong-phase', 'rights'):
                with self.subTest(case=case), self.channel(held, disposition=case != 'observe-only') as (owner, actor):
                    self.memory_capture(owner, actor, held)
                    if case != 'missing-admit': self.slot_reply(owner, actor, held, 2)
                    if case == 'new-image': self.memory_capture(owner, actor, held, 2)
                    if case == 'prior-attempt': owner.standard_slots['attempt'] += 1
                    if case == 'prior-source': owner.standard_slots['source_identity'][1] += 1
                    if case == 'prior-not-sent': owner.standard_slots['one_response_sent'] = False
                    if case == 'replay': self.slot_reply(owner, actor, held, 3)
                    before, after = owner.standard_slots, owner.confirmed_standard_slots
                    captured = copy.deepcopy(owner.proof['last_capture']); count = owner.proof['capture_count']
                    sequence = 2 if case == 'new-image' else 1
                    frame = api.STANDARD_SLOT_REQUEST.pack(3, held.pid, 7, sequence, sequence,
                                                          4 if case == 'wrong-phase' else 3, 0)
                    controls = [(api.socket.SOL_SOCKET, api.socket.SCM_RIGHTS,
                        api.array.array('i', [owner.source_fd]).tobytes())] if case == 'rights' else []
                    owner.child.sendmsg([frame], controls)
                    with patch.object(owner, '_bound_image_directory') as sample, self.assertRaises(ValueError):
                        owner.dispatch(actor)
                    sample.assert_not_called()
                    self.assertIs(owner.standard_slots, before); self.assertIs(owner.confirmed_standard_slots, after)
                    self.assertEqual(owner.proof['last_capture'], captured)
                    self.assertEqual(owner.proof['capture_count'], count)
                    self.assertEqual(owner.parent.fileno(), -1); self.assertIsNone(owner.source_fd)
        self.assertEqual(len(list(Path('/proc/self/fd').iterdir())), descriptors_before)

    def test_confirm_post_sample_source_refusal_preserves_only_admit(self):
        with self.held_child() as held, self.channel(held, disposition=True) as (owner, actor):
            self.memory_capture(owner, actor, held)
            before = self.slot_reply(owner, actor, held, 2)

            @contextmanager
            def refused_source():
                yield held.directory, actor.pid, held.pid, {'uids': [owner.uid] * 4}, True
                raise ValueError('controlled Confirm source retirement')

            owner.child.send(api.STANDARD_SLOT_REQUEST.pack(3, held.pid, 7, 1, 1, 3, 0))
            with patch.object(owner, '_bound_image_directory', return_value=refused_source()), \
                    self.assertRaisesRegex(ValueError, 'Confirm source retirement'):
                owner.dispatch(actor)
            self.assertIs(owner.standard_slots, before); self.assertIsNone(owner.confirmed_standard_slots)
            self.assertEqual(owner._confirmed_standard_sequence, 1)
            self.assertEqual(owner.proof['capture_count'], 1)
            self.assertEqual(owner.parent.fileno(), -1); self.assertIsNone(owner.source_fd)

    def test_fixed_native_slots_include_pipe_null_closed_and_unknown_types(self):
        with self.held_child() as held:
            with patch.object(api.os, 'open', wraps=api.os.open) as opened:
                rows = api.native_standard_slot_observation(held.directory)
            self.assertEqual({call.args[0] for call in opened.call_args_list}, {'fdinfo/0', 'fdinfo/1', 'fdinfo/2'})
            self.assertTrue(api.stat.S_ISFIFO(rows[0]['mode']))
            self.assertEqual((rows[0]['device'], rows[0]['inode']), (held.pipe.st_dev, held.pipe.st_ino))
            self.assertEqual((rows[0]['present'], rows[0]['descriptor_flags']), (1, 0))
            self.assertTrue(api.stat.S_ISCHR(rows[1]['mode']))
            self.assertEqual(rows[1]['rdev'], api.os.makedev(1, 3))
            self.assertEqual((rows[1]['descriptor_flags'], rows[1]['status_flags'] & api.os.O_ACCMODE), (1, api.os.O_RDWR))
            self.assertEqual(rows[2], dict.fromkeys(api.STANDARD_SLOT_FIELDS, 0))
            held.control.send(b'P'); self.assertEqual(held.control.recv(1), b'P')
            self.assertTrue(api.native_standard_slot_observation(held.directory)[1]['status_flags'] & api.os.O_PATH)
            held.control.send(b'S'); self.assertEqual(held.control.recv(1), b'S')
            self.assertTrue(api.stat.S_ISSOCK(api.native_standard_slot_observation(held.directory)[1]['mode']))

    def test_partial_absence_inconsistent_metadata_and_access_errors_are_not_closed(self):
        with self.held_child() as held:
            before = api.os.stat('fd/0', dir_fd=held.directory)
            changed = SimpleNamespace(st_mode=before.st_mode, st_dev=before.st_dev,
                                      st_ino=before.st_ino + 1, st_rdev=before.st_rdev)
            with patch.object(api.os, 'stat', side_effect=[before, changed]), self.assertRaises(ValueError):
                api.native_standard_slot_observation(held.directory)
            with patch.object(api.FixtureMemoryOwner, '_text', side_effect=FileNotFoundError(errno.ENOENT, 'controlled absence')), \
                    self.assertRaises(ValueError):
                api.native_standard_slot_observation(held.directory)
            with patch.object(api.FixtureMemoryOwner, '_text', side_effect=PermissionError(errno.EACCES, 'controlled denial')), \
                    self.assertRaises(PermissionError):
                api.native_standard_slot_observation(held.directory)
            rows = api.native_standard_slot_observation(held.directory)
            for field, value in (('present', True), ('descriptor_flags', 2), ('status_flags', 2**31),
                                 ('status_flags', api.os.O_CLOEXEC), ('device', 2**64)):
                altered = copy.deepcopy(rows); altered[0][field] = value
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    api.validate_standard_slot_rows(altered)

    def test_one_native_channel_keeps_memory_capture_and_slot_reply_separate(self):
        with self.held_child() as held, self.channel(held) as (owner, actor), tempfile.TemporaryDirectory() as directory:
            memory = api.os.open(Path(directory) / 'local-write-only', api.os.O_CREAT | api.os.O_EXCL |
                                 api.os.O_WRONLY | api.os.O_CLOEXEC, 0o600)
            metadata = api.os.fstat(memory)
            frame = api.MEMORY_OWNER_FRAME.pack(2, held.pid, 7, 1)
            owner.child.send(frame)
            with patch.object(owner, '_open_image_memory', return_value=(memory, actor.pid, held.pid,
                    {'uids': [owner.uid] * 4}, metadata, True, None)):
                self.assertTrue(owner.dispatch(actor))
            raw, controls, flags, unused = owner.child.recvmsg(160, 128, api.socket.MSG_CMSG_CLOEXEC)
            self.assertEqual(raw, frame)
            rights = []
            for level, kind, data in controls:
                if level == api.socket.SOL_SOCKET and kind == api.socket.SCM_RIGHTS:
                    descriptors = api.array.array('i'); descriptors.frombytes(data); rights.extend(descriptors)
            try: self.assertEqual(len(rights), 1)
            finally:
                for descriptor in rights: api.os.close(descriptor)
            original = copy.deepcopy(owner.proof)
            request = api.STANDARD_SLOT_REQUEST.pack(3, held.pid, 7, 1, 1, 2, 0)
            owner.child.send(request)
            selected = (held.directory, actor.pid, held.pid, {'uids': [owner.uid] * 4}, True)
            with patch.object(owner, '_bound_image_directory', return_value=nullcontext(selected)), \
                    patch.object(owner, '_open_image_memory') as capture:
                self.assertTrue(owner.dispatch(actor)); capture.assert_not_called()
            raw, controls, flags, unused = owner.child.recvmsg(161, 128, api.socket.MSG_CMSG_CLOEXEC)
            self.assertEqual(len(raw), 160); self.assertEqual(raw[:40], request)
            self.assertFalse(any(level == api.socket.SOL_SOCKET and kind == api.socket.SCM_RIGHTS for level, kind, data in controls))
            self.assertEqual([api.STANDARD_SLOT_ROW.unpack_from(raw, 40 + slot * 40) for slot in range(3)],
                [tuple(row[key] for key in api.STANDARD_SLOT_FIELDS) for row in owner.standard_slots['slots']])
            self.assertEqual(owner.proof, original); self.assertEqual(owner._last_sequence, 1)
            owner.child.close()
            self.assertFalse(owner.dispatch(actor))
            self.assertEqual(owner.proof['capture_count'], 1)
            self.assertEqual(owner.proof['last_capture'], original['last_capture'])
            self.assertTrue(owner.proof['actor_channel_eof'])
            self.assertTrue(owner.proof['supervisor_source_retired'])
            self.assertTrue(owner.proof['supervisor_channel_retired'])

    def test_memory_owner_still_closes_if_post_operation_source_revalidation_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / 'mem').write_bytes(b'local fixture file, not process memory')
            root = api.os.open(directory, api.native.DIRECTORY)
            owner = api.InitialImageMemoryOwner.__new__(api.InitialImageMemoryOwner)
            owner._paired_memory = False
            acquired, native_open = [], api.os.open

            def record_open(*args, **kwargs):
                descriptor = native_open(*args, **kwargs)
                acquired.append(descriptor)
                return descriptor

            @contextmanager
            def refused_source():
                yield root, 40, 41, {'uids': [1001] * 4}, True
                raise ValueError('controlled post-operation source refusal')

            try:
                with patch.object(owner, '_bound_image_directory', return_value=refused_source()), \
                        patch.object(api.os, 'open', side_effect=record_open), \
                        self.assertRaisesRegex(ValueError, 'post-operation'):
                    owner._open_image_memory(SimpleNamespace())
                self.assertEqual(len(acquired), 1)
                with self.assertRaises(OSError): api.os.fstat(acquired[0])
            finally:
                api.os.close(root)

    def test_native_channel_refuses_unselected_out_of_phase_and_replayed_slot_requests(self):
        with self.held_child() as held:
            for case in ('disabled', 'no-capture', 'wrong-attempt', 'bind', 'reserved', 'replay', 'wrong-process', 'rights'):
                with self.subTest(case=case), self.channel(held, enabled=case != 'disabled') as (owner, actor):
                    owner._last_sequence = 1
                    owner.proof.update(capture_count=1, last_capture={'format': 2, 'child_pid': held.pid,
                        'process_identity': 7, 'image_sequence': 1, 'one_response_sent': True})
                    if case == 'no-capture': owner.proof['last_capture'] = None
                    if case == 'replay': owner._standard_sequence = 1
                    frame = api.STANDARD_SLOT_REQUEST.pack(3, held.pid, 8 if case == 'wrong-process' else 7,
                        1, 2 if case == 'wrong-attempt' else 1, 1 if case == 'bind' else 2, int(case == 'reserved'))
                    controls = [(api.socket.SOL_SOCKET, api.socket.SCM_RIGHTS,
                        api.array.array('i', [owner.source_fd]).tobytes())] if case == 'rights' else []
                    owner.child.sendmsg([frame], controls)
                    with patch.object(owner, '_bound_image_directory') as sample, self.assertRaises(ValueError):
                        owner.dispatch(actor)
                    sample.assert_not_called()
                    self.assertIsNone(owner.standard_slots)
                    self.assertEqual(owner._last_sequence, 1); self.assertEqual(owner.proof['capture_count'], 1)
                    self.assertEqual(owner.parent.fileno(), -1); self.assertIsNone(owner.source_fd)


class PairedImageMemoryControls(unittest.TestCase):
    def test_paired_mode_requires_exact_envelope_and_legacy_never_upgrades(self):
        owner = api.InitialImageMemoryOwner.__new__(api.InitialImageMemoryOwner)
        image = api.MEMORY_OWNER_FRAME.pack(1, 41, 7, 0)
        pair = api.PAIRED_MEMORY_HEADER.pack(5, 3) + image
        owner._paired_memory = True
        self.assertEqual(owner._decode_memory_frame(pair), (1, 41, 7, 0))
        for frame in (image, pair[:-1], pair + b'x', api.PAIRED_MEMORY_HEADER.pack(5, 1) + image,
                      api.PAIRED_MEMORY_HEADER.pack(1, 3) + image):
            with self.subTest(frame=frame), self.assertRaises(ValueError):
                owner._decode_memory_frame(frame)
        owner._paired_memory = False
        self.assertEqual(owner._decode_memory_frame(image), (1, 41, 7, 0))
        with self.assertRaises(ValueError):
            owner._decode_memory_frame(pair)

    def test_paired_fork_capture_refuses_without_a_held_native_generation(self):
        owner = api.SelectedForkInitialMemoryOwner.__new__(api.SelectedForkInitialMemoryOwner)
        owner._paired_memory = True
        owner._native_exec_observer = None
        with patch.object(owner, '_open_image_memory') as acquire, self.assertRaises(ValueError):
            owner._capture_image_memory(SimpleNamespace(), {})
        acquire.assert_not_called()

    def test_failed_pair_capture_attempts_both_closes_even_if_one_close_raises(self):
        owner = api.InitialImageMemoryOwner.__new__(api.InitialImageMemoryOwner)
        owner._paired_memory = True
        observer = owner._native_exec_observer = Mock()
        observer.held_sample.return_value = nullcontext()
        observer.finish_capture.side_effect = ValueError('source changed')
        metadata = SimpleNamespace(st_dev=1, st_ino=2)
        with patch.object(owner, '_open_image_memory', return_value=(80, 40, 41, {}, metadata, True, 81)), \
                patch.object(api.os, 'close', side_effect=[OSError('close failed'), None]) as close, \
                self.assertRaisesRegex(OSError, 'close failed'):
            owner._capture_image_memory(SimpleNamespace(_native_exec_observer=observer), {})
        self.assertEqual([item.args[0] for item in close.call_args_list], [81, 80])


class CaseRetirement(unittest.TestCase):
    def test_failed_actor_close_keeps_first_error_and_releases_both_pins(self):
        result = {'status': 'failed', 'error': 'earlier failure', 'all_children_reaped': False}
        actor = Mock()
        actor.close.side_effect = ValueError('actor still live')
        actor.diagnostics.return_value = {'records_received': 2}
        with patch.object(api, 'cleanup_prefix') as prefix, patch.object(api.native, 'cleanup') as root, \
                patch.object(api.os, 'close', side_effect=[OSError('first pin failed'), None]) as close:
            api.retire_case(result, actor, (), prefix=Mock(), prefix_pin=81, case_root=Mock(), pin=80,
                            uid=1001, gid=1001)
        actor.close.assert_called_once()
        prefix.assert_not_called()
        root.assert_not_called()
        self.assertEqual([c.args for c in close.call_args_list], [(80,), (81,)])
        self.assertEqual(result, {'status': 'failed', 'error': 'earlier failure',
                                  'actor_diagnostics': {'records_received': 2},
                                  'all_children_reaped': False, 'cleanup_error': 'ValueError: actor still live'})

    def test_late_pin_failure_revokes_completion_without_discarding_prefix_record(self):
        result = {'status': 'completed', 'all_children_reaped': True}
        prefix, root = Mock(), Mock()
        prefix.exists.return_value = root.exists.return_value = False
        evidence = {'exact_root_retired': True}
        with patch.object(api, 'cleanup_prefix', return_value=evidence) as remove_prefix, \
                patch.object(api.native, 'cleanup') as remove_root, \
                patch.object(api.os, 'close', side_effect=[None, OSError('pin failed')]):
            observed = api.retire_case(result, None, (), prefix=prefix, prefix_pin=81,
                                       case_root=root, pin=80, uid=1001, gid=1001)
        remove_prefix.assert_called_once_with(prefix, 81, 1001, 1001)
        remove_root.assert_called_once_with(root, 80)
        self.assertIs(observed, evidence)
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['cleanup_error'], 'OSError: pin failed')
        self.assertTrue(result['prefix_fixture_removed'] and result['root_fixture_removed'])

    def test_channel_close_failure_still_closes_sibling_and_source(self):
        owner = api.InitialImageMemoryOwner.__new__(api.InitialImageMemoryOwner)
        owner.parent, owner.child, owner.source_fd = Mock(), Mock(), 80
        owner.parent.close.side_effect = OSError('parent failed')
        with patch.object(api.os, 'close') as close, self.assertRaisesRegex(OSError, 'parent failed'):
            owner.close()
        owner.child.close.assert_called_once()
        close.assert_called_once_with(80)
        self.assertIsNone(owner.source_fd)

    def test_surviving_prefix_prevents_removal_of_the_case_root(self):
        result = {'status': 'completed', 'all_children_reaped': True}
        prefix = Mock()
        prefix.exists.return_value = True
        with patch.object(api, 'cleanup_prefix'), patch.object(api.native, 'cleanup') as root, \
                patch.object(api.os, 'close') as close:
            api.retire_case(result, None, (), prefix=prefix, prefix_pin=81,
                            case_root=Mock(), pin=80, uid=1001, gid=1001)
        self.assertEqual(result['status'], 'failed')
        self.assertFalse(result['prefix_fixture_removed'])
        self.assertIn('prefix survived', result['cleanup_error'])
        root.assert_not_called()
        self.assertEqual(close.call_count, 2)

    def test_source_close_failure_cannot_retry_the_same_descriptor(self):
        owner = api.InitialImageMemoryOwner.__new__(api.InitialImageMemoryOwner)
        owner.parent, owner.child, owner.source_fd = Mock(), Mock(), 80
        owner.used, owner.proof = False, None
        owner._request = Mock(side_effect=ValueError('stopped before transfer'))
        with patch.object(api.os, 'close', side_effect=OSError('source close failed')) as close:
            with self.assertRaisesRegex(OSError, 'source close failed'):
                owner.capture(SimpleNamespace(launchd_pidfd=50))
            owner.parent.close.assert_called_once()
            owner.close()
            close.assert_called_once_with(80)
        self.assertIsNone(owner.source_fd)
        self.assertIsNone(owner.proof)


class ActualServerEvidence(unittest.TestCase):
    def test_large_command_evidence_round_trips_inside_the_unchanged_limit(self):
        value = model(counted_read=True)
        value['commands'] = [{'argv': ['/root/install/repo/' + str(i), 'probe'],
                              'stdout_json_at': ['build_images'], 'stdout_sha256': 'e' * 64,
                              'stderr': 'measured path ' * 60} for i in range(25)]
        self.assertGreater(len(api.encoded(value)), api.MAX_RESULT)
        with self.assertRaises(ValueError):
            api.validate_result(value, counted_read=True)
        wire = api.fit_server_commands(value)
        self.assertLessEqual(len(api.encoded(wire)), api.MAX_RESULT)
        self.assertIsInstance(wire['commands'], dict)
        api.validate_result(wire, counted_read=True)
        self.assertEqual({**wire, 'commands': api.command_records(wire)}, value)
        for key, bad in [('sha256', '0' * 64), ('raw_bytes', api.MAX_RESULT + 1), ('data', '!')]:
            damaged = copy.deepcopy(wire)
            damaged['commands'][key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.validate_result(damaged, counted_read=True)
        for key in ('all_children_reaped', 'namespace_retired'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.validate_result({**wire, key: False}, counted_read=True)

    def test_large_probe_group_replays_before_image_and_lifetime_checks(self):
        value = model(counted_read=True)
        value['commands'] = [{'stdout_json_at': ['build_images']}]
        objects = [{'digest': f'{i:064x}', 'path': 'objects/' + f'{i:064x}', 'size': 4096} for i in range(10)]
        for image in value['build_images']['images'].values():
            image['objects'] = objects
        value['external_objects'] = {'shared': objects}
        value['padding'] = 'x' * (api.MAX_RESULT + 2900 - len(api.encoded(value)))
        wire = api.fit_server_commands(value)
        self.assertIn('probe_records', wire)
        self.assertLessEqual(len(api.encoded(wire)), api.MAX_RESULT)
        api.validate_result(wire, counted_read=True)
        self.assertEqual(api.expand_probe_records(wire), value)
        self.assertEqual(api.command_records(wire), value['commands'])
        for key, bad in [('sha256', 'e' * 64), ('raw_bytes', api.MAX_RESULT + 1), ('data', '!')]:
            damaged = copy.deepcopy(wire)
            damaged['probe_records'][key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.validate_result(damaged, counted_read=True)
        with self.assertRaises(ValueError):
            api.validate_result(dict(wire, commands=[]), counted_read=True)
        for key in ('live_gc', 'retired_gc'):
            changed = copy.deepcopy(value)
            changed[key]['image_lock']['digest'] = '0' * 64
            with self.assertRaisesRegex(ValueError, 'GC lock'):
                api.validate_result(api.fit_server_commands(changed), counted_read=True)

    def test_small_and_unrepresentable_receipts_keep_the_original_evidence(self):
        value = {**model(), 'commands': [{'argv': ['unchanged']}]}
        self.assertIs(api.fit_server_commands(value), value)
        self.assertEqual(api.command_records(value), value['commands'])
        for key in ('commands', 'extra'):
            large = {**value, key: [{'stdout': 'x' * api.MAX_RESULT}]}
            self.assertIs(api.fit_server_commands(large), large)
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.validate_result(large)

    def test_startup_null_inventory_observes_the_real_native_resource(self):
        descriptor = api.os.open('/dev/null', api.os.O_RDWR | api.os.O_CLOEXEC)
        try:
            value = api.startup_null_observation(api.os.getpid(), [descriptor])
            state = api.os.fstat(descriptor)
            self.assertEqual((value['device'], value['inode'], value['mode'], value['rdev']),
                             (state.st_dev, state.st_ino, state.st_mode, state.st_rdev))
            self.assertEqual(value['descriptor'], descriptor)
            self.assertEqual(value['flags'] & api.os.O_ACCMODE, api.os.O_RDWR)
            self.assertTrue(value['flags'] & api.os.O_CLOEXEC)
            self.assertIs(api.validate_startup_null_inventory(value, [descriptor], [descriptor]), value)
            api.os.set_inheritable(descriptor, True)
            with self.assertRaises(ValueError):
                api.startup_null_observation(api.os.getpid(), [descriptor])
        finally:
            api.os.close(descriptor)
        # The observer never reclassifies an arbitrary native object as null.
        for path, flags in (('/dev/zero', api.os.O_RDWR), ('/dev/null', api.os.O_RDONLY),
                            ('/dev/null', api.os.O_PATH)):
            descriptor = api.os.open(path, flags | api.os.O_CLOEXEC)
            try:
                with self.subTest(path=path, flags=flags), self.assertRaises(ValueError):
                    api.startup_null_observation(api.os.getpid(), [descriptor])
            finally:
                api.os.close(descriptor)
        with tempfile.TemporaryFile() as regular, self.assertRaises(ValueError):
            api.startup_null_observation(api.os.getpid(), [regular.fileno()])

    def test_startup_null_inventory_requires_exact_fields_and_a_distinct_requested_role(self):
        descriptor = api.os.open('/dev/null', api.os.O_RDWR | api.os.O_CLOEXEC)
        try:
            observed = api.startup_null_observation(api.os.getpid(), [descriptor])
            for field, replacement in (('format', True), ('descriptor', descriptor + 1),
                    ('rdev', api.os.makedev(1, 5)), ('mode', 0o100666),
                    ('flags', observed['flags'] | api.os.O_PATH), ('extra', True)):
                value = dict(observed); value[field] = replacement
                with self.subTest(field=field), self.assertRaises(ValueError):
                    api.validate_startup_null_inventory(value, [descriptor], [descriptor])
            with self.assertRaises(ValueError):
                api.validate_startup_null_inventory(observed, [descriptor], [])
            with self.assertRaises(ValueError):
                api.validate_startup_null_inventory(observed, [descriptor], [descriptor], [descriptor])
        finally:
            api.os.close(descriptor)
        baseline = model()
        api.validate_ready(baseline['ready'], baseline['initial'], baseline['owner'])
        baseline['ready']['startup_null_fds'] = [14]
        with self.assertRaises(ValueError):
            api.validate_ready(baseline['ready'], baseline['initial'])
        with self.assertRaises(ValueError):
            api.validate_ready(baseline['ready'], baseline['initial'], startup_null=True)

    def test_initial_loader_observation_hashes_the_retained_regular_descriptor(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'loader'
            original = b'\x7fELF' + bytes(range(251)) * 5000
            path.write_bytes(original)
            descriptor = api.os.open(path, api.os.O_RDONLY | api.os.O_CLOEXEC)
            try:
                api.os.lseek(descriptor, 17, api.os.SEEK_SET)
                self.assertEqual(api.InitialImageMemoryOwner.descriptor_reference(descriptor), api.reference(original))
                self.assertEqual(api.os.lseek(descriptor, 0, api.os.SEEK_CUR), 17)
                # A pathname replacement does not silently replace the source
                # already pinned before the actor was launched.
                path.unlink(); path.write_bytes(b'different image')
                self.assertEqual(api.InitialImageMemoryOwner.descriptor_reference(descriptor), api.reference(original))
                with patch.object(api, 'MAX_BINARY', len(original) - 1), self.assertRaises(ValueError):
                    api.InitialImageMemoryOwner.descriptor_reference(descriptor)
            finally:
                api.os.close(descriptor)

    def test_initial_image_capture_requires_one_explicit_no_force_boot_selection(self):
        validate = api.InitialImageMemoryOwner.validate_boot_configuration
        validate('console=ttyS0 proc_mem.force_override=never quiet\n')
        for value in ('', 'proc_mem.force_override=always', 'proc_mem.force_override=neverx',
                      'proc_mem.force_override=never proc_mem.force_override=never',
                      'proc_mem.force_override=never proc_mem.force_override=ptrace',
                      'proc_mem.force_override=never proc-mem.force-override=always', False):
            with self.subTest(value=value), self.assertRaises(ValueError): validate(value)

    def test_initial_owner_channel_retirement_requires_actual_peer_eof(self):
        # These are ordinary local sockets and an unread pipe. No process
        # memory or native image is opened by this transport-only control.
        for payload in (None, b'extra reply', b''):
            owner = api.InitialImageMemoryOwner.__new__(api.InitialImageMemoryOwner)
            api.FixtureMemoryOwner.__init__(owner, 99, 1001, 1001)
            owner.source_fd = None
            read_end, write_end = api.os.pipe2(api.os.O_CLOEXEC | api.os.O_NONBLOCK)
            try:
                if payload is not None:
                    owner.child.send(payload)
                owner.child.close()
                actor = SimpleNamespace(pidfd=read_end)
                if payload is None:
                    owner._observe_channel_retirement(actor)
                else:
                    with self.subTest(payload=payload), self.assertRaises(ValueError):
                        owner._observe_channel_retirement(actor)
            finally:
                owner.close(); api.os.close(read_end); api.os.close(write_end)

    def test_replacement_channel_native_eof_retires_without_another_capture(self):
        # Ordinary local sockets and unread pipes exercise the real kernel
        # msg_flags result. No guest or process-memory descriptor is opened.
        owner = api.ReplacementImageMemoryOwner.__new__(api.ReplacementImageMemoryOwner)
        api.FixtureMemoryOwner.__init__(owner, 99, 1001, 1001)
        owner._observe_standard_descriptors = False
        owner.source_fd = api.os.open('/dev/null', api.os.O_RDONLY | api.os.O_CLOEXEC)
        source = owner.source_fd
        read_end, write_end = api.os.pipe2(api.os.O_CLOEXEC | api.os.O_NONBLOCK)
        actor = SimpleNamespace(pid=api.os.getpid(), pidfd=read_end, launchd_pidfd=read_end)
        owner._actor = actor
        owner.proof = {'capture_count': 1, 'actor_channel_eof': False,
            'supervisor_source_retired': False, 'supervisor_channel_retired': False}
        try:
            owner.child.close()
            raw, control, flags, unused = owner.parent.recvmsg(api.MEMORY_OWNER_FRAME.size,
                api.socket.CMSG_SPACE(api.MEMORY_OWNER_CREDENTIALS.size),
                api.socket.MSG_PEEK | api.socket.MSG_CMSG_CLOEXEC)
            self.assertEqual((raw, control, flags), (b'', [], api.socket.MSG_CMSG_CLOEXEC))
            with patch.object(owner, '_open_image_memory') as capture:
                self.assertFalse(owner.dispatch(actor))
                capture.assert_not_called()
            self.assertEqual(owner.proof['capture_count'], 1)
            self.assertTrue(owner.proof['actor_channel_eof'])
            self.assertTrue(owner.proof['supervisor_source_retired'])
            self.assertTrue(owner.proof['supervisor_channel_retired'])
            self.assertEqual(owner.parent.fileno(), -1)
            self.assertIsNone(owner.source_fd)
            self.assertIsNone(owner._actor)
            with self.assertRaises(OSError):
                api.os.fstat(source)
        finally:
            owner.close(); api.os.close(read_end); api.os.close(write_end)

    def test_replacement_eof_keeps_exact_flags_controls_and_initial_refusal(self):
        actor = SimpleNamespace(pid=40, launchd_pid=41, pidfd=50, launchd_pidfd=51)
        credentials = (api.socket.SOL_SOCKET, api.socket.SCM_CREDENTIALS,
                       api.MEMORY_OWNER_CREDENTIALS.pack(40, 1001, 1001))
        for case in ('eof', 'cloexec-eof', 'initial-eof', 'data', 'credentials',
                     'rights', 'truncated', 'control-truncated', 'unknown-flag'):
            owner = api.FixtureMemoryOwner.__new__(api.FixtureMemoryOwner)
            owner.parent = Mock()
            owner.uid = owner.gid = 1001
            raw, control, flags = b'', [], api.socket.MSG_CMSG_CLOEXEC
            transferred = None
            if case == 'eof':
                flags = 0
            elif case == 'data':
                raw = b'not-an-eof'
            elif case == 'credentials':
                control = [credentials]
            elif case == 'rights':
                transferred = api.os.open('/dev/null', api.os.O_RDONLY | api.os.O_CLOEXEC)
                control = [(api.socket.SOL_SOCKET, api.socket.SCM_RIGHTS,
                            api.array.array('i', [transferred]).tobytes())]
            elif case == 'truncated':
                flags |= api.socket.MSG_TRUNC
            elif case == 'control-truncated':
                flags |= api.socket.MSG_CTRUNC
            elif case == 'unknown-flag':
                flags |= api.socket.MSG_EOR
            owner.parent.recvmsg.return_value = raw, control, flags, None
            try:
                with self.subTest(case=case), patch.object(api.select, 'select',
                        return_value=([owner.parent], [], [])):
                    if case in ('eof', 'cloexec-eof'):
                        self.assertIsNone(owner._receive_request(actor, allow_eof=True))
                    else:
                        with self.assertRaisesRegex(ValueError, 'invalid framing') as caught:
                            owner._receive_request(actor, allow_eof=case != 'initial-eof')
                        message = str(caught.exception)
                        self.assertIn(f'frame_bytes={len(raw)}', message)
                        self.assertIn(f'control_records={len(control)}', message)
                        self.assertIn(f'flags={flags:#x}', message)
                        self.assertLess(len(message), 512)
                        self.assertNotIn('not-an-eof', message)
                if transferred is not None:
                    with self.assertRaises(OSError):
                        api.os.fstat(transferred)
                    transferred = None
            finally:
                if transferred is not None:
                    try:
                        api.os.close(transferred)
                    except OSError:
                        pass

    def test_refused_initial_capture_retires_source_and_channel_before_memory_access(self):
        owner = api.InitialImageMemoryOwner.__new__(api.InitialImageMemoryOwner)
        api.FixtureMemoryOwner.__init__(owner, 99, 1001, 1001)
        owner.source_fd = api.os.open('/dev/null', api.os.O_RDONLY | api.os.O_CLOEXEC)
        source = owner.source_fd
        try:
            with patch.object(owner, '_request', side_effect=ValueError('controlled refusal')) as request, \
                    patch.object(owner, '_pidfd_identity') as lookup:
                with self.assertRaisesRegex(ValueError, 'controlled refusal'):
                    owner.capture(SimpleNamespace(launchd_pidfd=50))
                self.assertEqual(owner.parent.fileno(), -1)
                self.assertIsNone(owner.source_fd)
                self.assertIsNone(owner.proof)
                with self.assertRaises(OSError): api.os.fstat(source)
                with self.assertRaises(ValueError): owner.capture(SimpleNamespace(launchd_pidfd=50))
                request.assert_called_once(); lookup.assert_not_called()
        finally:
            owner.close()

    def test_initial_channel_carrier_is_selected_without_changing_existing_actor_environment(self):
        owner = api.FixtureMemoryOwner(99, 1001, 1001)
        try:
            for initial in (False, True):
                with patch.object(api.startup.subprocess, 'Popen', side_effect=ValueError('stopped before launch')) as launch:
                    with self.assertRaisesRegex(ValueError, 'stopped before launch'):
                        api.startup.Actor(['unused'], memory_owner_socket=owner.child,
                                          initial_image_memory=initial)
                arguments = launch.call_args.kwargs
                self.assertEqual(arguments['pass_fds'], (owner.child.fileno(),))
                environment = dict(api.startup.ENVIRONMENT)
                if initial:
                    environment['DARLING_INITIAL_MEMORY_OWNER_FD'] = str(owner.child.fileno())
                self.assertEqual(arguments['env'], environment)
            self.assertNotIn('DARLING_INITIAL_MEMORY_OWNER_FD', api.startup.ENVIRONMENT)
            with self.assertRaises(ValueError): api.startup.Actor(['unused'], initial_image_memory=True)
        finally:
            owner.close()

    def test_selected_counted_mode_reaches_the_actual_server_launch(self):
        # Execute the real command-construction path and stop at Actor before
        # launching anything. Installation preparation and ownership changes
        # are modeled; no native identity or mount operation is performed.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binary = b'\x7fELF-inert-counted-control'
            build = build_model()['receipt']
            build['binaries']['server-startup-test']['packaged'] = api.reference(binary)
            executable, receipt = root / 'fixture', root / 'build.json'
            executable.write_bytes(binary)
            receipt.write_bytes(api.encoded(build))
            make_directory = tempfile.mkdtemp
            inputs = {'image': {'digest': 'a' * 64},
                'selection': {'generation_id': 'b' * 32, 'manifest_sha256': 'c' * 64},
                'built': {}, 'parts': {}, 'selector': {}, 'helper_sha256': 'd' * 64,
                **{name: root / name for name in ('generation', 'image_path', 'target', 'installed')}}
            for selected in (False, True):
                supplied = {'fixture': str(executable), 'fixture_sha256': api.sha256(binary),
                    'receipt': str(receipt), 'receipt_sha256': api.sha256(receipt.read_bytes())}
                if selected:
                    supplied['counted_read_fixture'] = True
                fixture = {'server_startup': supplied, 'probe': root / 'unused-probe',
                    'runtime': {'loader': '/modeled-loader', 'library_path': '/modeled-runtime'}}
                with self.subTest(selected=selected), \
                        patch.object(api.tempfile, 'mkdtemp',
                            side_effect=lambda **kwargs: make_directory(prefix=kwargs['prefix'], dir=directory)), \
                        patch.object(api.os, 'fchown'), \
                        patch.object(api.startup, 'installation_fixture', return_value=copy.deepcopy(inputs)), \
                        patch.object(api.startup, 'Actor', side_effect=ValueError('test stopped at launch')) as launch, \
                        patch.object(api, 'cleanup_prefix', side_effect=lambda path, *args: shutil.rmtree(path)), \
                        patch.object(api.native, 'cleanup', side_effect=lambda path, *args: shutil.rmtree(path)):
                    result = api.run_case(Path('/root/modeled-input'), fixture, 1001, 1001,
                                         memory_proc_root=99 if selected else None)
                self.assertEqual(result['error'], 'ValueError: test stopped at launch')
                launch.assert_called_once()
                command = launch.call_args.args[0]
                self.assertEqual(command, result['command'])
                self.assertEqual(command.count('--counted-read-fixture'), int(selected))
                self.assertEqual(len(command), 16 + 3 * int(selected))
                channel = launch.call_args.kwargs['memory_owner_socket']
                if selected:
                    self.assertEqual(command[-3], '--memory-owner-fd')
                    self.assertGreater(int(command[-2]), 2)
                    self.assertEqual(channel.fileno(), -1)
                else:
                    self.assertIsNone(channel)
                self.assertEqual(command[-1], '--counted-read-fixture' if selected else
                                 str(Path(result['prefix_fixture']['path']) / 'mount'))
                self.assertFalse(result['server_startup_joined'])

    def test_memory_owner_request_binds_the_actual_sender_and_retires_unexpected_fds(self):
        actor = SimpleNamespace(pid=40, launchd_pid=41, pidfd=50, launchd_pidfd=51)
        frame = api.MEMORY_OWNER_FRAME.pack(1, 41, 7, 0)
        credentials = (api.socket.SOL_SOCKET, api.socket.SCM_CREDENTIALS,
                       api.MEMORY_OWNER_CREDENTIALS.pack(40, 1001, 1001))
        for case in ('valid', 'cloexec', 'foreign-child', 'later-image', 'foreign-sender', 'missing-credentials',
                     'truncated', 'unexpected-fd'):
            owner = api.FixtureMemoryOwner.__new__(api.FixtureMemoryOwner)
            owner.parent = Mock()
            owner.uid = owner.gid = 1001
            raw, control, flags = frame, [credentials], 0
            transferred = None
            if case == 'cloexec':
                flags = api.socket.MSG_CMSG_CLOEXEC
            elif case == 'foreign-child':
                raw = api.MEMORY_OWNER_FRAME.pack(1, 42, 7, 0)
            elif case == 'later-image':
                raw = api.MEMORY_OWNER_FRAME.pack(1, 41, 7, 1)
            elif case == 'foreign-sender':
                control = [(api.socket.SOL_SOCKET, api.socket.SCM_CREDENTIALS,
                            api.MEMORY_OWNER_CREDENTIALS.pack(42, 1001, 1001))]
            elif case == 'missing-credentials':
                control = []
            elif case == 'truncated':
                flags = api.socket.MSG_CTRUNC
            elif case == 'unexpected-fd':
                transferred = api.os.open('/dev/null', api.os.O_RDONLY | api.os.O_CLOEXEC)
                control.append((api.socket.SOL_SOCKET, api.socket.SCM_RIGHTS,
                                api.array.array('i', [transferred]).tobytes()))
            owner.parent.recvmsg.return_value = raw, control, flags, None
            with self.subTest(case=case), patch.object(api.select, 'select', return_value=([owner.parent], [], [])):
                if case in ('valid', 'cloexec'):
                    self.assertEqual(owner._request(actor), (frame, {
                        'format': 1, 'child_pid': 41, 'process_identity': 7, 'image_sequence': 0}))
                else:
                    with self.assertRaises(ValueError):
                        owner._request(actor)
            if transferred is not None:
                with self.assertRaises(OSError):
                    api.os.fstat(transferred)

    def test_memory_owner_handoff_requires_original_target_and_complete_retirement(self):
        for change in ('missing', 'child', 'sender', 'channel', 'channel-alias', 'readonly-proc',
                       'supervisor-retention', 'actor-retention', 'scope', 'image-correlation'):
            value = model(counted_read=True)
            owner = value['memory_owner_handoff']
            if change == 'missing':
                del value['memory_owner_handoff']
            elif change == 'child':
                owner['child_pid'] = 42
            elif change == 'sender':
                owner['request_credentials']['pid'] = 42
            elif change == 'channel':
                owner['channel_inode'] += 1
            elif change == 'channel-alias':
                value['ready']['memory_owner_channel_fds'] = [4]
            elif change == 'readonly-proc':
                owner['private_proc_readonly'] = False
            elif change == 'supervisor-retention':
                owner['supervisor_memory_retired'] = False
            elif change == 'actor-retention':
                owner['actor_memory_retired'] = False
            elif change == 'scope':
                owner['scope'] = 'general'
            else:
                owner['request']['process_identity'] = 0
            with self.subTest(change=change), self.assertRaises(ValueError):
                api.validate_result(value, counted_read=True)

    def test_refused_memory_request_retires_its_one_shot_channel_without_capture(self):
        owner = api.FixtureMemoryOwner(99, 1001, 1001)
        try:
            with patch.object(owner, '_request', side_effect=ValueError('controlled refusal')) as request, \
                    patch.object(owner, '_pidfd_identity') as lookup:
                with self.assertRaisesRegex(ValueError, 'controlled refusal'):
                    owner.capture(SimpleNamespace(launchd_pidfd=50))
                self.assertEqual(owner.parent.fileno(), -1)
                self.assertIsNone(owner.proof)
                with self.assertRaisesRegex(ValueError, 'one-shot'):
                    owner.capture(SimpleNamespace(launchd_pidfd=50))
                request.assert_called_once()
                lookup.assert_not_called()
        finally:
            owner.close()

    def test_counted_read_requires_its_selected_invocation_and_complete_bounded_evidence(self):
        api.validate_result(model())
        api.validate_result(model(counted_read=True), counted_read=True)
        for selected, supplied in ((False, True), (True, False)):
            with self.subTest(selected=selected, supplied=supplied), self.assertRaises(ValueError):
                api.validate_result(model(counted_read=supplied), counted_read=selected)
        for change in ('omitted-flag', 'duplicate-flag', 'misplaced-flag', 'missing-evidence'):
            value = model(counted_read=True)
            if change == 'omitted-flag':
                value['command'].pop()
            elif change == 'duplicate-flag':
                value['command'].append('--counted-read-fixture')
            elif change == 'misplaced-flag':
                value['command'].insert(0, value['command'].pop())
            else:
                del value['observations']['counted_read_delivery']
            with self.subTest(change=change), self.assertRaises(ValueError):
                api.validate_result(value, counted_read=True)

    def test_counted_read_counts_cursor_and_source_extent_must_agree(self):
        proof = model(counted_read=True)['observations']['counted_read_delivery']
        for key, number in proof.items():
            if type(number) is not int:
                continue
            for replacement in (None, True, number + 1):
                value = model(counted_read=True)
                value['observations']['counted_read_delivery'][key] = replacement
                with self.subTest(key=key, replacement=replacement), self.assertRaises(ValueError):
                    api.validate_result(value, counted_read=True)
        value = model(counted_read=True)
        value['observations']['readonly_transport']['regular_stat']['size'] += 1
        with self.assertRaises(ValueError):
            api.validate_result(value, counted_read=True)

    def test_counted_read_cannot_promote_general_scope_or_skip_controls(self):
        for fields, replacements in ((api.COUNTED_READ_OBSERVATIONS, (None, False, 1)),
                                    (api.COUNTED_READ_UNQUALIFIED, (None, True, 0))):
            for key in fields:
                for replacement in replacements:
                    value = model(counted_read=True)
                    value['observations']['counted_read_delivery'][key] = replacement
                    with self.subTest(key=key, replacement=replacement), self.assertRaises(ValueError):
                        api.validate_result(value, counted_read=True)
        for key, replacement in (('scope', 'general'), ('extra', True)):
            value = model(counted_read=True)
            value['observations']['counted_read_delivery'][key] = replacement
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.validate_result(value, counted_read=True)

    def test_readonly_transport_cannot_be_missing_or_partially_observed(self):
        for replacement in (None, {}, False):
            value = model()
            value['observations']['readonly_transport'] = replacement
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                api.validate_result(value)
        for key in api.READONLY_OBSERVATIONS:
            for replacement in (None, False, 1):
                value = model()
                value['observations']['readonly_transport'][key] = replacement
                with self.subTest(key=key, replacement=replacement), self.assertRaises(ValueError):
                    api.validate_result(value)

    def test_readonly_protocol_bounds_and_version_are_exact(self):
        for key in api.READONLY_PROTOCOL:
            for replacement in (None, True, api.READONLY_PROTOCOL[key] + 1):
                value = model()
                value['observations']['readonly_transport'][key] = replacement
                with self.subTest(key=key, replacement=replacement), self.assertRaises(ValueError):
                    api.validate_result(value)
        value = model()
        value['observations']['readonly_transport']['invented'] = True
        with self.assertRaises(ValueError):
            api.validate_result(value)

    def test_authenticated_regular_stat_is_bound_to_format2_selection(self):
        mutations = (
            ('selection_format', 1), ('source', 'native-stat'), ('present', 0),
            ('device', 302), ('inode', 0), ('links', 2), ('size', 0),
            ('blocks512', -1), ('block_size', 0), ('uid', 1001), ('gid', 1001),
            ('permissions', 0o644), ('flags', 1), ('generation', 58))
        for key, replacement in mutations:
            value = model()
            value['observations']['readonly_transport']['regular_stat'][key] = replacement
            with self.subTest(key=key, replacement=replacement), self.assertRaises(ValueError):
                api.validate_result(value)
        for name in ('access', 'modification', 'change', 'birth'):
            value = model()
            value['observations']['readonly_transport']['regular_stat'][name]['nanoseconds'] = 1000000000
            with self.subTest(timestamp=name), self.assertRaises(ValueError):
                api.validate_result(value)
        value = model()
        value['observations']['readonly_transport']['regular_stat']['present'] = 63
        api.validate_result(value)
        value = model()
        value['observations']['readonly_transport']['regular_stat']['birth']['seconds'] = 1
        with self.assertRaises(ValueError):
            api.validate_result(value)

    def test_regular_stat_record_shape_is_exact(self):
        for replacement in (None, {}, False):
            value = model()
            value['observations']['readonly_transport']['regular_stat'] = replacement
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                api.validate_result(value)
        value = model()
        value['observations']['readonly_transport']['regular_stat']['unexpected'] = True
        with self.assertRaises(ValueError):
            api.validate_result(value)

    def test_owned_pipe_capability_uses_a_new_exact_receipt_version(self):
        current = model()['observations']['readonly_transport']
        self.assertEqual((current['format'], current['capabilities']), (5, 131071))
        api.validate_readonly_transport(current)
        historical = {**current, **api.HISTORICAL_READONLY_PROTOCOL}
        del historical['typed_owned_pipe_classification']
        api.validate_readonly_transport(historical)
        for candidate in ({**current, 'capabilities': 65535}, {**historical, 'capabilities': 131071},
                          {**current, 'typed_owned_pipe_classification': False},
                          {**historical, 'typed_owned_pipe_classification': True},
                          {key: row for key, row in current.items() if key != 'typed_owned_pipe_classification'}):
            with self.assertRaises(ValueError): api.validate_readonly_transport(candidate)

    def test_native_transport_does_not_qualify_public_guest_io(self):
        for key in api.READONLY_UNQUALIFIED:
            for replacement in (None, True, 0):
                value = model()
                value['observations']['readonly_transport'][key] = replacement
                with self.subTest(key=key, replacement=replacement), self.assertRaises(ValueError):
                    api.validate_result(value)

    def test_complete_synthetic_model_only_checks_the_verifier(self):
        value = model()
        api.validate_result(value, binding_model(value['build']))
        self.assertTrue(all(value[key] is False for key in api.QUALIFICATIONS))
        self.assertLess(len(api.encoded(value)), api.MAX_RESULT)

    def test_every_native_runtime_observation_is_required(self):
        for key in api.OBSERVATIONS:
            for replacement in (None, False, 1):
                value = model()
                value['observations'][key] = replacement
                with self.subTest(key=key, replacement=replacement), self.assertRaises(ValueError):
                    api.validate_result(value)

    def test_qualification_cannot_be_promoted_or_replaced_by_integer_booleans(self):
        for section, fields in ((None, api.QUALIFICATIONS), ('observations', api.FINAL_FALSE)):
            for key in fields:
                for replacement in (True, 0, None):
                    value = model()
                    (value if section is None else value[section])[key] = replacement
                    with self.subTest(section=section, key=key, replacement=replacement), self.assertRaises(ValueError):
                        api.validate_result(value)

    def test_coherent_substituted_build_cannot_match_the_host_binding(self):
        for key in ('root_commit', 'server_commit', 'bootstrap_commit', 'source_digest',
                    'build_inventory', 'runtime_manifest', 'production', 'fixture'):
            value = model()
            binding = binding_model(value['build'])
            receipt = value['build']['receipt']
            if key in ('build_inventory', 'runtime_manifest'):
                receipt[key]['sha256'] = '0' * 64
            elif key in ('production', 'fixture'):
                name = 'darlingserver' if key == 'production' else 'server-startup-test'
                receipt['binaries'][name]['packaged']['sha256'] = '0' * 64
                value['build']['fixture_binary'] = copy.deepcopy(receipt['binaries']['server-startup-test']['packaged'])
            else:
                receipt[key] = '0' * (64 if key == 'source_digest' else 40)
            value['build']['receipt_file'] = api.reference(api.encoded(receipt))
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.validate_result(value, binding)

    def test_build_keeps_large_original_and_bounded_packaged_stages_distinct(self):
        build = build_model()
        build['receipt']['binaries']['darlingserver']['built']['bytes'] = 64 * 1024**2
        build['receipt_file'] = api.reference(api.encoded(build['receipt']))
        api.validate_build(build, binding_model(build))
        for stage, limit in (('built', 256 * 1024**2), ('packaged', 32 * 1024**2)):
            altered = copy.deepcopy(build)
            altered['receipt']['binaries']['darlingserver'][stage]['bytes'] = limit + 1
            altered['receipt_file'] = api.reference(api.encoded(altered['receipt']))
            with self.subTest(stage=stage), self.assertRaises(ValueError):
                api.validate_build(altered)

    def test_original_child_pidfd_and_native_process_must_agree(self):
        for section, key, replacement in (
                ('initial', 'native_client_pid', 42), ('initial', 'launchd_pid', 42),
                ('ready', 'native_client_pid', 42), ('ready', 'host_pid', 41),
                ('ready', 'startup_process_fds', []), ('ready', 'child_guard_fds', [8]),
                ('owner', 'pidfd_processes', {'7': 41, '8': 42})):
            value = model()
            value[section][key] = replacement
            with self.subTest(section=section, key=key), self.assertRaises(ValueError):
                api.validate_result(value)

    def test_descriptor_roles_cannot_alias_replace_or_hide_extra_handles(self):
        for role, replacement in (('root_fds', [5]), ('root_fd', 6), ('protocol_fds', [6]),
                                  ('startup_directory_fds', [5, 7]), ('namespace_reservation_fds', [12]),
                                  ('server_fds', [9, 10, 11, 3])):
            value = model()
            value['ready'][role] = replacement
            with self.subTest(role=role), self.assertRaises(ValueError):
                api.validate_result(value)
        for change in ('extra', 'missing', 'socket', 'timer', 'namespace'):
            value = model()
            descriptors = value['owner']['descriptors']
            if change == 'extra':
                descriptors['descriptors'].append(14)
            elif change == 'missing':
                descriptors['descriptors'].remove(3)
            elif change == 'namespace':
                descriptors['targets']['13'] = 'anon_inode:[eventfd]'
            else:
                descriptors['targets']['9' if change == 'socket' else '12'] = 'anon_inode:[eventpoll]'
            with self.subTest(change=change), self.assertRaises(ValueError):
                api.validate_result(value)
        value = model()
        value['ready']['namespace_reservation_held'] = False
        with self.assertRaises(ValueError):
            api.validate_result(value)
        value = model()
        value['owner']['namespace_reservation_exclusive'] = False
        with self.assertRaises(ValueError):
            api.validate_result(value)

    def test_empty_legacy_lower_cannot_reexpose_the_private_projection(self):
        for change in ('projected-path', 'nonempty', 'uid', 'gid', 'mode', 'identity',
                       'descriptor-target', 'command-path', 'missing-absence', 'changed-lower'):
            value = model()
            lower, owner = value['legacy_lower'], value['owner']
            lower_argument = value['command'].index('--installed') + 10
            if change == 'projected-path':
                # Refuse even a coherent pathname substitution: the lower must
                # be the separately created empty input, never a payload tree.
                projected = value['fixture']['path'] + '/projected-tree'
                lower['path'] = owner['descriptors']['targets']['5'] = projected
                value['command'][lower_argument] = projected
            elif change == 'nonempty':
                lower['entries'] = ['private']
            elif change in ('uid', 'gid'):
                lower[change] = 1001
            elif change == 'mode':
                lower['mode'] = 0o755
            elif change == 'identity':
                owner['legacy_lower_identity'][1] += 1
            elif change == 'descriptor-target':
                owner['descriptors']['targets']['5'] = '/modeled-projected-tree'
            elif change == 'command-path':
                value['command'][lower_argument] = '/modeled-projected-tree'
            elif change == 'missing-absence':
                del owner['legacy_prefix_has_no_private_payload']
            else:
                value['legacy_lower_unchanged'] = False
            with self.subTest(change=change), self.assertRaises(ValueError):
                api.validate_result(value)

    def test_gc_is_bound_to_selected_digest_and_live_then_retired_owner(self):
        for section in ('live_gc', 'retired_gc'):
            for key in ('selected_unique_retained', 'selected_image_retained', 'image_lock',
                        'remaining_generation_preserved', 'observer_outside_instance', 'digest', 'lock_observations'):
                value = model()
                row = value[section]
                if key == 'digest':
                    row['image_lock']['digest'] = 'b' * 64
                elif key == 'image_lock':
                    row[key]['locked'] = not row[key]['locked']
                elif key == 'lock_observations':
                    row[key][0]['digest'] = 'b' * 64
                else:
                    row[key] = not row[key]
                with self.subTest(section=section, key=key), self.assertRaises(ValueError):
                    api.validate_result(value)
        value = model()
        value['build_images']['images']['a']['digest'] = 'b' * 64
        with self.assertRaises(ValueError):
            api.validate_result(value)

    def test_both_native_clients_and_same_uid_observer_remain_unprivileged(self):
        for section in ('independent_credentials', 'client_credentials'):
            for key in ('uids', 'gids', 'groups', 'no_new_privileges', 'capabilities'):
                value = model()
                credentials = value['owner'][section]
                credentials[key] = ({'effective': 1} if key == 'capabilities' else
                    0 if key == 'no_new_privileges' else [0])
                with self.subTest(section=section, key=key), self.assertRaises(ValueError):
                    api.validate_result(value)
        for key in ('direct_tree', 'direct_payload', 'broker_root_fd', 'broker_proc_root'):
            for code in (0, errno.ENOENT, None):
                value = model()
                value['owner']['same_uid_sibling']['observations']['denials'][key] = code
                with self.subTest(key=key, code=code), self.assertRaises(ValueError):
                    api.validate_result(value)

    def test_every_cleanup_claim_and_exact_child_retirement_is_required(self):
        for key in ('all_children_reaped', 'namespace_retired', 'root_fixture_removed', 'prefix_fixture_removed',
                    'outside_mountpoint_empty', 'outer_mounts_unchanged', 'executables_unchanged',
                    'supervisor_teardown_observed'):
            value = model()
            value[key] = False
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.validate_result(value)
        for key, replacement in (('returncode', 0), ('parent_reaped', False), ('terminal_stdout_empty', False),
                                 ('stdout_records', 2), ('launchd', {'pid': 42, 'reaped': True,
                                     'adopted_by_observer': False, 'returncode': None})):
            value = model()
            value['terminal'][key] = replacement
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.validate_result(value)
        value = model()
        value['prefix_cleanup']['exact_root_retired'] = False
        with self.assertRaises(ValueError):
            api.validate_result(value)


class SelectedForkChannelTests(unittest.TestCase):
    def test_fresh_typed_pairs_and_one_shot_retirement(self):
        channels = api.SelectedForkChannels()
        try:
            children = channels.child_endpoints
            self.assertEqual(len({s.fileno() for s in children}), 2)
            self.assertTrue(all(s.getsockopt(socket.SOL_SOCKET, socket.SO_PASSCRED) == 1
                                and s.getsockopt(socket.SOL_SOCKET, socket.SO_TYPE) == socket.SOCK_SEQPACKET
                                and not s.get_inheritable() for s in children))
            self.assertNotEqual(channels.initial[0].fileno(), channels.replacement[0].fileno())
            channels.retire_child_endpoints()
            self.assertTrue(all(s.fileno() == -1 for s in children))
            self.assertTrue(all(s.fileno() >= 0 for s in (channels.initial[0], channels.replacement[0])))
        finally:
            channels.close()


if __name__ == '__main__':
    unittest.main()
