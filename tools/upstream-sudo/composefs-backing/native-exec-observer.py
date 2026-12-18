#!/usr/bin/env python3
"""Owned Linux exec stops for the bounded ordinary fixture only.

The retained supervisor owns one tracee, on one native thread. Kernel exec
events gate memory capture; interrupted stops bound individual samples. This
does not prove continuous descriptor stability or retire Mach observers.

Contracts: https://man7.org/linux/man-pages/man2/ptrace.2.html,
https://man7.org/linux/man-pages/man2/signalfd.2.html and
https://man7.org/linux/man-pages/man2/timerfd_create.2.html. No GET/SETREGS,
tracee memory access, argument dereference or tracee writes are used. The
optional syscall window decodes only syscall-info op/ABI/number/return fields,
not its IP, SP or argument fields. Signal-delivery stops preserve their signal;
group stops stay in PTRACE_LISTEN until an external continuation.
"""
from collections import namedtuple
from contextlib import contextmanager
import copy
import ctypes
import errno
import fcntl
import math
import os
from pathlib import Path
import select
import signal
import struct
import sys
import threading
import time


# Linux UAPI ptrace requests/options and wait flags.
CONT, GETEVENTMSG, GETSIGINFO, DETACH = 7, 0x4201, 0x4202, 17
SEIZE, INTERRUPT, LISTEN = 0x4206, 0x4207, 0x4208
SYSCALL, GET_SYSCALL_INFO, TRACESYSGOOD = 24, 0x420e, 1
SYSCALL_ENTRY, SYSCALL_EXIT, AUDIT_X86_64, EXECVE_X86_64 = 1, 2, 0xc000003e, 59
MAX_RETURN_STOPS, MAX_RETURN_SECONDS = 128, 5
TRACEEXEC, EXITKILL, EVENT_EXEC, EVENT_STOP, WALL = 0x10, 0x100000, 4, 128, 0x40000000
STOP_SIGNALS = {signal.SIGSTOP, signal.SIGTSTP, signal.SIGTTIN, signal.SIGTTOU}
MAX_EVENTS = 18  # Initial/replacement exec plus each loader's eight layout retries.
_LIBC = ctypes.CDLL(None, use_errno=True)
_LIBC.ptrace.restype = ctypes.c_long
_LIBC.ptrace.argtypes = [ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p]
_LIBC.signalfd.restype = ctypes.c_int
_LIBC.signalfd.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
_LIBC.sigemptyset.argtypes = [ctypes.c_void_p]
_LIBC.sigaddset.argtypes = [ctypes.c_void_p, ctypes.c_int]
_Event = namedtuple('_Event', 'generation child_pid former_tid wait_status')


def require(value, message):
    if not value:
        raise RuntimeError(message)


class NativeExecObserver:
    """One original child, original pidfd and retained loader validator.

    validate_image runs only while our ptrace stop is held and returns the
    existing source owner's outer actor/child IDs. All ptrace and wait calls
    stay on the attaching native thread. Abort kills only our still-owned
    fixture child; it never detaches a tracer we did not install.
    The separate terminal_refusal mode accepts only an observed normal exit
    after a fresh replacement exec, with no replacement capture or samples.
    """
    def __init__(self, child_pid, child_pidfd, actor_pid, validate_image,
                 source_identity, source_executable, *, terminal_refusal=False,
                 observe_exec_returns=False):
        self.child_pid, self.actor_pid = child_pid, actor_pid
        self.tracer_pid, self.tracer_tid = os.getpid(), threading.get_native_id()
        self.source_identity = tuple(source_identity)
        self.source_executable = copy.deepcopy(source_executable)
        self._validate_image = validate_image
        self._pidfd = self._signal_fd = -1
        self._old_mask = None
        self._mask_restored = False
        self._attached = self._interrupt_pending = self._held = self._group_stop = False
        self._interrupt_issued = False
        self._state = 'unattached'
        self._events, self._captures, self._samples = [], [], []
        self._last_capture = 0
        self._outer_ids = None
        self._detach = None
        self._terminal_refusal = terminal_refusal
        self._terminal = None
        self._abort_cleanup = False
        self._held_status = None
        self._last_error = None
        self._observe_exec_returns = observe_exec_returns
        self._return_state, self._return_window = 'idle', None
        self._return_pending = None
        self._return_synchronizing = False
        self._return_timer = -1
        self._return_wake = None
        try:
            require(type(terminal_refusal) is bool, 'native terminal refusal selection must be boolean')
            require(type(observe_exec_returns) is bool and not (observe_exec_returns and terminal_refusal),
                    'native exec return observation requires its separate boolean selection')
            if observe_exec_returns:
                require(os.uname().machine == 'x86_64' and sys.byteorder == 'little' and
                        ctypes.sizeof(ctypes.c_void_p) == ctypes.sizeof(ctypes.c_long) == 8,
                        'native exec return observation requires native x86_64')
            require(type(child_pid) is int and child_pid > 0 and child_pid != self.tracer_pid,
                    'native observer requires a distinct selected child')
            require(self.tracer_tid == self.tracer_pid and
                    len(list(Path('/proc/self/task').iterdir())) == 1,
                    'native observer requires its single native supervisor thread')
            require(signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL,
                    'native observer will not replace an existing SIGCHLD handler')
            current_mask = signal.pthread_sigmask(signal.SIG_BLOCK, set())
            require(signal.SIGCHLD not in current_mask,
                    'native observer will not share another SIGCHLD mask owner')
            self._pidfd = fcntl.fcntl(child_pidfd, fcntl.F_DUPFD_CLOEXEC, 3)
            info = dict(line.split(':', 1) for line in
                        Path('/proc/self/fdinfo', str(self._pidfd)).read_text().splitlines() if ':' in line)
            require(int(info.get('Pid', '-1')) == child_pid and not self._dead(),
                    'native observer pidfd differs from its live selected child')
            self._old_mask = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGCHLD})
            mask = (ctypes.c_ulong * (128 // ctypes.sizeof(ctypes.c_ulong)))()
            require(_LIBC.sigemptyset(ctypes.byref(mask)) == 0 and
                    _LIBC.sigaddset(ctypes.byref(mask), signal.SIGCHLD) == 0,
                    'native observer signal set construction failed')
            self._signal_fd = _LIBC.signalfd(-1, ctypes.byref(mask), os.O_CLOEXEC | os.O_NONBLOCK)
            if self._signal_fd < 0:
                raise OSError(ctypes.get_errno(), 'native observer signalfd')
            if observe_exec_returns:
                self._open_return_deadline()
            self._ptrace(SEIZE, TRACEEXEC | EXITKILL | (TRACESYSGOOD if observe_exec_returns else 0))
            self._attached, self._state = True, 'running'
        except BaseException:
            self.close()
            raise

    def _thread(self):
        require(os.getpid() == self.tracer_pid and threading.get_native_id() == self.tracer_tid,
                'native observer operation left its attaching native thread')

    def _ptrace(self, operation, value=0, *, address=0):
        self._thread()
        argument = ctypes.c_void_p(value) if isinstance(value, int) else ctypes.cast(value, ctypes.c_void_p)
        result = _LIBC.ptrace(operation, self.child_pid, ctypes.c_void_p(address), argument)
        if result == -1:
            raise OSError(ctypes.get_errno(), 'native observer ptrace operation ' + str(operation))
        return result

    def _dead(self):
        return self._pidfd < 0 or bool(select.select([self._pidfd], [], [], 0)[0])

    def fileno(self):
        return self._return_wake.fileno() if self._return_wake is not None else self._signal_fd

    @property
    def active(self):
        return self._attached and self._signal_fd >= 0

    def _open_return_deadline(self):
        # A stopped or blocked child need not send another SIGCHLD. Give the
        # existing select-based service a deadline wake without changing its
        # signal handler or waiting for an unrelated tracee event.
        create = _LIBC.timerfd_create
        create.restype = ctypes.c_int
        create.argtypes = [ctypes.c_int, ctypes.c_int]
        self._return_settime = _LIBC.timerfd_settime
        self._return_settime.restype = ctypes.c_int
        self._return_settime.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p]
        self._return_timer = create(1, os.O_CLOEXEC | os.O_NONBLOCK)  # CLOCK_MONOTONIC
        if self._return_timer < 0:
            raise OSError(ctypes.get_errno(), 'native exec return timerfd')
        self._return_wake = select.epoll()
        self._return_wake.register(self._signal_fd, select.EPOLLIN)
        self._return_wake.register(self._return_timer, select.EPOLLIN)

    def _set_return_deadline(self, deadline_ns=0):
        # This optional mode requires the native x86_64 LP64 ABI above.
        # itimerspec is two timespec pairs: interval then absolute expiry.
        seconds, nanoseconds = divmod(deadline_ns, 1_000_000_000)
        timer = (ctypes.c_long * 4)(0, 0, seconds, nanoseconds)
        if self._return_settime(self._return_timer, 1, ctypes.byref(timer), None) < 0:
            raise OSError(ctypes.get_errno(), 'native exec return timerfd_settime')

    def _check_return_deadline(self):
        if self._return_state == 'armed' and time.monotonic_ns() >= self._return_window['deadline_ns']:
            self._return_state = 'failed'
            self._last_error = 'exec return window deadline expired'
            raise RuntimeError(self._last_error)

    def arm_exec_return(self, *, expected_generation, expected_errno=errno.E2BIG,
                        seconds=MAX_RETURN_SECONDS, max_stops=MAX_RETURN_STOPS):
        """Arm once, while held, before the caller releases its causal gate.

        Only the first subsequent execve can supply this observation. This
        native prerequisite does not bind or manufacture a managed attempt.
        """
        self._thread()
        require(self._observe_exec_returns and self.active and self._held and
                not self._group_stop and not self._interrupt_pending and
                self._return_state == 'idle' and self._last_error is None and
                type(expected_generation) is int and expected_generation > 0 and
                expected_generation == len(self._events),
                'exec return arm requires its exact held generation')
        require(type(expected_errno) is int and expected_errno in errno.errorcode,
                'exec return arm requires a named native errno')
        require(type(seconds) in (int, float) and math.isfinite(seconds) and
                0 < seconds <= MAX_RETURN_SECONDS and type(max_stops) is int and
                0 < max_stops <= MAX_RETURN_STOPS,
                'exec return arm exceeds its time or stop bound')
        self._source()
        deadline = time.monotonic_ns() + int(seconds * 1_000_000_000)
        self._return_window = {'generation': expected_generation, 'expected_errno': expected_errno,
            'arm': {'wait_status': self._held_status, 'seconds': seconds, 'max_stops': max_stops},
            'deadline_ns': deadline, 'stops': 0, 'entry': None, 'exit': None,
            'initial_unpaired_exit': False}
        self._return_pending, self._return_synchronizing = None, True
        self._return_state = 'armed'
        self._set_return_deadline(deadline)

    def _syscall_info(self):
        # GET_SYSCALL_INFO returns the available byte count, not sizeof its
        # padded union. Check each complete UAPI variant before consuming it.
        # IP/SP and all six argument values are intentionally left undecoded.
        info = (ctypes.c_ubyte * 88)()
        count = self._ptrace(GET_SYSCALL_INFO, ctypes.byref(info), address=ctypes.sizeof(info))
        require(count >= 8, 'exec return syscall information is truncated')
        operation, architecture = info[0], struct.unpack_from('<I', info, 4)[0]
        require(architecture == AUDIT_X86_64, 'exec return syscall ABI differs')
        if operation == SYSCALL_ENTRY:
            require(count >= 80, 'exec return syscall entry information is truncated')
            number = struct.unpack_from('<Q', info, 24)[0]
            require(number < 0x40000000, 'exec return syscall ABI differs')  # Excludes x32.
            return operation, architecture, number
        require(operation == SYSCALL_EXIT and count >= 33,
                'exec return syscall exit information is absent or truncated')
        result, failed = struct.unpack_from('<q', info, 24)[0], info[32]
        require(failed in (0, 1), 'exec return syscall error discriminator differs')
        return operation, architecture, (result, bool(failed))

    def _syscall_status(self, status, holding, interrupted):
        require(self._return_state == 'armed', 'native syscall stop is outside its armed return window')
        window = self._return_window
        operation, architecture, value = self._syscall_info()
        self._check_return_deadline()
        if operation == SYSCALL_ENTRY:
            require(self._return_pending is None, 'exec return syscall entry/exit ordering differs')
            self._return_synchronizing = False
            self._return_pending = value
            if value == EXECVE_X86_64:
                require(window['entry'] is None, 'exec return window repeated its target entry')
                window['entry'] = {'wait_status': status, 'stop_index': window['stops'],
                                   'audit_arch': architecture, 'syscall_number': value}
        elif self._return_pending is None:
            # Arming can interrupt a syscall entered under CONT. Permit only
            # this first unpaired exit; it cannot become target evidence.
            require(self._return_synchronizing, 'exec return syscall entry/exit ordering differs')
            self._return_synchronizing = False
            window['initial_unpaired_exit'] = True
        else:
            number, self._return_pending = self._return_pending, None
            if number == EXECVE_X86_64:
                result, failed = value
                expected = window['expected_errno']
                if not failed or result != -expected:
                    observed = errno.errorcode.get(-result, 'unknown errno') if failed else 'no error'
                    raise RuntimeError(f'execve error return differs: expected {errno.errorcode[expected]}, '
                                       f'observed {observed}')
                window['exit'] = {'wait_status': status, 'stop_index': window['stops'],
                                  'audit_arch': architecture, 'return_value': result, 'is_error': failed}
                self._set_return_deadline()
                self._return_state = 'complete'
        # INTERRUPT may produce a genuine syscall exit instead of EVENT_STOP.
        # Process the exit first, preserving a real pair or rejecting a wrong
        # result/restart code, then hold that actual stop for the caller.
        if holding and interrupted:
            self._held, self._held_status, self._state = True, status, 'held'
        else:
            self._resume()

    def exec_return_receipt(self):
        self._thread()
        self._check_return_deadline()
        require(self._return_state == 'complete' and self._last_error is None and
                not self._abort_cleanup and (self.active or self._detach is not None),
                'no completed execve error-return pair')
        window = self._return_window
        return copy.deepcopy({'format': 1, 'scope': 'owned-native-execve-error-return',
            'actor_pid': self.actor_pid, 'child_pid': self.child_pid,
            'outer_actor_pid': self._outer_ids[0], 'outer_child_pid': self._outer_ids[1],
            'tracer_pid': self.tracer_pid, 'tracer_tid': self.tracer_tid,
            'source_identity': list(self.source_identity), 'source_executable': self.source_executable,
            'generation': window['generation'], 'audit_arch': AUDIT_X86_64,
            'syscall_number': EXECVE_X86_64, 'expected_errno': window['expected_errno'],
            'arm': window['arm'], 'entry': window['entry'], 'exit': window['exit'],
            'stops_observed': window['stops'], 'initial_unpaired_exit': window['initial_unpaired_exit'],
            'syscall_info_metadata_only': True, 'guest_transaction_qualified': False})

    def _drain_signal_fd(self):
        # Keep signal draining bounded too: another child may continuously
        # wake the shared SIGCHLD source, while only our exact child is waited.
        for unused in range(4):
            if self._signal_fd < 0:
                return
            try:
                raw = os.read(self._signal_fd, 128 * 16)
            except BlockingIOError:
                return
            except InterruptedError:
                continue
            require(raw and len(raw) % 128 == 0 and all(
                struct.unpack_from('=I', raw, offset)[0] == signal.SIGCHLD
                for offset in range(0, len(raw), 128)), 'native observer signal framing differs')

    def _source(self):
        outer = tuple(self._validate_image())
        require(len(outer) == 2 and all(type(item) is int and item > 0 for item in outer),
                'native observer source validator returned invalid outer identities')
        require(self._outer_ids in (None, outer), 'native observer outer identities changed')
        self._outer_ids = outer

    def _resume(self, delivered_signal=0):
        self._check_return_deadline()
        self._ptrace(SYSCALL if self._return_state == 'armed' else CONT, delivered_signal)
        self._state, self._held = 'running', False

    def _status(self, status, holding):
        if os.WIFEXITED(status) or os.WIFSIGNALED(status):
            self._attached, self._state = False, 'exited'
            if not self._terminal_refusal:
                raise RuntimeError('native observed child exited before owned detach: ' +
                                   str(os.waitstatus_to_exitcode(status)))
            # This distinct fixture mode observes the real terminal wait event.
            # Neither abort cleanup nor an incomplete capture can supply it.
            require(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 1 and
                    not holding and not self._held and not self._interrupt_pending and
                    not self._group_stop and not self._abort_cleanup and self._last_error is None,
                    'native refusal requires an unforced normal exit with status one')
            require(self._detach is None and not self._samples and len(self._captures) == 1 and
                    self._captures[0]['format'] == 1 and self._captures[0]['image_sequence'] == 0 and
                    self._last_capture == self._captures[0]['generation'] and
                    self._captures[0]['generation'] < len(self._events) <= MAX_EVENTS,
                    'native refusal lacks its initial capture and fresh uncaptured exec generation')
            self._terminal = {'child_pid': self.child_pid, 'generation': len(self._events),
                              'wait_status': status, 'exit_code': 1}
            self._retire_signals()
            return
        require(os.WIFSTOPPED(status), 'native observer received a non-stop status')
        event, stopped_signal = status >> 16, os.WSTOPSIG(status)
        interrupted = self._interrupt_pending
        self._interrupt_pending = False
        self._state = 'stopped'
        if self._return_state == 'armed':
            self._check_return_deadline()
            self._return_window['stops'] += 1
            require(self._return_window['stops'] <= self._return_window['arm']['max_stops'],
                    'exec return window stop bound exceeded')
            require(self._return_window['generation'] == len(self._events),
                    'exec return window generation changed')
        if event == EVENT_EXEC:
            require(self._return_state != 'armed', 'exec return window crossed a successful exec')
            require(stopped_signal == signal.SIGTRAP, 'native exec stop signal differs')
            former = ctypes.c_ulong()
            self._ptrace(GETEVENTMSG, ctypes.byref(former))
            require(former.value == self.child_pid, 'native observer supports only the original main thread')
            self._source()
            require(len(self._events) < MAX_EVENTS, 'native loader exec retry bound exceeded')
            self._events.append(_Event(len(self._events) + 1, self.child_pid, former.value, status))
            # INTERRUPT can coincide with another genuine ptrace stop. The
            # held status remains that actual event, never a fabricated STOP.
            if holding and interrupted:
                self._held, self._held_status, self._state = True, status, 'held'
            else:
                self._resume()
        elif event == 0 and stopped_signal == (signal.SIGTRAP | 0x80):
            self._syscall_status(status, holding, interrupted)
        elif event == EVENT_STOP:
            if stopped_signal in STOP_SIGNALS:
                self._group_stop = True
                self._ptrace(LISTEN)
                self._state = 'listening'
            elif stopped_signal == signal.SIGTRAP and self._group_stop:
                # PTRACE_LISTEN reports the external SIGCONT wakeup without
                # replacing the signal's later delivery stop.
                self._group_stop = False
                self._resume()
            elif stopped_signal == signal.SIGTRAP and self._interrupt_issued:
                # INTERRUPT may race an already-entered delivery/control
                # stop and produce EVENT_STOP only after that stop resumes.
                # Its lifetime is not a one-to-one request acknowledgment.
                # With no auto-child options, this exact child's kernel
                # control stop belongs to our earlier issued interrupts.
                self._held, self._held_status, self._state = True, status, 'held'
                if not holding:
                    self._resume()
            else:
                raise RuntimeError('native observer received an unexpected event stop: '
                    f'status={status:#x}, pending={interrupted}, '
                    f'issued={self._interrupt_issued}, group={self._group_stop}')
        else:
            require(event == 0, 'native observer received an unrequested event')
            info = (ctypes.c_byte * 128)()
            self._ptrace(GETSIGINFO, ctypes.byref(info))
            require(ctypes.c_int.from_buffer(info).value == stopped_signal,
                    'native signal-delivery stop has different siginfo')
            # No PTRACE_SETSIGINFO: the kernel retains the original payload.
            # In particular a userspace SIGTRAP remains an ordinary signal.
            if stopped_signal == signal.SIGCONT:
                self._group_stop = False
            self._resume(stopped_signal)

    def _record_failure(self, error):
        # A later dispatch can only report that the return observer has
        # already failed. Keep the first cause through unwinding and close.
        if not self._observe_exec_returns or self._last_error is None:
            self._last_error = str(error)[:240]
        if self._return_state == 'armed':
            self._return_state = 'failed'

    def dispatch(self, actor=None, *, holding=False, deadline=None):
        self._thread()
        try:
            if self._observe_exec_returns:
                require(self._last_error is None, 'native exec return observer already failed')
                self._check_return_deadline()
                if self._return_wake is not None:
                    self._return_wake.poll(0, 2)
            self._drain_signal_fd()
            for unused in range(64):
                if not self._attached or self._held:
                    break
                self._check_return_deadline()
                require(deadline is None or time.monotonic() < deadline,
                        'native sample stop deadline expired')
                try:
                    waited, status = os.waitpid(self.child_pid, os.WNOHANG | WALL)
                except InterruptedError:
                    continue
                require(waited in (0, self.child_pid), 'native observer waited for another child')
                if not waited:
                    break
                self._status(status, holding)
            return self.active
        except BaseException as error:
            self._record_failure(error)
            raise

    @contextmanager
    def held_sample(self, *, expected_generation=None, seconds=5):
        self._thread()
        require(self.active and not self._held, 'native sample has no running owned observer')
        deadline = time.monotonic() + seconds
        self.dispatch()
        try:
            while not self._held:
                require(time.monotonic() < deadline and not self._dead(),
                        'native sample stop timed out or child retired')
                if not self._interrupt_pending and not self._group_stop:
                    self._ptrace(INTERRUPT)
                    self._interrupt_issued = True
                    self._interrupt_pending = True
                self.dispatch(holding=True, deadline=deadline)
                if self._held:
                    break
                if not self._interrupt_pending and not self._group_stop:
                    # A competing stop need not be followed by another stop.
                    # Reacquire immediately; any delayed EVENT_STOP still
                    # belongs to our interrupt history, not an exec event.
                    continue
                remaining = deadline - time.monotonic()
                require(remaining > 0 and not self._dead(), 'native sample stop timed out or child retired')
                ready = select.select([self.fileno(), self._pidfd], [], [], remaining)[0]
                require(ready, 'native sample stop deadline expired')
            require(self._events, 'native sample has no successful exec event')
            generation = self._events[-1].generation
            require(expected_generation is None or generation == expected_generation,
                    'native sample crossed a different exec generation')
            self._source()
            yield generation
        except BaseException as error:
            if self._observe_exec_returns:
                self._record_failure(error)
            raise
        finally:
            if self._attached and self._held and (not self._observe_exec_returns or self._last_error is None):
                self._resume()

    def bind_fork_initial(self, proof, process_identity):
        """Join the completed fork handoff before release, without inventing an exec event."""
        self._thread()
        require(self._attached and self._state == 'running' and not self._events and
                not self._captures and not self._terminal_refusal and not self._observe_exec_returns,
                'fork handoff requires a fresh replacement observer')
        request = proof['request']
        memory = proof['memory_identity']
        require(proof['scope'] == 'selected-fork-initial-image' and proof['format'] == 1 and
                proof['actor_pid'] == self.actor_pid and proof['child_pid'] == self.child_pid and
                proof['source_identity'] == list(self.source_identity) and
                proof['source_executable'] == self.source_executable and
                type(process_identity) is int and 0 < process_identity < (1 << 64) - 1 and
                request == {'format': 1, 'child_pid': self.child_pid,
                            'process_identity': process_identity, 'image_sequence': 0} and
                proof['one_response_sent'] is True and proof['original_child_pidfd_bound'] is True and
                proof['supervisor_memory_retired'] is True and proof['actor_channel_eof'] is True and
                len(memory) == 2 and all(type(v) is int and v >= 0 for v in memory) and memory[1] > 0,
                'inherited image does not match the retained fork handoff')
        self._source()
        require(self._outer_ids == (proof['outer_actor_pid'], proof['outer_child_pid']),
                'fork handoff outer identities changed')
        self._captures.append({**request, 'origin': 'fork', 'generation': None,
                               'memory_identity': list(memory)})

    def begin_capture(self, binding):
        require(self._held and len(self._captures) < 2, 'native capture requires its held bounded scope')
        generation = self._events[-1].generation
        require(generation > self._last_capture, 'native capture requires a fresh kernel exec event')
        wanted_format = 1 if not self._captures else 2
        require(set(binding) == {'format', 'child_pid', 'process_identity', 'image_sequence'} and
                binding['format'] == wanted_format and binding['child_pid'] == self.child_pid and
                type(binding['process_identity']) is int and binding['process_identity'] > 0 and
                type(binding['image_sequence']) is int and
                (binding['image_sequence'] == 0 if wanted_format == 1 else binding['image_sequence'] > 0) and
                (not self._captures or binding['process_identity'] == self._captures[0]['process_identity']),
                'native capture binding differs from its initial/replacement scope')
        # Consume before opening memory. A failed operation is not resampled.
        self._last_capture = generation
        return {**binding, 'generation': generation}

    def finish_capture(self, reservation, memory_identity):
        require(self._held and reservation['generation'] == self._last_capture and
                len(self._captures) == reservation['format'] - 1,
                'native capture publication lost its held event')
        self._captures.append({**reservation, 'memory_identity': list(memory_identity)})

    def replacement_generation(self, binding):
        require(len(self._captures) == 2 and self._captures[-1]['format'] == 2,
                'native phase has no completed replacement capture')
        capture = self._captures[-1]
        require(all(binding[key] == capture[key] for key in
                    ('child_pid', 'process_identity', 'image_sequence')) and
                binding['attempt'] == capture['image_sequence'], 'native phase binding changed')
        return capture['generation']

    def finish_sample(self, binding):
        generation = self.replacement_generation(binding)
        require(self._held and self._events[-1].generation == generation and
                binding['phase'] == 2 + len(self._samples) and len(self._samples) < 2,
                'native phase is not its held Admit/Confirm sample')
        self._samples.append({**binding, 'generation': generation, 'wait_status': self._held_status})
        if binding['phase'] == 3:
            require(not self._observe_exec_returns or
                    (self._return_state not in ('armed', 'failed') and self._last_error is None),
                    'native Confirm cannot detach an incomplete exec return window')
            require(not self._group_stop, 'native Confirm cannot detach an uncontinued group stop')
            self._ptrace(DETACH)
            self._attached, self._held, self._state = False, False, 'detached'
            self._detach = {'child_pid': self.child_pid, 'generation': generation,
                            'phase': 3, 'wait_status': self._held_status, 'result': 0}
            self._retire_signals()

    def _retire_signals(self):
        if self._return_wake is not None:
            self._return_wake.close()
            self._return_wake = None
        if self._return_timer >= 0:
            os.close(self._return_timer)
            self._return_timer = -1
        if self._signal_fd >= 0:
            os.close(self._signal_fd)
            self._signal_fd = -1
        if self._old_mask is not None:
            signal.pthread_sigmask(signal.SIG_SETMASK, self._old_mask)
            self._mask_restored = signal.pthread_sigmask(signal.SIG_BLOCK, set()) == self._old_mask
            self._old_mask = None
            require(self._mask_restored, 'native observer failed to restore its original signal mask')

    def receipt(self):
        self._thread()
        if self._observe_exec_returns:
            self._check_return_deadline()
            require(self._return_state not in ('armed', 'failed') and self._last_error is None,
                    'native observer has an incomplete exec return window')
        if self._terminal_refusal:
            require(self._terminal is not None and self._state == 'exited' and self._mask_restored and
                    not self._attached and not self._held and not self._interrupt_pending and
                    not self._group_stop and not self._abort_cleanup and self._last_error is None and
                    self._detach is None and not self._samples and len(self._captures) == 1,
                    'native observer has no completed terminal refusal receipt')
            outcome = {'format': 2, 'scope': 'ordinary-fixture-native-exec-refusal',
                       'terminal': self._terminal, 'abort_cleanup': self._abort_cleanup}
        else:
            require(self._detach is not None and self._mask_restored and not self._attached and
                    len(self._captures) == len(self._samples) == 2,
                    'native observer has no completed detached receipt')
            outcome = {'format': 1, 'scope': 'selected-fork-native-exec' if
                       self._captures[0].get('origin') == 'fork' else 'ordinary-fixture-native-exec'}
        return copy.deepcopy({**outcome,
            'actor_pid': self.actor_pid, 'child_pid': self.child_pid,
            'outer_actor_pid': self._outer_ids[0], 'outer_child_pid': self._outer_ids[1],
            'tracer_pid': self.tracer_pid, 'tracer_tid': self.tracer_tid,
            'source_identity': list(self.source_identity), 'source_executable': self.source_executable,
            'events': [event._asdict() for event in self._events], 'captures': self._captures,
            'samples': self._samples, 'detach': self._detach, 'signal_mask_restored': self._mask_restored,
            'restricted_startup_qualified': False, 'continuous_quiescence_qualified': False,
            'mach_observer_retirement_qualified': False})

    def diagnostics(self):
        result = {'state': self._state, 'attached': self._attached, 'events': len(self._events),
                'captures': len(self._captures), 'samples': len(self._samples),
                'last_capture_generation': self._last_capture, 'group_stopped': self._group_stop,
                'interrupt_pending': self._interrupt_pending, 'interrupt_issued': self._interrupt_issued,
                'signal_mask_restored': self._mask_restored, 'last_error': self._last_error,
                'terminal_refusal': self._terminal_refusal, 'terminal_observed': self._terminal is not None,
                'abort_cleanup': self._abort_cleanup}
        if self._observe_exec_returns:
            result.update(exec_return_state=self._return_state,
                          exec_return_stops=self._return_window['stops'] if self._return_window else 0)
        return result

    def close(self):
        self._thread()
        try:
            if self._attached:
                self._abort_cleanup = True
                if self._return_state == 'armed':
                    self._return_state = 'failed'
                # An incomplete observation never produces a detached success.
                # Only this owned fixture target is terminated; Actor still
                # owns its surrounding instance and original-parent cleanup.
                try:
                    signal.pidfd_send_signal(self._pidfd, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                deadline = time.monotonic() + 5
                while self._attached and time.monotonic() < deadline:
                    try:
                        waited, status = os.waitpid(self.child_pid, os.WNOHANG | WALL)
                    except ChildProcessError:
                        require(self._dead(), 'native observer lost wait ownership of a still-live child')
                        self._attached = False
                        break
                    except InterruptedError:
                        continue
                    if waited and (os.WIFEXITED(status) or os.WIFSIGNALED(status)):
                        self._attached = False
                        break
                    select.select([self._pidfd], [], [], min(0.05, max(0, deadline - time.monotonic())))
                require(not self._attached, 'native observer owned child did not retire after abort')
                self._state = 'aborted'
        finally:
            self._retire_signals()
            if self._pidfd >= 0:
                os.close(self._pidfd)
                self._pidfd = -1
