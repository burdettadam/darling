#!/usr/bin/env python3
"""Owned-child Linux controls; no VM, guest or restricted qualification.

The authored child exercises documented exec/ptrace/signal behavior through
real kernel stops. No test supplies synthetic wait statuses to the observer.
"""
from contextlib import contextmanager
import ctypes
import errno
import hashlib
import importlib.util
import os
from pathlib import Path
import select
import signal
import subprocess
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest


HERE = Path(__file__).resolve().parent
NATIVE_SOURCE = Path(os.environ.get('NATIVE_EXEC_OBSERVER_SOURCE', HERE / 'native-exec-observer.py'))
spec = importlib.util.spec_from_file_location('tested_native_exec_observer', NATIVE_SOURCE)
native_exec = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native_exec)
spec = importlib.util.spec_from_file_location('tested_native_exec_startup', HERE / 'startup.py')
startup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(startup)

CHILD = r'''
#include <errno.h>
#include <signal.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
static void delivered(int sig, siginfo_t *info, void *context) {
    (void)context;
    const char value = sig == SIGTRAP ? 'T' :
        (info->si_code == SI_QUEUE && info->si_value.sival_int == 0x1357 ? 'S' : 'B');
    if (write(STDOUT_FILENO, &value, 1) != 1) _exit(80);
}
int main(int argc, char **argv) {
    struct sigaction action = {0};
    action.sa_sigaction = delivered;
    action.sa_flags = SA_SIGINFO | SA_RESTART;
    sigemptyset(&action.sa_mask);
    if (sigaction(SIGTRAP, &action, NULL) || sigaction(SIGUSR1, &action, NULL)) return 81;
    char output = argc == 1 ? 'R' : 'N';
    if (write(STDOUT_FILENO, &output, 1) != 1) return 82;
    char command;
    for (;;) {
        ssize_t count = read(STDIN_FILENO, &command, 1);
        if (count < 0 && errno == EINTR) continue;
        if (count != 1 || command == 'Q') return 0;
        if (command == 'X') return 1;
        if (command == 'E') {
            execl("/proc/self/exe", argv[0], "next", (char *)NULL);
            return 83;
        }
        if (command == 'B') {
            const long limit = sysconf(_SC_ARG_MAX);
            if (limit <= 0 || limit > 8 * 1024 * 1024) return 88;
            const size_t length = (size_t)limit + 1;
            char *argument = malloc(length + 1);
            if (!argument) return 89;
            memset(argument, 'x', length);
            argument[length] = '\0';
            char *arguments[] = {argv[0], argument, NULL};
            char *environment[] = {NULL};
            execve("/proc/self/exe", arguments, environment);
            const int failed = errno;
            free(argument);
            output = 'B';
            if (failed != E2BIG || write(STDOUT_FILENO, &output, 1) != 1) return 90;
        } else if (command == 'F') {
            execl("/path-that-does-not-exist/native-observer", "missing", (char *)NULL);
            output = 'F';
            if (errno != ENOENT || write(STDOUT_FILENO, &output, 1) != 1) return 84;
        } else if (command == 'T') {
            if (raise(SIGTRAP)) return 85;
        } else if (command == 'S') {
            union sigval value = {.sival_int = 0x1357};
            if (sigqueue(getpid(), SIGUSR1, value)) return 86;
        } else if (command == 'P') {
            if (write(STDOUT_FILENO, &command, 1) != 1) return 87;
        }
    }
}
'''


class Child:
    def __init__(self, executable, *, attach=True, terminal_refusal=False, observe_exec_returns=False,
                 arguments=()):
        self.process = subprocess.Popen([str(executable), *arguments], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
        self.pid = self.process.pid
        self.pidfd = os.pidfd_open(self.pid)
        self.observer = None
        self.terminal_refusal = terminal_refusal
        self.observe_exec_returns = observe_exec_returns
        self.mask = signal.pthread_sigmask(signal.SIG_BLOCK, set())
        self.source = executable.stat()
        self.reference = {'bytes': executable.stat().st_size,
                          'sha256': hashlib.sha256(executable.read_bytes()).hexdigest()}
        if not select.select([self.process.stdout], [], [], 5)[0] or os.read(self.process.stdout.fileno(), 1) != b'R':
            self.close()
            raise RuntimeError('authored child did not become ready')
        if attach:
            try:
                self.attach()
            except BaseException:
                self.close()
                raise

    def source_identity(self):
        return [self.source.st_dev, self.source.st_ino]

    def validate_image(self):
        actual = os.stat('/proc/' + str(self.pid) + '/exe')
        if (actual.st_dev, actual.st_ino) != tuple(self.source_identity()):
            raise RuntimeError('authored child source differs')
        return os.getpid(), self.pid

    def attach(self):
        options = {'terminal_refusal': True} if self.terminal_refusal else {}
        if self.observe_exec_returns:
            options['observe_exec_returns'] = True
        self.observer = native_exec.NativeExecObserver(self.pid, self.pidfd, os.getpid(),
            self.validate_image, self.source_identity(), self.reference, **options)
        self.actor = SimpleNamespace(_native_exec_observer=self.observer,
            _retire_native_exec_service=lambda: None)

    def command(self, command):
        os.write(self.process.stdin.fileno(), command)

    def output(self, expected, seconds=5, *, stream=None):
        stream = self.process.stdout if stream is None else stream
        ready = startup.wait_native_readable(self.actor, [stream, self.pidfd], seconds)
        if stream not in ready:
            raise RuntimeError(f'authored child output deadline or retirement awaiting {expected!r}')
        actual = os.read(stream.fileno(), len(expected))
        if actual != expected:
            raise RuntimeError(f'authored output differs: expected {expected!r}, received {actual!r}')

    def execute(self):
        self.command(b'E')
        self.output(b'N')

    def arm_exec_return(self, **bounds):
        with self.observer.held_sample(expected_generation=1):
            self.observer.arm_exec_return(expected_generation=1, expected_errno=errno.E2BIG, **bounds)

    def capture(self, version, sequence):
        binding = {'format': version, 'child_pid': self.pid,
                   'process_identity': 91, 'image_sequence': sequence}
        with self.observer.held_sample():
            reservation = self.observer.begin_capture(binding)
            descriptor = os.open('/proc/' + str(self.pid) + '/mem', os.O_WRONLY | os.O_CLOEXEC)
            try:
                identity = os.fstat(descriptor)
                self.observer.finish_capture(reservation, [identity.st_dev, identity.st_ino])
            finally:
                os.close(descriptor)

    def sample(self, phase, *, sequence=1):
        binding = {'phase': phase, 'child_pid': self.pid, 'process_identity': 91,
                   'image_sequence': sequence, 'attempt': sequence}
        generation = self.observer.replacement_generation(binding)
        with self.observer.held_sample(expected_generation=generation):
            os.stat('/proc/' + str(self.pid) + '/fd/0')
            self.observer.finish_sample(binding)

    def wait_group_stop(self):
        deadline = time.monotonic() + 5
        while not self.observer.diagnostics()['group_stopped']:
            self.observer.dispatch()
            if time.monotonic() >= deadline:
                raise RuntimeError('authored group stop did not reach LISTEN')
            select.select([self.observer.fileno()], [], [], 0.02)

    def wait_terminal(self):
        deadline = time.monotonic() + 5
        while self.observer.active:
            self.observer.dispatch()
            if not self.observer.active:
                break
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise RuntimeError('authored child terminal event deadline expired')
            select.select([self.observer.fileno(), self.pidfd], [], [], remaining)

    def close(self):
        try:
            if self.observer is not None:
                self.observer.close()
        finally:
            try:
                if not select.select([self.pidfd], [], [], 0)[0]:
                    try:
                        signal.pidfd_send_signal(self.pidfd, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                self.process.wait(timeout=5)
            finally:
                os.close(self.pidfd)
                for stream in (self.process.stdin, self.process.stdout, self.process.stderr):
                    stream.close()
            if signal.pthread_sigmask(signal.SIG_BLOCK, set()) != self.mask:
                raise RuntimeError('observer left a changed supervisor signal mask')


def observe_selected_retry(binary, *flags):
    """Join the selected host caller to an independent kernel return witness."""
    child = Child(binary, arguments=(binary.parent, '--observe-retry', *flags), observe_exec_returns=True)
    try:
        stages = child.process.stderr
        child.command(b'E')
        child.output(b'B', stream=stages)
        child.capture(1, 0)
        child.arm_exec_return()
        child.command(b'B')
        child.output(b'C', stream=stages)
        # The caller emits C only after checking cancellation and rollback.
        # No retry is allowed on a caller report alone.
        error = child.observer.exec_return_receipt()
        if (error['child_pid'] != child.pid or error['generation'] != 1 or
                error['source_identity'] != child.source_identity() or
                error['exit']['return_value'] != -errno.E2BIG or not error['exit']['is_error'] or
                child.observer.diagnostics()['events'] != 1):
            raise RuntimeError('selected caller lacks the original E2BIG return')
        child.command(b'R')
        child.output(b'D', stream=stages)
        child.capture(2, 2)
        child.sample(2, sequence=2)
        child.sample(3, sequence=2)
        receipt = child.observer.receipt()
        if ([row['generation'] for row in receipt['events']] != [1, 2] or
                receipt['detach']['generation'] != 2 or
                child.observer.exec_return_receipt() != error):
            raise RuntimeError('selected retry lost its return or fresh replacement')
        child.command(b'Q')
        results, errors = child.process.communicate(timeout=5)
        if child.process.returncode != 0 or errors:
            raise RuntimeError('selected replacement failed after observer detach')
        print(results.decode('utf-8'), end='')
        print('PASS selected kernel E2BIG, cancellation, fresh exec and owned detach',
              'stops=' + str(error['stops_observed']))
    finally:
        child.close()


class NativeExecControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='darling-native-exec-')
        root = Path(cls.temp.name)
        source = root / 'child.c'
        source.write_text(CHILD)
        cls.executable = root / 'child'
        subprocess.run([os.environ.get('CC', 'cc'), '-std=c11', '-D_GNU_SOURCE', '-Wall', '-Wextra',
            '-Werror', str(source), '-o', str(cls.executable)], check=True, capture_output=True)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    @contextmanager
    def child(self, **kwargs):
        child = Child(self.executable, **kwargs)
        try:
            yield child
        finally:
            child.close()

    def test_fork_handoff_precedes_first_observed_exec(self):
        with self.child() as child:
            memory = os.stat('/proc/' + str(child.pid) + '/mem')
            proof = {'scope': 'selected-fork-initial-image', 'format': 1,
                'child_pid': child.pid, 'actor_pid': os.getpid(),
                'outer_actor_pid': os.getpid(), 'outer_child_pid': child.pid,
                'source_identity': child.source_identity(), 'source_executable': child.reference,
                'request': {'format': 1, 'child_pid': child.pid,
                            'process_identity': 91, 'image_sequence': 0},
                'memory_identity': [memory.st_dev, memory.st_ino], 'one_response_sent': True,
                'original_child_pidfd_bound': True, 'supervisor_memory_retired': True,
                'actor_channel_eof': True}
            with self.assertRaises(RuntimeError):
                child.observer.bind_fork_initial(proof, 92)
            child.observer.bind_fork_initial(proof, 91)
            with self.assertRaises(RuntimeError):
                child.observer.bind_fork_initial(proof, 91)
            child.execute()
            child.capture(2, 1)
            child.sample(2)
            child.sample(3)
            receipt = child.observer.receipt()
            self.assertEqual(receipt['scope'], 'selected-fork-native-exec')
            self.assertEqual([row['generation'] for row in receipt['events']], [1])
            self.assertEqual([row['generation'] for row in receipt['captures']], [None, 1])
            self.assertEqual(receipt['detach']['generation'], 1)
            self.assertTrue(receipt['signal_mask_restored'])

    def test_real_exec_captures_samples_and_owned_detach(self):
        with self.child() as child:
            child.execute(); child.capture(1, 0)
            child.execute(); child.capture(2, 1)
            child.sample(2); child.sample(3)
            receipt = child.observer.receipt()
            self.assertEqual([row['generation'] for row in receipt['events']], [1, 2])
            self.assertEqual([row['generation'] for row in receipt['captures']], [1, 2])
            self.assertEqual([row['phase'] for row in receipt['samples']], [2, 3])
            self.assertEqual(receipt['detach']['generation'], 2)
            self.assertTrue(receipt['signal_mask_restored'])
            self.assertIn('TracerPid:\t0\n', Path('/proc', str(child.pid), 'status').read_text())
            child.command(b'P'); child.output(b'P')

    def test_failed_exec_and_userspace_trap_do_not_issue_memory(self):
        with self.child() as child:
            for command in (b'F', b'T'):
                child.command(command); child.output(command)
                self.assertEqual(child.observer.diagnostics()['events'], 0)
                with self.assertRaisesRegex(RuntimeError, 'no successful exec event'):
                    with child.observer.held_sample():
                        self.fail('a non-exec stop admitted a capture')
            child.execute(); child.capture(1, 0)

    def test_same_source_layout_retries_remain_distinct_kernel_events(self):
        with self.child() as child:
            child.execute(); child.execute(); child.capture(1, 0)
            child.execute(); child.execute(); child.capture(2, 1)
            child.sample(2); child.sample(3)
            receipt = child.observer.receipt()
            self.assertEqual([row['generation'] for row in receipt['captures']], [2, 4])
            self.assertEqual(len(receipt['events']), 4)

    def test_capture_consumption_and_phase_generation_are_not_replayed(self):
        with self.child() as child:
            child.execute(); child.capture(1, 0)
            with self.assertRaisesRegex(RuntimeError, 'fresh kernel exec event'):
                child.capture(2, 1)
            child.execute(); child.capture(2, 1)
            child.execute()
            with self.assertRaisesRegex(RuntimeError, 'different exec generation'):
                child.sample(2)
            with self.assertRaisesRegex(RuntimeError, 'no completed detached receipt'):
                child.observer.receipt()

    def test_queued_signal_payload_survives_competing_interrupt(self):
        with self.child() as child:
            child.execute(); child.capture(1, 0)
            for unused in range(5):
                child.command(b'S')
                with child.observer.held_sample(expected_generation=1):
                    pass
                child.output(b'S')

    def test_group_stop_waits_for_external_continue_during_sample(self):
        with self.child() as child:
            child.execute(); child.capture(1, 0)
            signal.pidfd_send_signal(child.pidfd, signal.SIGSTOP)
            child.wait_group_stop()
            child.command(b'P')
            self.assertFalse(select.select([child.process.stdout], [], [], 0.03)[0])
            helper = os.fork()
            if helper == 0:
                time.sleep(0.05)
                signal.pidfd_send_signal(child.pidfd, signal.SIGCONT)
                os._exit(0)
            try:
                with child.observer.held_sample(expected_generation=1):
                    self.assertFalse(child.observer.diagnostics()['group_stopped'])
                child.output(b'P')
            finally:
                self.assertEqual(os.waitpid(helper, 0)[0], helper)

    def test_uncontinued_group_stop_times_out_without_resuming(self):
        with self.child() as child:
            child.execute()
            signal.pidfd_send_signal(child.pidfd, signal.SIGSTOP)
            child.wait_group_stop()
            child.command(b'P')
            with self.assertRaisesRegex(RuntimeError, 'deadline|timed out'):
                with child.observer.held_sample(seconds=0.05):
                    self.fail('uncontinued group stop was sampled')
            self.assertFalse(select.select([child.process.stdout], [], [], 0)[0])
            self.assertTrue(child.observer.diagnostics()['group_stopped'])

    def test_existing_native_tracer_is_not_detached_or_stolen(self):
        with self.child(attach=False) as child:
            self.assertEqual(native_exec._LIBC.ptrace(native_exec.SEIZE, child.pid, None, None), 0)
            try:
                with self.assertRaises(OSError):
                    child.attach()
                self.assertIn('TracerPid:\t' + str(os.getpid()) + '\n',
                              Path('/proc', str(child.pid), 'status').read_text())
            finally:
                self.assertEqual(native_exec._LIBC.ptrace(native_exec.INTERRUPT, child.pid, None, None), 0)
                waited, status = os.waitpid(child.pid, native_exec.WALL)
                self.assertEqual(waited, child.pid)
                self.assertTrue(os.WIFSTOPPED(status))
                self.assertEqual(native_exec._LIBC.ptrace(native_exec.DETACH, child.pid, None, None), 0)

    def test_source_mismatch_is_terminal_without_a_success_receipt(self):
        with self.child() as child:
            def changed_source():
                raise RuntimeError('source mismatch control')
            child.observer._validate_image = changed_source
            child.command(b'E')
            with self.assertRaisesRegex(RuntimeError, 'source mismatch'):
                child.output(b'N')
            self.assertEqual(child.observer.diagnostics()['events'], 0)
            with self.assertRaisesRegex(RuntimeError, 'no completed detached receipt'):
                child.observer.receipt()

    def test_other_native_thread_cannot_operate_the_tracer(self):
        with self.child() as child:
            errors = []
            def wrong_thread():
                try:
                    child.observer.dispatch()
                except RuntimeError as error:
                    errors.append(str(error))
            worker = threading.Thread(target=wrong_thread)
            worker.start(); worker.join()
            self.assertEqual(len(errors), 1)
            self.assertIn('attaching native thread', errors[0])
            child.execute(); child.capture(1, 0)

    def test_exec_return_e2big_pair_preserves_signals_and_fresh_exec(self):
        with self.child(observe_exec_returns=True) as child:
            child.execute(); child.capture(1, 0)
            child.arm_exec_return()
            for command in (b'S', b'T'):
                child.command(command); child.output(command)
            with child.observer.held_sample(expected_generation=1) as generation:
                self.assertEqual(generation, 1)
            signal.pidfd_send_signal(child.pidfd, signal.SIGSTOP)
            child.wait_group_stop()
            self.assertTrue(child.observer.diagnostics()['group_stopped'])
            signal.pidfd_send_signal(child.pidfd, signal.SIGCONT)
            child.command(b'B'); child.output(b'B')
            receipt = child.observer.exec_return_receipt()
            self.assertEqual({key: receipt[key] for key in (
                'format', 'scope', 'child_pid', 'actor_pid', 'tracer_pid', 'tracer_tid',
                'generation', 'audit_arch', 'syscall_number', 'expected_errno',
                'syscall_info_metadata_only', 'guest_transaction_qualified')}, {
                'format': 1, 'scope': 'owned-native-execve-error-return',
                'child_pid': child.pid, 'actor_pid': os.getpid(),
                'tracer_pid': os.getpid(), 'tracer_tid': threading.get_native_id(),
                'generation': 1, 'audit_arch': 0xc000003e, 'syscall_number': 59,
                'expected_errno': errno.E2BIG, 'syscall_info_metadata_only': True,
                'guest_transaction_qualified': False})
            self.assertEqual(receipt['source_identity'], child.source_identity())
            self.assertEqual(receipt['source_executable'], child.reference)
            self.assertEqual(receipt['entry']['syscall_number'], 59)
            for stop in (receipt['entry'], receipt['exit']):
                self.assertEqual(stop['audit_arch'], 0xc000003e)
                self.assertTrue(os.WIFSTOPPED(stop['wait_status']))
                self.assertEqual(os.WSTOPSIG(stop['wait_status']), signal.SIGTRAP | 0x80)
                self.assertEqual(stop['wait_status'] >> 16, 0)
            self.assertEqual(receipt['exit']['return_value'], -errno.E2BIG)
            self.assertIs(receipt['exit']['is_error'], True)
            self.assertTrue(0 < receipt['entry']['stop_index'] < receipt['exit']['stop_index']
                            <= receipt['stops_observed'] <= 128)
            self.assertEqual(receipt['arm']['max_stops'], 128)
            child.command(b'P'); child.output(b'P')
            self.assertEqual(child.observer.diagnostics()['events'], 1)
            child.execute(); child.capture(2, 1)
            child.sample(2); child.sample(3)
            self.assertEqual([row['generation'] for row in child.observer.receipt()['events']], [1, 2])
            self.assertEqual(child.observer.exec_return_receipt(), receipt)
            self.assertEqual(signal.pthread_sigmask(signal.SIG_BLOCK, set()), child.mask)

    def test_exec_return_controller_joins_real_error_and_retry(self):
        # Only the Server stages and guest markers are modeled. The ordinary
        # child must actually return E2BIG before the cancellation record, and
        # the controller's retry release is the only way to exec again.
        model = startup.load('returning_controls', HERE.parent / 'initial-macho/test-returning-exec.py')
        fixture = model.f

        class ControllerActor(fixture.InitialActor):
            def __init__(self, child, stages, fail_command):
                self.child, self.fail_command = child, fail_command
                self.pending, self.records, self.releases = bytearray(), [], []
                self.stages = iter(stages.items())

            def _read(self, deadline):
                key, stage = next(self.stages)
                if key == 'cancelled':
                    self.child.output(b'B', seconds=max(0, deadline - time.monotonic()))
                markers = dict(zip(('bind', 'cancelled'), fixture.RETURNING_EXEC_OUTPUT[:2]))
                if key in markers:
                    self.pending.extend((markers[key] + '\n').encode())
                self.pending.extend(model.c.encoded(stage))

            def release_returning_exec(self, command):
                self.releases.append(command)
                if command == b'B':
                    self.child.command(self.fail_command)
                elif command == b'R':
                    self.child.execute()

        for failure in (None, 'wrong-errno', 'missing-cancel'):
            with self.subTest(failure=failure), self.child(observe_exec_returns=True) as child:
                child.execute()
                child.execute()  # Initial capture need not be generation one.
                child.capture(1, 0)
                initial = {'actor_pid': os.getpid(), 'child_pid': child.pid,
                           'outer_actor_pid': os.getpid(), 'outer_child_pid': child.pid,
                           'supervisor_pid': os.getpid(), 'source_identity': child.source_identity(),
                           'source_executable': child.reference, 'request': {'process_identity': 91}}
                stages = model.controls(initial)
                if failure == 'missing-cancel':
                    stages['cancelled']['cancel_replies'] = 0
                actor = ControllerActor(child, stages, b'F' if failure == 'wrong-errno' else b'B')
                result = {}
                if failure:
                    error = (RuntimeError, 'execve error return differs') if failure == 'wrong-errno' else (
                        ValueError, 'returning exec control lost')
                    with self.assertRaisesRegex(*error):
                        fixture.observe_returning_exec_controls(actor, child.observer, initial, result)
                    self.assertEqual(actor.releases, [b'B'])
                    self.assertNotIn('native_exec_return_observation', result)
                    if failure == 'missing-cancel':
                        # The native error is real, but cannot stand in for
                        # the missing Server cancellation acknowledgement.
                        native = child.observer.exec_return_receipt()
                        self.assertEqual(native['exit']['return_value'], -errno.E2BIG)
                        self.assertIs(native['guest_transaction_qualified'], False)
                    else:
                        self.assertIn('observed ENOENT', child.observer.diagnostics()['last_error'])
                    continue
                fixture.observe_returning_exec_controls(actor, child.observer, initial, result)
                self.assertEqual(actor.releases, [b'B', b'R'])
                child.capture(2, 2)
                child.sample(2, sequence=2)
                child.sample(3, sequence=2)
                trace = child.observer.receipt()
                returned = result['native_exec_return_observation']
                self.assertEqual(returned, child.observer.exec_return_receipt())
                self.assertIs(returned['guest_transaction_qualified'], False)
                self.assertTrue(trace['signal_mask_restored'])
                self.assertEqual([item['generation'] for item in trace['captures']], [2, 3])
                fixture.validate_native_exec_return(returned, result['returning_exec_controls'], initial, trace)

    def check_failed_return(self, child, reason):
        observer = child.observer
        self.assertEqual(observer.diagnostics()['last_error'], reason)
        with self.assertRaisesRegex(RuntimeError, 'observer already failed'):
            observer.dispatch()
        with self.assertRaisesRegex(RuntimeError, 'no completed execve error-return pair'):
            observer.exec_return_receipt()
        observer.close()
        diagnostic = observer.diagnostics()
        self.assertEqual(diagnostic['last_error'], reason)
        self.assertEqual(diagnostic['exec_return_state'], 'failed')
        self.assertTrue(diagnostic['signal_mask_restored'])
        self.assertEqual(signal.pthread_sigmask(signal.SIG_BLOCK, set()), child.mask)

    def test_exec_return_wrong_real_errno_cannot_complete(self):
        with self.child(observe_exec_returns=True) as child:
            child.execute(); child.capture(1, 0); child.arm_exec_return()
            child.command(b'F')
            reason = 'execve error return differs: expected E2BIG, observed ENOENT'
            with self.assertRaisesRegex(RuntimeError, reason):
                child.output(b'F')
            self.check_failed_return(child, reason)

    def test_exec_return_successful_exec_cannot_supply_error_pair(self):
        with self.child(observe_exec_returns=True) as child:
            child.execute(); child.capture(1, 0); child.arm_exec_return()
            child.command(b'E')
            with self.assertRaisesRegex(RuntimeError, 'exec return window crossed a successful exec'):
                child.output(b'N')
            with self.assertRaisesRegex(RuntimeError, 'no completed execve error-return pair'):
                child.observer.exec_return_receipt()

    def test_exec_return_missing_pair_deadline_wakes_blocked_child_wait(self):
        with self.child(observe_exec_returns=True) as child:
            child.execute(); child.capture(1, 0); child.arm_exec_return(seconds=0.05)
            with self.assertRaisesRegex(RuntimeError, 'exec return window deadline expired'):
                child.output(b'B', seconds=1)
            self.check_failed_return(child, 'exec return window deadline expired')

    def test_exec_return_abort_retires_child_without_a_pair(self):
        with self.child(observe_exec_returns=True) as child:
            child.execute(); child.capture(1, 0); child.arm_exec_return()
            child.observer.close()
            self.assertFalse(child.observer.active)
            self.assertTrue(select.select([child.pidfd], [], [], 0)[0])
            self.assertEqual(signal.pthread_sigmask(signal.SIG_BLOCK, set()), child.mask)
            with self.assertRaisesRegex(RuntimeError, 'no completed execve error-return pair'):
                child.observer.exec_return_receipt()

    def test_terminal_refusal_retains_real_retry_events_and_exit_status(self):
        with self.child(terminal_refusal=True) as child:
            child.execute(); child.execute(); child.capture(1, 0)
            child.execute(); child.execute()
            child.command(b'X'); child.wait_terminal()
            receipt = child.observer.receipt()
            self.assertEqual(receipt['format'], 2)
            self.assertEqual(receipt['scope'], 'ordinary-fixture-native-exec-refusal')
            self.assertEqual([row['generation'] for row in receipt['events']], [1, 2, 3, 4])
            self.assertEqual([row['generation'] for row in receipt['captures']], [2])
            self.assertEqual(receipt['samples'], [])
            self.assertIsNone(receipt['detach'])
            self.assertEqual(receipt['terminal'], {'child_pid': child.pid, 'generation': 4,
                'wait_status': 1 << 8, 'exit_code': 1})
            self.assertFalse(receipt['abort_cleanup'])
            self.assertTrue(receipt['signal_mask_restored'])
            self.assertEqual(signal.pthread_sigmask(signal.SIG_BLOCK, set()), child.mask)
            child.observer.close()
            self.assertEqual(child.observer.receipt(), receipt)

    def test_regular_mode_still_rejects_exit_instead_of_detach(self):
        with self.child() as child:
            child.execute(); child.capture(1, 0); child.execute()
            child.command(b'X')
            with self.assertRaisesRegex(RuntimeError, 'exited before owned detach'):
                child.wait_terminal()
            with self.assertRaisesRegex(RuntimeError, 'no completed detached receipt'):
                child.observer.receipt()

    def test_terminal_refusal_rejects_wrong_exit_and_abort_cleanup(self):
        for ending in ('zero', 'signal', 'abort'):
            with self.subTest(ending=ending), self.child(terminal_refusal=True) as child:
                child.execute(); child.capture(1, 0); child.execute()
                if ending == 'abort':
                    child.observer.close()
                else:
                    if ending == 'zero':
                        child.command(b'Q')
                    else:
                        signal.pidfd_send_signal(child.pidfd, signal.SIGKILL)
                    with self.assertRaisesRegex(RuntimeError, 'normal exit with status one'):
                        child.wait_terminal()
                with self.assertRaisesRegex(RuntimeError, 'no completed terminal refusal receipt'):
                    child.observer.receipt()

    def test_terminal_refusal_requires_fresh_uncaptured_generation(self):
        for progress in ('no_initial_capture', 'no_replacement_exec', 'replacement_capture', 'admit'):
            with self.subTest(progress=progress), self.child(terminal_refusal=True) as child:
                child.execute()
                if progress != 'no_initial_capture':
                    child.capture(1, 0)
                if progress != 'no_replacement_exec':
                    child.execute()
                if progress in ('replacement_capture', 'admit'):
                    child.capture(2, 1)
                if progress == 'admit':
                    child.sample(2)
                child.command(b'X')
                with self.assertRaisesRegex(RuntimeError, 'fresh uncaptured exec generation'):
                    child.wait_terminal()
                with self.assertRaisesRegex(RuntimeError, 'no completed terminal refusal receipt'):
                    child.observer.receipt()
        with self.child(terminal_refusal=True) as child:
            child.execute(); child.capture(1, 0)
            child.execute(); child.capture(2, 1)
            child.sample(2); child.sample(3)
            with self.assertRaisesRegex(RuntimeError, 'no completed terminal refusal receipt'):
                child.observer.receipt()


if __name__ == '__main__':
    unittest.main()
