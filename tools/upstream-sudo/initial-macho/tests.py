#!/usr/bin/env python3
"""Bounded payload/receipt controls; synthetic bytes never qualify execution."""
import base64
import copy
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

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
        self.core_inventory = {'format': 1, 'kind': c.CORE_INVENTORY_KIND,
            'mldr_stages': self.stages, 'elf_packaging': {
            'runtime_inspection_stage': 'built', 'interpreter': '/opt/composefs-runtime/ld-linux-x86-64.so.2',
            'rpath': '/opt/composefs-runtime'}}
        (self.core / 'core-build-inventory.json').write_bytes(c.pack_core_inventory(self.core_inventory))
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
        self.assertEqual((destination / 'core-build-inventory.json').read_bytes(),
                         (self.core / 'core-build-inventory.json').read_bytes())
        self.assertEqual(c.read_core_inventory(destination / 'core-build-inventory.json'), self.core_inventory)

    def test_historical_plain_inventory_keeps_exact_original_binding(self):
        raw = c.encoded(self.core_inventory)
        (self.core / 'core-build-inventory.json').write_bytes(raw)
        self.core_receipt['core_inventory'] = c.reference(raw)
        self.write(self.core, 'core-build-receipt.json', self.core_receipt)
        self.binding = c.make_binding(self.core, self.native)
        self.assertEqual(self.binding['core_inventory'], c.reference(raw))
        self.assertEqual((self.stage() / 'core-build-inventory.json').read_bytes(), raw)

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


class CoreInventoryControls(unittest.TestCase):
    @staticmethod
    def value():
        return {'format': 1, 'kind': c.CORE_INVENTORY_KIND,
                'sources': {'repositories': {'.': {'commit': 'a' * 40, 'tree': 'b' * 40}},
                            'files': {'one.c': {'repository': '.', 'path': 'one.c', 'mode': '100644',
                                'blob': 'c' * 40, 'kind': 'file', 'bytes': 17, 'sha256': 'd' * 64}}},
                'compiled_project_inputs': {'one.c': {'bytes': 17, 'sha256': 'd' * 64}}}

    @staticmethod
    def envelope(decoded, compressed=None):
        return {'format': 1, 'kind': c.CORE_ENVELOPE_KIND, 'encoding': 'gzip+base64',
                'decoded': c.reference(decoded),
                'data': base64.b64encode(gzip.compress(decoded, mtime=0) if compressed is None else compressed).decode('ascii')}

    def test_deterministic_lossless_envelope_and_legacy_inventory(self):
        value = self.value(); sizes = {'section_counts': {'source_files': 1}}
        raw = c.pack_core_inventory(value, sizes)
        self.assertEqual(c.pack_core_inventory(value), raw)
        self.assertEqual(c.decode_core_inventory(raw), value)
        self.assertEqual(c.decode_core_inventory(c.encoded(value)), value)
        self.assertEqual(json.loads(raw)['decoded'], c.reference(c.encoded(value)))
        self.assertEqual(sizes['encoded_bytes'], len(raw))
        self.assertEqual(sizes['decoded_bytes'], len(c.encoded(value)))
        self.assertEqual(sizes['section_counts'], {'source_files': 1})

    def test_inventory_above_original_64_mib_roundtrips_every_source_row(self):
        repository = 'src/external/synthetic-library-source'
        files = {}
        for index in range(180000):
            path = f'public-source/implementation/portable-library-file-{index:06d}.c'
            name = repository + '/' + path
            files[name] = {'repository': repository, 'path': path, 'mode': '100644', 'kind': 'file',
                           'blob': hashlib.sha1(name.encode()).hexdigest(), 'bytes': index,
                           'sha256': hashlib.sha256(name.encode()).hexdigest()}
        value = {'format': 1, 'kind': c.CORE_INVENTORY_KIND, 'sources': {'files': files}}
        sizes = {}; raw = c.pack_core_inventory(value, sizes)
        self.assertGreater(sizes['decoded_bytes'], 64 * 1024**2)
        self.assertLessEqual(len(raw), c.MAX_INVENTORY)
        self.assertEqual(c.decode_core_inventory(raw), value)

    def test_decode_rejects_noncanonical_duplicate_and_wrong_version_json(self):
        value = self.value(); raw = c.encoded(value); envelope = self.envelope(raw)
        invalid = [raw + b' ', b'{"format":1,"format":1,"kind":"' + c.CORE_INVENTORY_KIND.encode() + b'"}\n',
                   c.encoded({**value, 'format': True}), c.encoded({**value, 'kind': 'unknown'}),
                   c.encoded({**envelope, 'format': True}), c.encoded({**envelope, 'extra': 1}),
                   c.encoded({**envelope, 'encoding': 'gzip'})]
        invalid += [c.encoded(self.envelope(decoded)) for decoded in
                    (raw + b' ', b'{"format":1,"format":1,"kind":"' + c.CORE_INVENTORY_KIND.encode() + b'"}\n',
                     c.encoded({**value, 'format': True}), c.encoded({**value, 'kind': 'unknown'}))]
        for candidate in invalid:
            with self.subTest(candidate=candidate[:90]), self.assertRaises(ValueError):
                c.decode_core_inventory(candidate)

    def test_decode_rejects_gzip_truncation_trailing_and_multiple_streams(self):
        raw = c.encoded(self.value()); compressed = gzip.compress(raw, mtime=0)
        damaged = bytearray(compressed); damaged[-1] ^= 1
        for candidate in (compressed[:-1], compressed + b'junk', compressed + gzip.compress(b'{}', mtime=0),
                          bytes(damaged), b'not gzip'):
            with self.subTest(length=len(candidate)), self.assertRaises(ValueError):
                c.decode_core_inventory(c.encoded(self.envelope(raw, candidate)))

    def test_nonfinite_json_is_rejected_in_plain_and_compressed_inventory(self):
        raw = c.encoded(self.value())
        for constant in ('NaN', 'Infinity', '-Infinity'):
            invalid = raw.replace(b'"bytes":17', ('"bytes":' + constant).encode(), 1)
            for candidate in (invalid, c.encoded(self.envelope(invalid))):
                with self.subTest(constant=constant), self.assertRaises(ValueError):
                    c.decode_core_inventory(candidate)
        for value in (float('nan'), float('inf'), float('-inf')):
            with self.subTest(value=value), self.assertRaises(ValueError):
                c.pack_core_inventory({**self.value(), 'invalid': value})

    def test_decode_rejects_declared_size_hash_and_base64_changes(self):
        raw = c.encoded(self.value()); envelope = self.envelope(raw)
        invalid = []
        for size in (0, True, len(raw) - 1, len(raw) + 1, c.MAX_CORE_INVENTORY_JSON + 1):
            invalid.append({**envelope, 'decoded': {**envelope['decoded'], 'bytes': size}})
        invalid.append({**envelope, 'decoded': {**envelope['decoded'], 'sha256': 'f' * 64}})
        for data in (envelope['data'] + '\n', '!', '\u00e9', 'YR=='):
            invalid.append({**envelope, 'data': data})
        for candidate in invalid:
            with self.subTest(decoded=candidate['decoded'], suffix=candidate['data'][-8:]), self.assertRaises(ValueError):
                c.decode_core_inventory(c.encoded(candidate))

    def test_noncanonical_base64_pad_bits_preserve_gzip_but_are_refused(self):
        value = {**self.value(), 'padding': ''}
        raw = c.encoded(value); compressed = gzip.compress(raw, compresslevel=0, mtime=0)
        if len(compressed) % 3 == 0:
            value['padding'] = 'x'
            raw = c.encoded(value); compressed = gzip.compress(raw, compresslevel=0, mtime=0)
        envelope = self.envelope(raw, compressed)
        self.assertEqual(c.decode_core_inventory(c.encoded(envelope)), value)
        data = envelope['data']; self.assertTrue(data.endswith('='))
        alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
        index = len(data.rstrip('=')) - 1
        changed = alphabet[alphabet.index(data[index]) | 1]
        mutated = data[:index] + changed + data[index + 1:]
        self.assertNotEqual(mutated, data)
        self.assertEqual(base64.b64decode(mutated, validate=True), compressed)
        with self.assertRaisesRegex(ValueError, 'base64 is not canonical'):
            c.decode_core_inventory(c.encoded({**envelope, 'data': mutated}))

    def test_encoder_bounds_preserve_observed_sizing_diagnostics(self):
        for field, observed in (('MAX_CORE_INVENTORY_JSON', 'decoded_bytes'),
                                ('MAX_CORE_INVENTORY_GZIP', 'compressed_bytes'),
                                ('MAX_INVENTORY', 'encoded_bytes')):
            sizes = {'section_counts': {'source_files': 1}}
            with self.subTest(field=field), mock.patch.object(c, field, 1), self.assertRaises(ValueError):
                c.pack_core_inventory(self.value(), sizes)
            self.assertGreater(sizes[observed], 1)
            self.assertEqual(sizes['section_counts'], {'source_files': 1})

    def test_decoder_bounds_and_hard_output_limit(self):
        value = self.value(); raw = c.pack_core_inventory(value)
        for field in ('MAX_INVENTORY', 'MAX_CORE_INVENTORY_GZIP', 'MAX_CORE_INVENTORY_JSON'):
            with self.subTest(field=field), mock.patch.object(c, field, 1), self.assertRaises(ValueError):
                c.decode_core_inventory(raw)
        # The decoder must pass the declared bound to zlib itself; checking a
        # fully expanded result afterward would permit an allocation bomb.
        real = c.zlib.decompressobj
        limits = []
        class ObservedDecoder:
            def __init__(self, *args, **kwargs):
                self.decoder = real(*args, **kwargs)
            def decompress(self, data, limit):
                limits.append(limit)
                return self.decoder.decompress(data, limit)
            def __getattr__(self, name):
                return getattr(self.decoder, name)
        envelope = json.loads(raw); envelope['decoded']['bytes'] = 17
        with mock.patch.object(c.zlib, 'decompressobj', ObservedDecoder), self.assertRaises(ValueError):
            c.decode_core_inventory(c.encoded(envelope))
        self.assertEqual(limits, [18])


class ExecutionReceiptControls(unittest.TestCase):
    @staticmethod
    def native(name='signed'):
        return {'passed': True, 'case': name, 'checks': 10, 'child_status': 0 if name == 'signed' else 256,
            'signing_status': {'signed': 3, 'unsigned': 1, 'tampered': 2}[name], 'signing_policy': 2,
            'signing_initial_generation': 2, 'signing_generation': 2,
            **{key: True for key in f.NATIVE_TRUE}, 'public_guest_file_syscalls_qualified': False,
            'managed_exec_qualified': False}

    def test_observed_guest_generation_is_distinct_from_config_generation(self):
        value = self.native(); self.assertIs(f.validate_native(value, 'signed', f.POLICY, f.MEMORY, f.STAT), value)
        value['signing_generation'] = 3
        with self.assertRaises(ValueError): f.validate_native(value, 'signed', f.POLICY, f.MEMORY, f.STAT)

    def test_initial_pid1_refusal_requires_terminal_exit_and_no_policy_output(self):
        for name in ('unsigned', 'tampered'):
            value = self.native(name); f.validate_native(value, name, None, None, None)
            value['child_status'] = 9
            with self.assertRaises(ValueError): f.validate_native(value, name, None, None, None)
            value['child_status'] = 256
            for policy, memory in ((f.POLICY, None), (None, f.MEMORY), (f.POLICY, f.MEMORY)):
                with self.assertRaises(ValueError): f.validate_native(value, name, policy, memory, None)

    def test_unsigned_cannot_be_reported_as_valid(self):
        value = self.native('unsigned'); value['signing_status'] = 3
        with self.assertRaises(ValueError): f.validate_native(value, 'unsigned', None, None, None)

    def test_public_activation_claim_refused(self):
        value = self.native(); value['managed_exec_qualified'] = True
        with self.assertRaises(ValueError): f.validate_native(value, 'signed', f.POLICY, f.MEMORY, f.STAT)

    def test_zero_or_boolean_generation_refused(self):
        for generation in (0, True, -1, 2**64):
            value = self.native(); value.update(signing_initial_generation=generation, signing_generation=generation)
            with self.assertRaises(ValueError): f.validate_native(value, 'signed', f.POLICY, f.MEMORY, f.STAT)

    def test_signed_guest_requires_exact_memory_result(self):
        for memory in (None, '', f.MEMORY.replace('shared_writes=1', 'shared_writes=0')):
            with self.subTest(memory=memory), self.assertRaises(ValueError):
                f.validate_native(self.native(), 'signed', f.POLICY, memory, f.STAT)

    def test_signed_stat_line_is_required_and_unsigned_cannot_emit_it(self):
        for metadata in (None, '', f.STAT.replace('short_copy=1', 'short_copy=0'),
                         f.STAT.replace('legacy_parity=1', 'legacy_parity=0'),
                         f.STAT.replace('alias_survives_close=1', 'alias_survives_close=0'),
                         f.STAT.replace('dispatch=1', 'dispatch=0'),
                         f.STAT.replace('invalid_fd=1', 'invalid_fd=0'),
                         f.STAT.replace('native_pipe=1', 'native_pipe=0'),
                         f.STAT.replace('native_alias=1', 'native_alias=0'),
                         f.STAT.replace('native_refusals=1', 'native_refusals=0'),
                         f.STAT.replace('bpf_cookie_capture=1', 'bpf_cookie_capture=0'),
                         f.STAT.replace(' bpf_cookie_capture=1', ''),
                         f.STAT.replace('bpf_authenticated_projection=1', 'bpf_authenticated_projection=0'),
                         f.STAT.replace(' bpf_authenticated_projection=1', ''),
                         f.STAT.replace('bpf_alias_lifecycle=1', 'bpf_alias_lifecycle=0'),
                         f.STAT.replace(' bpf_alias_lifecycle=1', ''),
                         f.STAT.replace('bpf_alias_race=1', 'bpf_alias_race=0'),
                         f.STAT.replace(' bpf_alias_race=1', ''),
                         f.STAT.replace('bpf_capture_progress=1', 'bpf_capture_progress=0'),
                         f.STAT.replace(' bpf_capture_progress=1', ''),
                         f.STAT.replace('bpf_fork_preflight=1', 'bpf_fork_preflight=0'),
                         f.STAT.replace(' bpf_fork_preflight=1', ''),
                         f.STAT.replace('bpf_capture_signal_mask=1', 'bpf_capture_signal_mask=0'),
                         f.STAT.replace(' bpf_capture_signal_mask=1', '')):
            with self.subTest(metadata=metadata), self.assertRaises(ValueError):
                f.validate_native(self.native(), 'signed', f.POLICY, f.MEMORY, metadata)
        with self.assertRaises(ValueError):
            f.validate_native(self.native('unsigned'), 'unsigned', None, None, f.STAT)

    def test_guest_output_is_ordered_unique_and_bounded_to_observed_lines(self):
        def receive(lines):
            actor = object.__new__(f.InitialActor)
            actor.pending = bytearray(('\n'.join(lines) + '\n').encode())
            actor.records = []
            return actor.receive_execution()
        result = json.dumps(self.native())
        self.assertEqual(receive([f.POLICY, f.MEMORY, f.STAT, result]), (self.native(), f.POLICY, f.MEMORY, f.STAT))
        for lines in ([f.POLICY, f.STAT, f.MEMORY, result],
                      [f.POLICY, f.MEMORY, f.STAT, f.STAT, result],
                      [f.MEMORY, f.POLICY, result], [f.POLICY, f.MEMORY, f.MEMORY, result],
                      [f.POLICY, f.MEMORY, result, f.MEMORY],
                      [f.POLICY, f.MEMORY.replace('zero_fill=1', 'zero_fill=0'), result]):
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                receive(lines)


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
