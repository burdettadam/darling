#!/usr/bin/env python3
"""Observe one selected Composefs generation through an instance's lifetime.

This module is composed into authority.py's existing source-bound native run.
The C++ fixture exercises the production protected-installation coordinator,
its fixed static helper, child lifetime guard and real typed capture/drop handoff. This observer stays outside each instance's
mount namespace. The installed production helper and live selector remain
unqualified; neither a helper success nor these fixture observations admits one.

Linux namespace descriptors pin the namespace after its last process exits:
https://man7.org/linux/man-pages/man7/namespaces.7.html. All mount and repository
operations use the already pinned upstream helper; no collector is implemented
here and no namespace reference is silently held by the GC observer.
"""
import ctypes
from collections import Counter
import copy
import errno
import fcntl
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
selector_author = load('composefs_startup_selector_author', HERE.parents[1] / 'install' / 'select-composefs-installation.py')
native, shared = backing.native, backing.shared
require, encoded = backing.require, backing.encoded
FACTORY_ERRORS = {'unprotected-helper': -errno.EPERM, 'unprotected-ancestry': -errno.EPERM,
                  'runtime-mismatch': -errno.ENOEXEC, 'selection-mismatch': -errno.EINVAL,
                  'missing-selection': -errno.ENOENT, 'malformed-selection': -errno.EINVAL,
                  'launcher-mismatch': -errno.EPERM, 'helper-hash-mismatch': -errno.ESTALE,
                  'stale-selection': -errno.ESTALE}
BLOCKED_HELPER_CASES = ('helper-timeout', 'helper-parent-kill')
CASES = ('normal', 'helper-failure', 'capture-failure', 'parent-kill', 'namespace-pin',
         *FACTORY_ERRORS, *BLOCKED_HELPER_CASES)
MAX_OUTPUT = 128 * 1024
MAX_RESULT = 160 * 1024
MAX_EXPANDED_DETAILS = 1024 * 1024
MAX_DETAIL_DEPTH = 64
ENVIRONMENT = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'LANG': 'C'}
VOLUME_ID = 'a7' + '00' * 14 + '31'


# Only provenance detail is interned; qualification and lifecycle outcomes stay
# inline. Each reference restores an identical JSON value, including measured
# paths, with an independent digest. No source observation is discarded.
DETAIL_FIELDS = ('build', 'external_objects', 'command', 'commands', 'instance', 'owner',
                 'remove_ref', 'live_gc', 'retired_gc', 'namespace_only_gc', 'selector')


def compact_details(value):
    require('detail_table' not in value, 'startup detail table already exists')
    counts, originals = Counter(), {}
    def visit(item):
        if isinstance(item, (dict, list, str)):
            if isinstance(item, dict):
                require('detail_ref' not in item, 'reserved startup detail reference in source data')
            raw = encoded(item)
            if len(raw) >= 32:
                counts[raw] += 1
                originals.setdefault(raw, item)
        if isinstance(item, dict):
            for child in item.values():
                visit(child)
        elif isinstance(item, list):
            for child in item:
                visit(child)
    for row in value.get('cases', {}).values():
        for field in DETAIL_FIELDS:
            if field in row:
                visit(row[field])
    chosen = {raw for raw, count in counts.items() if (len(raw) - 24) * count > len(raw) + 110}
    table, references = [], {}
    def replace(item):
        raw = encoded(item)
        if raw in chosen:
            if raw not in references:
                references[raw] = len(table)
                table.append({'sha256': backing.sha256(raw), 'value': originals[raw]})
            return {'detail_ref': references[raw]}
        if isinstance(item, dict):
            return {key: replace(child) for key, child in item.items()}
        if isinstance(item, list):
            return [replace(child) for child in item]
        return item
    for row in value.get('cases', {}).values():
        for field in DETAIL_FIELDS:
            if field in row:
                row[field] = replace(row[field])
    value['detail_table'] = table
    return value


def expanded_details(value):
    """Restore exact measured detail before validating or inspecting a receipt."""
    require(isinstance(value, dict), 'startup lifecycle receipt is not an object')
    table = value.get('detail_table', [])
    require(isinstance(table, list) and len(table) <= 4096, 'startup detail table exceeds its bound')
    sizes, depths, used = [], [], set()
    def measure(item, depth=0, path=(), references=False):
        require(depth <= MAX_DETAIL_DEPTH, 'startup detail nesting exceeds its bound')
        allowed = references and len(path) >= 3 and path[0] == 'cases' and path[2] in DETAIL_FIELDS
        if isinstance(item, dict) and 'detail_ref' in item:
            index = item['detail_ref']
            require(allowed and set(item) == {'detail_ref'} and type(index) is int and 0 <= index < len(sizes),
                    'startup detail reference is malformed or outside provenance fields')
            require(depth + depths[index] <= MAX_DETAIL_DEPTH, 'startup expanded detail nesting exceeds its bound')
            used.add(index)
            return sizes[index], depths[index]
        if isinstance(item, dict):
            require('detail_table' not in item and all(type(key) is str for key in item),
                    'nested startup detail table or invalid JSON key')
            size, subtree_depth = 2 + max(0, len(item) - 1), 0
            children = ((key, child) for key, child in item.items())
        elif isinstance(item, list):
            size, subtree_depth = 2 + max(0, len(item) - 1), 0
            children = enumerate(item)
        else:
            require(item is None or type(item) in (str, int, float, bool), 'startup detail is not JSON data')
            size = len(encoded(item)) - 1
            require(size + 1 <= MAX_EXPANDED_DETAILS, 'startup restored details exceed their allocation bound')
            return size, 0
        for key, child in children:
            if isinstance(item, dict):
                size += len(encoded(key))  # Quoted key plus colon, replacing encoded's final LF.
            child_size, child_depth = measure(child, depth + 1, path + (key,), references)
            size += child_size
            subtree_depth = max(subtree_depth, child_depth + 1)
            require(size + 1 <= MAX_EXPANDED_DETAILS, 'startup restored details exceed their allocation bound')
        return size, subtree_depth
    table_bytes = 2
    for entry in table:
        require(isinstance(entry, dict) and set(entry) == {'sha256', 'value'}, 'startup detail entry fields differ')
        size, depth = measure(entry['value'])
        entry_size, unused_depth = measure(entry)
        table_bytes += entry_size + (1 if sizes else 0)
        require(table_bytes <= MAX_RESULT, 'startup detail table exceeds its wire bound')
        require(entry['sha256'] == backing.sha256(encoded(entry['value'])), 'startup detail content digest differs')
        sizes.append(size)
        depths.append(depth)
    output = {key: child for key, child in value.items() if key != 'detail_table'}
    # Complete the allocation and depth preflight before making any expanded
    # copies. Count punctuation and keys once, and each reference's full value.
    size, unused_depth = measure(output, references='detail_table' in value)
    require(size + 1 <= MAX_EXPANDED_DETAILS and used == set(range(len(table))),
            'startup restored details exceed their bound or contain unreferenced content')
    if 'detail_table' not in value:
        return value
    require(len(encoded(value)) <= MAX_RESULT, 'startup compact details exceed their wire bound')
    require(isinstance(output.get('cases'), dict) and all(isinstance(row, dict) for row in output['cases'].values()),
            'startup detail case objects are absent')
    def restore(item):
        if isinstance(item, dict) and 'detail_ref' in item:
            return copy.deepcopy(table[item['detail_ref']]['value'])
        if isinstance(item, dict):
            return {key: restore(child) for key, child in item.items()}
        if isinstance(item, list):
            return [restore(child) for child in item]
        return item
    output['cases'] = {name: {key: restore(child) if key in DETAIL_FIELDS else child for key, child in row.items()}
                       for name, row in value.get('cases', {}).items()}
    require(len(encoded(output)) == size + 1 <= MAX_EXPANDED_DETAILS,
            'startup restored detail size differs from its preflight')
    return output


def _enter_instance():
    """Stand in for the existing instance namespace, before launchd's clone."""
    shared.bind_parent_lifetime(1)
    native.checked(native.LIBC.unshare(native.NEWNS), 'startup instance mount namespace')
    native.checked(native.LIBC.mount(ctypes.c_void_p(), ctypes.c_char_p(b'/'), ctypes.c_void_p(),
        ctypes.c_ulong(0x80000 | 16384), ctypes.c_void_p()), 'startup recursive slave mount propagation')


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
        self.helper_pid = self.helper_pidfd = None
        self.helper_reaped = False
        self.selector = selectors.DefaultSelector()
        self.pending = bytearray()
        self.last_record = b''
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
        self.last_record = bytes(raw)
        self.pending.clear()
        value = json.loads(raw)
        require(isinstance(value, dict), 'startup actor record is not an object')
        self.records.append(value)
        return value

    def release(self, command):
        require(command in (b'M', b'G'), 'unknown startup release gate')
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
        helper = self._reap_helper(deadline)
        return {'returncode': status, 'parent_reaped': True, 'launchd': child,
                'stderr': self.error.decode('utf-8', 'replace'), 'stdout_records': len(self.records),
                'terminal_stdout_empty': True, 'observed_helper': helper}

    def _reap_helper(self, deadline):
        if self.helper_pid is None:
            return None
        poller = selectors.DefaultSelector()
        try:
            poller.register(self.helper_pidfd, selectors.EVENT_READ)
            require(poller.select(max(0, deadline - time.monotonic())), 'blocked helper did not retire')
        finally:
            poller.close()
        try:
            waited, status = os.waitpid(self.helper_pid, os.WNOHANG)
            require(waited == self.helper_pid, 'retired helper could not be reaped')
            exitcode, adopted = os.waitstatus_to_exitcode(status), True
        except ChildProcessError:
            exitcode, adopted = None, False
        self.helper_reaped = True
        require(not Path('/proc', str(self.helper_pid)).exists(), 'helper remains after retirement')
        return {'pid': self.helper_pid, 'reaped': True, 'adopted_by_observer': adopted,
                'returncode': exitcode}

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

    def diagnostics(self):
        def bounded(raw):
            raw = bytes(raw)
            return {'bytes': len(raw), 'sha256': backing.sha256(raw),
                    'text': raw[:8192].decode('utf-8', 'replace'), 'truncated': len(raw) > 8192}
        return {'stderr': bounded(self.error), 'pending_stdout': bounded(self.pending),
                'last_record': bounded(self.last_record),
                'records_received': len(self.records), 'output_bytes_observed': self.output_bytes}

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
            if self.helper_pidfd is not None and not self.helper_reaped:
                try:
                    signal.pidfd_send_signal(self.helper_pidfd, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                self._reap_helper(time.monotonic() + 5)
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
            for descriptor in (self.pidfd, self.launchd_pidfd, self.helper_pidfd):
                if descriptor is not None:
                    os.close(descriptor)
            self.pidfd = self.launchd_pidfd = self.helper_pidfd = None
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


def descriptor_observation(pid, expected, *, socket_fds=(), path_fds=(), pid_fds=(), namespace_fds=()):
    base = Path('/proc', str(pid), 'fd')
    actual = sorted(int(name) for name in os.listdir(base))
    require(actual == sorted(expected), 'startup process retained unexpected descriptors')
    targets = {str(number): os.readlink(base / str(number)) for number in actual}
    require(all(targets[str(number)].startswith('socket:[') for number in socket_fds),
            'startup launchd control is not a socket')
    require(all(targets[str(number)] == 'anon_inode:[pidfd]' for number in pid_fds),
            'startup child lifetime guard is not an exact pidfd')
    require(all(re.fullmatch(r'mnt:\[[0-9]+\]', targets[str(number)]) is not None
                for number in namespace_fds),
            'startup namespace reservation is not an nsfs mount descriptor')
    flags = {}
    for number in (*path_fds, *pid_fds, *namespace_fds):
        match = re.search(r'^flags:\s+([0-7]+)$', Path('/proc', str(pid), 'fdinfo', str(number)).read_text(), re.M)
        require(match is not None, 'startup retained descriptor flags are absent')
        flags[str(number)] = int(match[1], 8)
        require(flags[str(number)] & os.O_CLOEXEC, 'startup reference is not close-on-exec')
        if number in path_fds:
            require(flags[str(number)] & os.O_PATH, 'startup directory is not an O_PATH reference')
    for number in namespace_fds:
        descriptor = os.stat(base / str(number))
        current = os.stat('/proc/' + str(pid) + '/ns/mnt')
        require((descriptor.st_dev, descriptor.st_ino) == (current.st_dev, current.st_ino),
                'startup namespace reservation pins a different mount namespace')
    return {'descriptors': actual, 'targets': targets, 'flags': flags}

def namespace_identity(pid):
    value = os.stat('/proc/' + str(pid) + '/ns/mnt')
    return {'device': value.st_dev, 'inode': value.st_ino}


def legacy_descriptors(value):
    result = value.get('startup_directory_fds')
    require(isinstance(result, list) and len(result) == 2 and len(set(result)) == 2 and
            all(type(number) is int and number > 2 for number in result),
            'real startup directory reference inventory differs')
    return result


def instance_observation(actor, initial, uid, gid, outer_namespace):
    require(initial.get('phase') == 'instance' and type(initial.get('host_pid')) is int and
            initial['host_pid'] == actor.pid and initial.get('launchd_waiting') is True and
            initial.get('real_startup_directories') is True,
            'startup consumer did not expose its real pre-mount instance phase')
    actor.bind_launchd(initial.get('launchd_pid'))
    owner_status = native.host_status(actor.pid)
    require(int(owner_status['PPid']) == os.getpid(), 'startup parent is not the direct observer child')
    owner_identity = shared.credentials(actor.pid)
    require(owner_identity['uids'] == owner_identity['gids'] == [0] * 4,
            'startup owner was not native root before mounting')
    namespace = namespace_identity(actor.pid)
    require(namespace != outer_namespace and namespace_identity(actor.launchd_pid) == namespace,
            'startup instance or launchd mount namespace differs')
    controls, legacy = protocol_descriptors(initial), legacy_descriptors(initial)
    require(not set(controls) & set(legacy), 'startup control aliases a directory reference')
    child_control = initial.get('child_control_fd')
    require(type(child_control) is int and child_control > 2, 'launchd control descriptor is absent')
    child_status = native.host_status(actor.launchd_pid)
    require(child_status['NSpid'].split() == [str(actor.launchd_pid), '1'],
            'launchd is not PID 1 in the newly cloned child PID namespace')
    return {'namespace': namespace, 'owner_credentials': owner_identity,
            'owner_descriptors': descriptor_observation(actor.pid, [0, 1, 2] + controls + legacy,
                socket_fds=controls, path_fds=legacy),
            'launchd_credentials': ordinary_credentials(actor.launchd_pid, uid, gid),
            'launchd_descriptors': descriptor_observation(actor.launchd_pid,
                [0, 1, 2, child_control], socket_fds=[child_control]),
            'launchd_waiting_before_mount': True, 'child_pid_namespace_init': True,
            'real_startup_directories': True, 'slave_transition_in_existing_instance': True,
            'shared_master_topology_reproduced': False}


def installation_refusal(value, name):
    require(name in FACTORY_ERRORS and isinstance(value, dict) and
            value.get('phase') == 'installation-refused' and type(value.get('error')) is int and
            value['error'] == FACTORY_ERRORS[name] and value.get('child_reaped') is True and
            value.get('descriptors_retired') is True and value.get('selector_invoked') is True and
            value.get('installed_selector_joined') is True and
            value.get('selector_record_replaced') is (name == 'stale-selection') and
            value.get('capture_entered') is False and value.get('helper_started') is False and
            value.get('startup_coordinator_joined') is True,
            'protected installation refusal or child retirement differs')
    return value


def terminal_failure(terminal, stage, native_errno):
    require(terminal.get('returncode') == 71 and terminal.get('terminal_stdout_empty') is True and
            re.search(r'^Cannot complete protected Composefs startup: ' + re.escape(stage) +
                r': [^\n]+ \(errno=' + str(native_errno) + r'\)$', terminal.get('stderr', ''), re.M),
            'coordinator terminal stage or original native errno differs')
    return {'stage': stage, 'errno': native_errno, 'terminal_status': 71}


def blocked_helper_observation(actor, helper, repo, target, selected, namespace):
    # An exclusive observer flock holds the real helper in upstream Repo::open_path.
    # Observe the fixed executable and its actual blocking syscall before a kill
    # or the coordinator deadline. This is not a fake-helper response control.
    expected = helper.stat()
    deadline = time.monotonic() + 5
    while True:
        children = Path('/proc', str(actor.pid), 'task', str(actor.pid), 'children').read_text().split()
        for child in children:
            pid = int(child)
            if pid == actor.launchd_pid:
                continue
            try:
                observed = Path('/proc', child, 'exe').stat()
                syscall = Path('/proc', child, 'syscall').read_text().strip()
            except FileNotFoundError:
                continue
            fields = syscall.split()
            if (observed.st_dev, observed.st_ino) != (expected.st_dev, expected.st_ino) or len(fields) < 3:
                continue
            # The bound static helper ABI and native VM are x86-64 Linux.
            if fields[0] != '73' or int(fields[1], 16) != 5 or int(fields[2], 16) != 1:
                continue
            require(actor.helper_pid is None, 'repeated helper identity binding')
            actor.helper_pidfd, actor.helper_pid = os.pidfd_open(pid), pid
            require(int(native.host_status(pid)['PPid']) == actor.pid and namespace_identity(pid) == namespace,
                    'blocked helper parent or established namespace differs')
            descriptors = descriptor_observation(pid, list(range(6)))
            require(descriptors['targets']['0'] == '/dev/null' and
                    all(descriptors['targets'][str(fd)].startswith('pipe:[') for fd in (1, 2)) and
                    descriptors['targets']['3'] == descriptors['targets']['5'] == str(repo) and
                    descriptors['targets']['4'] == str(target),
                    'dedicated helper inherited a source capability beyond its fixed ABI')
            raw_arguments = Path('/proc', child, 'cmdline').read_bytes().split(b'\0')
            require(raw_arguments == [b'darling-composefs-mount', selected.encode(), b''],
                    'dedicated helper argument vector differs')
            environment = sorted(Path('/proc', child, 'environ').read_bytes().split(b'\0')[:-1])
            require(environment == [b'LC_ALL=C', b'OPENSSL_CONF=/dev/null'],
                    'dedicated helper inherited an uncontrolled runtime environment')
            identity = shared.credentials(pid)
            require(identity['uids'] == identity['gids'] == [0] * 4 and
                    int(native.host_status(pid)['CapInh'], 16) == 0 and
                    int(native.host_status(pid)['CapAmb'], 16) == 0,
                    'dedicated helper native identity or inheritable capabilities differ')
            return {'pid': pid, 'executable_identity': list(shared.identity(observed)),
                'executable_sha256': backing.sha256(backing.read_regular(helper, backing.MAX_PROBE)),
                'descriptors': descriptors, 'credentials': identity, 'syscall': syscall,
                'blocked_on_real_repository_lock': True, 'fixed_abi_only': True,
                'legacy_and_control_references_not_inherited': True,
                'inheritable_and_ambient_capabilities_empty': True, 'namespace_unchanged': True}
        require(time.monotonic() < deadline, 'real helper did not reach its bounded repository lock observation')
        time.sleep(0.01)


def owner_observation(actor, value, initial, target, uid, gid, namespace):
    require(value.get('ready') is True and value.get('startup_owner') is True and
            value.get('native_transition') is True and value.get('typed_handoff_completed') is True and
            value.get('startup_owner_consumed') is True and value.get('launchd_waiting') is True and
            value.get('startup_coordinator_joined') is True and value.get('strict_helper_policy_enforced') is True and
            value.get('installed_selector_joined') is True and value.get('selector_invoked') is True and
            value.get('startup_filesystem_prepared') is True and value.get('legacy_declarations_unused') is True and
            value.get('host_pid') == actor.pid and value.get('launchd_pid') == actor.launchd_pid and
            value.get('dumpable') == 0 and type(value.get('retained_descriptors')) is int and
            value['retained_descriptors'] == 1, 'startup coordinator did not complete its confined typed handoff')
    roots = value.get('root_fds')
    require(isinstance(roots, list) and len(roots) == 1 and type(roots[0]) is int and roots[0] > 2 and
            value.get('root_fd') == roots[0], 'startup owner retained root inventory differs')
    controls, legacy = protocol_descriptors(value), legacy_descriptors(value)
    guards = value.get('child_guard_fds')
    require(isinstance(guards, list) and len(guards) == 1 and type(guards[0]) is int and guards[0] > 2,
            'startup owner did not retain its exact child lifetime guard')
    process_fds = value.get('startup_process_fds')
    require(isinstance(process_fds, list) and len(process_fds) == 1 and
            type(process_fds[0]) is int and process_fds[0] > 2,
            'startup filesystem did not retain the original initial-process lifetime')
    expected = [0, 1, 2] + controls + roots + legacy + guards + process_fds
    require(len(expected) == len(set(expected)) and controls == protocol_descriptors(initial) and
            legacy == legacy_descriptors(initial), 'startup reference ownership changed')
    base = Path('/proc', str(actor.pid), 'fd')
    actual = sorted(int(number) for number in os.listdir(base))
    extra = sorted(set(actual) - set(expected))
    require(len(extra) == 1, 'startup owner did not retain exactly one additional namespace reservation')
    namespace_fds = extra
    expected += namespace_fds
    observed = descriptor_observation(actor.pid, expected, socket_fds=controls,
        path_fds=legacy + roots, pid_fds=guards + process_fds, namespace_fds=namespace_fds)
    namespace_probe = os.open('/proc/' + str(actor.pid) + '/ns/mnt', os.O_RDONLY | os.O_CLOEXEC)
    try:
        try:
            fcntl.flock(namespace_probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            require(error.errno in (errno.EAGAIN, errno.EWOULDBLOCK),
                    'mount namespace reservation failed with an unexpected error')
        else:
            fcntl.flock(namespace_probe, fcntl.LOCK_UN)
            raise ValueError('startup owner did not retain exclusive mount-namespace ownership')
    finally:
        os.close(namespace_probe)
    pidfds = {}
    for descriptor in guards + process_fds:
        raw = Path('/proc', str(actor.pid), 'fdinfo', str(descriptor)).read_text()
        matched = re.search(r'^Pid:\s+([0-9]+)$', raw, re.M)
        require(matched is not None and int(matched[1]) == actor.launchd_pid,
                'startup retained pidfd does not identify the actual initial child')
        pidfds[str(descriptor)] = int(matched[1])
    require(observed['targets'][str(roots[0])] == str(target), 'startup owner retained a different root')
    require(namespace_identity(actor.pid) == namespace_identity(actor.launchd_pid) == namespace,
            'startup coordinator changed the established instance namespace')
    child_control = initial['child_control_fd']
    return {'independent_credentials': ordinary_credentials(actor.pid, uid, gid),
            'descriptors': observed, 'launchd_credentials': ordinary_credentials(actor.launchd_pid, uid, gid),
            'launchd_descriptors': descriptor_observation(actor.launchd_pid,
                [0, 1, 2, child_control], socket_fds=[child_control]),
            'no_data_descriptor_before_release': True, 'namespace_unchanged': True,
            'namespace_reservation_exclusive': True, 'namespace_reservation_fds': namespace_fds,
            'real_startup_directories_preserved': True, 'ready_child_guard_retained': True,
            'initial_process_lifetime_retained': True, 'pidfd_processes': pidfds,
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
                'launchd_access_denied', 'instance_mount_namespace_preserved', 'startup_coordinator_joined',
                'installed_selector_joined', 'selector_invoked',
                'startup_filesystem_prepared', 'legacy_declarations_unused', 'initial_process_lifetime_verified',
                'real_startup_directories_preserved', 'coordinator_ready_guard_completed',
                'namespace_reservation_exclusive')),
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


def selector_observation(path):
    try:
        state = path.lstat()
    except FileNotFoundError:
        return {'present': False, 'path': str(path)}
    require(stat.S_ISREG(state.st_mode) and state.st_nlink == 1 and state.st_uid == state.st_gid == 0 and
            stat.S_IMODE(state.st_mode) == 0o600 and 0 < state.st_size <= 4096,
            'fixture selector native protection or bound differs')
    raw = backing.read_regular(path, 4096)
    require(len(raw) == state.st_size and shared.identity(path.lstat()) == shared.identity(state),
            'fixture selector changed during observation')
    try:
        record = selector_author.contract.json_input(raw)
    except (ValueError, UnicodeError):
        record = None
    return {'present': True, 'path': str(path), 'identity': list(shared.identity(state)),
        'uid': state.st_uid, 'gid': state.st_gid, 'mode': stat.S_IMODE(state.st_mode), 'links': state.st_nlink,
        'bytes': len(raw), 'sha256': backing.sha256(raw), 'record': record}


def installation_fixture(case_root, fixture, probe, name, uid, gid):
    installed = case_root / 'installed'
    installed.mkdir(mode=0o700)
    code, target, generation = installed / 'code', installed / 'mount', installed / 'generation'
    for directory in (code, target, generation):
        directory.mkdir(mode=0o700)
    (generation / 'metadata').mkdir(mode=0o700)
    selected = fixture['generations']['a']['selection']
    source = Path(selected['directory'])
    for relative in ('generation.json', 'input.json'):
        shared.write_new(generation / relative, backing.read_regular(source / relative), 0o600)
    catalogs = sorted((source / 'metadata').iterdir())
    require(0 < len(catalogs) <= 256, 'startup policy catalog count differs')
    for catalog in catalogs:
        shared.write_new(generation / 'metadata' / catalog.name, backing.read_regular(catalog), 0o600)
    require(backing.sha256(backing.read_regular(generation / 'generation.json')) == selected['manifest_sha256'],
            'startup installed policy does not bind the independent selection')
    helper = code / 'darling-composefs-mount'
    helper_bytes = backing.read_regular(Path(fixture['mount_helper']), backing.MAX_PROBE)
    require(backing.sha256(helper_bytes) == fixture['mount_helper_sha256'], 'startup fixed mount helper changed')
    if name == 'runtime-mismatch':
        helper_bytes = backing.read_regular(Path(fixture['consumer']), backing.MAX_PROBE)
    shared.write_new(helper, helper_bytes, 0o555)
    repo = installed / 'repo'
    built = probe.call('build', repo, fixture['generations']['a']['tree'], fixture['generations']['b']['tree'])
    parts = backing.partition(repo, built, fixture)
    image = built['images']['b' if name == 'capture-failure' else 'a']
    image_path = backing.object_path(repo, image['object_path'])
    prefix = case_root / 'legacy-prefix'
    prefix.mkdir(mode=0o700)
    choice = selector_author.authored(selected['generation_id'], selected['manifest_sha256'],
        image['digest'], VOLUME_ID, backing.sha256(helper_bytes), uid, gid,
        guest_device=301, guest_stat_source='backing-observation',
        guest_stat_flags=0, guest_stat_generation=57)
    expected_choice = dict(choice)
    publication = selector_author.publish_native(installed, choice)
    require(publication.get('status') == 'selection-published-unadmitted' and
            publication.get('selection_published') is True and publication.get('image_fsverity_measured') is True,
            'actual native selector authoring did not publish the explicit protected choice')
    record_path = installed / 'selection.json'
    valid_raw = backing.read_regular(record_path, 4096)
    require(selector_author.contract.json_input(valid_raw) == choice and
            publication.get('selection_sha256') == backing.sha256(valid_raw),
            'actual native selector publication readback differs')
    if name == 'selection-mismatch':
        choice['volume_id'] = '0' * 32
    elif name == 'launcher-mismatch':
        choice['launcher_uid'] = uid + 1
    elif name == 'helper-hash-mismatch':
        choice['helper_sha256'] = ('1' if choice['helper_sha256'][0] != '1' else '2') + choice['helper_sha256'][1:]
    if name == 'missing-selection':
        record_path.unlink()
    elif name == 'malformed-selection':
        record_path.write_bytes(b'{invalid-selection\n')
    elif name in ('selection-mismatch', 'launcher-mismatch', 'helper-hash-mismatch'):
        record_path.write_bytes(encoded(choice))
    elif name == 'stale-selection':
        shared.write_new(installed / 'selection.next', valid_raw, 0o600)
    selector = {'publication': publication, 'expected': expected_choice, 'before': selector_observation(record_path)}
    if name == 'unprotected-helper':
        helper.chmod(0o777)
    elif name == 'unprotected-ancestry':
        installed.chmod(0o777)
    metadata_original = None
    if name == 'helper-failure':
        original = repo / 'meta.json'
        metadata_original = {'identity': list(shared.identity(original.lstat())),
            'sha256': backing.sha256(backing.read_regular(original))}
        original.rename(repo / 'meta.json.original')
        shared.write_new(original, b'{invalid-json\n', 0o600)
    return {'installed': installed, 'helper': helper, 'target': target, 'generation': generation,
        'repo': repo, 'built': built, 'parts': parts, 'image': image, 'image_path': image_path,
        'selection': selected, 'legacy_lower': fixture['generations']['a']['tree'], 'legacy_prefix': prefix,
        'selector': selector,
        'metadata_original': metadata_original, 'metadata_restored': False,
        'helper_sha256': backing.sha256(helper_bytes)}


def restore_installation(inputs):
    # Restore the original protected metadata inode before upstream GC opens it.
    # Other deliberately refused protections are restored before bounded cleanup.
    repo = inputs['repo']
    original = inputs.get('metadata_original')
    if original is not None and not inputs['metadata_restored']:
        (repo / 'meta.json').unlink()
        (repo / 'meta.json.original').rename(repo / 'meta.json')
        require(list(shared.identity((repo / 'meta.json').lstat())) == original['identity'] and
                backing.sha256(backing.read_regular(repo / 'meta.json')) == original['sha256'],
                'helper refusal fixture did not restore the exact repository metadata')
        inputs['metadata_restored'] = True
    inputs['installed'].chmod(0o700)
    inputs['helper'].chmod(0o555)


def _case(root, fixture, uid, gid, name, outer_namespace):
    result = {'name': name, 'status': 'failed', 'commands': [], 'all_children_reaped': False,
              'namespace_retired': False, 'root_fixture_removed': False,
              'startup_owner_joined': False, 'startup_coordinator_joined': False,
              'installed_selector_joined': False,
              'production_startup': False, **backing.UNQUALIFIED}
    actor, namespace_pin, case_root, pin, repository_lock, inputs = None, None, None, None, None, None
    try:
        # Every repository and private namespace retires before the next case.
        # Preserve the established cleanup object/byte/depth and identity bounds.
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
        probe = backing.Probe(fixture['probe'], fixture['runtime'], result['commands'])
        inputs = installation_fixture(case_root, fixture, probe, name, uid, gid)
        target, repo, built, parts = (inputs[key] for key in ('target', 'repo', 'built', 'parts'))
        selected = inputs['image']['digest']
        subject = 'b' if name == 'capture-failure' else 'a'
        preserved = 'a' if subject == 'b' else 'b'
        # gc_observation calls its collected/preserved roles a/b. The image-B,
        # policy-A capture refusal must collect the image that was mounted.
        gc_images = {'a': built['images'][subject], 'b': built['images'][preserved]}
        gc_parts = ({**parts, 'a_only': parts['b_only'], 'b_only': parts['a_only']}
                    if subject == 'b' else parts)
        collection_digest = gc_images['a']['digest']
        require(collection_digest == selected, 'startup GC subject is not the independently selected image')
        selection = inputs['selection']
        result.update(build=built, external_objects=parts, installed_helper_sha256=inputs['helper_sha256'],
            independently_selected_digest=selected, collection_subject_digest=collection_digest,
            collection_subject_generation=subject, preserved_generation=preserved, selector=inputs['selector'])
        command = [fixture['runtime']['loader'], '--library-path', fixture['runtime']['library_path'],
            str(fixture['consumer']), '--startup-owner', str(inputs['generation']), selection['generation_id'],
            selection['manifest_sha256'], str(inputs['image_path']), selected, str(target), str(uid), str(gid),
            str(inputs['installed']), str(inputs['legacy_lower']), str(inputs['legacy_prefix'])]
        if name != 'normal':
            command.append('--' + name)
        result['command'] = command
        if name in BLOCKED_HELPER_CASES:
            repository_lock = os.open(repo, native.DIRECTORY)
            fcntl.flock(repository_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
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
        if name in FACTORY_ERRORS:
            result['installation_refusal'] = installation_refusal(actor.receive(), name)
            result['terminal'] = actor.finish(72)
            result.update(installation_refused=True, capture_entered=False, readiness_published=False,
                helper_started=False)
        elif name == 'helper-failure':
            result['terminal'] = actor.finish(71)
            result['failure'] = terminal_failure(result['terminal'], 'helper', errno.EINVAL)
            result.update(helper_failure_refused=True, capture_entered=False, readiness_published=False,
                helper_failure_uses_real_binary=True)
        elif name in BLOCKED_HELPER_CASES:
            result['blocked_helper'] = blocked_helper_observation(actor, inputs['helper'], repo, target,
                selected, namespace)
            if name == 'helper-parent-kill':
                actor.kill_parent()
                result['terminal'] = actor.finish(-signal.SIGKILL)
                helper = result['terminal']['observed_helper']
                require(helper['adopted_by_observer'] is True and helper['returncode'] == -signal.SIGKILL,
                        'real blocked helper did not die with its exact parent')
                result['helper_parent_death_observed'] = True
            else:
                result['terminal'] = actor.finish(71, seconds=25)
                result['failure'] = terminal_failure(result['terminal'], 'helper', errno.ETIMEDOUT)
                require(result['terminal']['observed_helper']['adopted_by_observer'] is False,
                        'timed-out helper was not reaped by its coordinator')
                result['bounded_helper_timeout_observed'] = True
            result.update(capture_entered=False, readiness_published=False)
        elif name == 'capture-failure':
            result['terminal'] = actor.finish(71)
            require('Cannot complete protected generation startup:' in result['terminal']['stderr'],
                    'capture refusal did not reach the real native capture terminal boundary')
            result.update(post_mutation_failure_terminal=True, capture_entered=True, readiness_published=False,
                mounted_image_policy_mismatch=True)
        else:
            ready = actor.receive()
            result['ready'] = ready
            result['owner'] = owner_observation(actor, ready, initial, target, uid, gid, namespace)
            result['remove_ref'] = probe.call('remove-ref', repo, subject)
            result['live_gc'] = gc_observation(probe, repo, collection_digest, gc_parts, gc_images, retained=True)
            require(namespace_identity('self') == outer_namespace, 'GC observer entered the instance namespace')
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
        result['selector']['after'] = selector_observation(inputs['installed'] / 'selection.json')
        validate_selector(result)
        result['all_children_reaped'] = True
        if repository_lock is not None:
            os.close(repository_lock)
            repository_lock = None
            result['observer_repository_lock_retired'] = True
        restore_installation(inputs)
        if inputs.get('metadata_original') is not None:
            result.update(repository_metadata_restored=inputs['metadata_restored'],
                repository_original_metadata=inputs['metadata_original'])
        if 'remove_ref' not in result:
            result['remove_ref'] = probe.call('remove-ref', repo, subject)
        if namespace_pin is not None:
            result['namespace_only_gc'] = gc_observation(probe, repo, collection_digest, gc_parts, gc_images, retained=True)
            result['namespace_pin_outlived_all_processes'] = True
            os.close(namespace_pin)
            namespace_pin = None
            result['namespace_pin_closed'] = True
        result['retired_gc'] = gc_observation(probe, repo, collection_digest, gc_parts, gc_images, retained=False)
        require(not list(target.iterdir()) and namespace_identity('self') == outer_namespace,
                'startup mount escaped the instance namespace')
        result.update(namespace_retired=True, outside_mountpoint_empty=True, status='completed',
                      startup_owner_joined=True, startup_coordinator_joined=True, installed_selector_joined=True)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        result.update(error=type(error).__name__ + ': ' + str(error))
        if isinstance(error, selector_author.SelectionError):
            result['selector_publication_failure'] = error.receipt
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
            if repository_lock is not None:
                os.close(repository_lock)
                repository_lock = None
                result['observer_repository_lock_retired'] = True
            if namespace_pin is not None:
                os.close(namespace_pin)
                namespace_pin = None
                result['namespace_pin_closed'] = True
            if case_root is not None:
                require(pin is not None and 'cleanup_error' not in result,
                        'startup case fixture cannot retire before its owned resources')
                if inputs is not None:
                    restore_installation(inputs)
                native.cleanup(case_root, pin)
                require(not case_root.exists(), 'startup case fixture survived bounded cleanup')
                result['root_fixture_removed'] = True
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            result.update(status='failed', cleanup_error=type(error).__name__ + ': ' + str(error))
        finally:
            if pin is not None:
                os.close(pin)
    if result['status'] != 'completed' or result['root_fixture_removed'] is not True:
        result['startup_owner_joined'] = result['startup_coordinator_joined'] = result['installed_selector_joined'] = False
    backing.compact_command_duplicates(result)
    return result


def validate_selector(row, *, invocation='--startup-owner'):
    """Join actual authoring, protected file readback and native selector outcome."""
    name, selector = row['name'], row.get('selector')
    require(isinstance(selector, dict), 'installed selector observations are absent')
    expected, published = selector.get('expected'), selector.get('publication')
    require(isinstance(expected, dict) and selector_author.validated_choice(expected) == expected,
            'independent installed selection is not canonical')
    require(expected['format'] == 2 and expected['guest_device'] == 301 and
            expected['guest_stat_source'] == 'backing-observation' and
            expected['guest_stat_flags'] == 0 and expected['guest_stat_generation'] == 57 and
            expected['image_fsverity_sha256'] == row['independently_selected_digest'] and
            expected['helper_sha256'] == row['installed_helper_sha256'] and expected['volume_id'] == VOLUME_ID and
            expected['launcher_uid'] == expected['launcher_gid'] == 1001,
            'installed selection does not bind protected stat policy, measured helper/image and current launcher')
    command = row.get('command')
    require(invocation in ('--startup-owner', '--installed') and
            isinstance(command, list) and command.count(invocation) == 1,
            'startup invocation evidence is absent')
    at = command.index(invocation)
    require(len(command) - at in (12, 13) and command[at + 2] == expected['generation_id'] and
            command[at + 3] == expected['manifest_sha256'] and command[at + 5] == expected['image_fsverity_sha256'] and
            command[at + 7:at + 9] == [str(expected['launcher_uid']), str(expected['launcher_gid'])] and
            command[at + 9] == str(Path(row['fixture']['path']) / 'installed'),
            'installed selector does not bind the independently invoked generation and launcher')
    require(isinstance(published, dict) and published.get('status') == 'selection-published-unadmitted' and
            published.get('publication_attempted') is True and published.get('selection_published') is True and
            published.get('native_root_protection_observed') is True and published.get('development_untrusted') is False and
            published.get('image_fsverity_measured') is True and published.get('pending_cleanup') == 'published-retained' and
            all(published.get(key) is False for key in selector_author.contract.FALSE_QUALIFICATIONS) and
            published.get('trusted_selection_qualified') is False and
            published.get('selection_sha256') == backing.sha256(encoded(expected)),
            'actual native installer publication is incomplete or admits a guest')
    before, after = selector.get('before'), selector.get('after')
    path = str(Path(row['fixture']['path']) / 'installed' / 'selection.json')
    require(isinstance(before, dict) and isinstance(after, dict) and
            before.get('path') == after.get('path') == published.get('selection_path') == path,
            'installed selector pathname differs from the fixed instance')
    if name == 'missing-selection':
        require(before == after == {'present': False, 'path': path}, 'missing selector was substituted or recreated')
        return
    require(before.get('present') is True and after.get('present') is True and
            before.get('uid') == before.get('gid') == 0 and type(before.get('mode')) is int and
            before['mode'] == 0o600 and type(before.get('links')) is int and before['links'] == 1 and
            isinstance(before.get('identity'), list) and len(before['identity']) == 2 and
            all(type(number) is int and number >= 0 for number in before['identity']),
            'installed selector protection or identity differs')
    observed = dict(expected)
    if name == 'selection-mismatch':
        observed['volume_id'] = '0' * 32
    elif name == 'launcher-mismatch':
        observed['launcher_uid'] += 1
    elif name == 'helper-hash-mismatch':
        original = observed['helper_sha256']
        observed['helper_sha256'] = ('1' if original[0] != '1' else '2') + original[1:]
    raw = b'{invalid-selection\n' if name == 'malformed-selection' else encoded(observed)
    require(before.get('record') == (None if name == 'malformed-selection' else observed) and
            type(before.get('bytes')) is int and before['bytes'] == len(raw) and
            before.get('sha256') == backing.sha256(raw), 'installed selector bytes differ from the controlled authored choice')
    if name == 'stale-selection':
        require(after.get('identity') != before['identity'] and isinstance(after.get('identity'), list) and
                len(after['identity']) == 2 and all(type(number) is int and number >= 0 for number in after['identity']) and
                {key: item for key, item in after.items() if key != 'identity'} ==
                {key: item for key, item in before.items() if key != 'identity'},
                'stale selector case did not replace only the exact protected inode')
    else:
        require(after == before, 'installed selector changed while the native case ran')


def validate_result(value):
    value = expanded_details(value)
    require(isinstance(value, dict) and value.get('kind') == 'darling-composefs-startup-lifecycle' and
            value.get('status') == 'completed' and value.get('startup_owner_joined') is True and
            value.get('startup_coordinator_joined') is True and value.get('production_startup') is False and
            value.get('installed_selector_joined') is True and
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
                all(row.get(key) is True for key in ('startup_owner_joined', 'startup_coordinator_joined', 'installed_selector_joined',
                    'all_children_reaped', 'namespace_retired', 'outside_mountpoint_empty', 'root_fixture_removed')) and
                row.get('retired_gc', {}).get('selected_unique_retained') is False and
                row['retired_gc'].get('selected_image_retained') is False and
                row['retired_gc'].get('remaining_generation_preserved') is True,
                'startup lifecycle case or retired-GC proof is incomplete: ' + name)
        validate_selector(row)
        subject = 'b' if name == 'capture-failure' else 'a'
        require(row.get('collection_subject_generation') == subject and
                row.get('preserved_generation') == ('a' if subject == 'b' else 'b') and
                isinstance(row.get('independently_selected_digest'), str) and
                re.fullmatch('[0-9a-f]{64}', row['independently_selected_digest']) is not None and
                row.get('collection_subject_digest') == row['independently_selected_digest'],
                'startup GC did not collect the actual independently selected image: ' + name)
        expected = 72 if name in FACTORY_ERRORS else 71 if name in ('helper-failure', 'capture-failure', 'helper-timeout') else \
            -signal.SIGKILL if name in ('parent-kill', 'helper-parent-kill') else 0
        terminal = row.get('terminal', {})
        require(type(terminal.get('returncode')) is int and terminal['returncode'] == expected and
                terminal.get('parent_reaped') is True and terminal.get('terminal_stdout_empty') is True and
                isinstance(terminal.get('launchd'), dict) and terminal['launchd'].get('reaped') is True,
                'startup lifecycle process retirement differs: ' + name)
        if name in FACTORY_ERRORS:
            installation_refusal(row.get('installation_refusal'), name)
            require(row.get('installation_refused') is True and row.get('capture_entered') is False and
                    row.get('readiness_published') is False and row.get('helper_started') is False,
                    'protected installation refusal reached helper, capture or readiness')
        elif name == 'helper-failure':
            terminal_failure(terminal, 'helper', errno.EINVAL)
            require(row.get('helper_failure_refused') is True and row.get('capture_entered') is False and
                    row.get('readiness_published') is False and row.get('repository_metadata_restored') is True and
                    row.get('helper_failure_uses_real_binary') is True,
                    'real helper failure reached capture/readiness or lost repository metadata')
        elif name in BLOCKED_HELPER_CASES:
            helper = row.get('blocked_helper', {})
            require(all(helper.get(key) is True for key in ('blocked_on_real_repository_lock', 'fixed_abi_only',
                    'legacy_and_control_references_not_inherited', 'inheritable_and_ambient_capabilities_empty',
                    'namespace_unchanged')) and row.get('observer_repository_lock_retired') is True and
                    row.get('capture_entered') is False and row.get('readiness_published') is False and
                    terminal.get('observed_helper', {}).get('reaped') is True,
                    'real helper cancellation lacks bounded isolation and retirement evidence')
            if name == 'helper-timeout':
                terminal_failure(terminal, 'helper', errno.ETIMEDOUT)
                require(row.get('bounded_helper_timeout_observed') is True and
                        terminal['observed_helper'].get('adopted_by_observer') is False,
                        'helper timeout was not owned by the real coordinator')
            else:
                require(row.get('helper_parent_death_observed') is True and
                        terminal['observed_helper'].get('adopted_by_observer') is True and
                        terminal['observed_helper'].get('returncode') == -signal.SIGKILL,
                        'real helper did not die with its exact parent')
        elif name == 'capture-failure':
            require(row.get('post_mutation_failure_terminal') is True and row.get('capture_entered') is True and
                    row.get('mounted_image_policy_mismatch') is True and row.get('readiness_published') is False,
                    'capture failure did not reach the native terminal boundary')
        else:
            ready = row.get('ready', {})
            process_fds, guard_fds = ready.get('startup_process_fds'), ready.get('child_guard_fds')
            child = ready.get('launchd_pid')
            require(type(child) is int and child > 0 and row.get('initial', {}).get('launchd_pid') == child and
                    isinstance(process_fds, list) and len(process_fds) == 1 and
                    isinstance(guard_fds, list) and len(guard_fds) == 1 and
                    all(type(fd) is int and fd > 2 for fd in process_fds + guard_fds) and
                    len(set(process_fds + guard_fds)) == 2 and
                    row.get('owner', {}).get('pidfd_processes') == {str(fd): child for fd in process_fds + guard_fds},
                    'startup process lifetime differs from original child/guard')
            require(row.get('ready', {}).get('startup_coordinator_joined') is True and
                    row['ready'].get('strict_helper_policy_enforced') is True and
                    row['ready'].get('installed_selector_joined') is True and row['ready'].get('selector_invoked') is True and
                    row['ready'].get('startup_filesystem_prepared') is True and
                    row['ready'].get('legacy_declarations_unused') is True and
                    row.get('live_gc', {}).get('selected_unique_retained') is True and
                    row['live_gc'].get('selected_image_retained') is True and
                    all(row.get('owner', {}).get(key) is True for key in ('namespace_unchanged',
                        'no_data_descriptor_before_release', 'real_startup_directories_preserved',
                        'ready_child_guard_retained', 'initial_process_lifetime_retained',
                        'namespace_reservation_exclusive')),
                    'startup live GC, strict helper or owned namespace handoff is incomplete')
            if name == 'parent-kill':
                require(row.get('abrupt_parent_death_observed') is True, 'startup kill control was not observed')
            else:
                validate_owner_final({'passed': True, 'observations': row.get('observations', {})}, value['entry_count'])
        if name == 'namespace-pin':
            require(row.get('namespace_only_gc', {}).get('selected_unique_retained') is True and
                    row['namespace_only_gc'].get('selected_image_retained') is True and
                    row.get('namespace_pin_outlived_all_processes') is True and
                    row.get('namespace_pin_closed') is True, 'namespace-only mount lifetime is incomplete')


def run_cases(root, fixture, uid, gid):
    result = {'kind': 'darling-composefs-startup-lifecycle', 'status': 'failed', 'cases': {},
              'startup_owner_joined': False, 'startup_coordinator_joined': False,
              'installed_selector_joined': False,
              'all_children_reaped': False, 'outer_mounts_unchanged': False,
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
            require(row.get('status') == 'completed' and row.get('startup_owner_joined') is True and
                    row.get('startup_coordinator_joined') is True and row.get('installed_selector_joined') is True,
                    'startup lifecycle case failed: ' + name)
        try:
            os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            result['all_children_reaped'] = True
        result['outer_mounts_unchanged'] = mountinfo == Path('/proc/self/mountinfo').read_bytes() and \
            namespace == namespace_identity('self')
        require(result['all_children_reaped'] and result['outer_mounts_unchanged'],
                'startup lifecycle cleanup did not preserve the outer supervisor')
        result.update(status='completed', startup_owner_joined=True, startup_coordinator_joined=True, installed_selector_joined=True,
                      same_existing_namespace_through_capture=True, upstream_gc_lifetime_verified=True)
        validate_result(result)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        result.update(status='failed', startup_owner_joined=False, startup_coordinator_joined=False, installed_selector_joined=False,
                      error=type(error).__name__ + ': ' + str(error))
    result['elapsed_ms'] = round((time.monotonic() - started) * 1000, 3)
    compact_details(result)
    require(len(encoded(result)) <= MAX_RESULT, 'startup lifecycle receipt exceeds its transport allowance')
    return result
, Path('/proc', str(pid), 'fdinfo', str(number)).read_text(), re.M)
        require(match is not None, 'startup retained descriptor flags are absent')
        flags[str(number)] = int(match[1], 8)
        require(flags[str(number)] & os.O_CLOEXEC, 'startup reference is not close-on-exec')
        if number in path_fds:
            require(flags[str(number)] & os.O_PATH, 'startup directory is not an O_PATH reference')
    for number in namespace_fds:
        descriptor = os.stat(base / str(number))
        current = os.stat('/proc/' + str(pid) + '/ns/mnt')
        require((descriptor.st_dev, descriptor.st_ino) == (current.st_dev, current.st_ino),
                'startup namespace reservation pins a different mount namespace')
    return {'descriptors': actual, 'targets': targets, 'flags': flags}

def namespace_identity(pid):
    value = os.stat('/proc/' + str(pid) + '/ns/mnt')
    return {'device': value.st_dev, 'inode': value.st_ino}


def legacy_descriptors(value):
    result = value.get('startup_directory_fds')
    require(isinstance(result, list) and len(result) == 2 and len(set(result)) == 2 and
            all(type(number) is int and number > 2 for number in result),
            'real startup directory reference inventory differs')
    return result


def instance_observation(actor, initial, uid, gid, outer_namespace):
    require(initial.get('phase') == 'instance' and type(initial.get('host_pid')) is int and
            initial['host_pid'] == actor.pid and initial.get('launchd_waiting') is True and
            initial.get('real_startup_directories') is True,
            'startup consumer did not expose its real pre-mount instance phase')
    actor.bind_launchd(initial.get('launchd_pid'))
    owner_status = native.host_status(actor.pid)
    require(int(owner_status['PPid']) == os.getpid(), 'startup parent is not the direct observer child')
    owner_identity = shared.credentials(actor.pid)
    require(owner_identity['uids'] == owner_identity['gids'] == [0] * 4,
            'startup owner was not native root before mounting')
    namespace = namespace_identity(actor.pid)
    require(namespace != outer_namespace and namespace_identity(actor.launchd_pid) == namespace,
            'startup instance or launchd mount namespace differs')
    controls, legacy = protocol_descriptors(initial), legacy_descriptors(initial)
    require(not set(controls) & set(legacy), 'startup control aliases a directory reference')
    child_control = initial.get('child_control_fd')
    require(type(child_control) is int and child_control > 2, 'launchd control descriptor is absent')
    child_status = native.host_status(actor.launchd_pid)
    require(child_status['NSpid'].split() == [str(actor.launchd_pid), '1'],
            'launchd is not PID 1 in the newly cloned child PID namespace')
    return {'namespace': namespace, 'owner_credentials': owner_identity,
            'owner_descriptors': descriptor_observation(actor.pid, [0, 1, 2] + controls + legacy,
                socket_fds=controls, path_fds=legacy),
            'launchd_credentials': ordinary_credentials(actor.launchd_pid, uid, gid),
            'launchd_descriptors': descriptor_observation(actor.launchd_pid,
                [0, 1, 2, child_control], socket_fds=[child_control]),
            'launchd_waiting_before_mount': True, 'child_pid_namespace_init': True,
            'real_startup_directories': True, 'slave_transition_in_existing_instance': True,
            'shared_master_topology_reproduced': False}


def installation_refusal(value, name):
    require(name in FACTORY_ERRORS and isinstance(value, dict) and
            value.get('phase') == 'installation-refused' and type(value.get('error')) is int and
            value['error'] == FACTORY_ERRORS[name] and value.get('child_reaped') is True and
            value.get('descriptors_retired') is True and value.get('selector_invoked') is True and
            value.get('installed_selector_joined') is True and
            value.get('selector_record_replaced') is (name == 'stale-selection') and
            value.get('capture_entered') is False and value.get('helper_started') is False and
            value.get('startup_coordinator_joined') is True,
            'protected installation refusal or child retirement differs')
    return value


def terminal_failure(terminal, stage, native_errno):
    require(terminal.get('returncode') == 71 and terminal.get('terminal_stdout_empty') is True and
            re.search(r'^Cannot complete protected Composefs startup: ' + re.escape(stage) +
                r': [^\n]+ \(errno=' + str(native_errno) + r'\)$', terminal.get('stderr', ''), re.M),
            'coordinator terminal stage or original native errno differs')
    return {'stage': stage, 'errno': native_errno, 'terminal_status': 71}


def blocked_helper_observation(actor, helper, repo, target, selected, namespace):
    # An exclusive observer flock holds the real helper in upstream Repo::open_path.
    # Observe the fixed executable and its actual blocking syscall before a kill
    # or the coordinator deadline. This is not a fake-helper response control.
    expected = helper.stat()
    deadline = time.monotonic() + 5
    while True:
        children = Path('/proc', str(actor.pid), 'task', str(actor.pid), 'children').read_text().split()
        for child in children:
            pid = int(child)
            if pid == actor.launchd_pid:
                continue
            try:
                observed = Path('/proc', child, 'exe').stat()
                syscall = Path('/proc', child, 'syscall').read_text().strip()
            except FileNotFoundError:
                continue
            fields = syscall.split()
            if (observed.st_dev, observed.st_ino) != (expected.st_dev, expected.st_ino) or len(fields) < 3:
                continue
            # The bound static helper ABI and native VM are x86-64 Linux.
            if fields[0] != '73' or int(fields[1], 16) != 5 or int(fields[2], 16) != 1:
                continue
            require(actor.helper_pid is None, 'repeated helper identity binding')
            actor.helper_pidfd, actor.helper_pid = os.pidfd_open(pid), pid
            require(int(native.host_status(pid)['PPid']) == actor.pid and namespace_identity(pid) == namespace,
                    'blocked helper parent or established namespace differs')
            descriptors = descriptor_observation(pid, list(range(6)))
            require(descriptors['targets']['0'] == '/dev/null' and
                    all(descriptors['targets'][str(fd)].startswith('pipe:[') for fd in (1, 2)) and
                    descriptors['targets']['3'] == descriptors['targets']['5'] == str(repo) and
                    descriptors['targets']['4'] == str(target),
                    'dedicated helper inherited a source capability beyond its fixed ABI')
            raw_arguments = Path('/proc', child, 'cmdline').read_bytes().split(b'\0')
            require(raw_arguments == [b'darling-composefs-mount', selected.encode(), b''],
                    'dedicated helper argument vector differs')
            environment = sorted(Path('/proc', child, 'environ').read_bytes().split(b'\0')[:-1])
            require(environment == [b'LC_ALL=C', b'OPENSSL_CONF=/dev/null'],
                    'dedicated helper inherited an uncontrolled runtime environment')
            identity = shared.credentials(pid)
            require(identity['uids'] == identity['gids'] == [0] * 4 and
                    int(native.host_status(pid)['CapInh'], 16) == 0 and
                    int(native.host_status(pid)['CapAmb'], 16) == 0,
                    'dedicated helper native identity or inheritable capabilities differ')
            return {'pid': pid, 'executable_identity': list(shared.identity(observed)),
                'executable_sha256': backing.sha256(backing.read_regular(helper, backing.MAX_PROBE)),
                'descriptors': descriptors, 'credentials': identity, 'syscall': syscall,
                'blocked_on_real_repository_lock': True, 'fixed_abi_only': True,
                'legacy_and_control_references_not_inherited': True,
                'inheritable_and_ambient_capabilities_empty': True, 'namespace_unchanged': True}
        require(time.monotonic() < deadline, 'real helper did not reach its bounded repository lock observation')
        time.sleep(0.01)


def owner_observation(actor, value, initial, target, uid, gid, namespace):
    require(value.get('ready') is True and value.get('startup_owner') is True and
            value.get('native_transition') is True and value.get('typed_handoff_completed') is True and
            value.get('startup_owner_consumed') is True and value.get('launchd_waiting') is True and
            value.get('startup_coordinator_joined') is True and value.get('strict_helper_policy_enforced') is True and
            value.get('installed_selector_joined') is True and value.get('selector_invoked') is True and
            value.get('startup_filesystem_prepared') is True and value.get('legacy_declarations_unused') is True and
            value.get('host_pid') == actor.pid and value.get('launchd_pid') == actor.launchd_pid and
            value.get('dumpable') == 0 and type(value.get('retained_descriptors')) is int and
            value['retained_descriptors'] == 1, 'startup coordinator did not complete its confined typed handoff')
    roots = value.get('root_fds')
    require(isinstance(roots, list) and len(roots) == 1 and type(roots[0]) is int and roots[0] > 2 and
            value.get('root_fd') == roots[0], 'startup owner retained root inventory differs')
    controls, legacy = protocol_descriptors(value), legacy_descriptors(value)
    guards = value.get('child_guard_fds')
    require(isinstance(guards, list) and len(guards) == 1 and type(guards[0]) is int and guards[0] > 2,
            'startup owner did not retain its exact child lifetime guard')
    process_fds = value.get('startup_process_fds')
    require(isinstance(process_fds, list) and len(process_fds) == 1 and
            type(process_fds[0]) is int and process_fds[0] > 2,
            'startup filesystem did not retain the original initial-process lifetime')
    expected = [0, 1, 2] + controls + roots + legacy + guards + process_fds
    require(len(expected) == len(set(expected)) and controls == protocol_descriptors(initial) and
            legacy == legacy_descriptors(initial), 'startup reference ownership changed')
    base = Path('/proc', str(actor.pid), 'fd')
    actual = sorted(int(number) for number in os.listdir(base))
    extra = sorted(set(actual) - set(expected))
    require(len(extra) == 1, 'startup owner did not retain exactly one additional namespace reservation')
    namespace_fds = extra
    expected += namespace_fds
    observed = descriptor_observation(actor.pid, expected, socket_fds=controls,
        path_fds=legacy + roots, pid_fds=guards + process_fds, namespace_fds=namespace_fds)
    namespace_probe = os.open('/proc/' + str(actor.pid) + '/ns/mnt', os.O_RDONLY | os.O_CLOEXEC)
    try:
        try:
            fcntl.flock(namespace_probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            require(error.errno in (errno.EAGAIN, errno.EWOULDBLOCK),
                    'mount namespace reservation failed with an unexpected error')
        else:
            fcntl.flock(namespace_probe, fcntl.LOCK_UN)
            raise ValueError('startup owner did not retain exclusive mount-namespace ownership')
    finally:
        os.close(namespace_probe)
    pidfds = {}
    for descriptor in guards + process_fds:
        raw = Path('/proc', str(actor.pid), 'fdinfo', str(descriptor)).read_text()
        matched = re.search(r'^Pid:\s+([0-9]+)$', raw, re.M)
        require(matched is not None and int(matched[1]) == actor.launchd_pid,
                'startup retained pidfd does not identify the actual initial child')
        pidfds[str(descriptor)] = int(matched[1])
    require(observed['targets'][str(roots[0])] == str(target), 'startup owner retained a different root')
    require(namespace_identity(actor.pid) == namespace_identity(actor.launchd_pid) == namespace,
            'startup coordinator changed the established instance namespace')
    child_control = initial['child_control_fd']
    return {'independent_credentials': ordinary_credentials(actor.pid, uid, gid),
            'descriptors': observed, 'launchd_credentials': ordinary_credentials(actor.launchd_pid, uid, gid),
            'launchd_descriptors': descriptor_observation(actor.launchd_pid,
                [0, 1, 2, child_control], socket_fds=[child_control]),
            'no_data_descriptor_before_release': True, 'namespace_unchanged': True,
            'namespace_reservation_exclusive': True, 'namespace_reservation_fds': namespace_fds,
            'real_startup_directories_preserved': True, 'ready_child_guard_retained': True,
            'initial_process_lifetime_retained': True, 'pidfd_processes': pidfds,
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
                'launchd_access_denied', 'instance_mount_namespace_preserved', 'startup_coordinator_joined',
                'installed_selector_joined', 'selector_invoked',
                'startup_filesystem_prepared', 'legacy_declarations_unused', 'initial_process_lifetime_verified',
                'real_startup_directories_preserved', 'coordinator_ready_guard_completed',
                'namespace_reservation_exclusive')),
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


def selector_observation(path):
    try:
        state = path.lstat()
    except FileNotFoundError:
        return {'present': False, 'path': str(path)}
    require(stat.S_ISREG(state.st_mode) and state.st_nlink == 1 and state.st_uid == state.st_gid == 0 and
            stat.S_IMODE(state.st_mode) == 0o600 and 0 < state.st_size <= 4096,
            'fixture selector native protection or bound differs')
    raw = backing.read_regular(path, 4096)
    require(len(raw) == state.st_size and shared.identity(path.lstat()) == shared.identity(state),
            'fixture selector changed during observation')
    try:
        record = selector_author.contract.json_input(raw)
    except (ValueError, UnicodeError):
        record = None
    return {'present': True, 'path': str(path), 'identity': list(shared.identity(state)),
        'uid': state.st_uid, 'gid': state.st_gid, 'mode': stat.S_IMODE(state.st_mode), 'links': state.st_nlink,
        'bytes': len(raw), 'sha256': backing.sha256(raw), 'record': record}


def installation_fixture(case_root, fixture, probe, name, uid, gid):
    installed = case_root / 'installed'
    installed.mkdir(mode=0o700)
    code, target, generation = installed / 'code', installed / 'mount', installed / 'generation'
    for directory in (code, target, generation):
        directory.mkdir(mode=0o700)
    (generation / 'metadata').mkdir(mode=0o700)
    selected = fixture['generations']['a']['selection']
    source = Path(selected['directory'])
    for relative in ('generation.json', 'input.json'):
        shared.write_new(generation / relative, backing.read_regular(source / relative), 0o600)
    catalogs = sorted((source / 'metadata').iterdir())
    require(0 < len(catalogs) <= 256, 'startup policy catalog count differs')
    for catalog in catalogs:
        shared.write_new(generation / 'metadata' / catalog.name, backing.read_regular(catalog), 0o600)
    require(backing.sha256(backing.read_regular(generation / 'generation.json')) == selected['manifest_sha256'],
            'startup installed policy does not bind the independent selection')
    helper = code / 'darling-composefs-mount'
    helper_bytes = backing.read_regular(Path(fixture['mount_helper']), backing.MAX_PROBE)
    require(backing.sha256(helper_bytes) == fixture['mount_helper_sha256'], 'startup fixed mount helper changed')
    if name == 'runtime-mismatch':
        helper_bytes = backing.read_regular(Path(fixture['consumer']), backing.MAX_PROBE)
    shared.write_new(helper, helper_bytes, 0o555)
    repo = installed / 'repo'
    built = probe.call('build', repo, fixture['generations']['a']['tree'], fixture['generations']['b']['tree'])
    parts = backing.partition(repo, built, fixture)
    image = built['images']['b' if name == 'capture-failure' else 'a']
    image_path = backing.object_path(repo, image['object_path'])
    prefix = case_root / 'legacy-prefix'
    prefix.mkdir(mode=0o700)
    choice = selector_author.authored(selected['generation_id'], selected['manifest_sha256'],
        image['digest'], VOLUME_ID, backing.sha256(helper_bytes), uid, gid,
        guest_device=301, guest_stat_source='backing-observation',
        guest_stat_flags=0, guest_stat_generation=57)
    expected_choice = dict(choice)
    publication = selector_author.publish_native(installed, choice)
    require(publication.get('status') == 'selection-published-unadmitted' and
            publication.get('selection_published') is True and publication.get('image_fsverity_measured') is True,
            'actual native selector authoring did not publish the explicit protected choice')
    record_path = installed / 'selection.json'
    valid_raw = backing.read_regular(record_path, 4096)
    require(selector_author.contract.json_input(valid_raw) == choice and
            publication.get('selection_sha256') == backing.sha256(valid_raw),
            'actual native selector publication readback differs')
    if name == 'selection-mismatch':
        choice['volume_id'] = '0' * 32
    elif name == 'launcher-mismatch':
        choice['launcher_uid'] = uid + 1
    elif name == 'helper-hash-mismatch':
        choice['helper_sha256'] = ('1' if choice['helper_sha256'][0] != '1' else '2') + choice['helper_sha256'][1:]
    if name == 'missing-selection':
        record_path.unlink()
    elif name == 'malformed-selection':
        record_path.write_bytes(b'{invalid-selection\n')
    elif name in ('selection-mismatch', 'launcher-mismatch', 'helper-hash-mismatch'):
        record_path.write_bytes(encoded(choice))
    elif name == 'stale-selection':
        shared.write_new(installed / 'selection.next', valid_raw, 0o600)
    selector = {'publication': publication, 'expected': expected_choice, 'before': selector_observation(record_path)}
    if name == 'unprotected-helper':
        helper.chmod(0o777)
    elif name == 'unprotected-ancestry':
        installed.chmod(0o777)
    metadata_original = None
    if name == 'helper-failure':
        original = repo / 'meta.json'
        metadata_original = {'identity': list(shared.identity(original.lstat())),
            'sha256': backing.sha256(backing.read_regular(original))}
        original.rename(repo / 'meta.json.original')
        shared.write_new(original, b'{invalid-json\n', 0o600)
    return {'installed': installed, 'helper': helper, 'target': target, 'generation': generation,
        'repo': repo, 'built': built, 'parts': parts, 'image': image, 'image_path': image_path,
        'selection': selected, 'legacy_lower': fixture['generations']['a']['tree'], 'legacy_prefix': prefix,
        'selector': selector,
        'metadata_original': metadata_original, 'metadata_restored': False,
        'helper_sha256': backing.sha256(helper_bytes)}


def restore_installation(inputs):
    # Restore the original protected metadata inode before upstream GC opens it.
    # Other deliberately refused protections are restored before bounded cleanup.
    repo = inputs['repo']
    original = inputs.get('metadata_original')
    if original is not None and not inputs['metadata_restored']:
        (repo / 'meta.json').unlink()
        (repo / 'meta.json.original').rename(repo / 'meta.json')
        require(list(shared.identity((repo / 'meta.json').lstat())) == original['identity'] and
                backing.sha256(backing.read_regular(repo / 'meta.json')) == original['sha256'],
                'helper refusal fixture did not restore the exact repository metadata')
        inputs['metadata_restored'] = True
    inputs['installed'].chmod(0o700)
    inputs['helper'].chmod(0o555)


def _case(root, fixture, uid, gid, name, outer_namespace):
    result = {'name': name, 'status': 'failed', 'commands': [], 'all_children_reaped': False,
              'namespace_retired': False, 'root_fixture_removed': False,
              'startup_owner_joined': False, 'startup_coordinator_joined': False,
              'installed_selector_joined': False,
              'production_startup': False, **backing.UNQUALIFIED}
    actor, namespace_pin, case_root, pin, repository_lock, inputs = None, None, None, None, None, None
    try:
        # Every repository and private namespace retires before the next case.
        # Preserve the established cleanup object/byte/depth and identity bounds.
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
        probe = backing.Probe(fixture['probe'], fixture['runtime'], result['commands'])
        inputs = installation_fixture(case_root, fixture, probe, name, uid, gid)
        target, repo, built, parts = (inputs[key] for key in ('target', 'repo', 'built', 'parts'))
        selected = inputs['image']['digest']
        subject = 'b' if name == 'capture-failure' else 'a'
        preserved = 'a' if subject == 'b' else 'b'
        # gc_observation calls its collected/preserved roles a/b. The image-B,
        # policy-A capture refusal must collect the image that was mounted.
        gc_images = {'a': built['images'][subject], 'b': built['images'][preserved]}
        gc_parts = ({**parts, 'a_only': parts['b_only'], 'b_only': parts['a_only']}
                    if subject == 'b' else parts)
        collection_digest = gc_images['a']['digest']
        require(collection_digest == selected, 'startup GC subject is not the independently selected image')
        selection = inputs['selection']
        result.update(build=built, external_objects=parts, installed_helper_sha256=inputs['helper_sha256'],
            independently_selected_digest=selected, collection_subject_digest=collection_digest,
            collection_subject_generation=subject, preserved_generation=preserved, selector=inputs['selector'])
        command = [fixture['runtime']['loader'], '--library-path', fixture['runtime']['library_path'],
            str(fixture['consumer']), '--startup-owner', str(inputs['generation']), selection['generation_id'],
            selection['manifest_sha256'], str(inputs['image_path']), selected, str(target), str(uid), str(gid),
            str(inputs['installed']), str(inputs['legacy_lower']), str(inputs['legacy_prefix'])]
        if name != 'normal':
            command.append('--' + name)
        result['command'] = command
        if name in BLOCKED_HELPER_CASES:
            repository_lock = os.open(repo, native.DIRECTORY)
            fcntl.flock(repository_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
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
        if name in FACTORY_ERRORS:
            result['installation_refusal'] = installation_refusal(actor.receive(), name)
            result['terminal'] = actor.finish(72)
            result.update(installation_refused=True, capture_entered=False, readiness_published=False,
                helper_started=False)
        elif name == 'helper-failure':
            result['terminal'] = actor.finish(71)
            result['failure'] = terminal_failure(result['terminal'], 'helper', errno.EINVAL)
            result.update(helper_failure_refused=True, capture_entered=False, readiness_published=False,
                helper_failure_uses_real_binary=True)
        elif name in BLOCKED_HELPER_CASES:
            result['blocked_helper'] = blocked_helper_observation(actor, inputs['helper'], repo, target,
                selected, namespace)
            if name == 'helper-parent-kill':
                actor.kill_parent()
                result['terminal'] = actor.finish(-signal.SIGKILL)
                helper = result['terminal']['observed_helper']
                require(helper['adopted_by_observer'] is True and helper['returncode'] == -signal.SIGKILL,
                        'real blocked helper did not die with its exact parent')
                result['helper_parent_death_observed'] = True
            else:
                result['terminal'] = actor.finish(71, seconds=25)
                result['failure'] = terminal_failure(result['terminal'], 'helper', errno.ETIMEDOUT)
                require(result['terminal']['observed_helper']['adopted_by_observer'] is False,
                        'timed-out helper was not reaped by its coordinator')
                result['bounded_helper_timeout_observed'] = True
            result.update(capture_entered=False, readiness_published=False)
        elif name == 'capture-failure':
            result['terminal'] = actor.finish(71)
            require('Cannot complete protected generation startup:' in result['terminal']['stderr'],
                    'capture refusal did not reach the real native capture terminal boundary')
            result.update(post_mutation_failure_terminal=True, capture_entered=True, readiness_published=False,
                mounted_image_policy_mismatch=True)
        else:
            ready = actor.receive()
            result['ready'] = ready
            result['owner'] = owner_observation(actor, ready, initial, target, uid, gid, namespace)
            result['remove_ref'] = probe.call('remove-ref', repo, subject)
            result['live_gc'] = gc_observation(probe, repo, collection_digest, gc_parts, gc_images, retained=True)
            require(namespace_identity('self') == outer_namespace, 'GC observer entered the instance namespace')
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
        result['selector']['after'] = selector_observation(inputs['installed'] / 'selection.json')
        validate_selector(result)
        result['all_children_reaped'] = True
        if repository_lock is not None:
            os.close(repository_lock)
            repository_lock = None
            result['observer_repository_lock_retired'] = True
        restore_installation(inputs)
        if inputs.get('metadata_original') is not None:
            result.update(repository_metadata_restored=inputs['metadata_restored'],
                repository_original_metadata=inputs['metadata_original'])
        if 'remove_ref' not in result:
            result['remove_ref'] = probe.call('remove-ref', repo, subject)
        if namespace_pin is not None:
            result['namespace_only_gc'] = gc_observation(probe, repo, collection_digest, gc_parts, gc_images, retained=True)
            result['namespace_pin_outlived_all_processes'] = True
            os.close(namespace_pin)
            namespace_pin = None
            result['namespace_pin_closed'] = True
        result['retired_gc'] = gc_observation(probe, repo, collection_digest, gc_parts, gc_images, retained=False)
        require(not list(target.iterdir()) and namespace_identity('self') == outer_namespace,
                'startup mount escaped the instance namespace')
        result.update(namespace_retired=True, outside_mountpoint_empty=True, status='completed',
                      startup_owner_joined=True, startup_coordinator_joined=True, installed_selector_joined=True)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        result.update(error=type(error).__name__ + ': ' + str(error))
        if isinstance(error, selector_author.SelectionError):
            result['selector_publication_failure'] = error.receipt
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
            if repository_lock is not None:
                os.close(repository_lock)
                repository_lock = None
                result['observer_repository_lock_retired'] = True
            if namespace_pin is not None:
                os.close(namespace_pin)
                namespace_pin = None
                result['namespace_pin_closed'] = True
            if case_root is not None:
                require(pin is not None and 'cleanup_error' not in result,
                        'startup case fixture cannot retire before its owned resources')
                if inputs is not None:
                    restore_installation(inputs)
                native.cleanup(case_root, pin)
                require(not case_root.exists(), 'startup case fixture survived bounded cleanup')
                result['root_fixture_removed'] = True
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            result.update(status='failed', cleanup_error=type(error).__name__ + ': ' + str(error))
        finally:
            if pin is not None:
                os.close(pin)
    if result['status'] != 'completed' or result['root_fixture_removed'] is not True:
        result['startup_owner_joined'] = result['startup_coordinator_joined'] = result['installed_selector_joined'] = False
    backing.compact_command_duplicates(result)
    return result


def validate_selector(row, *, invocation='--startup-owner'):
    """Join actual authoring, protected file readback and native selector outcome."""
    name, selector = row['name'], row.get('selector')
    require(isinstance(selector, dict), 'installed selector observations are absent')
    expected, published = selector.get('expected'), selector.get('publication')
    require(isinstance(expected, dict) and selector_author.validated_choice(expected) == expected,
            'independent installed selection is not canonical')
    require(expected['format'] == 2 and expected['guest_device'] == 301 and
            expected['guest_stat_source'] == 'backing-observation' and
            expected['guest_stat_flags'] == 0 and expected['guest_stat_generation'] == 57 and
            expected['image_fsverity_sha256'] == row['independently_selected_digest'] and
            expected['helper_sha256'] == row['installed_helper_sha256'] and expected['volume_id'] == VOLUME_ID and
            expected['launcher_uid'] == expected['launcher_gid'] == 1001,
            'installed selection does not bind protected stat policy, measured helper/image and current launcher')
    command = row.get('command')
    require(invocation in ('--startup-owner', '--installed') and
            isinstance(command, list) and command.count(invocation) == 1,
            'startup invocation evidence is absent')
    at = command.index(invocation)
    require(len(command) - at in (12, 13) and command[at + 2] == expected['generation_id'] and
            command[at + 3] == expected['manifest_sha256'] and command[at + 5] == expected['image_fsverity_sha256'] and
            command[at + 7:at + 9] == [str(expected['launcher_uid']), str(expected['launcher_gid'])] and
            command[at + 9] == str(Path(row['fixture']['path']) / 'installed'),
            'installed selector does not bind the independently invoked generation and launcher')
    require(isinstance(published, dict) and published.get('status') == 'selection-published-unadmitted' and
            published.get('publication_attempted') is True and published.get('selection_published') is True and
            published.get('native_root_protection_observed') is True and published.get('development_untrusted') is False and
            published.get('image_fsverity_measured') is True and published.get('pending_cleanup') == 'published-retained' and
            all(published.get(key) is False for key in selector_author.contract.FALSE_QUALIFICATIONS) and
            published.get('trusted_selection_qualified') is False and
            published.get('selection_sha256') == backing.sha256(encoded(expected)),
            'actual native installer publication is incomplete or admits a guest')
    before, after = selector.get('before'), selector.get('after')
    path = str(Path(row['fixture']['path']) / 'installed' / 'selection.json')
    require(isinstance(before, dict) and isinstance(after, dict) and
            before.get('path') == after.get('path') == published.get('selection_path') == path,
            'installed selector pathname differs from the fixed instance')
    if name == 'missing-selection':
        require(before == after == {'present': False, 'path': path}, 'missing selector was substituted or recreated')
        return
    require(before.get('present') is True and after.get('present') is True and
            before.get('uid') == before.get('gid') == 0 and type(before.get('mode')) is int and
            before['mode'] == 0o600 and type(before.get('links')) is int and before['links'] == 1 and
            isinstance(before.get('identity'), list) and len(before['identity']) == 2 and
            all(type(number) is int and number >= 0 for number in before['identity']),
            'installed selector protection or identity differs')
    observed = dict(expected)
    if name == 'selection-mismatch':
        observed['volume_id'] = '0' * 32
    elif name == 'launcher-mismatch':
        observed['launcher_uid'] += 1
    elif name == 'helper-hash-mismatch':
        original = observed['helper_sha256']
        observed['helper_sha256'] = ('1' if original[0] != '1' else '2') + original[1:]
    raw = b'{invalid-selection\n' if name == 'malformed-selection' else encoded(observed)
    require(before.get('record') == (None if name == 'malformed-selection' else observed) and
            type(before.get('bytes')) is int and before['bytes'] == len(raw) and
            before.get('sha256') == backing.sha256(raw), 'installed selector bytes differ from the controlled authored choice')
    if name == 'stale-selection':
        require(after.get('identity') != before['identity'] and isinstance(after.get('identity'), list) and
                len(after['identity']) == 2 and all(type(number) is int and number >= 0 for number in after['identity']) and
                {key: item for key, item in after.items() if key != 'identity'} ==
                {key: item for key, item in before.items() if key != 'identity'},
                'stale selector case did not replace only the exact protected inode')
    else:
        require(after == before, 'installed selector changed while the native case ran')


def validate_result(value):
    value = expanded_details(value)
    require(isinstance(value, dict) and value.get('kind') == 'darling-composefs-startup-lifecycle' and
            value.get('status') == 'completed' and value.get('startup_owner_joined') is True and
            value.get('startup_coordinator_joined') is True and value.get('production_startup') is False and
            value.get('installed_selector_joined') is True and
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
                all(row.get(key) is True for key in ('startup_owner_joined', 'startup_coordinator_joined', 'installed_selector_joined',
                    'all_children_reaped', 'namespace_retired', 'outside_mountpoint_empty', 'root_fixture_removed')) and
                row.get('retired_gc', {}).get('selected_unique_retained') is False and
                row['retired_gc'].get('selected_image_retained') is False and
                row['retired_gc'].get('remaining_generation_preserved') is True,
                'startup lifecycle case or retired-GC proof is incomplete: ' + name)
        validate_selector(row)
        subject = 'b' if name == 'capture-failure' else 'a'
        require(row.get('collection_subject_generation') == subject and
                row.get('preserved_generation') == ('a' if subject == 'b' else 'b') and
                isinstance(row.get('independently_selected_digest'), str) and
                re.fullmatch('[0-9a-f]{64}', row['independently_selected_digest']) is not None and
                row.get('collection_subject_digest') == row['independently_selected_digest'],
                'startup GC did not collect the actual independently selected image: ' + name)
        expected = 72 if name in FACTORY_ERRORS else 71 if name in ('helper-failure', 'capture-failure', 'helper-timeout') else \
            -signal.SIGKILL if name in ('parent-kill', 'helper-parent-kill') else 0
        terminal = row.get('terminal', {})
        require(type(terminal.get('returncode')) is int and terminal['returncode'] == expected and
                terminal.get('parent_reaped') is True and terminal.get('terminal_stdout_empty') is True and
                isinstance(terminal.get('launchd'), dict) and terminal['launchd'].get('reaped') is True,
                'startup lifecycle process retirement differs: ' + name)
        if name in FACTORY_ERRORS:
            installation_refusal(row.get('installation_refusal'), name)
            require(row.get('installation_refused') is True and row.get('capture_entered') is False and
                    row.get('readiness_published') is False and row.get('helper_started') is False,
                    'protected installation refusal reached helper, capture or readiness')
        elif name == 'helper-failure':
            terminal_failure(terminal, 'helper', errno.EINVAL)
            require(row.get('helper_failure_refused') is True and row.get('capture_entered') is False and
                    row.get('readiness_published') is False and row.get('repository_metadata_restored') is True and
                    row.get('helper_failure_uses_real_binary') is True,
                    'real helper failure reached capture/readiness or lost repository metadata')
        elif name in BLOCKED_HELPER_CASES:
            helper = row.get('blocked_helper', {})
            require(all(helper.get(key) is True for key in ('blocked_on_real_repository_lock', 'fixed_abi_only',
                    'legacy_and_control_references_not_inherited', 'inheritable_and_ambient_capabilities_empty',
                    'namespace_unchanged')) and row.get('observer_repository_lock_retired') is True and
                    row.get('capture_entered') is False and row.get('readiness_published') is False and
                    terminal.get('observed_helper', {}).get('reaped') is True,
                    'real helper cancellation lacks bounded isolation and retirement evidence')
            if name == 'helper-timeout':
                terminal_failure(terminal, 'helper', errno.ETIMEDOUT)
                require(row.get('bounded_helper_timeout_observed') is True and
                        terminal['observed_helper'].get('adopted_by_observer') is False,
                        'helper timeout was not owned by the real coordinator')
            else:
                require(row.get('helper_parent_death_observed') is True and
                        terminal['observed_helper'].get('adopted_by_observer') is True and
                        terminal['observed_helper'].get('returncode') == -signal.SIGKILL,
                        'real helper did not die with its exact parent')
        elif name == 'capture-failure':
            require(row.get('post_mutation_failure_terminal') is True and row.get('capture_entered') is True and
                    row.get('mounted_image_policy_mismatch') is True and row.get('readiness_published') is False,
                    'capture failure did not reach the native terminal boundary')
        else:
            ready = row.get('ready', {})
            process_fds, guard_fds = ready.get('startup_process_fds'), ready.get('child_guard_fds')
            child = ready.get('launchd_pid')
            require(type(child) is int and child > 0 and row.get('initial', {}).get('launchd_pid') == child and
                    isinstance(process_fds, list) and len(process_fds) == 1 and
                    isinstance(guard_fds, list) and len(guard_fds) == 1 and
                    all(type(fd) is int and fd > 2 for fd in process_fds + guard_fds) and
                    len(set(process_fds + guard_fds)) == 2 and
                    row.get('owner', {}).get('pidfd_processes') == {str(fd): child for fd in process_fds + guard_fds},
                    'startup process lifetime differs from original child/guard')
            require(row.get('ready', {}).get('startup_coordinator_joined') is True and
                    row['ready'].get('strict_helper_policy_enforced') is True and
                    row['ready'].get('installed_selector_joined') is True and row['ready'].get('selector_invoked') is True and
                    row['ready'].get('startup_filesystem_prepared') is True and
                    row['ready'].get('legacy_declarations_unused') is True and
                    row.get('live_gc', {}).get('selected_unique_retained') is True and
                    row['live_gc'].get('selected_image_retained') is True and
                    all(row.get('owner', {}).get(key) is True for key in ('namespace_unchanged',
                        'no_data_descriptor_before_release', 'real_startup_directories_preserved',
                        'ready_child_guard_retained', 'initial_process_lifetime_retained',
                        'namespace_reservation_exclusive')),
                    'startup live GC, strict helper or owned namespace handoff is incomplete')
            if name == 'parent-kill':
                require(row.get('abrupt_parent_death_observed') is True, 'startup kill control was not observed')
            else:
                validate_owner_final({'passed': True, 'observations': row.get('observations', {})}, value['entry_count'])
        if name == 'namespace-pin':
            require(row.get('namespace_only_gc', {}).get('selected_unique_retained') is True and
                    row['namespace_only_gc'].get('selected_image_retained') is True and
                    row.get('namespace_pin_outlived_all_processes') is True and
                    row.get('namespace_pin_closed') is True, 'namespace-only mount lifetime is incomplete')


def run_cases(root, fixture, uid, gid):
    result = {'kind': 'darling-composefs-startup-lifecycle', 'status': 'failed', 'cases': {},
              'startup_owner_joined': False, 'startup_coordinator_joined': False,
              'installed_selector_joined': False,
              'all_children_reaped': False, 'outer_mounts_unchanged': False,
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
            require(row.get('status') == 'completed' and row.get('startup_owner_joined') is True and
                    row.get('startup_coordinator_joined') is True and row.get('installed_selector_joined') is True,
                    'startup lifecycle case failed: ' + name)
        try:
            os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            result['all_children_reaped'] = True
        result['outer_mounts_unchanged'] = mountinfo == Path('/proc/self/mountinfo').read_bytes() and \
            namespace == namespace_identity('self')
        require(result['all_children_reaped'] and result['outer_mounts_unchanged'],
                'startup lifecycle cleanup did not preserve the outer supervisor')
        result.update(status='completed', startup_owner_joined=True, startup_coordinator_joined=True, installed_selector_joined=True,
                      same_existing_namespace_through_capture=True, upstream_gc_lifetime_verified=True)
        validate_result(result)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        result.update(status='failed', startup_owner_joined=False, startup_coordinator_joined=False, installed_selector_joined=False,
                      error=type(error).__name__ + ': ' + str(error))
    result['elapsed_ms'] = round((time.monotonic() - started) * 1000, 3)
    compact_details(result)
    require(len(encoded(result)) <= MAX_RESULT, 'startup lifecycle receipt exceeds its transport allowance')
    return result
