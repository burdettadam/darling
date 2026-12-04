#!/usr/bin/env python3
"""Observe one selected Composefs generation through an instance's lifetime.

This module is composed into authority.py's existing source-bound native run.
The C++ fixture launches/reaps the fixed upstream mount helper and exercises the
real typed capture/drop handoff. This observer stays outside each instance's
mount namespace. The installed production helper and live selector remain
unqualified; neither a helper success nor these fixture observations admits one.

Linux namespace descriptors pin the namespace after its last process exits:
https://man7.org/linux/man-pages/man7/namespaces.7.html. All mount and repository
operations use the already pinned upstream helper; no collector is implemented
here and no namespace reference is silently held by the GC observer.
"""
import ctypes
import json
import os
from pathlib import Path
import re
import selectors
import signal
import stat
import subprocess
import tempfile
import time


HERE = Path(__file__).resolve().parent


def load(name, path):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


backing = load('composefs_startup_backing', HERE / 'run.py')
native, shared = backing.native, backing.shared
require, encoded = backing.require, backing.encoded
CASES = ('normal', 'helper-failure', 'capture-failure', 'parent-kill', 'namespace-pin')
MAX_OUTPUT = 128 * 1024
MAX_RESULT = 160 * 1024
ENVIRONMENT = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'LANG': 'C'}


def _enter_instance():
    """Stand in for the existing instance namespace, before launchd's clone."""
    shared.bind_parent_lifetime(1)
    native.checked(native.LIBC.unshare(native.NEWNS), 'startup instance mount namespace')
    native.checked(native.LIBC.mount(ctypes.c_void_p(), ctypes.c_char_p(b'/'), ctypes.c_void_p(),
        ctypes.c_ulong(0x40000 | 16384), ctypes.c_void_p()), 'startup private mount propagation')


class Actor:
    """Bounded staged protocol with exact-process signalling and group cleanup."""
    def __init__(self, command, *, instance=True):
        self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, env=ENVIRONMENT, cwd='/', close_fds=True, bufsize=0,
            start_new_session=True, preexec_fn=_enter_instance if instance else None)
        self.pid = self.process.pid
        self.pidfd = None
        self.launchd_pid = None
        self.launchd_pidfd = None
        self.selector = selectors.DefaultSelector()
        self.pending = bytearray()
        self.error = bytearray()
        self.output_bytes = 0
        self.records = []
        self.reaped = False
        self.launchd_reaped = False
        try:
            self.pidfd = os.pidfd_open(self.pid)
            for name, stream in (('stdout', self.process.stdout), ('stderr', self.process.stderr)):
                os.set_blocking(stream.fileno(), False)
                self.selector.register(stream, selectors.EVENT_READ, name)
        except BaseException:
            self.close()
            raise

    def _read(self, deadline):
        remaining = deadline - time.monotonic()
        require(remaining > 0 and self.selector.get_map(), 'startup actor protocol deadline or premature EOF')
        events = self.selector.select(remaining)
        require(events, 'startup actor protocol deadline expired')
        for key, unused in events:
            block = os.read(key.fileobj.fileno(), 4096)
            if not block:
                self.selector.unregister(key.fileobj)
                continue
            self.output_bytes += len(block)
            require(self.output_bytes <= MAX_OUTPUT, 'startup actor output exceeds bound')
            (self.pending if key.data == 'stdout' else self.error).extend(block)

    def receive(self, *, seconds=20):
        deadline = time.monotonic() + seconds
        while b'\n' not in self.pending:
            self._read(deadline)
        raw, remainder = self.pending.split(b'\n', 1)
        require(not remainder, 'startup actor emitted a record before its release gate')
        self.pending.clear()
        value = json.loads(raw)
        require(isinstance(value, dict), 'startup actor record is not an object')
        self.records.append(value)
        return value

    def release(self, command):
        require(command in (b'M', b'C', b'G'), 'unknown startup release gate')
        require(not self.pending, 'startup actor has unconsumed output before release')
        require(os.write(self.process.stdin.fileno(), command) == 1, 'startup release write failed')

    def bind_launchd(self, pid):
        require(type(pid) is int and pid > 1 and pid != self.pid and self.launchd_pid is None,
                'invalid or repeated launchd identity')
        status = native.host_status(pid)
        require(int(status['Pid']) == pid and int(status['PPid']) == self.pid,
                'launchd readiness does not name this exact actor child')
        self.launchd_pidfd = os.pidfd_open(pid)
        self.launchd_pid = pid

    def kill_parent(self):
        signal.pidfd_send_signal(self.pidfd, signal.SIGKILL)

    def finish(self, expected, *, seconds=15):
        deadline = time.monotonic() + seconds
        while self.selector.get_map():
            self._read(deadline)
        require(not self.pending, 'startup actor emitted unexpected terminal stdout')
        status = self.process.wait(timeout=max(0.01, deadline - time.monotonic()))
        self.reaped = True
        require(status == expected, 'startup actor terminal status differs: ' + str(status))
        child = self._reap_launchd(deadline)
        return {'returncode': status, 'parent_reaped': True, 'launchd': child,
                'stderr': self.error.decode('utf-8', 'replace'), 'stdout_records': len(self.records),
                'terminal_stdout_empty': True}

    def _reap_launchd(self, deadline):
        if self.launchd_pid is None:
            return None
        poller = selectors.DefaultSelector()
        try:
            poller.register(self.launchd_pidfd, selectors.EVENT_READ)
            require(poller.select(max(0, deadline - time.monotonic())), 'launchd did not retire with its instance')
        finally:
            poller.close()
        try:
            waited, status = os.waitpid(self.launchd_pid, os.WNOHANG)
            require(waited == self.launchd_pid, 'retired launchd could not be reaped')
            exitcode = os.waitstatus_to_exitcode(status)
            adopted = True
        except ChildProcessError:
            exitcode, adopted = None, False
        self.launchd_reaped = True
        require(not Path('/proc', str(self.launchd_pid)).exists(), 'launchd remains visible after retirement')
        return {'pid': self.launchd_pid, 'reaped': True, 'adopted_by_observer': adopted,
                'returncode': exitcode}

    def close(self):
        # An invalid helper receipt can follow a successful mount. Kill the
        # entire still-owned instance group before reaping its leader; cleanup
        # never assumes that an unsuccessful receipt means no mount occurred.
        try:
            if not self.reaped:
                try:
                    os.killpg(self.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                self.process.wait(timeout=5)
                self.reaped = True
            if self.launchd_pidfd is not None and not self.launchd_reaped:
                try:
                    signal.pidfd_send_signal(self.launchd_pidfd, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                self._reap_launchd(time.monotonic() + 5)
            # Covers an invalid/absent initial record, before a child PID could
            # be trusted. The per-instance session is private to this actor.
            deadline = time.monotonic() + 5
            while True:
                try:
                    pid, unused = os.waitpid(-self.pid, os.WNOHANG)
                except ChildProcessError:
                    break
                if pid == 0:
                    require(time.monotonic() < deadline, 'instance descendants did not retire')
                    time.sleep(0.01)
        finally:
            self.selector.close()
            for descriptor in (self.pidfd, self.launchd_pidfd):
                if descriptor is not None:
                    os.close(descriptor)
            self.pidfd = self.launchd_pidfd = None
            for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
                if stream is not None:
                    stream.close()


def ordinary_credentials(pid, uid, gid):
    value = shared.credentials(pid)
    require(value['uids'] == [uid] * 4 and value['gids'] == [gid] * 4 and
            value['groups'] == [gid] and not any(value['capabilities'].values()) and
            value['no_new_privileges'] == 1, 'independent startup ordinary credentials differ')
    return value


def protocol_descriptors(value):
    descriptors = value.get('protocol_fds')
    require(isinstance(descriptors, list) and len(descriptors) == 1 and
            type(descriptors[0]) is int and descriptors[0] > 2,
            'startup owner did not declare exactly one launchd control descriptor')
    return descriptors


def descriptor_observation(pid, expected, *, socket_fds=()):
    base = Path('/proc', str(pid), 'fd')
    actual = sorted(int(name) for name in os.listdir(base))
    require(actual == sorted(expected), 'startup process retained unexpected descriptors')
    targets = {str(number): os.readlink(base / str(number)) for number in actual}
    require(all(targets[str(number)].startswith('socket:[') for number in socket_fds),
            'startup launchd control is not a socket')
    return {'descriptors': actual, 'targets': targets}


def namespace_identity(pid):
    value = os.stat('/proc/' + str(pid) + '/ns/mnt')
    return {'device': value.st_dev, 'inode': value.st_ino}


def instance_observation(actor, initial, uid, gid, outer_namespace):
    require(initial.get('phase') == 'instance' and type(initial.get('host_pid')) is int and
            initial['host_pid'] == actor.pid and initial.get('launchd_waiting') is True,
            'startup consumer did not expose its pre-mount instance phase')
    actor.bind_launchd(initial.get('launchd_pid'))
    owner_status = native.host_status(actor.pid)
    require(int(owner_status['PPid']) == os.getpid(), 'startup parent is not the direct observer child')
    owner_identity = shared.credentials(actor.pid)
    require(owner_identity['uids'] == owner_identity['gids'] == [0] * 4,
            'startup owner was not native root before mounting')
    namespace = namespace_identity(actor.pid)
    require(namespace != outer_namespace and namespace_identity(actor.launchd_pid) == namespace,
            'startup instance or launchd mount namespace differs')
    controls = protocol_descriptors(initial)
    child_control = initial.get('child_control_fd')
    require(type(child_control) is int and child_control > 2, 'launchd control descriptor is absent')
    child_status = native.host_status(actor.launchd_pid)
    require(child_status['NSpid'].split() == [str(actor.launchd_pid), '1'],
            'launchd is not PID 1 in the newly cloned child PID namespace')
    return {'namespace': namespace, 'owner_credentials': owner_identity,
            'owner_descriptors': descriptor_observation(actor.pid, [0, 1, 2] + controls, socket_fds=controls),
            'launchd_credentials': ordinary_credentials(actor.launchd_pid, uid, gid),
            'launchd_descriptors': descriptor_observation(actor.launchd_pid,
                [0, 1, 2, child_control], socket_fds=[child_control]),
            'launchd_waiting_before_mount': True, 'child_pid_namespace_init': True}


def helper_value(phase, selected, target, *, refused=False):
    value = phase.get('helper')
    if isinstance(value, str):
        require(len(value.encode('utf-8')) <= 65536, 'startup helper output exceeds bound')
        value = json.loads(value)
    require(isinstance(value, dict) and value.get('schema') == 1 and value.get('command') == 'mount' and
            value.get('ok') is (not refused) and phase.get('helper_reaped') is True,
            'startup helper result or retirement differs')
    if refused:
        require(phase.get('phase') == 'helper-refused' and phase.get('helper_returncode') == 2 and
                phase.get('child_reaped') is True and phase.get('child_status') == 0,
                'startup helper failure did not cancel and reap the waiting child')
    else:
        require(phase.get('phase') == 'mounted' and value.get('digest') == selected and
                value.get('target') == str(target) and value.get('userspace_handles_closed') is True and
                value.get('erofs_source_fd_required') is True and value.get('proc_source_fallback') is False,
                'startup helper did not report the selected closed-handle mount')
    return value


def owner_observation(actor, value, initial, target, uid, gid, namespace):
    require(value.get('ready') is True and value.get('startup_owner') is True and
            value.get('native_transition') is True and value.get('typed_handoff_completed') is True and
            value.get('startup_owner_consumed') is True and value.get('launchd_waiting') is True and
            value.get('host_pid') == actor.pid and value.get('launchd_pid') == actor.launchd_pid and
            value.get('dumpable') == 0 and type(value.get('retained_descriptors')) is int and
            value['retained_descriptors'] == 1, 'startup owner did not complete its confined typed handoff')
    roots = value.get('root_fds')
    require(isinstance(roots, list) and len(roots) == 1 and type(roots[0]) is int and roots[0] > 2 and
            value.get('root_fd') == roots[0], 'startup owner retained root inventory differs')
    controls = protocol_descriptors(value)
    require(controls == protocol_descriptors(initial) and roots[0] not in controls,
            'startup control or root ownership changed')
    observed = descriptor_observation(actor.pid, [0, 1, 2] + controls + roots, socket_fds=controls)
    require(observed['targets'][str(roots[0])] == str(target), 'startup owner retained a different root')
    require(namespace_identity(actor.pid) == namespace_identity(actor.launchd_pid) == namespace,
            'startup capture/drop changed the established instance namespace')
    child_control = initial['child_control_fd']
    return {'independent_credentials': ordinary_credentials(actor.pid, uid, gid),
            'descriptors': observed,
            'launchd_credentials': ordinary_credentials(actor.launchd_pid, uid, gid),
            'launchd_descriptors': descriptor_observation(actor.launchd_pid,
                [0, 1, 2, child_control], socket_fds=[child_control]),
            'no_data_descriptor_before_release': True, 'namespace_unchanged': True,
            'same_uid_sibling': native.sibling(uid, gid, target, value)}


def validate_owner_final(value, entry_count):
    require(isinstance(value, dict) and value.get('passed') is True, 'startup owner final result failed')
    observations = value.get('observations')
    require(isinstance(observations, dict) and type(observations.get('checks')) is int and
            observations['checks'] > 0 and type(observations.get('entry_count')) is int and
            observations['entry_count'] == entry_count and type(observations.get('child_status')) is int and
            observations['child_status'] == 0 and
            observations.get('runtime_admitted') is False and observations.get('production_startup') is False and
            all(observations.get(key) is True for key in ('child_reaped', 'typed_handoff_completed',
                'startup_owner_consumed', 'native_transition_completed', 'descriptors_retired',
                'explicit_guest_policy_enforced', 'shared_paths_and_descriptions', 'signal_mask_restored',
                'launchd_access_denied', 'instance_mount_namespace_preserved')),
            'startup owner did not demonstrate the complete selected handoff and retirement')
    return observations


def gc_observation(probe, repo, selected, parts, images, *, retained):
    # The observer inspects object metadata without opening the mounted root or
    # payloads or pinning/entering the tested namespace. Repository/image handles
    # belong to separate reaped helpers; none survive into the next GC command.
    # Capture already hashed regular payloads; this is not a cold-access proof.
    attempts, deadline = [], time.monotonic() + 5
    while True:
        lock = probe.call('object-lock', repo, selected)
        attempts.append(lock)
        if retained or lock.get('locked') is not True:
            break
        # Linux can defer final mount teardown to task_work/delayed_mntput_work.
        # Wait for that teardown; never alter the repository to force a result.
        require(len(attempts) < 26 and time.monotonic() < deadline,
                'selected image lock survived the bounded final namespace retirement')
        time.sleep(min(0.2, max(0, deadline - time.monotonic())))
    require(lock.get('locked') is retained, 'upstream image lock differs from instance lifetime')
    collected = probe.call('gc', repo)
    presence = backing.object_presence(parts)
    image_presence = {label: {'object': Path(row['object_path']).is_file(),
        'registration': os.path.lexists(repo / 'images' / row['digest'])}
        for label, row in images.items()}
    require(presence[parts['a_only']['digest']] is retained and
            presence[parts['b_only']['digest']] is True and
            all(presence[row['digest']] is True for row in parts['shared']) and
            all(flag is retained for flag in image_presence['a'].values()) and
            all(flag is True for flag in image_presence['b'].values()),
            'upstream GC did not follow the selected instance lifetime')
    return {'image_lock': lock, 'lock_observations': attempts, 'gc': collected, 'presence': presence,
            'image_presence': image_presence, 'selected_image_retained': retained,
            'selected_unique_retained': retained, 'remaining_generation_preserved': True,
            'observer_outside_instance': True}


def _case(root, fixture, uid, gid, name, outer_namespace):
    result = {'name': name, 'status': 'failed', 'commands': [], 'all_children_reaped': False,
              'namespace_retired': False, 'root_fixture_removed': False,
              'startup_owner_joined': False, 'production_startup': False,
              **backing.UNQUALIFIED}
    actor, namespace_pin, case_root, pin = None, None, None, None
    try:
        # Each completed repository retires before the next case. Keep the
        # existing shared cleanup's object/byte/depth and identity bounds;
        # accumulating five repositories under the outer root exceeds them.
        require(root.parent == Path('/root'), 'startup shared fixture has unexpected ancestry')
        case_root = Path(tempfile.mkdtemp(prefix='darling-image-control-', dir='/root'))
        pin = os.open(case_root, native.DIRECTORY)
        state = os.fstat(pin)
        require(case_root.parent == Path('/root') and
                re.fullmatch('darling-image-control-[a-z0-9_]+', case_root.name) and
                shared.identity(case_root.lstat()) == shared.identity(state) and
                state.st_uid == state.st_gid == 0 and stat.S_IMODE(state.st_mode) == 0o700,
                'startup case fixture protection or identity differs')
        result['fixture'] = {'path': str(case_root), 'identity': list(shared.identity(state)),
            'uid': state.st_uid, 'gid': state.st_gid, 'mode': stat.S_IMODE(state.st_mode),
            'object_limit': native.OBJECT_LIMIT, 'total_byte_limit': native.TOTAL_LIMIT}
        target = case_root / 'mounted'
        target.mkdir(mode=0o700)
        repo, trace = case_root / 'repository', case_root / 'mount.strace'
        probe = backing.Probe(fixture['probe'], fixture['runtime'], result['commands'])
        built = probe.call('build', repo, fixture['generations']['a']['tree'], fixture['generations']['b']['tree'])
        result['build'] = built
        parts = backing.partition(repo, built, fixture)
        result['external_objects'] = parts
        image = built['images']['a']
        selected = image['digest']
        selection = fixture['generations']['a']['selection']
        image_path = backing.object_path(repo, image['object_path'])
        command = [fixture['runtime']['loader'], '--library-path', fixture['runtime']['library_path'],
            str(fixture['consumer']), '--startup-owner', str(selection['directory']), selection['generation_id'],
            selection['manifest_sha256'], str(image_path), selected, str(target), str(uid), str(gid),
            str(fixture['probe']), str(repo), str(trace)]
        if name == 'helper-failure':
            command.append('--helper-failure')
        elif name == 'capture-failure':
            command.append('--wrong-image-digest')
        result['command'] = command
        actor = Actor(command)
        initial = actor.receive()
        result['initial'] = initial
        observed = instance_observation(actor, initial, uid, gid, outer_namespace)
        result['instance'] = observed
        namespace = observed['namespace']
        if name == 'namespace-pin':
            namespace_pin = os.open('/proc/' + str(actor.pid) + '/ns/mnt', os.O_RDONLY | os.O_CLOEXEC)
            pinned = os.fstat(namespace_pin)
            require({'device': pinned.st_dev, 'inode': pinned.st_ino} == namespace,
                    'external namespace pin did not bind the measured instance')
            result['explicit_namespace_pin'] = namespace
        actor.release(b'M')
        mounted = actor.receive()
        result['helper'] = helper_value(mounted, selected, target, refused=name == 'helper-failure')
        result['helper_phase'] = {key: value for key, value in mounted.items() if key != 'helper'}
        if name == 'helper-failure':
            result['terminal'] = actor.finish(72)
            result['mount_trace'] = backing.trace_observation(trace)
            require(not any(re.search(r'\bmove_mount\(.*\)\s+=\s+0(?:\s|$)', event)
                            for event in result['mount_trace']['events']),
                    'deliberately absent selected image unexpectedly attached a mount')
            result.update(helper_failure_refused=True, capture_entered=False,
                          readiness_published=False, source_fd_observation_required=False,
                          helper_failure_no_attachment_observed=True)
        else:
            require(namespace_identity(actor.pid) == namespace_identity(actor.launchd_pid) == namespace,
                    'mount helper changed the owner or waiting child namespace')
            result['mount_trace'] = backing.trace_observation(trace)
            require(result['mount_trace']['source_fd_observed'] is True and
                    result['mount_trace']['proc_path_fallback_observed'] is False,
                    'startup mount did not use the required source-FD path')
            result['capture_released_after_source_fd_observation'] = True
            actor.release(b'C')
            if name == 'capture-failure':
                result['terminal'] = actor.finish(71)
                result.update(post_mutation_failure_terminal=True, capture_entered=True, readiness_published=False)
            else:
                ready = actor.receive()
                result['ready'] = ready
                result['owner'] = owner_observation(actor, ready, initial, target, uid, gid, namespace)
                result['remove_ref'] = probe.call('remove-ref', repo, 'a')
                result['live_gc'] = gc_observation(probe, repo, selected, parts, built['images'], retained=True)
                require(namespace_identity('self') == outer_namespace,
                        'GC observer entered the tested instance namespace')
                if name == 'parent-kill':
                    actor.kill_parent()
                    result['terminal'] = actor.finish(-signal.SIGKILL)
                    result['abrupt_parent_death_observed'] = True
                else:
                    actor.release(b'G')
                    final = actor.receive()
                    count = len(json.loads(fixture['generations']['a']['published_manifest'])['entries'])
                    result['observations'] = validate_owner_final(final, count)
                    result['terminal'] = actor.finish(0)
        actor.close()
        actor = None
        result['all_children_reaped'] = True
        if 'remove_ref' not in result:
            result['remove_ref'] = probe.call('remove-ref', repo, 'a')
        if namespace_pin is not None:
            # Both instance processes are now gone. This explicit descriptor is
            # the only deliberately retained namespace reference in the proof.
            result['namespace_only_gc'] = gc_observation(probe, repo, selected, parts, built['images'], retained=True)
            result['namespace_pin_outlived_all_processes'] = True
            os.close(namespace_pin)
            namespace_pin = None
            result['namespace_pin_closed'] = True
        result['retired_gc'] = gc_observation(probe, repo, selected, parts, built['images'], retained=False)
        require(not list(target.iterdir()) and namespace_identity('self') == outer_namespace,
                'startup mount escaped the instance namespace')
        result.update(namespace_retired=True, outside_mountpoint_empty=True, status='completed',
                      startup_owner_joined=True)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        result.update(error=type(error).__name__ + ': ' + str(error))
    finally:
        try:
            if actor is not None:
                actor.close()
                result['all_children_reaped'] = True
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            result.update(status='failed', cleanup_error=type(error).__name__ + ': ' + str(error))
        try:
            if namespace_pin is not None:
                os.close(namespace_pin)
                namespace_pin = None
                result['namespace_pin_closed'] = True
            if case_root is not None:
                require(pin is not None and 'cleanup_error' not in result,
                        'startup case fixture cannot retire before its owned resources')
                native.cleanup(case_root, pin)
                require(not case_root.exists(), 'startup case fixture survived bounded cleanup')
                result['root_fixture_removed'] = True
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            result.update(status='failed', cleanup_error=type(error).__name__ + ': ' + str(error))
        finally:
            if pin is not None:
                os.close(pin)
    if result['status'] != 'completed' or result['root_fixture_removed'] is not True:
        result['startup_owner_joined'] = False
    backing.compact_command_duplicates(result)
    return result


def validate_result(value):
    require(isinstance(value, dict) and value.get('kind') == 'darling-composefs-startup-lifecycle' and
            value.get('status') == 'completed' and value.get('startup_owner_joined') is True and
            value.get('production_startup') is False and
            all(value.get(key) is False for key in backing.UNQUALIFIED) and
            all(value.get(key) is True for key in ('all_children_reaped', 'outer_mounts_unchanged',
                'same_existing_namespace_through_capture', 'upstream_gc_lifetime_verified')),
            'startup lifecycle result is incomplete or expands qualification')
    require(type(value.get('entry_count')) is int and 0 < value['entry_count'] <= 256,
            'startup lifecycle declared entry count differs')
    cases = value.get('cases')
    require(isinstance(cases, dict) and set(cases) == set(CASES), 'startup lifecycle case set differs')
    for name, row in cases.items():
        require(isinstance(row, dict) and row.get('name') == name and row.get('status') == 'completed' and
                row.get('production_startup') is False and all(row.get(key) is False for key in backing.UNQUALIFIED) and
                all(row.get(key) is True for key in ('startup_owner_joined', 'all_children_reaped',
                    'namespace_retired', 'outside_mountpoint_empty', 'root_fixture_removed')) and
                row.get('retired_gc', {}).get('selected_unique_retained') is False and
                row['retired_gc'].get('selected_image_retained') is False and
                row['retired_gc'].get('remaining_generation_preserved') is True,
                'startup lifecycle case or retired-GC proof is incomplete: ' + name)
        expected = 72 if name == 'helper-failure' else 71 if name == 'capture-failure' else \
            -signal.SIGKILL if name == 'parent-kill' else 0
        terminal = row.get('terminal', {})
        require(type(terminal.get('returncode')) is int and terminal['returncode'] == expected and
                terminal.get('parent_reaped') is True and terminal.get('terminal_stdout_empty') is True and
                isinstance(terminal.get('launchd'), dict) and terminal['launchd'].get('reaped') is True,
                'startup lifecycle process retirement differs: ' + name)
        if name == 'helper-failure':
            require(row.get('helper_failure_refused') is True and row.get('capture_entered') is False and
                    row.get('readiness_published') is False and
                    row.get('helper_failure_no_attachment_observed') is True,
                    'startup helper failure reached capture or readiness')
        else:
            require(row.get('capture_released_after_source_fd_observation') is True and
                    row.get('mount_trace', {}).get('source_fd_observed') is True and
                    row['mount_trace'].get('proc_path_fallback_observed') is False,
                    'startup capture lacked the observed source-FD mount contract')
            if name == 'capture-failure':
                require(row.get('post_mutation_failure_terminal') is True and row.get('capture_entered') is True and
                        row.get('readiness_published') is False, 'capture failure published a ready owner')
            else:
                require(row.get('live_gc', {}).get('selected_unique_retained') is True and
                        row['live_gc'].get('selected_image_retained') is True and
                        row.get('owner', {}).get('namespace_unchanged') is True and
                        row['owner'].get('no_data_descriptor_before_release') is True,
                        'startup live GC or namespace continuity is incomplete')
                if name == 'parent-kill':
                    require(row.get('abrupt_parent_death_observed') is True, 'startup kill control was not observed')
                else:
                    observed = row.get('observations', {})
                    validate_owner_final({'passed': True, 'observations': observed}, value['entry_count'])
        if name == 'namespace-pin':
            require(row.get('namespace_only_gc', {}).get('selected_unique_retained') is True and
                    row['namespace_only_gc'].get('selected_image_retained') is True and
                    row.get('namespace_pin_outlived_all_processes') is True and
                    row.get('namespace_pin_closed') is True, 'namespace-only mount lifetime is incomplete')


def run_cases(root, fixture, uid, gid):
    result = {'kind': 'darling-composefs-startup-lifecycle', 'status': 'failed', 'cases': {},
              'startup_owner_joined': False, 'all_children_reaped': False, 'outer_mounts_unchanged': False,
              'same_existing_namespace_through_capture': False, 'upstream_gc_lifetime_verified': False,
              'production_startup': False, **backing.UNQUALIFIED}
    result['entry_count'] = len(json.loads(fixture['generations']['a']['published_manifest'])['entries'])
    started = time.monotonic()
    mountinfo = Path('/proc/self/mountinfo').read_bytes()
    namespace = namespace_identity('self')
    try:
        require(os.getpid() == 1 and uid == gid == 1001, 'startup lifecycle requires the fixed native supervisor')
        for name in CASES:
            row = _case(root, fixture, uid, gid, name, namespace)
            result['cases'][name] = row
            require(row.get('status') == 'completed' and row.get('startup_owner_joined') is True,
                    'startup lifecycle case failed: ' + name)
        try:
            os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            result['all_children_reaped'] = True
        result['outer_mounts_unchanged'] = mountinfo == Path('/proc/self/mountinfo').read_bytes() and \
            namespace == namespace_identity('self')
        require(result['all_children_reaped'] and result['outer_mounts_unchanged'],
                'startup lifecycle cleanup did not preserve the outer supervisor')
        result.update(status='completed', startup_owner_joined=True,
                      same_existing_namespace_through_capture=True, upstream_gc_lifetime_verified=True)
        validate_result(result)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        result.update(status='failed', startup_owner_joined=False, error=type(error).__name__ + ': ' + str(error))
    result['elapsed_ms'] = round((time.monotonic() - started) * 1000, 3)
    require(len(encoded(result)) <= MAX_RESULT, 'startup lifecycle receipt exceeds its transport allowance')
    return result
