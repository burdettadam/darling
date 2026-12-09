#!/usr/bin/env python3
"""Bounded native Server/registered Process proof, composed into authority.py.

The ELF fixture executes the actual Server constructor and loop with generated
RPC wrappers. It retains internal filesystem observations and exercises the
authenticated read-only descriptor transport on actual registered objects.
It does not execute launchd, a Mach-O guest,
public Darwin filesystem syscalls, or the production main executable.
"""
import errno
import fcntl
import json
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import tempfile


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
READONLY_PROTOCOL = {'format': 4, 'protocol_version': 1, 'path_maximum': 4095,
                     'read_limit': 4096, 'capabilities': 65535}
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
    'fault_before_delivery_preserved', 'short_delivery_counted')
COUNTED_READ_UNQUALIFIED = ('runtime_qualified', 'public_sequential_read_qualified',
                           'general_mapping_qualified')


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
    expected = (set(READONLY_PROTOCOL) | set(READONLY_OBSERVATIONS) |
                set(READONLY_UNQUALIFIED) | {'regular_stat'})
    require(isinstance(value, dict) and set(value) == expected,
            'actual read-only descriptor transport record is absent or has unexpected fields')
    require(all(type(value.get(key)) is int and value[key] == expected_value
                for key, expected_value in READONLY_PROTOCOL.items()) and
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


def validate_ready(ready, initial, owner=None):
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


def owner_observation(actor, ready, initial, inputs, prefix, uid, gid, namespace):
    validate_ready(ready, initial)
    require(ready['host_pid'] == actor.pid and ready['native_client_pid'] == actor.launchd_pid,
            'actual Server record differs from pinned native processes')
    roots, controls = ready['root_fds'], ready['protocol_fds']
    legacy, pidfds = ready['startup_directory_fds'], ready['child_guard_fds'] + ready['startup_process_fds']
    namespace_fds, servers = ready['namespace_reservation_fds'], ready['server_fds']
    observed = startup.descriptor_observation(actor.pid,
        [0, 1, 2] + roots + controls + legacy + pidfds + namespace_fds + servers,
        socket_fds=controls, path_fds=roots + legacy, pid_fds=pidfds)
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
    for descriptor in servers + namespace_fds:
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
    value = {'independent_credentials': startup.ordinary_credentials(actor.pid, uid, gid),
        'client_credentials': startup.ordinary_credentials(actor.launchd_pid, uid, gid),
        'descriptors': observed, 'pidfd_processes': processes,
        'client_descriptors': startup.descriptor_observation(actor.launchd_pid,
            [0, 1, 2, initial['child_control_fd']], socket_fds=[initial['child_control_fd']]),
        'namespace_unchanged': True, 'initial_process_lifetime_retained': True,
        'legacy_directories_separate_from_private_image': True, 'client_has_no_backing_descriptor': True,
        'legacy_prefix_has_no_private_payload': True, 'namespace_reservation_exclusive': True,
        'legacy_lower_identity': list(shared.identity(lower_state)),
        'prefix': {'uid': prefix_state.st_uid, 'gid': prefix_state.st_gid,
                   'mode': stat.S_IMODE(prefix_state.st_mode), 'socket_mode': stat.S_IMODE(socket_state.st_mode)},
        'same_uid_sibling': native.sibling(uid, gid, inputs['target'], ready)}
    validate_ready(ready, initial, value)
    return value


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
                   'upper/private', 'upper/private/var', 'upper/private/var/log'}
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
    validate_build(value.get('build'), binding)
    validate_final({'passed': True, 'observations': value.get('observations')}, counted_read=counted_read)
    command = value.get('command', [])
    require(isinstance(command, list) and
            command.count('--counted-read-fixture') == (1 if counted_read else 0) and
            (not counted_read or command[-1] == '--counted-read-fixture'),
            'counted-read fixture invocation differs from its selected profile')
    validate_ready(value.get('ready'), value.get('initial'), value.get('owner', {}))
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
    require(len(encoded(value)) <= MAX_RESULT, 'actual Server proof exceeds its bounded receipt')


def run_case(root, fixture, uid, gid):
    result = {'kind': 'darling-composefs-actual-native-server', 'name': 'server-normal', 'status': 'failed',
        'server_startup_joined': False, 'all_children_reaped': False, 'namespace_retired': False,
        'root_fixture_removed': False, 'prefix_fixture_removed': False, 'commands': [], **QUALIFICATIONS}
    actor = case_root = pin = prefix = prefix_pin = inputs = None
    try:
        require(uid == gid == 1001 and root.parent == Path('/root'), 'unexpected actual Server fixture context')
        supplied = fixture['server_startup']
        counted_read = supplied.get('counted_read_fixture', False)
        require(type(counted_read) is bool, 'invalid counted-read fixture selection')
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
            command.append('--counted-read-fixture')
        result['command'] = command
        actor = startup.Actor(command)
        result['initial'] = actor.receive()
        result['instance'] = startup.instance_observation(actor, result['initial'], uid, gid, namespace)
        actor.release(b'M')
        result['ready'] = actor.receive(seconds=35)
        result['owner'] = owner_observation(actor, result['ready'], result['initial'], inputs, prefix,
                                            uid, gid, result['instance']['namespace'])
        result['remove_ref'] = probe.call('remove-ref', inputs['repo'], 'a')
        result['live_gc'] = startup.gc_observation(probe, inputs['repo'], image['digest'], inputs['parts'],
                                                  inputs['built']['images'], retained=True)
        actor.release(b'G')
        result['observations'] = validate_final(actor.receive(seconds=40), counted_read=counted_read)
        actor.kill_parent()
        result['terminal'] = actor.finish(-signal.SIGKILL)
        actor.close()
        actor = None
        result.update(all_children_reaped=True, supervisor_teardown_observed=True)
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
            result['actor_diagnostics'] = actor.diagnostics()
    finally:
        try:
            if actor is not None:
                actor.close()
                result['all_children_reaped'] = True
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            result.update(status='failed', cleanup_error=type(error).__name__ + ': ' + str(error))
        try:
            require('cleanup_error' not in result, 'actual Server resources have not retired before fixture cleanup')
            if prefix is not None and prefix_pin is not None:
                result['prefix_cleanup'] = cleanup_prefix(prefix, prefix_pin, uid, gid)
                result['prefix_fixture_removed'] = not prefix.exists()
            if case_root is not None and pin is not None:
                native.cleanup(case_root, pin)
                result['root_fixture_removed'] = not case_root.exists()
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            result.update(status='failed', cleanup_error=type(error).__name__ + ': ' + str(error))
        finally:
            for descriptor in (pin, prefix_pin):
                if descriptor is not None:
                    os.close(descriptor)
    result['server_startup_joined'] = result['status'] == 'completed' and result['root_fixture_removed'] and \
        result['prefix_fixture_removed'] and result['all_children_reaped']
    backing.compact_command_duplicates(result)
    if result['server_startup_joined']:
        try:
            validate_result(result, counted_read=counted_read)
        except (ValueError, KeyError, TypeError) as error:
            # Return every measured phase even when the final evidence join
            # refuses; the enclosing authority report owns failure transport.
            result.update(status='failed', server_startup_joined=False,
                          error=type(error).__name__ + ': ' + str(error))
    return result
