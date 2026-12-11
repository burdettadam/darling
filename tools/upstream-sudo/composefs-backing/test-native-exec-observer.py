#!/usr/bin/env python3
"""Owned-child Linux controls; no VM, guest or restricted qualification.

The authored child exercises documented exec/ptrace/signal behavior through
real kernel stops. No test supplies synthetic wait statuses to the observer.
"""
from contextlib import contextmanager
import ctypes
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
spec = importlib.util.spec_from_file_location('tested_native_exec_observer', HERE / 'native-exec-observer.py')
native_exec = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native_exec)
spec = importlib.util.spec_from_file_location('tested_native_exec_startup', HERE / 'startup.py')
startup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(startup)

CHILD = r'''
#include <errno.h>
#include <signal.h>
#include <stdlib.h>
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
        if (command == 'E') {
            execl("/proc/self/exe", argv[0], "next", (char *)NULL);
            return 83;
        }
        if (command == 'F') {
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
    def __init__(self, executable, *, attach=True):
        self.process = subprocess.Popen([str(executable)], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
        self.pid = self.process.pid
        self.pidfd = os.pidfd_open(self.pid)
        self.observer = None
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
        self.observer = native_exec.NativeExecObserver(self.pid, self.pidfd, os.getpid(),
            self.validate_image, self.source_identity(), self.reference)
        self.actor = SimpleNamespace(_native_exec_observer=self.observer,
            _retire_native_exec_service=lambda: None)

    def command(self, command):
        os.write(self.process.stdin.fileno(), command)

    def output(self, expected, seconds=5):
        ready = startup.wait_native_readable(self.actor, [self.process.stdout, self.pidfd], seconds)
        if self.process.stdout not in ready:
            raise RuntimeError('authored child output deadline or retirement')
        actual = os.read(self.process.stdout.fileno(), len(expected))
        if actual != expected:
            raise RuntimeError('authored output differs: ' + repr(actual))

    def execute(self):
        self.command(b'E')
        self.output(b'N')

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

    def sample(self, phase):
        binding = {'phase': phase, 'child_pid': self.pid, 'process_identity': 91,
                   'image_sequence': 1, 'attempt': 1}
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


if __name__ == '__main__':
    unittest.main()
