#!/usr/bin/env python3
"""Ordinary controls for receipt refusal and actual fixed fixture generation.

Synthetic native receipts below test only the validator. They never constitute
native execution evidence or satisfy the hosted native publication command.
"""
import copy
import ctypes
import importlib.util
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RETIREMENT_MODULE = HERE / 'native.py'


def load(name, path):
    value = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(value)
    value.loader.exec_module(module)
    return module


spec = load('image_native_spec_control', HERE / 'spec.py')
native = load('image_native_body_control', HERE / 'native.py')
publisher = load('image_native_existing_publisher', ROOT / spec.PROGRAMS[0])
envelope = load('image_native_existing_envelope', ROOT / spec.PROGRAMS[1])


class Controls(unittest.TestCase):
    def setUp(self):
        require_ordinary = os.getresuid()
        self.assertTrue(min(require_ordinary) > 0 and len(set(require_ordinary)) == 1,
                        'These are ordinary component controls, not a native-root fixture')
        self.temporary = tempfile.TemporaryDirectory(prefix='native-publication-host-')
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()
        self.sources = {'fixed-control-source': 'a' * 64}
        self.nonce = 'b' * 32
        self.valid = {'kind': 'darling-native-image-publication-control', 'nonce': self.nonce,
                      'source_files': self.sources, 'actor_uid': 1001, 'actor_gid': 1001,
                      'root_fixture_removed': True, 'all_children_reaped': True, 'status': 'passed',
                      'features': {key: True for key in spec.FEATURES}, **spec.UNQUALIFIED}

    def accepts(self, value):
        return spec.validate_native(value, self.nonce, self.sources, 1001, 1001)

    def test_synthetic_complete_receipt_is_only_validator_coverage(self):
        self.assertTrue(self.accepts(self.valid))

    def test_each_missing_native_observation_refuses(self):
        for name in spec.FEATURES:
            with self.subTest(name=name):
                value = copy.deepcopy(self.valid)
                del value['features'][name]
                with self.assertRaises(ValueError):
                    self.accepts(value)

    def test_each_failed_or_unrun_observation_refuses(self):
        for name in spec.FEATURES:
            for state in (False, None, 1, 'true'):
                with self.subTest(name=name, state=state):
                    value = copy.deepcopy(self.valid)
                    value['features'][name] = state
                    with self.assertRaises(ValueError):
                        self.accepts(value)

    def test_unknown_observation_cannot_replace_a_required_one(self):
        value = copy.deepcopy(self.valid)
        value['features']['unrelated'] = True
        with self.assertRaises(ValueError):
            self.accepts(value)

    def test_writable_receipt_preserves_separate_scope(self):
        value = copy.deepcopy(self.valid)
        value['features'] = {name: True for name in spec.WRITABLE_FEATURES}
        value['writable_metadata_sha256'] = {
            name: 'b' * 64 for name in ('writable.json', 'generation.manifest', 'payloads.manifest')
        }
        validate = lambda receipt: spec.validate_native(receipt, self.nonce, self.sources, 1001, 1001, writable=True)
        self.assertTrue(validate(value))
        with self.assertRaises(ValueError):
            self.accepts(value)
        value['writable_metadata_sha256']['payloads.manifest'] = 'bad digest'
        with self.assertRaises(ValueError):
            validate(value)

    def test_replayed_nonce_refuses(self):
        self.valid['nonce'] = 'c' * 32
        with self.assertRaises(ValueError):
            self.accepts(self.valid)

    def test_different_source_refuses(self):
        self.valid['source_files'] = {'fixed-control-source': 'd' * 64}
        with self.assertRaises(ValueError):
            self.accepts(self.valid)

    def test_different_actor_refuses(self):
        for name in ('actor_uid', 'actor_gid'):
            value = copy.deepcopy(self.valid)
            value[name] = 0
            with self.assertRaises(ValueError):
                self.accepts(value)

    def test_incomplete_native_cleanup_or_reaping_refuses(self):
        for name in ('root_fixture_removed', 'all_children_reaped'):
            value = copy.deepcopy(self.valid)
            value[name] = False
            with self.assertRaises(ValueError):
                self.accepts(value)

    def test_wider_qualification_promotion_or_omission_refuses(self):
        for name in spec.UNQUALIFIED:
            value = copy.deepcopy(self.valid)
            value[name] = True
            with self.assertRaises(ValueError):
                self.accepts(value)
            del value[name]
            with self.assertRaises(ValueError):
                self.accepts(value)

    def test_failed_status_cannot_be_covered_by_true_features(self):
        self.valid['status'] = 'failed'
        with self.assertRaises(ValueError):
            self.accepts(self.valid)

    def test_actual_ordinary_native_entry_refuses_before_any_root_fixture(self):
        result = subprocess.run([sys.executable, '-I', '-B', str(HERE / 'native.py'),
            '--checkout', str(ROOT), '--actor-uid', str(os.getuid()), '--actor-gid', str(os.getgid()),
            '--nonce', self.nonce, '--source-digest', '0' * 64], capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 1, result.stderr)
        receipt = json.loads(result.stdout)
        self.assertIn('actual root IDs', receipt['error'])
        self.assertNotIn('fixture_root', receipt)
        self.assertFalse(receipt['root_fixture_removed'])

    def test_actual_controller_refuses_outside_approved_workflow_before_writes(self):
        output = self.base / 'not-created'
        result = subprocess.run([sys.executable, '-I', '-B', str(HERE / 'run.py'), '--work', str(output)],
                env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'}, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 2, result.stderr)
        receipt = json.loads(result.stdout)
        self.assertEqual(receipt['status'], 'blocked')
        self.assertFalse(receipt['native_launched'])
        self.assertFalse(output.exists())

    def test_actual_fixed_fixture_is_consumable_without_native_trust_fabrication(self):
        stage, policy = native.stage_fixture(self.base, 'ordinary-stage', spec.FIRST)
        result = envelope.complete(stage, policy, self.nonce)
        self.assertTrue(result['completed'])
        before = native.inventory(stage)
        store = self.base / 'ordinary-store'
        store.mkdir(mode=0o700)
        published = publisher.publish_development_component(stage, store)
        self.assertTrue(published['development_untrusted'])
        self.assertFalse(published['native_root_protection_observed'])
        self.assertEqual(native.inventory(stage), before)
        target = Path(published['generation_path'])
        manifest = json.loads((target / 'generation.json').read_bytes())
        self.assertEqual(manifest['entries'], sorted(sum(spec.catalogs().values(), []), key=lambda item: item['path']))
        observed = native.inventory(target)
        self.assertEqual(observed['tree/bin/task']['identity'], observed['tree/bin/task-alias']['identity'])
        self.assertEqual(observed['tree/link']['target'], spec.LINK)
        self.assertEqual(observed['tree/bin/task']['sha256'], spec.digest(spec.FIRST))
        self.assertFalse({tuple(row['identity']) for row in before.values()} &
                         {tuple(row['identity']) for row in observed.values()})

    def test_inventory_rejects_native_special_objects(self):
        os.mkfifo(self.base / 'unexpected-fifo')
        with self.assertRaisesRegex(ValueError, 'object kind'):
            native.inventory(self.base)

    def test_inventory_retains_literal_link_without_reading_target(self):
        os.symlink('/this-test-target-does-not-exist', self.base / 'link')
        self.assertEqual(native.inventory(self.base)['link']['target'], '/this-test-target-does-not-exist')

    def test_native_cleanup_refuses_arbitrary_ordinary_directory(self):
        pin = os.open(self.base, os.O_PATH | os.O_DIRECTORY)
        try:
            with self.assertRaisesRegex(ValueError, 'cleanup root'):
                native.cleanup_owned(self.base, pin)
        finally:
            os.close(pin)
        self.assertTrue(self.base.is_dir())

    def test_actual_cli_retires_when_its_ordinary_parent_dies(self):
        # Exercise cli() itself using ordinary IDs. A temporary subreaper lets
        # this test observe and reap the real child after killing its parent.
        libc = ctypes.CDLL(None, use_errno=True)
        libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
        libc.prctl.restype = ctypes.c_int
        previous = ctypes.c_int()
        self.assertEqual(libc.prctl(37, ctypes.addressof(previous), 0, 0, 0), 0)
        self.assertEqual(libc.prctl(36, 1, 0, 0, 0), 0)
        fifo = self.base / 'ready'
        os.mkfifo(fifo, 0o600)
        reader = os.open(fifo, os.O_RDWR | os.O_NONBLOCK | os.O_CLOEXEC)
        program = self.base / 'fixed-wait.py'
        program.write_text('import json, os, signal, sys\n'
                'with open(sys.argv[1], "w") as stream:\n'
                ' stream.write(json.dumps({"pid": os.getpid(), "parent": os.getppid()}) + "\\n")\n'
                ' stream.flush()\n'
                'signal.pause()\n')
        broker_code = ('import importlib.util, pathlib, sys\n'
                'loader=importlib.util.spec_from_file_location("fixed_retirement_module",sys.argv[1])\n'
                'module=importlib.util.module_from_spec(loader)\n'
                'loader.loader.exec_module(module)\n'
                'module.cli(pathlib.Path(sys.argv[2]),[sys.argv[3]],0,[],"ordinary-retirement-control")\n')
        broker, pidfd, child = None, None, None
        terminal = False
        status = None
        try:
            broker = subprocess.Popen([sys.executable, '-I', '-B', '-c', broker_code,
                        str(RETIREMENT_MODULE), str(program), str(fifo)],
                        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, close_fds=True)
            self.assertTrue(select.select([reader], [], [], 5)[0], 'real CLI child did not become ready')
            ready = json.loads(os.read(reader, 4096))
            self.assertEqual(ready['parent'], broker.pid)
            child = ready['pid']
            pidfd = os.pidfd_open(child)
            broker.kill()
            broker.communicate(timeout=5)
            terminal = bool(select.select([pidfd], [], [], 3)[0])
        finally:
            if broker is not None and broker.poll() is None:
                broker.kill()
                broker.communicate(timeout=5)
            if pidfd is not None:
                if not terminal:
                    signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                if select.select([pidfd], [], [], 5)[0]:
                    waited, status = os.waitpid(child, 0)
                    self.assertEqual(waited, child)
                os.close(pidfd)
            os.close(reader)
            self.assertEqual(libc.prctl(36, previous.value, 0, 0, 0), 0)
        print(json.dumps({'kind': 'ordinary-cli-parent-death-control',
                          'module': str(RETIREMENT_MODULE), 'terminal_after_parent_death': terminal,
                          'child_reaped': status is not None, 'wait_status': status}, sort_keys=True), flush=True)
        self.assertIsNotNone(status, 'real CLI child was not reaped')
        self.assertTrue(terminal, 'real CLI child survived the death of its parent')


if __name__ == '__main__':
    unittest.main()
