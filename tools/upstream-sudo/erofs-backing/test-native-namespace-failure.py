#!/usr/bin/env python3
"""Short actual-pipe controls for the nonqualifying namespace failure frame.

Does not run Darling, a VM, or a privileged namespace.
"""
import importlib.util
import os
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('namespace_failure_native', HERE / 'native.py')
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


class NamespaceFailureTransport(unittest.TestCase):
    def test_frame_is_bounded_and_ascii_even_for_unicode(self):
        frame = native.namespace_failure_frame(ValueError('bad state'))
        self.assertEqual(frame, {'format': 1, 'scope': 'namespace-child-exception',
                                 'status': 'failed', 'error': 'ValueError: bad state',
                                 'truncated': False})
        huge = native.namespace_failure_frame(RuntimeError('😀\\' * 3000))
        self.assertTrue(huge['truncated'])
        self.assertTrue(huge['error'].isascii())
        self.assertLessEqual(len(huge['error']), 1024)
        self.assertLessEqual(len(native.encoded(huge)), 2304)

    def test_exit_status_and_failure_frame_cannot_be_accepted(self):
        frame = native.namespace_failure_frame(RuntimeError('expected failure'))
        with self.assertRaisesRegex(ValueError, r'supervisor failed \(exit 1\): RuntimeError: expected failure'):
            native.checked_namespace_result(frame, 1)
        with self.assertRaisesRegex(ValueError, r'supervisor failed \(exit -11\)'):
            native.checked_namespace_result({}, -11)
        for bad in ({**frame, 'format': True}, {**frame, 'scope': 'forged-success'},
                    {**frame, 'truncated': 1}):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, r'supervisor failed \(exit 1\)'):
                native.checked_namespace_result(bad, 1)
        with self.assertRaisesRegex(ValueError, 'failure frame cannot qualify'):
            native.checked_namespace_result(frame, 0)
        ordinary = {'kind': 'historical-result', 'status': 'failed'}
        self.assertIs(native.checked_namespace_result(ordinary, 0), ordinary)
        with self.assertRaises(ValueError):
            native.checked_namespace_result(ordinary, None)

    def test_real_child_pipe_transports_exception_without_qualification(self):
        reader, writer = os.pipe()
        pid = os.fork()
        if pid == 0:
            try:
                os.close(reader)
                try:
                    raise RuntimeError('authored child failure')
                except RuntimeError as error:
                    native.send(writer, native.namespace_failure_frame(error))
                os.close(writer)
                os._exit(1)
            except BaseException:
                os._exit(2)
        os.close(writer)
        try:
            result = native.shared.receive(reader, limit=262144)
        finally:
            os.close(reader)
        waited, status = os.waitpid(pid, 0)
        self.assertEqual(waited, pid)
        self.assertEqual(os.waitstatus_to_exitcode(status), 1)
        with self.assertRaisesRegex(ValueError, 'authored child failure'):
            native.checked_namespace_result(result, os.waitstatus_to_exitcode(status))


if __name__ == '__main__':
    unittest.main()
