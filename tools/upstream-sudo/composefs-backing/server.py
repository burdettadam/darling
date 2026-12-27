#!/usr/bin/env python3
"""Bounded native Server/registered Process proof, composed into authority.py.

The ELF fixture executes the actual Server constructor and loop with generated
RPC wrappers. It retains internal filesystem observations and exercises the
authenticated read-only descriptor transport on actual registered objects.
It does not execute launchd, a Mach-O guest,
public Darwin filesystem syscalls, or the production main executable.
"""
import array
from contextlib import ExitStack, contextmanager, nullcontext
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import select
import signal
import socket
import stat
import struct
import subprocess
import tempfile
from types import SimpleNamespace


HERE = Path(__file__).resolve().parent


def load(name, path):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


startup = load('composefs_actual_server_startup', HERE / 'startup.py')
backing, native, shared = startup.backing, startup.native, startup.shared
require, encoded, sha256 = backing.require, backing.encoded, backing.sha256
MAX_RESULT = 28 * 1024
MAX_RECEIPT = 16 * 1024
MAX_BINARY = 32 * 1024**2
QUALIFICATIONS = {**backing.UNQUALIFIED, 'production_startup': False,
                  'launchd_executed': False, 'public_guest_syscalls': False,
                  'production_main_executed': False}
OBSERVATIONS = ('actual_server_constructor', 'actual_server_loop', 'actual_dtape_runtime',
                'generated_rpc_checkin', 'kernel_authenticated_client', 'actual_process_thread',
                'generated_rpc_credentials', 'private_mode_denial', 'retained_description_read',
                'repeat_checkin_preserved_state', 'foreign_native_process_refused', 'saved_id_restore',
                'native_backing_access_denied', 'internal_filesystem_observer', 'client_reaped',
                'registries_retired', 'server_teardown_by_supervisor')
FINAL_FALSE = ('production_startup', 'runtime_admitted', 'darwin_guest_qualified', 'launchd_qualified')
READONLY_PROTOCOL = {'format': 5, 'protocol_version': 1, 'path_maximum': 4095,
                     'read_limit': 4096, 'capabilities': 131071}
HISTORICAL_READONLY_PROTOCOL = {**READONLY_PROTOCOL, 'format': 4, 'capabilities': 65535}
READONLY_OPEN_POLICY_OBSERVATIONS = ('generated_explicit_open_policy',
    'final_symlink_refusal', 'prefix_symlink_traversal',
    'open_policy_failure_outputs_preserved', 'native_adapter_open_policy')
READONLY_STAT_OBSERVATIONS = ('authenticated_regular_stat', 'protected_selection_reporting',
    'backing_observation_stat_fields', 'stat_query_preserves_description', 'authenticated_path_dispatch',
    'authenticated_cwd_path_stat')
READONLY_ADAPTER_OBSERVATIONS = ('native_dormant_adapter_chain',
    'adapter_pinned_native_fallback', 'adapter_terminal_refusal')
READONLY_MEMORY_OBSERVATIONS = ('native_counted_positional_delivery',
    'native_partial_delivery_preserves_cursor', 'native_guest_memory_refusals')
NATIVE_PIPE_OBSERVATIONS = ('generated_native_pipe_create', 'owned_native_pipe_classification',
    'native_pipe_alias_and_reuse', 'native_pipe_endpoint_semantics',
    'native_pipe_foreign_refused', 'native_pipe_process_retirement')
READONLY_OBSERVATIONS = ('generated_status_open_read_at', 'recorded_metadata', 'inert_writer_only',
    'bounded_positional_bytes', 'failure_outputs_preserved', 'native_dup_close_lifetime',
    'descriptor_reuse_refused', 'wrong_kernel_objects_refused', 'queued_writer_retained',
    'last_close_reader_retired', 'foreign_process_refused', 'credential_drop_retained_read',
    'repeat_checkin_retained_lease', 'saved_id_fresh_open', 'native_and_macho_exec_refused',
    'exec_refusal_preserved_lease', 'process_death_revoked',
    'generated_read_seek_describe_set_flags', 'sequential_bytes_and_shared_cursor',
    'positional_read_preserved_cursor', 'seek_bounds_and_output_preserved',
    'recorded_description_metadata', 'shared_status_flags', 'native_descriptor_classification',
    'unknown_fifo_terminal_refusal', 'classification_reuse_and_alias',
    'rejected_operations_preserve_state') + READONLY_ADAPTER_OBSERVATIONS + \
    READONLY_MEMORY_OBSERVATIONS + NATIVE_PIPE_OBSERVATIONS + READONLY_OPEN_POLICY_OBSERVATIONS + \
    READONLY_STAT_OBSERVATIONS
READONLY_UNQUALIFIED = ('public_darwin_fd_abi', 'public_sequential_read_qualified',
                       'public_guest_memory_delivery', 'public_native_pipe_abi', 'fork_exec_inheritance')
COUNTED_READ_OBSERVATIONS = ('actual_worker_delivery', 'exact_target_retained',
    'shared_cursor_counted', 'zero_request_preserved', 'source_eof_preserved',
    'fault_before_delivery_preserved', 'short_delivery_counted',
    'supervisor_owner_handoff', 'owner_channel_retired', 'retained_owner_retired')
COUNTED_READ_UNQUALIFIED = ('runtime_qualified', 'public_sequential_read_qualified',
                           'general_mapping_qualified')
MEMORY_OWNER_FRAME = struct.Struct('<IiQQ')
PAIRED_MEMORY_HEADER = struct.Struct('<II')
MEMORY_OWNER_CREDENTIALS = struct.Struct('=iii')
STANDARD_SLOT_REQUEST = struct.Struct('<IiQQQII')
STANDARD_SLOT_ROW = struct.Struct('<IIIIQQQ')
STANDARD_SLOT_FIELDS = ('present', 'descriptor_flags', 'status_flags', 'mode', 'device', 'inode', 'rdev')


def _native_descriptor_flags(raw):
    values = re.findall(r'^flags:\s+([0-7]+)$', raw, re.M)
    require(len(values) == 1, 'native descriptor flags are absent or repeated')
    value = int(values[0], 8)
    require(0 <= value < 2**32, 'native descriptor flags exceed the fixed observation width')
    return value


def validate_standard_slot_rows(rows):
    require(isinstance(rows, list) and len(rows) == 3, 'standard slot observation requires exactly three rows')
    for row in rows:
        require(isinstance(row, dict) and set(row) == set(STANDARD_SLOT_FIELDS) and
                all(type(row[key]) is int for key in STANDARD_SLOT_FIELDS) and
                row['present'] in (0, 1) and row['descriptor_flags'] in (0, 1) and
                all(0 <= row[key] < 2**32 for key in STANDARD_SLOT_FIELDS[:4]) and
                all(0 <= row[key] < 2**64 for key in STANDARD_SLOT_FIELDS[4:]) and
                row['status_flags'] < 2**31 and
                not row['status_flags'] & os.O_CLOEXEC and
                (row['present'] == 1 or not any(row.values())),
                'standard slot observation has noncanonical numeric metadata')
    return rows


def native_standard_slot_observation(directory):
    """Sample fixed slots without opening endpoints or claiming table quiescence."""
    rows = []
    for slot in range(3):
        def metadata():
            try:
                value = os.stat('fd/' + str(slot), dir_fd=directory)
            except FileNotFoundError:
                return None
            return value.st_mode, value.st_dev, value.st_ino, value.st_rdev

        def flags():
            try:
                raw = FixtureMemoryOwner._text(directory, 'fdinfo/' + str(slot))
            except FileNotFoundError:
                return None
            return _native_descriptor_flags(raw)

        before, first_flags = metadata(), flags()
        after, last_flags = metadata(), flags()
        if None in (before, first_flags, after, last_flags):
            require(before is first_flags is after is last_flags is None,
                    'standard slot disappeared or changed while it was observed')
            rows.append(dict.fromkeys(STANDARD_SLOT_FIELDS, 0))
            continue
        require(before == after and first_flags == last_flags,
                'standard slot metadata changed while it was observed')
        mode, device, inode, rdev = before
        rows.append({'present': 1, 'descriptor_flags': int(bool(first_flags & os.O_CLOEXEC)),
            'status_flags': first_flags & ~os.O_CLOEXEC, 'mode': mode,
            'device': device, 'inode': inode, 'rdev': rdev})
    return validate_standard_slot_rows(rows)


class FixtureMemoryOwner:
    """One exact held-child capture by the existing trusted fixture supervisor.

    The pre-private-proc reference stays in this supervisor. Only the resulting
    write-only memory owner crosses the typed, one-shot channel. This helper is
    not a general capture service or a production Process import interface.
    """
    def __init__(self, proc_root, uid, gid):
        require(type(proc_root) is int and proc_root > 2 and uid == gid == 1001,
                'fixture memory capture requires its existing supervisor context')
        self.proc_root, self.uid, self.gid = proc_root, uid, gid
        self.parent, self.child = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET | socket.SOCK_CLOEXEC)
        for endpoint in (self.parent, self.child):
            endpoint.setsockopt(socket.SOL_SOCKET, socket.SO_PASSCRED, 1)
        self.identity = self.child.fileno(), os.fstat(self.child.fileno()).st_ino
        self.used = False
        self.proof = None
        self._native_exec_observer = None

    @staticmethod
    def _text(directory, name):
        descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=directory)
        with os.fdopen(descriptor, 'rb') as source:
            raw = source.read(16385)
        require(len(raw) <= 16384, 'fixture memory process observation exceeds its bound')
        return raw.decode('ascii')

    def _pidfd_identity(self, descriptor):
        value = dict(line.split(':', 1) for line in self._text(
            self.proc_root, 'self/fdinfo/' + str(descriptor)).splitlines() if ':' in line)
        outer = int(value.get('Pid', '-1'))
        namespace = [int(item) for item in value.get('NSpid', '').split()]
        require(outer > 1 and len(namespace) >= 2 and namespace[0] == outer,
                'fixture memory pidfd has no live outer-namespace identity')
        return outer, namespace

    def _receive_request(self, actor, *, allow_eof=False, standard_slots=False):
        ready = startup.wait_native_readable(actor, [self.parent, actor.pidfd, actor.launchd_pidfd], 40)
        require(self.parent in ready and (allow_eof or
                (actor.pidfd not in ready and actor.launchd_pidfd not in ready)),
                'fixture memory request timed out or its original process retired')
        memory_size = MEMORY_OWNER_FRAME.size + (PAIRED_MEMORY_HEADER.size if getattr(self, '_paired_memory', False) else 0)
        sizes = (memory_size, STANDARD_SLOT_REQUEST.size) if standard_slots else (memory_size,)
        frame, control, flags, unused = self.parent.recvmsg(max(sizes),
            socket.CMSG_SPACE(MEMORY_OWNER_CREDENTIALS.size) + socket.CMSG_SPACE(4 * array.array('i').itemsize),
            socket.MSG_CMSG_CLOEXEC)
        credentials, unexpected, descriptors = [], False, 0
        for level, kind, payload in control:
            if level == socket.SOL_SOCKET and kind == socket.SCM_RIGHTS:
                received = array.array('i')
                received.frombytes(payload[:len(payload) - len(payload) % received.itemsize])
                descriptors += len(received)
                for descriptor in received:
                    os.close(descriptor)
                unexpected = True
            elif level == socket.SOL_SOCKET and kind == socket.SCM_CREDENTIALS and len(payload) == MEMORY_OWNER_CREDENTIALS.size:
                credentials.append(MEMORY_OWNER_CREDENTIALS.unpack(payload))
            else:
                unexpected = True
        # Linux echoes MSG_CMSG_CLOEXEC in recvmsg's output flags, including
        # peer-close EOF. It is the only accepted flag on an otherwise empty,
        # control-free EOF; a zero-length packet still carries credentials.
        if allow_eof and not frame and not control and not (flags & ~socket.MSG_CMSG_CLOEXEC):
            return None
        require(not unexpected and not flags & (socket.MSG_TRUNC | socket.MSG_CTRUNC) and
                len(frame) in sizes and
                credentials == [(actor.pid, self.uid, self.gid)],
                'fixture memory request has invalid framing, descriptors or sender credentials; '
                f'frame_bytes={len(frame)}, control_records={len(control)}, '
                f'credential_records={len(credentials)}, descriptors={descriptors}, '
                f'flags={flags:#x}, empty={not frame}')
        require(actor.pidfd not in ready and actor.launchd_pidfd not in ready,
                'fixture memory request outlived its original process')
        return frame

    def _request(self, actor):
        frame = self._receive_request(actor)
        version, child, identity, sequence = self._decode_memory_frame(frame)
        require(version == 1 and child == actor.launchd_pid and identity > 0 and sequence == 0,
                'fixture memory request does not name the independently retained original child')
        return frame, {'format': version, 'child_pid': child,
                       'process_identity': identity, 'image_sequence': sequence}

    def _decode_memory_frame(self, frame):
        if getattr(self, '_paired_memory', False):
            require(len(frame) == PAIRED_MEMORY_HEADER.size + MEMORY_OWNER_FRAME.size and
                    PAIRED_MEMORY_HEADER.unpack_from(frame) == (5, 3),
                    'paired image capture requires its exact independently selected envelope')
            frame = frame[PAIRED_MEMORY_HEADER.size:]
        require(len(frame) == MEMORY_OWNER_FRAME.size, 'memory capture frame has invalid size')
        return MEMORY_OWNER_FRAME.unpack(frame)

    def capture(self, actor):
        require(not self.used and actor.launchd_pidfd is not None,
                'fixture memory owner is one-shot and requires an observed original child')
        self.used = True
        memory = directory = None
        try:
            frame, request = self._request(actor)
            private_readonly = bool(os.statvfs('/proc').f_flag & os.ST_RDONLY)
            require(os.getpid() == 1 and private_readonly,
                    'fixture memory capture left its selected readonly supervisor namespace')
            require(not select.select([actor.pidfd, actor.launchd_pidfd], [], [], 0)[0],
                    'fixture memory target retired before capture')
            status = native.host_status(actor.launchd_pid)
            require(int(status['PPid']) == actor.pid and
                    status['NSpid'].split() == [str(actor.launchd_pid), '1'],
                    'fixture memory target is not the held original actor child')
            ordinary_credentials = startup.ordinary_credentials(actor.launchd_pid, self.uid, self.gid)
            outer_child, child_namespaces = self._pidfd_identity(actor.launchd_pidfd)
            outer_actor, actor_namespaces = self._pidfd_identity(actor.pidfd)
            require(child_namespaces[1:] == [actor.launchd_pid, 1] and
                    actor_namespaces[1:] == [actor.pid], 'fixture memory pidfd namespace translation differs')
            directory = os.open(str(outer_child), native.DIRECTORY, dir_fd=self.proc_root)
            before = dict(line.split(':', 1) for line in self._text(directory, 'status').splitlines() if ':' in line)
            require(int(before['Pid']) == outer_child and int(before['PPid']) == outer_actor and
                    [int(item) for item in before['NSpid'].split()] == child_namespaces,
                    'fixture memory outer process directory differs from its exact pidfd')
            image_before = os.stat('exe', dir_fd=directory)
            memory = os.open('mem', os.O_WRONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=directory)
            identity = os.fstat(memory)
            require(stat.S_ISREG(identity.st_mode) and
                    fcntl.fcntl(memory, fcntl.F_GETFL) & os.O_ACCMODE == os.O_WRONLY and
                    fcntl.fcntl(memory, fcntl.F_GETFD) & fcntl.FD_CLOEXEC,
                    'fixture memory capture did not produce the exact write-only owner')
            image_after = os.stat('exe', dir_fd=directory)
            require(shared.identity(image_before) == shared.identity(image_after) and
                    not select.select([actor.pidfd, actor.launchd_pidfd], [], [], 0)[0] and
                    int(native.host_status(actor.launchd_pid)['PPid']) == actor.pid,
                    'fixture memory original child or held image changed during capture')
            require(self.parent.sendmsg([frame], [(socket.SOL_SOCKET, socket.SCM_RIGHTS,
                    array.array('i', [memory]).tobytes())]) == len(frame),
                    'fixture memory owner response was not delivered in one complete message')
            self.proof = {'format': 1, 'scope': 'fixture-anonymous', 'supervisor_pid': os.getpid(),
                'actor_pid': actor.pid, 'child_pid': actor.launchd_pid,
                'channel_fd': self.identity[0], 'channel_inode': self.identity[1],
                'request': request, 'request_credentials': {'pid': actor.pid, 'uid': self.uid, 'gid': self.gid},
                'outer_actor_pid': outer_actor, 'outer_child_pid': outer_child,
                'child_native_ids': ordinary_credentials['uids'],
                'memory_identity': list(shared.identity(identity)), 'memory_access': 'write-only',
                'original_child_pidfd_bound': True, 'held_image_unchanged': True,
                'private_proc_readonly': private_readonly,
                'one_response_sent': True, 'supervisor_memory_retired': False,
                'supervisor_channel_retired': False, 'actor_channel_retired': False,
                'actor_memory_retired': False}
            return self.proof
        finally:
            if memory is not None:
                os.close(memory)
            if directory is not None:
                os.close(directory)
            self.parent.close()
            if self.proof is not None:
                self.proof.update(supervisor_memory_retired=True, supervisor_channel_retired=True)

    def observe_retirement(self, actor):
        require(self.proof is not None, 'fixture memory owner has no completed handoff')
        target = f'socket:[{self.identity[1]}]'
        retained = self.proof['memory_identity']
        for entry in (Path('/proc') / str(actor.pid) / 'fd').iterdir():
            try:
                require(os.readlink(entry) != target and list(shared.identity(entry.stat())) != retained,
                        'actual Server retained its one-shot channel or completed memory owner')
            except FileNotFoundError:
                continue
        self.proof.update(actor_channel_retired=True, actor_memory_retired=True)

    def close(self):
        try:
            self.parent.close()
        finally:
            self.child.close()


class SelectedForkChannels:
    """One unused pair of supervisor endpoints for a selected guest child.

    Provision before actor launch. The actor receives only child endpoints;
    the supervisor retains service endpoints until an observed child binds
    them. Channel creation alone never authorizes a capture or publication.
    """
    def __init__(self):
        self.initial = self._pair()
        try:
            self.replacement = self._pair()
        except BaseException:
            for endpoint in self.initial:
                endpoint.close()
            raise
        first = os.fstat(self.initial[1].fileno())
        second = os.fstat(self.replacement[1].fileno())
        require((first.st_dev, first.st_ino) != (second.st_dev, second.st_ino),
                'selected fork channels must be distinct')

    @staticmethod
    def _pair():
        pair = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET | socket.SOCK_CLOEXEC)
        for endpoint in pair:
            endpoint.setsockopt(socket.SOL_SOCKET, socket.SO_PASSCRED, 1)
        return pair

    @property
    def child_endpoints(self):
        return self.initial[1], self.replacement[1]

    def retire_child_endpoints(self):
        self.initial[1].close()
        self.replacement[1].close()

    def close(self):
        for endpoint in self.initial + self.replacement:
            endpoint.close()

    def serve_initial(self, actor, proc_root, uid, gid, source, expected, *, retain_child=False):
        owner = SelectedForkInitialMemoryOwner(proc_root, uid, gid, source, expected,
                                                self.initial[0], retain_child=retain_child)
        actor.selector.register(owner.parent, startup.selectors.EVENT_READ, owner)
        return owner

    def serve_replacement(self, actor, initial_owner, proc_root, uid, gid, source, expected):
        require(initial_owner.child_pidfd is not None and initial_owner.proof is not None,
                'selected replacement requires a retained, captured fork child')
        owner = SelectedForkReplacementImageMemoryOwner(proc_root, uid, gid, source, expected,
                                                         self.replacement[0], initial_owner, actor)
        actor.serve_selected_memory_replacements(owner, initial_owner.proof)
        return owner


class InitialImageMemoryOwner(FixtureMemoryOwner):
    """One source-bound post-exec initial image held at first native check-in."""
    def __init__(self, proc_root, uid, gid, source, expected, *, paired_memory=False):
        require(type(paired_memory) is bool, 'invalid trusted paired memory selection')
        self._paired_memory = paired_memory
        self.read_captures = []
        super().__init__(proc_root, uid, gid)
        self.source_fd = None
        try:
            self.source_fd = os.open(source, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
            state = os.fstat(self.source_fd)
            require(stat.S_ISREG(state.st_mode) and state.st_uid == state.st_gid == 0 and
                    state.st_mode & 0o111 and not state.st_mode & 0o7022 and
                    self.descriptor_reference(self.source_fd) == expected,
                    'initial memory source is not the independently bound root-owned loader')
            self.source_identity = list(shared.identity(state))
            self.source_reference = dict(expected)
            self.source_mode = stat.S_IMODE(state.st_mode)
        except BaseException:
            self.close()
            raise

    @staticmethod
    def descriptor_reference(descriptor):
        state = os.fstat(descriptor)
        require(stat.S_ISREG(state.st_mode) and 0 < state.st_size <= MAX_BINARY,
                'initial executable source exceeds its regular-file bound')
        digest, offset = hashlib.sha256(), 0
        while offset < state.st_size:
            block = os.pread(descriptor, min(1024 * 1024, state.st_size - offset), offset)
            require(block, 'initial executable source shortened')
            digest.update(block)
            offset += len(block)
        after = os.fstat(descriptor)
        require(shared.identity(state) == shared.identity(after) and state.st_size == after.st_size and
                state.st_mtime_ns == after.st_mtime_ns and not os.pread(descriptor, 1, offset),
                'initial executable source changed during observation')
        return {'bytes': offset, 'sha256': digest.hexdigest()}

    @staticmethod
    def validate_boot_configuration(raw):
        require(isinstance(raw, str) and len(raw) <= 16384 and
                [item for item in raw.split() if item.split('=', 1)[0].replace('-', '_') ==
                    'proc_mem.force_override'] ==
                    ['proc_mem.force_override=never'],
                'initial image memory requires the explicit no-force VM configuration')

    def _observe_channel_retirement(self, actor):
        # A refused child image may exit after reply; the live Server must
        # close this endpoint even when its old numeric FD has been reused.
        ready = startup.wait_native_readable(actor, [self.parent, actor.pidfd], 10)
        require(self.parent in ready and actor.pidfd not in ready,
                'initial image owner channel did not retire before its Server')
        frame, control, flags, unused = self.parent.recvmsg(1,
            socket.CMSG_SPACE(4 * array.array('i').itemsize) + socket.CMSG_SPACE(MEMORY_OWNER_CREDENTIALS.size),
            socket.MSG_CMSG_CLOEXEC)
        for level, kind, payload in control:
            if level == socket.SOL_SOCKET and kind == socket.SCM_RIGHTS:
                received = array.array('i')
                received.frombytes(payload[:len(payload) - len(payload) % received.itemsize])
                for descriptor in received:
                    os.close(descriptor)
        require(frame == b'' and not control and not flags & (socket.MSG_TRUNC | socket.MSG_CTRUNC),
                'initial image owner channel did not end with exact EOF')

    @contextmanager
    def _bound_image_directory(self, actor):
        """Retain the exact live child/source join around one bounded operation."""
        require(actor.launchd_pidfd is not None and self.source_fd is not None,
                'image memory requires its retained source and original child')
        directory = executable = None
        try:
            self.validate_boot_configuration(Path('/proc/cmdline').read_text())
            private_readonly = bool(os.statvfs('/proc').f_flag & os.ST_RDONLY)
            require(os.getpid() == 1 and private_readonly,
                    'initial memory capture left its selected readonly supervisor namespace')
            require(not select.select([actor.pidfd, actor.launchd_pidfd], [], [], 0)[0],
                    'initial memory target retired before capture')
            status = native.host_status(actor.launchd_pid)
            expected_parent = getattr(actor, 'memory_parent_pid', actor.pid)
            expected_namespace = getattr(actor, 'memory_namespace', [actor.launchd_pid, 1])
            require(int(status['PPid']) == expected_parent and
                    [int(item) for item in status['NSpid'].split()] == expected_namespace,
                    'initial memory target is not the held original actor child')
            ordinary_credentials = startup.ordinary_credentials(actor.launchd_pid, self.uid, self.gid)
            outer_child, child_namespaces = self._pidfd_identity(actor.launchd_pidfd)
            outer_actor, actor_namespaces = self._pidfd_identity(actor.pidfd)
            require(child_namespaces[1:] == expected_namespace and actor_namespaces[1:] == [actor.pid],
                    'initial memory pidfd namespace translation differs')
            directory = os.open(str(outer_child), native.DIRECTORY, dir_fd=self.proc_root)
            before = dict(line.split(':', 1) for line in self._text(directory, 'status').splitlines() if ':' in line)
            expected_outer_parent = getattr(actor, 'memory_outer_parent_pid', outer_actor)
            require(int(before['Pid']) == outer_child and int(before['PPid']) == expected_outer_parent and
                    [int(item) for item in before['NSpid'].split()] == child_namespaces,
                    'initial memory outer process directory differs from its exact pidfd')
            executable = os.open('exe', os.O_RDONLY | os.O_CLOEXEC, dir_fd=directory)
            image_before = os.fstat(executable)
            require(list(shared.identity(image_before)) == self.source_identity and
                    list(shared.identity(os.fstat(self.source_fd))) == self.source_identity and
                    self.descriptor_reference(executable) == self.source_reference ==
                        self.descriptor_reference(self.source_fd),
                    'initial child has not executed the independently retained source-bound mldr')
            yield directory, outer_actor, outer_child, ordinary_credentials, private_readonly
            require(shared.identity(image_before) == shared.identity(os.stat('exe', dir_fd=directory)) and
                    not select.select([actor.pidfd, actor.launchd_pidfd], [], [], 0)[0] and
                    int(native.host_status(actor.launchd_pid)['PPid']) == expected_parent,
                    'initial original child or held image changed during capture')
        finally:
            for descriptor in (directory, executable):
                if descriptor is not None:
                    os.close(descriptor)

    def _open_image_memory(self, actor):
        """Open one current image through the original child and retained loader."""
        memory = read_memory = None
        try:
            with self._bound_image_directory(actor) as selected:
                directory, outer_actor, outer_child, credentials, private_readonly = selected
                memory = os.open('mem', os.O_WRONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=directory)
                identity = os.fstat(memory)
                require(stat.S_ISREG(identity.st_mode) and
                        fcntl.fcntl(memory, fcntl.F_GETFL) & os.O_ACCMODE == os.O_WRONLY and
                        fcntl.fcntl(memory, fcntl.F_GETFD) & fcntl.FD_CLOEXEC,
                        'initial memory capture did not produce the exact write-only owner')
                if self._paired_memory:
                    read_memory = os.open('mem', os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=directory)
                    read_state = os.fstat(read_memory)
                    require(stat.S_ISREG(read_state.st_mode) and
                            shared.identity(read_state) == shared.identity(identity) and
                            fcntl.fcntl(read_memory, fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY and
                            fcntl.fcntl(read_memory, fcntl.F_GETFD) & fcntl.FD_CLOEXEC,
                            'paired memory capture did not produce the separate read-only owner')
            result = (memory, outer_actor, outer_child, credentials, identity, private_readonly, read_memory)
            memory = read_memory = None
            return result
        finally:
            with ExitStack() as release:
                if memory is not None:
                    release.callback(os.close, memory)
                if read_memory is not None:
                    release.callback(os.close, read_memory)

    def bind_native_exec_observer(self, actor, observer):
        require(self._native_exec_observer is None and observer is actor._native_exec_observer and
                observer.active and observer.child_pid == actor.launchd_pid and observer.actor_pid == actor.pid and
                tuple(self.source_identity) == observer.source_identity and
                self.source_reference == observer.source_executable and not self.used,
                'image memory observer differs from its selected actor and retained source')
        self._native_exec_observer = observer

    def _capture_image_memory(self, actor, binding):
        observer = self._native_exec_observer
        require(not self._paired_memory or observer is not None,
                'paired fixture capture requires an independently held native generation')
        if observer is None:
            return self._open_image_memory(actor)
        require(observer is actor._native_exec_observer, 'native memory observer owner changed')
        result = None
        try:
            with observer.held_sample():
                reservation = observer.begin_capture(binding)
                result = self._open_image_memory(actor)
                observer.finish_capture(reservation, shared.identity(result[4]))
        except BaseException:
            if result is not None:
                with ExitStack() as release:
                    release.callback(os.close, result[0])
                    if result[6] is not None:
                        release.callback(os.close, result[6])
            raise
        return result

    def capture(self, actor):
        require(not self.used and actor.launchd_pidfd is not None and self.source_fd is not None,
                'initial image memory requires its retained source and original child')
        self.used = True
        memory = read_memory = None
        try:
            frame, request = self._request(actor)
            memory, outer_actor, outer_child, ordinary_credentials, identity, private_readonly, read_memory = \
                self._capture_image_memory(actor, request)
            rights = [memory] if read_memory is None else [memory, read_memory]
            require(self.parent.sendmsg([frame], [(socket.SOL_SOCKET, socket.SCM_RIGHTS,
                    array.array('i', rights).tobytes())]) == len(frame),
                    'initial memory owner response was not delivered in one complete message')
            if read_memory is not None:
                self.read_captures.append(dict(request=request, memory_identity=list(shared.identity(os.fstat(read_memory))),
                                               memory_access='read-only', held_native_generation=True))
            self._observe_channel_retirement(actor)
            self.proof = self._capture_proof(actor, request, outer_actor, outer_child,
                                             ordinary_credentials, identity, private_readonly)
            return self.proof
        finally:
            with ExitStack() as release:
                release.callback(self.parent.close)
                release.callback(self._close_source)
                if memory is not None:
                    release.callback(os.close, memory)
                if read_memory is not None:
                    release.callback(os.close, read_memory)
            if self.proof is not None:
                self.proof.update(supervisor_memory_retired=True, supervisor_source_retired=True,
                                  supervisor_channel_retired=True)

    def _capture_proof(self, actor, request, outer_actor, outer_child, credentials, memory, private_readonly):
        return {'format': 1, 'scope': 'initial-selected-image', 'supervisor_pid': os.getpid(),
            'actor_pid': actor.pid, 'child_pid': actor.launchd_pid,
            'channel_fd': self.identity[0], 'channel_inode': self.identity[1],
            'request': request, 'request_credentials': {'pid': actor.pid, 'uid': self.uid, 'gid': self.gid},
            'outer_actor_pid': outer_actor, 'outer_child_pid': outer_child,
            'child_native_ids': credentials['uids'],
            'memory_identity': list(shared.identity(memory)), 'memory_access': 'write-only',
            'source_identity': self.source_identity, 'source_executable': self.source_reference,
            'source_uid': 0, 'source_gid': 0, 'source_mode': self.source_mode,
            'source_retained_before_launch': True, 'post_exec_source_matched': True,
            'force_override_never': True, 'original_child_pidfd_bound': True,
            'held_image_unchanged': True, 'private_proc_readonly': private_readonly,
            'one_response_sent': True, 'supervisor_memory_retired': False,
            'supervisor_source_retired': False, 'supervisor_channel_retired': False,
            'actor_channel_eof': True, 'actor_memory_retired': False}

    def observe_retirement(self, actor):
        require(self.proof is not None, 'initial memory owner has no completed handoff')
        retained = self.proof['memory_identity']
        for entry in (Path('/proc') / str(actor.pid) / 'fd').iterdir():
            try:
                require(list(shared.identity(entry.stat())) != retained,
                        'actual Server retained the completed initial image memory owner')
            except FileNotFoundError:
                continue
        self.proof['actor_memory_retired'] = True

    def _close_source(self):
        if self.source_fd is not None:
            # Final cleanup must not retry a numeric descriptor after a close error.
            descriptor, self.source_fd = self.source_fd, None
            os.close(descriptor)

    def close(self):
        try:
            super().close()
        finally:
            self._close_source()


class SelectedForkInitialMemoryOwner(InitialImageMemoryOwner):
    """One selected fork child, bound by its typed request and live ancestry."""
    _selected_fork_initial = True

    def __init__(self, proc_root, uid, gid, source, expected, endpoint, *, retain_child=False):
        require(type(retain_child) is bool, 'selected child retention must be explicit')
        self._retain_child = retain_child
        self.child_pid = None
        self.child_pidfd = None
        self.parent_pid = None
        self.parent_pidfd = None
        self.outer_parent_pid = None
        self.namespace = None
        self.process_identity = None
        super().__init__(proc_root, uid, gid, source, expected)
        unused_parent, unused_child = self.parent, self.child
        self.parent = endpoint
        self.child = None
        self.identity = endpoint.fileno(), os.fstat(endpoint.fileno()).st_ino
        unused_parent.close()
        unused_child.close()

    def dispatch(self, actor):
        # Peek only to discover the candidate. The inherited capture path
        # consumes and authenticates the exact frame and peer credentials.
        frame = self.parent.recv(MEMORY_OWNER_FRAME.size, socket.MSG_PEEK)
        if not frame:
            self.close()
            return None
        require(len(frame) == MEMORY_OWNER_FRAME.size,
                'selected fork initial request has invalid size')
        version, child, identity, sequence = MEMORY_OWNER_FRAME.unpack(frame)
        require(version == 1 and child > 1 and child != actor.launchd_pid and
                0 < identity < (1 << 64) - 1 and sequence == 0,
                'selected fork initial request has invalid child binding')
        child_pidfd = parent_pidfd = None
        try:
            child_pidfd = os.pidfd_open(child)
            status = native.host_status(child)
            namespace = [int(item) for item in status['NSpid'].split()]
            parent = int(status['PPid'])
            require(len(namespace) == 2 and namespace[0] == child and namespace[1] > 1 and
                    parent > 1 and parent != actor.pid,
                    'selected fork child is outside the held launchd namespace')
            parent_pidfd = os.pidfd_open(parent)
            ancestor = parent
            for _ in range(64):
                if ancestor == actor.launchd_pid:
                    break
                ancestor = int(native.host_status(ancestor)['PPid'])
                require(ancestor > 1, 'selected fork child has no held launchd ancestor')
            require(ancestor == actor.launchd_pid and
                    not select.select([actor.pidfd, actor.launchd_pidfd, child_pidfd, parent_pidfd], [], [], 0)[0],
                    'selected fork child ancestry is not live and held')
            outer_parent, parent_namespaces = self._pidfd_identity(parent_pidfd)
            require(parent_namespaces[1] == parent and
                    int(native.host_status(child)['PPid']) == parent,
                    'selected fork child parent changed before capture')
            bound = SimpleNamespace(pid=actor.pid, pidfd=actor.pidfd, launchd_pid=child,
                                    launchd_pidfd=child_pidfd, _native_exec_observer=None,
                                    memory_parent_pid=parent,
                                    memory_outer_parent_pid=outer_parent,
                                    memory_namespace=namespace)
            self.proof = self.capture(bound)
            self.proof['scope'] = 'selected-fork-initial-image'
            self.proof['held_launchd_ancestor'] = actor.launchd_pid
            if self._retain_child:
                request = self.proof['request']
                require(request['child_pid'] == child and request['process_identity'] == identity and
                        request['image_sequence'] == 0 and
                        not select.select([child_pidfd, actor.launchd_pidfd], [], [], 0)[0],
                        'selected child changed before retention')
                self.child_pid, self.child_pidfd = child, child_pidfd
                self.process_identity = identity
                self.parent_pid, self.parent_pidfd = parent, parent_pidfd
                self.outer_parent_pid, self.namespace = outer_parent, namespace
                child_pidfd = None
                parent_pidfd = None
            return self.proof
        finally:
            if parent_pidfd is not None:
                os.close(parent_pidfd)
            if child_pidfd is not None:
                os.close(child_pidfd)

    def close(self):
        try:
            self.parent.close()
        finally:
            try:
                if self.child_pidfd is not None:
                    os.close(self.child_pidfd)
                    self.child_pidfd = None
                if self.parent_pidfd is not None:
                    os.close(self.parent_pidfd)
                    self.parent_pidfd = None
            finally:
                self._close_source()


class ReplacementImageMemoryOwner(InitialImageMemoryOwner):
    """Optional repeated capture for the same held child after managed exec.

    This has its own native channel and source pin. The initial format-1
    channel still closes after its single response. Each format-2 response
    opens a fresh memory owner while the replacement loader waits for check-in.
    """
    def __init__(self, proc_root, uid, gid, source, expected, *, observe_standard_descriptors=False,
                 dispose_standard_descriptors=False, paired_memory=False):
        require(type(observe_standard_descriptors) is bool and type(dispose_standard_descriptors) is bool and
                (not dispose_standard_descriptors or observe_standard_descriptors),
                'invalid trusted standard slot observation or disposition selection')
        self._actor = None
        self._process_identity = 0
        self._last_sequence = 0
        self._observe_standard_descriptors = observe_standard_descriptors
        self._dispose_standard_descriptors = dispose_standard_descriptors
        self._standard_sequence = 0
        self._confirmed_standard_sequence = 0
        self.standard_slots = None
        self.confirmed_standard_slots = None
        super().__init__(proc_root, uid, gid, source, expected, paired_memory=paired_memory)

    def bind_initial(self, actor, initial):
        require(self._actor is None and self.proof is None and self.source_fd is not None,
                'replacement memory owner has already been bound or retired')
        require(isinstance(initial, dict) and initial.get('format') == 1 and
                initial.get('scope') == getattr(self, '_initial_scope', 'initial-selected-image') and
                initial.get('actor_pid') == actor.pid and
                initial.get('child_pid') == actor.launchd_pid and
                initial.get('source_identity') == self.source_identity and
                initial.get('source_executable') == self.source_reference and
                initial.get('supervisor_source_retired') is True and
                initial.get('supervisor_channel_retired') is True and
                initial.get('supervisor_memory_retired') is True and
                initial.get('actor_channel_eof') is True and
                initial.get('channel_inode') != self.identity[1],
                'replacement memory requires the completed independent initial capture')
        request = initial.get('request')
        require(isinstance(request, dict) and request.get('format') == 1 and
                request.get('child_pid') == actor.launchd_pid and
                type(request.get('process_identity')) is int and
                0 < request['process_identity'] < (1 << 64) - 1 and
                request.get('image_sequence') == 0,
                'replacement memory initial process binding differs')
        # Initial signing refusal can retire the child before registration.
        # Binding authorizes no capture: dispatch accepts terminal EOF, and
        # every nonempty capture request still requires both lifetimes live.
        require(actor.pidfd is not None and actor.launchd_pidfd is not None,
                'replacement memory original process owners are absent')
        self._actor = actor
        self._process_identity = request['process_identity']
        self.proof = {'format': 2, 'scope': 'replacement-selected-image',
            'actor_pid': actor.pid, 'child_pid': actor.launchd_pid,
            'process_identity': self._process_identity,
            'channel_fd': self.identity[0], 'channel_inode': self.identity[1],
            'source_identity': self.source_identity, 'source_executable': self.source_reference,
            'capture_count': 0, 'last_capture': None, 'actor_channel_eof': False,
            'supervisor_memory_retired': True, 'supervisor_source_retired': False,
            'supervisor_channel_retired': False, 'runtime_qualified': False}

    def dispatch(self, actor):
        require(actor is self._actor and self.source_fd is not None,
                'replacement memory request has no live initial binding')
        memory = read_memory = None
        try:
            frame = self._receive_request(actor, allow_eof=True,
                                          standard_slots=self._observe_standard_descriptors)
            if frame is None:
                self.proof['actor_channel_eof'] = True
                self.close()
                return False
            if len(frame) == STANDARD_SLOT_REQUEST.size:
                self._observe_standard_slots(actor, frame)
                return True
            version, child, identity, sequence = self._decode_memory_frame(frame)
            require(version == 2 and child == actor.launchd_pid and
                    identity == self._process_identity and sequence > self._last_sequence,
                    'replacement memory request differs from its exact process or image sequence')
            # A refusal consumes this channel. It must never retry an old
            # request against a later native address space.
            self._last_sequence = sequence
            memory, outer_actor, outer_child, credentials, metadata, private_readonly, read_memory = \
                self._capture_image_memory(actor, {'format': version, 'child_pid': child,
                    'process_identity': identity, 'image_sequence': sequence})
            rights = [memory] if read_memory is None else [memory, read_memory]
            require(self.parent.sendmsg([frame], [(socket.SOL_SOCKET, socket.SCM_RIGHTS,
                    array.array('i', rights).tobytes())],
                    socket.MSG_NOSIGNAL | socket.MSG_DONTWAIT) == len(frame),
                    'replacement memory response was not delivered in one complete message')
            if read_memory is not None:
                self.read_captures.append(dict(request={'format': version, 'child_pid': child,
                    'process_identity': identity, 'image_sequence': sequence},
                    memory_identity=list(shared.identity(os.fstat(read_memory))),
                    memory_access='read-only', held_native_generation=True))
            self.proof['capture_count'] += 1
            self.proof['last_capture'] = {'format': version, 'child_pid': child,
                'process_identity': identity, 'image_sequence': sequence,
                'outer_actor_pid': outer_actor, 'outer_child_pid': outer_child,
                'memory_identity': list(shared.identity(metadata)), 'memory_access': 'write-only',
                'child_native_ids': credentials['uids'], 'private_proc_readonly': private_readonly,
                'original_child_pidfd_bound': True, 'post_exec_source_matched': True,
                'force_override_never': True, 'one_response_sent': True}
            return True
        except BaseException:
            self.close()
            raise
        finally:
            with ExitStack() as release:
                if memory is not None:
                    release.callback(os.close, memory)
                if read_memory is not None:
                    release.callback(os.close, read_memory)

    def _observe_standard_slots(self, actor, frame):
        version, child, identity, sequence, attempt, phase, reserved = STANDARD_SLOT_REQUEST.unpack(frame)
        captured = self.proof.get('last_capture')
        require(self._observe_standard_descriptors and version == 3 and phase in (2, 3) and reserved == 0 and
                child == actor.launchd_pid and identity == self._process_identity and
                sequence == attempt == self._last_sequence and
                self.proof.get('capture_count', 0) > 0 and
                isinstance(captured, dict) and captured.get('format') == 2 and
                captured.get('child_pid') == child and captured.get('process_identity') == identity and
                captured.get('image_sequence') == sequence and captured.get('one_response_sent') is True,
                'standard slot request differs from its enabled completed replacement capture')
        if phase == 2:
            require(sequence > self._standard_sequence, 'standard slot Admit has already been observed')
            self._standard_sequence = sequence
        else:
            before = self.standard_slots
            require(self._dispose_standard_descriptors and sequence > self._confirmed_standard_sequence and
                    sequence == self._standard_sequence and isinstance(before, dict) and
                    before.get('format') == 3 and before.get('phase') == 2 and
                    before.get('scope') == 'replacement-admit-standard-slots' and
                    before.get('child_pid') == child and before.get('process_identity') == identity and
                    before.get('image_sequence') == sequence and before.get('attempt') == attempt and
                    before.get('source_identity') == self.source_identity and
                    before.get('source_executable') == self.source_reference and
                    before.get('one_response_sent') is True,
                    'standard slot Confirm differs from its enabled completed Admit observation')
            self._confirmed_standard_sequence = sequence
        # Each phase is consumed before sampling. A refusal retires the channel;
        # repeated successful phases reuse the Server's retained immutable receipt.
        native_binding = {'phase': phase, 'child_pid': child, 'process_identity': identity,
                          'image_sequence': sequence, 'attempt': attempt}
        observer = self._native_exec_observer
        if observer is not None:
            require(observer is actor._native_exec_observer, 'native standard observer owner changed')
        held = observer.held_sample(expected_generation=observer.replacement_generation(native_binding)) \
            if observer is not None else nullcontext()
        with held:
            with self._bound_image_directory(actor) as selected:
                directory, outer_actor, outer_child, unused_credentials, private_readonly = selected
                rows = native_standard_slot_observation(directory)
            if observer is not None:
                observer.finish_sample(native_binding)
        response = frame + b''.join(STANDARD_SLOT_ROW.pack(*(row[key] for key in STANDARD_SLOT_FIELDS)) for row in rows)
        require(len(response) == 160 and self.parent.sendmsg([response], [],
                socket.MSG_NOSIGNAL | socket.MSG_DONTWAIT) == len(response),
                'standard slot observation was not delivered in one complete descriptor-free message')
        # Deliberately separate from the unchanged format-2 memory proof. These
        # per-slot samples grant neither native table quiescence nor privilege.
        observation = {'format': version,
            'scope': 'replacement-admit-standard-slots' if phase == 2 else 'replacement-confirm-standard-slots',
            'child_pid': child, 'process_identity': identity, 'image_sequence': sequence,
            'attempt': attempt, 'phase': phase, 'outer_actor_pid': outer_actor, 'outer_child_pid': outer_child,
            'source_identity': list(self.source_identity), 'source_executable': dict(self.source_reference),
            'slots': rows, 'private_proc_readonly': private_readonly, 'original_child_pidfd_bound': True,
            'post_exec_source_matched': True, 'one_response_sent': True,
            'quiescence_qualified': False, 'restricted_startup_qualified': False}
        if phase == 2:
            self.standard_slots = observation
        else:
            self.confirmed_standard_slots = observation

    def close(self):
        super().close()
        self._actor = None
        if self.proof is not None:
            self.proof.update(supervisor_source_retired=True, supervisor_channel_retired=True)


class _SelectedChildActor:
    """Project the held fork child onto the existing exact-child capture API."""

    def __init__(self, actor, initial_owner):
        self._actor = actor
        self.pid, self.pidfd = actor.pid, actor.pidfd
        self.launchd_pid, self.launchd_pidfd = initial_owner.child_pid, initial_owner.child_pidfd
        self.memory_parent_pid = initial_owner.parent_pid
        self.memory_outer_parent_pid = initial_owner.outer_parent_pid
        self.memory_namespace = initial_owner.namespace
        self.process_identity = initial_owner.process_identity
        self._native_exec_observer = None

    def __getattr__(self, name):
        return getattr(self._actor, name)


class SelectedForkReplacementImageMemoryOwner(ReplacementImageMemoryOwner):
    """Reuse ordinary replacement capture for one retained selected fork child."""

    def __init__(self, proc_root, uid, gid, source, expected, endpoint, initial_owner, actor):
        require(initial_owner.child_pidfd is not None and initial_owner.parent_pidfd is not None and
                initial_owner.process_identity is not None and initial_owner.proof is not None and
                initial_owner.proof['request']['process_identity'] == initial_owner.process_identity,
                'selected replacement has no exact retained child identity')
        self._initial_scope = 'selected-fork-initial-image'
        super().__init__(proc_root, uid, gid, source, expected,
                         observe_standard_descriptors=True, dispose_standard_descriptors=True)
        unused_parent, unused_child = self.parent, self.child
        self.parent, self.child = endpoint, None
        self.identity = endpoint.fileno(), os.fstat(endpoint.fileno()).st_ino
        unused_parent.close()
        unused_child.close()
        self.selected_actor = _SelectedChildActor(actor, initial_owner)
        self._supervisor_actor = actor

    def bind_selected_initial(self, actor, initial):
        require(actor is self._supervisor_actor and
                initial.get('request', {}).get('process_identity') == self.selected_actor.process_identity,
                'selected replacement actor or process identity changed')
        self.bind_initial(self.selected_actor, initial)

    def bind_selected_observer(self, actor, observer):
        require(actor is self._supervisor_actor and observer is actor._native_exec_observer,
                'selected replacement observer changed')
        self.selected_actor._native_exec_observer = observer
        self.bind_native_exec_observer(self.selected_actor, observer)

    def dispatch(self, actor):
        require(actor is self._supervisor_actor, 'selected replacement dispatch changed actor')
        return super().dispatch(self.selected_actor)

    def close(self):
        try:
            self.parent.close()
        finally:
            self._close_source()
        self._actor = None
        if self.proof is not None:
            self.proof.update(supervisor_source_retired=True, supervisor_channel_retired=True)


def reference(raw):
    return {'bytes': len(raw), 'sha256': sha256(raw)}


def validate_build(value, binding=None):
    require(isinstance(value, dict), 'actual Server build binding is absent')
    receipt = value.get('receipt')
    require(isinstance(receipt, dict) and receipt.get('format') == 1 and
            receipt.get('kind') == 'actual-native-server-build' and
            all(receipt.get(key) is False for key in
                ('stubs', 'runtime_executed', 'darwin_guest_qualified', 'launchd_qualified')) and
            type(receipt.get('production_sources')) is int and receipt['production_sources'] >= 30 and
            all(type(receipt.get(key)) is int and receipt[key] > 0 for key in
                ('source_files', 'compiled_project_inputs', 'generated_inputs', 'system_inputs')),
            'actual Server build receipt is incomplete or claims guest qualification')
    for key in ('root_commit', 'server_commit', 'bootstrap_commit'):
        require(isinstance(receipt.get(key), str) and re.fullmatch('[0-9a-f]{40}', receipt[key]),
                'actual Server source commit is absent: ' + key)
    require(isinstance(receipt.get('source_digest'), str) and
            re.fullmatch('[0-9a-f]{64}', receipt['source_digest']) and
            value.get('receipt_file') == reference(encoded(receipt)), 'actual Server receipt bytes differ')
    binaries = receipt.get('binaries')
    require(isinstance(binaries, dict) and set(binaries) == {'darlingserver', 'server-startup-test'},
            'actual Server production/fixture build pair is absent')
    for name, row in binaries.items():
        require(isinstance(row, dict) and set(row) == {'built', 'packaged'}, 'actual Server binary stages differ')
        for stage, observed in row.items():
            require(isinstance(observed, dict) and set(observed) == {'bytes', 'sha256'} and
                    type(observed['bytes']) is int and
                    0 < observed['bytes'] <= (256 * 1024**2 if stage == 'built' else MAX_BINARY) and
                    isinstance(observed['sha256'], str) and re.fullmatch('[0-9a-f]{64}', observed['sha256']),
                    'actual Server binary identity is invalid')
    require(value.get('fixture_binary') == binaries['server-startup-test']['packaged'],
            'executed fixture differs from its actual native build')
    if binding is not None:
        require(isinstance(binding, dict) and binding.get('format') == 1 and
                all(binding.get(key) == receipt[key] for key in
                    ('root_commit', 'server_commit', 'bootstrap_commit', 'source_digest',
                     'build_inventory', 'runtime_manifest')) and
                binding.get('build_receipt') == value['receipt_file'] and
                binding.get('binaries') == {name: row['packaged'] for name, row in binaries.items()},
                'actual Server proof does not join the host build contract')


def validate_regular_stat(value):
    fields = {'selection_format', 'source', 'present', 'device', 'inode', 'links', 'size',
              'blocks512', 'block_size', 'uid', 'gid', 'permissions', 'flags', 'generation',
              'access', 'modification', 'change', 'birth'}
    require(isinstance(value, dict) and set(value) == fields,
            'authenticated regular-stat record is absent or has unexpected fields')
    integer_fields = ('selection_format', 'present', 'device', 'inode', 'links', 'size',
                      'blocks512', 'block_size', 'uid', 'gid', 'permissions', 'flags', 'generation')
    require(all(type(value.get(key)) is int for key in integer_fields) and
            value['selection_format'] == 2 and value['source'] == 'backing-observation',
            'regular stat is not bound to the explicit format-2 reporting selection')
    require(value['present'] in (31, 63) and value['device'] == 301 and
            0 < value['inode'] <= (1 << 64) - 1 and value['links'] == 1 and
            value['size'] == 42 and
            0 <= value['blocks512'] <= (1 << 64) - 1 and
            0 < value['block_size'] <= (1 << 64) - 1 and
            value['uid'] == 999 and value['gid'] == 888 and value['permissions'] == 0 and
            value['flags'] == 0 and value['generation'] == 57,
            'regular-stat identity, ownership, mode, or backing observations differ')
    for name in ('access', 'modification', 'change', 'birth'):
        timestamp = value.get(name)
        require(isinstance(timestamp, dict) and set(timestamp) == {'seconds', 'nanoseconds'} and
                type(timestamp.get('seconds')) is int and -(1 << 63) <= timestamp['seconds'] < (1 << 63) and
                type(timestamp.get('nanoseconds')) is int and 0 <= timestamp['nanoseconds'] < 1000000000,
                'regular-stat timestamp is outside the transport bounds: ' + name)
    if value['present'] == 31:
        require(value['birth'] == {'seconds': 0, 'nanoseconds': 0},
                'absent backing birth time was fabricated')
    return value


def validate_readonly_transport(value):
    historical = isinstance(value, dict) and value.get('format') == 4
    typed = set() if historical else {'typed_owned_pipe_classification'}
    expected = (set(READONLY_PROTOCOL) | set(READONLY_OBSERVATIONS) | typed |
                set(READONLY_UNQUALIFIED) | {'regular_stat'})
    require(isinstance(value, dict) and set(value) == expected,
            'actual read-only descriptor transport record is absent or has unexpected fields')
    protocol = HISTORICAL_READONLY_PROTOCOL if historical else READONLY_PROTOCOL
    require(all(type(value.get(key)) is int and value[key] == expected_value
                for key, expected_value in protocol.items()) and
            all(value.get(key) is True for key in typed) and
            all(value.get(key) is True for key in READONLY_OBSERVATIONS) and
            all(value.get(key) is False for key in READONLY_UNQUALIFIED),
            'actual read-only descriptor transport is incomplete or promotes unsupported scope')
    validate_regular_stat(value.get('regular_stat'))
    return value


def validate_counted_read_delivery(value, source_size):
    counts = {'full_requested': 6, 'full_delivered': 6, 'full_offset': 6,
              'short_requested': 16, 'short_delivered': 8, 'short_offset': 14,
              'zero_delivered': 0, 'zero_offset': 14, 'fault_errno': errno.EFAULT,
              'fault_offset': 14, 'eof_delivered': 0, 'eof_offset': source_size,
              'source_size': source_size}
    expected = {'format', 'scope'} | set(COUNTED_READ_OBSERVATIONS) | \
        set(COUNTED_READ_UNQUALIFIED) | set(counts)
    require(isinstance(value, dict) and set(value) == expected and
            type(value.get('format')) is int and value['format'] == 1 and
            value.get('scope') == 'fixture-anonymous' and
            all(value.get(key) is True for key in COUNTED_READ_OBSERVATIONS) and
            all(value.get(key) is False for key in COUNTED_READ_UNQUALIFIED),
            'bounded counted-read evidence is incomplete or expands its scope')
    require(type(source_size) is int and source_size > 14 and
            all(type(value.get(key)) is int and value[key] == expected_value
                for key, expected_value in counts.items()),
            'counted-read delivery, shared cursor, or selected-source extent differs')
    return value


def validate_final(value, *, counted_read=False):
    require(type(counted_read) is bool, 'invalid counted-read fixture selection')
    require(isinstance(value, dict) and value.get('passed') is True, 'actual Server fixture did not pass')
    observations = value.get('observations')
    require(isinstance(observations, dict) and type(observations.get('checks')) is int and
            observations['checks'] > 0 and all(observations.get(key) is True for key in OBSERVATIONS) and
            all(observations.get(key) is False for key in FINAL_FALSE) and
            type(observations.get('client_status')) is int and observations['client_status'] == 0,
            'actual Server execution or explicit qualification boundary is incomplete')
    validate_readonly_transport(observations.get('readonly_transport'))
    if counted_read:
        validate_counted_read_delivery(observations.get('counted_read_delivery'),
            observations['readonly_transport']['regular_stat']['size'])
    else:
        require('counted_read_delivery' not in observations,
                'unrequested counted-read fixture evidence')
    return observations


def validate_ready(ready, initial, owner=None, *, counted_read=False, startup_streams=False,
                   initial_image_memory=False, replacement_memory=False, startup_null=False, native_enrollment=None):
    require(type(counted_read) is bool and type(startup_streams) is bool and type(initial_image_memory) is bool and
            type(replacement_memory) is bool and type(startup_null) is bool and
            (not startup_null or replacement_memory) and not (counted_read and startup_streams) and
            (not initial_image_memory or startup_streams) and (not replacement_memory or initial_image_memory),
            'invalid actual Server owner selection')
    require(isinstance(ready, dict) and ready.get('phase') == 'server-ready' and
            all(ready.get(key) is True for key in ('ready', 'native_transition', 'startup_owner',
                'typed_handoff_completed', 'startup_owner_consumed', 'startup_coordinator_joined',
                'installed_selector_joined', 'selector_invoked', 'strict_helper_policy_enforced',
                'launchd_waiting', 'single_native_thread_before_owner', 'prefix_writable_overlay',
                'namespace_reservation_held')) and
            ready.get('source_mode') == 'composefs' and type(ready.get('dumpable')) is int and
            ready['dumpable'] == 0 and type(ready.get('retained_descriptors')) is int and
            ready['retained_descriptors'] == 1 and
            ready.get('prefix_native_uid') == ready.get('prefix_native_gid') == 1001 and
            type(ready.get('prefix_native_mode')) is int and ready['prefix_native_mode'] == 0o700,
            'actual Server selected-owner readiness is incomplete')
    require(isinstance(initial, dict) and initial.get('phase') == 'instance' and
            type(ready.get('host_pid')) is int and ready['host_pid'] > 1 and
            ready['host_pid'] == initial.get('host_pid') and
            type(ready.get('native_client_pid')) is int and ready['native_client_pid'] > 1 and
            ready['native_client_pid'] == ready.get('launchd_pid') == initial.get('launchd_pid') ==
                initial.get('native_client_pid') and ready['host_pid'] != ready['native_client_pid'],
            'actual Server original native-client identity differs')
    sizes = {'root_fds': 1, 'protocol_fds': 1, 'startup_directory_fds': 2,
             'child_guard_fds': 1, 'startup_process_fds': 1, 'namespace_reservation_fds': 1,
             'server_fds': 4}
    if native_enrollment is not None:
        require(type(native_enrollment) is tuple and len(native_enrollment) == 2 and
                all(type(role) is tuple and len(role) == 2 and all(type(value) is int for value in role) and
                    role[0] > 2 and role[1] > 0 for role in native_enrollment) and
                native_enrollment[0][0] != native_enrollment[1][0] and native_enrollment[0][1] != native_enrollment[1][1] and
                not counted_read and initial_image_memory and replacement_memory and
                ready.get('native_supervisor_session') is True and
                sorted(ready.get('native_memory_channel_fds', [])) == sorted(role[0] for role in native_enrollment) and
                type(initial.get('native_initial_snapshot_fd')) is int and initial['native_initial_snapshot_fd'] > 2 and
                ready.get('native_initial_snapshot_fd') == initial['native_initial_snapshot_fd'] and
                all(key not in phase for phase in (initial, ready) for key in
                    ('memory_owner_channel_fds', 'replacement_memory_owner_channel_fds', 'selected_fork_channel_fds')) and
                'native_memory_channel_fds' not in initial and 'native_supervisor_session' not in initial,
                'native enrollment differs from its actual post-drop channel roles or selected snapshot')
        sizes['native_memory_channel_fds'] = 2
    else:
        require(all(key not in phase for phase in (initial, ready) for key in
                ('native_memory_channel_fds', 'native_supervisor_session', 'native_initial_snapshot_fd')),
                'unrequested native supervisor enrollment')
    if native_enrollment is None and (counted_read or initial_image_memory):
        sizes['memory_owner_channel_fds'] = 1
        require(ready.get('memory_owner_channel_fds') == initial.get('memory_owner_channel_fds'),
                'actual Server replaced its typed memory-owner channel')
    else:
        require('memory_owner_channel_fds' not in ready and 'memory_owner_channel_fds' not in initial,
                'unrequested actual Server memory-owner channel')
    if replacement_memory and native_enrollment is None:
        sizes['replacement_memory_owner_channel_fds'] = 1
        require(ready.get('replacement_memory_owner_channel_fds') == initial.get('replacement_memory_owner_channel_fds'),
                'actual Server replaced its replacement-memory channel')
    else:
        require('replacement_memory_owner_channel_fds' not in ready and
                'replacement_memory_owner_channel_fds' not in initial,
                'unrequested actual Server replacement-memory channel')
    if 'selected_fork_channel_fds' in initial:
        sizes['selected_fork_channel_fds'] = 2
        require(ready.get('selected_fork_channel_fds') == initial['selected_fork_channel_fds'],
                'actual Server replaced its selected fork channels')
    else:
        require('selected_fork_channel_fds' not in ready, 'unrequested selected fork channels')
    if startup_streams:
        sizes['startup_pipe_fds'] = 6
    else:
        require('startup_pipe_fds' not in ready, 'unrequested startup stream owners')
    require('startup_pipe_fds' not in initial, 'startup streams were created before the native transition')
    require('startup_null_fds' not in initial, 'startup null resource was captured before the native transition')
    if startup_null:
        sizes['startup_null_fds'] = 1
    else:
        require('startup_null_fds' not in ready, 'unrequested startup null resource')
    inventory = [0, 1, 2]
    for key, size in sizes.items():
        row = ready.get(key)
        require(isinstance(row, list) and len(row) == size and
                all(type(fd) is int and fd > 2 for fd in row), 'actual Server descriptor role differs: ' + key)
        inventory += row
    require(len(inventory) == len(set(inventory)) and ready.get('root_fd') == ready['root_fds'][0] and
            all(ready[key] == initial.get(key) for key in ('protocol_fds', 'startup_directory_fds')),
            'actual Server descriptor roles alias or replace startup references')
    if owner is not None:
        pidfds = ready['child_guard_fds'] + ready['startup_process_fds']
        require(owner.get('pidfd_processes') == {str(fd): ready['native_client_pid'] for fd in pidfds} and
                owner.get('descriptors', {}).get('descriptors') == sorted(inventory),
                'actual Server independent descriptor or original-child observation differs')
        targets = owner['descriptors'].get('targets', {})
        reservation_targets = [targets.get(str(fd), '') for fd in ready['namespace_reservation_fds']]
        require(len(reservation_targets) == 1 and reservation_targets[0].startswith('mnt:['),
                'actual Server did not retain its mount-namespace reservation descriptor')
        event_targets = [targets.get(str(fd), '') for fd in ready['server_fds']]
        require(sum(item.startswith('socket:[') for item in event_targets) == 1 and
                all(event_targets.count(name) == 1 for name in
                    ('anon_inode:[eventfd]', 'anon_inode:[eventpoll]', 'anon_inode:[timerfd]')),
                'actual Server did not retain its exact listener/event/epoll/timer closure')
        if replacement_memory:
            selected_channels = [role[0] for role in native_enrollment] if native_enrollment is not None else \
                ready['memory_owner_channel_fds'] + ready['replacement_memory_owner_channel_fds']
            memory_targets = [targets.get(str(fd), '') for fd in
                selected_channels]
            require(len(set(memory_targets)) == 2 and
                    all(re.fullmatch(r'socket:\[[0-9]+\]', target) is not None for target in memory_targets),
                    'actual Server memory channels are not independent socket objects')
            if native_enrollment is not None:
                require(all(targets.get(str(fd)) == f'socket:[{inode}]' for fd, inode in native_enrollment),
                        'native channel role differs from the issued endpoint identity')
        if startup_streams:
            validate_startup_pipe_inventory(owner.get('startup_pipe_inventory'), ready['startup_pipe_fds'],
                                            owner['descriptors']['descriptors'],
                                            owner.get('client_descriptors', {}).get('descriptors', []))
        if startup_null:
            validate_startup_null_inventory(owner.get('startup_null_inventory'), ready['startup_null_fds'],
                owner['descriptors']['descriptors'], [fd for fd in inventory if fd not in ready['startup_null_fds']])
        else:
            require('startup_null_inventory' not in owner, 'unrequested startup null observation')


def owner_observation(actor, ready, initial, inputs, prefix, uid, gid, namespace, *, counted_read=False,
                      startup_streams=False, initial_image_memory=False, replacement_memory=False, startup_null=False,
                      native_enrollment=None):
    validate_ready(ready, initial, counted_read=counted_read, startup_streams=startup_streams,
                   initial_image_memory=initial_image_memory, replacement_memory=replacement_memory, startup_null=startup_null,
                   native_enrollment=native_enrollment)
    require(ready['host_pid'] == actor.pid and ready['native_client_pid'] == actor.launchd_pid,
            'actual Server record differs from pinned native processes')
    roots, controls = ready['root_fds'], ready['protocol_fds']
    legacy, pidfds = ready['startup_directory_fds'], ready['child_guard_fds'] + ready['startup_process_fds']
    namespace_fds, servers = ready['namespace_reservation_fds'], ready['server_fds']
    channels = (ready.get('memory_owner_channel_fds', []) +
                ready.get('replacement_memory_owner_channel_fds', []) +
                ready.get('selected_fork_channel_fds', []))
    if native_enrollment is not None:
        channels = [role[0] for role in native_enrollment]
    pipes = ready.get('startup_pipe_fds', [])
    nulls = ready.get('startup_null_fds', [])
    observed = startup.descriptor_observation(actor.pid,
        [0, 1, 2] + roots + controls + legacy + pidfds + namespace_fds + servers + channels + pipes + nulls,
        socket_fds=controls + channels, path_fds=roots + legacy + pipes[3:], pid_fds=pidfds)
    require(observed['targets'][str(roots[0])] == str(inputs['target']) and
            observed['targets'][str(legacy[0])] == str(inputs['legacy_lower']) and
            observed['targets'][str(legacy[1])] == str(prefix / 'mount') and
            observed['targets'][str(namespace_fds[0])].startswith('mnt:['),
            'actual Server private root, legacy directory or namespace reservation identity differs')
    namespace_probe = os.open(f'/proc/{actor.pid}/ns/mnt', os.O_RDONLY | os.O_CLOEXEC)
    try:
        try:
            fcntl.flock(namespace_probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            require(error.errno in (errno.EAGAIN, errno.EWOULDBLOCK),
                    'mount namespace reservation failed with an unexpected error')
        else:
            fcntl.flock(namespace_probe, fcntl.LOCK_UN)
            raise ValueError('actual Server did not retain exclusive mount-namespace ownership')
    finally:
        os.close(namespace_probe)
    for descriptor in servers + namespace_fds + channels + nulls:
        raw = Path('/proc', str(actor.pid), 'fdinfo', str(descriptor)).read_text()
        match = re.search(r'^flags:\s+([0-7]+)$', raw, re.M)
        require(match and int(match[1], 8) & os.O_CLOEXEC, 'actual Server descriptor is not close-on-exec')
        observed['flags'][str(descriptor)] = int(match[1], 8)
    processes = {}
    for descriptor in pidfds:
        raw = Path('/proc', str(actor.pid), 'fdinfo', str(descriptor)).read_text()
        match = re.search(r'^Pid:\s+([0-9]+)$', raw, re.M)
        require(match and int(match[1]) == actor.launchd_pid, 'startup pidfd lost its original child')
        processes[str(descriptor)] = int(match[1])
    require(startup.namespace_identity(actor.pid) == startup.namespace_identity(actor.launchd_pid) == namespace,
            'actual Server left its established instance mount namespace')
    prefix_state = (Path('/proc', str(actor.pid), 'root') / str(prefix / 'mount').lstrip('/')).stat()
    lower_state = Path('/proc', str(actor.pid), 'fd', str(legacy[0])).stat()
    require(shared.identity(lower_state) == shared.identity(inputs['legacy_lower'].stat()),
            'actual Server lower descriptor does not identify the fresh empty legacy input')
    private_copy = Path('/proc', str(actor.pid), 'root') / str(prefix / 'mount/private/config').lstrip('/')
    try:
        private_copy.lstat()
    except OSError as error:
        require(error.errno == errno.ENOENT, 'legacy prefix absence observation failed for another reason')
    else:
        raise ValueError('legacy prefix exposes a second copy of the selected private payload')
    socket_state = (prefix / 'upper/.darlingserver.sock').lstat()
    require(prefix_state.st_uid == prefix_state.st_gid == socket_state.st_uid == socket_state.st_gid == uid and
            stat.S_IMODE(prefix_state.st_mode) == 0o700 and stat.S_ISDIR(prefix_state.st_mode) and
            stat.S_ISSOCK(socket_state.st_mode) and stat.S_IMODE(socket_state.st_mode) == 0o600,
            'actual Server writable-prefix or listener ownership differs')
    selected = initial.get('selected_fork_channel_fds', [])
    snapshots = [initial['native_initial_snapshot_fd']] if native_enrollment is not None else []
    client_descriptors = startup.descriptor_observation(actor.launchd_pid,
        [0, 1, 2, initial['child_control_fd']] + selected + snapshots,
        socket_fds=[initial['child_control_fd']] + selected)
    for descriptor in selected:
        require(client_descriptors['targets'][str(descriptor)] == observed['targets'][str(descriptor)],
                'selected fork channel differs between Server and initial child')
    value = {'independent_credentials': startup.ordinary_credentials(actor.pid, uid, gid),
        'client_credentials': startup.ordinary_credentials(actor.launchd_pid, uid, gid),
        'descriptors': observed, 'pidfd_processes': processes,
        'client_descriptors': client_descriptors,
        'namespace_unchanged': True, 'initial_process_lifetime_retained': True,
        'legacy_directories_separate_from_private_image': True, 'client_has_no_backing_descriptor': True,
        'legacy_prefix_has_no_private_payload': True, 'namespace_reservation_exclusive': True,
        'legacy_lower_identity': list(shared.identity(lower_state)),
        'prefix': {'uid': prefix_state.st_uid, 'gid': prefix_state.st_gid,
                   'mode': stat.S_IMODE(prefix_state.st_mode), 'socket_mode': stat.S_IMODE(socket_state.st_mode)},
        'same_uid_sibling': native.sibling(uid, gid, inputs['target'], ready)}
    if startup_streams:
        value['startup_pipe_inventory'] = startup_pipe_observation(actor.pid, actor.launchd_pid, pipes)
    if startup_null:
        value['startup_null_inventory'] = startup_null_observation(actor.pid, nulls)
    validate_ready(ready, initial, value, counted_read=counted_read, startup_streams=startup_streams,
                   initial_image_memory=initial_image_memory, replacement_memory=replacement_memory, startup_null=startup_null,
                   native_enrollment=native_enrollment)
    return value


def validate_startup_null_inventory(value, descriptors, server_fds, occupied=()):
    require(isinstance(descriptors, list) and len(descriptors) == 1 and
            type(descriptors[0]) is int and descriptors[0] > 2 and descriptors[0] in server_fds and
            descriptors[0] not in occupied, 'startup null descriptor inventory differs')
    fields = {'format', 'scope', 'descriptor', 'device', 'inode', 'mode', 'rdev', 'flags'}
    require(isinstance(value, dict) and set(value) == fields and
            value.get('scope') == 'selected-startup-null' and
            all(type(value[key]) is int for key in fields - {'scope'}) and value['format'] == 1 and
            value['descriptor'] == descriptors[0] and value['device'] >= 0 and value['inode'] > 0 and
            0 <= value['mode'] < 2**32 and stat.S_ISCHR(value['mode']) and 0 <= value['rdev'] < 2**64 and
            os.major(value['rdev']) == 1 and os.minor(value['rdev']) == 3 and
            0 <= value['flags'] < 2**32 and value['flags'] & os.O_CLOEXEC and
            not value['flags'] & os.O_PATH and value['flags'] & os.O_ACCMODE == os.O_RDWR,
            'independent startup null type device or access observation differs')
    return value


def startup_null_observation(server_pid, descriptors):
    # Fixed native resource inventory only. It grants no guest pathname,
    # standard-slot position or restricted-startup qualification.
    require(isinstance(descriptors, list) and len(descriptors) == 1 and
            type(descriptors[0]) is int and descriptors[0] > 2, 'startup null descriptor is absent')
    descriptor = descriptors[0]
    state = Path('/proc', str(server_pid), 'fd', str(descriptor)).stat()
    match = re.search(r'^flags:\s+([0-7]+)$',
        Path('/proc', str(server_pid), 'fdinfo', str(descriptor)).read_text(), re.M)
    require(match is not None, 'startup null descriptor flags are absent')
    value = {'format': 1, 'scope': 'selected-startup-null', 'descriptor': descriptor,
        'device': state.st_dev, 'inode': state.st_ino, 'mode': state.st_mode,
        'rdev': state.st_rdev, 'flags': int(match[1], 8)}
    return validate_startup_null_inventory(value, descriptors, descriptors)


def validate_startup_pipe_inventory(value, descriptors, server_fds, child_fds):
    require(isinstance(descriptors, list) and len(descriptors) == len(set(descriptors)) == 6 and
            all(type(fd) is int and fd > 2 and fd in server_fds for fd in descriptors) and
            all(fd in child_fds for fd in (0, 1, 2)), 'startup pipe descriptor inventory differs')
    require(isinstance(value, dict) and set(value) == {'format', 'scope', 'channels'} and
            type(value['format']) is int and value['format'] == 1 and
            value['scope'] == 'initial-owned-pipe' and isinstance(value['channels'], list) and
            len(value['channels']) == 3, 'independent startup pipe inventory is absent')
    identities = []
    for slot, row in enumerate(value['channels']):
        fields = {'slot', 'peer_fd', 'identity_fd', 'device', 'inode', 'peer_flags', 'child_flags', 'identity_flags'}
        require(isinstance(row, dict) and set(row) == fields and
                all(type(row[key]) is int for key in fields) and row['slot'] == slot and
                row['peer_fd'] == descriptors[slot] and row['identity_fd'] == descriptors[slot + 3] and
                row['device'] >= 0 and row['inode'] > 0 and
                all(0 <= row[key] < 2**32 for key in ('peer_flags', 'child_flags', 'identity_flags')),
                'startup pipe identity or slot association differs')
        require(row['identity_flags'] & os.O_PATH and row['identity_flags'] & os.O_CLOEXEC and
                not row['peer_flags'] & os.O_PATH and row['peer_flags'] & os.O_CLOEXEC and
                not row['child_flags'] & (os.O_PATH | os.O_CLOEXEC) and
                row['peer_flags'] & os.O_ACCMODE == (os.O_WRONLY if slot == 0 else os.O_RDONLY) and
                row['child_flags'] & os.O_ACCMODE == (os.O_RDONLY if slot == 0 else os.O_WRONLY),
                'startup pipe direction, identity retention or loader inheritance differs')
        identities.append((row['device'], row['inode']))
    require(len(set(identities)) == 3, 'startup stream channels alias one another')
    return value


def startup_pipe_observation(server_pid, child_pid, descriptors):
    channels = []
    for slot in range(3):
        peer, pin = descriptors[slot], descriptors[slot + 3]
        identities, flags = [], []
        for pid, fd in ((server_pid, peer), (server_pid, pin), (child_pid, slot)):
            path = Path('/proc', str(pid), 'fd', str(fd))
            state = path.stat()
            require(stat.S_ISFIFO(state.st_mode) and os.readlink(path).startswith('pipe:['),
                    'startup stream endpoint is not the authored anonymous pipe')
            observed_flags = _native_descriptor_flags(Path('/proc', str(pid), 'fdinfo', str(fd)).read_text())
            identities.append((state.st_dev, state.st_ino)); flags.append(observed_flags)
        require(identities[0] == identities[1] == identities[2],
                'child standard stream does not match its retained channel owner')
        channels.append({'slot': slot, 'peer_fd': peer, 'identity_fd': pin,
                         'device': identities[0][0], 'inode': identities[0][1],
                         'peer_flags': flags[0], 'identity_flags': flags[1], 'child_flags': flags[2]})
    value = {'format': 1, 'scope': 'initial-owned-pipe', 'channels': channels}
    validate_startup_pipe_inventory(value, descriptors, descriptors, [0, 1, 2])
    return value


def validate_memory_owner_handoff(value, result):
    flags = ('original_child_pidfd_bound', 'held_image_unchanged', 'private_proc_readonly',
             'one_response_sent', 'supervisor_memory_retired', 'supervisor_channel_retired',
             'actor_channel_retired', 'actor_memory_retired')
    names = {'format', 'scope', 'supervisor_pid', 'actor_pid', 'child_pid', 'channel_fd',
             'channel_inode', 'request', 'request_credentials', 'outer_actor_pid', 'outer_child_pid',
             'child_native_ids', 'memory_identity', 'memory_access'} | set(flags)
    require(isinstance(value, dict) and set(value) == names and value.get('scope') == 'fixture-anonymous' and
            type(value.get('format')) is int and value['format'] == 1 and
            all(value.get(key) is True for key in flags) and value.get('memory_access') == 'write-only',
            'actual Server typed memory-owner handoff is incomplete or expands its scope')
    ready = result['ready']
    require(type(value['supervisor_pid']) is int and value['supervisor_pid'] == 1 and
            type(value['actor_pid']) is type(value['child_pid']) is int and
            value['actor_pid'] == ready['host_pid'] and value['child_pid'] == ready['native_client_pid'] and
            type(value['channel_fd']) is type(value['channel_inode']) is int and
            value['channel_fd'] > 2 and value['channel_inode'] > 0 and
            ready['memory_owner_channel_fds'] == [value['channel_fd']] and
            result['owner']['descriptors']['targets'].get(str(value['channel_fd'])) ==
                f"socket:[{value['channel_inode']}]" and
            value['request_credentials'] == {'pid': value['actor_pid'], 'uid': 1001, 'gid': 1001} and
            value['child_native_ids'] == [1001] * 4,
            'actual Server memory-owner sender, channel or original child differs')
    request = value['request']
    require(isinstance(request, dict) and set(request) ==
                {'format', 'child_pid', 'process_identity', 'image_sequence'} and
            type(request.get('format')) is type(request.get('child_pid')) is int and
            request['format'] == 1 and request['child_pid'] == value['child_pid'] and
            type(request.get('process_identity')) is int and 0 < request['process_identity'] < 2**64 and
            type(request.get('image_sequence')) is int and request['image_sequence'] == 0 and
            all(type(value[key]) is int and value[key] > 1 for key in ('outer_actor_pid', 'outer_child_pid')) and
            value['outer_actor_pid'] != value['outer_child_pid'] and
            isinstance(value['memory_identity'], list) and len(value['memory_identity']) == 2 and
            all(type(item) is int and item >= 0 for item in value['memory_identity']),
            'actual Server memory-owner request or retained-object observation differs')


def validate_initial_image_memory_handoff(value, external, owner, binding):
    flags = ('source_retained_before_launch', 'post_exec_source_matched', 'force_override_never',
             'original_child_pidfd_bound', 'held_image_unchanged', 'private_proc_readonly',
             'one_response_sent', 'supervisor_memory_retired', 'supervisor_source_retired',
             'supervisor_channel_retired', 'actor_channel_eof', 'actor_memory_retired')
    fields = {'format', 'scope', 'supervisor_pid', 'actor_pid', 'child_pid', 'channel_fd', 'channel_inode',
              'request', 'request_credentials', 'outer_actor_pid', 'outer_child_pid', 'child_native_ids',
              'memory_identity', 'memory_access', 'source_identity', 'source_executable',
              'source_uid', 'source_gid', 'source_mode'} | set(flags)
    require(isinstance(value, dict) and set(value) == fields and type(value['format']) is int and
            value['format'] == 1 and value['scope'] == 'initial-selected-image' and
            all(value[key] is True for key in flags) and value['memory_access'] == 'write-only',
            'initial image supervisor capture is incomplete or has a different scope')
    require(type(value['supervisor_pid']) is int and value['supervisor_pid'] == 1 and
            all(type(value[key]) is int and value[key] > 1 for key in
                ('actor_pid', 'child_pid', 'outer_actor_pid', 'outer_child_pid')) and
            value['actor_pid'] == external['host_pid'] and value['child_pid'] == external['child_pid'] and
            value['outer_actor_pid'] != value['outer_child_pid'] and
            type(value['channel_fd']) is int and type(value['channel_inode']) is int and
            value['channel_fd'] > 2 and value['channel_inode'] > 0 and
            external['memory_owner_channel_fds'] == [value['channel_fd']] and
            external['memory_owner_channel_inode'] == value['channel_inode'] and
            isinstance(value['request_credentials'], dict) and
            all(type(item) is int for item in value['request_credentials'].values()) and
            value['request_credentials'] == {'pid': value['actor_pid'], 'uid': 1001, 'gid': 1001} and
            isinstance(value['child_native_ids'], list) and
            all(type(item) is int for item in value['child_native_ids']) and
            value['child_native_ids'] == [1001] * 4,
            'initial image supervisor capture differs from the independently observed channel or child')
    request = value['request']
    require(isinstance(request, dict) and set(request) ==
                {'format', 'child_pid', 'process_identity', 'image_sequence'} and
            all(type(request[key]) is int for key in request) and request['format'] == 1 and
            request['child_pid'] == owner['native_process'] == value['child_pid'] and
            0 < request['process_identity'] < 2**64 and
            request['process_identity'] == owner['process_identity'] and
            request['image_sequence'] == owner['image_sequence'] == 0 and
            isinstance(value['memory_identity'], list) and len(value['memory_identity']) == 2 and
            all(type(item) is int and 0 <= item < 2**64 for item in value['memory_identity']) and
            value['memory_identity'] == [owner['memory_device'], owner['memory_inode']],
            'initial image published owner does not join its exact supervisor request or retained memory')
    require(isinstance(value['source_identity'], list) and len(value['source_identity']) == 2 and
            all(type(item) is int and 0 <= item < 2**64 for item in value['source_identity']) and
            value['source_identity'][1] > 0 and
            value['source_executable'] == binding['mldr'] and
            type(value['source_uid']) is type(value['source_gid']) is int and
            value['source_uid'] == value['source_gid'] == 0 and type(value['source_mode']) is int and
            0 < value['source_mode'] < 0o10000 and value['source_mode'] & 0o111 and
            not value['source_mode'] & 0o7022,
            'initial image capture does not join the independently retained source-bound executable')


def cleanup_prefix(path, pin, uid, gid):
    """Retire only this exact bounded ordinary-owned writable test prefix.

    Called after every owned process and instance has retired. Do not relax the
    existing root-private installation cleanup rules to accommodate this tree.
    """
    state = os.fstat(pin)
    require(path.parent == Path('/tmp') and re.fullmatch('darling-server-prefix-[a-z0-9_]+', path.name) and
            shared.identity(path.lstat()) == shared.identity(state) and state.st_uid == uid and state.st_gid == gid and
            stat.S_IMODE(state.st_mode) == 0o700, 'writable fixture root was replaced or changed')
    mount = native.mount_id(pin)
    rows, diagnostic = [], None
    directories = {'mount', 'upper', 'work', 'work/work',
                   'upper/private', 'upper/private/tmp', 'upper/private/var', 'upper/private/var/log'}
    def visit(fd, prefix):
        nonlocal diagnostic
        require(prefix.count('/') <= 3 and native.mount_id(fd) == mount,
                'writable fixture crosses a mount or depth bound')
        for name in sorted(os.listdir(fd)):
            relative = prefix + '/' + name if prefix else name
            require(len(rows) < 32, 'writable fixture exceeds object bound')
            before = os.stat(name, dir_fd=fd, follow_symlinks=False)
            require((before.st_uid, before.st_gid) in ((0, 0), (uid, gid)), 'foreign writable fixture owner')
            child = os.open(name, os.O_PATH | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
            try:
                require(shared.identity(os.fstat(child)) == shared.identity(before) and native.mount_id(child) == mount,
                        'writable fixture object identity or mount changed')
            finally:
                os.close(child)
            rows.append((relative, list(shared.identity(before))))
            if stat.S_ISDIR(before.st_mode):
                require(relative in directories, 'unexpected writable fixture directory')
                child = os.open(name, native.DIRECTORY, dir_fd=fd)
                try:
                    require(shared.identity(os.fstat(child)) == shared.identity(before), 'writable directory replaced')
                    visit(child, relative)
                finally:
                    os.close(child)
                require(shared.identity(os.stat(name, dir_fd=fd, follow_symlinks=False)) == shared.identity(before),
                        'writable directory replaced before retirement')
                os.rmdir(name, dir_fd=fd)
            else:
                if relative == 'upper/private/var/log/dserver.log':
                    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 65536,
                            'actual Server diagnostic exceeds its regular-file bound')
                    logfile = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
                    try:
                        require(shared.identity(os.fstat(logfile)) == shared.identity(before), 'diagnostic file replaced')
                        raw = os.read(logfile, 65537)
                        require(len(raw) == before.st_size, 'actual Server diagnostic changed after process retirement')
                    finally:
                        os.close(logfile)
                    diagnostic = {**reference(raw), 'text': raw[:4096].decode('utf-8', 'replace'),
                                  'truncated': len(raw) > 4096}
                else:
                    require(stat.S_ISSOCK(before.st_mode) and relative == 'upper/.darlingserver.sock',
                            'unexpected writable fixture file')
                require(shared.identity(os.stat(name, dir_fd=fd, follow_symlinks=False)) == shared.identity(before),
                        'writable socket replaced before retirement')
                os.unlink(name, dir_fd=fd)
    require(set(os.listdir(pin)) <= {'mount', 'upper', 'work'}, 'unexpected writable fixture root entry')
    visit(pin, '')
    require(shared.identity(path.lstat()) == shared.identity(state), 'writable fixture root replaced before retirement')
    path.rmdir()
    return {'objects': len(rows), 'object_limit': 32, 'mount_boundary_preserved': True,
            'exact_root_retired': True, 'server_diagnostic': diagnostic}


# Keep identity, qualification and lifecycle assertions directly visible.
# These are the repeated probe outputs and their referring command log.
PROBE_FIELDS = ('build_images', 'external_objects', 'live_gc', 'retired_gc', 'commands')


def expand_probe_records(value):
    if 'probe_records' not in value:
        return value
    packed = value['probe_records']
    require(not any(name in value for name in PROBE_FIELDS) and isinstance(packed, dict) and
            type(packed.get('raw_bytes')) is int and 0 < packed['raw_bytes'] <= MAX_RESULT and
            len(encoded(value)) <= MAX_RESULT, 'ambiguous or oversized Server probe evidence')
    rows = startup._decoded_list(value, packed)
    require(len(rows) == 1 and isinstance(rows[0], dict) and set(rows[0]) == set(PROBE_FIELDS) and
            isinstance(rows[0]['commands'], list) and
            all(isinstance(rows[0][key], dict) for key in PROBE_FIELDS[:-1]),
            'invalid Server probe evidence')
    return {**{key: item for key, item in value.items() if key != 'probe_records'}, **rows[0]}


def command_records(value):
    """Read the original probe log, including references into the measured result."""
    commands = expand_probe_records(value).get('commands', [])
    if isinstance(commands, dict):
        require(type(commands.get('raw_bytes')) is int and 0 < commands['raw_bytes'] <= MAX_RESULT,
                'actual Server command evidence exceeds its expansion bound')
        commands = startup._decoded_list(value, commands)
    require(isinstance(commands, list) and all(isinstance(row, dict) for row in commands),
            'invalid actual Server command evidence')
    return commands


def fit_server_commands(value):
    """Prefer the original log, then compressed commands, then the complete probe group."""
    commands = value.get('commands')
    if not isinstance(commands, list) or len(encoded(value)) <= MAX_RESULT:
        return value
    raw = encoded(commands)
    if len(raw) > MAX_RESULT:
        return value
    candidate = {**value, 'commands': startup._compressed_list(raw)}
    if len(encoded(candidate)) > MAX_RESULT:
        if 'probe_records' in value or not all(key in value for key in PROBE_FIELDS):
            return value
        group = encoded([{key: value[key] for key in PROBE_FIELDS}])
        if len(group) > MAX_RESULT:
            return value
        candidate = {key: item for key, item in value.items() if key not in PROBE_FIELDS}
        candidate['probe_records'] = startup._compressed_list(group)
        if len(encoded(candidate)) > MAX_RESULT:
            return value
        require(encoded(expand_probe_records(candidate)) == encoded(value), 'Server probe evidence changed')
    require(encoded(command_records(candidate)) == raw, 'actual Server command evidence changed')
    return candidate


def validate_result(value, binding=None, *, counted_read=False):
    require(type(counted_read) is bool, 'invalid counted-read fixture selection')
    require(isinstance(value, dict) and value.get('kind') == 'darling-composefs-actual-native-server' and
            value.get('status') == 'completed' and value.get('server_startup_joined') is True and
            all(value.get(key) is False for key in QUALIFICATIONS) and
            all(value.get(key) is True for key in ('all_children_reaped', 'namespace_retired',
                'root_fixture_removed', 'prefix_fixture_removed', 'outside_mountpoint_empty',
                'outer_mounts_unchanged', 'executables_unchanged', 'supervisor_teardown_observed',
                'legacy_lower_unchanged')),
            'actual Server proof is incomplete or expands guest qualification')
    size = len(encoded(value))
    value = expand_probe_records(value)
    validate_build(value.get('build'), binding)
    validate_final({'passed': True, 'observations': value.get('observations')}, counted_read=counted_read)
    command = value.get('command', [])
    require(isinstance(command, list) and
            command.count('--counted-read-fixture') == (1 if counted_read else 0) and
            (not counted_read or command[-1] == '--counted-read-fixture'),
            'counted-read fixture invocation differs from its selected profile')
    validate_ready(value.get('ready'), value.get('initial'), value.get('owner', {}), counted_read=counted_read)
    if counted_read:
        require(command.count('--memory-owner-fd') == 1 and
                command[-3:] == ['--memory-owner-fd',
                    str(value['ready']['memory_owner_channel_fds'][0]), '--counted-read-fixture'],
                'actual Server memory-owner channel invocation differs')
        validate_memory_owner_handoff(value.get('memory_owner_handoff'), value)
    else:
        require('--memory-owner-fd' not in command and 'memory_owner_handoff' not in value,
                'unrequested actual Server memory-owner evidence')
    startup.validate_selector(value, invocation='--installed')
    owner = value['owner']
    require(all(owner.get(key) is True for key in ('namespace_unchanged', 'initial_process_lifetime_retained',
                'legacy_directories_separate_from_private_image', 'client_has_no_backing_descriptor',
                'legacy_prefix_has_no_private_payload', 'namespace_reservation_exclusive')) and
            owner.get('prefix') == {'uid': 1001, 'gid': 1001, 'mode': 0o700, 'socket_mode': 0o600},
            'actual Server independent ownership proof is incomplete')
    lower = value.get('legacy_lower', {})
    require(lower.get('path') == str(Path(value['fixture']['path']) / 'legacy-lower') and
            lower.get('uid') == lower.get('gid') == 0 and type(lower.get('mode')) is int and
            lower['mode'] == 0o700 and lower.get('entries') == [] and
            isinstance(lower.get('identity'), list) and len(lower['identity']) == 2 and
            all(type(number) is int and number >= 0 for number in lower['identity']) and
            owner.get('legacy_lower_identity') == lower['identity'] and
            owner['descriptors']['targets'].get(str(value['ready']['startup_directory_fds'][0])) == lower['path'] and
            value['command'][value['command'].index('--installed') + 10] == lower['path'],
            'legacy prefix lower is not the independently observed empty protected fixture')
    for credentials in (owner.get('independent_credentials'), owner.get('client_credentials')):
        require(isinstance(credentials, dict) and credentials.get('uids') == credentials.get('gids') == [1001] * 4 and
                credentials.get('groups') == [1001] and credentials.get('no_new_privileges') == 1 and
                isinstance(credentials.get('capabilities'), dict) and credentials['capabilities'] and
                not any(credentials['capabilities'].values()), 'actual Server or client native privilege changed')
    sibling = owner.get('same_uid_sibling', {}).get('observations', {}).get('denials')
    require(isinstance(sibling, dict) and set(sibling) ==
            {'direct_tree', 'direct_payload', 'broker_root_fd', 'broker_proc_root'} and
            all(type(code) is int and code == errno.EACCES for code in sibling.values()),
            'same-UID actor obtained native backing or server descriptors')
    for name, retained in (('live_gc', True), ('retired_gc', False)):
        row = value.get(name, {})
        digest = value.get('independently_selected_digest')
        require(value.get('build_images', {}).get('images', {}).get('a', {}).get('digest') == digest and
                row.get('image_lock', {}).get('digest') == digest and
                isinstance(row.get('lock_observations'), list) and row['lock_observations'] and
                all(item.get('digest') == digest for item in row['lock_observations']),
                'actual Server GC lock does not identify the independently selected image')
        require(row.get('selected_unique_retained') is retained and row.get('selected_image_retained') is retained and
                row.get('remaining_generation_preserved') is True and row.get('observer_outside_instance') is True and
                row.get('image_lock', {}).get('locked') is retained,
                'actual Server image GC is not bound to its observed lifetime')
    terminal = value.get('terminal', {})
    child = terminal.get('launchd', {})
    require(type(terminal.get('returncode')) is int and terminal['returncode'] == -signal.SIGKILL and
            terminal.get('parent_reaped') is True and terminal.get('terminal_stdout_empty') is True and
            terminal.get('stdout_records') == 3 and child.get('pid') == value['ready']['native_client_pid'] and
            child.get('reaped') is True and child.get('adopted_by_observer') is False and
            child.get('returncode') is None and value.get('prefix_cleanup', {}).get('exact_root_retired') is True,
            'actual Server or client termination/reap evidence differs')
    require(size <= MAX_RESULT, f'actual Server proof exceeds its bounded receipt: {size} > {MAX_RESULT}')
    command_records(value)


cleanup_step = startup.cleanup_step
close_case_actor = startup.close_case_actor


def retire_case(result, actor, owners, *, prefix, prefix_pin, case_root, pin, uid, gid):
    """Release independent handles, but never remove trees after uncertain retirement."""
    cleanup = None
    try:
        for owner in owners:
            if owner is not None:
                with cleanup_step(result):
                    owner.close()
        if actor is not None:
            close_case_actor(result, actor)
        if 'cleanup_error' not in result:
            with cleanup_step(result):
                if prefix is not None and prefix_pin is not None:
                    cleanup = cleanup_prefix(prefix, prefix_pin, uid, gid)
                    result['prefix_fixture_removed'] = not prefix.exists()
                    require(result['prefix_fixture_removed'], 'writable prefix survived bounded cleanup')
                if case_root is not None and pin is not None:
                    native.cleanup(case_root, pin)
                    result['root_fixture_removed'] = not case_root.exists()
                    require(result['root_fixture_removed'], 'fixture root survived bounded cleanup')
    finally:
        for descriptor in (pin, prefix_pin):
            if descriptor is not None:
                with cleanup_step(result):
                    os.close(descriptor)
    return cleanup


def run_case(root, fixture, uid, gid, *, memory_proc_root=None):
    result = {'kind': 'darling-composefs-actual-native-server', 'name': 'server-normal', 'status': 'failed',
        'server_startup_joined': False, 'all_children_reaped': False, 'namespace_retired': False,
        'root_fixture_removed': False, 'prefix_fixture_removed': False, 'commands': [], **QUALIFICATIONS}
    actor = case_root = pin = prefix = prefix_pin = inputs = memory_owner = None
    try:
        require(uid == gid == 1001 and root.parent == Path('/root'), 'unexpected actual Server fixture context')
        supplied = fixture['server_startup']
        counted_read = supplied.get('counted_read_fixture', False)
        require(type(counted_read) is bool, 'invalid counted-read fixture selection')
        require((memory_proc_root is not None) is counted_read,
                'fixture memory owner must be explicitly selected with counted delivery')
        executable, receipt_path = Path(supplied['fixture']), Path(supplied['receipt'])
        binary = backing.read_regular(executable, MAX_BINARY)
        receipt_raw = backing.read_regular(receipt_path, MAX_RECEIPT)
        require(binary[:4] == b'\x7fELF' and sha256(binary) == supplied['fixture_sha256'] and
                sha256(receipt_raw) == supplied['receipt_sha256'], 'actual Server fixture/build receipt changed')
        result['build'] = {'receipt': json.loads(receipt_raw), 'receipt_file': reference(receipt_raw),
                           'fixture_binary': reference(binary)}
        validate_build(result['build'])
        case_root = Path(tempfile.mkdtemp(prefix='darling-image-control-', dir='/root'))
        pin = os.open(case_root, native.DIRECTORY)
        state = os.fstat(pin)
        result['fixture'] = {'path': str(case_root), 'identity': list(shared.identity(state)),
                             'uid': state.st_uid, 'gid': state.st_gid, 'mode': stat.S_IMODE(state.st_mode)}
        prefix = Path(tempfile.mkdtemp(prefix='darling-server-prefix-', dir='/tmp'))
        prefix_pin = os.open(prefix, native.DIRECTORY)
        os.fchown(prefix_pin, uid, gid)
        (prefix / 'mount').mkdir(mode=0o700)
        result['prefix_fixture'] = {'path': str(prefix), 'identity': list(shared.identity(os.fstat(prefix_pin))),
                                    'uid': uid, 'gid': gid, 'mode': 0o700}
        outer = Path('/proc/self/mountinfo').read_bytes()
        namespace = startup.namespace_identity('self')
        probe = backing.Probe(fixture['probe'], fixture['runtime'], result['commands'])
        inputs = startup.installation_fixture(case_root, fixture, probe, 'normal', uid, gid)
        # The writable ordinary-owned legacy prefix must not expose another
        # copy of image A's private payload. Keep the real overlay/pinned pair,
        # using a separate empty lower solely for Server socket/log ownership.
        inputs['legacy_lower'] = case_root / 'legacy-lower'
        inputs['legacy_lower'].mkdir(mode=0o700)
        lower_state = inputs['legacy_lower'].stat()
        result['legacy_lower'] = {'path': str(inputs['legacy_lower']),
            'identity': list(shared.identity(lower_state)), 'uid': lower_state.st_uid,
            'gid': lower_state.st_gid, 'mode': stat.S_IMODE(lower_state.st_mode),
            'entries': sorted(os.listdir(inputs['legacy_lower']))}
        image, selection = inputs['image'], inputs['selection']
        result.update(build_images=inputs['built'], external_objects=inputs['parts'], selector=inputs['selector'],
            independently_selected_digest=image['digest'], installed_helper_sha256=inputs['helper_sha256'])
        command = [fixture['runtime']['loader'], '--library-path', fixture['runtime']['library_path'], str(executable),
            '--installed', str(inputs['generation']), selection['generation_id'], selection['manifest_sha256'],
            str(inputs['image_path']), image['digest'], str(inputs['target']), str(uid), str(gid),
            str(inputs['installed']), str(inputs['legacy_lower']), str(prefix / 'mount')]
        if counted_read:
            memory_owner = FixtureMemoryOwner(memory_proc_root, uid, gid)
            command.extend(['--memory-owner-fd', str(memory_owner.identity[0]), '--counted-read-fixture'])
        result['command'] = command
        actor = startup.Actor(command, memory_owner_socket=memory_owner.child if memory_owner else None)
        if memory_owner is not None:
            memory_owner.child.close()
        result['initial'] = actor.receive()
        result['instance'] = startup.instance_observation(actor, result['initial'], uid, gid, namespace,
            memory_owner_channel=memory_owner.identity if memory_owner else None)
        actor.release(b'M')
        result['ready'] = actor.receive(seconds=35)
        result['owner'] = owner_observation(actor, result['ready'], result['initial'], inputs, prefix,
                                            uid, gid, result['instance']['namespace'], counted_read=counted_read)
        result['remove_ref'] = probe.call('remove-ref', inputs['repo'], 'a')
        result['live_gc'] = startup.gc_observation(probe, inputs['repo'], image['digest'], inputs['parts'],
                                                  inputs['built']['images'], retained=True)
        actor.release(b'G')
        if memory_owner is not None:
            result['memory_owner_handoff'] = memory_owner.capture(actor)
        result['observations'] = validate_final(actor.receive(seconds=40), counted_read=counted_read)
        if memory_owner is not None:
            memory_owner.observe_retirement(actor)
        actor.kill_parent()
        result['terminal'] = actor.finish(-signal.SIGKILL)
        close_case_actor(result, actor)
        actor = None
        require(result['all_children_reaped'], 'actual Server actor teardown failed')
        result['supervisor_teardown_observed'] = True
        result['selector']['after'] = startup.selector_observation(inputs['installed'] / 'selection.json')
        startup.validate_selector(result, invocation='--installed')
        result['retired_gc'] = startup.gc_observation(probe, inputs['repo'], image['digest'], inputs['parts'],
                                                     inputs['built']['images'], retained=False)
        require(not list(inputs['target'].iterdir()) and not list((prefix / 'mount').iterdir()) and
                startup.namespace_identity('self') == namespace and Path('/proc/self/mountinfo').read_bytes() == outer,
                'actual Server mount escaped its retired instance')
        require(backing.read_regular(executable, MAX_BINARY) == binary and
                backing.read_regular(receipt_path, MAX_RECEIPT) == receipt_raw and
                sha256(backing.read_regular(inputs['helper'], backing.MAX_PROBE)) == inputs['helper_sha256'],
                'actual Server build inputs or fixed helper changed')
        require(shared.identity(inputs['legacy_lower'].stat()) == shared.identity(lower_state) and
                not os.listdir(inputs['legacy_lower']), 'empty legacy lower changed during actual Server execution')
        result.update(namespace_retired=True, outside_mountpoint_empty=True, outer_mounts_unchanged=True,
                      executables_unchanged=True, legacy_lower_unchanged=True, status='completed')
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        result.update(error=type(error).__name__ + ': ' + str(error))
        if actor is not None:
            result['actor_diagnostics'] = actor.diagnostics(collect_stderr=True)
    finally:
        cleanup = retire_case(result, actor, (memory_owner,), prefix=prefix, prefix_pin=prefix_pin,
                              case_root=case_root, pin=pin, uid=uid, gid=gid)
        if cleanup is not None:
            result['prefix_cleanup'] = cleanup
    result['server_startup_joined'] = result['status'] == 'completed' and result['root_fixture_removed'] and \
        result['prefix_fixture_removed'] and result['all_children_reaped']
    backing.compact_command_duplicates(result)
    if result['server_startup_joined']:
        try:
            result = fit_server_commands(result)
            validate_result(result, counted_read=counted_read)
        except (ValueError, KeyError, TypeError) as error:
            # Return every measured phase even when the final evidence join
            # refuses; the enclosing authority report owns failure transport.
            result.update(status='failed', server_startup_joined=False,
                          error=type(error).__name__ + ': ' + str(error))
    return result
