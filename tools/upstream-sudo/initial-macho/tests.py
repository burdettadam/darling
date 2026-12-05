#!/usr/bin/env python3
"""Bounded payload/receipt controls; synthetic bytes never qualify execution."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec); spec.loader.exec_module(value)
    return value


c = load('initial_contract_controls', HERE / 'contract.py')
f = load('initial_fixture_controls', HERE / 'fixture.py')


class PayloadControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='initial-macho-contract-')
        self.root = Path(self.temporary.name)
        self.core, self.native = self.root / 'core', self.root / 'native'
        self.core.mkdir(); self.native.mkdir()
        self.ids = {'root_commit': '1' * 40, 'server_commit': '2' * 40, 'xnu_commit': '3' * 40}
        runtime = self.core / 'runtime'; runtime.mkdir()
        for name in (c.MLDR, 'usr/lib/dyld', 'usr/lib/libSystem.B.dylib', 'usr/lib/system/libsystem_kernel.dylib'):
            path = runtime / name; path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'\x7fELF' + name.encode() + b' packaged test bytes'); path.chmod(0o755)
        (runtime / 'usr/lib/libSystem.dylib').symlink_to('libSystem.B.dylib')
        self.stages = {'packaged': c.reference((runtime / c.MLDR).read_bytes()),
                       'built': c.reference(b'\x7fELFsynthetic unchanged build')}
        self.stages['installed'] = self.stages['built']
        (self.core / 'mldr-native-build').write_bytes(b'\x7fELFsynthetic unchanged build')
        (self.core / 'images').mkdir()
        for index, name in enumerate(c.CASES):
            (self.core / 'images' / name).write_bytes(bytes([index]) * 64)
        self.core_inventory = {'mldr_stages': self.stages, 'elf_packaging': {
            'runtime_inspection_stage': 'built', 'interpreter': '/opt/composefs-runtime/ld-linux-x86-64.so.2',
            'rpath': '/opt/composefs-runtime'}}
        self.write(self.core, 'core-build-inventory.json', self.core_inventory)
        self.write(self.core, 'runtime-manifest.json', c.tree_manifest(runtime))
        runtime_receipt = {'format': 1, 'libraries': {}, 'ldd_output_sha256': {'mldr': 'a' * 64}}
        self.write(self.core, 'native-runtime.json', runtime_receipt)
        (self.native / 'initial-macho-test').write_bytes(b'\x7fELFsynthetic native fixture')
        fixture = c.reference((self.native / 'initial-macho-test').read_bytes())
        self.native_inventory = {'initial_macho': {'fixture': {'built': fixture, 'packaged': fixture},
            'shared_sources': 39, 'runtime': {'format': 1, 'libraries': {},
                'ldd_output_sha256': {'initial-macho-test': 'b' * 64}}}, 'runtime': {'libraries': {}},
            'sources': {'repositories': {'src/external/xnu': {'commit': self.ids['xnu_commit']}}}}
        self.write(self.native, 'build-inventory.json', self.native_inventory)
        base = {'format': 1, 'kind': 'actual-native-server-build', 'production_sources': 40,
            **self.ids, 'build_inventory': c.reference((self.native / 'build-inventory.json').read_bytes())}
        self.write(self.native, 'build-receipt.json', base)
        self.native_receipt = {'format': 1, 'kind': 'actual-native-initial-macho-build', **self.ids,
            'native_only': True, 'macho_guest_executed': False, 'shared_sources': 39,
            'fixture': self.native_inventory['initial_macho']['fixture'], 'build_inventory': base['build_inventory'],
            'server_build_receipt': c.reference((self.native / 'build-receipt.json').read_bytes())}
        self.write(self.native, 'initial-macho-receipt.json', self.native_receipt)
        self.core_receipt = {'format': 1, 'kind': 'darling-initial-macho-core-build', 'status': 'completed',
            **self.ids, 'stubs': False, 'macho_guest_executed': False, 'mldr': self.stages['packaged'],
            'mldr_stages': self.stages,
            'images': {name: c.reference((self.core / 'images' / name).read_bytes()) for name in c.CASES}}
        for key in ('core_inventory', 'runtime_manifest', 'native_runtime'):
            self.core_receipt[key] = c.reference((self.core / c.META[key][0]).read_bytes())
        self.write(self.core, 'core-build-receipt.json', self.core_receipt)
        self.binding = c.make_binding(self.core, self.native)

    def tearDown(self):
        self.temporary.cleanup()

    @staticmethod
    def write(directory, name, value):
        (directory / name).write_bytes(c.encoded(value))

    def stage(self):
        target = self.root / 'staged'; c.stage_payload(self.binding, self.core, self.native, target)
        return target

    def test_bound_stage_and_privileged_copy_profile(self):
        source = self.stage(); destination = self.root / 'copied'
        self.assertEqual(c.copy_payload(self.binding, source, destination), c.verify_payload(self.binding, source))
        self.assertTrue((destination / 'runtime/usr/lib/libSystem.dylib').is_symlink())
        self.assertEqual((destination / 'binding.json').stat().st_mode & 0o777, 0o444)

    def test_binding_does_not_accept_boolean_format(self):
        value = copy.deepcopy(self.binding); value['format'] = True
        with self.assertRaises(ValueError): c.validate_binding(value)

    def test_runtime_manifest_does_not_accept_boolean_format(self):
        value = c.tree_manifest(self.core / 'runtime'); value['format'] = True
        with self.assertRaises(ValueError): c.validate_manifest(value)

    def test_noncanonical_member_names_refused(self):
        for name in ('.', '', '../x', '/x', 'a/../x', 'a//x', 'a\\b', 'a/./b'):
            with self.subTest(name=name), self.assertRaises(ValueError): c.relative_name(name)

    def test_absolute_runtime_link_refused(self):
        (self.core / 'runtime/usr/lib/outside').symlink_to('/etc/passwd')
        with self.assertRaises(ValueError): c.tree_manifest(self.core / 'runtime')

    def test_runtime_link_cycle_refused(self):
        base = self.core / 'runtime/usr/lib'
        (base / 'one').symlink_to('two'); (base / 'two').symlink_to('one')
        with self.assertRaises(ValueError): c.tree_manifest(self.core / 'runtime')

    def test_payload_extra_member_refused(self):
        target = self.stage(); (target / 'extra').write_bytes(b'extra')
        with self.assertRaises(ValueError): c.verify_payload(self.binding, target)

    def test_image_mode_tampering_refused(self):
        target = self.stage(); (target / 'images/signed').chmod(0o666)
        with self.assertRaises(ValueError): c.verify_payload(self.binding, target)

    def test_payload_file_symlink_refused(self):
        target = self.stage(); path = target / 'images/signed'
        path.unlink(); path.symlink_to(self.core / 'images/signed')
        with self.assertRaises(ValueError): c.verify_payload(self.binding, target)

    def test_fifo_refused_without_blocking(self):
        path = self.root / 'fifo'; os.mkfifo(path)
        with self.assertRaises(ValueError): c.read_regular(path)

    def test_bound_native_base_receipt_required(self):
        value = copy.deepcopy(self.native_receipt); value['server_build_receipt']['sha256'] = 'f' * 64
        self.write(self.native, 'initial-macho-receipt.json', value)
        with self.assertRaises(ValueError): c.make_binding(self.core, self.native)

    def test_core_and_native_commits_must_join(self):
        value = copy.deepcopy(self.core_receipt); value['root_commit'] = 'f' * 40
        self.write(self.core, 'core-build-receipt.json', value)
        with self.assertRaises(ValueError): c.make_binding(self.core, self.native)

    def test_inspection_loader_is_bound_unmodified_stage(self):
        self.assertEqual(c.runtime_loader(self.binding, self.core), self.core / 'mldr-native-build')
        (self.core / 'mldr-native-build').write_bytes(b'\x7fELFreplacement')
        with self.assertRaises(ValueError): c.runtime_loader(self.binding, self.core)

    def test_packaged_loader_must_differ_only_as_recorded_stage(self):
        value = copy.deepcopy(self.core_receipt); value['mldr_stages']['packaged'] = value['mldr_stages']['built']
        self.write(self.core, 'core-build-receipt.json', value)
        with self.assertRaises(ValueError): c.make_binding(self.core, self.native)


class ExecutionReceiptControls(unittest.TestCase):
    @staticmethod
    def native(name='signed'):
        return {'passed': True, 'case': name, 'checks': 10, 'child_status': 0 if name == 'signed' else 256,
            'signing_status': {'signed': 3, 'unsigned': 1, 'tampered': 2}[name], 'signing_policy': 2,
            'signing_initial_generation': 2, 'signing_generation': 2,
            **{key: True for key in f.NATIVE_TRUE}, 'public_guest_file_syscalls_qualified': False,
            'managed_exec_qualified': False}

    def test_observed_guest_generation_is_distinct_from_config_generation(self):
        value = self.native(); self.assertIs(f.validate_native(value, 'signed', f.POLICY), value)
        value['signing_generation'] = 3
        with self.assertRaises(ValueError): f.validate_native(value, 'signed', f.POLICY)

    def test_initial_pid1_refusal_requires_terminal_exit_and_no_policy_output(self):
        for name in ('unsigned', 'tampered'):
            value = self.native(name); f.validate_native(value, name, None)
            value['child_status'] = 9
            with self.assertRaises(ValueError): f.validate_native(value, name, None)
            value['child_status'] = 256
            with self.assertRaises(ValueError): f.validate_native(value, name, f.POLICY)

    def test_unsigned_cannot_be_reported_as_valid(self):
        value = self.native('unsigned'); value['signing_status'] = 3
        with self.assertRaises(ValueError): f.validate_native(value, 'unsigned', None)

    def test_public_activation_claim_refused(self):
        value = self.native(); value['managed_exec_qualified'] = True
        with self.assertRaises(ValueError): f.validate_native(value, 'signed', f.POLICY)

    def test_zero_or_boolean_generation_refused(self):
        for generation in (0, True, -1, 2**64):
            value = self.native(); value.update(signing_initial_generation=generation, signing_generation=generation)
            with self.assertRaises(ValueError): f.validate_native(value, 'signed', f.POLICY)


class RecoveryControls(unittest.TestCase):
    def test_frozen_source_names_are_present_unique_and_relative(self):
        names = c.source_names()
        self.assertEqual(len(names), len(set(names)))
        for name in names:
            c.relative_name(name)
            self.assertTrue((HERE.parents[2] / name).is_file(), name)

    def test_log_group_preserves_non_newline_failure_bytes(self):
        recovery = load('initial_recovery_groups_control', HERE / 'recover.py')
        raw = b'2026-12-05T10:00:00Z ::group::composefs-authority-linux73/initial-macho-core-build/build.log\n' \
              b'2026-12-05T10:00:01Z compiler failure without original newline\n' \
              b'2026-12-05T10:00:02Z ::endgroup::\n'
        self.assertEqual(recovery.groups(raw), {'initial-macho-core-build/build.log': b'compiler failure without original newline'})

    def test_truncated_or_duplicate_log_groups_refused(self):
        recovery = load('initial_recovery_rejection_control', HERE / 'recover.py')
        start = b'::group::composefs-authority-linux73/report.json\n'
        complete = start + b'{}\n\n::endgroup::\n'
        for raw in (start + b'{}\n', complete + complete):
            with self.assertRaises(ValueError): recovery.groups(raw)


if __name__ == '__main__':
    unittest.main()
