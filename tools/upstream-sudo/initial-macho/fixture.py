#!/usr/bin/env python3
"""Initial Mach-O cases composed with the existing selected-startup observer.

Only the native entry point and bounded guest command output differ. The
instance, coordinator, descriptor, sibling-denial and GC observations are the
same existing functions. Their compact summaries are emitted after validation;
hashes identify the complete observations, without duplicating build receipts.
"""
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import tempfile
import time

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


contract = load('initial_macho_fixture_contract', HERE / 'contract.py')
server = load('initial_macho_selected_server', HERE.parent / 'composefs-backing/server.py')
startup, backing, native, shared = server.startup, server.backing, server.native, server.shared
require, encoded, reference = contract.require, contract.encoded, contract.reference
POLICY = 'POLICY_COMMAND tag=caller ruid=0 euid=0 rgid=0 egid=0'
MEMORY = 'MACH_VM_SHARED_MAP zero_fill=1 shared_writes=1 aligned=1 mappings_released=1 port_released=1'
STREAMS = 'MACH_STARTUP_STREAMS stdin_payload=1 stdin_eof=1 metadata=1 direction=1 alias=1 dup2=1 cloexec=1 nonblock=1 close=1 stderr=1'
STREAM_STDERR = b'MACH_STARTUP_STDERR\n'
STAT = 'MACH_READONLY_STAT device=301 uid=999 gid=888 size=42 generation=57 identity_stable=1 birth_absent=1 guard_fault=1 short_copy=1 legacy_parity=1 alias_survives_close=1 dispatch=1 invalid_fd=1 native_pipe=1 native_alias=1 native_refusals=1 path_stat=1 typed_path_stat=1 path_stat_dispatch=1 cwd_path_stat=1'
NATIVE_TRUE = ('actual_server_loop', 'original_child_checkin', 'actual_process_thread',
               'guest_root_credentials', 'selected_owner_retained', 'client_reaped', 'registries_retired')
CASE_TRUE = ('initial_descriptor_contract', 'independent_startup_observed', 'same_uid_sibling_refused',
             'selector_stable', 'live_generation_retained', 'retired_generation_collected',
             'remaining_generation_preserved', 'all_children_reaped', 'namespace_retired',
             'root_fixture_removed', 'prefix_fixture_removed', 'payload_unchanged')
MAX_RESULT = 24 * 1024


class InitialActor(startup.Actor):
    def receive_execution(self, *, seconds=45, startup_streams=False):
        """Consume the signed guest's identity and memory result, then its observer.

        The existing instance and readiness phases still use Actor.receive and
        its strict one-record-before-release rule. Only post-G output may have
        multiple lines in one pipe read. Refused images emit neither guest line.
        """
        require(type(startup_streams) is bool, 'invalid startup stream output selection')
        deadline, policy, memory, metadata = time.monotonic() + seconds, None, None, None
        streams = None
        while True:
            while b'\n' not in self.pending:
                self._read(deadline)
            raw, remainder = self.pending.split(b'\n', 1)
            self.pending = bytearray(remainder)
            if raw.startswith(b'POLICY_COMMAND '):
                require(policy is None and memory is None and raw.decode('ascii') == POLICY,
                        'unexpected or repeated initial policy output')
                policy = raw.decode('ascii')
                continue
            if raw.startswith(b'MACH_VM_SHARED_MAP '):
                require(policy == POLICY and memory is None and raw.decode('ascii') == MEMORY,
                        'unexpected, premature or repeated guest memory output')
                memory = raw.decode('ascii')
                continue
            if raw.startswith(b'MACH_READONLY_STAT '):
                require(policy == POLICY and memory == MEMORY and metadata is None and raw.decode('ascii') == STAT,
                        'unexpected, premature or repeated guest stat output')
                metadata = raw.decode('ascii')
                continue
            if raw.startswith(b'MACH_STARTUP_STREAMS '):
                require(startup_streams and metadata == STAT and streams is None and raw.decode('ascii') == STREAMS,
                        'unexpected, premature or repeated startup stream output')
                streams = raw.decode('ascii')
                continue
            value = json.loads(raw)
            require(isinstance(value, dict) and not self.pending, 'unexpected final initial-image output')
            self.last_record = bytes(raw); self.records.append(value)
            return (value, policy, memory, metadata, streams) if startup_streams else (value, policy, memory, metadata)


def validate_native(value, name, policy, memory, metadata, *, startup_streams=False, stream_output=None):
    require(type(startup_streams) is bool, 'invalid initial startup-stream selection')
    require(isinstance(value, dict) and set(value) == {'passed', 'case', 'checks', 'child_status',
        'signing_status', 'signing_policy', 'signing_initial_generation', 'signing_generation', *NATIVE_TRUE,
        'public_guest_file_syscalls_qualified', 'managed_exec_qualified'} |
        ({'startup_streams'} if startup_streams else set()) and value['passed'] is True and
        value['case'] == name and type(value['checks']) is int and value['checks'] > 0 and
        all(value[key] is True for key in NATIVE_TRUE), 'actual initial Mach-O execution is incomplete')
    expected_status = {'signed': 3, 'unsigned': 1, 'tampered': 2}[name]
    require(type(value['signing_status']) is int and value['signing_status'] == expected_status and
        type(value['signing_policy']) is int and value['signing_policy'] == 2 and
        type(value['signing_initial_generation']) is int and 0 < value['signing_initial_generation'] < 2**64 and
        type(value['signing_generation']) is int and value['signing_generation'] == value['signing_initial_generation'] and
        type(value['child_status']) is int and value['child_status'] == (0 if name == 'signed' else 1 << 8) and
        policy == (POLICY if name == 'signed' else None) and
        memory == (MEMORY if name == 'signed' else None) and
        metadata == (STAT if name == 'signed' else None) and
        value['public_guest_file_syscalls_qualified'] is False and value['managed_exec_qualified'] is False,
        'initial image signature, termination, credentials, guest memory result or qualification differ')
    if startup_streams:
        validate_native_streams(value.get('startup_streams'), name, stream_output)
    else:
        require(stream_output is None, 'unrequested initial startup stream output')
    return value


def validate_native_streams(value, name, stream_output):
    flags = ('stdin_payload_sent', 'stdin_peer_closed', 'stdout_eof', 'stderr_eof')
    require(isinstance(value, dict) and set(value) == set(flags) |
            {'stdout_bytes', 'stderr_bytes', 'stdout_sha256', 'stderr_sha256', 'guest_contract_completed'} and
            all(value[key] is True for key in flags) and
            value['guest_contract_completed'] is (name == 'signed'),
            'startup stream handoff, guest execution or endpoint retirement is incomplete')
    stdout = ((POLICY + '\n' + MEMORY + '\n' + STAT + '\n' + STREAMS + '\n').encode('ascii')
              if name == 'signed' else b'')
    for channel in ('stdout', 'stderr'):
        contract.validate_reference({'bytes': value[channel + '_bytes'], 'sha256': value[channel + '_sha256']},
                                    startup.MAX_OUTPUT)
    require(reference(stdout) == {'bytes': value['stdout_bytes'], 'sha256': value['stdout_sha256']} and
            stream_output == (STREAMS if name == 'signed' else None),
            'startup stdout is not the complete observed guest contract')
    if name == 'signed':
        require(reference(STREAM_STDERR) == {'bytes': value['stderr_bytes'], 'sha256': value['stderr_sha256']},
                'startup stderr did not carry the distinct guest bytes')
    else:
        require(value['stderr_bytes'] > 0, 'refused startup image omitted signing diagnostics')
    return value


def observation_summary(initial, instance, ready, owner, *, startup_streams=False):
    # The complete existing observer checks have already run. Keep the actual
    # identities and FD inventories inline, with a reference for every larger
    # source observation. These references are diagnostic, never authorities.
    server.validate_ready(ready, initial, owner, startup_streams=startup_streams)
    sibling = owner['same_uid_sibling']
    require(sibling.get('reaped') is True, 'same-UID sibling did not retire')
    result = {'host_pid': ready['host_pid'], 'child_pid': ready['native_client_pid'],
        'server_credentials': owner['independent_credentials'], 'child_credentials': owner['client_credentials'],
        'server_descriptors': owner['descriptors']['descriptors'],
        'child_descriptors': owner['client_descriptors']['descriptors'],
        'pidfd_processes': owner['pidfd_processes'], 'prefix': owner['prefix'],
        'root_fd': ready['root_fd'], 'native_dumpable': ready['dumpable'],
        'namespace_reservation_fd': ready['namespace_reservation_fds'][0],
        'namespace_reservation_exclusive': owner['namespace_reservation_exclusive'],
        'client_has_no_backing_descriptor': owner['client_has_no_backing_descriptor'],
        'legacy_prefix_has_no_private_payload': owner['legacy_prefix_has_no_private_payload'],
        'phases': {name: reference(encoded(value)) for name, value in
            (('initial', initial), ('instance', instance), ('ready', ready), ('owner', owner))}}
    if startup_streams:
        result.update(startup_pipe_fds=ready['startup_pipe_fds'],
                      startup_pipe_inventory=owner['startup_pipe_inventory'])
    return result


def validate_external(value, *, startup_streams=False):
    require(type(startup_streams) is bool, 'invalid independent startup stream selection')
    require(isinstance(value, dict) and set(value) == {'host_pid', 'child_pid', 'server_credentials',
        'child_credentials', 'server_descriptors', 'child_descriptors', 'pidfd_processes', 'prefix',
        'root_fd', 'native_dumpable', 'namespace_reservation_fd', 'namespace_reservation_exclusive',
        'client_has_no_backing_descriptor', 'legacy_prefix_has_no_private_payload', 'phases'} |
        ({'startup_pipe_fds', 'startup_pipe_inventory'} if startup_streams else set()),
        'initial independent startup summary differs')
    require(type(value['host_pid']) is int and type(value['child_pid']) is int and
        value['host_pid'] > 1 and value['child_pid'] > 1 and value['host_pid'] != value['child_pid'] and
        value['native_dumpable'] == 0 and value['namespace_reservation_exclusive'] is True and
        value['client_has_no_backing_descriptor'] is True and
        value['legacy_prefix_has_no_private_payload'] is True and
        value['prefix'] == {'uid': 1001, 'gid': 1001, 'mode': 0o700, 'socket_mode': 0o600},
        'independently observed original child or confinement differs')
    for key in ('server_credentials', 'child_credentials'):
        row = value[key]
        require(isinstance(row, dict) and row.get('uids') == [1001] * 4 and row.get('gids') == [1001] * 4 and
            row.get('groups') == [1001] and isinstance(row.get('capabilities'), dict) and row['capabilities'] and
            not any(row['capabilities'].values()) and row.get('no_new_privileges') == 1,
            'independent native credentials differ')
    for key, count in (('server_descriptors', 20 if startup_streams else 14), ('child_descriptors', 4)):
        row = value[key]
        require(isinstance(row, list) and len(row) == count and row == sorted(set(row)) and row[:3] == [0, 1, 2] and
            all(type(item) is int and item >= 0 for item in row), 'initial descriptor inventory differs')
    require(value['root_fd'] in value['server_descriptors'] and value['root_fd'] > 2 and
        type(value['namespace_reservation_fd']) is int and value['namespace_reservation_fd'] > 2 and
        value['namespace_reservation_fd'] in value['server_descriptors'] and
        value['namespace_reservation_fd'] != value['root_fd'] and
        str(value['namespace_reservation_fd']) not in value['pidfd_processes'] and
        isinstance(value['pidfd_processes'], dict) and len(value['pidfd_processes']) == 2 and
        all(re.fullmatch('[0-9]+', key) and int(key) in value['server_descriptors'] and pid == value['child_pid']
            for key, pid in value['pidfd_processes'].items()) and
        set(value['phases']) == {'initial', 'instance', 'ready', 'owner'}, 'original child pidfd binding differs')
    if startup_streams:
        server.validate_startup_pipe_inventory(value['startup_pipe_inventory'], value['startup_pipe_fds'],
                                               value['server_descriptors'], value['child_descriptors'])
    for row in value['phases'].values():
        contract.validate_reference(row, 128 * 1024)


def run_case(root, fixture, uid, gid, name):
    binding = fixture['initial_macho']
    streams = binding.get('startup_pipe_streams', False)
    result = {'name': name, 'status': 'failed', 'image': binding['images'][name],
              **{key: False for key in CASE_TRUE}}
    actor = case_root = pin = prefix = prefix_pin = None
    commands = []
    try:
        require(uid == gid == 1001 and root.parent == Path('/root'), 'unexpected initial Mach-O fixture context')
        contract.verify_payload(binding, contract.PAYLOAD)
        case_root = Path(tempfile.mkdtemp(prefix='darling-image-control-', dir='/root'))
        pin = os.open(case_root, native.DIRECTORY)
        prefix = Path(tempfile.mkdtemp(prefix='darling-server-prefix-', dir='/tmp'))
        prefix_pin = os.open(prefix, native.DIRECTORY); os.fchown(prefix_pin, uid, gid)
        (prefix / 'mount').mkdir(mode=0o700)
        outer, namespace = Path('/proc/self/mountinfo').read_bytes(), startup.namespace_identity('self')
        probe = backing.Probe(fixture['probe'], fixture['runtime'], commands)
        inputs = startup.installation_fixture(case_root, fixture, probe, 'normal', uid, gid)
        inputs['legacy_lower'] = case_root / 'legacy-lower'; inputs['legacy_lower'].mkdir(mode=0o700)
        lower_identity = shared.identity(inputs['legacy_lower'].stat())
        selected = inputs['selection']
        command = [fixture['runtime']['loader'], '--library-path', fixture['runtime']['library_path'],
            str(contract.PAYLOAD / 'initial-macho-test'), '--installed', str(inputs['generation']),
            selected['generation_id'], selected['manifest_sha256'], str(inputs['image_path']),
            inputs['image']['digest'], str(inputs['target']), str(uid), str(gid), str(inputs['installed']),
            str(inputs['legacy_lower']), str(prefix / 'mount'), '--initial-macho',
            str(contract.PAYLOAD / 'runtime' / contract.MLDR), str(contract.PAYLOAD / 'runtime'),
            str(contract.PAYLOAD / 'images' / name), binding['images'][name]['sha256'], name]
        if streams:
            command.append('--startup-pipe-streams')
        result['command'] = reference(encoded(command))
        actor = InitialActor(command)
        initial = actor.receive()
        instance = startup.instance_observation(actor, initial, uid, gid, namespace)
        actor.release(b'M'); ready = actor.receive(seconds=35)
        owner = server.owner_observation(actor, ready, initial, inputs, prefix, uid, gid, instance['namespace'],
                                         startup_streams=streams)
        result['external'] = observation_summary(initial, instance, ready, owner, startup_streams=streams)
        validate_external(result['external'], startup_streams=streams)
        result.update(independent_startup_observed=True, same_uid_sibling_refused=True)
        probe.call('remove-ref', inputs['repo'], 'a')
        live = startup.gc_observation(probe, inputs['repo'], inputs['image']['digest'], inputs['parts'], inputs['built']['images'], retained=True)
        result['live_gc'] = reference(encoded(live)); result['live_generation_retained'] = True
        actor.release(b'G')
        output = actor.receive_execution(startup_streams=streams)
        observed, policy, memory, metadata = output[:4]
        stream_output = output[4] if streams else None
        result['native'] = validate_native(observed, name, policy, memory, metadata,
                                          startup_streams=streams, stream_output=stream_output)
        result.update(policy_output=policy, memory_output=memory, stat_output=metadata)
        if streams:
            result['stream_output'] = stream_output
        # The initial carrier is consumed by the real loader before any guest
        # code. Successful registration plus the bounded source/ownership gate
        # is required in every case, including the two refused images.
        result['initial_descriptor_contract'] = True
        actor.kill_parent(); terminal = actor.finish(-signal.SIGKILL); actor.close(); actor = None
        require(terminal['parent_reaped'] is True and terminal['launchd']['reaped'] is True and
            terminal['terminal_stdout_empty'] is True, 'initial native processes did not retire')
        stderr = terminal['stderr']
        if name != 'signed':
            problem = 'is missing' if name == 'unsigned' else 'is not valid'
            require('refusing to run it: its code signature ' + problem in stderr,
                    'negative initial image did not report its signing refusal')
        require('FAIL initial Mach-O' not in stderr, 'native initial fixture reported a failure')
        if streams:
            recorded = result['native']['startup_streams']
            require(reference(stderr.encode()) == {'bytes': recorded['stderr_bytes'],
                                                  'sha256': recorded['stderr_sha256']},
                    'independent stderr differs from the retired startup channel')
        result['terminal'] = {'returncode': terminal['returncode'], 'stderr': reference(stderr.encode()),
                              'child_reaped': True, 'parent_reaped': True}
        result['all_children_reaped'] = True
        inputs['selector']['after'] = startup.selector_observation(inputs['installed'] / 'selection.json')
        selector_row = {'name': 'normal', 'selector': inputs['selector'],
            'fixture': {'path': str(case_root)}, 'independently_selected_digest': inputs['image']['digest'],
            'installed_helper_sha256': inputs['helper_sha256'], 'command': command[:command.index('--initial-macho')]}
        startup.validate_selector(selector_row, invocation='--installed')
        result['selector'] = reference(encoded(selector_row)); result['selector_stable'] = True
        retired = startup.gc_observation(probe, inputs['repo'], inputs['image']['digest'], inputs['parts'], inputs['built']['images'], retained=False)
        result['retired_gc'] = reference(encoded(retired))
        result.update(retired_generation_collected=True, remaining_generation_preserved=True)
        require(not list(inputs['target'].iterdir()) and not list((prefix / 'mount').iterdir()) and
            startup.namespace_identity('self') == namespace and Path('/proc/self/mountinfo').read_bytes() == outer and
            shared.identity(inputs['legacy_lower'].stat()) == lower_identity and not os.listdir(inputs['legacy_lower']),
            'initial launch changed the outer namespace or empty legacy lower')
        contract.verify_payload(binding, contract.PAYLOAD)
        result.update(namespace_retired=True, payload_unchanged=True, status='completed')
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        result['error'] = type(error).__name__ + ': ' + str(error)
        if actor is not None:
            result['actor_diagnostics'] = actor.diagnostics()
    finally:
        try:
            if actor is not None:
                actor.close(); result['all_children_reaped'] = True
            if prefix is not None and prefix_pin is not None:
                cleanup = server.cleanup_prefix(prefix, prefix_pin, uid, gid)
                result['prefix_cleanup'] = reference(encoded(cleanup))
                result['prefix_fixture_removed'] = not prefix.exists()
            if case_root is not None and pin is not None:
                native.cleanup(case_root, pin); result['root_fixture_removed'] = not case_root.exists()
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            result.update(status='failed', cleanup_error=type(error).__name__ + ': ' + str(error))
        finally:
            for descriptor in (pin, prefix_pin):
                if descriptor is not None:
                    os.close(descriptor)
        result['commands'] = reference(encoded(commands))
    return result


def validate_result(result, binding=None):
    streams = isinstance(result, dict) and 'startup_pipe_streams_qualified' in result
    require(isinstance(result, dict) and set(result) == {'format', 'status', 'binding', 'case_count', 'cases',
        'initial_macho_joined', 'macho_initial_execution_qualified', *contract.FALSE_SCOPES} |
        ({'startup_pipe_streams_qualified'} if streams else set()) and
        (not streams or result['startup_pipe_streams_qualified'] is True) and
        type(result['format']) is int and result['format'] == (3 if streams else 2) and result['status'] == 'completed' and
        type(result['case_count']) is int and result['case_count'] == 3 and
        result['initial_macho_joined'] is True and result['macho_initial_execution_qualified'] is True and
        all(result[key] is False for key in contract.FALSE_SCOPES), 'initial Mach-O qualification is incomplete or widened')
    contract.validate_reference(result['binding'], contract.MAX_RECEIPT)
    if binding is not None:
        contract.validate_binding(binding)
        require(result['binding'] == reference(encoded(binding)) and
                streams is binding.get('startup_pipe_streams', False),
                'initial execution does not join bound payload or startup-stream profile')
    require(isinstance(result['cases'], list) and [row.get('name') for row in result['cases']] == list(contract.CASES),
        'initial positive/negative execution cases differ')
    for row in result['cases']:
        require(isinstance(row, dict) and set(row) == {'name', 'status', 'image', *CASE_TRUE,
            'command', 'commands', 'external', 'live_gc', 'native', 'policy_output', 'memory_output', 'stat_output', 'terminal',
            'selector', 'retired_gc', 'prefix_cleanup'} | ({'stream_output'} if streams else set()) and row['status'] == 'completed' and
            all(row[key] is True for key in CASE_TRUE), 'initial execution case or cleanup incomplete')
        validate_native(row['native'], row['name'], row['policy_output'], row['memory_output'], row['stat_output'],
                        startup_streams=streams, stream_output=row.get('stream_output'))
        validate_external(row['external'], startup_streams=streams)
        for key in ('image', 'command', 'commands', 'live_gc', 'selector', 'retired_gc', 'prefix_cleanup'):
            contract.validate_reference(row[key], contract.MAX_FILE)
        terminal = row['terminal']
        require(isinstance(terminal, dict) and set(terminal) == {'returncode', 'stderr', 'child_reaped', 'parent_reaped'} and
            terminal['returncode'] == -signal.SIGKILL and terminal['child_reaped'] is True and terminal['parent_reaped'] is True,
            'initial fixture supervisor retirement incomplete')
        contract.validate_reference(terminal['stderr'], startup.MAX_OUTPUT)
        if streams:
            native_streams = row['native']['startup_streams']
            require(terminal['stderr'] == {'bytes': native_streams['stderr_bytes'],
                                           'sha256': native_streams['stderr_sha256']},
                    'startup stream receipt does not join independently observed stderr')
        if binding is not None:
            require(row['image'] == binding['images'][row['name']], 'executed initial image does not join core build')
    require(len(encoded(result)) <= MAX_RESULT, 'initial execution receipt exceeds bounded transport profile')
    return result


def run_cases(root, fixture, uid, gid):
    binding = contract.validate_binding(fixture['initial_macho'])
    rows = [run_case(Path(root), fixture, uid, gid, name) for name in contract.CASES]
    passed = all(row['status'] == 'completed' and all(row[key] is True for key in CASE_TRUE) for row in rows)
    streams = binding.get('startup_pipe_streams', False)
    result = {'format': 3 if streams else 2, 'status': 'completed' if passed else 'failed', 'binding': reference(encoded(binding)),
        'case_count': len(rows), 'cases': rows, 'initial_macho_joined': passed,
        'macho_initial_execution_qualified': passed, **{key: False for key in contract.FALSE_SCOPES}}
    if streams:
        result['startup_pipe_streams_qualified'] = passed
    if passed:
        validate_result(result, binding)
    return result
