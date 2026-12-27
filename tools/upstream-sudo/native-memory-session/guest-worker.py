#!/usr/bin/env python3
"""Same-thread ctypes owner for the native guest supervisor fixture.

This module never traces, waits for, or issues descriptors to the guest.
Failed native cleanup leaves the context retained and raises before Actor
cleanup, preserving the native worker's explicit ownership obligation.
"""
import ctypes
import json
import os
from pathlib import Path
import threading


class NativeWorker:
    def __init__(self, library, source, expected, uid=1001, gid=1001):
        self.pid, self.tid = os.getpid(), threading.get_native_id()
        self.library = ctypes.CDLL(str(Path(library).resolve()), mode=ctypes.RTLD_LOCAL)
        pointer = ctypes.c_void_p
        definitions = {
            'nmg_create': [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint32, ctypes.c_uint32,
                           ctypes.POINTER(pointer)],
            'nmg_snapshot_fd': [pointer],
            'nmg_pin_loader': [pointer, ctypes.c_char_p, ctypes.c_char_p],
            'nmg_bind': [pointer, ctypes.c_int, ctypes.c_int, ctypes.c_char_p,
                         ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p],
            'nmg_state': [pointer, ctypes.c_void_p, ctypes.c_size_t],
            'nmg_close': [ctypes.POINTER(pointer)],
        }
        for name in ('enroll', 'prepare', 'initial', 'hold_failure', 'exec_failure', 'replacement'):
            definitions['nmg_' + name] = [pointer]
        for name, arguments in definitions.items():
            method = getattr(self.library, name)
            method.argtypes, method.restype = arguments, ctypes.c_int
        self.context = pointer()
        self.last_state = None
        self.completed = []
        result = self.library.nmg_create(os.fsencode(source), expected.encode('ascii'), uid, gid,
                                         ctypes.byref(self.context))
        self._result('create', result)
        if not self.context.value:
            raise RuntimeError('native worker created no owned context')

    def _thread(self):
        if (os.getpid(), threading.get_native_id()) != (self.pid, self.tid):
            raise RuntimeError('native worker requires its original process and thread')

    def _result(self, operation, result):
        if result < 0:
            raise OSError(-result, 'native guest worker ' + operation)

    def call(self, operation):
        self._thread()
        if not self.context.value:
            raise RuntimeError('native worker context is closed')
        self._result(operation, getattr(self.library, 'nmg_' + operation)(self.context))
        self.completed.append(operation)

    def snapshot_fd(self):
        self._thread()
        descriptor = self.library.nmg_snapshot_fd(self.context)
        self._result('snapshot_fd', descriptor)
        if descriptor <= 2 or os.get_inheritable(descriptor):
            raise RuntimeError('native worker snapshot is not a private retained descriptor')
        return descriptor

    def bind(self, parent, child, manifest, server, loader, loader_sha):
        self._thread()
        result = self.library.nmg_bind(self.context, parent, child, manifest.encode('ascii'),
                                       os.fsencode(server), os.fsencode(loader), loader_sha.encode('ascii'))
        self._result('bind', result)
        self.completed.append('bind')

    def pin_loader(self, loader, expected):
        self._thread()
        self._result('pin_loader', self.library.nmg_pin_loader(
            self.context, os.fsencode(loader), expected.encode('ascii')))
        self.completed.append('pin_loader')

    def state(self):
        self._thread()
        if not self.context.value:
            if self.last_state is None:
                raise RuntimeError('closed native worker has no retained evidence')
            return self.last_state
        buffer = ctypes.create_string_buffer(4 * 1024 * 1024)
        self._result('state', self.library.nmg_state(self.context, buffer, len(buffer)))
        value = json.loads(buffer.value.decode('ascii'))
        if value.get('pid') != self.pid or value.get('tid') != self.tid:
            raise RuntimeError('native state came from a different worker')
        self.last_state = value
        return value

    @property
    def active(self):
        return bool(self.context.value)

    def diagnostics(self):
        return {'native_worker': self.state(), 'completed_calls': list(self.completed)}

    def close(self):
        self._thread()
        if not self.context.value:
            return
        self.state()
        result = self.library.nmg_close(ctypes.byref(self.context))
        self._result('close; native ownership remains retained on failure', result)
        if self.context.value:
            raise RuntimeError('native worker close returned success without releasing ownership')
        self.completed.append('close')
