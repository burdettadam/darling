#!/usr/bin/env python3
"""Initial Mach-O cases composed with the existing selected-startup observer.

Only the native entry point and bounded guest command output differ. The
instance, coordinator, descriptor, sibling-denial and GC observations are the
same existing functions. Their compact summaries are emitted after validation;
hashes identify the complete observations, without duplicating build receipts.
"""
import importlib.util
import errno
import math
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
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


contract = load('initial_macho_fixture_contract', HERE / 'contract.py')
server = load('initial_macho_selected_server', HERE.parent / 'composefs-backing/server.py')
startup, backing, native, shared = server.startup, server.backing, server.native, server.shared
require, encoded, reference = contract.require, contract.encoded, contract.reference

def disk_corpus():
    return load('initial_macho_disk_corpus', HERE.parents[1] / 'disk-image-consolidation/selected-corpus.py')

POLICY = 'POLICY_COMMAND tag=caller ruid=0 euid=0 rgid=0 egid=0'
MEMORY = 'MACH_VM_SHARED_MAP zero_fill=1 shared_writes=1 aligned=1 mappings_released=1 port_released=1'
STREAMS = 'MACH_STARTUP_STREAMS stdin_payload=1 stdin_eof=1 metadata=1 direction=1 alias=1 dup2=1 cloexec=1 nonblock=1 close=1 stderr=1'
PAM_STAT_INVENTORY = 'MACH_PAM_STAT_INVENTORY rows=11'
STREAM_STDERR = b'MACH_STARTUP_STDERR\n'
REFUSAL_STDERR = STREAM_STDERR + b'Failed to checkin with darlingserver\n'
FILES = ('MACH_REGULAR_FILE_READ bytes=42 first=6 alias=5 offset=11 positional=4 positional_offset=11 '
         'zero=0 partial=8 partial_offset=19 vector_partial=4 vector_offset=23 large=131089 vectors=1024 '
         'vector_bytes=131072 tail=17 eof=1 fault=1 metadata_fault=1 readonly_fault=1 unmapped_fault=1 '
         'aliases=1 cloexec=1 shared_mapping=1 writes_refused=1 snapshot_pread=1')
DIRECTORIES = ('MACH_DIRECTORY_DESCRIPTIONS open=1 metadata=1 getpath=1 getcwd=1 short=1 openat=1 '
               'fstatat=1 fchdir=1 thread_cwd=1 aliases=1 cloexec=1 nonblock=1 absolute=1 nofollow=1 '
               'traversal=1 refusals=1 cleanup=1')
ENUMERATION = ('MACH_DIRECTORY_ENUMERATION entries=102 libc=1 fdopendir=1 nested=1 empty=1 types=1 '
               'hardlinks=1 multi_batch=1 cookies=1 aliases=1 independent=1 abi=1 statfs=1 faults=1 '
               'eof=1 cleanup=1')
PATH_QUERIES = ('MACH_PATH_QUERIES readlink=1 readlinkat=1 counts=1 faults=1 anchors=1 cwd=1 '
                'access=1 credentials=1 groups=1 traversal=1 nofollow=1 readonly=1 cleanup=1')
STAT_TEMPLATE = 'MACH_READONLY_STAT device=301 uid={uid} gid={gid} size=42 generation=57 identity_stable=1 birth_absent=1 guard_fault=1 short_copy=1 legacy_parity=1 alias_survives_close=1 dispatch=1 invalid_fd=1 native_pipe=1 native_alias=1 native_refusals=1 path_stat=1 typed_path_stat=1 path_stat_dispatch=1 cwd_path_stat=1'
STAT = STAT_TEMPLATE.format(uid=999, gid=888)


def expected_stat(disk_generation):
    return STAT_TEMPLATE.format(uid=1000, gid=889) if disk_generation == 'b' else STAT


REPLACEMENT_OUTPUT = contract.REPLACEMENT_OUTPUT
CLOSED_STDERR_OUTPUT = (REPLACEMENT_OUTPUT[0], REPLACEMENT_OUTPUT[1] + ' stderr_closed=1', REPLACEMENT_OUTPUT[2])
RETURNING_EXEC_OUTPUT = contract.RETURNING_EXEC_OUTPUT
RETURNING_MARKERS = contract.RETURNING_MARKERS
NATIVE_TRUE = ('actual_server_loop', 'original_child_checkin', 'actual_process_thread',
               'guest_root_credentials', 'selected_owner_retained', 'client_reaped', 'registries_retired')
CASE_TRUE = ('initial_descriptor_contract', 'independent_startup_observed', 'same_uid_sibling_refused',
             'selector_stable', 'live_generation_retained', 'retired_generation_collected',
             'remaining_generation_preserved', 'all_children_reaped', 'namespace_retired',
             'root_fixture_removed', 'prefix_fixture_removed', 'payload_unchanged')
MAX_RESULT = 24 * 1024
MAX_REPLACEMENT_RESULT = 32 * 1024
# Five-case formats 10, 14, 15 and 21 retain independently joined replacement receipts. Keep
# the older four-case bound; this selected aggregate still uses the unchanged
# 250 KiB namespace and 256 KiB child-to-parent transport contracts.
MAX_CLOSED_STDERR_RESULT = 48 * 1024


def replacement_output(name):
    require(name in contract.ORDINARY_CASES,
            'unknown ordinary replacement case')
    if name == contract.SUDO_CASE:
        return (contract.PARSER_OUTPUT[0] + ' non_setid=1 policy_bundle=1 pam_service=1 stat_abis=2 hardlinks=1',)
    if name == contract.INVALID_PARSER_CASE:
        return contract.PARSER_OUTPUT[:1]
    if name == contract.PARSER_CASE:
        return contract.PARSER_OUTPUT
    if name == contract.USER_EXEC_CASE:
        return contract.USER_EXEC_OUTPUT
    if name == contract.REFUSAL_CASE:
        return REPLACEMENT_OUTPUT[:1]
    if name == contract.RETURNING_EXEC_CASE:
        return RETURNING_EXEC_OUTPUT
    return CLOSED_STDERR_OUTPUT if name == contract.CLOSED_STDERR_CASE else REPLACEMENT_OUTPUT


class InitialActor(startup.Actor):
    _last_returning_marker = None
    _startup_released = False
    _execution_released = False

    def release(self, command):
        if command != b'H':
            return super().release(command)
        require(self._startup_released and self._native_exec_observer is not None and
                not self.pending, 'execution release requires completed startup and native observer')
        require(os.write(self.process.stdin.fileno(), command) == 1, 'execution release write failed')
        self._startup_released = False
        self._execution_released = True

    def release_startup_for_observation(self):
        require(not self._startup_released and not self._execution_released, 'startup release is one-shot')
        self.release(b'G')
        require(self.receive() == {'phase': 'startup-released',
                                  'host_pid': self.pid, 'child_pid': self.launchd_pid},
                'replacement observer requires completed native startup release')
        self._startup_released = True

    def diagnostics(self, *, collect_stderr=False):
        value = super().diagnostics(collect_stderr=collect_stderr)
        if self._last_returning_marker is not None:
            value['last_returning_marker'] = self._last_returning_marker
        return value

    def _output_line(self, deadline):
        self._wait_for_line(deadline)
        raw, remainder = self.pending.split(b'\n', 1)
        self.pending = bytearray(remainder)
        # Preserve even a rejected line for the bounded Actor.diagnostics excerpt.
        self.last_record = bytes(raw)
        return raw

    def receive_returning_exec_stage(self, *, marker=None, seconds=10):
        # A pipe read may coalesce the live guest marker and native JSON stage.
        deadline = time.monotonic() + seconds
        if marker is not None:
            require(marker in RETURNING_EXEC_OUTPUT[:2], 'unknown returning exec guest checkpoint')
            require(self._output_line(deadline).decode('ascii') == marker,
                    'returning exec guest marker is missing, repeated or out of order')
            # A rejected next record replaces last_record before the caller
            # can save this marker. Keep just its label for failure diagnostics.
            self._last_returning_marker = RETURNING_MARKERS[marker]
        raw = self._output_line(deadline)
        # A live marker in the JSON position identifies a missing stage. Use
        # only protocol labels in the error, even when more output is buffered.
        expected = {RETURNING_EXEC_OUTPUT[0]: 'Bind', None: 'BindSent', RETURNING_EXEC_OUTPUT[1]: 'Cancel'}
        for line, name in RETURNING_MARKERS.items():
            require(raw != line.encode('ascii'), f'returning exec received {name} before {expected[marker]} record')
        require(not self.pending, 'startup actor emitted a record before its release gate')
        return self._decode_record(raw)

    def release_returning_exec(self, command):
        require(command in (b'B', b'R') and not self.pending,
                'returning exec release is unknown or has unconsumed output')
        require(os.write(self.process.stdin.fileno(), command) == 1,
                'returning exec release write failed')

    def receive_replacement(self, *, seconds=45, name=contract.REPLACEMENT_CASE, prefix_markers=()):
        expected = replacement_output(name)
        require(not prefix_markers or (name == contract.RETURNING_EXEC_CASE and
                list(prefix_markers) == list(RETURNING_EXEC_OUTPUT[:2])),
                'only the observed returning-exec prefix may precede replacement output')
        deadline, markers = time.monotonic() + seconds, list(prefix_markers)
        while True:
            raw = self._output_line(deadline)
            if len(markers) < len(expected):
                marker = expected[len(markers)]
                require(raw.decode('ascii') == marker,
                        'ordinary replacement guest marker is missing, repeated or out of order')
                markers.append(marker)
                if name == contract.RETURNING_EXEC_CASE:
                    self._last_returning_marker = RETURNING_MARKERS[marker]
                continue
            value = self._decode_record(raw, 'unexpected final ordinary replacement output')
            return value, markers

    def receive_execution(self, *, seconds=45, startup_streams=False, regular_file_read=False,
                          directory_descriptions=False, directory_enumeration=False, path_queries=False,
                          selected_fork=False, selected_child_exec=False, disk_generation=None,
                          pam_stat_fixture=False):
        """Consume the signed guest's identity and memory result, then its observer.

        The existing instance and readiness phases still use Actor.receive and
        its strict one-record-before-release rule. Only post-G output may have
        multiple lines in one pipe read. Refused images emit neither guest line.
        """
        require(type(startup_streams) is bool and type(regular_file_read) is bool and
                type(directory_descriptions) is bool and type(directory_enumeration) is bool and type(path_queries) is bool and
                (not regular_file_read or startup_streams) and (not directory_descriptions or regular_file_read) and
                (not directory_enumeration or directory_descriptions) and
                (not path_queries or directory_enumeration), 'invalid startup stream/file/directory/path output selection')
        require(disk_generation is None or (disk_generation in ('a', 'b') and
                path_queries and not selected_fork and not selected_child_exec),
                'selected disk parser requires the separate composed path-query profile')
        require(type(pam_stat_fixture) is bool and
                (not pam_stat_fixture or directory_enumeration and not path_queries),
                'invalid PAM stat inventory output selection')
        disk_lines = []
        deadline, policy, memory, metadata = time.monotonic() + seconds, None, None, None
        streams = files = directories = enumeration = queries = selected = None
        child_ready = child_post = pam_stat_output = None
        while True:
            raw = self._output_line(deadline)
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
                require(policy == POLICY and memory == MEMORY and metadata is None and raw.decode('ascii') == expected_stat(disk_generation),
                        'unexpected, premature or repeated guest stat output')
                metadata = raw.decode('ascii')
                continue
            if raw.startswith(b'MACH_STARTUP_STREAMS '):
                require(startup_streams and metadata == expected_stat(disk_generation) and streams is None and raw.decode('ascii') == STREAMS,
                        'unexpected, premature or repeated startup stream output')
                streams = raw.decode('ascii')
                continue
            if raw.startswith(b'MACH_REGULAR_FILE_READ '):
                require(regular_file_read and streams == STREAMS and files is None and raw.decode('ascii') == FILES,
                        'unexpected, premature or repeated regular-file output')
                files = raw.decode('ascii')
                continue
            if raw.startswith(b'MACH_DIRECTORY_DESCRIPTIONS '):
                require(directory_descriptions and files == FILES and directories is None and
                        raw.decode('ascii') == DIRECTORIES,
                        'unexpected, premature or repeated directory output')
                directories = raw.decode('ascii')
                continue
            if raw.startswith(b'MACH_DIRECTORY_ENUMERATION '):
                require(directory_enumeration and directories == DIRECTORIES and enumeration is None and
                        raw.decode('ascii') == ENUMERATION,
                        'unexpected, premature or repeated enumeration output')
                enumeration = raw.decode('ascii')
                continue
            if raw.startswith(b'MACH_PATH_QUERIES '):
                require(path_queries and enumeration == ENUMERATION and queries is None and
                        raw.decode('ascii') == PATH_QUERIES,
                        'unexpected, premature or repeated path-query output')
                queries = raw.decode('ascii')
                continue
            if raw.startswith(b'MACH_PAM_STAT_INVENTORY '):
                require(pam_stat_fixture and enumeration == ENUMERATION and pam_stat_output is None and
                        raw == PAM_STAT_INVENTORY.encode('ascii'),
                        'unexpected, premature or repeated PAM stat inventory output')
                pam_stat_output = raw.decode('ascii')
                continue
            if raw.startswith(b'MACH_DISK_PARSER_CASE\t'):
                require(disk_generation is not None and queries == PATH_QUERIES and
                        len(disk_lines) < 3, 'unexpected or premature selected disk parser receipt')
                disk_lines.append(bytes(raw))
                continue
            if raw.startswith(b'MACH_SELECTED_FORK_DONE '):
                require(selected_fork and queries == PATH_QUERIES and selected is None and
                        raw == b'MACH_SELECTED_FORK_DONE child=1 cwd=1 offset=1 metadata=1',
                        'unexpected, premature or repeated selected fork receipt')
                selected = raw.decode('ascii')
                continue
            if raw.startswith(b'MACH_SELECTED_CHILD_EXEC_READY '):
                require(selected_child_exec and queries == PATH_QUERIES and child_ready is None and
                        raw == b'MACH_SELECTED_CHILD_EXEC_READY cwd=1 offset=1 metadata=1',
                        'unexpected selected child exec readiness')
                child_ready = raw.decode('ascii')
                continue
            if raw.startswith(b'MACH_SELECTED_CHILD_EXEC_POST '):
                require(selected_child_exec and child_ready is not None and child_post is None and
                        raw == b'MACH_SELECTED_CHILD_EXEC_POST same_pid=1 argv=1 environment=1 ids=1 groups=0 tainted=1 streams=1',
                        'unexpected selected child post-image result')
                child_post = raw.decode('ascii')
                continue
            if raw.startswith(b'MACH_SELECTED_CHILD_EXEC_DONE '):
                require(selected_child_exec and child_post is not None and selected is None and
                        raw == b'MACH_SELECTED_CHILD_EXEC_DONE child=1 cwd=1 offset=1 metadata=1',
                        'unexpected selected child exec completion')
                selected = raw.decode('ascii')
                continue
            value = self._decode_record(raw, 'unexpected final initial-image output')
            require(not selected_fork or selected is not None,
                    'selected fork receipt missing before final initial-image record')
            if pam_stat_fixture:
                require(pam_stat_output == PAM_STAT_INVENTORY,
                        'PAM stat inventory missing before final initial-image record')
                return value, policy, memory, metadata, streams, files, directories, enumeration, pam_stat_output
            if disk_generation is not None:
                disk_corpus().validate_transcript(disk_generation, disk_lines)
                return (value, policy, memory, metadata, streams, files, directories, enumeration,
                        queries, [line.decode('ascii') for line in disk_lines])
            if path_queries:
                if selected_fork:
                    return (value, policy, memory, metadata, streams, files, directories, enumeration, queries,
                            selected, child_ready, child_post) if selected_child_exec else (
                            value, policy, memory, metadata, streams, files, directories, enumeration, queries, selected)
                return value, policy, memory, metadata, streams, files, directories, enumeration, queries
            if directory_enumeration:
                return value, policy, memory, metadata, streams, files, directories, enumeration
            if directory_descriptions:
                return value, policy, memory, metadata, streams, files, directories
            if regular_file_read:
                return value, policy, memory, metadata, streams, files
            return (value, policy, memory, metadata, streams) if startup_streams else (value, policy, memory, metadata)


def validate_native(value, name, policy, memory, metadata, *, startup_streams=False, stream_output=None,
                    regular_file_read=False, file_output=None, directory_descriptions=False, directory_output=None,
                    directory_enumeration=False, enumeration_output=None, path_queries=False, path_query_output=None,
                    selected_fork=False, selected_child_exec=False, disk_generation=None, disk_output=None,
                    pam_stat_fixture=False, pam_stat_output=None):
    require(type(startup_streams) is bool and type(regular_file_read) is bool and
            type(directory_descriptions) is bool and type(directory_enumeration) is bool and type(path_queries) is bool and
            (not regular_file_read or startup_streams) and (not directory_descriptions or regular_file_read) and
            (not directory_enumeration or directory_descriptions) and
            (not path_queries or directory_enumeration), 'invalid initial startup-stream/file/directory/path selection')
    require(type(pam_stat_fixture) is bool and
            (not pam_stat_fixture or directory_enumeration and not path_queries) and
            pam_stat_output == (PAM_STAT_INVENTORY if pam_stat_fixture and name == 'signed' else None),
            'initial PAM stat inventory is absent, invalid, or emitted by a refused image')
    require(isinstance(value, dict) and set(value) == {'passed', 'case', 'checks', 'child_status',
        'signing_status', 'signing_policy', 'signing_initial_generation', 'signing_generation', *NATIVE_TRUE,
        'public_guest_file_syscalls_qualified', 'managed_exec_qualified'} |
        ({'startup_streams'} if startup_streams else set()) |
        ({'initial_image_memory'} if regular_file_read else set()) and value['passed'] is True and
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
        metadata == (expected_stat(disk_generation) if name == 'signed' else None) and
        value['public_guest_file_syscalls_qualified'] is False and value['managed_exec_qualified'] is False,
        'initial image signature, termination, credentials, guest memory result or qualification differ')
    if startup_streams:
        validate_native_streams(value.get('startup_streams'), name, stream_output,
                                regular_file_read=regular_file_read, directory_descriptions=directory_descriptions,
                                directory_enumeration=directory_enumeration, path_queries=path_queries,
                                selected_fork=selected_fork, selected_child_exec=selected_child_exec,
                                disk_generation=disk_generation, disk_output=disk_output,
                                pam_stat_fixture=pam_stat_fixture)
    else:
        require(disk_generation is None and disk_output is None, 'unrequested selected disk parser output')
        require(stream_output is None, 'unrequested initial startup stream output')
    if regular_file_read:
        validate_native_initial_memory(value.get('initial_image_memory'))
        require(file_output == (FILES if name == 'signed' else None),
                'initial regular-file execution is absent or a refused image emitted a guest result')
    else:
        require(file_output is None, 'unrequested initial regular-file output')
    if directory_descriptions:
        require(directory_output == (DIRECTORIES if name == 'signed' else None),
                'initial directory execution is absent or a refused image emitted a guest result')
    else:
        require(directory_output is None, 'unrequested initial directory output')
    if directory_enumeration:
        require(enumeration_output == (ENUMERATION if name == 'signed' else None),
                'initial enumeration is absent or a refused image emitted a guest result')
    else:
        require(enumeration_output is None, 'unrequested initial enumeration output')
    if path_queries:
        require(path_query_output == (PATH_QUERIES if name == 'signed' else None),
                'initial path-query execution is absent or a refused image emitted a guest result')
    else:
        require(path_query_output is None, 'unrequested initial path-query output')
    return value


def validate_native_streams(value, name, stream_output, *, regular_file_read=False, directory_descriptions=False,
                            directory_enumeration=False, path_queries=False, selected_fork=False,
                            selected_child_exec=False, disk_generation=None, disk_output=None,
                            pam_stat_fixture=False):
    flags = ('stdin_payload_sent', 'stdin_peer_closed', 'stdout_eof', 'stderr_eof')
    require(isinstance(value, dict) and set(value) == set(flags) |
            {'stdout_bytes', 'stderr_bytes', 'stdout_sha256', 'stderr_sha256', 'guest_contract_completed'} and
            all(value[key] is True for key in flags) and
            value['guest_contract_completed'] is (name == 'signed' or
                (name in contract.ORDINARY_CASES and name not in (contract.REFUSAL_CASE, contract.SUDO_CASE, contract.INVALID_PARSER_CASE))),
            'startup stream handoff, guest execution or endpoint retirement is incomplete')
    stdout = ((POLICY + '\n' + MEMORY + '\n' + expected_stat(disk_generation) + '\n' + STREAMS + '\n' +
               (FILES + '\n' if regular_file_read else '') +
               (DIRECTORIES + '\n' if directory_descriptions else '') +
               (ENUMERATION + '\n' if directory_enumeration else '') +
               (PAM_STAT_INVENTORY + '\n' if pam_stat_fixture else '') +
               (PATH_QUERIES + '\n' if path_queries else '') +
               ('MACH_SELECTED_CHILD_EXEC_READY cwd=1 offset=1 metadata=1\n'
                'MACH_SELECTED_CHILD_EXEC_POST same_pid=1 argv=1 environment=1 ids=1 groups=0 tainted=1 streams=1\n'
                'MACH_SELECTED_CHILD_EXEC_DONE child=1 cwd=1 offset=1 metadata=1\n' if selected_child_exec else
                'MACH_SELECTED_FORK_DONE child=1 cwd=1 offset=1 metadata=1\n' if selected_fork else '')).encode('ascii')
              if name == 'signed' else b'')
    if name in contract.ORDINARY_CASES:
        stdout = ('\n'.join(replacement_output(name)) + '\n').encode('ascii')
    if disk_generation is not None:
        require(disk_generation in ('a', 'b') and path_queries and not selected_fork and
                not selected_child_exec and name in contract.CASES,
                'selected disk parser needs the separate initial path-query profile')
        if name == 'signed':
            require(isinstance(disk_output, list) and all(isinstance(line, str) for line in disk_output),
                    'selected disk parser receipt missing')
            raw = [line.encode('ascii') for line in disk_output]
            disk_corpus().validate_transcript(disk_generation, raw)
            stdout += b'\n'.join(raw) + b'\n'
        else:
            require(disk_output is None, 'refused image emitted a disk parser receipt')
    else:
        require(disk_output is None, 'unrequested selected disk parser receipt')
    for channel in ('stdout', 'stderr'):
        contract.validate_reference({'bytes': value[channel + '_bytes'], 'sha256': value[channel + '_sha256']},
                                    startup.MAX_OUTPUT)
    expected_stdout = reference(stdout)
    observed_stdout = {'bytes': value['stdout_bytes'], 'sha256': value['stdout_sha256']}
    require(expected_stdout == observed_stdout and
            stream_output == (STREAMS if name == 'signed' else None),
            f'startup stdout is not the complete observed guest contract: case={name} '
            f'expected={expected_stdout} observed={observed_stdout} '
            f'stream_marker={stream_output == (STREAMS if name == "signed" else None)}')
    if name == 'signed' or name in contract.ORDINARY_CASES:
        expected_error = REFUSAL_STDERR if name == contract.REFUSAL_CASE else STREAM_STDERR
        if name == contract.SUDO_CASE:
            expected_error += contract.SUDO_DIAGNOSTIC
        elif name == contract.INVALID_PARSER_CASE:
            expected_error += contract.PARSER_DIAGNOSTIC
        require(reference(expected_error) ==
                {'bytes': value['stderr_bytes'], 'sha256': value['stderr_sha256']},
                'startup stderr did not carry the distinct guest bytes')
    else:
        require(value['stderr_bytes'] > 0, 'refused startup image omitted signing diagnostics')
    return value


def validate_terminal_stderr(stderr, recorded):
    require(reference(stderr.encode()) == {'bytes': recorded['stderr_bytes'],
                                          'sha256': recorded['stderr_sha256']},
            'independent stderr differs from the retired startup channel')


def validate_native_initial_memory(value):
    fields = ('format', 'native_process', 'process_identity', 'image_sequence',
              'memory_descriptor', 'memory_device', 'memory_inode')
    require(isinstance(value, dict) and set(value) == set(fields) | {'published_owner_observed', 'owner_retired'} and
            all(type(value[key]) is int for key in fields) and value['format'] == 1 and
            value['native_process'] > 1 and 0 < value['process_identity'] < 2**64 and value['image_sequence'] == 0 and
            value['memory_descriptor'] > 2 and 0 <= value['memory_device'] < 2**64 and
            0 < value['memory_inode'] < 2**64 and value['published_owner_observed'] is True and
            value['owner_retired'] is True, 'actual initial image memory owner was not observed and retired')
    return value


def validate_ordinary_context_lifecycle(value, replacement, *, predecessor_native_destruction=False):
    require(type(predecessor_native_destruction) is bool, 'invalid native destruction selection')
    identities = {'native_process', 'process_identity', 'attempt', 'image_sequence'}
    observed = {'predecessor_current_observed', 'predecessor_refs_retained', 'replacement_current_observed',
                'distinct_task_thread', 'predecessor_refs_released', 'replacement_survived_release',
                'tracer_disposition_preserved', 'replacement_refs_released'}
    unqualified = {'all_old_work_retired',
                   'mach_observer_retirement_qualified', 'observer_reset_qualified', 'guest_tracer_present'}
    counts = {'own_task_refs_released', 'own_thread_refs_released'}
    require(isinstance(value, dict) and set(value) == identities | observed | unqualified | counts |
            {'format', 'scope', 'predecessor_final_destruction_observed'} |
            ({'native_destruction'} if predecessor_native_destruction else set()) and
            type(value['format']) is int and value['format'] == (2 if predecessor_native_destruction else 1) and
            value['scope'] == ('owned-current-context-and-native-predecessor-free' if predecessor_native_destruction else
                               'owned-current-context-and-retained-reference-release') and
            all(type(value[key]) is int and value[key] == replacement[key] for key in identities) and
            all(value[key] is True for key in observed) and all(value[key] is False for key in unqualified) and
            value['predecessor_final_destruction_observed'] is predecessor_native_destruction and
            all(type(value[key]) is int and value[key] == 2 for key in counts),
            'owned current context or retained-reference release is incomplete, unjoined or widened')
    if predecessor_native_destruction:
        native = value['native_destruction']
        controls = {'forwarding_control', 'retained_negative_control', 'task_freed', 'thread_freed'}
        require(isinstance(native, dict) and set(native) == controls | {'format', 'scope', 'mechanism', 'phase'} and
                type(native['format']) is int and native['format'] == 1 and
                native['scope'] == 'exact-predecessor-native-allocations' and
                native['mechanism'] == 'forwarded-free-return' and
                all(native[key] is True for key in controls) and
                native['phase'] in ('before-guest-resume', 'after-guest-exit'),
                'exact predecessor native deallocation or its active controls are incomplete')
        # The combined phase is when both exact observations were complete.
        # A later observation makes no claim about destruction during live
        # successor execution. The enclosing case also requires normal child
        # exit and independent supervisor/namespace cleanup.
        if native['phase'] == 'after-guest-exit':
            require(replacement.get('post_guest_done') is True and replacement.get('replacement_owner_retired') is True,
                    'post-exit native destruction lacks guest completion and owner retirement')
    return value


def validate_ordinary_inverse_lifetime(value, replacement):
    identities = {'native_process', 'process_identity', 'attempt', 'image_sequence'}
    observed = {'forwarding_control', 'predecessor_current_observed', 'predecessor_refs_retained',
                'replacement_current_observed', 'distinct_task_thread', 'replacement_refs_released',
                'fixture_context_owners_released', 'current_task_freed', 'current_thread_freed',
                'registries_retired_before_predecessor_release', 'predecessor_retained_negative',
                'process_alive_while_predecessor_retained', 'thread_alive_while_predecessor_retained',
                'predecessor_refs_released', 'predecessor_task_freed', 'predecessor_thread_freed',
                'cpp_process_expired', 'cpp_thread_expired'}
    unqualified = {'all_old_work_retired', 'mach_observer_retirement_qualified', 'observer_reset_qualified'}
    counts = {'own_task_refs_released', 'own_thread_refs_released'}
    require(isinstance(value, dict) and set(value) == identities | observed | unqualified | counts |
            {'format', 'scope', 'current_free_phase', 'predecessor_free_phase'} and
            type(value['format']) is int and value['format'] == 1 and
            value['scope'] == 'current-native-free-before-retained-predecessor-release' and
            all(type(value[key]) is int and value[key] == replacement[key] for key in identities) and
            all(value[key] is True for key in observed) and all(value[key] is False for key in unqualified) and
            all(type(value[key]) is int and value[key] == 2 for key in counts) and
            value['current_free_phase'] == 'after-guest-exit' and
            value['predecessor_free_phase'] == 'after-current-free',
            'inverse native lifetime order, retained controls or C++ owner observations are incomplete or widened')
    # Each phase denotes the first combined observation of that exact native
    # pair. No Task-versus-Thread order is asserted. The old pair must still be
    # retained, with both C++ contexts alive, after the current pair is freed;
    # subsequent weak expiration is distinct from either native free event.
    require(replacement.get('post_guest_done') is True and replacement.get('replacement_owner_retired') is True,
            'inverse native lifetime lacks normal guest completion and replacement retirement')
    return value


def validate_native_submission(value, native, *, refused):
    """Exact fixture observations of real forwarding; never an authority input."""
    integers = {'format', 'failure', 'mode', 'process_identity', 'thread_identity', 'native_pid',
        'exec_checkin_count', 'request_process_identity', 'request_attempt', 'request_architecture',
        'request_pid', 'request_tid', 'credential_pid', 'credential_uid', 'credential_gid',
        'replacement_capture_count', 'image_sequence', 'exec_sequence', 'admission_observed',
        'sent_exec_checkin_replies', 'reply_code', 'startup_bind_count', 'startup_admit_count',
        'startup_confirm_count', 'exec_complete_count'}
    observed = {'armed', 'exec_checkin_factory_bound', 'active_call_matches_request', 'current_selection_observed',
        'capture_unpublished', 'supplied_domain_matches_selected', 'domain_idle_before', 'reply_destination_matched',
        'weak_process_expired', 'weak_thread_expired', 'weak_attempt_expired', 'weak_domain_expired'}
    conditional = {'seal_attempted', 'seal_succeeded', 'current_after_refusal', 'unpublished_after_refusal'}
    require(type(refused) is bool and isinstance(value, dict) and
            set(value) == integers | observed | conditional | {'scope', 'failed', 'completed'} and
            all(type(value[key]) is int for key in integers) and value['format'] == 1 and
            value['scope'] == 'ordinary-replacement-submission' and value['failed'] is False and
            value['failure'] == 0 and all(value[key] is True for key in observed) and
            all(value[key] is refused for key in conditional) and value['completed'] is (not refused),
            'native submission observation is absent, incomplete or mixes refusal and completion')
    initial = native['initial_image_memory']
    require(value['mode'] == int(refused) and value['admission_observed'] == (2 if refused else 1) and
            value['process_identity'] == value['request_process_identity'] == initial['process_identity'] and
            0 < value['thread_identity'] < 2**64 and
            value['native_pid'] == value['credential_pid'] == initial['native_process'] and
            value['credential_uid'] == value['credential_gid'] == 1001 and
            value['request_pid'] == value['request_tid'] == 1 and value['request_architecture'] == 2 and
            value['request_attempt'] == value['image_sequence'] == value['exec_sequence'] == 1 and
            value['exec_checkin_count'] == value['replacement_capture_count'] == value['sent_exec_checkin_replies'] == 1 and
            value['reply_code'] == (-errno.EIO if refused else 0) and value['startup_bind_count'] == 1 and
            value['startup_admit_count'] == value['startup_confirm_count'] == value['exec_complete_count'] == (0 if refused else 1),
            'native submission, authenticated request, sent reply, exact attempt or completion phases differ')
    return value


def validate_native_refusal(value, markers):
    require(isinstance(value, dict) and set(value) == {'passed', 'case', 'checks', 'child_status',
        'signing_status', 'signing_policy', 'signing_initial_generation', 'signing_generation', *NATIVE_TRUE,
        'public_guest_file_syscalls_qualified', 'managed_exec_qualified', 'startup_streams',
        'initial_image_memory', 'submission_observation'} and value['passed'] is True and
        value['case'] == contract.REFUSAL_CASE and type(value['checks']) is int and value['checks'] > 0 and
        all(value[key] is True for key in NATIVE_TRUE) and markers == list(REPLACEMENT_OUTPUT[:1]) and
        all(type(value[key]) is int for key in ('child_status', 'signing_status', 'signing_policy',
            'signing_initial_generation', 'signing_generation')) and value['child_status'] == 1 << 8 and
        value['signing_status'] == 3 and value['signing_policy'] == 2 and
        0 < value['signing_initial_generation'] == value['signing_generation'] < 2**64 and
        value['public_guest_file_syscalls_qualified'] is False and value['managed_exec_qualified'] is False,
        'refused replacement did not terminate before new image publication and guest entry')
    validate_native_initial_memory(value['initial_image_memory'])
    validate_native_streams(value['startup_streams'], contract.REFUSAL_CASE, None)
    validate_native_submission(value['submission_observation'], value, refused=True)
    return value


def validate_native_replacement(value, markers, *, name=contract.REPLACEMENT_CASE, ordinary_context_lifecycle=False,
                                predecessor_native_destruction=False, ordinary_inverse_lifetime=False,
                                ordinary_replacement_refusal=False, ordinary_returning_exec=False, ordinary_user_exec=False,
                                visudo_parser=False, sudo_version=False):
    require(type(ordinary_context_lifecycle) is bool, 'invalid owned context lifecycle selection')
    require(type(predecessor_native_destruction) is bool and
            (not predecessor_native_destruction or ordinary_context_lifecycle), 'invalid native destruction selection')
    user = name in (contract.USER_EXEC_CASE, *contract.PARSER_CASES, contract.SUDO_CASE)
    require(type(sudo_version) is bool and sudo_version is (name == contract.SUDO_CASE),
            'sudo version requires its own bound request')
    require(type(visudo_parser) is bool and visudo_parser is (name in contract.PARSER_CASES),
            'parser requires its own bound request')
    require(type(ordinary_user_exec) is bool and ordinary_user_exec is user and
            (not user or not any((ordinary_context_lifecycle, predecessor_native_destruction,
                                  ordinary_inverse_lifetime, ordinary_replacement_refusal, ordinary_returning_exec))),
            'ordinary user exec requires its separately selected case')
    require(type(ordinary_inverse_lifetime) is bool and
            ordinary_inverse_lifetime is (name == contract.INVERSE_LIFETIME_CASE) and
            (not ordinary_inverse_lifetime or (not ordinary_context_lifecycle and not predecessor_native_destruction)),
            'inverse native lifetime requires its separately selected case')
    require(type(ordinary_replacement_refusal) is bool and name != contract.REFUSAL_CASE and
            (not ordinary_replacement_refusal or (name == contract.REPLACEMENT_CASE and
                not ordinary_context_lifecycle and not predecessor_native_destruction and not ordinary_inverse_lifetime)),
            'submission observation requires its matched normal replacement case')
    returning = name == contract.RETURNING_EXEC_CASE
    require(type(ordinary_returning_exec) is bool and
            (not returning or ordinary_returning_exec) and
            (not ordinary_returning_exec or (name in (contract.REPLACEMENT_CASE, contract.RETURNING_EXEC_CASE) and
                not ordinary_context_lifecycle and not predecessor_native_destruction and
                not ordinary_inverse_lifetime and not ordinary_replacement_refusal)),
            'returning exec requires its separate ordinary profile')
    expected = replacement_output(name)
    native_true = (set(NATIVE_TRUE) - {'guest_root_credentials'} | {'guest_user_credentials'}) if user else NATIVE_TRUE
    require(isinstance(value, dict) and set(value) == {'passed', 'case', 'checks', 'child_status',
        'signing_status', 'signing_policy', 'signing_initial_generation', 'signing_generation', *native_true,
        'public_guest_file_syscalls_qualified', 'managed_exec_qualified', 'startup_streams',
        'initial_image_memory', 'ordinary_replacement'} |
        ({'submission_observation'} if ordinary_replacement_refusal else set()) |
        ({'returning_exec_observation'} if returning else set()) and value['passed'] is True and
        value['case'] == name and type(value['checks']) is int and value['checks'] > 0 and
        all(value[key] is True for key in native_true) and markers == list(expected) and
        type(value['child_status']) is int and value['child_status'] == (1 << 8 if sudo_version or name == contract.INVALID_PARSER_CASE else 0) and
        value['public_guest_file_syscalls_qualified'] is False and value['managed_exec_qualified'] is False,
        'ordinary selected replacement execution is incomplete or widened')
    validate_native_initial_memory(value['initial_image_memory'])
    validate_native_streams(value['startup_streams'], name, None)
    if ordinary_replacement_refusal:
        validate_native_submission(value['submission_observation'], value, refused=False)
    record = value['ordinary_replacement']
    integers = {'format', 'native_process', 'process_identity', 'attempt', 'image_sequence', 'last_exec_attempt',
                'signing_initial_generation', 'signing_generation', 'signing_status', 'signing_policy'}
    flags = {'accepted_image_observed', 'completed_idle', 'fresh_owner_observed', 'initial_owner_retired',
             'replacement_owner_retired', 'pre_guest_marker'}
    flags.update(('non_setid_observed', 'version_refusal_verified') if sudo_version else
                 ('parser_input_released', 'parser_stdout_verified') if visudo_parser else
                 ('post_guest_marker', 'post_guest_done'))
    unqualified = {'restricted_startup_qualified', 'selected_fork_qualified', 'sudo_qualified'}
    require(isinstance(record, dict) and set(record) == integers | flags | unqualified |
            {'scope', 'replacement_image_memory', 'initial_credentials', 'replacement_credentials'} |
            ({'ordinary_context_lifecycle'} if ordinary_context_lifecycle else set()) |
            ({'ordinary_inverse_lifetime'} if ordinary_inverse_lifetime else set()) and
            all(type(record[key]) is int for key in integers) and
            record['format'] == 1 and record['scope'] == 'ordinary-selected-replacement' and
            record['attempt'] == record['image_sequence'] == record['last_exec_attempt'] == (2 if returning else 1) and
            all(record[key] is True for key in flags) and all(record[key] is False for key in unqualified),
            'ordinary replacement attempt, lifetime or qualification differs')
    initial = value['initial_image_memory']
    require(record['native_process'] == initial['native_process'] and
            record['process_identity'] == initial['process_identity'], 'replacement changed Process identity')
    if ordinary_context_lifecycle:
        validate_ordinary_context_lifecycle(record['ordinary_context_lifecycle'], record,
                                           predecessor_native_destruction=predecessor_native_destruction)
    if ordinary_inverse_lifetime:
        validate_ordinary_inverse_lifetime(record['ordinary_inverse_lifetime'], record)
    for key in ('signing_initial_generation', 'signing_generation', 'signing_status', 'signing_policy'):
        require(type(value[key]) is int and value[key] == record[key], 'replacement signing observations differ')
    require(0 < record['signing_initial_generation'] < record['signing_generation'] < 2**64 and
            record['signing_status'] == 3 and record['signing_policy'] == 2,
            'replacement lacks current accepted enforced signing')
    credential_ids = {'real_uid', 'effective_uid', 'saved_uid', 'real_gid', 'effective_gid', 'saved_gid'}
    expected_ids = {name: (503 if name.endswith('_uid') else 504) if user else 0 for name in credential_ids}
    for key in ('initial_credentials', 'replacement_credentials'):
        credentials = record[key]
        require(isinstance(credentials, dict) and set(credentials) == credential_ids | {'tainted', 'supplementary_groups'} and
                all(type(credentials[name]) is int and credentials[name] == expected_ids[name] for name in credential_ids) and
                credentials['tainted'] is user and credentials['supplementary_groups'] == [],
                'ordinary replacement changed the observed initial credentials or taint')
    memory = record['replacement_image_memory']
    fields = {'format', 'native_process', 'process_identity', 'image_sequence',
              'memory_descriptor', 'memory_device', 'memory_inode'}
    require(isinstance(memory, dict) and set(memory) == fields and all(type(memory[key]) is int for key in fields) and
            memory['format'] == 2 and memory['native_process'] == record['native_process'] and
            memory['process_identity'] == record['process_identity'] and memory['image_sequence'] == record['image_sequence'] and
            memory['memory_descriptor'] > 2 and 0 <= memory['memory_device'] < 2**64 and
            0 < memory['memory_inode'] < 2**64, 'replacement retained memory observation differs')
    if returning:
        validate_returning_exec_observation(value['returning_exec_observation'], value)
    return value


def validate_returning_exec_observation(value, native, controls=None):
    integers = {'format', 'failure', 'native_pid', 'process_identity', 'thread_identity', 'request_pid',
        'request_tid', 'request_architecture', 'credential_pid', 'credential_uid', 'credential_gid',
        'bind_gate_count', 'bind_sent_stage_count', 'cancelled_stage_count'}
    require(isinstance(value, dict) and set(value) == integers | {'scope', 'armed', 'failed', 'retry_released',
            'attempt_a', 'attempt_b', 'checkpoint', 'replacement_submission'} and
            all(type(value[key]) is int for key in integers) and value['format'] == 1 and
            value['scope'] == 'ordinary-returning-exec' and value['armed'] is True and
            value['failed'] is False and value['failure'] == 0 and value['retry_released'] is True,
            'returning exec observation is missing or failed')
    initial, replacement = native['initial_image_memory'], native['ordinary_replacement']
    require(value['native_pid'] == value['credential_pid'] == initial['native_process'] and
            value['process_identity'] == initial['process_identity'] and 0 < value['thread_identity'] < 2**64 and
            value['request_pid'] == value['request_tid'] == 1 and value['request_architecture'] == 2 and
            value['credential_uid'] == value['credential_gid'] == 1001 and
            value['bind_gate_count'] == value['bind_sent_stage_count'] == value['cancelled_stage_count'] == 1,
            'returning exec observation differs from its exact Process, Thread or control gates')
    attempt_integers = {'attempt', 'image_sequence_at_bind', 'exec_sequence_at_bind',
                        'source_device', 'source_inode', 'source_size'}
    attempt_flags = {'pending_selected_observed', 'credential_plan_observed', 'startup_bound_observed',
                     'weak_attempt_expired', 'weak_domain_expired'}
    for number, key, used in ((1, 'attempt_a', {'checkout', 'bind', 'cancel'}),
                              (2, 'attempt_b', {'checkout', 'bind', 'checkin', 'admit', 'confirm', 'complete'})):
        attempt = value[key]
        require(isinstance(attempt, dict) and set(attempt) == attempt_integers | attempt_flags | {'rpc', 'source_sha256'} and
                all(type(attempt[field]) is int for field in attempt_integers) and
                attempt['attempt'] == attempt['exec_sequence_at_bind'] == number and
                attempt['image_sequence_at_bind'] == 0 and all(attempt[field] is True for field in attempt_flags) and
                0 <= attempt['source_device'] < 2**64 and 0 < attempt['source_inode'] < 2**64 and
                0 < attempt['source_size'] <= contract.MAX_FILE,
                'returning exec attempt lacks its live selected plan, source or retirement')
        contract.validate_reference({'bytes': attempt['source_size'], 'sha256': attempt['source_sha256']})
        rpc = attempt['rpc']
        require(isinstance(rpc, dict) and set(rpc) == {'checkout', 'bind', 'cancel', 'checkin', 'admit', 'confirm', 'complete'},
                'returning exec RPC phases are missing or widened')
        for phase, row in rpc.items():
            expected = phase in used
            require(isinstance(row, dict) and set(row) == {'requests', 'sent_replies', 'reply_code',
                    'authenticated', 'destination_matched'} and
                    all(type(row[field]) is int for field in ('requests', 'sent_replies', 'reply_code')) and
                    row['requests'] == row['sent_replies'] == int(expected) and row['reply_code'] == 0 and
                    row['authenticated'] is expected and row['destination_matched'] is expected,
                    'returning exec lacks an exact authenticated request and successfully sent reply')
    # Each preparation captures a separate sealed carrier. Its native inode is
    # observational; the authority-retained payload binds both attempts.
    require(all(value['attempt_a'][key] == value['attempt_b'][key] for key in
                ('source_size', 'source_sha256')) and
            value['attempt_b']['attempt'] == replacement['attempt'] == replacement['image_sequence'],
            'retry changed the selected payload or reused the cancelled attempt')
    checkpoint = value['checkpoint']
    flags = {'idle_predecessor', 'same_process_thread', 'memory_owner_same', 'memory_identity_same',
        'committed_credentials_same', 'groups_same', 'signing_same', 'accepted_signing_same',
        'process_thread_alive', 'weak_attempt_expired', 'weak_domain_expired'}
    require(isinstance(checkpoint, dict) and set(checkpoint) == flags | {'image_sequence', 'last_exec_attempt'} and
            all(checkpoint[key] is True for key in flags) and type(checkpoint['image_sequence']) is int and
            checkpoint['image_sequence'] == 0 and type(checkpoint['last_exec_attempt']) is int and
            checkpoint['last_exec_attempt'] == 1,
            'cancelled exec did not leave the original idle image and committed state usable')
    submission = value['replacement_submission']
    integers = {'attempt', 'image_sequence', 'exec_sequence', 'capture_count', 'admission_observed'}
    flags = {'active_call_matches_request', 'current_selection_observed', 'capture_unpublished',
             'supplied_domain_matches_selected', 'domain_idle_before', 'completed', 'pre_completion_credentials_same'}
    require(isinstance(submission, dict) and set(submission) == integers | flags | {'seal_attempted'} and
            all(type(submission[key]) is int for key in integers) and
            submission['attempt'] == submission['image_sequence'] == submission['exec_sequence'] == 2 and
            submission['capture_count'] == submission['admission_observed'] == 1 and
            all(submission[key] is True for key in flags) and submission['seal_attempted'] is False,
            'fresh retry did not complete exactly one unchanged capture admission')
    if controls is not None:
        require(all(value[key] == controls['cancelled'][key] for key in
                    ('native_pid', 'process_identity', 'thread_identity')) and
                controls['cancelled']['attempt'] == value['attempt_a']['attempt'],
                'final returning exec observation lost the held cancellation checkpoint')
    return value


def validate_replacement_capture(native, transport):
    record = native['ordinary_replacement']
    memory = record['replacement_image_memory']
    capture = transport['last_capture']
    require(transport['capture_count'] == 1 and isinstance(capture, dict) and
            transport['process_identity'] == record['process_identity'] and
            transport['child_pid'] == record['native_process'] and
            capture['process_identity'] == record['process_identity'] and
            capture['child_pid'] == record['native_process'] and capture['image_sequence'] == record['image_sequence'] and
            capture['memory_identity'] == [memory['memory_device'], memory['memory_inode']],
            'ordinary replacement does not join exactly one fresh matching supervisor capture')


def _validate_replacement_standard_slot_phase(value, phase, native, transport, external, name):
    replacement_output(name)
    fields = {'format', 'scope', 'child_pid', 'process_identity', 'image_sequence', 'attempt', 'phase',
        'outer_actor_pid', 'outer_child_pid', 'source_identity', 'source_executable', 'slots',
        'private_proc_readonly', 'original_child_pidfd_bound', 'post_exec_source_matched', 'one_response_sent',
        'quiescence_qualified', 'restricted_startup_qualified'}
    require(isinstance(value, dict) and set(value) == fields and
            type(value['format']) is int and value['format'] == 3 and
            value['scope'] == ('replacement-admit-standard-slots' if phase == 2 else
                               'replacement-confirm-standard-slots') and
            all(type(value[key]) is int and value[key] > 0 for key in
                ('child_pid', 'process_identity', 'image_sequence', 'attempt', 'phase', 'outer_actor_pid', 'outer_child_pid')) and
            value['phase'] == phase and value['quiescence_qualified'] is False and
            value['restricted_startup_qualified'] is False and
            all(value[key] is True for key in ('private_proc_readonly', 'original_child_pidfd_bound',
                'post_exec_source_matched', 'one_response_sent')),
            'replacement standard slot observation is absent or widens its scope')
    require(isinstance(value['source_identity'], list) and len(value['source_identity']) == 2 and
            all(type(item) is int and item >= 0 for item in value['source_identity']) and
            value['source_identity'][1] > 0, 'replacement standard slot source identity differs')
    contract.validate_reference(value['source_executable'], server.MAX_BINARY)
    observed, capture = native['ordinary_replacement'], transport['last_capture']
    require(value['child_pid'] == observed['native_process'] == capture['child_pid'] == external['child_pid'] and
            value['process_identity'] == observed['process_identity'] == capture['process_identity'] and
            value['image_sequence'] == value['attempt'] == observed['image_sequence'] == observed['attempt'] ==
                capture['image_sequence'] and
            value['outer_actor_pid'] == capture['outer_actor_pid'] and value['outer_child_pid'] == capture['outer_child_pid'] and
            value['source_identity'] == transport['source_identity'] and
            value['source_executable'] == transport['source_executable'],
            'replacement standard slots do not join the completed attempt and retained loader source')
    rows = server.validate_standard_slot_rows(value['slots'])
    # Each ordinary case has an exact fixture-owned layout. The independent
    # samples describe the two selected phases. Their metadata does not prove
    # table quiescence or identity of the underlying open descriptions.
    for slot, (row, pipe) in enumerate(zip(rows, external['startup_pipe_inventory']['channels'])):
        if name == contract.CLOSED_STDERR_CASE and slot == 2:
            require(row == dict.fromkeys(server.STANDARD_SLOT_FIELDS, 0),
                    'closed stderr was reopened or has noncanonical metadata')
            continue
        require(row['present'] == 1 and row['descriptor_flags'] == 0 and
                stat.S_ISFIFO(row['mode']) and row['rdev'] == 0 and
                row['device'] == pipe['device'] and row['inode'] == pipe['inode'] and
                not row['status_flags'] & os.O_PATH and
                row['status_flags'] & os.O_ACCMODE == pipe['child_flags'] & os.O_ACCMODE,
                'replacement standard slot differs from its independently retained initial pipe')
    return value


def validate_replacement_standard_slots(value, native, transport, external, *, name=contract.REPLACEMENT_CASE):
    require(isinstance(value, dict) and set(value) == {'admit', 'confirm'},
            'ordinary replacement requires both standard slot phase observations')
    before = _validate_replacement_standard_slot_phase(value['admit'], 2, native, transport, external, name)
    after = _validate_replacement_standard_slot_phase(value['confirm'], 3, native, transport, external, name)
    require(before['slots'] == after['slots'],
            'ordinary preserve plan changed its observed slots or closed-slot mask')
    # Both observations join the same native completed attempt above. Process
    # completion is gated on Confirm; these rows remain observational evidence.
    return value


def validate_refused_exec_observation(value, native, initial, transport, slots):
    """Join a real later exec and terminal wait without inventing a capture or detach."""
    fields = {'format', 'scope', 'actor_pid', 'child_pid', 'outer_actor_pid', 'outer_child_pid',
        'tracer_pid', 'tracer_tid', 'source_identity', 'source_executable', 'events', 'captures',
        'samples', 'detach', 'signal_mask_restored', 'restricted_startup_qualified',
        'continuous_quiescence_qualified', 'mach_observer_retirement_qualified', 'terminal', 'abort_cleanup'}
    require(isinstance(value, dict) and set(value) == fields and
            type(value['format']) is int and value['format'] == 2 and
            value['scope'] == 'ordinary-fixture-native-exec-refusal' and
            all(type(value[key]) is int and value[key] > 0 for key in
                ('actor_pid', 'child_pid', 'outer_actor_pid', 'outer_child_pid', 'tracer_pid', 'tracer_tid')) and
            value['signal_mask_restored'] is True and value['detach'] is None and value['samples'] == [] and
            all(value[key] is False for key in ('restricted_startup_qualified', 'continuous_quiescence_qualified',
                'mach_observer_retirement_qualified', 'abort_cleanup')),
            'refused native exec observation is absent, incomplete or substitutes abort cleanup')
    submitted = native['submission_observation']
    require(value['tracer_pid'] == value['tracer_tid'] == initial['supervisor_pid'] and
            value['actor_pid'] == initial['actor_pid'] == transport['actor_pid'] and
            value['child_pid'] == initial['child_pid'] == transport['child_pid'] == submitted['native_pid'] and
            value['outer_actor_pid'] == initial['outer_actor_pid'] and
            value['outer_child_pid'] == initial['outer_child_pid'] and
            value['source_identity'] == initial['source_identity'] == transport['source_identity'] and
            value['source_executable'] == initial['source_executable'] == transport['source_executable'] and
            transport['process_identity'] == submitted['process_identity'] and
            type(transport['capture_count']) is int and transport['capture_count'] == 0 and
            transport['last_capture'] is None and transport['actor_channel_eof'] is True and
            slots == {'admit': None, 'confirm': None},
            'refused exec does not join its exact terminal zero-capture supervisor channel')
    contract.validate_reference(value['source_executable'], server.MAX_BINARY)
    require(isinstance(value['source_identity'], list) and len(value['source_identity']) == 2 and
            all(type(item) is int and item >= 0 for item in value['source_identity']) and value['source_identity'][1] > 0,
            'refused exec source identity differs')
    events = value['events']
    require(isinstance(events, list) and 2 <= len(events) <= 18, 'refused exec exceeds the unchanged native retry bound')
    for generation, event in enumerate(events, 1):
        require(isinstance(event, dict) and set(event) == {'generation', 'child_pid', 'former_tid', 'wait_status'} and
                all(type(event[key]) is int for key in event) and event['generation'] == generation and
                event['child_pid'] == event['former_tid'] == value['child_pid'] and
                0 <= event['wait_status'] <= 0xffffffff and os.WIFSTOPPED(event['wait_status']) and
                os.WSTOPSIG(event['wait_status']) == signal.SIGTRAP and event['wait_status'] >> 16 == 4,
                'refused replacement lacks its ordered real main-thread exec events')
    captures = value['captures']
    require(isinstance(captures, list) and len(captures) == 1, 'refused replacement reports another native capture')
    captured = captures[0]
    require(isinstance(captured, dict) and set(captured) == {'format', 'child_pid', 'process_identity',
            'image_sequence', 'generation', 'memory_identity'} and
            all(type(captured[key]) is int and captured[key] == initial['request'][key] for key in
                ('format', 'child_pid', 'process_identity', 'image_sequence')) and
            captured['format'] == 1 and captured['image_sequence'] == 0 and
            type(captured['generation']) is int and 1 <= captured['generation'] < len(events) and
            isinstance(captured['memory_identity'], list) and len(captured['memory_identity']) == 2 and
            all(type(item) is int and item >= 0 for item in captured['memory_identity']) and
            captured['memory_identity'][1] > 0 and
            captured['memory_identity'] == initial['memory_identity'],
            'refused replacement did not follow its exact initial capture with a fresh native exec')
    terminal = value['terminal']
    require(isinstance(terminal, dict) and set(terminal) == {'child_pid', 'generation', 'wait_status', 'exit_code'} and
            all(type(terminal[key]) is int for key in terminal) and terminal['child_pid'] == value['child_pid'] and
            terminal['generation'] == len(events) and terminal['wait_status'] == native['child_status'] == 1 << 8 and
            os.WIFEXITED(terminal['wait_status']) and os.WEXITSTATUS(terminal['wait_status']) == terminal['exit_code'] == 1,
            'refused replacement terminal event differs from the actual parent reap')
    return value


def validate_native_exec_observation(value, native, initial, transport, slots):
    """Join the owned Linux observer's evidence; no privilege qualification."""
    return _validate_exec_handoff(value, native['ordinary_replacement']['native_process'],
                                  initial, transport, slots, forked=False)


def _validate_exec_handoff(value, pid, initial, transport, slots, *, forked):
    fields = {'format', 'scope', 'actor_pid', 'child_pid', 'outer_actor_pid', 'outer_child_pid',
        'tracer_pid', 'tracer_tid', 'source_identity', 'source_executable', 'events', 'captures',
        'samples', 'detach', 'signal_mask_restored', 'restricted_startup_qualified',
        'continuous_quiescence_qualified', 'mach_observer_retirement_qualified'}
    require(isinstance(value, dict) and set(value) == fields and
            type(value['format']) is int and value['format'] == 1 and
            value['scope'] == ('selected-fork-native-exec' if forked else 'ordinary-fixture-native-exec') and
            all(type(value[key]) is int and value[key] > 0 for key in
                ('actor_pid', 'child_pid', 'outer_actor_pid', 'outer_child_pid', 'tracer_pid', 'tracer_tid')) and
            value['signal_mask_restored'] is True and
            all(value[key] is False for key in ('restricted_startup_qualified',
                'continuous_quiescence_qualified', 'mach_observer_retirement_qualified')),
            'native exec observer evidence is absent, incomplete or widens its scope')
    require(isinstance(value['source_identity'], list) and len(value['source_identity']) == 2 and
            all(type(item) is int and item >= 0 for item in value['source_identity']) and
            value['source_identity'][1] > 0, 'native exec observer source identity is invalid')
    contract.validate_reference(value['source_executable'], server.MAX_BINARY)
    capture = transport['last_capture']
    require(value['tracer_pid'] == value['tracer_tid'] == initial['supervisor_pid'] and
            value['actor_pid'] == initial['actor_pid'] == transport['actor_pid'] and
            value['child_pid'] == initial['child_pid'] == transport['child_pid'] == pid and
            value['outer_actor_pid'] == initial['outer_actor_pid'] == capture['outer_actor_pid'] and
            value['outer_child_pid'] == initial['outer_child_pid'] == capture['outer_child_pid'] and
            value['source_identity'] == initial['source_identity'] == transport['source_identity'] and
            value['source_executable'] == initial['source_executable'] == transport['source_executable'],
            'native exec observer differs from its retained child, source or memory owners')
    events = value['events']
    require(isinstance(events, list) and (1 if forked else 2) <= len(events) <= 18,
            'native exec event count is absent or exceeds the bounded layout retries')
    for generation, event in enumerate(events, 1):
        require(isinstance(event, dict) and set(event) == {'generation', 'child_pid', 'former_tid', 'wait_status'} and
                all(type(event[key]) is int for key in event) and event['generation'] == generation and
                event['child_pid'] == event['former_tid'] == value['child_pid'] and
                0 <= event['wait_status'] <= 0xffffffff and os.WIFSTOPPED(event['wait_status']) and
                os.WSTOPSIG(event['wait_status']) == signal.SIGTRAP and event['wait_status'] >> 16 == 4,
                'native replacement lacks an ordered main-thread Linux exec event')
    captures = value['captures']
    require(isinstance(captures, list) and len(captures) == 2,
            'native exec observer must join exactly the initial and replacement captures')
    for observed, expected, memory in ((captures[0], initial['request'], initial['memory_identity']),
                                      (captures[1], capture, capture['memory_identity'])):
        inherited = forked and observed is captures[0]
        require(isinstance(observed, dict) and set(observed) == {'format', 'child_pid', 'process_identity',
                'image_sequence', 'generation', 'memory_identity'} | ({'origin'} if inherited else set()) and
                all(type(observed[key]) is int and observed[key] == expected[key] for key in
                    ('format', 'child_pid', 'process_identity', 'image_sequence')) and
                (observed['origin'] == 'fork' and observed['generation'] is None if inherited else
                 type(observed['generation']) is int and 1 <= observed['generation'] <= len(events)) and
                isinstance(observed['memory_identity'], list) and len(observed['memory_identity']) == 2 and
                all(type(item) is int and item >= 0 for item in observed['memory_identity']) and
                observed['memory_identity'][1] > 0 and
                observed['memory_identity'] == memory,
                'native exec event does not join the exact captured memory and image')
    require(captures[0]['format'] == 1 and captures[0]['image_sequence'] == 0 and
            captures[1]['format'] == 2 and
            captures[0]['process_identity'] == captures[1]['process_identity'] and
            (forked or captures[0]['generation'] < captures[1]['generation']) and
            captures[1]['generation'] == len(events),
            'replacement memory did not consume a fresh native exec generation')
    samples = value['samples']
    require(isinstance(samples, list) and len(samples) == 2,
            'native exec observer must retain both stopped phase samples')
    for sample, name, phase in ((samples[0], 'admit', 2), (samples[1], 'confirm', 3)):
        expected = slots[name]
        require(isinstance(sample, dict) and set(sample) == {'phase', 'child_pid', 'process_identity',
                'image_sequence', 'attempt', 'generation', 'wait_status'} and
                all(type(sample[key]) is int and sample[key] == expected[key] for key in
                    ('phase', 'child_pid', 'process_identity', 'image_sequence', 'attempt')) and
                sample['phase'] == phase and type(sample['generation']) is int and
                sample['generation'] == captures[1]['generation'] and
                type(sample['wait_status']) is int and 0 <= sample['wait_status'] <= 0xffffffff and
                os.WIFSTOPPED(sample['wait_status']) and sample['wait_status'] >> 16 == 128 and
                os.WSTOPSIG(sample['wait_status']) == signal.SIGTRAP,
                'native slot sample lacks its matching held generation and phase')
    detached = value['detach']
    require(isinstance(detached, dict) and set(detached) ==
            {'child_pid', 'generation', 'phase', 'wait_status', 'result'} and
            all(type(detached[key]) is int for key in detached) and
            detached['child_pid'] == value['child_pid'] and detached['phase'] == 3 and
            detached['generation'] == samples[1]['generation'] and
            detached['wait_status'] == samples[1]['wait_status'] and detached['result'] == 0,
            'native observer did not detach successfully from the held Confirm generation')
    return value


def validate_returning_exec_stage(value, phase, initial):
    integers = {'format', 'native_pid', 'process_identity', 'thread_identity', 'attempt',
        'image_sequence', 'exec_sequence', 'checkout_replies', 'bind_replies', 'cancel_replies'}
    flags = {'selected_pending', 'idle_predecessor', 'weak_attempt_expired', 'weak_domain_expired',
             'process_thread_alive'}
    require(phase in ('returning-exec-bind', 'returning-exec-bind-sent', 'returning-exec-cancelled') and
            isinstance(value, dict) and set(value) == integers | flags | {'phase'} and
            all(type(value[key]) is int for key in integers) and value['format'] == 1 and
            value['phase'] == phase and all(type(value[key]) is bool for key in flags),
            'returning exec control stage is absent, malformed or out of order')
    cancelled = phase == 'returning-exec-cancelled'
    require(value['native_pid'] == initial['child_pid'] and
            value['process_identity'] == initial['request']['process_identity'] and
            0 < value['thread_identity'] < 2**64 and
            value['attempt'] == value['exec_sequence'] == value['checkout_replies'] == 1 and
            value['image_sequence'] == 0 and
            value['bind_replies'] == (0 if phase == 'returning-exec-bind' else 1) and
            value['cancel_replies'] == int(cancelled) and
            value['selected_pending'] is (not cancelled) and value['idle_predecessor'] is cancelled and
            value['weak_attempt_expired'] is cancelled and value['weak_domain_expired'] is cancelled and
            value['process_thread_alive'] is True,
            'returning exec control lost its exact pending attempt or live predecessor')
    return value


def validate_returning_exec_controls(value, initial):
    require(isinstance(value, dict) and set(value) == {'bind', 'bind_sent', 'cancelled'},
            'returning exec requires both Bind gates and the cancellation checkpoint')
    stages = [validate_returning_exec_stage(value[key], phase, initial) for key, phase in
        (('bind', 'returning-exec-bind'), ('bind_sent', 'returning-exec-bind-sent'),
         ('cancelled', 'returning-exec-cancelled'))]
    require(len({stage['thread_identity'] for stage in stages}) == 1,
            'returning exec control stages changed the authenticated Thread')
    return value


def validate_native_exec_return(value, controls, initial, observation=None):
    """Join actual syscall metadata to the separately observed guest transaction."""
    validate_returning_exec_controls(controls, initial)
    integers = {'format', 'actor_pid', 'child_pid', 'outer_actor_pid', 'outer_child_pid',
                'tracer_pid', 'tracer_tid', 'generation', 'audit_arch', 'syscall_number',
                'expected_errno', 'stops_observed'}
    require(isinstance(value, dict) and set(value) == integers | {'scope', 'source_identity',
            'source_executable', 'arm', 'entry', 'exit', 'initial_unpaired_exit',
            'syscall_info_metadata_only', 'guest_transaction_qualified'} and
            all(type(value[key]) is int and value[key] > 0 for key in integers) and
            value['format'] == 1 and value['scope'] == 'owned-native-execve-error-return' and
            value['audit_arch'] == 0xc000003e and value['syscall_number'] == 59 and
            value['expected_errno'] == errno.E2BIG and
            type(value['initial_unpaired_exit']) is bool and value['syscall_info_metadata_only'] is True and
            value['guest_transaction_qualified'] is False,
            'native exec return metadata is incomplete or widens its independent scope')
    require(value['actor_pid'] == initial['actor_pid'] and value['child_pid'] == initial['child_pid'] and
            value['outer_actor_pid'] == initial['outer_actor_pid'] and
            value['outer_child_pid'] == initial['outer_child_pid'] and
            value['tracer_pid'] == value['tracer_tid'] == initial['supervisor_pid'] and
            value['source_identity'] == initial['source_identity'] and
            value['source_executable'] == initial['source_executable'],
            'native error return differs from the pinned original task or loader source')
    require(isinstance(value['source_identity'], list) and len(value['source_identity']) == 2 and
            all(type(part) is int and 0 <= part < 2**64 for part in value['source_identity']) and
            value['source_identity'][1] > 0, 'native exec return source identity is malformed')
    contract.validate_reference(value['source_executable'], server.MAX_BINARY)
    arm, entry, returned = value['arm'], value['entry'], value['exit']
    require(isinstance(arm, dict) and set(arm) == {'wait_status', 'seconds', 'max_stops'} and
            type(arm['wait_status']) is int and 0 <= arm['wait_status'] <= 0xffffffff and
            os.WIFSTOPPED(arm['wait_status']) and os.WSTOPSIG(arm['wait_status']) == signal.SIGTRAP and
            arm['wait_status'] >> 16 == 128 and
            type(arm['seconds']) in (int, float) and math.isfinite(arm['seconds']) and 0 < arm['seconds'] <= 5 and
            type(arm['max_stops']) is int and 0 < value['stops_observed'] <= arm['max_stops'] <= 128,
            'native return observer was not armed at its bounded held predecessor')
    for stop, fields in ((entry, {'wait_status', 'stop_index', 'audit_arch', 'syscall_number'}),
                         (returned, {'wait_status', 'stop_index', 'audit_arch', 'return_value', 'is_error'})):
        require(isinstance(stop, dict) and set(stop) == fields and
                all(type(stop[key]) is int for key in fields - {'is_error'}) and
                stop['audit_arch'] == value['audit_arch'] and 0 <= stop['wait_status'] <= 0xffffffff and
                os.WIFSTOPPED(stop['wait_status']) and os.WSTOPSIG(stop['wait_status']) == (signal.SIGTRAP | 0x80) and
                stop['wait_status'] >> 16 == 0 and 0 < stop['stop_index'] <= value['stops_observed'],
                'native returning exec lacks an actual ordered syscall stop')
    require(entry['syscall_number'] == value['syscall_number'] and
            entry['stop_index'] < returned['stop_index'] and
            returned['return_value'] == -errno.E2BIG and returned['is_error'] is True,
            'native exec did not return the exact expected error after its entry')
    if observation is not None:
        require(all(value[key] == observation[key] for key in
                    ('actor_pid', 'child_pid', 'outer_actor_pid', 'outer_child_pid', 'tracer_pid', 'tracer_tid',
                     'source_identity', 'source_executable')) and
                value['generation'] == observation['captures'][0]['generation'] <
                    observation['captures'][1]['generation'],
                'returning native failure crossed the predecessor or fresh retry generation')
    return value


def observe_returning_exec_controls(actor, observer, initial, result):
    """Hold the task until Bind is sent, then gate retry on independent return proof.

    Partial stages stay in the failed result if any subsequent check fails.
    """
    controls = result['returning_exec_controls'] = {}
    markers = result['replacement_output'] = []
    controls['bind'] = actor.receive_returning_exec_stage(marker=RETURNING_EXEC_OUTPUT[0], seconds=10)
    markers.append(RETURNING_EXEC_OUTPUT[0])
    validate_returning_exec_stage(controls['bind'], 'returning-exec-bind', initial)
    current = observer.diagnostics()
    require(current['captures'] == 1 and current['samples'] == 0 and current['last_error'] is None,
            'returning exec arm has no sole initial capture')
    generation = current['last_capture_generation']
    with observer.held_sample(expected_generation=generation):
        observer.arm_exec_return(expected_generation=generation, expected_errno=errno.E2BIG)
        actor.release_returning_exec(b'B')
        controls['bind_sent'] = actor.receive_returning_exec_stage(seconds=5)
        validate_returning_exec_stage(controls['bind_sent'], 'returning-exec-bind-sent', initial)
    controls['cancelled'] = actor.receive_returning_exec_stage(marker=RETURNING_EXEC_OUTPUT[1], seconds=10)
    markers.append(RETURNING_EXEC_OUTPUT[1])
    validate_returning_exec_controls(controls, initial)
    result['native_exec_return_observation'] = observer.exec_return_receipt()
    validate_native_exec_return(result['native_exec_return_observation'], controls, initial)
    require(result['native_exec_return_observation']['generation'] == generation,
            'native exec return lost the armed initial generation')
    actor.release_returning_exec(b'R')


def validate_returning_exec_row(row):
    require(row['name'] == contract.RETURNING_EXEC_CASE,
            'returning exec witness was attached to a different case')
    validate_native_exec_return(row['native_exec_return_observation'], row['returning_exec_controls'],
        row['initial_image_memory_handoff'], row['native_exec_observation'])
    observation = row['native']['returning_exec_observation']
    validate_returning_exec_observation(observation, row['native'], row['returning_exec_controls'])
    require({'bytes': observation['attempt_a']['source_size'],
             'sha256': observation['attempt_a']['source_sha256']} == row['replacement_image'],
            'returning exec pending source differs from the bound installed image')
    return row


def observation_summary(initial, instance, ready, owner, *, startup_streams=False, regular_file_read=False,
                        replacement_memory=False, startup_null=False, native_enrollment=None):
    # The complete existing observer checks have already run. Keep the actual
    # identities and FD inventories inline, with a reference for every larger
    # source observation. These references are diagnostic, never authorities.
    server.validate_ready(ready, initial, owner, startup_streams=startup_streams,
                          initial_image_memory=regular_file_read, replacement_memory=replacement_memory, startup_null=startup_null,
                          native_enrollment=native_enrollment)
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
    if startup_null:
        result.update(startup_null_fds=ready['startup_null_fds'],
                      startup_null_inventory=owner['startup_null_inventory'])
    if native_enrollment is not None:
        result.update(native_supervisor_session=True, native_snapshot_fd=initial['native_initial_snapshot_fd'])
    for role, (enabled, field, inode_field) in enumerate((
            (regular_file_read, 'memory_owner_channel_fds', 'memory_owner_channel_inode'),
            (replacement_memory, 'replacement_memory_owner_channel_fds', 'replacement_memory_owner_channel_inode'))):
        if not enabled:
            continue
        channels = [native_enrollment[role][0]] if native_enrollment is not None else ready[field]
        target = owner['descriptors']['targets'][str(channels[0])]
        require(re.fullmatch(r'socket:\[[0-9]+\]', target) is not None,
                'memory owner is not the independently observed channel')
        result[field], result[inode_field] = channels, int(target[8:-1])
    return result


def validate_external(value, *, startup_streams=False, regular_file_read=False, replacement_memory=False,
                      startup_null=False, selected_fork=False, native_enrollment=None):
    require(type(startup_streams) is bool and type(regular_file_read) is bool and
            type(replacement_memory) is bool and type(startup_null) is bool and type(selected_fork) is bool and
            (not selected_fork or regular_file_read) and
            (not startup_null or replacement_memory) and (not regular_file_read or startup_streams) and
            (not replacement_memory or regular_file_read), 'invalid independent startup stream/file selection')
    if native_enrollment is not None:
        require(type(native_enrollment) is tuple and len(native_enrollment) == 2 and
                all(type(role) is tuple and len(role) == 2 and all(type(item) is int for item in role) and
                    role[0] > 2 and role[1] > 0 for role in native_enrollment) and
                native_enrollment[0][0] != native_enrollment[1][0] and native_enrollment[0][1] != native_enrollment[1][1] and
                not selected_fork and regular_file_read and replacement_memory,
                'native startup requires its independently recorded channel roles')
    require(isinstance(value, dict) and set(value) == {'host_pid', 'child_pid', 'server_credentials',
        'child_credentials', 'server_descriptors', 'child_descriptors', 'pidfd_processes', 'prefix',
        'root_fd', 'native_dumpable', 'namespace_reservation_fd', 'namespace_reservation_exclusive',
        'client_has_no_backing_descriptor', 'legacy_prefix_has_no_private_payload', 'phases'} |
        ({'startup_pipe_fds', 'startup_pipe_inventory'} if startup_streams else set()) |
        ({'startup_null_fds', 'startup_null_inventory'} if startup_null else set()) |
        ({'memory_owner_channel_fds', 'memory_owner_channel_inode'} if regular_file_read else set()) |
        ({'replacement_memory_owner_channel_fds', 'replacement_memory_owner_channel_inode'} if replacement_memory else set()) |
        ({'native_supervisor_session', 'native_snapshot_fd'} if native_enrollment is not None else set()),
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
    for key, count in (('server_descriptors', (21 if regular_file_read else 20 if startup_streams else 14) + int(replacement_memory) + int(startup_null) + 2 * int(selected_fork)),
                       ('child_descriptors', 4 + 2 * int(selected_fork) + int(native_enrollment is not None))):
        row = value[key]
        require(isinstance(row, list) and len(row) == count and row == sorted(set(row)) and row[:3] == [0, 1, 2] and
            all(type(item) is int and item >= 0 for item in row), 'initial descriptor inventory differs')
    if native_enrollment is not None:
        require(value['native_supervisor_session'] is True and type(value['native_snapshot_fd']) is int and
                value['native_snapshot_fd'] > 2 and value['native_snapshot_fd'] in value['child_descriptors'] and
                value['memory_owner_channel_fds'] == [native_enrollment[0][0]] and
                value['memory_owner_channel_inode'] == native_enrollment[0][1] and
                value['replacement_memory_owner_channel_fds'] == [native_enrollment[1][0]] and
                value['replacement_memory_owner_channel_inode'] == native_enrollment[1][1],
                'native startup summary does not join its actual enrollment or snapshot')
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
    for enabled, field, inode_field in (
            (regular_file_read, 'memory_owner_channel_fds', 'memory_owner_channel_inode'),
            (replacement_memory, 'replacement_memory_owner_channel_fds', 'replacement_memory_owner_channel_inode')):
        if not enabled:
            continue
        channels = value[field]
        require(isinstance(channels, list) and len(channels) == 1 and type(channels[0]) is int and
                channels[0] > 2 and channels[0] in value['server_descriptors'] and
                channels[0] not in value['startup_pipe_fds'] and
                channels[0] not in (value['root_fd'], value['namespace_reservation_fd']) and
                str(channels[0]) not in value['pidfd_processes'] and
                type(value[inode_field]) is int and value[inode_field] > 0,
                'image memory channel observation is absent or aliases a startup stream')
    if replacement_memory:
        require(value['memory_owner_channel_fds'] != value['replacement_memory_owner_channel_fds'] and
                value['memory_owner_channel_inode'] != value['replacement_memory_owner_channel_inode'],
                'initial and replacement image memory channel observations alias')
    if startup_null:
        occupied = [0, 1, 2, value['root_fd'], value['namespace_reservation_fd']] + \
            [int(fd) for fd in value['pidfd_processes']] + value['startup_pipe_fds'] + \
            value['memory_owner_channel_fds'] + value['replacement_memory_owner_channel_fds']
        server.validate_startup_null_inventory(value['startup_null_inventory'], value['startup_null_fds'],
                                               value['server_descriptors'], occupied)
    for row in value['phases'].values():
        contract.validate_reference(row, 128 * 1024)


def validate_replacement_memory_transport(value, external, initial):
    # This receipt binds only source and transport lifetime. Capture count may
    # be zero, and a delivered owner never qualifies replacement execution.
    fields = {'format', 'scope', 'actor_pid', 'child_pid', 'process_identity', 'channel_fd', 'channel_inode',
              'source_identity', 'source_executable', 'capture_count', 'last_capture', 'actor_channel_eof',
              'supervisor_memory_retired', 'supervisor_source_retired', 'supervisor_channel_retired', 'runtime_qualified'}
    require(isinstance(value, dict) and set(value) == fields and type(value['format']) is int and
            value['format'] == 2 and value['scope'] == 'replacement-selected-image' and
            value['runtime_qualified'] is False and all(value[key] is True for key in
                ('actor_channel_eof', 'supervisor_memory_retired', 'supervisor_source_retired', 'supervisor_channel_retired')) and
            all(type(value[key]) is int for key in
                ('actor_pid', 'child_pid', 'process_identity', 'channel_fd', 'channel_inode', 'capture_count')) and
            0 <= value['capture_count'] < 2**64,
            'replacement memory transport receipt is incomplete or claims runtime qualification')
    require(value['actor_pid'] == external['host_pid'] == initial['actor_pid'] and
            value['child_pid'] == external['child_pid'] == initial['child_pid'] and
            value['process_identity'] == initial['request']['process_identity'] and
            [value['channel_fd']] == external['replacement_memory_owner_channel_fds'] and
            value['channel_inode'] == external['replacement_memory_owner_channel_inode'] and
            value['source_identity'] == initial['source_identity'] and
            value['source_executable'] == initial['source_executable'],
            'replacement memory transport does not join its independent initial source or channel')
    last = value['last_capture']
    if value['capture_count'] == 0:
        require(last is None, 'unused replacement transport reports a capture')
        return value
    flags = {'private_proc_readonly', 'original_child_pidfd_bound', 'post_exec_source_matched',
             'force_override_never', 'one_response_sent'}
    require(isinstance(last, dict) and set(last) == flags | {'format', 'child_pid', 'process_identity',
            'image_sequence', 'outer_actor_pid', 'outer_child_pid', 'memory_identity', 'memory_access', 'child_native_ids'} and
            all(last[key] is True for key in flags) and
            all(type(last[key]) is int for key in
                ('format', 'child_pid', 'process_identity', 'image_sequence', 'outer_actor_pid', 'outer_child_pid')) and
            last['format'] == 2 and last['child_pid'] == value['child_pid'] and
            last['process_identity'] == value['process_identity'] and
            value['capture_count'] <= last['image_sequence'] < 2**64 and
            last['outer_actor_pid'] > 1 and last['outer_child_pid'] > 1 and
            last['outer_actor_pid'] != last['outer_child_pid'] and last['memory_access'] == 'write-only' and
            isinstance(last['child_native_ids'], list) and
            all(type(item) is int for item in last['child_native_ids']) and last['child_native_ids'] == [1001] * 4 and
            isinstance(last['memory_identity'], list) and len(last['memory_identity']) == 2 and
            all(type(item) is int and 0 <= item < 2**64 for item in last['memory_identity']) and last['memory_identity'][1] > 0,
            'replacement memory capture does not match its source-bound transport')
    return value


def require_live_refusal_actor(actor):
    require(type(actor.pidfd) is int and actor.pidfd >= 0, 'refusal actor has no exact lifetime pidfd')
    with selectors.DefaultSelector() as poller:
        poller.register(actor.pidfd, selectors.EVENT_READ)
        exited = bool(poller.select(0))
    require(not exited and actor.process.poll() is None,
            'refusal channel EOF followed actor death rather than live Server cleanup')


def run_case(root, fixture, uid, gid, name, *, memory_proc_root=None, replacement_memory=False,
             selected_fork_channels=False):
    binding = fixture['initial_macho']
    streams = binding.get('startup_pipe_streams', False)
    files = binding.get('regular_file_read', False)
    directories = binding.get('directory_descriptions', False)
    enumeration = binding.get('directory_enumeration', False)
    pam_stat = binding.get('pam_stat_fixture', False)
    paths = binding.get('path_queries', False)
    disk_generation = binding.get('disk_image_generation')
    generation_label = disk_generation or 'a'
    replacement = name in contract.ORDINARY_CASES
    closed_stderr = name == contract.CLOSED_STDERR_CASE
    parser = name in contract.PARSER_CASES
    version = name == contract.SUDO_CASE
    user = parser or version or name == contract.USER_EXEC_CASE
    inverse = name == contract.INVERSE_LIFETIME_CASE
    refused = name == contract.REFUSAL_CASE
    refusal_profile = binding.get('ordinary_replacement_refusal', False)
    returning = name == contract.RETURNING_EXEC_CASE
    returning_profile = binding.get('ordinary_returning_exec', False)
    selected_fork = name == 'signed' and binding.get('selected_fork', False)
    selected_child_exec = selected_fork and binding.get('selected_child_exec', False)
    image_name = 'signed' if replacement else name
    pam_stat_output = None
    result = {'name': name, 'status': 'failed', 'image': binding['images'][image_name],
              **{key: False for key in CASE_TRUE}}
    if disk_generation is not None:
        result['disk_image_generation'] = disk_generation
    if replacement:
        result['replacement_image'] = binding['images'][contract.REPLACEMENT_IMAGE]
    actor = case_root = pin = prefix = prefix_pin = memory_owner = replacement_owner = native_exec_observer = None
    selected_channels = selected_initial_owner = selected_replacement_owner = selected_exec_observer = None
    replacement_close_attempted = False
    commands = []
    try:
        require(uid == gid == 1001 and root.parent == Path('/root'), 'unexpected initial Mach-O fixture context')
        require((memory_proc_root is not None) is files,
                'initial image memory owner must be explicitly selected with regular-file delivery')
        require(type(replacement_memory) is bool and (not replacement_memory or files),
                'replacement memory provisioning requires regular-file delivery')
        require(not replacement or (binding.get('ordinary_replacement') is True and paths and replacement_memory),
                'ordinary replacement requires its bound image, composed profile and explicit memory owner')
        require(not closed_stderr or binding.get('ordinary_replacement_closed_stderr') is True,
                'closed stderr requires its explicitly bound ordinary profile')
        require(not replacement or version is binding.get('sudo_version', False),
                'sudo version requires its own bound case')
        require(not replacement or parser is binding.get('visudo_parser', False),
                'parser requires its own bound case')
        require(not replacement or user is binding.get('ordinary_user_exec', False),
                'ordinary user exec requires its own bound case')
        require(not replacement or inverse is binding.get('ordinary_inverse_lifetime', False),
                'inverse lifetime case does not join its separately bound ordinary profile')
        require(not refused or refusal_profile,
                'replacement refusal requires its separately bound ordinary profile')
        require(not returning or returning_profile,
                'returning exec requires its separately bound ordinary profile')
        contract.verify_payload(binding, contract.PAYLOAD)
        case_root = Path(tempfile.mkdtemp(prefix='darling-image-control-', dir='/root'))
        pin = os.open(case_root, native.DIRECTORY)
        prefix = Path(tempfile.mkdtemp(prefix='darling-server-prefix-', dir='/tmp'))
        prefix_pin = os.open(prefix, native.DIRECTORY); os.fchown(prefix_pin, uid, gid)
        (prefix / 'mount').mkdir(mode=0o700)
        outer, namespace = Path('/proc/self/mountinfo').read_bytes(), startup.namespace_identity('self')
        probe = backing.Probe(fixture['probe'], fixture['runtime'], commands)
        inputs = startup.installation_fixture(case_root, fixture, probe, 'normal', uid, gid,
                                              generation_label=generation_label)
        inputs['legacy_lower'] = case_root / 'legacy-lower'; inputs['legacy_lower'].mkdir(mode=0o700)
        lower_identity = shared.identity(inputs['legacy_lower'].stat())
        selected = inputs['selection']
        command = [fixture['runtime']['loader'], '--library-path', fixture['runtime']['library_path'],
            str(contract.PAYLOAD / 'initial-macho-test'), '--installed', str(inputs['generation']),
            selected['generation_id'], selected['manifest_sha256'], str(inputs['image_path']),
            inputs['image']['digest'], str(inputs['target']), str(uid), str(gid), str(inputs['installed']),
            str(inputs['legacy_lower']), str(prefix / 'mount'), '--initial-macho',
            str(contract.PAYLOAD / 'runtime' / contract.MLDR), str(contract.PAYLOAD / 'runtime'),
            str(contract.PAYLOAD / 'images' / image_name), binding['images'][image_name]['sha256'], name]
        if streams:
            command.append('--startup-pipe-streams')
        if files:
            command.append('--regular-file-read')
            memory_owner = server.InitialImageMemoryOwner(memory_proc_root, uid, gid,
                contract.PAYLOAD / 'runtime' / contract.MLDR, binding['mldr'])
            if replacement_memory:
                replacement_owner = server.ReplacementImageMemoryOwner(memory_proc_root, uid, gid,
                    contract.PAYLOAD / 'runtime' / contract.MLDR, binding['mldr'],
                    observe_standard_descriptors=replacement or selected_child_exec,
                    dispose_standard_descriptors=replacement or selected_child_exec)
        if selected_fork_channels:
            require(files and memory_proc_root is not None,
                    'selected fork channels require the managed regular-file fixture')
            selected_channels = server.SelectedForkChannels()
        if directories:
            command.append('--directory-descriptions')
        if enumeration:
            command.append('--directory-enumeration')
        if paths:
            command.append('--path-queries')
        if selected_fork:
            command.append('--selected-fork')
        if selected_child_exec:
            command.append('--selected-child-exec')
        if replacement:
            command.append('--ordinary-replacement-closed-stderr' if closed_stderr else '--ordinary-replacement')
            if binding.get('ordinary_context_lifecycle', False):
                command.append('--ordinary-context-lifecycle')
            if user:
                command.append('--sudo-version' if version else '--visudo-parser' if parser else '--ordinary-user-exec')
            if inverse:
                command.append('--ordinary-inverse-lifetime')
            if refusal_profile:
                command.append('--ordinary-replacement-refusal')
            if returning_profile:
                command.append('--ordinary-returning-exec')
        result['command'] = reference(encoded(command))
        selected_channel_identities = tuple((endpoint.fileno(), os.fstat(endpoint.fileno()).st_ino)
                                            for endpoint in selected_channels.child_endpoints) if selected_channels else ()
        actor = InitialActor(command, memory_owner_socket=memory_owner.child if memory_owner else None,
                             initial_image_memory=files,
                             replacement_memory_socket=replacement_owner.child if replacement_owner else None,
                             selected_fork_sockets=selected_channels.child_endpoints if selected_channels else None)
        if selected_channels is not None:
            selected_channels.retire_child_endpoints()
        if memory_owner is not None:
            memory_owner.child.close()
        if replacement_owner is not None:
            replacement_owner.child.close()
        initial = actor.receive()
        instance = startup.instance_observation(actor, initial, uid, gid, namespace,
            memory_owner_channel=memory_owner.identity if memory_owner else None,
            replacement_memory_channel=replacement_owner.identity if replacement_owner else None,
            selected_fork_channels=selected_channel_identities)
        actor.release(b'M'); ready = actor.receive(seconds=35)
        owner = server.owner_observation(actor, ready, initial, inputs, prefix, uid, gid, instance['namespace'],
                                         startup_streams=streams, initial_image_memory=files,
                                         replacement_memory=replacement_memory, startup_null=replacement)
        for descriptor, inode in selected_channel_identities:
            require(owner['descriptors']['targets'][str(descriptor)] == f'socket:[{inode}]',
                    'selected fork channel changed before native readiness')
        result['external'] = observation_summary(initial, instance, ready, owner, startup_streams=streams,
                                                 regular_file_read=files, replacement_memory=replacement_memory, startup_null=replacement)
        validate_external(result['external'], startup_streams=streams, regular_file_read=files,
                          replacement_memory=replacement_memory, startup_null=replacement,
                          selected_fork=selected_fork)
        result.update(independent_startup_observed=True, same_uid_sibling_refused=True)
        subject, preserved = generation_label, 'b' if generation_label == 'a' else 'a'
        gc_parts, gc_images = startup.collection_view(subject, preserved, inputs['parts'], inputs['built']['images'])
        probe.call('remove-ref', inputs['repo'], subject)
        live = startup.gc_observation(probe, inputs['repo'], inputs['image']['digest'], gc_parts, gc_images, retained=True)
        result['live_gc'] = reference(encoded(live)); result['live_generation_retained'] = True
        if replacement:
            actor.release_startup_for_observation()
            native_exec_observer = actor.observe_native_execs(replacement_owner,
                **({'terminal_refusal': True} if refused else
                   {'observe_exec_returns': True} if returning else {}))
            memory_owner.bind_native_exec_observer(actor, native_exec_observer)
            replacement_owner.bind_native_exec_observer(actor, native_exec_observer)
        actor.release(b'H' if replacement else b'G')
        if memory_owner is not None:
            result['initial_image_memory_handoff'] = memory_owner.capture(actor)
            if replacement_owner is not None:
                actor.serve_memory_replacements(replacement_owner, result['initial_image_memory_handoff'])
                result['replacement_image_memory_transport'] = replacement_owner.proof
            if selected_channels is not None:
                selected_initial_owner = selected_channels.serve_initial(actor, memory_proc_root, uid, gid,
                    contract.PAYLOAD / 'runtime' / contract.MLDR, binding['mldr'], retain_child=selected_child_exec)
                if selected_child_exec:
                    deadline = time.monotonic() + 35
                    while selected_initial_owner.proof is None:
                        actor._read(deadline)
                    selected_replacement_owner = selected_channels.serve_replacement(actor, selected_initial_owner,
                        memory_proc_root, uid, gid, contract.PAYLOAD / 'runtime' / contract.MLDR, binding['mldr'])
                    selected_exec_observer = actor.observe_selected_native_execs(selected_replacement_owner)
                    selected_replacement_owner.bind_selected_observer(actor, selected_exec_observer)
                    selected_exec_observer.bind_fork_initial(selected_initial_owner.proof,
                                                             selected_replacement_owner.proof['process_identity'])
                    require(type(selected_initial_owner.child_pid) is int and
                            selected_initial_owner.child_pidfd is not None and
                            selected_initial_owner.process_identity ==
                                selected_replacement_owner.proof['process_identity'],
                            'selected child release lost its retained process identity')
                    signal.pidfd_send_signal(selected_initial_owner.child_pidfd, signal.SIGUSR1)
                    result['selected_child_release'] = {'child_pid': selected_initial_owner.child_pid,
                        'process_identity': selected_initial_owner.process_identity,
                        'signal': 'SIGUSR1', 'pidfd_bound': True, 'sent': True}
        if replacement:
            if returning:
                observe_returning_exec_controls(actor, native_exec_observer,
                    result['initial_image_memory_handoff'], result)
            observed, markers = actor.receive_replacement(name=name,
                prefix_markers=result['replacement_output'] if returning else ())
            result['native'] = validate_native_refusal(observed, markers) if refused else \
                validate_native_replacement(observed, markers, name=name,
                    ordinary_context_lifecycle=binding.get('ordinary_context_lifecycle', False),
                    predecessor_native_destruction=binding.get('predecessor_native_destruction', False),
                    ordinary_user_exec=user, visudo_parser=parser, sudo_version=version,
                    ordinary_inverse_lifetime=inverse, ordinary_replacement_refusal=refusal_profile,
                    ordinary_returning_exec=returning_profile)
            result['replacement_output'] = markers
            if refused:
                # The final native record can precede our pending ptrace wait
                # or channel EOF. Consume both while the Server is still live;
                # killing the actor must not manufacture zero-capture evidence.
                deadline = time.monotonic() + 5
                while native_exec_observer.active or not replacement_owner.proof['actor_channel_eof']:
                    actor._read(deadline)
                require(not actor.pending, 'refused guest emitted output after its terminal record')
                require_live_refusal_actor(actor)
            result['replacement_standard_slots'] = {'admit': replacement_owner.standard_slots,
                'confirm': replacement_owner.confirmed_standard_slots}
            result['native_exec_observation'] = native_exec_observer.receipt()
            if returning:
                require(result['native_exec_return_observation'] == native_exec_observer.exec_return_receipt(),
                        'completed retry changed the previously observed native return')
            policy = memory = metadata = stream_output = file_output = None
            directory_output = enumeration_output = path_query_output = disk_output = None
        else:
            output = actor.receive_execution(startup_streams=streams, regular_file_read=files,
                                             directory_descriptions=directories, directory_enumeration=enumeration,
                                             path_queries=paths, selected_fork=selected_fork,
                                             selected_child_exec=selected_child_exec,
                                             disk_generation=disk_generation if name == 'signed' else None,
                                             pam_stat_fixture=pam_stat and name == 'signed')
            observed, policy, memory, metadata = output[:4]
            stream_output = output[4] if streams else None
            file_output = output[5] if files else None
            directory_output = output[6] if directories else None
            enumeration_output = output[7] if enumeration else None
            if pam_stat and name == 'signed':
                pam_stat_output = output[8]
            path_query_output = output[8] if paths else None
            disk_output = output[9] if disk_generation is not None and name == 'signed' else None
            if selected_fork:
                require(selected_initial_owner is not None and selected_initial_owner.proof is not None and
                        selected_initial_owner.proof['scope'] == 'selected-fork-initial-image',
                        'selected fork child did not complete its independently bound memory capture')
                result['selected_fork_output'] = output[9]
                if selected_child_exec:
                    result['selected_child_exec_output'] = list(output[10:12])
                    require(result['selected_child_exec_output'] == [
                        'MACH_SELECTED_CHILD_EXEC_READY cwd=1 offset=1 metadata=1',
                        'MACH_SELECTED_CHILD_EXEC_POST same_pid=1 argv=1 environment=1 ids=1 groups=0 tainted=1 streams=1'],
                        'selected child exec guest checkpoints differ')
                    result['selected_child_replacement_transport'] = selected_replacement_owner.proof
                    result['selected_child_native_exec_observation'] = _validate_exec_handoff(
                        selected_exec_observer.receipt(), selected_initial_owner.child_pid,
                        selected_initial_owner.proof, selected_replacement_owner.proof,
                        {'admit': selected_replacement_owner.standard_slots,
                         'confirm': selected_replacement_owner.confirmed_standard_slots}, forked=True)
            result['native'] = validate_native(observed, name, policy, memory, metadata,
                                              startup_streams=streams, stream_output=stream_output,
                                              regular_file_read=files, file_output=file_output,
                                              directory_descriptions=directories, directory_output=directory_output,
                                              directory_enumeration=enumeration, enumeration_output=enumeration_output,
                                              path_queries=paths, path_query_output=path_query_output,
                                              selected_fork=selected_fork, selected_child_exec=selected_child_exec,
                                              disk_generation=disk_generation, disk_output=disk_output,
                                              pam_stat_fixture=pam_stat, pam_stat_output=pam_stat_output)
        if disk_generation is not None:
            result['disk_output'] = disk_output
        result.update(policy_output=policy, memory_output=memory, stat_output=metadata)
        if streams:
            result['stream_output'] = stream_output
        if directories:
            result['directory_output'] = directory_output
        if enumeration:
            result['enumeration_output'] = enumeration_output
        if pam_stat:
            result['pam_stat_output'] = pam_stat_output
        if paths:
            result['path_query_output'] = path_query_output
        if files:
            result['file_output'] = file_output
            memory_owner.observe_retirement(actor)
            server.validate_initial_image_memory_handoff(result['initial_image_memory_handoff'],
                result['external'], result['native']['initial_image_memory'], binding)
        # The initial carrier is consumed by the real loader before any guest
        # code. Successful registration plus the bounded source/ownership gate
        # is required in every case, including the two refused images.
        result['initial_descriptor_contract'] = True
        actor.kill_parent(); terminal = actor.finish(-signal.SIGKILL)
        if closed_stderr:
            result['actor_output_bytes'] = actor.output_bytes
        server.close_case_actor(result, actor)
        actor = None
        require(result['all_children_reaped'], 'initial Mach-O actor teardown failed')
        if replacement_owner is not None:
            replacement_close_attempted = True
            with server.cleanup_step(result):
                replacement_owner.close()
            require('cleanup_error' not in result, 'replacement owner teardown failed')
            validate_replacement_memory_transport(result['replacement_image_memory_transport'],
                result['external'], result['initial_image_memory_handoff'])
            if replacement:
                if refused:
                    validate_refused_exec_observation(result['native_exec_observation'], result['native'],
                        result['initial_image_memory_handoff'], result['replacement_image_memory_transport'],
                        result['replacement_standard_slots'])
                else:
                    validate_replacement_capture(result['native'], result['replacement_image_memory_transport'])
                    validate_replacement_standard_slots(result['replacement_standard_slots'], result['native'],
                        result['replacement_image_memory_transport'], result['external'], name=name)
                    validate_native_exec_observation(result['native_exec_observation'], result['native'],
                        result['initial_image_memory_handoff'], result['replacement_image_memory_transport'],
                        result['replacement_standard_slots'])
                    if returning:
                        validate_returning_exec_row(result)
        require(terminal['parent_reaped'] is True and terminal['launchd']['reaped'] is True and
            terminal['terminal_stdout_empty'] is True, 'initial native processes did not retire')
        stderr = terminal['stderr']
        if name in ('unsigned', 'tampered'):
            problem = 'is missing' if name == 'unsigned' else 'is not valid'
            require('refusing to run it: its code signature ' + problem in stderr,
                    'negative initial image did not report its signing refusal')
        require('FAIL initial Mach-O' not in stderr, 'native initial fixture reported a failure')
        if streams:
            validate_terminal_stderr(stderr, result['native']['startup_streams'])
        result['terminal'] = {'returncode': terminal['returncode'], 'stderr': reference(stderr.encode()),
                              'child_reaped': True, 'parent_reaped': True}
        inputs['selector']['after'] = startup.selector_observation(inputs['installed'] / 'selection.json')
        selector_row = {'name': 'normal', 'selector': inputs['selector'],
            'fixture': {'path': str(case_root)}, 'independently_selected_digest': inputs['image']['digest'],
            'installed_helper_sha256': inputs['helper_sha256'], 'command': command[:command.index('--initial-macho')]}
        startup.validate_selector(selector_row, invocation='--installed')
        result['selector'] = reference(encoded(selector_row)); result['selector_stable'] = True
        retired = startup.gc_observation(probe, inputs['repo'], inputs['image']['digest'], gc_parts, gc_images, retained=False)
        result['retired_gc'] = reference(encoded(retired))
        result.update(retired_generation_collected=True, remaining_generation_preserved=True)
        require(not list(inputs['target'].iterdir()) and not list((prefix / 'mount').iterdir()) and
            startup.namespace_identity('self') == namespace and Path('/proc/self/mountinfo').read_bytes() == outer and
            shared.identity(inputs['legacy_lower'].stat()) == lower_identity and not os.listdir(inputs['legacy_lower']),
            'initial launch changed the outer namespace or empty legacy lower')
        contract.verify_payload(binding, contract.PAYLOAD)
        result.update(namespace_retired=True, payload_unchanged=True, status='completed')
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, subprocess.SubprocessError) as error:
        result['error'] = type(error).__name__ + ': ' + str(error)
        if actor is not None:
            result['actor_diagnostics'] = actor.diagnostics(collect_stderr=True)
    finally:
        if selected_replacement_owner is not None:
            selected_replacement_owner.close()
        if selected_initial_owner is not None:
            selected_initial_owner.close()
        if selected_channels is not None:
            selected_channels.close()
        owners = (memory_owner, None if replacement_close_attempted else replacement_owner)
        cleanup = server.retire_case(result, actor, owners, prefix=prefix, prefix_pin=prefix_pin,
                                     case_root=case_root, pin=pin, uid=uid, gid=gid)
        if replacement_owner is not None:
            if replacement_owner.proof is not None:
                result['replacement_image_memory_transport'] = replacement_owner.proof
            if replacement and (replacement_owner.standard_slots is not None or
                                replacement_owner.confirmed_standard_slots is not None):
                result['replacement_standard_slots'] = {'admit': replacement_owner.standard_slots,
                    'confirm': replacement_owner.confirmed_standard_slots}
        if cleanup is not None:
            result['prefix_cleanup'] = reference(encoded(cleanup))
        # Cleanup already bounds and verifies this exact retired Server log.
        # Keep its excerpt for failed cases, including later cleanup failures.
        if result['status'] == 'failed' and cleanup is not None and cleanup['server_diagnostic'] is not None:
            result['server_diagnostic'] = cleanup['server_diagnostic']
        result['commands'] = reference(encoded(commands))
    return result


def validate_result(result, binding=None):
    streams = isinstance(result, dict) and 'startup_pipe_streams_qualified' in result
    files = isinstance(result, dict) and 'regular_file_read_qualified' in result
    directories = isinstance(result, dict) and 'directory_descriptions_qualified' in result
    enumeration = isinstance(result, dict) and 'directory_enumeration_qualified' in result
    pam_stat = isinstance(result, dict) and 'pam_stat_fixture_observed' in result
    paths = isinstance(result, dict) and 'path_queries_qualified' in result
    disk = isinstance(result, dict) and 'disk_image_parser_qualified' in result
    replacement = isinstance(result, dict) and 'ordinary_replacement_qualified' in result
    closed_stderr = isinstance(result, dict) and 'ordinary_replacement_closed_stderr_qualified' in result
    lifecycle = isinstance(result, dict) and 'ordinary_context_lifecycle_observed' in result
    destruction = isinstance(result, dict) and 'predecessor_native_destruction_observed' in result
    version = isinstance(result, dict) and 'sudo_version_refusal_observed' in result
    parser = isinstance(result, dict) and 'visudo_parser_observed' in result
    user = isinstance(result, dict) and 'ordinary_user_exec_observed' in result
    inverse = isinstance(result, dict) and 'ordinary_inverse_lifetime_observed' in result
    refusal = isinstance(result, dict) and 'ordinary_replacement_refusal_observed' in result
    returning = isinstance(result, dict) and 'ordinary_returning_exec_observed' in result
    selected = isinstance(result, dict) and 'selected_fork_observed' in result
    selected_child_exec = isinstance(result, dict) and 'selected_child_exec_observed' in result
    require(isinstance(result, dict) and set(result) == {'format', 'status', 'binding', 'case_count', 'cases',
        'initial_macho_joined', 'macho_initial_execution_qualified', *contract.FALSE_SCOPES} |
        ({'startup_pipe_streams_qualified'} if streams else set()) |
        ({'regular_file_read_qualified'} if files else set()) |
        ({'directory_descriptions_qualified'} if directories else set()) |
        ({'directory_enumeration_qualified'} if enumeration else set()) |
        ({'pam_stat_fixture_observed'} if pam_stat else set()) |
        ({'path_queries_qualified'} if paths else set()) |
        ({'disk_image_parser_qualified', 'disk_image_generation'} if disk else set()) |
        ({'ordinary_replacement_qualified'} if replacement else set()) |
        ({'ordinary_replacement_closed_stderr_qualified'} if closed_stderr else set()) |
        ({'ordinary_context_lifecycle_observed'} if lifecycle else set()) |
        ({'predecessor_native_destruction_observed'} if destruction else set()) |
        ({'ordinary_inverse_lifetime_observed'} if inverse else set()) |
        ({'sudo_version_refusal_observed'} if version else set()) |
        ({'visudo_parser_observed'} if parser else set()) |
        ({'ordinary_user_exec_observed'} if user else set()) |
        ({'ordinary_replacement_refusal_observed'} if refusal else set()) |
        ({'ordinary_returning_exec_observed'} if returning else set()) |
        ({'selected_fork_observed'} if selected else set()) |
        ({'selected_child_exec_observed'} if selected_child_exec else set()) and
        (not streams or result['startup_pipe_streams_qualified'] is True) and
        (not files or (streams and binding is not None and result['regular_file_read_qualified'] is True)) and
        (not directories or (files and binding is not None and result['directory_descriptions_qualified'] is True)) and
        (not enumeration or (directories and binding is not None and result['directory_enumeration_qualified'] is True)) and
        (not pam_stat or (enumeration and binding is not None and not any((paths, disk, replacement, selected)) and
                          result['pam_stat_fixture_observed'] is True)) and
        (not paths or (enumeration and binding is not None and result['path_queries_qualified'] is True)) and
        (not disk or (paths and binding is not None and not replacement and not selected and
                      result['disk_image_parser_qualified'] is True and result['disk_image_generation'] in ('a', 'b'))) and
        (not replacement or (paths and binding is not None and result['ordinary_replacement_qualified'] is True)) and
        (not version or (user and not parser and result['sudo_version_refusal_observed'] is True)) and
        (not parser or (user and result['visudo_parser_observed'] is True)) and
        (not user or (replacement and not any((closed_stderr, lifecycle, destruction, inverse, refusal, returning))
                      and result['ordinary_user_exec_observed'] is True)) and
        (not closed_stderr or (replacement and result['ordinary_replacement_closed_stderr_qualified'] is True)) and
        (not lifecycle or (closed_stderr and result['ordinary_context_lifecycle_observed'] is True)) and
        (not destruction or (lifecycle and result['predecessor_native_destruction_observed'] is True)) and
        (not inverse or (replacement and not closed_stderr and not lifecycle and not destruction and
                         result['ordinary_inverse_lifetime_observed'] is True)) and
        (not refusal or (replacement and not closed_stderr and not lifecycle and not destruction and not inverse and
                         result['ordinary_replacement_refusal_observed'] is True)) and
        (not returning or (replacement and not closed_stderr and not lifecycle and not destruction and not inverse and
                           not refusal and result['ordinary_returning_exec_observed'] is True)) and
        (not selected_child_exec or (selected and result['selected_child_exec_observed'] is True)) and
        type(result['format']) is int and result['format'] == (23 if pam_stat else 22 if disk else 20 if selected_child_exec else 19 if selected else 18 if version else 21 if parser else 16 if user else 15 if returning else 14 if refusal else 13 if inverse else 12 if destruction else 11 if lifecycle else 10 if closed_stderr else 9 if replacement else 7 if paths else 6 if enumeration else 5 if directories else 4 if files else 3 if streams else 2) and result['status'] == 'completed' and
        type(result['case_count']) is int and result['case_count'] == (5 if closed_stderr or refusal or returning or parser else 4 if replacement else 3) and
        result['initial_macho_joined'] is True and result['macho_initial_execution_qualified'] is True and
        all(result[key] is False for key in contract.FALSE_SCOPES), 'initial Mach-O qualification is incomplete or widened')
    contract.validate_reference(result['binding'], contract.MAX_RECEIPT)
    if binding is not None:
        contract.validate_binding(binding)
        require(result['binding'] == reference(encoded(binding)) and
                streams is binding.get('startup_pipe_streams', False) and
                files is binding.get('regular_file_read', False) and
                directories is binding.get('directory_descriptions', False) and
                enumeration is binding.get('directory_enumeration', False) and
                pam_stat is binding.get('pam_stat_fixture', False) and
                paths is binding.get('path_queries', False) and
                (result.get('disk_image_generation') == binding.get('disk_image_generation')) and
                disk is ('disk_image_generation' in binding) and
                replacement is binding.get('ordinary_replacement', False) and
                closed_stderr is binding.get('ordinary_replacement_closed_stderr', False) and
                lifecycle is binding.get('ordinary_context_lifecycle', False) and
                version is binding.get('sudo_version', False) and
                parser is binding.get('visudo_parser', False) and
                user is binding.get('ordinary_user_exec', False) and
                destruction is binding.get('predecessor_native_destruction', False) and
                inverse is binding.get('ordinary_inverse_lifetime', False) and
                refusal is binding.get('ordinary_replacement_refusal', False) and
                returning is binding.get('ordinary_returning_exec', False) and
                selected is binding.get('selected_fork', False) and
                selected_child_exec is binding.get('selected_child_exec', False),
                'initial execution does not join bound payload or startup-stream profile')
    names = list(contract.CASES) + (list(contract.PARSER_CASES) if parser else [contract.SUDO_CASE if version else
                                    contract.USER_EXEC_CASE if user else
                                    contract.INVERSE_LIFETIME_CASE if inverse else contract.REPLACEMENT_CASE] if replacement else []) + (
        [contract.CLOSED_STDERR_CASE] if closed_stderr else []) + ([contract.REFUSAL_CASE] if refusal else []) + (
        [contract.RETURNING_EXEC_CASE] if returning else [])
    require(isinstance(result['cases'], list) and [row.get('name') for row in result['cases']] == names,
        'initial positive/negative execution cases differ')
    for row in result['cases']:
        ordinary = row.get('name') in contract.ORDINARY_CASES
        refused = row.get('name') == contract.REFUSAL_CASE
        returned = row.get('name') == contract.RETURNING_EXEC_CASE
        replacement_memory = isinstance(row, dict) and 'replacement_image_memory_transport' in row
        require(not replacement_memory or files, 'replacement transport has no initial memory profile')
        require(not ordinary or replacement_memory, 'ordinary replacement has no capture transport')
        require(isinstance(row, dict) and set(row) == {'name', 'status', 'image', *CASE_TRUE,
            'command', 'commands', 'external', 'live_gc', 'native', 'policy_output', 'memory_output', 'stat_output', 'terminal',
            'selector', 'retired_gc', 'prefix_cleanup'} | ({'stream_output'} if streams else set()) |
            ({'file_output', 'initial_image_memory_handoff'} if files else set()) |
            ({'directory_output'} if directories else set()) |
            ({'enumeration_output'} if enumeration else set()) |
            ({'pam_stat_output'} if pam_stat else set()) |
            ({'path_query_output'} if paths else set()) |
            ({'disk_image_generation', 'disk_output'} if disk else set()) |
            ({'replacement_image_memory_transport'} if replacement_memory else set()) |
            ({'replacement_image', 'replacement_output', 'replacement_standard_slots', 'native_exec_observation'} if ordinary else set()) |
            ({'native_exec_return_observation', 'returning_exec_controls'} if returned else set()) |
            ({'selected_fork_output'} if selected and row.get('name') == 'signed' else set()) |
            ({'selected_child_exec_output', 'selected_child_release', 'selected_child_replacement_transport',
              'selected_child_native_exec_observation'} if selected_child_exec and row.get('name') == 'signed' else set()) |
            ({'actor_output_bytes'} if row.get('name') == contract.CLOSED_STDERR_CASE else set()) and row['status'] == 'completed' and
            all(row[key] is True for key in CASE_TRUE), 'initial execution case or cleanup incomplete')
        if disk:
            require(row['disk_image_generation'] == result['disk_image_generation'],
                    'initial execution used another disk generation')
        if selected and row['name'] == 'signed':
            require(row['selected_fork_output'] == ('MACH_SELECTED_CHILD_EXEC_DONE child=1 cwd=1 offset=1 metadata=1'
                    if selected_child_exec else 'MACH_SELECTED_FORK_DONE child=1 cwd=1 offset=1 metadata=1'),
                    'selected child receipt does not match the bound guest result')
            if selected_child_exec:
                transport = row['selected_child_replacement_transport']
                capture = transport['last_capture']
                observation = row['selected_child_native_exec_observation']
                release = row['selected_child_release']
                require(row['selected_child_exec_output'] == [
                    'MACH_SELECTED_CHILD_EXEC_READY cwd=1 offset=1 metadata=1',
                    'MACH_SELECTED_CHILD_EXEC_POST same_pid=1 argv=1 environment=1 ids=1 groups=0 tainted=1 streams=1'] and
                    transport['format'] == 2 and transport['scope'] == 'replacement-selected-image' and
                    transport['capture_count'] == 1 and transport['actor_channel_eof'] is True and
                    transport['supervisor_source_retired'] is True and
                    transport['supervisor_channel_retired'] is True and
                    release == {'child_pid': transport['child_pid'],
                                'process_identity': transport['process_identity'],
                                'signal': 'SIGUSR1', 'pidfd_bound': True, 'sent': True} and
                    capture['format'] == 2 and capture['child_pid'] == transport['child_pid'] and
                    capture['process_identity'] == transport['process_identity'] and
                    capture['image_sequence'] == 1 and capture['one_response_sent'] is True and
                    observation['child_pid'] == transport['child_pid'] and
                    observation['scope'] == 'selected-fork-native-exec' and
                    len(observation['captures']) == len(observation['samples']) == 2 and
                    observation['captures'][0]['origin'] == 'fork' and
                    observation['captures'][0]['generation'] is None and
                    observation['captures'][1]['generation'] == len(observation['events']) > 0 and
                    observation['detach'] is not None and observation['signal_mask_restored'] is True,
                    'selected child replacement evidence is incomplete')
        if ordinary:
            if refused:
                validate_native_refusal(row['native'], row['replacement_output'])
            else:
                validate_native_replacement(row['native'], row['replacement_output'], name=row['name'],
                                            ordinary_context_lifecycle=lifecycle,
                                            predecessor_native_destruction=destruction,
                                            ordinary_user_exec=user, visudo_parser=parser, sudo_version=version,
                                            ordinary_inverse_lifetime=inverse,
                                            ordinary_replacement_refusal=refusal,
                                            ordinary_returning_exec=returning)
            require(all(row[key] is None for key in ('policy_output', 'memory_output', 'stat_output',
                'stream_output', 'file_output', 'directory_output', 'enumeration_output', 'path_query_output')),
                'ordinary replacement reported unrelated initial guest controls')
            if row['name'] == contract.CLOSED_STDERR_CASE:
                require(type(row['actor_output_bytes']) is int and 0 < row['actor_output_bytes'] <= startup.MAX_OUTPUT,
                        'closed-stderr actor output exceeded its unchanged stream bound')
        else:
            validate_native(row['native'], row['name'], row['policy_output'], row['memory_output'], row['stat_output'],
                            startup_streams=streams, stream_output=row.get('stream_output'),
                            regular_file_read=files, file_output=row.get('file_output'),
                            directory_descriptions=directories, directory_output=row.get('directory_output'),
                            directory_enumeration=enumeration, enumeration_output=row.get('enumeration_output'),
                            path_queries=paths, path_query_output=row.get('path_query_output'),
                            selected_fork=selected and row['name'] == 'signed',
                            selected_child_exec=selected_child_exec and row['name'] == 'signed',
                            disk_generation=result.get('disk_image_generation'), disk_output=row.get('disk_output'),
                            pam_stat_fixture=pam_stat, pam_stat_output=row.get('pam_stat_output'))
        validate_external(row['external'], startup_streams=streams, regular_file_read=files,
                          replacement_memory=replacement_memory, startup_null=ordinary,
                          selected_fork=selected and row['name'] == 'signed')
        if files:
            server.validate_initial_image_memory_handoff(row['initial_image_memory_handoff'], row['external'],
                                                         row['native']['initial_image_memory'], binding)
        if replacement_memory:
            validate_replacement_memory_transport(row['replacement_image_memory_transport'], row['external'],
                                                 row['initial_image_memory_handoff'])
            if ordinary:
                if refused:
                    validate_refused_exec_observation(row['native_exec_observation'], row['native'],
                        row['initial_image_memory_handoff'], row['replacement_image_memory_transport'],
                        row['replacement_standard_slots'])
                else:
                    validate_replacement_capture(row['native'], row['replacement_image_memory_transport'])
                    validate_replacement_standard_slots(row['replacement_standard_slots'], row['native'],
                        row['replacement_image_memory_transport'], row['external'], name=row['name'])
                    validate_native_exec_observation(row['native_exec_observation'], row['native'],
                        row['initial_image_memory_handoff'], row['replacement_image_memory_transport'],
                        row['replacement_standard_slots'])
                    if returned:
                        validate_returning_exec_row(row)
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
            require(row['image'] == binding['images']['signed' if ordinary else row['name']],
                    'executed initial image does not join core build')
            if ordinary:
                require(row['replacement_image'] == binding['images'][contract.REPLACEMENT_IMAGE],
                        'executed replacement image does not join core build')
    require(len(encoded(result)) <= (MAX_CLOSED_STDERR_RESULT if closed_stderr or refusal or returning or parser else
                                    MAX_REPLACEMENT_RESULT if replacement else MAX_RESULT),
            'initial execution receipt exceeds bounded transport profile')
    return result


def _bound_returning_excerpts(result):
    """Share the remaining failed format-15 export space among diagnostic previews."""
    excess = len(encoded(result)) - MAX_CLOSED_STDERR_RESULT
    if excess <= 0:
        return

    empty = len(encoded(''))

    def cost(text):
        # Account for canonical JSON escapes, excluding quotes and the final LF.
        return len(encoded(text)) - empty

    previews = []
    for row in result['cases']:
        if row['status'] != 'failed':
            continue
        actor = row.get('actor_diagnostics', {})
        for item in (actor.get('stderr'), actor.get('pending_stdout'), actor.get('last_record'),
                     row.get('server_diagnostic')):
            if item and item.get('text'):
                previews.append((cost(item['text']), item))

    # Keep small previews whole first. Preserve every full byte count and
    # digest. If structured evidence alone is too large, export still fails.
    remaining = max(0, sum(size for size, _ in previews) - excess)
    previews.sort(key=lambda pair: pair[0])
    for index, (size, item) in enumerate(previews):
        share = remaining // (len(previews) - index)
        if size > share:
            text = item['text']
            low, high = 0, len(text)
            while low < high:
                mid = (low + high + 1) // 2
                if cost(text[:mid]) <= share:
                    low = mid
                else:
                    high = mid - 1
            item.update(text=text[:low], truncated=True)
            size = cost(item['text'])
        remaining -= size


def run_cases(root, fixture, uid, gid, *, memory_proc_root=None, ordinary_replacement=False,
              ordinary_replacement_closed_stderr=False, ordinary_context_lifecycle=False,
              ordinary_inverse_lifetime=False, ordinary_replacement_refusal=False, ordinary_returning_exec=False):
    binding = contract.validate_binding(fixture['initial_macho'])
    selected_fork = binding.get('selected_fork', False)
    selected_child_exec = binding.get('selected_child_exec', False)
    disk_generation = binding.get('disk_image_generation')
    require(type(ordinary_replacement) is bool and ordinary_replacement is binding.get('ordinary_replacement', False),
            'ordinary replacement must be explicitly selected by its bound authority profile')
    require(type(ordinary_replacement_closed_stderr) is bool and
            ordinary_replacement_closed_stderr is binding.get('ordinary_replacement_closed_stderr', False) and
            (not ordinary_replacement_closed_stderr or ordinary_replacement),
            'closed stderr must be explicitly selected by its bound authority profile')
    require(type(ordinary_context_lifecycle) is bool and
            ordinary_context_lifecycle is binding.get('ordinary_context_lifecycle', False) and
            (not ordinary_context_lifecycle or ordinary_replacement_closed_stderr),
            'owned context lifecycle must be explicitly selected by its bound authority profile')
    require(type(ordinary_inverse_lifetime) is bool and
            ordinary_inverse_lifetime is binding.get('ordinary_inverse_lifetime', False) and
            (not ordinary_inverse_lifetime or (ordinary_replacement and not ordinary_replacement_closed_stderr and
                                               not ordinary_context_lifecycle)),
            'inverse lifetime must be explicitly selected by its separate bound authority profile')
    require(type(ordinary_replacement_refusal) is bool and
            ordinary_replacement_refusal is binding.get('ordinary_replacement_refusal', False) and
            (not ordinary_replacement_refusal or (ordinary_replacement and not ordinary_replacement_closed_stderr and
                                                not ordinary_context_lifecycle and not ordinary_inverse_lifetime)),
            'replacement refusal must be explicitly selected by its separate bound authority profile')
    require(type(ordinary_returning_exec) is bool and
            ordinary_returning_exec is binding.get('ordinary_returning_exec', False) and
            (not ordinary_returning_exec or (ordinary_replacement and not ordinary_replacement_closed_stderr and
                not ordinary_context_lifecycle and not ordinary_inverse_lifetime and not ordinary_replacement_refusal)),
            'returning exec must be explicitly selected by its separate bound authority profile')
    version = binding.get('sudo_version', False)
    parser = binding.get('visudo_parser', False)
    user = binding.get('ordinary_user_exec', False)
    require(not user or (ordinary_replacement and not any((ordinary_replacement_closed_stderr,
            ordinary_context_lifecycle, ordinary_inverse_lifetime, ordinary_replacement_refusal, ordinary_returning_exec))),
            'ordinary user exec requires a separate replacement profile')
    rows = [run_case(Path(root), fixture, uid, gid, name, memory_proc_root=memory_proc_root,
                     replacement_memory=name == 'signed' and selected_fork,
                     selected_fork_channels=name == 'signed' and binding.get('selected_fork', False))
            for name in contract.CASES]
    if parser:
        for name in contract.PARSER_CASES:
            rows.append(run_case(Path(root), fixture, uid, gid, name,
                                 memory_proc_root=memory_proc_root, replacement_memory=True))
    elif ordinary_replacement:
        rows.append(run_case(Path(root), fixture, uid, gid,
                             contract.SUDO_CASE if version else
                             contract.USER_EXEC_CASE if user else
                             contract.INVERSE_LIFETIME_CASE if ordinary_inverse_lifetime else contract.REPLACEMENT_CASE,
                             memory_proc_root=memory_proc_root, replacement_memory=True))
    if ordinary_replacement_closed_stderr:
        rows.append(run_case(Path(root), fixture, uid, gid, contract.CLOSED_STDERR_CASE,
                             memory_proc_root=memory_proc_root, replacement_memory=True))
    if ordinary_replacement_refusal:
        rows.append(run_case(Path(root), fixture, uid, gid, contract.REFUSAL_CASE,
                             memory_proc_root=memory_proc_root, replacement_memory=True))
    if ordinary_returning_exec:
        rows.append(run_case(Path(root), fixture, uid, gid, contract.RETURNING_EXEC_CASE,
                             memory_proc_root=memory_proc_root, replacement_memory=True))
    passed = all(row['status'] == 'completed' and all(row[key] is True for key in CASE_TRUE) for row in rows)
    streams = binding.get('startup_pipe_streams', False)
    files = binding.get('regular_file_read', False)
    directories = binding.get('directory_descriptions', False)
    enumeration = binding.get('directory_enumeration', False)
    pam_stat = binding.get('pam_stat_fixture', False)
    paths = binding.get('path_queries', False)
    destruction = binding.get('predecessor_native_destruction', False)
    result = {'format': 23 if pam_stat else 22 if disk_generation is not None else 20 if selected_child_exec else 19 if selected_fork else 18 if version else 21 if parser else 16 if user else 15 if ordinary_returning_exec else 14 if ordinary_replacement_refusal else 13 if ordinary_inverse_lifetime else 12 if destruction else 11 if ordinary_context_lifecycle else 10 if ordinary_replacement_closed_stderr else 9 if ordinary_replacement else 7 if paths else 6 if enumeration else 5 if directories else 4 if files else 3 if streams else 2, 'status': 'completed' if passed else 'failed', 'binding': reference(encoded(binding)),
        'case_count': len(rows), 'cases': rows, 'initial_macho_joined': passed,
        'macho_initial_execution_qualified': passed, **{key: False for key in contract.FALSE_SCOPES}}
    if streams:
        result['startup_pipe_streams_qualified'] = passed
    if files:
        result['regular_file_read_qualified'] = passed
    if directories:
        result['directory_descriptions_qualified'] = passed
    if enumeration:
        result['directory_enumeration_qualified'] = passed
    if pam_stat:
        result['pam_stat_fixture_observed'] = passed
    if paths:
        result['path_queries_qualified'] = passed
    if disk_generation is not None:
        result.update(disk_image_parser_qualified=passed, disk_image_generation=disk_generation)
    if ordinary_replacement:
        result['ordinary_replacement_qualified'] = passed
    if ordinary_replacement_closed_stderr:
        result['ordinary_replacement_closed_stderr_qualified'] = passed
    if ordinary_context_lifecycle:
        result['ordinary_context_lifecycle_observed'] = passed
    if destruction:
        result['predecessor_native_destruction_observed'] = passed
    if version:
        result['sudo_version_refusal_observed'] = passed
    if parser:
        result['visudo_parser_observed'] = passed
    if user:
        result['ordinary_user_exec_observed'] = passed
    if ordinary_inverse_lifetime:
        result['ordinary_inverse_lifetime_observed'] = passed
    if ordinary_replacement_refusal:
        result['ordinary_replacement_refusal_observed'] = passed
    if ordinary_returning_exec:
        result['ordinary_returning_exec_observed'] = passed
    if selected_fork:
        result['selected_fork_observed'] = passed
    if selected_child_exec:
        result['selected_child_exec_observed'] = passed
    if passed:
        validate_result(result, binding)
    elif ordinary_returning_exec:
        _bound_returning_excerpts(result)
    return result
