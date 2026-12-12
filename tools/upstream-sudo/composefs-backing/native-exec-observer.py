#!/usr/bin/env python3
"""Owned Linux exec stops for the bounded ordinary fixture only.

The retained supervisor owns one tracee, on one native thread. Kernel exec
events gate memory capture; interrupted stops bound individual samples. This
does not prove continuous descriptor stability or retire Mach observers.

Contracts: https://man7.org/linux/man-pages/man2/ptrace.2.html and
https://man7.org/linux/man-pages/man2/signalfd.2.html. No tracee memory or
registers are read or changed. Signal-delivery stops preserve their signal;
group stops stay in PTRACE_LISTEN until an external continuation.
"""
from collections import namedtuple
from contextlib import contextmanager
import copy
import ctypes
import errno
import fcntl
import os
from pathlib import Path
import select
import signal
import struct
import threading
import time


# Linux UAPI ptrace requests/options and wait flags.
CONT, GETEVENTMSG, GETSIGINFO, DETACH = 7, 0x4201, 0x4202, 17
SEIZE, INTERRUPT, LISTEN = 0x4206, 0x4207, 0x4208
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
                 source_identity, source_executable, *, terminal_refusal=False):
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
        try:
            require(type(terminal_refusal) is bool, 'native terminal refusal selection must be boolean')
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
            self._ptrace(SEIZE, TRACEEXEC | EXITKILL)
            self._attached, self._state = True, 'running'
        except BaseException:
            self.close()
            raise

    def _thread(self):
        require(os.getpid() == self.tracer_pid and threading.get_native_id() == self.tracer_tid,
                'native observer operation left its attaching native thread')

    def _ptrace(self, operation, value=0):
        self._thread()
        argument = ctypes.c_void_p(value) if isinstance(value, int) else ctypes.cast(value, ctypes.c_void_p)
        if _LIBC.ptrace(operation, self.child_pid, None, argument) == -1:
            raise OSError(ctypes.get_errno(), 'native observer ptrace operation ' + str(operation))

    def _dead(self):
        return self._pidfd < 0 or bool(select.select([self._pidfd], [], [], 0)[0])

    def fileno(self):
        return self._signal_fd

    @property
    def active(self):
        return self._attached and self._signal_fd >= 0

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
        self._ptrace(CONT, delivered_signal)
        self._state, self._held = 'running', False

    def _status(self, status, holding):
        if os.WIFEXITED(status) or os.WIFSIGNALED(status):
            self._attached, self._state = False, 'exited'
            if not self._terminal_refusal:
                raise RuntimeError('native observed child exited before owned detach')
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
        if event == EVENT_EXEC:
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

    def dispatch(self, actor=None, *, holding=False, deadline=None):
        self._thread()
        try:
            self._drain_signal_fd()
            for unused in range(64):
                if not self._attached or self._held:
                    break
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
            self._last_error = str(error)[:240]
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
                ready = select.select([self._signal_fd, self._pidfd], [], [], remaining)[0]
                require(ready, 'native sample stop deadline expired')
            require(self._events, 'native sample has no successful exec event')
            generation = self._events[-1].generation
            require(expected_generation is None or generation == expected_generation,
                    'native sample crossed a different exec generation')
            self._source()
            yield generation
        finally:
            if self._attached and self._held:
                self._resume()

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
            require(not self._group_stop, 'native Confirm cannot detach an uncontinued group stop')
            self._ptrace(DETACH)
            self._attached, self._held, self._state = False, False, 'detached'
            self._detach = {'child_pid': self.child_pid, 'generation': generation,
                            'phase': 3, 'wait_status': self._held_status, 'result': 0}
            self._retire_signals()

    def _retire_signals(self):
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
            outcome = {'format': 1, 'scope': 'ordinary-fixture-native-exec'}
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
        return {'state': self._state, 'attached': self._attached, 'events': len(self._events),
                'captures': len(self._captures), 'samples': len(self._samples),
                'last_capture_generation': self._last_capture, 'group_stopped': self._group_stop,
                'interrupt_pending': self._interrupt_pending, 'interrupt_issued': self._interrupt_issued,
                'signal_mask_restored': self._mask_restored, 'last_error': self._last_error,
                'terminal_refusal': self._terminal_refusal, 'terminal_observed': self._terminal is not None,
                'abort_cleanup': self._abort_cleanup}

    def close(self):
        self._thread()
        try:
            if self._attached:
                self._abort_cleanup = True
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
