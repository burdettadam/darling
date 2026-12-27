#!/usr/bin/env python3
"""Bounded payload/receipt controls; synthetic bytes never qualify execution."""
import base64
import copy
from functools import partial
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec); spec.loader.exec_module(value)
    return value


c = load('initial_contract_controls', HERE / 'contract.py')
f = load('initial_fixture_controls', HERE / 'fixture.py')


class StartupObservationControls(unittest.TestCase):
    def test_execution_release_requires_observer_and_consumes_gate(self):
        actor = object.__new__(f.InitialActor)
        actor.pending = bytearray()
        actor._native_exec_observer = None
        actor.process = mock.Mock()
        actor.process.stdin.fileno.return_value = 57
        with mock.patch.object(f.os, 'write', return_value=1) as write:
            with self.assertRaisesRegex(ValueError, 'completed startup'):
                actor.release(b'H')
            actor._startup_released = True
            with self.assertRaisesRegex(ValueError, 'native observer'):
                actor.release(b'H')
            actor._native_exec_observer = object()
            actor.pending = bytearray(b'unconsumed')
            with self.assertRaisesRegex(ValueError, 'native observer'):
                actor.release(b'H')
            actor.pending.clear()
            actor.release(b'H')
            write.assert_called_once_with(57, b'H')
            with self.assertRaisesRegex(ValueError, 'completed startup'):
                actor.release(b'H')
            with self.assertRaisesRegex(ValueError, 'one-shot'):
                actor.release_startup_for_observation()

    def test_observation_requires_exact_released_child(self):
        expected = {'phase': 'startup-released', 'host_pid': 41, 'child_pid': 42}
        for record in (expected, {**expected, 'child_pid': 43},
                       {**expected, 'host_pid': 43}, {**expected, 'phase': 'server-ready'},
                       {**expected, 'extra': True}):
            actor = object.__new__(f.InitialActor)
            actor.pid, actor.launchd_pid = 41, 42
            actor.release = mock.Mock()
            actor.receive = mock.Mock(return_value=record)
            if record == expected:
                actor.release_startup_for_observation()
            else:
                with self.assertRaisesRegex(ValueError, 'completed native startup'):
                    actor.release_startup_for_observation()
            actor.release.assert_called_once_with(b'G')


class InitialReplyGateControls(unittest.TestCase):
    @unittest.skipUnless(shutil.which('c++'), 'native C++ compiler unavailable')
    def test_initial_refusal_gate_is_one_shot_and_fails_closed(self):
        program = r"""
#include "native-submission-observer.hpp"
#include <cassert>
using namespace NativeSubmissionObserver;
using namespace std::chrono_literals;
int main() {
    InitialReplyGate unarmed;
    assert(!unarmed.release() && !unarmed.wait(0ms) && !unarmed.passed());
    InitialReplyGate missing;
    assert(missing.arm() && !missing.arm());
    assert(!missing.wait(0ms) && !missing.passed() && !missing.release());
    InitialReplyGate early;
    assert(early.arm() && early.release() && !early.release());
    assert(early.wait(100ms) && early.passed() && !early.wait(0ms));
    InitialReplyGate concurrent;
    assert(concurrent.arm());
    std::atomic<bool> entering{false};
    bool passed = false;
    std::thread sender([&] {
        entering.store(true);
        passed = concurrent.wait(2s);
    });
    while (!entering.load()) std::this_thread::yield();
    assert(!concurrent.passed());
    assert(concurrent.release());
    sender.join();
    assert(passed && concurrent.passed() && !concurrent.release());
}
"""
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / 'initial-reply-gate'
            subprocess.run(['c++', '-std=c++17', '-pthread', '-Wall', '-Wextra',
                            '-Werror', '-I', str(HERE), '-x', 'c++', '-',
                            '-o', str(binary)], input=program, text=True, check=True, timeout=30)
            subprocess.run([str(binary)], check=True, timeout=5)


class PairedCoreControls(unittest.TestCase):
    def test_pair_uses_one_build_state_and_distinct_profile_destinations(self):
        builder = load('paired_core_controls', HERE / 'build.py')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = ['build.py', '--checkout', str(root / 'checkout'),
                    '--work', str(root / 'version-work'), '--output', str(root / 'version-output'),
                    '--startup-pipe-streams', '--regular-file-read', '--directory-descriptions',
                    '--directory-enumeration', '--path-queries', '--ordinary-replacement',
                    '--ordinary-user-exec', '--sudo-version-source', str(root / 'sudo'),
                    '--paired-parser-root', str(root / 'parser')]
            state = object()
            with mock.patch.object(sys, 'argv', args), mock.patch.object(builder, 'build', return_value=state) as run:
                builder.main()
            first, second = run.call_args_list
            self.assertEqual(first.kwargs, {})
            self.assertEqual(second.kwargs, {'shared': state})
            version, parser = first.args[0], second.args[0]
            self.assertEqual(version.sudo_version_source, root / 'sudo')
            self.assertIsNone(version.visudo_source)
            self.assertIsNone(parser.sudo_version_source)
            self.assertEqual(parser.visudo_source, root / 'sudo')
            self.assertEqual(parser.work, root / 'parser/initial-macho-core-build')
            self.assertEqual(parser.output, root / 'parser/initial-macho-core')
            for invalid in (args + ['--profile-compiles'],
                            args[:-1] + [str(root / 'version-work/nested')]):
                with mock.patch.object(sys, 'argv', invalid), mock.patch.object(builder, 'build') as run:
                    with self.assertRaises(ValueError):
                        builder.main()
                    run.assert_not_called()

    def test_version_and_parser_share_configuration_not_caller_defines(self):
        builder = load('paired_core_profile', HERE / 'build.py')
        options = dict(regular_file_read=True, directory_descriptions=True,
                       directory_enumeration=True, path_queries=True,
                       ordinary_replacement=True, ordinary_user_exec=True)
        version = builder.build_profile(True, sudo_version=True, **options)
        parser = builder.build_profile(True, visudo_parser=True, **options)
        self.assertEqual(version[:2], parser[:2])
        self.assertIn(c.SUDO_DEFINE, version[2])
        self.assertNotIn(c.PARSER_DEFINE, version[2])
        self.assertIn(c.PARSER_DEFINE, parser[2])
        self.assertNotIn(c.SUDO_DEFINE, parser[2])


    def test_related_groups_use_same_configuration_and_distinct_caller_outputs(self):
        builder = load('related_core_controls', HERE / 'build.py')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            common = ['build.py', '--checkout', str(root / 'checkout'), '--work', str(root / 'base-work'),
                      '--output', str(root / 'base-output'), '--startup-pipe-streams',
                      '--regular-file-read', '--directory-descriptions', '--directory-enumeration',
                      '--path-queries', '--related-profiles-root', str(root / 'related')]
            groups = [
                (['--ordinary-replacement', '--ordinary-replacement-closed-stderr',
                  '--ordinary-context-lifecycle'], ['inverse', 'refusal']),
                (['--ordinary-replacement', '--ordinary-returning-exec'], ['user']),
                (['--selected-fork'], ['childexec'])]
            for flags, profiles in groups:
                with self.subTest(profiles=profiles):
                    state = object()
                    with mock.patch.object(sys, 'argv', common + flags), mock.patch.object(builder, 'build', return_value=state) as run:
                        builder.main()
                    calls = run.call_args_list
                    self.assertEqual(len(calls), 1 + len(profiles))
                    primary = calls[0].args[0]
                    import inspect
                    def config(args):
                        values = {name: getattr(args, name) for name in inspect.signature(builder.build_profile).parameters
                                  if hasattr(args, name)}
                        return builder.build_profile(**values)
                    for profile, call in zip(profiles, calls[1:]):
                        variant = call.args[0]
                        self.assertEqual(call.kwargs, {'shared': state})
                        self.assertEqual(variant.work, root / 'related' / profile / 'initial-macho-core-build')
                        self.assertEqual(variant.output, root / 'related' / profile / 'initial-macho-core')
                        self.assertEqual(config(primary)[0], config(variant)[0])
            for flags in (['--ordinary-replacement'], ['--selected-fork', '--profile-compiles'],
                          ['--selected-fork', '--selected-child-exec']):
                with mock.patch.object(sys, 'argv', common + flags), mock.patch.object(builder, 'build') as run:
                    with self.assertRaises(ValueError):
                        builder.main()
                    run.assert_not_called()


class InstallControls(unittest.TestCase):
    def test_namespace_failure_retains_rejection_and_bounds_names(self):
        builder = load('cli_inventory_controls', HERE / 'build.py')
        publisher = load('cli_inventory_publisher', HERE.parents[1] / 'install/publish-image-generation.py')
        rows = dict.fromkeys(['', 'common'] + [f'usr/{n:02d}' for n in range(50)])
        bundle = {'entries': {'common': {}, 'missing': {}}}
        with mock.patch.object(sys, 'stderr') as stream:
            with self.assertRaisesRegex(ValueError, 'physical namespace'):
                builder.check_cli_inventory(publisher, rows, bundle, (0, 0))
        output = ''.join(call.args[0] for call in stream.write.call_args_list)
        self.assertIn('undeclared (50)', output)
        self.assertIn('usr/47', output)
        self.assertNotIn('usr/48', output)
        self.assertIn('absent (1): ["missing"]', output)
        self.assertNotIn('common', output)


class PayloadControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='initial-macho-contract-')
        self.root = Path(self.temporary.name)
        self.core, self.native = self.root / 'core', self.root / 'native'
        self.core.mkdir(); self.native.mkdir()
        self.ids = {'root_commit': '1' * 40, 'server_commit': '2' * 40, 'xnu_commit': '3' * 40}
        runtime = self.core / 'runtime'; runtime.mkdir(); runtime.chmod(0o755)
        for name in (c.MLDR, 'usr/lib/dyld', 'usr/lib/libSystem.B.dylib', 'usr/lib/system/libsystem_kernel.dylib'):
            path = c.runtime_destination(runtime, name)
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

    def test_payload_modes_under_private_umask(self):
        previous = os.umask(0o077)
        try:
            source = self.stage()
            destination = self.root / 'copied'
            c.copy_payload(self.binding, source, destination)
            for base in (source, destination):
                for directory in (base, base / 'images', base / 'runtime'):
                    self.assertEqual(directory.stat().st_mode & 0o7777, 0o755)
        finally:
            os.umask(previous)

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

    def test_reuse_requires_identical_inventory_and_rechecks_receipts(self):
        c._profile_bytes.cache_clear()
        self.addCleanup(c._profile_bytes.cache_clear)
        with mock.patch.object(c, 'decode_core_inventory', wraps=c.decode_core_inventory) as decode:
            staged = self.stage()
            c.verify_payload(self.binding, staged)
            self.assertEqual(decode.call_count, 1)
            path = staged / 'core-build-inventory.json'
            path.chmod(0o644)
            changed = c.pack_core_inventory(dict(self.core_inventory, ordinary_replacement=True))
            path.write_bytes(changed)
            path.chmod(0o444)
            with self.assertRaisesRegex(ValueError, 'receipt differs'):
                c.verify_payload(self.binding, staged)
            altered = dict(self.binding, core_inventory=c.reference(changed))
            (staged / 'binding.json').chmod(0o644)
            self.write(staged, 'binding.json', altered)
            (staged / 'binding.json').chmod(0o444)
            with self.assertRaisesRegex(ValueError, 'unrequested.*replacement'):
                c.verify_payload(altered, staged)
            self.assertEqual(decode.call_count, 2)

    def streams_binding(self, *, regular_file_read=False, directory_descriptions=False, directory_enumeration=False,
                        path_queries=False, ordinary_replacement=False, ordinary_replacement_closed_stderr=False,
                        ordinary_context_lifecycle=False, predecessor_native_destruction=False,
                        ordinary_inverse_lifetime=False, ordinary_replacement_refusal=False,
                        ordinary_returning_exec=False, ordinary_user_exec=False, visudo_parser=False, sudo_version=False):
        builder = load('initial_streams_builder_controls', HERE / 'build.py')
        configuration, mode, defines = builder.build_profile(True, regular_file_read=regular_file_read,
                                                            directory_descriptions=directory_descriptions,
                                                            directory_enumeration=directory_enumeration,
                                                            path_queries=path_queries,
                                                            ordinary_replacement=ordinary_replacement,
                                                            visudo_parser=visudo_parser, sudo_version=sudo_version,
                                                            ordinary_user_exec=ordinary_user_exec,
                                                            ordinary_replacement_closed_stderr=ordinary_replacement_closed_stderr,
                                                            ordinary_context_lifecycle=ordinary_context_lifecycle,
                                                            **({'ordinary_inverse_lifetime': True} if ordinary_inverse_lifetime else {}),
                                                            **({'ordinary_replacement_refusal': True} if ordinary_replacement_refusal else {}),
                                                            **({'ordinary_returning_exec': True} if ordinary_returning_exec else {}))
        self.core_inventory.update(startup_pipe_streams=True, configuration=list(configuration),
                                   policy_caller={'mode': mode, 'defines': list(defines)})
        if regular_file_read:
            self.core_inventory['regular_file_read'] = True
            self.core_receipt['regular_file_read'] = True
        if directory_descriptions:
            self.core_inventory['directory_descriptions'] = True
            self.core_receipt['directory_descriptions'] = True
        if directory_enumeration:
            self.core_inventory['directory_enumeration'] = True
            self.core_receipt['directory_enumeration'] = True
        if path_queries:
            self.core_inventory['path_queries'] = True
            self.core_receipt['path_queries'] = True
        if ordinary_replacement:
            self.core_inventory.update(ordinary_replacement=True,
                replacement_target=c.replacement_target_profile(closed_stderr=ordinary_replacement_closed_stderr,
                                                                          user_exec=ordinary_user_exec))
            self.core_receipt['ordinary_replacement'] = True
            raw = b'\x03' * 64
            (self.core / 'images' / c.REPLACEMENT_IMAGE).write_bytes(raw)
            self.core_receipt['images'][c.REPLACEMENT_IMAGE] = c.reference(raw)
        if visudo_parser or sudo_version:
            key = 'sudo' if sudo_version else 'parser'
            self.core_inventory['commands'] = [
                dict(stage=key + '-' + stage, status='completed', returncode=0, log=c.reference(data))
                for stage, data in [('inputs', b'inputs'), ('build', b'build'), ('delivery', b'check')]]
            policy = b'# test distribution\n'
            # The synthetic payload is deliberately distinct from the real
            # distribution. Pin it only for this test's two loaders.
            for api in (c, f.contract):
                pin = mock.patch.object(api, 'POLICY_REFERENCE', c.reference(policy))
                pin.start()
                self.addCleanup(pin.stop)
            (self.core / c.POLICY_COPY).write_bytes(policy)
            self.core_receipt['sudo_version' if sudo_version else 'visudo_parser'] = True
            self.core_receipt[key + '_directory'] = dict(c.SUDO_DIRECTORY if sudo_version else c.PARSER_DIRECTORY)
            self.core_inventory['replacement_target'] = dict(c.SUDO_TARGET if sudo_version else c.PARSER_TARGET)
            self.core_inventory[key + '_delivery'] = {'program': c.reference(raw), 'policy': c.reference(policy),
                'inspection': c.reference(b'check'), 'signatures': c.reference(b'signed'), 'inputs': c.reference(b'inputs'),
                'installation': {name: c.reference(name.encode()) for name in ('declarations', 'generation', 'payloads', 'core', 'cli', 'system')}}
            if sudo_version:
                self.core_inventory['sudo_delivery']['installation']['cli_gui_common'] = c.reference(b'pam')
        if ordinary_user_exec:
            self.core_inventory['ordinary_user_exec'] = True
            self.core_receipt['ordinary_user_exec'] = True
        if ordinary_replacement_closed_stderr:
            self.core_inventory['ordinary_replacement_closed_stderr'] = True
            self.core_receipt['ordinary_replacement_closed_stderr'] = True
        if ordinary_context_lifecycle:
            self.core_inventory['ordinary_context_lifecycle'] = True
            self.core_receipt['ordinary_context_lifecycle'] = True
        if predecessor_native_destruction:
            self.core_inventory['predecessor_native_destruction'] = True
            self.core_receipt['predecessor_native_destruction'] = True
        if ordinary_inverse_lifetime:
            self.core_inventory['ordinary_inverse_lifetime'] = True
            self.core_receipt['ordinary_inverse_lifetime'] = True
        if ordinary_replacement_refusal:
            self.core_inventory['ordinary_replacement_refusal'] = True
            self.core_receipt['ordinary_replacement_refusal'] = True
        if ordinary_returning_exec:
            self.core_inventory['ordinary_returning_exec'] = True
            self.core_receipt['ordinary_returning_exec'] = True
        raw = c.pack_core_inventory(self.core_inventory)
        (self.core / 'core-build-inventory.json').write_bytes(raw)
        self.core_receipt.update(startup_pipe_streams=True, core_inventory=c.reference(raw))
        self.write(self.core, 'core-build-receipt.json', self.core_receipt)
        self.binding = c.make_binding(self.core, self.native)
        return self.binding

    def test_ordinary_user_exec_requires_a_separate_source_bound_pair(self):
        builder = load('ordinary_user_builder', HERE / 'build.py')
        options = dict(regular_file_read=True, directory_descriptions=True, directory_enumeration=True,
                       path_queries=True, ordinary_replacement=True, ordinary_user_exec=True)
        for change in (dict(ordinary_user_exec=1), dict(ordinary_replacement=False),
                       dict(ordinary_inverse_lifetime=True), dict(ordinary_replacement_closed_stderr=True),
                       dict(ordinary_replacement_refusal=True), dict(ordinary_returning_exec=True)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                builder.build_profile(True, **{**options, **change})
        binding = self.streams_binding(**options)
        self.assertEqual(binding['format'], 14)
        self.stage()
        for change in (dict(format=7), dict(ordinary_user_exec=1), dict(ordinary_returning_exec=True),
                       dict(ordinary_inverse_lifetime=True), dict(ordinary_replacement=False)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                c.validate_binding({**binding, **change})
        for key in ('policy_caller', 'replacement_target'):
            changed = copy.deepcopy(self.core_inventory)
            changed[key]['defines'].remove(c.USER_EXEC_DEFINE)
            with self.subTest(key=key), self.assertRaises(ValueError):
                c.validate_core_profile(binding, self.core_receipt, changed)

    def user_result(self, *, parser=False, version=False):
        binding = self.streams_binding(regular_file_read=True, directory_descriptions=True,
            directory_enumeration=True, path_queries=True, ordinary_replacement=True, ordinary_user_exec=True,
            visudo_parser=parser, sudo_version=version)
        rows = OrdinaryReplacementReceiptControls.result(binding)['cases']
        row = rows[-1]
        native = row['native']
        row['name'] = native['case'] = c.SUDO_CASE if version else c.PARSER_CASE if parser else c.USER_EXEC_CASE
        row['replacement_output'] = list(f.replacement_output(row['name']))
        stdout = ('\n'.join(row['replacement_output']) + '\n').encode()
        native['startup_streams'].update(stdout_bytes=len(stdout), stdout_sha256=c.reference(stdout)['sha256'])
        native['guest_user_credentials'] = native.pop('guest_root_credentials')
        for key in ('initial_credentials', 'replacement_credentials'):
            native['ordinary_replacement'][key].update(real_uid=503, effective_uid=503, saved_uid=503,
                real_gid=504, effective_gid=504, saved_gid=504, tainted=True)
        if parser or version:
            record = native['ordinary_replacement']
            del record['post_guest_marker'], record['post_guest_done']
            if version:
                stderr = f.STREAM_STDERR + c.SUDO_DIAGNOSTIC
                row['terminal']['stderr'] = c.reference(stderr)
                native['child_status'] = 1 << 8
                native['startup_streams'].update(stderr_bytes=len(stderr), stderr_sha256=c.reference(stderr)['sha256'],
                                                guest_contract_completed=False)
                record.update(non_setid_observed=True, version_refusal_verified=True)
            else:
                record.update(parser_input_released=True, parser_stdout_verified=True)
                invalid = copy.deepcopy(row)
                invalid['name'] = invalid['native']['case'] = c.INVALID_PARSER_CASE
                invalid['replacement_output'] = list(c.PARSER_OUTPUT[:1])
                output = (c.PARSER_OUTPUT[0] + '\n').encode()
                error = f.STREAM_STDERR + c.PARSER_DIAGNOSTIC
                invalid['terminal']['stderr'] = c.reference(error)
                invalid['native']['child_status'] = 1 << 8
                invalid['native']['startup_streams'].update(
                    stdout_bytes=len(output), stdout_sha256=c.reference(output)['sha256'],
                    stderr_bytes=len(error), stderr_sha256=c.reference(error)['sha256'],
                    guest_contract_completed=False)
                rows.insert(-1, invalid)
        with mock.patch.object(f, 'run_case', side_effect=rows) as run_case:
            result = f.run_cases(self.root, {'initial_macho': binding}, 1001, 1001,
                                 memory_proc_root=12, ordinary_replacement=True)
        self.assertEqual([call.args[4] for call in run_case.call_args_list], [*c.CASES, *c.PARSER_CASES] if parser else [*c.CASES, c.SUDO_CASE if version else c.USER_EXEC_CASE])
        return binding, result

    def assert_previous_startup_coverage_rejected(self, result, binding):
        changed = copy.deepcopy(result)
        output = changed['cases'][-1]['replacement_output']
        self.assertIn('startup_images=5', output[0])
        output[0] = output[0].replace('startup_images=5', 'startup_images=3')
        with self.assertRaises(ValueError):
            f.validate_result(changed, binding)

    def test_ordinary_sudo_version_requires_specific_refusal_and_live_identity(self):
        with self.assertRaises(ValueError):
            self.user_result(parser=True, version=True)
        binding, result = self.user_result(version=True)
        self.assertEqual((binding['format'], result['format']), (17, 18))
        self.assertIs(result['sudo_version_refusal_observed'], True)
        self.assertFalse(result['sudo_qualified'])
        f.validate_result(result, binding)
        self.assert_previous_startup_coverage_rejected(result, binding)
        for case in ('success', 'generic-error', 'extra-output', 'marker', 'live', 'uid', 'parser', 'qualified'):
            changed = copy.deepcopy(result)
            row = changed['cases'][-1]
            native = row['native']
            record = native['ordinary_replacement']
            if case == 'success':
                native['child_status'] = 0
            elif case == 'generic-error':
                row['terminal']['stderr'] = c.reference(f.STREAM_STDERR)
                native['startup_streams'].update(stderr_bytes=len(f.STREAM_STDERR),
                    stderr_sha256=c.reference(f.STREAM_STDERR)['sha256'])
            elif case == 'extra-output':
                row['replacement_output'].append('unexpected')
            elif case == 'marker':
                row['replacement_output'] = [c.PARSER_OUTPUT[0]]
            elif case == 'live':
                record['completed_idle'] = False
            elif case == 'uid':
                record['replacement_credentials']['effective_uid'] = 0
            elif case == 'parser':
                changed['visudo_parser_observed'] = True
            else:
                changed['sudo_qualified'] = True
            with self.subTest(case=case), self.assertRaises(ValueError):
                f.validate_result(changed, binding)
        for key, value in (('guest_mode', '4755'), ('guest_uid', 0), ('arguments', ['-h']),
                           ('guest_path', '/usr/sbin/visudo')):
            changed = copy.deepcopy(self.core_inventory)
            changed['replacement_target'][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                c.validate_core_profile(binding, self.core_receipt, changed)

    def test_parser_rejects_alternative_distribution_before_staging(self):
        original = c.POLICY_REFERENCE
        binding, _ = self.user_result(parser=True)
        with mock.patch.object(c, 'POLICY_REFERENCE', original):
            with self.assertRaisesRegex(ValueError, 'unrecognized parser policy distribution'):
                c.stage_payload(binding, self.core, self.native, self.root / 'unexpected')

    def test_visudo_parser_binds_cli_and_program(self):
        builder = load('parser_profile_builder', HERE / 'build.py')
        with self.assertRaises(ValueError):
            builder.build_profile(True, regular_file_read=True, directory_descriptions=True, directory_enumeration=True,
                                  path_queries=True, ordinary_replacement=True, visudo_parser=True)
        binding, result = self.user_result(parser=True)
        self.assertEqual(binding['format'], 16)
        policy = self.core / c.POLICY_COPY
        self.assertEqual(binding['policy_distribution'], c.reference(policy.read_bytes()))
        changed = dict(binding, policy_distribution=c.reference(b'other'))
        with self.assertRaises(ValueError):
            c.validate_binding(changed)
        with self.assertRaises(ValueError):
            c.installed_policy(b'other')
        staged = self.root / 'parser-staged'
        c.stage_payload(binding, self.core, self.native, staged)
        self.assertEqual((staged / c.POLICY_COPY).read_bytes(), policy.read_bytes())
        copied = self.root / 'parser-copied'
        c.copy_payload(binding, staged, copied)
        self.assertEqual((copied / c.POLICY_COPY).read_bytes(), policy.read_bytes())
        (copied / c.POLICY_COPY).unlink()
        with self.assertRaises(ValueError):
            c.verify_payload(binding, copied)
        policy.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            c.make_binding(self.core, self.native)
        self.assertEqual(result['format'], 21)
        self.assertIs(result['visudo_parser_observed'], True)
        f.validate_result(result, binding)

        for case in ('program', 'argv', 'source', 'define', 'core', 'activation', 'log', 'failed', 'duplicate', 'install', 'cli', 'system'):
            changed = copy.deepcopy(self.core_inventory)
            if case == 'program':
                changed['parser_delivery']['program'] = c.reference(b'other')
            elif case == 'install':
                del changed['parser_delivery']['installation']['payloads']
            elif case in ('cli', 'system'):
                del changed['parser_delivery']['installation'][case]
            elif case == 'argv':
                changed['replacement_target']['arguments'] = ['-V']
            elif case == 'source':
                changed['replacement_target']['source_commit'] = 'd' * 40
            elif case == 'define':
                changed['policy_caller']['defines'].remove(c.PARSER_DEFINE)
            elif case == 'log':
                changed['commands'][0]['log'] = c.reference(b'changed')
            elif case == 'failed':
                changed['commands'][1]['returncode'] = 1
            elif case == 'duplicate':
                changed['commands'].append(changed['commands'][-1])
            elif case == 'core':
                changed['configuration'].append('-DCOMPONENTS=core')
            else:
                changed['configuration'].append('-DDSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION=ON')
            with self.subTest(case=case), self.assertRaises(ValueError):
                c.validate_core_profile(binding, self.core_receipt, changed)

    def test_shared_upstream_parser_requires_actual_build_and_independent_verification(self):
        binding, _ = self.user_result(parser=True)
        changed = copy.deepcopy(self.core_inventory)
        delivery = changed['parser_delivery']
        build = changed['commands'][1]
        self.assertEqual(build['stage'], 'parser-build')
        build['stage'] = 'sudo-build'
        changed['commands'].append(dict(stage='parser-verify-shared-build', status='completed', returncode=0))
        changed['parser_shared_sudo_build'] = dict(inputs=delivery['inputs'],
            signatures=delivery['signatures'], build_log=build['log'])
        c.validate_core_profile(binding, self.core_receipt, changed)
        for field in ('inputs', 'signatures', 'build_log'):
            bad = copy.deepcopy(changed)
            bad['parser_shared_sudo_build'][field] = c.reference(b'wrong')
            with self.assertRaises(ValueError):
                c.validate_core_profile(binding, self.core_receipt, bad)
        bad = copy.deepcopy(changed)
        bad['commands'].pop()
        with self.assertRaises(ValueError):
            c.validate_core_profile(binding, self.core_receipt, bad)

    def test_visudo_invalid_requires_distinct_syntax_failure(self):
        binding, result = self.user_result(parser=True)
        for case in ('absent', 'success', 'signal', 'diagnostic', 'duplicate'):
            changed = copy.deepcopy(result)
            rows = changed['cases']
            native = rows[-2]['native']
            if case == 'absent':
                rows.pop(-2)
                changed['case_count'] -= 1
            elif case == 'duplicate':
                rows[-2] = copy.deepcopy(rows[-1])
            elif case == 'diagnostic':
                native['startup_streams']['stderr_sha256'] = 'a' * 64
            else:
                native['child_status'] = 0 if case == 'success' else 1
            with self.subTest(case=case), self.assertRaises(ValueError):
                f.validate_result(changed, binding)

    def test_visudo_parser_requires_exact_output_and_observed_user(self):
        binding, result = self.user_result(parser=True)
        self.assert_previous_startup_coverage_rejected(result, binding)
        for case in ('ordinary', 'stdout', 'stdin-only', 'missing-directory-entry',
                     'missing-relative-include', 'saved', 'missing', 'failed', 'stderr', 'input'):
            changed = copy.deepcopy(result)
            row = changed['cases'][-1]
            if case == 'ordinary':
                row['replacement_output'] = list(c.USER_EXEC_OUTPUT)
            elif case == 'stdout':
                row['replacement_output'][-1] = 'stdin: parse error'
            elif case in ('stdin-only', 'missing-directory-entry', 'missing-relative-include'):
                if case == 'stdin-only':
                    del row['replacement_output'][2:]
                else:
                    row['replacement_output'].pop(3 if case == 'missing-directory-entry' else 4)
                raw = ('\n'.join(row['replacement_output']) + '\n').encode()
                row['native']['startup_streams'].update(stdout_bytes=len(raw), stdout_sha256=c.reference(raw)['sha256'])
            elif case == 'saved':
                row['native']['ordinary_replacement']['replacement_credentials']['saved_uid'] = 0
            elif case == 'missing':
                del changed['visudo_parser_observed']
            elif case == 'failed':
                row['native']['child_status'] = 1
            elif case == 'input':
                row['native']['ordinary_replacement']['parser_input_released'] = False
            else:
                row['native']['startup_streams']['stderr_bytes'] += 1
            with self.subTest(case=case), self.assertRaises(ValueError):
                f.validate_result(changed, binding)

    def test_ordinary_user_exec_pins_both_observations_and_exact_case(self):
        binding, result = self.user_result()
        self.assertEqual(result['format'], 16)
        self.assertIs(result['ordinary_user_exec_observed'], True)
        f.validate_result(result, binding)
        for key in ('initial_credentials', 'replacement_credentials'):
            for field, bad in [('real_uid', 0), ('effective_uid', 0), ('saved_uid', 0),
                               ('real_gid', 0), ('effective_gid', 0), ('saved_gid', 0),
                               ('saved_uid', 501), ('saved_gid', 502),
                               ('tainted', False), ('supplementary_groups', [504])]:
                changed = copy.deepcopy(result)
                changed['cases'][-1]['native']['ordinary_replacement'][key][field] = bad
                with self.subTest(key=key, field=field), self.assertRaises(ValueError):
                    f.validate_result(changed, binding)
        for change in ('output', 'root', 'missing', 'format'):
            changed = copy.deepcopy(result)
            last = changed['cases'][-1]
            if change == 'output':
                last['replacement_output'] = list(f.REPLACEMENT_OUTPUT)
            elif change == 'root':
                last['native']['guest_root_credentials'] = last['native'].pop('guest_user_credentials')
            elif change == 'missing':
                del changed['ordinary_user_exec_observed']
            else:
                changed['format'] = 9
            with self.subTest(change=change), self.assertRaises(ValueError):
                f.validate_result(changed, binding)

    def test_returning_exec_profile_binds_caller_and_selected_host_build(self):
        builder = load('initial_returning_exec_build_controls', HERE / 'build.py')
        options = dict(regular_file_read=True, directory_descriptions=True, directory_enumeration=True,
                       path_queries=True, ordinary_replacement=True)
        ordinary = builder.build_profile(True, **options)
        selected = builder.build_profile(True, **options, ordinary_returning_exec=True)
        self.assertEqual(selected[0], ordinary[0] + ('-DDSERVER_HOST_TESTS_IN_ALL=OFF',
                                                   '-DDARLING_BUILD_MESSAGE_QUEUE_TESTS=ON'))
        self.assertNotIn('-DDARLING_BUILD_MESSAGE_QUEUE_TESTS=ON', ordinary[0])
        self.assertEqual(selected[1], ordinary[1])
        self.assertEqual(selected[2], ordinary[2] + ('-DDARLING_POLICY_RETURNING_EXEC=1',))
        self.assertFalse(any('RETURNING_EXEC' in item for item in c.replacement_target_profile()['defines']))
        for changed in ({'ordinary_replacement': False}, {'ordinary_replacement_closed_stderr': True},
                        {'ordinary_context_lifecycle': True}, {'ordinary_inverse_lifetime': True},
                        {'ordinary_replacement_refusal': True}, {'ordinary_returning_exec': 1}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                builder.build_profile(True, **{**options, 'ordinary_returning_exec': True, **changed})
        self.streams_binding(**options, ordinary_returning_exec=True)
        self.assertEqual(self.binding['format'], 13)
        self.assertIs(self.binding['ordinary_returning_exec'], True)
        self.assertEqual(set(self.binding['images']), set(c.CASES) | {c.REPLACEMENT_IMAGE})
        staged = self.stage()
        self.assertEqual(json.loads((staged / 'binding.json').read_text()), self.binding)
        self.assertEqual((staged / 'images' / c.REPLACEMENT_IMAGE).read_bytes(),
                         (self.core / 'images' / c.REPLACEMENT_IMAGE).read_bytes())

    def test_returning_exec_binding_requires_its_exact_marker_and_caller_define(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True, directory_enumeration=True,
                            path_queries=True, ordinary_replacement=True, ordinary_returning_exec=True)
        for key, value in (('format', 12), ('ordinary_returning_exec', False), ('ordinary_returning_exec', 1),
                           ('ordinary_replacement', False), ('ordinary_replacement_refusal', True),
                           ('predecessor_native_destruction', True)):
            broken = copy.deepcopy(self.binding); broken[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError): c.validate_binding(broken)
        for target in ('core', 'inventory'):
            core, inventory = copy.deepcopy(self.core_receipt), copy.deepcopy(self.core_inventory)
            del (core if target == 'core' else inventory)['ordinary_returning_exec']
            with self.subTest(target=target), self.assertRaises(ValueError):
                c.validate_core_profile(self.binding, core, inventory)
        for replacement in ([], ['-DDARLING_POLICY_RETURNING_EXEC=0'],
                            ['-DDARLING_POLICY_RETURNING_EXEC=1'] * 2):
            inventory = copy.deepcopy(self.core_inventory)
            inventory['policy_caller']['defines'] = [item for item in inventory['policy_caller']['defines']
                if not item.startswith('-DDARLING_POLICY_RETURNING_EXEC=')] + replacement
            with self.subTest(defines=replacement), self.assertRaises(ValueError):
                c.validate_core_profile(self.binding, self.core_receipt, inventory)
        historical = copy.deepcopy(self.binding)
        del historical['ordinary_returning_exec']; historical['format'] = 7
        core, inventory = copy.deepcopy(self.core_receipt), copy.deepcopy(self.core_inventory)
        del core['ordinary_returning_exec']; del inventory['ordinary_returning_exec']
        with self.assertRaisesRegex(ValueError, 'unrequested returning exec build'):
            c.validate_core_profile(historical, core, inventory)

    def test_refusal_profile_is_explicit_and_keeps_the_existing_guest_build(self):
        builder = load('initial_refusal_build_controls', HERE / 'build.py')
        options = dict(regular_file_read=True, directory_descriptions=True, directory_enumeration=True,
                       path_queries=True, ordinary_replacement=True)
        self.assertEqual(builder.build_profile(True, **options, ordinary_replacement_refusal=True),
                         builder.build_profile(True, **options))
        for changed in ({'ordinary_replacement': False}, {'ordinary_replacement_closed_stderr': True},
                        {'ordinary_context_lifecycle': True}, {'ordinary_inverse_lifetime': True},
                        {'ordinary_replacement_refusal': 1}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                builder.build_profile(True, **{**options, 'ordinary_replacement_refusal': True, **changed})
        self.streams_binding(**options, ordinary_replacement_refusal=True)
        self.assertEqual(self.binding['format'], 12)
        for key, value in (('format', 11), ('ordinary_replacement_refusal', False),
                           ('ordinary_inverse_lifetime', True), ('ordinary_replacement', False)):
            broken = copy.deepcopy(self.binding); broken[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError): c.validate_binding(broken)
        for target in ('core', 'inventory'):
            core, inventory = copy.deepcopy(self.core_receipt), copy.deepcopy(self.core_inventory)
            del (core if target == 'core' else inventory)['ordinary_replacement_refusal']
            with self.subTest(target=target), self.assertRaises(ValueError):
                c.validate_core_profile(self.binding, core, inventory)
        historical = copy.deepcopy(self.binding)
        del historical['ordinary_replacement_refusal']; historical['format'] = 7
        with self.assertRaises(ValueError): c.validate_core_profile(historical, self.core_receipt, self.core_inventory)

    def test_refusal_requires_real_sealed_admission_and_exact_authenticated_reply(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True, directory_enumeration=True,
            path_queries=True, ordinary_replacement=True, ordinary_replacement_refusal=True)
        result = ReplacementRefusalReceipts.result(self.binding)
        f.validate_result(result, self.binding)
        changes = (('admission_observed', 1), ('completed', True), ('seal_succeeded', False),
            ('current_after_refusal', False), ('unpublished_after_refusal', False),
            ('exec_checkin_factory_bound', False), ('active_call_matches_request', False),
            ('supplied_domain_matches_selected', False), ('request_attempt', 2), ('request_process_identity', 8),
            ('credential_pid', 42), ('credential_uid', 0), ('request_tid', 2), ('reply_code', 0),
            ('reply_destination_matched', False), ('sent_exec_checkin_replies', 0),
            ('sent_exec_checkin_replies', 2), ('replacement_capture_count', 0))
        for key, changed in changes:
            broken = copy.deepcopy(result)
            broken['cases'][-1]['native']['submission_observation'][key] = changed
            with self.subTest(key=key, value=changed), self.assertRaises(ValueError): f.validate_result(broken, self.binding)

    def test_refusal_keeps_matched_success_and_terminal_owner_retirement(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True, directory_enumeration=True,
            path_queries=True, ordinary_replacement=True, ordinary_replacement_refusal=True)
        result = ReplacementRefusalReceipts.result(self.binding)
        for change in ('normal-proof', 'normal-sealed', 'admit', 'confirm', 'complete', 'process-owner',
                       'thread-owner', 'attempt-owner', 'domain-owner', 'channel-eof', 'capture', 'child-exit'):
            broken = copy.deepcopy(result); row = broken['cases'][-1]
            observation = row['native']['submission_observation']
            if change == 'normal-proof': del broken['cases'][-2]['native']['submission_observation']
            elif change == 'normal-sealed': broken['cases'][-2]['native']['submission_observation']['admission_observed'] = 2
            elif change in ('admit', 'confirm'): observation['startup_' + change + '_count'] = 1
            elif change == 'complete': observation['exec_complete_count'] = 1
            elif change.endswith('-owner'): observation['weak_' + change.split('-')[0] + '_expired'] = False
            elif change == 'channel-eof': row['replacement_image_memory_transport']['actor_channel_eof'] = False
            elif change == 'capture': row['replacement_image_memory_transport']['capture_count'] = 1
            else: row['native']['child_status'] = 0
            with self.subTest(change=change), self.assertRaises(ValueError): f.validate_result(broken, self.binding)

    def test_refusal_native_trace_requires_fresh_exec_and_unforced_terminal_wait(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True, directory_enumeration=True,
            path_queries=True, ordinary_replacement=True, ordinary_replacement_refusal=True)
        result = ReplacementRefusalReceipts.result(self.binding)
        for change in ('old-generation', 'terminal-generation', 'wrong-child', 'signal-exit', 'fake-exec',
                       'extra-capture', 'phase-sample', 'detach', 'abort', 'signal-mask', 'source'):
            broken = copy.deepcopy(result); trace = broken['cases'][-1]['native_exec_observation']
            if change == 'old-generation': trace['captures'][0]['generation'] = len(trace['events'])
            elif change == 'terminal-generation': trace['terminal']['generation'] -= 1
            elif change == 'wrong-child': trace['terminal']['child_pid'] += 1
            elif change == 'signal-exit': trace['terminal']['wait_status'] = signal.SIGKILL
            elif change == 'fake-exec': trace['events'][-1]['wait_status'] = (128 << 16) | (signal.SIGTRAP << 8) | 0x7f
            elif change == 'extra-capture': trace['captures'].append(copy.deepcopy(trace['captures'][0]))
            elif change == 'phase-sample': trace['samples'] = [{'phase': 2}]
            elif change == 'detach': trace['detach'] = {'result': 0}
            elif change == 'abort': trace['abort_cleanup'] = True
            elif change == 'signal-mask': trace['signal_mask_restored'] = False
            else: trace['source_executable'] = {**trace['source_executable'], 'sha256': 'd' * 64}
            with self.subTest(change=change), self.assertRaises(ValueError): f.validate_result(broken, self.binding)

    def test_refusal_output_cannot_include_replacement_guest_markers(self):
        def receive(lines):
            actor = object.__new__(f.InitialActor)
            actor.pending = bytearray(('\n'.join(lines) + '\n').encode()); actor.records = []
            return actor.receive_replacement(name=c.REFUSAL_CASE)
        self.assertEqual(receive([f.REPLACEMENT_OUTPUT[0], '{}']), ({}, [f.REPLACEMENT_OUTPUT[0]]))
        for lines in ([*f.REPLACEMENT_OUTPUT, '{}'], [f.REPLACEMENT_OUTPUT[1], '{}'],
                      [f.REPLACEMENT_OUTPUT[0], f.REPLACEMENT_OUTPUT[2], '{}']):
            with self.subTest(lines=lines), self.assertRaises(ValueError): receive(lines)

    def test_refusal_channel_eof_requires_a_still_live_actor(self):
        # Real Linux child/pidfd lifetime only; no Server or guest qualification.
        process = subprocess.Popen([sys.executable, '-I', '-c', 'import os; os.read(0, 1)'],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        descriptor = None
        try:
            descriptor = os.pidfd_open(process.pid)
            actor = mock.Mock(pidfd=descriptor, process=process)
            f.require_live_refusal_actor(actor)
            process.kill(); process.wait(timeout=5)
            with self.assertRaisesRegex(ValueError, 'actor death'):
                f.require_live_refusal_actor(actor)
        finally:
            if process.poll() is None:
                process.kill(); process.wait(timeout=5)
            process.stdin.close()
            if descriptor is not None:
                os.close(descriptor)

    def test_refusal_profile_runs_exact_five_cases_with_the_existing_bound(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True, directory_enumeration=True,
            path_queries=True, ordinary_replacement=True, ordinary_replacement_refusal=True)
        expected = ReplacementRefusalReceipts.result(self.binding)
        with mock.patch.object(f, 'run_case', side_effect=copy.deepcopy(expected['cases'])) as run_case:
            result = f.run_cases(self.root, {'initial_macho': self.binding}, 1001, 1001,
                memory_proc_root=12, ordinary_replacement=True, ordinary_replacement_refusal=True)
        self.assertEqual([call.args[4] for call in run_case.call_args_list], [*c.CASES, c.REPLACEMENT_CASE, c.REFUSAL_CASE])
        self.assertEqual(result['format'], 14)
        self.assertIs(result['ordinary_replacement_refusal_observed'], True)
        self.assertLessEqual(len(c.encoded(result)), f.MAX_CLOSED_STDERR_RESULT)
        for selection in (False, 1):
            with mock.patch.object(f, 'run_case') as run_case, self.assertRaises(ValueError):
                f.run_cases(self.root, {'initial_macho': self.binding}, 1001, 1001,
                    memory_proc_root=12, ordinary_replacement=True, ordinary_replacement_refusal=selection)
            run_case.assert_not_called()
        broken = copy.deepcopy(result); broken['cases'].reverse()
        with self.assertRaises(ValueError): f.validate_result(broken, self.binding)

    def test_ordinary_replacement_build_binding_and_staging_are_explicit(self):
        builder = load('initial_replacement_builder_controls', HERE / 'build.py')
        options = {'regular_file_read': True, 'directory_descriptions': True,
                   'directory_enumeration': True, 'path_queries': True}
        baseline = builder.build_profile(True, **options)
        self.assertEqual(builder.build_profile(True, **options, ordinary_replacement=True),
                         (*baseline[:2], baseline[2] + ('-DDARLING_POLICY_ORDINARY_REPLACEMENT=1',)))
        for changed in ({**options, 'path_queries': False, 'ordinary_replacement': True},
                        {**options, 'ordinary_replacement': 1}):
            with self.assertRaises(ValueError): builder.build_profile(True, **changed)
        self.streams_binding(**options, ordinary_replacement=True)
        self.assertEqual(self.binding['format'], 7)
        staged = self.stage()
        self.assertEqual(set((staged / 'images').iterdir()),
                         {staged / 'images' / name for name in (*c.CASES, c.REPLACEMENT_IMAGE)})
        c.copy_payload(self.binding, staged, self.root / 'copied')
        for change in ('old-format', 'missing-target', 'same-target', 'false-selection'):
            broken = copy.deepcopy(self.binding)
            if change == 'old-format': broken['format'] = 6
            elif change == 'missing-target': del broken['images'][c.REPLACEMENT_IMAGE]
            elif change == 'same-target': broken['images'][c.REPLACEMENT_IMAGE] = broken['images']['signed']
            else: broken['ordinary_replacement'] = False
            with self.subTest(change=change), self.assertRaises(ValueError): c.validate_binding(broken)
        for change in ('missing-define', 'missing-target', 'set-id-metadata', 'unrequested-target-define'):
            inventory = copy.deepcopy(self.core_inventory)
            if change == 'missing-define':
                inventory['policy_caller']['defines'].remove('-DDARLING_POLICY_ORDINARY_REPLACEMENT=1')
            elif change == 'missing-target': del inventory['replacement_target']
            elif change == 'set-id-metadata': inventory['replacement_target']['guest_mode'] = '4755'
            else: inventory['policy_caller']['defines'].append('-DDARLING_POLICY_REPLACEMENT_TARGET=1')
            with self.subTest(change=change), self.assertRaises(ValueError):
                c.validate_core_profile(self.binding, self.core_receipt, inventory)

    def test_closed_stderr_profile_is_explicit_and_leaves_four_case_profile_intact(self):
        builder = load('initial_closed_stderr_builder_controls', HERE / 'build.py')
        options = {'regular_file_read': True, 'directory_descriptions': True,
                   'directory_enumeration': True, 'path_queries': True, 'ordinary_replacement': True}
        baseline = builder.build_profile(True, **options)
        selected = builder.build_profile(True, **options, ordinary_replacement_closed_stderr=True)
        self.assertEqual(selected, (*baseline[:2], baseline[2] + ('-DDARLING_POLICY_REPLACEMENT_CLOSED_STDERR=1',)))
        for changed in ({**options, 'ordinary_replacement': False, 'ordinary_replacement_closed_stderr': True},
                        {**options, 'ordinary_replacement_closed_stderr': 1}):
            with self.subTest(options=changed), self.assertRaises(ValueError): builder.build_profile(True, **changed)
        self.streams_binding(**options, ordinary_replacement_closed_stderr=True)
        self.assertEqual(self.binding['format'], 8)
        self.assertEqual(self.core_inventory['replacement_target']['modes'],
                         ['replacement-post', 'replacement-post-closed-stderr'])
        staged = self.stage()
        self.assertEqual(set((staged / 'images').iterdir()),
                         {staged / 'images' / name for name in (*c.CASES, c.REPLACEMENT_IMAGE)})
        for change in ('old-format', 'false-selection', 'missing-ordinary', 'non-bool'):
            broken = copy.deepcopy(self.binding)
            if change == 'old-format': broken['format'] = 7
            elif change == 'false-selection': broken['ordinary_replacement_closed_stderr'] = False
            elif change == 'missing-ordinary': del broken['ordinary_replacement']
            else: broken['ordinary_replacement_closed_stderr'] = 1
            with self.subTest(change=change), self.assertRaises(ValueError): c.validate_binding(broken)
        for change in ('missing-define', 'old-target', 'missing-target-mode', 'missing-inventory-selection'):
            inventory = copy.deepcopy(self.core_inventory)
            if change == 'missing-define':
                inventory['policy_caller']['defines'].remove('-DDARLING_POLICY_REPLACEMENT_CLOSED_STDERR=1')
            elif change == 'old-target': inventory['replacement_target'] = c.replacement_target_profile()
            elif change == 'missing-target-mode': inventory['replacement_target']['modes'].pop()
            else: del inventory['ordinary_replacement_closed_stderr']
            with self.subTest(change=change), self.assertRaises(ValueError):
                c.validate_core_profile(self.binding, self.core_receipt, inventory)

    def test_closed_stderr_requires_fifth_case_and_exact_both_phase_layouts(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True, directory_enumeration=True,
                            path_queries=True, ordinary_replacement=True, ordinary_replacement_closed_stderr=True)
        result = ClosedStderrReplacementReceiptControls.result(self.binding)
        f.validate_result(result, self.binding)
        for change in ('missing-fifth', 'changed-original', 'open-stderr', 'noncanonical-closed',
                       'changed-stdin', 'changed-stdout', 'wrong-case', 'old-markers', 'wrong-confirm-source',
                       'wrong-confirm-attempt', 'restricted', 'widened-scope', 'wrong-binding', 'missing-confirm',
                       'actor-output-overflow', 'actor-output-non-int'):
            broken = copy.deepcopy(result)
            row = broken['cases'][-1]
            slots = row['replacement_standard_slots']
            if change == 'missing-fifth': broken['cases'].pop()
            elif change == 'changed-original':
                broken['cases'][-2]['replacement_standard_slots']['admit']['slots'][2] = dict.fromkeys(f.server.STANDARD_SLOT_FIELDS, 0)
            elif change == 'open-stderr':
                slots['admit']['slots'][2] = copy.deepcopy(broken['cases'][-2]['replacement_standard_slots']['admit']['slots'][2])
            elif change == 'noncanonical-closed': slots['confirm']['slots'][2]['inode'] = 1
            elif change == 'changed-stdin': slots['admit']['slots'][0]['inode'] += 1
            elif change == 'changed-stdout': slots['confirm']['slots'][1]['inode'] += 1
            elif change == 'wrong-case': row['native']['case'] = c.REPLACEMENT_CASE
            elif change == 'old-markers': row['replacement_output'] = list(f.REPLACEMENT_OUTPUT)
            elif change == 'wrong-confirm-source': slots['confirm']['source_identity'][1] += 1
            elif change == 'wrong-confirm-attempt': slots['confirm']['attempt'] += 1
            elif change == 'restricted': slots['admit']['restricted_startup_qualified'] = True
            elif change == 'widened-scope': broken['sudo_qualified'] = True
            elif change == 'wrong-binding': broken['binding']['sha256'] = '0' * 64
            elif change == 'missing-confirm': del slots['confirm']
            elif change == 'actor-output-overflow': row['actor_output_bytes'] = f.startup.MAX_OUTPUT + 1
            else: row['actor_output_bytes'] = True
            with self.subTest(change=change), self.assertRaises(ValueError): f.validate_result(broken, self.binding)

    def test_closed_stderr_opt_in_runs_original_four_then_exact_fifth(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True, directory_enumeration=True,
                            path_queries=True, ordinary_replacement=True, ordinary_replacement_closed_stderr=True)
        expected = ClosedStderrReplacementReceiptControls.result(self.binding)
        with mock.patch.object(f, 'run_case', side_effect=copy.deepcopy(expected['cases'])) as run_case:
            result = f.run_cases(self.root, {'initial_macho': self.binding}, 1001, 1001,
                                memory_proc_root=12, ordinary_replacement=True, ordinary_replacement_closed_stderr=True)
        f.validate_result(result, self.binding)
        self.assertEqual([call.args[4] for call in run_case.call_args_list],
                         [*c.CASES, c.REPLACEMENT_CASE, c.CLOSED_STDERR_CASE])
        self.assertEqual([call.kwargs.get('replacement_memory', False) for call in run_case.call_args_list],
                         [False, False, False, True, True])
        for selection in (False, 1):
            with mock.patch.object(f, 'run_case') as run_case, self.assertRaises(ValueError):
                f.run_cases(self.root, {'initial_macho': self.binding}, 1001, 1001, memory_proc_root=12,
                            ordinary_replacement=True, ordinary_replacement_closed_stderr=selection)
            run_case.assert_not_called()

    def test_closed_stderr_aggregate_bound_contains_two_maximum_event_receipts(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True, directory_enumeration=True,
                            path_queries=True, ordinary_replacement=True, ordinary_replacement_closed_stderr=True)
        result = ClosedStderrReplacementReceiptControls.result(self.binding)
        for row in result['cases'][-2:]:
            observed = row['native_exec_observation']
            event = observed['events'][0]
            observed['events'] = [{**event, 'generation': generation} for generation in range(1, 19)]
            observed['captures'][0]['generation'] = 9
            observed['captures'][1]['generation'] = 18
            for sample in observed['samples']: sample['generation'] = 18
            observed['detach']['generation'] = 18
        size = len(c.encoded(result))
        self.assertGreater(size, f.MAX_REPLACEMENT_RESULT)
        self.assertLess(size, f.MAX_CLOSED_STDERR_RESULT)
        f.validate_result(result, self.binding)
        with mock.patch.object(f, 'MAX_CLOSED_STDERR_RESULT', size - 1), self.assertRaises(ValueError):
            f.validate_result(result, self.binding)

    def test_owned_context_profile_binds_only_native_observation_and_requires_explicit_selection(self):
        builder = load('initial_context_lifecycle_builder_controls', HERE / 'build.py')
        options = {'regular_file_read': True, 'directory_descriptions': True, 'directory_enumeration': True,
                   'path_queries': True, 'ordinary_replacement': True, 'ordinary_replacement_closed_stderr': True}
        baseline = builder.build_profile(True, **options)
        self.assertEqual(builder.build_profile(True, **options, ordinary_context_lifecycle=True), baseline)
        for changed in ({**options, 'ordinary_replacement_closed_stderr': False, 'ordinary_context_lifecycle': True},
                        {**options, 'ordinary_context_lifecycle': 1}):
            with self.subTest(options=changed), self.assertRaises(ValueError): builder.build_profile(True, **changed)
        self.streams_binding(**options, ordinary_context_lifecycle=True)
        self.assertEqual(self.binding['format'], 9)
        self.stage()
        for change in ('old-format', 'missing-five-case-profile', 'non-bool', 'false-selection'):
            broken = copy.deepcopy(self.binding)
            if change == 'old-format': broken['format'] = 8
            elif change == 'missing-five-case-profile': del broken['ordinary_replacement_closed_stderr']
            elif change == 'non-bool': broken['ordinary_context_lifecycle'] = 1
            else: broken['ordinary_context_lifecycle'] = False
            with self.subTest(change=change), self.assertRaises(ValueError): c.validate_binding(broken)
        for key in ('ordinary_context_lifecycle', 'ordinary_replacement_closed_stderr'):
            for changed_source in ('core', 'inventory'):
                core, inventory = copy.deepcopy(self.core_receipt), copy.deepcopy(self.core_inventory)
                del (core if changed_source == 'core' else inventory)[key]
                with self.subTest(key=key, source=changed_source), self.assertRaises(ValueError):
                    c.validate_core_profile(self.binding, core, inventory)

    def test_owned_context_observation_requires_both_exact_joined_reference_release_receipts(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True, directory_enumeration=True,
            path_queries=True, ordinary_replacement=True, ordinary_replacement_closed_stderr=True,
            ordinary_context_lifecycle=True)
        result = OrdinaryContextLifecycleReceiptControls.result(self.binding)
        f.validate_result(result, self.binding)
        for index in (-2, -1):
            for change in ('missing', 'wrong-process', 'wrong-attempt', 'missing-release', 'replacement-unreleased',
                           'missing-current', 'aliased-context', 'changed-tracer', 'traced-guest', 'destruction-claim',
                           'observer-reset', 'extra-task-release', 'non-integer-count', 'wrong-scope', 'old-result'):
                broken = copy.deepcopy(result)
                record = broken['cases'][index]['native']['ordinary_replacement']
                observation = record['ordinary_context_lifecycle']
                if change == 'missing': del record['ordinary_context_lifecycle']
                elif change == 'wrong-process': observation['process_identity'] += 1
                elif change == 'wrong-attempt': observation['attempt'] += 1
                elif change == 'missing-release': observation['predecessor_refs_released'] = False
                elif change == 'replacement-unreleased': observation['replacement_refs_released'] = False
                elif change == 'missing-current': observation['replacement_current_observed'] = False
                elif change == 'aliased-context': observation['distinct_task_thread'] = False
                elif change == 'changed-tracer': observation['tracer_disposition_preserved'] = False
                elif change == 'traced-guest': observation['guest_tracer_present'] = True
                elif change == 'destruction-claim': observation['predecessor_final_destruction_observed'] = True
                elif change == 'observer-reset': observation['observer_reset_qualified'] = True
                elif change == 'extra-task-release': observation['own_task_refs_released'] = 3
                elif change == 'non-integer-count': observation['own_thread_refs_released'] = True
                elif change == 'wrong-scope': observation['scope'] = 'all-contexts-retired'
                else: broken['format'] = 10
                with self.subTest(case=index, change=change), self.assertRaises(ValueError):
                    f.validate_result(broken, self.binding)
        # A valid receipt from the opt-in cannot silently widen an old profile.
        for row in result['cases'][-2:]:
            with self.assertRaises(ValueError):
                f.validate_native_replacement(row['native'], row['replacement_output'], name=row['name'])

    def test_owned_context_selection_extends_same_five_cases_with_unchanged_aggregate_bound(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True, directory_enumeration=True,
            path_queries=True, ordinary_replacement=True, ordinary_replacement_closed_stderr=True,
            ordinary_context_lifecycle=True)
        expected = OrdinaryContextLifecycleReceiptControls.result(self.binding)
        with mock.patch.object(f, 'run_case', side_effect=copy.deepcopy(expected['cases'])) as run_case:
            result = f.run_cases(self.root, {'initial_macho': self.binding}, 1001, 1001,
                memory_proc_root=12, ordinary_replacement=True, ordinary_replacement_closed_stderr=True,
                ordinary_context_lifecycle=True)
        self.assertEqual([call.args[4] for call in run_case.call_args_list],
                         [*c.CASES, c.REPLACEMENT_CASE, c.CLOSED_STDERR_CASE])
        self.assertEqual(result['format'], 11)
        for selection in (False, 1):
            with mock.patch.object(f, 'run_case') as run_case, self.assertRaises(ValueError):
                f.run_cases(self.root, {'initial_macho': self.binding}, 1001, 1001, memory_proc_root=12,
                    ordinary_replacement=True, ordinary_replacement_closed_stderr=True,
                    ordinary_context_lifecycle=selection)
            run_case.assert_not_called()
        for row in result['cases'][-2:]:
            observed = row['native_exec_observation']
            observed['events'] = [{**observed['events'][0], 'generation': generation} for generation in range(1, 19)]
            observed['captures'][0]['generation'] = 9
            observed['captures'][1]['generation'] = 18
            for sample in observed['samples']: sample['generation'] = 18
            observed['detach']['generation'] = 18
        f.validate_result(result, self.binding)
        size = len(c.encoded(result))
        self.assertLess(size, f.MAX_CLOSED_STDERR_RESULT)
        with mock.patch.object(f, 'MAX_CLOSED_STDERR_RESULT', size - 1), self.assertRaises(ValueError):
            f.validate_result(result, self.binding)

    def test_native_destruction_selection_binds_core_and_inventory_without_rewriting_history(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True, directory_enumeration=True,
            path_queries=True, ordinary_replacement=True, ordinary_replacement_closed_stderr=True,
            ordinary_context_lifecycle=True, predecessor_native_destruction=True)
        self.assertEqual(self.binding['format'], 10)
        self.stage()
        for change in ('old-format', 'missing-lifecycle', 'non-bool', 'false-selection'):
            broken = copy.deepcopy(self.binding)
            if change == 'old-format': broken['format'] = 9
            elif change == 'missing-lifecycle': del broken['ordinary_context_lifecycle']
            elif change == 'non-bool': broken['predecessor_native_destruction'] = 1
            else: broken['predecessor_native_destruction'] = False
            with self.subTest(change=change), self.assertRaises(ValueError): c.validate_binding(broken)
        for selected in ('core', 'inventory'):
            core, inventory = copy.deepcopy(self.core_receipt), copy.deepcopy(self.core_inventory)
            del (core if selected == 'core' else inventory)['predecessor_native_destruction']
            with self.subTest(source=selected), self.assertRaises(ValueError):
                c.validate_core_profile(self.binding, core, inventory)
        historical = copy.deepcopy(self.binding)
        historical.pop('predecessor_native_destruction'); historical['format'] = 9
        c.validate_binding(historical)
        f.validate_result(OrdinaryContextLifecycleReceiptControls.result(historical), historical)
        with self.assertRaises(ValueError):
            c.validate_core_profile(historical, self.core_receipt, self.core_inventory)

    def test_inverse_lifetime_selection_has_its_own_bound_profile_without_downgrade(self):
        builder = load('initial_inverse_lifetime_build_controls', HERE / 'build.py')
        options = {'regular_file_read': True, 'directory_descriptions': True, 'directory_enumeration': True,
                   'path_queries': True, 'ordinary_replacement': True}
        self.assertEqual(builder.build_profile(True, **options, ordinary_inverse_lifetime=True),
                         builder.build_profile(True, **options))
        for changed in ({**options, 'ordinary_replacement': False, 'ordinary_inverse_lifetime': True},
                        {**options, 'ordinary_replacement_closed_stderr': True, 'ordinary_inverse_lifetime': True},
                        {**options, 'ordinary_replacement_closed_stderr': True, 'ordinary_context_lifecycle': True,
                         'ordinary_inverse_lifetime': True}, {**options, 'ordinary_inverse_lifetime': 1}):
            with self.subTest(options=changed), self.assertRaises(ValueError): builder.build_profile(True, **changed)
        self.streams_binding(**options, ordinary_inverse_lifetime=True)
        self.assertEqual(self.binding['format'], 11)
        self.stage()
        for change in ('old-format', 'missing-replacement', 'non-bool', 'false', 'closed-stderr', 'old-lifecycle'):
            broken = copy.deepcopy(self.binding)
            if change == 'old-format': broken['format'] = 10
            elif change == 'missing-replacement': del broken['ordinary_replacement']
            elif change == 'non-bool': broken['ordinary_inverse_lifetime'] = 1
            elif change == 'false': broken['ordinary_inverse_lifetime'] = False
            elif change == 'closed-stderr': broken['ordinary_replacement_closed_stderr'] = True
            else: broken.update(ordinary_context_lifecycle=True, predecessor_native_destruction=True)
            with self.subTest(change=change), self.assertRaises(ValueError): c.validate_binding(broken)
        for source in ('core', 'inventory'):
            core, inventory = copy.deepcopy(self.core_receipt), copy.deepcopy(self.core_inventory)
            del (core if source == 'core' else inventory)['ordinary_inverse_lifetime']
            with self.subTest(source=source), self.assertRaises(ValueError):
                c.validate_core_profile(self.binding, core, inventory)
        historical = copy.deepcopy(self.binding)
        del historical['ordinary_inverse_lifetime']; historical['format'] = 7
        c.validate_binding(historical)
        f.validate_result(OrdinaryReplacementReceiptControls.result(historical), historical)
        with self.assertRaises(ValueError):
            c.validate_core_profile(historical, self.core_receipt, self.core_inventory)

    def test_inverse_lifetime_receipt_rejects_incomplete_order_controls_and_unjoined_owners(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True, directory_enumeration=True,
            path_queries=True, ordinary_replacement=True, ordinary_inverse_lifetime=True)
        result = InverseLifetimeReceiptControls.result(self.binding)
        f.validate_result(result, self.binding)
        observation = result['cases'][-1]['native']['ordinary_replacement']['ordinary_inverse_lifetime']
        # Every positive observation is necessary, including weak-context life
        # while the old pair is retained and expiration after its actual frees.
        for key, observed in observation.items():
            if type(observed) is not bool:
                continue
            for invalid in (not observed, int(observed)):
                broken = copy.deepcopy(result)
                broken['cases'][-1]['native']['ordinary_replacement']['ordinary_inverse_lifetime'][key] = invalid
                with self.subTest(key=key, invalid=invalid), self.assertRaises(ValueError):
                    f.validate_result(broken, self.binding)
        mutations = {'format': 2, 'scope': 'all-native-contexts', 'native_process': 42, 'process_identity': 8,
            'attempt': 2, 'image_sequence': 2, 'current_free_phase': 'before-guest-resume',
            'predecessor_free_phase': 'after-guest-exit', 'own_task_refs_released': 1,
            'own_thread_refs_released': True, 'raw_address': 1234}
        for key, invalid in mutations.items():
            broken = copy.deepcopy(result)
            broken['cases'][-1]['native']['ordinary_replacement']['ordinary_inverse_lifetime'][key] = invalid
            with self.subTest(key=key), self.assertRaises(ValueError): f.validate_result(broken, self.binding)
        broken = copy.deepcopy(result)
        del broken['cases'][-1]['native']['ordinary_replacement']['ordinary_inverse_lifetime']
        with self.assertRaises(ValueError): f.validate_result(broken, self.binding)
        row = result['cases'][-1]
        with self.assertRaises(ValueError):
            f.validate_native_replacement(row['native'], row['replacement_output'], name=row['name'])

    def test_inverse_lifetime_remains_joined_to_normal_exit_and_independent_cleanup(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True, directory_enumeration=True,
            path_queries=True, ordinary_replacement=True, ordinary_inverse_lifetime=True)
        result = InverseLifetimeReceiptControls.result(self.binding)
        f.validate_result(result, self.binding)
        for change in ('child-status', 'guest-done', 'owner-retired', 'registries-retired', 'client-reaped',
                       'supervisor-cleanup', 'namespace-cleanup', 'missing-phase', 'old-case', 'old-result'):
            broken = copy.deepcopy(result)
            row = broken['cases'][-1]
            if change == 'child-status': row['native']['child_status'] = 256
            elif change == 'guest-done': row['native']['ordinary_replacement']['post_guest_done'] = False
            elif change == 'owner-retired': row['native']['ordinary_replacement']['replacement_owner_retired'] = False
            elif change == 'registries-retired': row['native']['registries_retired'] = False
            elif change == 'client-reaped': row['native']['client_reaped'] = False
            elif change == 'supervisor-cleanup': row['terminal']['child_reaped'] = False
            elif change == 'namespace-cleanup': row['namespace_retired'] = False
            elif change == 'missing-phase':
                del row['native']['ordinary_replacement']['ordinary_inverse_lifetime']['current_free_phase']
            elif change == 'old-case': row['name'] = row['native']['case'] = c.REPLACEMENT_CASE
            else: broken['format'] = 12
            with self.subTest(change=change), self.assertRaises(ValueError): f.validate_result(broken, self.binding)

    def test_inverse_lifetime_runs_four_selected_cases_with_the_existing_replacement_bound(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True, directory_enumeration=True,
            path_queries=True, ordinary_replacement=True, ordinary_inverse_lifetime=True)
        expected = InverseLifetimeReceiptControls.result(self.binding)
        with mock.patch.object(f, 'run_case', side_effect=copy.deepcopy(expected['cases'])) as run_case:
            result = f.run_cases(self.root, {'initial_macho': self.binding}, 1001, 1001,
                memory_proc_root=12, ordinary_replacement=True, ordinary_inverse_lifetime=True)
        self.assertEqual([call.args[4] for call in run_case.call_args_list], [*c.CASES, c.INVERSE_LIFETIME_CASE])
        self.assertEqual(result['format'], 13)
        self.assertIs(result['ordinary_inverse_lifetime_observed'], True)
        self.assertNotIn('ordinary_context_lifecycle_observed', result)
        self.assertNotIn('predecessor_native_destruction_observed', result)
        self.assertNotIn('ordinary_replacement_closed_stderr_qualified', result)
        for selection in (False, 1):
            with mock.patch.object(f, 'run_case') as run_case, self.assertRaises(ValueError):
                f.run_cases(self.root, {'initial_macho': self.binding}, 1001, 1001,
                    memory_proc_root=12, ordinary_replacement=True, ordinary_inverse_lifetime=selection)
            run_case.assert_not_called()
        broken = copy.deepcopy(result)
        broken['cases'].append(copy.deepcopy(broken['cases'][-1])); broken['case_count'] = 5
        with self.assertRaises(ValueError): f.validate_result(broken, self.binding)
        row = result['cases'][-1]['native_exec_observation']
        row['events'] = [{**row['events'][0], 'generation': generation} for generation in range(1, 19)]
        row['captures'][0]['generation'] = 9; row['captures'][1]['generation'] = 18
        for sample in row['samples']: sample['generation'] = 18
        row['detach']['generation'] = 18
        f.validate_result(result, self.binding)
        size = len(c.encoded(result))
        self.assertLess(size, f.MAX_REPLACEMENT_RESULT)
        with mock.patch.object(f, 'MAX_REPLACEMENT_RESULT', size - 1), self.assertRaises(ValueError):
            f.validate_result(result, self.binding)

    def test_native_destruction_requires_two_exact_frees_and_active_controls(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True, directory_enumeration=True,
            path_queries=True, ordinary_replacement=True, ordinary_replacement_closed_stderr=True,
            ordinary_context_lifecycle=True, predecessor_native_destruction=True)
        result = NativeDestructionReceiptControls.result(self.binding)
        f.validate_result(result, self.binding)
        for index in (-2, -1):
            for change in ('missing-proof', 'old-version', 'wrong-mechanism', 'wrong-scope', 'wrong-phase',
                           'forwarding_control', 'retained_negative_control', 'task_freed', 'thread_freed',
                           'non-bool', 'missing-claim', 'extra-address', 'old-result'):
                broken = copy.deepcopy(result)
                observation = broken['cases'][index]['native']['ordinary_replacement']['ordinary_context_lifecycle']
                proof = observation['native_destruction']
                if change == 'missing-proof': del observation['native_destruction']
                elif change == 'old-version': observation['format'] = 1
                elif change == 'wrong-mechanism': proof['mechanism'] = 'reference-release'
                elif change == 'wrong-scope': proof['scope'] = 'all-native-objects'
                elif change == 'wrong-phase': proof['phase'] = 'during-release'
                elif change == 'non-bool': proof['task_freed'] = 1
                elif change == 'missing-claim': observation['predecessor_final_destruction_observed'] = False
                elif change == 'extra-address': proof['address'] = 42
                elif change == 'old-result': broken['format'] = 11
                else: proof[change] = False
                with self.subTest(case=index, change=change), self.assertRaises(ValueError):
                    f.validate_result(broken, self.binding)
        historical = OrdinaryContextLifecycleReceiptControls.result(self.binding)
        with self.assertRaises(ValueError): f.validate_result(historical, self.binding)
        for row in result['cases'][-2:]:
            with self.assertRaises(ValueError):
                f.validate_native_replacement(row['native'], row['replacement_output'], name=row['name'],
                                              ordinary_context_lifecycle=True)

    def test_post_exit_native_destruction_remains_bound_to_normal_exit_and_cleanup(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True, directory_enumeration=True,
            path_queries=True, ordinary_replacement=True, ordinary_replacement_closed_stderr=True,
            ordinary_context_lifecycle=True, predecessor_native_destruction=True)
        result = NativeDestructionReceiptControls.result(self.binding, phase='after-guest-exit')
        f.validate_result(result, self.binding)
        for index in (-2, -1):
            for change in ('child-status', 'guest-done', 'owner-retired', 'registries-retired',
                           'supervisor-cleanup', 'namespace-cleanup'):
                broken = copy.deepcopy(result)
                row = broken['cases'][index]
                if change == 'child-status': row['native']['child_status'] = 256
                elif change == 'guest-done': row['native']['ordinary_replacement']['post_guest_done'] = False
                elif change == 'owner-retired': row['native']['ordinary_replacement']['replacement_owner_retired'] = False
                elif change == 'registries-retired': row['native']['registries_retired'] = False
                elif change == 'supervisor-cleanup': row['terminal']['child_reaped'] = False
                else: row['namespace_retired'] = False
                with self.subTest(case=index, change=change), self.assertRaises(ValueError):
                    f.validate_result(broken, self.binding)

    def test_native_destruction_extends_the_same_five_cases_with_bounded_evidence(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True, directory_enumeration=True,
            path_queries=True, ordinary_replacement=True, ordinary_replacement_closed_stderr=True,
            ordinary_context_lifecycle=True, predecessor_native_destruction=True)
        expected = NativeDestructionReceiptControls.result(self.binding)
        with mock.patch.object(f, 'run_case', side_effect=copy.deepcopy(expected['cases'])) as run_case:
            result = f.run_cases(self.root, {'initial_macho': self.binding}, 1001, 1001,
                memory_proc_root=12, ordinary_replacement=True, ordinary_replacement_closed_stderr=True,
                ordinary_context_lifecycle=True)
        self.assertEqual([call.args[4] for call in run_case.call_args_list],
                         [*c.CASES, c.REPLACEMENT_CASE, c.CLOSED_STDERR_CASE])
        self.assertEqual(result['format'], 12)
        self.assertIs(result['predecessor_native_destruction_observed'], True)
        self.assertLess(len(c.encoded(result)) - len(c.encoded(
            OrdinaryContextLifecycleReceiptControls.result(self.binding))), 1024)
        for row in result['cases'][-2:]:
            observed = row['native_exec_observation']
            observed['events'] = [{**observed['events'][0], 'generation': generation} for generation in range(1, 19)]
            observed['captures'][0]['generation'] = 9
            observed['captures'][1]['generation'] = 18
            for sample in observed['samples']: sample['generation'] = 18
            observed['detach']['generation'] = 18
        f.validate_result(result, self.binding)
        size = len(c.encoded(result))
        self.assertLess(size, f.MAX_CLOSED_STDERR_RESULT)
        with mock.patch.object(f, 'MAX_CLOSED_STDERR_RESULT', size - 1), self.assertRaises(ValueError):
            f.validate_result(result, self.binding)

    def test_ordinary_replacement_receipt_requires_exact_capture_and_default_cases(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True,
                             directory_enumeration=True, path_queries=True, ordinary_replacement=True)
        result = OrdinaryReplacementReceiptControls.result(self.binding)
        f.validate_result(result, self.binding)
        self.assertLessEqual(len(c.encoded(result)), f.MAX_REPLACEMENT_RESULT)
        for change in ('missing-baseline', 'missing-capture', 'extra-capture', 'wrong-memory',
                       'wrong-image', 'old-signing', 'wrong-credential', 'tainted', 'wrong-groups',
                       'missing-null', 'aliased-null', 'null-on-baseline', 'missing-slots',
                       'wrong-slot-attempt', 'wrong-slot-source', 'closed-slot', 'slot-quiescence',
                       'slots-on-baseline', 'missing-admit', 'missing-confirm', 'swapped-phases',
                       'wrong-confirm-attempt', 'wrong-confirm-source', 'changed-confirm-flags', 'pending'):
            broken = copy.deepcopy(result)
            row = broken['cases'][-1]
            observed = row['native']['ordinary_replacement']
            if change == 'missing-baseline': broken['cases'].pop(0)
            elif change == 'missing-capture': row['replacement_image_memory_transport']['capture_count'] = 0
            elif change == 'extra-capture': row['replacement_image_memory_transport']['capture_count'] = 2
            elif change == 'wrong-memory': observed['replacement_image_memory']['memory_inode'] += 1
            elif change == 'wrong-image': row['replacement_image'] = self.binding['images']['signed']
            elif change == 'old-signing':
                row['native']['signing_generation'] = observed['signing_generation'] = observed['signing_initial_generation']
            elif change == 'wrong-credential': observed['replacement_credentials']['saved_gid'] = 502
            elif change == 'tainted': observed['initial_credentials']['tainted'] = True
            elif change == 'wrong-groups': observed['replacement_credentials']['supplementary_groups'] = [503]
            elif change == 'missing-null': del row['external']['startup_null_inventory']
            elif change == 'aliased-null':
                row['external']['startup_null_fds'] = row['external']['memory_owner_channel_fds']
                row['external']['startup_null_inventory']['descriptor'] = row['external']['startup_null_fds'][0]
            elif change == 'null-on-baseline':
                broken['cases'][0]['external']['startup_null_fds'] = row['external']['startup_null_fds']
            elif change == 'missing-slots': del row['replacement_standard_slots']
            elif change == 'wrong-slot-attempt': row['replacement_standard_slots']['admit']['attempt'] += 1
            elif change == 'wrong-slot-source': row['replacement_standard_slots']['admit']['source_identity'][1] += 1
            elif change == 'closed-slot':
                row['replacement_standard_slots']['confirm']['slots'][0] = dict.fromkeys(f.server.STANDARD_SLOT_FIELDS, 0)
            elif change == 'slot-quiescence': row['replacement_standard_slots']['confirm']['quiescence_qualified'] = True
            elif change == 'slots-on-baseline': broken['cases'][0]['replacement_standard_slots'] = row['replacement_standard_slots']
            elif change == 'missing-admit': del row['replacement_standard_slots']['admit']
            elif change == 'missing-confirm': row['replacement_standard_slots']['confirm'] = None
            elif change == 'swapped-phases':
                slots = row['replacement_standard_slots']
                slots['admit'], slots['confirm'] = slots['confirm'], slots['admit']
            elif change == 'wrong-confirm-attempt': row['replacement_standard_slots']['confirm']['attempt'] += 1
            elif change == 'wrong-confirm-source': row['replacement_standard_slots']['confirm']['source_identity'][1] += 1
            elif change == 'changed-confirm-flags': row['replacement_standard_slots']['confirm']['slots'][0]['status_flags'] |= os.O_NONBLOCK
            else: observed['completed_idle'] = False
            with self.subTest(change=change), self.assertRaises(ValueError): f.validate_result(broken, self.binding)

    def test_ordinary_replacement_opt_in_calls_only_the_added_case_with_capture(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True,
                             directory_enumeration=True, path_queries=True, ordinary_replacement=True)
        expected = OrdinaryReplacementReceiptControls.result(self.binding)
        with mock.patch.object(f, 'run_case', side_effect=copy.deepcopy(expected['cases'])) as run_case:
            result = f.run_cases(self.root, {'initial_macho': self.binding}, 1001, 1001,
                                 memory_proc_root=12, ordinary_replacement=True)
        f.validate_result(result, self.binding)
        self.assertEqual([call.args[4] for call in run_case.call_args_list],
                         [*c.CASES, c.REPLACEMENT_CASE])
        self.assertEqual([call.kwargs.get('replacement_memory', False) for call in run_case.call_args_list],
                         [False, False, False, True])
        with mock.patch.object(f, 'run_case') as run_case, self.assertRaises(ValueError):
            f.run_cases(self.root, {'initial_macho': self.binding}, 1001, 1001, memory_proc_root=12)
        run_case.assert_not_called()

    def test_native_exec_evidence_joins_kernel_events_captures_samples_and_detach(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True,
                             directory_enumeration=True, path_queries=True, ordinary_replacement=True)
        result = OrdinaryReplacementReceiptControls.result(self.binding)
        f.validate_result(result, self.binding)
        # Layout retries are native events, not new guest image sequences.
        largest = copy.deepcopy(result)
        observed = largest['cases'][-1]['native_exec_observation']
        event = observed['events'][0]
        observed['events'] = [{**event, 'generation': generation} for generation in range(1, 19)]
        observed['captures'][0]['generation'] = 9
        observed['captures'][1]['generation'] = 18
        for sample in observed['samples']:
            sample['generation'] = 18
        observed['detach']['generation'] = 18
        f.validate_result(largest, self.binding)
        self.assertLessEqual(len(c.encoded(largest)), f.MAX_REPLACEMENT_RESULT)
        for change in ('missing', 'old-format', 'baseline', 'source', 'outer-child', 'inner-child',
                       'tracer-process', 'tracer-thread',
                       'synthetic-trap', 'non-main-exec', 'repeated-generation', 'too-many-events',
                       'stale-capture', 'wrong-memory', 'unconsumed-event', 'missing-sample',
                       'reversed-phases', 'wrong-attempt', 'sample-not-stopped', 'sample-generation',
                       'sample-group-stop', 'sample-exec-event',
                       'detach-failure', 'detach-boolean', 'detach-child', 'detach-generation',
                       'mask-not-restored', 'quiescence', 'mach-retirement', 'restricted'):
            broken = copy.deepcopy(result)
            row = broken['cases'][-1]
            observed = row['native_exec_observation']
            if change == 'missing': del row['native_exec_observation']
            elif change == 'old-format': broken['format'] = 8
            elif change == 'baseline': broken['cases'][0]['native_exec_observation'] = observed
            elif change == 'source': observed['source_identity'][1] += 1
            elif change == 'outer-child': observed['outer_child_pid'] += 1
            elif change == 'inner-child': observed['child_pid'] += 1
            elif change == 'tracer-process': observed['tracer_pid'] += 1
            elif change == 'tracer-thread': observed['tracer_tid'] += 1
            elif change == 'synthetic-trap': observed['events'][1]['wait_status'] = (signal.SIGTRAP << 8) | 0x7f
            elif change == 'non-main-exec': observed['events'][1]['former_tid'] += 1
            elif change == 'repeated-generation': observed['events'][1]['generation'] = 1
            elif change == 'too-many-events': observed['events'] *= 5
            elif change == 'stale-capture': observed['captures'][1]['generation'] = observed['captures'][0]['generation']
            elif change == 'wrong-memory': observed['captures'][1]['memory_identity'][1] += 1
            elif change == 'unconsumed-event': observed['events'].append({**observed['events'][-1], 'generation': 5})
            elif change == 'missing-sample': observed['samples'].pop()
            elif change == 'reversed-phases': observed['samples'].reverse()
            elif change == 'wrong-attempt': observed['samples'][1]['attempt'] += 1
            elif change == 'sample-not-stopped': observed['samples'][1]['wait_status'] = 0
            elif change == 'sample-generation': observed['samples'][1]['generation'] -= 1
            elif change == 'sample-group-stop': observed['samples'][1]['wait_status'] = (128 << 16) | (signal.SIGSTOP << 8) | 0x7f
            elif change == 'sample-exec-event': observed['samples'][1]['wait_status'] = (4 << 16) | (signal.SIGTRAP << 8) | 0x7f
            elif change == 'detach-failure': observed['detach']['result'] = -1
            elif change == 'detach-boolean': observed['detach']['result'] = False
            elif change == 'detach-child': observed['detach']['child_pid'] += 1
            elif change == 'detach-generation': observed['detach']['generation'] -= 1
            elif change == 'mask-not-restored': observed['signal_mask_restored'] = False
            elif change == 'quiescence': observed['continuous_quiescence_qualified'] = True
            elif change == 'mach-retirement': observed['mach_observer_retirement_qualified'] = True
            elif change == 'restricted': observed['restricted_startup_qualified'] = True
            with self.subTest(change=change), self.assertRaises(ValueError):
                f.validate_result(broken, self.binding)

    def test_startup_streams_profile_is_bound_through_build_and_staging(self):
        original = copy.deepcopy(self.binding)
        builder = load('initial_streams_build_controls', HERE / 'build.py')
        self.assertEqual(builder.build_profile(),
                         (builder.CONFIGURATION, builder.POLICY_CALLER_MODE, builder.POLICY_CALLER_DEFINES))
        self.assertNotIn('-DDARLING_TEST_STARTUP_PIPE_STREAMS=ON', builder.build_profile()[0])
        self.streams_binding()
        self.assertEqual(self.binding['format'], 2)
        self.assertIs(self.binding['startup_pipe_streams'], True)
        self.assertNotEqual(self.binding['core_receipt'], original['core_receipt'])
        c.verify_payload(self.binding, self.stage())
        c.validate_binding(original)
        for field, replacement in (('format', 1), ('startup_pipe_streams', False),
                                   ('startup_pipe_streams', 1)):
            changed = copy.deepcopy(self.binding); changed[field] = replacement
            with self.subTest(field=field, replacement=replacement), self.assertRaises(ValueError):
                c.validate_binding(changed)

    def test_stream_profile_requires_matching_guest_runtime_and_core_receipt(self):
        self.streams_binding()
        for key, replacement in (('startup_pipe_streams', False),
                                  ('configuration', ['-DDARLING_TEST_STARTUP_PIPE_STREAMS=OFF']),
                                  ('policy_caller', {'mode': 'caller-memory', 'defines': []})):
            inventory = copy.deepcopy(self.core_inventory); inventory[key] = replacement
            with self.subTest(key=key), self.assertRaises(ValueError):
                c.validate_core_profile(self.binding, self.core_receipt, inventory)
        core = copy.deepcopy(self.core_receipt); del core['startup_pipe_streams']
        with self.assertRaises(ValueError):
            c.validate_core_profile(self.binding, core, self.core_inventory)
        historical = copy.deepcopy(self.binding)
        del historical['startup_pipe_streams']; historical['format'] = 1
        with self.assertRaises(ValueError):
            c.validate_core_profile(historical, self.core_receipt, self.core_inventory)

    def test_stream_build_cannot_accept_historical_execution_result(self):
        self.streams_binding()
        result = {'format': 2, 'status': 'completed', 'binding': c.reference(c.encoded(self.binding)),
                  'case_count': 3, 'cases': [], 'initial_macho_joined': True,
                  'macho_initial_execution_qualified': True, **{key: False for key in c.FALSE_SCOPES}}
        with self.assertRaisesRegex(ValueError, 'startup-stream profile'):
            f.validate_result(result, self.binding)

    def test_file_profile_is_explicit_composed_and_bound_through_staging(self):
        builder = load('initial_files_build_controls', HERE / 'build.py')
        for streams, files in ((False, True), (True, 1), (1, True)):
            with self.subTest(streams=streams, files=files), self.assertRaises(ValueError):
                builder.build_profile(streams, regular_file_read=files)
        for configuration, mode, defines in (builder.build_profile(), builder.build_profile(True)):
            self.assertNotIn('-DDARLING_TEST_PUBLIC_FILE_READ=ON', configuration)
            self.assertNotEqual(mode, 'caller-files')
            self.assertNotIn('-DDARLING_POLICY_PUBLIC_FILE_READ=1', defines)
        self.streams_binding(regular_file_read=True)
        self.assertEqual(self.binding['format'], 3)
        self.assertIs(self.binding['regular_file_read'], True)
        c.verify_payload(self.binding, self.stage())
        for field, replacement in (('format', 2), ('regular_file_read', False),
                                   ('regular_file_read', 1), ('startup_pipe_streams', False)):
            changed = copy.deepcopy(self.binding); changed[field] = replacement
            with self.subTest(field=field), self.assertRaises(ValueError):
                c.validate_binding(changed)
        changed = copy.deepcopy(self.binding); del changed['startup_pipe_streams']
        with self.assertRaises(ValueError): c.validate_binding(changed)

    def test_file_profile_requires_matching_composed_runtime_and_guest(self):
        self.streams_binding(regular_file_read=True)
        for option in ('DARLING_TEST_STARTUP_PIPE_STREAMS', 'DARLING_TEST_PUBLIC_FILE_OPEN',
                       'DARLING_TEST_PUBLIC_FILE_READ'):
            for replacement in ([], ['-D' + option + '=OFF'], ['-D' + option + '=ON'] * 2):
                inventory = copy.deepcopy(self.core_inventory)
                inventory['configuration'] = [item for item in inventory['configuration']
                    if not item.startswith('-D' + option + '=')] + replacement
                with self.subTest(option=option, replacement=replacement), self.assertRaises(ValueError):
                    c.validate_core_profile(self.binding, self.core_receipt, inventory)
        for key in ('regular_file_read', 'policy_caller'):
            inventory = copy.deepcopy(self.core_inventory)
            inventory[key] = False if key == 'regular_file_read' else {'mode': 'caller-streams', 'defines': []}
            with self.subTest(key=key), self.assertRaises(ValueError):
                c.validate_core_profile(self.binding, self.core_receipt, inventory)
        core = copy.deepcopy(self.core_receipt); del core['regular_file_read']
        with self.assertRaises(ValueError): c.validate_core_profile(self.binding, core, self.core_inventory)
        old = copy.deepcopy(self.binding); old['format'] = 2; del old['regular_file_read']
        with self.assertRaises(ValueError): c.validate_core_profile(old, self.core_receipt, self.core_inventory)

    def test_file_result_requires_new_bound_receipt_and_all_three_owned_images(self):
        self.streams_binding(regular_file_read=True)
        value = RegularFileReceiptControls.result(self.binding)
        f.validate_result(value, self.binding)
        self.assertLessEqual(len(c.encoded(value)), f.MAX_RESULT)
        with self.assertRaises(ValueError): f.validate_result(value)
        for change in ('old-format', 'missing-qualification', 'old-binding', 'negative-owner', 'widened'):
            altered, binding = copy.deepcopy(value), copy.deepcopy(self.binding)
            if change == 'old-format':
                altered['format'] = 3
            elif change == 'missing-qualification':
                del altered['regular_file_read_qualified']
            elif change == 'old-binding':
                binding['format'] = 2; del binding['regular_file_read']
                altered['binding'] = c.reference(c.encoded(binding))
            elif change == 'negative-owner':
                altered['cases'][1]['native']['initial_image_memory']['owner_retired'] = False
            else:
                altered['public_guest_file_syscalls_qualified'] = True
            with self.subTest(change=change), self.assertRaises(ValueError): f.validate_result(altered, binding)

    def test_directory_profile_cannot_be_implied_or_mixed_with_old_bindings(self):
        builder = load('initial_directories_build_controls', HERE / 'build.py')
        for streams, files, directories in ((True, False, True), (False, True, True), (True, True, 1)):
            with self.subTest(selection=(streams, files, directories)), self.assertRaises(ValueError):
                builder.build_profile(streams, regular_file_read=files, directory_descriptions=directories)
        old_configuration, old_mode, old_defines = builder.build_profile(True, regular_file_read=True)
        self.assertNotIn('-DDARLING_TEST_PUBLIC_DIRECTORY=ON', old_configuration)
        self.assertEqual(old_mode, 'caller-files')
        self.assertNotIn('-DDARLING_POLICY_PUBLIC_DIRECTORY=1', old_defines)
        self.streams_binding(regular_file_read=True, directory_descriptions=True)
        self.assertEqual(self.binding['format'], 4)
        c.verify_payload(self.binding, self.stage())
        for field, replacement in (('format', 3), ('directory_descriptions', False),
                                   ('directory_descriptions', 1), ('regular_file_read', False)):
            changed = copy.deepcopy(self.binding); changed[field] = replacement
            with self.subTest(field=field, replacement=replacement), self.assertRaises(ValueError):
                c.validate_binding(changed)
        for change in ('missing-flag', 'duplicate-flag', 'old-caller', 'missing-define', 'missing-core'):
            core, inventory = copy.deepcopy(self.core_receipt), copy.deepcopy(self.core_inventory)
            if change == 'missing-flag':
                inventory['configuration'].remove('-DDARLING_TEST_PUBLIC_DIRECTORY=ON')
            elif change == 'duplicate-flag':
                inventory['configuration'].append('-DDARLING_TEST_PUBLIC_DIRECTORY=ON')
            elif change == 'old-caller':
                inventory['policy_caller']['mode'] = 'caller-files'
            elif change == 'missing-define':
                inventory['policy_caller']['defines'].remove('-DDARLING_POLICY_PUBLIC_DIRECTORY=1')
            else:
                del core['directory_descriptions']
            with self.subTest(change=change), self.assertRaises(ValueError):
                c.validate_core_profile(self.binding, core, inventory)
        old = copy.deepcopy(self.binding); old['format'] = 3; del old['directory_descriptions']
        c.validate_binding(old)
        with self.assertRaises(ValueError): c.validate_core_profile(old, self.core_receipt, self.core_inventory)

    def test_directory_result_requires_new_profile_marker_and_all_case_joins(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True)
        result = DirectoryReceiptControls.result(self.binding)
        f.validate_result(result, self.binding)
        self.assertLessEqual(len(c.encoded(result)), f.MAX_RESULT)
        with self.assertRaises(ValueError): f.validate_result(result)
        for change in ('old-format', 'missing-qualification', 'missing-marker', 'old-output-hash',
                       'negative-marker', 'missing-case-field', 'old-binding', 'widened'):
            altered, binding = copy.deepcopy(result), copy.deepcopy(self.binding)
            if change == 'old-format': altered['format'] = 4
            elif change == 'missing-qualification': del altered['directory_descriptions_qualified']
            elif change == 'missing-marker': altered['cases'][0]['directory_output'] = None
            elif change == 'old-output-hash':
                altered['cases'][0]['native']['startup_streams'] = RegularFileReceiptControls.native()['startup_streams']
            elif change == 'negative-marker': altered['cases'][1]['directory_output'] = f.DIRECTORIES
            elif change == 'missing-case-field': del altered['cases'][2]['directory_output']
            elif change == 'old-binding':
                binding['format'] = 3; del binding['directory_descriptions']
                altered['binding'] = c.reference(c.encoded(binding))
            else: altered['public_guest_file_syscalls_qualified'] = True
            with self.subTest(change=change), self.assertRaises(ValueError): f.validate_result(altered, binding)

    def test_path_query_profile_requires_coherent_build_binding_and_prerequisites(self):
        builder = load('initial_path_query_build_controls', HERE / 'build.py')
        profile = {'regular_file_read': True, 'directory_descriptions': True, 'directory_enumeration': True}
        original = builder.build_profile(True, **profile)
        selected = builder.build_profile(True, **profile, path_queries=True)
        self.assertEqual(selected, (original[0] + ('-DDARLING_TEST_PUBLIC_PATH_QUERIES=ON',),
            'caller-path-queries', original[2] + ('-DDARLING_POLICY_PUBLIC_PATH_QUERIES=1',)))
        self.assertEqual(builder.build_profile(True, **profile, path_queries=False), original)
        for changed in ({**profile, 'directory_enumeration': False, 'path_queries': True},
                        {**profile, 'path_queries': 1}):
            with self.subTest(profile=changed), self.assertRaises(ValueError): builder.build_profile(True, **changed)
        self.streams_binding(**profile, path_queries=True)
        self.assertEqual(self.binding['format'], 6)
        c.verify_payload(self.binding, self.stage())
        for key, value in (('format', 5), ('path_queries', False), ('path_queries', 1), ('directory_enumeration', False)):
            altered = {**self.binding, key: value}
            with self.subTest(binding=(key, value)), self.assertRaises(ValueError): c.validate_binding(altered)
        for change in ('missing-flag', 'duplicate-flag', 'old-caller', 'missing-define', 'missing-core'):
            core, inventory = copy.deepcopy(self.core_receipt), copy.deepcopy(self.core_inventory)
            if change == 'missing-flag': inventory['configuration'].remove('-DDARLING_TEST_PUBLIC_PATH_QUERIES=ON')
            elif change == 'duplicate-flag': inventory['configuration'].append('-DDARLING_TEST_PUBLIC_PATH_QUERIES=ON')
            elif change == 'old-caller': inventory['policy_caller']['mode'] = 'caller-enumeration'
            elif change == 'missing-define': inventory['policy_caller']['defines'].remove('-DDARLING_POLICY_PUBLIC_PATH_QUERIES=1')
            else: del core['path_queries']
            with self.subTest(change=change), self.assertRaises(ValueError):
                c.validate_core_profile(self.binding, core, inventory)
        old = copy.deepcopy(self.binding); old['format'] = 5; del old['path_queries']
        c.validate_binding(old)
        with self.assertRaises(ValueError): c.validate_core_profile(old, self.core_receipt, self.core_inventory)

    def test_disk_generation_binding_and_receipt(self):
        builder = load('initial_disk_profile_builder', HERE / 'build.py')
        options = dict(regular_file_read=True, directory_descriptions=True,
                       directory_enumeration=True, path_queries=True)
        old = self.streams_binding(**options)
        config, mode, defines = builder.build_profile(True, **options, disk_image_generation='b')
        self.assertEqual(mode, 'caller-path-queries')
        self.assertIn('-DCOMPONENTS=cli', config)
        self.assertIn('-DWITH_GUEST_BLKID_SNAPSHOT=ON', config)
        self.assertEqual(defines.count(c.DISK_DEFINE), 1)
        self.assertIn(c.DISK_B_DEFINE, defines)
        self.assertIn('-DDARLING_SELECTED_DISK_GENERATION=b', config)
        self.assertNotIn(c.DISK_B_DEFINE, builder.build_profile(True, **options, disk_image_generation='a')[2])
        for change in (dict(disk_image_generation='c'), dict(path_queries=False),
                       dict(ordinary_replacement=True), dict(selected_fork=True)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                builder.build_profile(True, **(options | {'disk_image_generation': 'b'} | change))

        # Synthetic bytes test admission and receipt plumbing only.
        bridge = b'\x7fELFsynthetic-bound-bridge'
        (self.core / c.DISK_BRIDGE).write_bytes(bridge)
        disk = {'disk_image_generation': 'b', 'disk_bridge': c.reference(bridge)}
        self.core_receipt.update(disk)
        libraries = {name: {'source_path': str(self.core / name), **c.reference(raw)}
                     for name, raw in (('ld-linux-x86-64.so.2', b'model loader'),
                                       ('libblkid.so.1', b'model libblkid'),
                                       (c.DISK_BRIDGE, bridge))}
        self.write(self.core, 'native-runtime.json', {'format': 1, 'libraries': libraries,
            'ldd_output_sha256': {'mldr': 'a' * 64, 'disk-image-bridge': 'b' * 64}})
        self.core_receipt['native_runtime'] = c.reference((self.core / 'native-runtime.json').read_bytes())
        self.core_inventory.update(disk, configuration=list(config))
        self.core_inventory['policy_caller'].update(mode=mode, defines=list(defines),
            linked_parser='tools/disk-image-consolidation/test-integrated-partitions.cpp')
        raw = c.pack_core_inventory(self.core_inventory)
        (self.core / 'core-build-inventory.json').write_bytes(raw)
        self.core_receipt['core_inventory'] = c.reference(raw)
        self.write(self.core, 'core-build-receipt.json', self.core_receipt)
        self.binding = c.make_binding(self.core, self.native)
        self.assertEqual(self.binding['format'], 20)
        self.assertEqual(self.binding['disk_image_generation'], 'b')
        staged = self.stage()
        c.verify_payload(self.binding, staged)
        vm = load('initial_disk_native_runtime_controls', HERE.parent / 'composefs-backing/vm-run.py')
        vm.initial_macho_runtime_matches(self.binding, staged, libraries)
        for name in (c.DISK_BRIDGE, 'libblkid.so.1'):
            changed = copy.deepcopy(libraries)
            changed.pop(name)
            with self.assertRaises(ValueError):
                vm.initial_macho_runtime_matches(self.binding, staged, changed)
        for key, value in (('disk_image_generation', 'c'), ('format', 6), ('disk_bridge', {})):
            with self.subTest(key=key), self.assertRaises(ValueError):
                c.validate_binding({**self.binding, key: value})
        with self.assertRaises(ValueError):
            c.validate_core_profile(old, self.core_receipt, self.core_inventory)
        for key in ('disk_image_generation', 'disk_bridge'):
            changed = copy.deepcopy(self.core_inventory)
            del changed[key]
            with self.assertRaises(ValueError):
                c.validate_core_profile(self.binding, self.core_receipt, changed)
        changed = copy.deepcopy(self.core_inventory)
        changed['policy_caller']['defines'].remove(c.DISK_DEFINE)
        with self.assertRaises(ValueError):
            c.validate_core_profile(self.binding, self.core_receipt, changed)
        (self.core / c.DISK_BRIDGE).write_bytes(bridge + b'changed')
        with self.assertRaises(ValueError):
            c.disk_bridge(self.binding, self.core)

        result = PathQueryReceiptControls.result(self.binding)
        result.update(format=22, disk_image_parser_qualified=True, disk_image_generation='b')
        corpus = f.disk_corpus()
        receipt = [corpus.CASE_PREFIX.decode() + path + '\t' + str(row['returncode']) +
                   '\t' + row['stdout'].hex() + '\t' + row['stderr'].hex()
                   for path, row in corpus.declarations('b').items()]
        for row in result['cases']:
            row.update(disk_image_generation='b', disk_output=receipt if row['name'] == 'signed' else None)
        stdout = ('\n'.join((f.POLICY, f.MEMORY, f.expected_stat('b'), f.STREAMS, f.FILES,
            f.DIRECTORIES, f.ENUMERATION, f.PATH_QUERIES, *receipt)) + '\n').encode()
        result['cases'][0]['native']['startup_streams'].update(
            stdout_bytes=len(stdout), stdout_sha256=c.reference(stdout)['sha256'])
        with self.assertRaises(ValueError):
            f.validate_result(result, self.binding)
        result['cases'][0]['stat_output'] = f.expected_stat('b')
        f.validate_result(result, self.binding)
        for kind in ('wrong-generation', 'missing-output', 'wrong-stream', 'refused-output'):
            changed = copy.deepcopy(result)
            if kind == 'wrong-generation': changed['cases'][0]['disk_image_generation'] = 'a'
            if kind == 'missing-output': changed['cases'][0]['disk_output'].pop()
            if kind == 'wrong-stream': changed['cases'][0]['native']['startup_streams']['stdout_sha256'] = '0' * 64
            if kind == 'refused-output': changed['cases'][1]['disk_output'] = receipt
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                f.validate_result(changed, self.binding)

    def test_selected_fork_binding_joins_only_the_path_query_build(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True,
                             directory_enumeration=True, path_queries=True)
        self.core_receipt['selected_fork'] = True
        self.core_inventory['selected_fork'] = True
        builder = load('selected_binding_build', HERE / 'build.py')
        configuration, mode, defines = builder.build_profile(True, regular_file_read=True,
            directory_descriptions=True, directory_enumeration=True, path_queries=True, selected_fork=True)
        self.core_inventory['configuration'] = list(configuration)
        self.core_inventory['policy_caller'].update(mode=mode, defines=list(defines))
        raw = c.pack_core_inventory(self.core_inventory)
        (self.core / 'core-build-inventory.json').write_bytes(raw)
        self.core_receipt['core_inventory'] = c.reference(raw)
        self.write(self.core, 'core-build-receipt.json', self.core_receipt)
        selected = c.make_binding(self.core, self.native)
        self.assertEqual((selected['format'], selected['selected_fork']), (18, True))
        c.validate_core_profile(selected, self.core_receipt, self.core_inventory)
        old = copy.deepcopy(selected); del old['selected_fork']; old['format'] = 6
        with self.assertRaises(ValueError): c.validate_core_profile(old, self.core_receipt, self.core_inventory)

    def test_path_query_receipt_requires_exact_marker_hashes_and_complete_cleanup(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True,
                             directory_enumeration=True, path_queries=True)
        result = PathQueryReceiptControls.result(self.binding)
        f.validate_result(result, self.binding)
        self.assertLessEqual(len(c.encoded(result)), f.MAX_RESULT)
        for change in ('old-format', 'missing-qualification', 'missing-marker', 'negative-marker',
                       'missing-case-field', 'old-output-hash', 'old-binding', 'incomplete-cleanup'):
            altered, binding = copy.deepcopy(result), copy.deepcopy(self.binding)
            if change == 'old-format': altered['format'] = 6
            elif change == 'missing-qualification': del altered['path_queries_qualified']
            elif change == 'missing-marker': altered['cases'][0]['path_query_output'] = None
            elif change == 'negative-marker': altered['cases'][1]['path_query_output'] = f.PATH_QUERIES
            elif change == 'missing-case-field': del altered['cases'][2]['path_query_output']
            elif change == 'old-output-hash': altered['cases'][0]['native'] = EnumerationReceiptControls.native()
            elif change == 'old-binding':
                binding['format'] = 5; del binding['path_queries']
                altered['binding'] = c.reference(c.encoded(binding))
            else: altered['cases'][0]['root_fixture_removed'] = False
            with self.subTest(change=change), self.assertRaises(ValueError): f.validate_result(altered, binding)
        with self.assertRaises(ValueError): f.validate_result(result)

    def test_enumeration_profile_requires_coherent_build_binding_and_prerequisites(self):
        builder = load('initial_enumeration_build_controls', HERE / 'build.py')
        for streams, files, directories, enumeration in ((True, True, False, True), (True, False, True, True),
                                                         (False, True, True, True), (True, True, True, 1)):
            with self.subTest(selection=(streams, files, directories, enumeration)), self.assertRaises(ValueError):
                builder.build_profile(streams, regular_file_read=files, directory_descriptions=directories,
                                      directory_enumeration=enumeration)
        old_configuration, old_mode, old_defines = builder.build_profile(True, regular_file_read=True,
                                                                        directory_descriptions=True)
        self.assertNotIn('-DDARLING_TEST_PUBLIC_ENUMERATION=ON', old_configuration)
        self.assertEqual(old_mode, 'caller-directories')
        self.assertNotIn('-DDARLING_POLICY_PUBLIC_ENUMERATION=1', old_defines)
        self.streams_binding(regular_file_read=True, directory_descriptions=True, directory_enumeration=True)
        self.assertEqual(self.binding['format'], 5)
        c.verify_payload(self.binding, self.stage())
        for field, replacement in (('format', 4), ('directory_enumeration', False),
                                   ('directory_enumeration', 1), ('directory_descriptions', False)):
            altered = copy.deepcopy(self.binding); altered[field] = replacement
            with self.subTest(field=field, replacement=replacement), self.assertRaises(ValueError):
                c.validate_binding(altered)
        for change in ('missing-flag', 'duplicate-flag', 'old-caller', 'missing-define', 'missing-core'):
            core, inventory = copy.deepcopy(self.core_receipt), copy.deepcopy(self.core_inventory)
            if change == 'missing-flag': inventory['configuration'].remove('-DDARLING_TEST_PUBLIC_ENUMERATION=ON')
            elif change == 'duplicate-flag': inventory['configuration'].append('-DDARLING_TEST_PUBLIC_ENUMERATION=ON')
            elif change == 'old-caller': inventory['policy_caller']['mode'] = 'caller-directories'
            elif change == 'missing-define': inventory['policy_caller']['defines'].remove('-DDARLING_POLICY_PUBLIC_ENUMERATION=1')
            else: del core['directory_enumeration']
            with self.subTest(change=change), self.assertRaises(ValueError):
                c.validate_core_profile(self.binding, core, inventory)
        old = copy.deepcopy(self.binding); old['format'] = 4; del old['directory_enumeration']
        c.validate_binding(old)
        with self.assertRaises(ValueError): c.validate_core_profile(old, self.core_receipt, self.core_inventory)

    def test_pam_stat_fixture_binds_only_the_standalone_enumeration_caller(self):
        builder = load('initial_pam_stat_builder_controls', HERE / 'build.py')
        options = dict(regular_file_read=True, directory_descriptions=True, directory_enumeration=True)
        configuration, mode, defines = builder.build_profile(True, **options, pam_stat_fixture=True)
        old_configuration, old_mode, old_defines = builder.build_profile(True, **options)
        self.assertEqual((configuration, mode), (old_configuration, old_mode))
        self.assertEqual(defines, (*old_defines, c.PAM_STAT_DEFINE))
        self.assertIn(c.PAM_STAT_SOURCE, c.source_names())
        for change in (dict(directory_descriptions=False), dict(directory_enumeration=False),
                       dict(path_queries=True), dict(path_queries=True, ordinary_replacement=True),
                       dict(path_queries=True, disk_image_generation='a'), dict(pam_stat_fixture=1)):
            with self.subTest(selection=change), self.assertRaises(ValueError):
                builder.build_profile(True, **{'pam_stat_fixture': True, **options, **change})

        old_binding = self.streams_binding(**options)
        pam_metadata = load('initial_pam_stat_controls', HERE.parent / 'pam_fixture_metadata.py')
        header = c.reference(pam_metadata.stat_probe_header())
        self.core_inventory.update(pam_stat_fixture=True)
        self.core_inventory['policy_caller'].update(defines=list(defines), pam_stat_header=header)
        raw = c.pack_core_inventory(self.core_inventory)
        (self.core / 'core-build-inventory.json').write_bytes(raw)
        self.core_receipt.update(pam_stat_fixture=True, pam_stat_header=header, core_inventory=c.reference(raw))
        self.write(self.core, 'core-build-receipt.json', self.core_receipt)
        self.binding = c.make_binding(self.core, self.native)
        self.assertEqual((self.binding['format'], self.binding['pam_stat_fixture']), (21, True))
        c.verify_payload(self.binding, self.stage())
        for change in (dict(format=5), dict(pam_stat_fixture=False), dict(pam_stat_fixture=1),
                       dict(path_queries=True), dict(directory_enumeration=False)):
            with self.subTest(binding=change), self.assertRaises(ValueError):
                c.validate_binding({**self.binding, **change})
        with self.assertRaises(ValueError):
            c.validate_core_profile(old_binding, self.core_receipt, self.core_inventory)
        for change in ('header', 'matched-wrong-header', 'define', 'bare-define', 'profile', 'scope'):
            core, inventory = copy.deepcopy(self.core_receipt), copy.deepcopy(self.core_inventory)
            if change in ('header', 'matched-wrong-header'):
                inventory['policy_caller']['pam_stat_header'] = c.reference(b'other header')
                if change == 'matched-wrong-header':
                    core['pam_stat_header'] = inventory['policy_caller']['pam_stat_header']
            elif change == 'define':
                inventory['policy_caller']['defines'].remove(c.PAM_STAT_DEFINE)
            elif change == 'bare-define':
                inventory['policy_caller']['defines'].append(c.PAM_STAT_MACRO)
            elif change == 'profile':
                inventory['pam_stat_fixture'] = False
            else:
                inventory['configuration'].append('-DDSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION=ON')
            with self.subTest(profile=change), self.assertRaisesRegex(ValueError, 'PAM stat fixture'):
                c.validate_core_profile(self.binding, core, inventory)

    def test_pam_stat_result_binds_signed_output_and_each_refused_case(self):
        binding = dict(self.streams_binding(regular_file_read=True, directory_descriptions=True,
                                            directory_enumeration=True), format=21, pam_stat_fixture=True)
        result = PamStatReceiptControls.result(binding)
        f.validate_result(result, binding)
        for change in ('version', 'observed', 'missing-marker', 'refused-marker', 'old-stream'):
            altered = copy.deepcopy(result)
            if change == 'version':
                altered['format'] = 6
            elif change == 'observed':
                altered['pam_stat_fixture_observed'] = False
            elif change == 'missing-marker':
                altered['cases'][0]['pam_stat_output'] = None
            elif change == 'refused-marker':
                altered['cases'][1]['pam_stat_output'] = f.PAM_STAT_INVENTORY
            else:
                altered['cases'][0]['native'] = EnumerationReceiptControls.native()
            with self.subTest(change=change), self.assertRaises(ValueError):
                f.validate_result(altered, binding)

    def test_enumeration_receipt_requires_all_markers_and_bound_profile(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True, directory_enumeration=True)
        result = EnumerationReceiptControls.result(self.binding)
        f.validate_result(result, self.binding)
        self.assertLessEqual(len(c.encoded(result)), f.MAX_RESULT)
        with self.assertRaises(ValueError): f.validate_result(result)
        for change in ('old-format', 'missing-qualification', 'missing-marker', 'old-output-hash',
                       'negative-marker', 'missing-case-field', 'old-binding', 'widened'):
            altered, binding = copy.deepcopy(result), copy.deepcopy(self.binding)
            if change == 'old-format': altered['format'] = 5
            elif change == 'missing-qualification': del altered['directory_enumeration_qualified']
            elif change == 'missing-marker': altered['cases'][0]['enumeration_output'] = None
            elif change == 'old-output-hash':
                altered['cases'][0]['native']['startup_streams'] = DirectoryReceiptControls.native()['startup_streams']
            elif change == 'negative-marker': altered['cases'][1]['enumeration_output'] = f.ENUMERATION
            elif change == 'missing-case-field': del altered['cases'][2]['enumeration_output']
            elif change == 'old-binding':
                binding['format'] = 4; del binding['directory_enumeration']
                altered['binding'] = c.reference(c.encoded(binding))
            else: altered['public_guest_file_syscalls_qualified'] = True
            with self.subTest(change=change), self.assertRaises(ValueError): f.validate_result(altered, binding)

    def test_completed_enumeration_summary_preserves_all_cases_and_markers(self):
        self.check_completed_summary(directories=True, enumeration=True)

    def test_completed_file_summary_preserves_every_case_without_truncation(self):
        self.check_completed_summary()

    def test_completed_directory_summary_preserves_both_markers_without_truncation(self):
        self.check_completed_summary(directories=True)

    def test_failed_directory_summary_exposes_rejected_stdout_without_qualification(self):
        self.streams_binding(regular_file_read=True, directory_descriptions=True)
        work = self.root / 'failed-summary-model'; (work / 'guest').mkdir(parents=True)
        result = DirectoryReceiptControls.result(self.binding)
        result.update(status='failed', startup_pipe_streams_qualified=False,
                      regular_file_read_qualified=False, directory_descriptions_qualified=False)
        signed = result['cases'][0]
        signed.update(status='failed', native=None, file_output=None, directory_output=None,
                      error='JSONDecodeError: Expecting value: line 1 column 1 (char 0)')
        binding_sha = c.reference(c.encoded(self.binding))['sha256']
        self.write(work, 'guest-input.json', {'root_commit': self.binding['root_commit'], 'initial_macho': self.binding})
        workflow = (HERE.parents[2] / '.github/workflows/initial-macho-vm.yaml').read_text()
        script = textwrap.dedent(workflow.split("<<'PY_SUMMARY'\n", 1)[1].split('\n          PY_SUMMARY', 1)[0])
        summary = work / 'step-summary.md'
        diagnostic = '*** 1:1: dserver_rpc_explicit_readonly_filesystem_open_at: BAD SEND STATUS: -9 ***'
        for raw, expected in (('', '[blank line]'), (diagnostic, diagnostic),
                              ('\x1b[31m`|<>\n' + 'x' * 500, "'/() " + 'x' * 175)):
            with self.subTest(bytes=len(raw)):
                signed['actor_diagnostics'] = {'stderr': {'text': f.STREAM_STDERR.decode()},
                    'last_record': {**c.reference(raw.encode()), 'text': raw}}
                self.write(work / 'guest', 'native.json', {'status': 'failed',
                    'initial_macho_binding_sha256': binding_sha, 'authority': {
                        'startup': {'status': 'completed'}, 'server_startup': {'status': 'completed'},
                        'initial_macho': result}})
                if summary.exists(): summary.unlink()
                observed = subprocess.run([sys.executable, '-c', script, str(work)], check=True,
                    env={**os.environ, 'GITHUB_SHA': self.binding['root_commit'], 'GITHUB_STEP_SUMMARY': str(summary)},
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                text = summary.read_text()
                self.assertLessEqual(len(text.encode()), 2048)
                self.assertNotIn('truncated', text)
                self.assertIn(f'Rejected stdout: `{expected}`.', text)
                self.assertIn('initial pipes=no; initial file reads=no; initial directories=no', text)
                self.assertIn('| signed | failed/? |', text)
                for name in ('unsigned', 'tampered'):
                    self.assertIn(f'| {name} | completed/yes |', text)
                self.assertIn(text.encode(), observed.stdout)

    def check_completed_summary(self, *, directories=False, enumeration=False):
        self.streams_binding(regular_file_read=True, directory_descriptions=directories,
                             directory_enumeration=enumeration)
        work = self.root / 'summary-model'; (work / 'guest').mkdir(parents=True)
        result = (EnumerationReceiptControls if enumeration else DirectoryReceiptControls if directories else
                  RegularFileReceiptControls).result(self.binding)
        binding_sha = c.reference(c.encoded(self.binding))['sha256']
        self.write(work, 'guest-input.json', {'root_commit': self.binding['root_commit'], 'initial_macho': self.binding})
        self.write(work / 'guest', 'native.json', {'status': 'completed', 'initial_macho_binding_sha256': binding_sha,
            'authority': {'startup': {'status': 'completed'}, 'server_startup': {'status': 'completed'},
                          'initial_macho': result}})
        self.write(work, 'report.json', {'retained_memory_anonymous_qualified': True})
        workflow = (HERE.parents[2] / '.github/workflows/initial-macho-vm.yaml').read_text()
        script = textwrap.dedent(workflow.split("<<'PY_SUMMARY'\n", 1)[1].split('\n          PY_SUMMARY', 1)[0])
        summary = work / 'step-summary.md'
        observed = subprocess.run([sys.executable, '-c', script, str(work)], check=True,
            env={**os.environ, 'GITHUB_SHA': self.binding['root_commit'], 'GITHUB_STEP_SUMMARY': str(summary)},
            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        text = summary.read_text()
        self.assertLessEqual(len(text.encode()), 3072 if enumeration else 2048)
        self.assertNotIn('truncated', text)
        self.assertIn(self.binding['root_commit'], text)
        self.assertIn(binding_sha, text)
        self.assertIn('inputs/receipt bound: yes/yes', text)
        self.assertIn('initial file reads=yes', text)
        self.assertIn(f.FILES, text)
        if directories:
            self.assertIn('initial directories=yes', text)
            self.assertIn(f.DIRECTORIES, text)
        if enumeration:
            self.assertIn('initial enumeration=yes', text)
            self.assertIn(f.ENUMERATION, text)
        self.assertIn('Owner pub/retired', text)
        for row in result['cases']:
            stream = row['native']['startup_streams']
            self.assertIn(f"| {row['name']} | completed/yes |", text)
            self.assertIn(f"{stream['stdout_bytes']}/{stream['stderr_bytes']} | yes/yes |", text)
            self.assertIn(stream['stdout_sha256'], text)
            self.assertIn(stream['stderr_sha256'], text)
        self.assertIn(text.encode(), observed.stdout)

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


    def test_selected_fork_binding_and_receipt_are_exact(self):
        builder = load('initial_selected_fork_build_controls', HERE / 'build.py')
        configuration, mode, defines = builder.build_profile(True, regular_file_read=True,
            directory_descriptions=True, directory_enumeration=True, path_queries=True, selected_fork=True)
        self.assertEqual(mode, 'caller-path-queries')
        self.assertIn('-DDARLING_TEST_ORDINARY_FORK_OPERATIONS=ON', configuration)
        self.assertIn('-DDARLING_POLICY_SELECTED_FORK=1', defines)
        self.streams_binding(regular_file_read=True, directory_descriptions=True,
                             directory_enumeration=True, path_queries=True)
        old = copy.deepcopy(self.binding)
        c.validate_binding(old)
        selected = copy.deepcopy(old)
        selected.update(format=18, selected_fork=True)
        c.validate_binding(selected)
        result = PathQueryReceiptControls.result(old)
        result['binding'] = c.reference(c.encoded(selected))
        result['format'] = 19
        result['selected_fork_observed'] = True
        result['cases'][0]['selected_fork_output'] = 'MACH_SELECTED_FORK_DONE child=1 cwd=1 offset=1 metadata=1'
        selected_stdout = ('\n'.join((f.POLICY, f.MEMORY, f.STAT, f.STREAMS, f.FILES,
                                      f.DIRECTORIES, f.ENUMERATION, f.PATH_QUERIES,
                                      result['cases'][0]['selected_fork_output'])) + '\n').encode('ascii')
        result['cases'][0]['native']['startup_streams'].update(
            stdout_bytes=len(selected_stdout), stdout_sha256=c.reference(selected_stdout)['sha256'])
        descriptors = result['cases'][0]['external']['server_descriptors']
        descriptors.extend((max(descriptors) + 1, max(descriptors) + 2))
        child_descriptors = result['cases'][0]['external']['child_descriptors']
        child_descriptors.extend((max(child_descriptors) + 1, max(child_descriptors) + 2))
        f.validate_result(result, selected)
        for changed in ('missing-flag', 'wrong-marker', 'missing-stream-marker', 'old-format', 'extra-field'):
            altered = copy.deepcopy(result)
            if changed == 'missing-flag':
                altered.pop('selected_fork_observed')
            elif changed == 'wrong-marker':
                altered['cases'][0]['selected_fork_output'] = 'MACH_SELECTED_FORK_DONE child=1 cwd=1 offset=0 metadata=1'
            elif changed == 'missing-stream-marker':
                altered['cases'][0]['native'] = PathQueryReceiptControls.native()
            elif changed == 'old-format':
                altered['format'] = 7
            else:
                altered['cases'][1]['selected_fork_output'] = result['cases'][0]['selected_fork_output']
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                f.validate_result(altered, selected)

        child_binding = copy.deepcopy(selected)
        child_binding.update(format=19, selected_child_exec=True)
        child_binding['images'][c.REPLACEMENT_IMAGE] = c.reference(b'selected-child-replacement-image-v1' * 2)
        child_result = copy.deepcopy(result)
        child_result.update(format=20, binding=c.reference(c.encoded(child_binding)),
                            selected_child_exec_observed=True)
        child_row = child_result['cases'][0]
        child_row['selected_fork_output'] = 'MACH_SELECTED_CHILD_EXEC_DONE child=1 cwd=1 offset=1 metadata=1'
        child_row['selected_child_exec_output'] = [
            'MACH_SELECTED_CHILD_EXEC_READY cwd=1 offset=1 metadata=1',
            'MACH_SELECTED_CHILD_EXEC_POST same_pid=1 argv=1 environment=1 ids=1 groups=0 tainted=1 streams=1']
        child_row['selected_child_release'] = {'child_pid': 71, 'process_identity': 72,
            'signal': 'SIGUSR1', 'pidfd_bound': True, 'sent': True}
        child_row['selected_child_replacement_transport'] = {'format': 2,
            'scope': 'replacement-selected-image', 'capture_count': 1,
            'actor_channel_eof': True, 'supervisor_source_retired': True,
            'supervisor_channel_retired': True, 'child_pid': 71, 'process_identity': 72,
            'last_capture': {'format': 2, 'child_pid': 71, 'process_identity': 72,
                             'image_sequence': 1, 'one_response_sent': True}}
        child_row['selected_child_native_exec_observation'] = {'child_pid': 71,
            'scope': 'selected-fork-native-exec', 'events': [{'generation': 1}],
            'captures': [{'origin': 'fork', 'generation': None}, {'generation': 1}],
            'samples': [{}, {}], 'detach': {}, 'signal_mask_restored': True}
        child_stdout = ('\n'.join((f.POLICY, f.MEMORY, f.STAT, f.STREAMS, f.FILES,
                                   f.DIRECTORIES, f.ENUMERATION, f.PATH_QUERIES,
                                   *child_row['selected_child_exec_output'], child_row['selected_fork_output'])) + '\n').encode('ascii')
        child_row['native']['startup_streams'].update(
            stdout_bytes=len(child_stdout), stdout_sha256=c.reference(child_stdout)['sha256'])
        f.validate_result(child_result, child_binding)
        child_row['selected_child_native_exec_observation']['captures'][0]['generation'] = 1
        with self.assertRaises(ValueError):
            f.validate_result(child_result, child_binding)
        child_row['selected_child_native_exec_observation']['captures'][0]['generation'] = None
        child_row['selected_child_release']['child_pid'] += 1
        with self.assertRaises(ValueError):
            f.validate_result(child_result, child_binding)

    def test_selected_child_exec_is_a_separate_bound_profile(self):
        builder = load('initial_selected_child_exec_build_controls', HERE / 'build.py')
        options = dict(regular_file_read=True, directory_descriptions=True,
                       directory_enumeration=True, path_queries=True, selected_fork=True)
        with self.assertRaises(ValueError):
            builder.build_profile(True, selected_child_exec=True, **{**options, 'selected_fork': False})
        configuration, mode, defines = builder.build_profile(True, selected_child_exec=True, **options)
        self.assertEqual(mode, 'caller-path-queries')
        self.assertIn('-DDARLING_POLICY_SELECTED_CHILD_EXEC=1', defines)
        self.assertIn('-DDARLING_TEST_SELECTED_FORK_CHANNELS=ON', configuration)
        self.streams_binding(regular_file_read=True, directory_descriptions=True,
                             directory_enumeration=True, path_queries=True)
        selected = copy.deepcopy(self.binding)
        selected.update(format=19, selected_fork=True, selected_child_exec=True)
        selected['images'][c.REPLACEMENT_IMAGE] = c.reference(b'selected-child-replacement-image-v1' * 2)
        c.validate_binding(selected)
        with mock.patch.object(f, 'run_case', side_effect=RuntimeError('stop after selection')) as run_case:
            with self.assertRaisesRegex(RuntimeError, 'stop after selection'):
                f.run_cases(self.root, {'initial_macho': selected}, 1001, 1001, memory_proc_root=12)
        self.assertEqual(run_case.call_args.args[4], 'signed')
        self.assertIs(run_case.call_args.kwargs['replacement_memory'], True)
        self.assertIs(run_case.call_args.kwargs['selected_fork_channels'], True)
        for change in ('old-format', 'missing-parent', 'missing-image'):
            altered = copy.deepcopy(selected)
            if change == 'old-format': altered['format'] = 18
            if change == 'missing-parent': del altered['selected_fork']
            if change == 'missing-image': del altered['images'][c.REPLACEMENT_IMAGE]
            with self.subTest(change=change), self.assertRaises(ValueError):
                c.validate_binding(altered)


class InstalledCliControls(unittest.TestCase):
    def test_application_uses_the_installed_cli_and_system_catalogs(self):
        build = load('application_catalogs', HERE / 'build.py')
        with tempfile.TemporaryDirectory() as tmp:
            prefix = Path(tmp)
            metadata = prefix / 'share/darling/guest-metadata'
            metadata.mkdir(parents=True)
            tree = prefix / 'libexec/darling'
            entries = {}
            catalogs = {}
            for component, paths in (
                    ('core', ('usr', 'usr/lib', 'usr/lib/system', c.SYSTEM_LIBRARY, c.DYLD, c.KERNEL_LIBRARY)),
                    ('cli', ('usr/lib/libutil1.0.dylib',)), ('system', ('usr/lib/libcrypto.46.dylib',))):
                rows = []
                for path in paths:
                    directory = path in ('usr', 'usr/lib', 'usr/lib/system')
                    rows.append(dict(path=path, type='directory' if directory else 'file', uid=0, gid=0, mode='0755'))
                    if not directory:
                        (tree / path).parent.mkdir(parents=True, exist_ok=True)
                        (tree / path).write_bytes(path.encode())
                        entries[path] = dict(kind='file', **c.reference(path.encode()))
                catalogs[component] = rows
            catalogs['cli_gui_common'] = [
                dict(path=name, type='directory' if mode == '0755' else 'file', uid=0, gid=0, mode=mode)
                for name, mode in sorted(c.PAM_PATHS.items())]
            catalogs['core'].extend([c.SUDO_DIRECTORY,
                dict(path='etc', type='symlink', target='private/etc', uid=0, gid=0, mode='0777'),
                dict(path='private/etc', type='directory', uid=0, gid=0, mode='0755')])
            refs = {}

            def write(component):
                raw = c.encoded(dict(kind='darling-guest-metadata-declarations', component=component,
                                     runtime_admitted=False, entries=catalogs[component]))
                (metadata / (component + '.json')).write_bytes(raw)
                refs[component] = c.reference(raw)

            def records():
                return build.installed_records(prefix, {'entries': entries}, (HERE / c.CONFIG_EXAMPLE).read_bytes(),
                                               sudo_version=True, installation=refs)

            for component in catalogs:
                write(component)
            self.assertEqual({r['path'] for r in records()['installed_library'] if r['type'] == 'file'}, set(entries))
            pam_rows = records()['pam_rows']
            service = (HERE.parent / 'pam.d/sudo').read_text()
            manifest = {'entries': {}}
            for row in pam_rows:
                if row['type'] == 'file':
                    path = tree / row['path']
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(row['path'].encode())
                    manifest['entries'][row['path']] = dict(kind='file', mode=0o444, **c.reference(path.read_bytes()))
            rows, files = c.pam_inputs(pam_rows, service, manifest, tree)
            self.assertEqual(files[c.PAM_SERVICE], service.encode())
            self.assertEqual(len(files), 4)
            with self.assertRaisesRegex(ValueError, 'PAM service'):
                c.pam_inputs(pam_rows, service + 'changed', manifest, tree)
            with self.assertRaisesRegex(ValueError, 'PAM declarations'):
                c.pam_inputs(pam_rows[1:], service, manifest, tree)
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'PAM module'):
                c.pam_inputs(pam_rows, service, manifest, tree)
            for component in ('cli', 'system'):
                with self.subTest(component=component):
                    with mock.patch.dict(refs, {component: c.reference(b'changed')}), self.assertRaisesRegex(
                            ValueError, 'unverified installed'):
                        records()
                    with mock.patch.dict(catalogs[component][0], uid=1000):
                        write(component)
                        with self.assertRaisesRegex(ValueError, 'ownership declarations'):
                            records()
                    write(component)
            catalogs['cli'], catalogs['system'] = catalogs['system'], catalogs['cli']
            write('cli')
            write('system')
            with self.assertRaisesRegex(ValueError, 'ownership declarations'):
                records()

    def test_startup_images_require_exact_installed_rows_and_runtime_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = Path(tmp)
            entries = {}
            images = {name: name.encode() for name in c.STARTUP_IMAGES}
            for name, raw in images.items():
                path = runtime / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
                entries[name] = dict(kind='file', **c.reference(raw))
            rows = [dict(path=name, type='file' if name in images else 'directory',
                         uid=0, gid=0, mode='0755') for name in c.STARTUP_PATHS]
            manifest = {'entries': entries}
            self.assertEqual(c.installed_images(rows, manifest, runtime, application=True), (rows, images))
            for bad in (rows[:-1], rows + [rows[-1]], [dict(rows[0], uid=False), *rows[1:]]):
                with self.assertRaisesRegex(ValueError, 'ownership declarations'):
                    c.installed_images(bad, manifest, runtime, application=True)
            for name in images:
                with self.subTest(path=name):
                    (runtime / name).write_bytes(b'changed')
                    with self.assertRaisesRegex(ValueError, 'installed image differs'):
                        c.installed_images(rows, manifest, runtime, application=True)
                    (runtime / name).write_bytes(images[name])

    def test_generation_and_inspected_bytes_must_match(self):
        build = load('cli_build_controls', HERE / 'build.py')
        producer = load('cli_test_producer', HERE.parents[2] / 'cmake/guest-metadata-payloads.py')
        with tempfile.TemporaryDirectory() as tmp:
            prefix = Path(tmp)
            metadata = prefix / 'share/darling/guest-metadata'
            tree = prefix / 'libexec/darling'
            author = prefix / 'guest-image/declarations.json'
            metadata.mkdir(parents=True)
            tree.mkdir(parents=True)
            author.parent.mkdir()
            generation = b'darling-guest-metadata-generation 1\n'
            for component, name in (('cli', 'app'), ('core', 'library'), ('system', 'dependency')):
                (tree / name).write_bytes(name.encode())
                row = dict(path=name, type='file', uid=0, gid=0, mode='0755')
                raw = c.encoded(dict(format=1, kind='darling-guest-metadata-declarations', component=component,
                                     coverage='partial', runtime_admitted=False, entries=[row]))
                (metadata / (component + '.json')).write_bytes(raw)
                generation += (c.reference(raw)['sha256'] + ' ' + component + '.json\n').encode()
            (metadata / 'generation.manifest').write_bytes(generation)
            digest = c.reference(generation)['sha256']
            author.write_bytes(c.encoded(dict(format=1, kind='darling-complete-image-declarations',
                coverage='unverified', installation_complete=False, runtime_admitted=False,
                root=dict(uid=0, gid=0, mode='0755'), components=['cli', 'core', 'system'],
                declarations_sha256=digest, regular_aliases=[])))
            producer.produce(tree, metadata, digest)
            entry = dict(kind='file', **c.reference(b'library'))
            manifest = {'entries': {'alias': entry}}
            item = dict(source='runtime', path='/library', sha256=entry['sha256'])
            evidence = {'dependencies': {'/alias': item}, 'startup_dependencies': {'/library': dict(item)}}

            def verify():
                return build.verify_cli_install(prefix, prefix, evidence, manifest)

            self.assertEqual(verify()['generation'], c.reference(generation))
            for record in (entry, item, evidence['startup_dependencies']['/library']):
                with mock.patch.dict(record, sha256='0' * 64), self.assertRaisesRegex(ValueError, 'runtime differs'):
                    verify()
            for path in (metadata / 'generation.manifest', metadata / 'payloads.manifest',
                         metadata / 'core.json', metadata / 'system.json', tree / 'app', tree / 'library'):
                original = path.read_bytes()
                path.write_bytes(b'changed')
                with self.subTest(path=path), self.assertRaises(ValueError):
                    verify()
                path.write_bytes(original)


class LoaderPackagingControls(unittest.TestCase):
    def setUp(self):
        self.builder = load('loader_packaging_controls', HERE / 'build.py')
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.commands = mock.Mock()
        self.interpreter = Path(self.builder.INTERPRETER).name
        self.needed = ['libm.so.6', 'libc.so.6']

    def package(self, libraries):
        native = self.builder.native
        output = ('\n'.join(self.needed) + '\n').encode()
        inventory = {'libraries': dict.fromkeys(libraries, {})}
        replies = [output, self.builder.INTERPRETER.encode(), self.builder.LIBRARY_PATH.encode(), output]
        with mock.patch.object(native, 'runtime_inventory', return_value=inventory), \
             mock.patch.object(native, 'run', side_effect=replies):
            return self.builder.package_loader(self.root, self.root, self.root, self.root, 'patchelf', self.commands)

    def test_missing_interpreter_or_direct_dependency_stops_before_packaging(self):
        names = [self.interpreter, *self.needed]
        for missing in names:
            with self.subTest(missing=missing):
                with self.assertRaisesRegex(ValueError, 'native loader runtime missing: ' + re.escape(missing)):
                    self.package((set(names) - {missing}) | {'libextra.so.1'})
                self.commands.run.assert_not_called()

    def test_transitive_libraries_stay_out_of_direct_dependency_list(self):
        for name in ('src/startup/mldr/mldr', 'usr/libexec/darling/' + c.MLDR, c.MLDR):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'original')
        self.commands.run.side_effect = lambda *a, **kw: (self.root / c.MLDR).write_bytes(b'packaged')
        runtime, stages, packaging = self.package([self.interpreter, *self.needed, 'libextra.so.1'])
        self.assertIn('libextra.so.1', runtime['libraries'])
        self.assertEqual(packaging['needed'], self.needed)
        self.assertEqual(stages['packaged'], c.reference(b'packaged'))
        self.assertEqual((self.root / 'mldr-native-build').read_bytes(), b'original')


class ReturningLibraryControls(unittest.TestCase):
    def setUp(self):
        self.builder = load('returning_library_controls', HERE / 'build.py')
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.runtime = Path(directory.name)
        for name in (c.MLDR, 'usr/lib/system/libsystem_kernel.dylib'):
            path = self.runtime / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'unreferenced fixture')
        self.loader = self.runtime / 'usr/lib/dyld'
        self.loader.write_bytes(self.image(7, (0xf, '/usr/lib/dyld')))
        self.system = self.runtime / 'usr/lib/libSystem.B.dylib'
        self.system.write_bytes(self.image(6))
        self.linker = (0xe, '/usr/lib/dyld')
        self.caller = self.image(2, self.linker, (0xc, '/usr/lib/libSystem.B.dylib'))

    @staticmethod
    def image(kind, *libraries):
        commands = bytearray()
        for code, name in libraries:
            path = name.encode() + b'\0'
            offset = 12 if code in (0xe, 0xf) else 24
            path += b'\0' * (-(offset + len(path)) % 8)
            commands.extend(struct.pack('<3I', code, offset + len(path), offset).ljust(offset, b'\0') + path)
        return struct.pack('<8I', 0xfeedfacf, 0x01000007, 3, kind, len(libraries), len(commands), 0, 0) + commands

    def check(self, replacement):
        self.builder.check_returning_libraries(self.runtime, c.tree_manifest(self.runtime),
                                                self.caller, replacement)

    def test_both_executables_require_the_packaged_loader(self):
        for commands in ((), (self.linker, self.linker), ((0xf, '/usr/lib/dyld'),), ((0xe, '/other'),)):
            with self.subTest(commands=commands):
                invalid = self.image(2, *commands)
                with self.assertRaisesRegex(ValueError, 'replacement.*linker'):
                    self.check(invalid)
                with self.assertRaisesRegex(ValueError, 'returning caller.*linker'):
                    self.builder.check_returning_libraries(self.runtime, c.tree_manifest(self.runtime),
                                                          invalid, self.caller)

    def test_loader_identity_and_manifest_must_agree(self):
        manifest = c.tree_manifest(self.runtime)
        self.loader.write_bytes(self.image(7, (0xf, '/elsewhere')))
        with self.assertRaisesRegex(ValueError, 'changed.*dyld'):
            self.builder.check_returning_libraries(self.runtime, manifest, self.caller, self.caller)
        identity = (0xf, '/usr/lib/dyld')
        for commands in ((), ((0xf, '/other'),), (identity, identity), (identity, self.linker)):
            self.loader.write_bytes(self.image(7, *commands))
            with self.subTest(commands=commands), self.assertRaisesRegex(ValueError, 'dyld.*linker'):
                self.check(self.caller)
        self.loader.write_bytes(self.caller)
        with self.assertRaisesRegex(ValueError, 'requested type'):
            self.check(self.caller)

    def test_linker_name_must_be_inside_its_own_command(self):
        for offset in (8, 32):
            bad = bytearray(self.caller)
            struct.pack_into('<I', bad, 40, offset)
            with self.subTest(offset=offset), self.assertRaisesRegex(ValueError, 'linker'):
                self.check(bytes(bad))
        command = self.image(2, self.linker)
        with self.assertRaisesRegex(ValueError, 'linker'):
            self.check(command.rstrip(b'\0').ljust(len(command), b'x'))

    def test_loader_imports_are_followed_and_libraries_cannot_request_a_loader(self):
        self.loader.write_bytes(self.image(7, (0xf, '/usr/lib/dyld'), (0xc, '/usr/lib/missing.dylib')))
        with self.assertRaisesRegex(ValueError, 'dyld.*missing.dylib'):
            self.check(self.caller)
        self.loader.write_bytes(self.image(7, (0xf, '/usr/lib/dyld')))
        self.system.write_bytes(self.image(6, self.linker))
        with self.assertRaisesRegex(ValueError, 'libSystem.B.*linker'):
            self.check(self.caller)

    def test_direct_replacement_dependency(self):
        with self.assertRaisesRegex(ValueError, 'replacement.*libmissing'):
            self.check(self.image(2, self.linker, (0xc, '/usr/lib/libmissing.dylib')))

    def test_required_imports_outside_usr_lib_use_the_same_manifest(self):
        path = '/usr/libexec/tools/libhelper.dylib'
        target = self.image(2, self.linker, (0xc, path))
        with self.assertRaisesRegex(ValueError, 'replacement.*' + re.escape(path)):
            self.check(target)
        helper = self.runtime / path[1:]
        helper.parent.mkdir()
        framework = '/System/Library/Frameworks/Example.framework/Example'
        helper.write_bytes(self.image(6, (0x8000001f, framework)))
        with self.assertRaisesRegex(ValueError, 'libhelper.*' + re.escape(framework)):
            self.check(target)
        library = self.runtime / framework[1:]
        library.parent.mkdir(parents=True)
        library.write_bytes(self.image(6, (0x80000018, '/opt/optional.dylib')))
        self.check(target)
        manifest = c.tree_manifest(self.runtime)
        helper.write_bytes(self.image(6))
        with self.assertRaisesRegex(ValueError, 'packaged library changed.*libhelper'):
            self.builder.check_returning_libraries(self.runtime, manifest, self.caller, target)

    def test_missing_transitive_library_names_its_consumer(self):
        for command in (0xc, 0x8000001f, 0x80000023):
            with self.subTest(command=command):
                self.system.write_bytes(self.image(6, (command, '/usr/lib/libmissing.dylib')))
                with self.assertRaisesRegex(ValueError, 'libSystem.B.*libmissing'):
                    self.check(self.image(2, self.linker))

    def test_alias_and_library_cycle_with_absent_weak_import(self):
        self.system.with_name('alias.dylib').symlink_to(self.system.name)
        self.system.write_bytes(self.image(6, (0x8000001f, '/usr/lib/other.dylib')))
        self.system.with_name('other.dylib').write_bytes(self.image(
            6, (0x80000023, '/usr/lib/alias.dylib'), (0x80000018, '/usr/lib/optional.dylib')))
        self.check(self.caller)

    def test_alias_target_dependencies_are_checked(self):
        self.system.with_name('alias.dylib').symlink_to('target.dylib')
        self.system.with_name('target.dylib').write_bytes(self.image(6, (0xc, '/usr/lib/missing.dylib')))
        with self.assertRaisesRegex(ValueError, 'target.dylib.*missing.dylib'):
            self.check(self.image(2, self.linker, (0xc, '/usr/lib/alias.dylib')))

    def test_library_must_still_match_the_manifest(self):
        manifest = c.tree_manifest(self.runtime)
        self.system.write_bytes(self.image(6, (0xc, '/usr/lib/changed.dylib')))
        with self.assertRaisesRegex(ValueError, 'packaged library changed'):
            self.builder.check_returning_libraries(self.runtime, manifest, self.caller, self.caller)


class CompilerTimingControls(unittest.TestCase):
    def test_launcher_preserves_failure_and_groups_by_target(self):
        builder = load('initial_timing_controls', HERE / 'build.py')
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / 'times.log'
            for status in (0, 7):
                run = subprocess.run(['/bin/bash', HERE / 'time-compile.sh', log, 'model',
                                      '/bin/sh', '-c', 'echo diagnostic >&2; exit "$1"', 'test', str(status)],
                                     env=builder.ENVIRONMENT, capture_output=True)
                self.assertEqual((run.returncode, run.stderr), (status, b'diagnostic\n'))
            with log.open('ab') as stream:
                stream.write(b'partial\xff\nextra  0.050000 0.0 0\n')
            with mock.patch('builtins.print') as output:
                builder.report_compile_times(log)
                lines = [item.args[0] for item in output.call_args_list]
                self.assertIn('1 ignored lines out of 4', lines[0])
                self.assertTrue(any('Compile target model: 2 calls' in line for line in lines))
                self.assertTrue(any('Compile target extra: 1 calls' in line for line in lines))


class CoreDependencyControls(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        self.checkout, self.build = root / 'source tree', root / 'build'
        self.builder = load('initial_dependency_controls', HERE / 'build.py')
        self.files = {}
        for name in (*c.LOADER_SOURCES,
                     'src/dyld/start.c', 'src/libsystem_kernel/start.c', c.STAT_PROBE_SOURCE,
                     'include/header.h'):
            path = self.checkout / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(name)
            self.files[name] = {'kind': 'file', **c.reference(path.read_bytes())}
        self.depfile = self.build / 'lib/CMakeFiles/caller.dir/caller.o.d'
        self.depfile.parent.mkdir(parents=True)
        self.prefix = str(self.checkout).replace(' ', r'\ ').replace('#', r'\#').replace('$', '$$')
        self.inputs = ' '.join(f'{self.prefix}/{key}' for key in self.files if key.endswith('.c'))

    def inventory(self):
        return self.builder.compiled_inventory(self.checkout, self.build, {'files': self.files})

    def ninja_fixture(self):
        target = self.depfile.with_suffix('')
        target.write_bytes(b'object')
        row = {'directory': str(self.build), 'file': str(self.checkout / 'src/startup/mldr/mldr.c'),
               'command': 'clang -c source.c -o ' + str(target.relative_to(self.build))}
        skipped = {**row, 'output': 'not-built.o'}
        (self.build / 'compile_commands.json').write_text(json.dumps([row, skipped]))
        for name in ('build.ninja', 'CMakeFiles/rules.ninja', '.ninja_deps', '.ninja_log'):
            path = self.build / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(name.encode())
        self.depfile.write_text(f'caller.o: {self.inputs} generated.h\n')
        (self.build / 'generated.h').write_text('Ninja working directory')
        (self.build / 'lib/generated.h').write_text('wrong Make working directory')

    def test_ninja_inventory_binds_actual_command_directory_and_graph(self):
        self.ninja_fixture()
        result = self.builder.compiled_inventory(self.checkout, self.build, {'files': self.files}, generator='ninja')
        self.assertEqual(result['generated_inputs']['generated.h'], c.reference(b'Ninja working directory'))
        self.assertNotIn('lib/generated.h', result['generated_inputs'])
        self.assertIn('.ninja_deps', result['generated_inputs'])
        custom = self.build / 'lib/custom.d'
        custom.write_text(f'custom: {self.inputs}\n')
        with mock.patch.dict(sys.modules, {self.builder.__name__: self.builder}):
            parallel = self.builder.compiled_inventory(self.checkout, self.build, {'files': self.files},
                                                       generator='ninja', jobs=4)
        self.assertEqual(result['compiled_project_inputs'], parallel['compiled_project_inputs'])
        with mock.patch.dict(sys.modules, {self.builder.__name__: self.builder}):
            local = self.builder.compiled_inventory(self.checkout, self.build, {'files': self.files},
                                                    generator='ninja', jobs=4, local_batches=True)
        self.assertEqual(parallel, local)
        self.assertIn('lib/custom.d', parallel['generated_inputs'])
        custom.write_text('custom: generated.h\n')
        with self.assertRaisesRegex(RuntimeError, 'unknown Ninja relative dependency working directory'):
            self.builder.compiled_inventory(self.checkout, self.build, {'files': self.files}, generator='ninja')

    def test_ninja_rejects_missing_built_depfile(self):
        self.ninja_fixture()
        self.depfile.unlink()
        with self.assertRaisesRegex(ValueError, 'missing retained Ninja compiler depfile'):
            self.builder.ninja_dependency_directories(self.build)

    def test_repository_inputs_bind_the_checkout_commit_and_tree(self):
        repo = self.checkout / 'nested repository'
        repo.mkdir()
        git = partial(self.builder.git, repo)
        git('init', '-q')
        tracked = repo / 'tracked'
        tracked.write_bytes(b'initial')
        git('add', 'tracked')
        git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
            'commit', '-q', '-m', 'fixture')
        commit = git('rev-parse', 'HEAD').decode().strip()
        tree = git('rev-parse', 'HEAD^{tree}').decode().strip()
        inspect = partial(self.builder.repository_inputs, self.checkout)
        link = (repo.name, commit)
        self.assertEqual(inspect(link), (repo.name, repo, {'commit': commit, 'tree': tree},
                                         git('ls-files', '--stage', '-z')))
        with self.assertRaisesRegex(ValueError, 'selected gitlink'):
            inspect((repo.name, tree))
        (repo / 'empty').mkdir()
        with self.assertRaisesRegex(ValueError, 'unmaterialized'):
            inspect((repo.name + '/empty', commit))
        tracked.write_bytes(b'edited')
        with self.assertRaisesRegex(ValueError, 'dirty core source'):
            inspect(link)

    def test_parallel_source_inventory_matches_serial_and_rereads_every_batch(self):
        child = self.checkout / 'module 0'
        child.mkdir()
        for index in range(1, 4):
            (self.checkout / f'module {index}').mkdir()
        files = ['tools/upstream-sudo/policy/command.c', *c.LOADER_SOURCES]
        (self.checkout / files[0]).parent.mkdir(parents=True)
        (self.checkout / files[0]).write_bytes(b'caller')
        for index in range(1025):
            (child / str(index)).write_bytes(str(index).encode())
        (child / 'alias').symlink_to('0')
        def entry(mode, key):
            return f'{mode} abc 0\t{key}\0'.encode()
        root_rows = b''.join(entry('100644', name) for name in files) + b''.join(
            entry('160000', f'module {index}') for index in range(4))
        child_rows = b''.join(entry('100644', index) for index in range(1025)) + entry('120000', 'alias')
        def git(path, command, *args):
            if command == 'rev-parse':
                self.assertEqual(args, ('--show-toplevel', 'HEAD', 'HEAD^{tree}'))
                return os.fsencode(path) + b'\nabc\ndef\n'
            if command == 'ls-files':
                return {self.checkout: root_rows, child: child_rows}.get(path, b'')
            self.assertEqual(command, 'status')
            return b''
        with mock.patch.object(self.builder, 'git', git), mock.patch.dict(
                sys.modules, {self.builder.__name__: self.builder}):
            snapshot = self.builder.source_inventory(self.checkout)
            self.assertEqual(snapshot, self.builder.source_inventory(self.checkout, jobs=4))
            self.assertEqual(snapshot, self.builder.source_inventory(self.checkout, jobs=4, wide=True))
            self.assertEqual(snapshot['files']['module 0/alias']['target'], '0')
            (child / '1024').write_bytes(b'edit')
            self.assertNotEqual(snapshot, self.builder.source_inventory(self.checkout, jobs=4))
            self.assertNotEqual(snapshot, self.builder.source_inventory(self.checkout, jobs=4, wide=True))
            (child / '1024').unlink()
            with self.assertRaises(FileNotFoundError):
                self.builder.source_inventory(self.checkout, jobs=4)

    def test_repeated_prerequisites_are_scoped_to_their_directory_and_scan(self):
        other = self.build / 'other/CMakeFiles/second.dir/second.o.d'
        other.parent.mkdir(parents=True)
        for directory in ('lib', 'other'):
            (self.build / directory / 'generated.h').write_text(directory)
        self.depfile.write_text(f'caller.o: {self.inputs} generated.h generated.h\n')
        other.write_text('second.o: generated.h\n')
        with mock.patch.object(self.builder.native, 'regular', wraps=self.builder.native.regular) as observe:
            generated = self.inventory()['generated_inputs']
            self.assertEqual(observe.call_count, 2)
        self.assertEqual(generated['lib/generated.h'], c.reference(b'lib'))
        self.assertEqual(generated['other/generated.h'], c.reference(b'other'))
        (self.build / 'lib/generated.h').unlink()
        with self.assertRaisesRegex(RuntimeError, 'caller.o.d.*generated.h'):
            self.inventory()

    def test_source_and_build_aliases_share_the_tracked_header(self):
        (self.checkout / 'SDK').symlink_to('include', target_is_directory=True)
        (self.build / 'lib/SDK').symlink_to(self.checkout / 'SDK', target_is_directory=True)
        header = self.build / 'lib/generated.h'
        header.write_bytes(b'generated')
        self.depfile.write_text(f'caller.o: {self.inputs} {self.prefix}/SDK/header.h SDK/header.h generated.h\n')
        result = self.inventory()
        self.assertEqual(result['generated_include_mappings'], {'lib/SDK/header.h': 'include/header.h'})
        self.assertEqual(set(result['compiled_project_inputs']), set(self.files))
        self.assertEqual(result['generated_inputs'], {
            'lib/generated.h': c.reference(header.read_bytes()),
            str(self.depfile.relative_to(self.build)): c.reference(self.depfile.read_bytes())})

    def test_parallel_inventory_matches_serial_and_rejects_partial_failure(self):
        for index in range(8):
            sibling = self.depfile.with_name(f'unit{index}.d')
            sibling.write_text(f'unit{index}.o: {self.inputs}\n')
        def parallel():
            with mock.patch.dict(sys.modules, {self.builder.__name__: self.builder}):
                return self.builder.compiled_inventory(self.checkout, self.build, {'files': self.files}, jobs=4)
        self.assertEqual(parallel(), self.inventory())
        sibling.write_text('bad: $(UNKNOWN)\n')
        with self.assertRaisesRegex(RuntimeError, 'unit7.d.*variables'):
            parallel()

    def test_tracked_stat_probe_must_also_be_compiled(self):
        inputs = self.inputs.replace(f'{self.prefix}/{c.STAT_PROBE_SOURCE}', '')
        self.depfile.write_text(f'caller.o: {inputs}\n')
        with self.assertRaisesRegex(ValueError, 'kernel stat probe missing'):
            self.inventory()

    def test_snapshot_and_thread_implementations_must_be_compiled(self):
        for source in ('image_protection.c', 'elfcalls/threads.c'):
            with self.subTest(source=source):
                inputs = self.inputs.replace(f'{self.prefix}/src/startup/mldr/{source}', '')
                self.depfile.write_text(f'caller.o: {inputs}\n')
                with self.assertRaisesRegex(ValueError, 'required loader/dyld/kernel compiled inputs absent'):
                    self.inventory()

    def test_missing_or_untracked_header_names_its_dependency_file(self):
        (self.build / 'lib/SDK').symlink_to(self.checkout / 'include', target_is_directory=True)
        self.depfile.write_text(f'caller.o: {self.inputs} SDK/other.h\n')
        with self.assertRaisesRegex(RuntimeError, r'caller\.o\.d.*other\.h') as caught:
            self.inventory()
        self.assertIsInstance(caught.exception.__cause__, FileNotFoundError)
        (self.checkout / 'include/other.h').write_bytes(b'untracked')
        with self.assertRaisesRegex(RuntimeError, r'caller\.o\.d.*outside frozen tracked source'):
            self.inventory()

    def test_custom_command_allows_absolute_inputs_without_guessing_a_directory(self):
        self.depfile = self.build / 'lib/custom.d'
        self.depfile.write_text(f'custom: {self.inputs}\n')
        self.inventory()
        self.depfile.write_text(f'custom: {self.inputs} local.h\n')
        with self.assertRaisesRegex(RuntimeError, r'lib/custom\.d.*unknown dependency working directory'):
            self.inventory()

    def test_malformed_rule_names_the_record_without_printing_its_contents(self):
        self.depfile.write_text('caller.o: $(UNEXPANDED_INPUT)\n')
        with self.assertRaisesRegex(RuntimeError, r'lib/CMakeFiles/caller\.dir/caller\.o\.d.*variables') as caught:
            self.inventory()
        self.assertNotIn('UNEXPANDED_INPUT', str(caught.exception))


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
                         f.STAT.replace('path_stat=1', 'path_stat=0'),
                         f.STAT.replace(' path_stat=1', ''),
                         f.STAT.replace('typed_path_stat=1', 'typed_path_stat=0'),
                         f.STAT.replace(' typed_path_stat=1', ''),
                         f.STAT.replace('path_stat_dispatch=1', 'path_stat_dispatch=0'),
                         f.STAT.replace(' path_stat_dispatch=1', ''),
                         f.STAT.replace('cwd_path_stat=1', 'cwd_path_stat=0'),
                         f.STAT.replace(' cwd_path_stat=1', '')):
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

    def test_rejected_execution_line_remains_in_bounded_diagnostics(self):
        prefix = ('\n'.join((f.POLICY, f.MEMORY, f.STAT, f.STREAMS, f.FILES)) + '\n').encode()
        for raw in (b'', b'unexpected native output',
                    b'*** 1:1: dserver_rpc_explicit_readonly_filesystem_open_at: BAD SEND STATUS: -9 ***',
                    b'x' * 9000,
                    f.DIRECTORIES.replace('getcwd=1', 'getcwd=0').encode()):
            with self.subTest(bytes=len(raw)):
                actor = object.__new__(f.InitialActor)
                actor.pending = bytearray(prefix + raw + b'\n')
                actor.records = [{'phase': 'instance'}, {'phase': 'server-ready'}]
                actor.last_record = b'{"phase":"server-ready"}'
                actor.error = bytearray(f.STREAM_STDERR)
                actor.output_bytes = len(actor.pending) + len(actor.error)
                actor._native_exec_observer = None
                error = ValueError if raw.startswith(b'MACH_DIRECTORY_DESCRIPTIONS ') else json.JSONDecodeError
                with self.assertRaises(error):
                    actor.receive_execution(startup_streams=True, regular_file_read=True,
                                            directory_descriptions=True)
                self.assertEqual(actor.last_record, raw)
                self.assertEqual(actor.records, [{'phase': 'instance'}, {'phase': 'server-ready'}])
                self.assertEqual(actor.pending, b'')
                diagnostic = actor.diagnostics()['last_record']
                self.assertEqual(diagnostic, {**c.reference(raw),
                    'text': raw[:8192].decode('utf-8'), 'truncated': len(raw) > 8192})


class NativeStreamReceiptControls(unittest.TestCase):
    """Actual receipt method/call; endpoint states only, no closure or native-route evidence."""
    @classmethod
    def setUpClass(cls):
        source_path = Path(os.environ.get('INITIAL_MACHO_STREAM_SOURCE', HERE / 'initial_macho_test.cpp'))
        source = source_path.read_text()

        def one(pattern, text=source):
            matches = re.findall(pattern, text, re.MULTILINE | re.DOTALL)
            if len(matches) != 1:
                raise AssertionError(f'exactly one native stream source match required: {pattern}')
            return matches[0]

        capture = one(r'^struct StreamCapture \{.*?^\};')
        method = one(r'^    std::string receipt\((?:bool signedCase|StreamOutcome outcome)\) const \{.*?^    \}', capture)
        call = one(r'^        const auto streamReceipt = pipeStreams \? streams\.receipt\(.*?\) : std::string\(\);$')
        outcome = re.findall(r'^enum class StreamOutcome \{\n.*?^\};', source, re.MULTILINE | re.DOTALL)
        if len(outcome) != int('StreamOutcome outcome' in method):
            raise AssertionError('receipt outcome declaration must match its actual signature')
        declarations = [
            one(r'^std::atomic<unsigned> checks\{0\};$'),
            one(r'^constexpr const char\* streamError = [^\n]+;$'),
            one(r'^constexpr const char\* versionExecPre = [^\n]+;$'),
            one(r'^constexpr const char\* parserExecPre = [^\n]+;$'),
            one(r'^constexpr const char parserError\[\] = [^\n]+;$'),
            one(r'^constexpr const char\* versionError = [^\n]+;$'),
            one(r'^constexpr const char\* ordinaryExecPre = [^\n]+;$'),
            one(r'^void require\(bool value, const char\* label\) \{.*?^\}'),
            one(r'^std::string streamDigest\(const std::string& bytes\) \{.*?^\}'),
            *outcome,
        ]
        cls.temporary = tempfile.TemporaryDirectory(prefix='native-stream-receipt-')
        cls.addClassCleanup(cls.temporary.cleanup)
        root = Path(cls.temporary.name)
        translation_unit = root / 'receipt.cpp'
        cls.executable = root / 'receipt'
        translation_unit.write_text(textwrap.dedent(r'''
            #include <atomic>
            #include <iostream>
            #include <stdexcept>
            #include <string>
            #include <openssl/sha.h>
        ''') + '\n'.join(declarations) + r'''
struct StreamCapture {
    // Only the endpoint state read by receipt is supplied here.
    struct Input { int value = -1; int fd() const { return value; } };
    struct Peers { Input input; } peers;
    std::string output, error;
    bool outputEof = false, errorEof = false;
''' + method + r'''
};
int main(int argc, char** argv) {
    if (argc != 7) return 2;
    const std::string mode(argv[1]);
    const bool version = mode == "version";
    const bool invalidPolicy = mode == "invalid";
    if (!version && !invalidPolicy && mode != "initial" && mode != "completed" && mode != "refused") return 2;
    const bool signedCase = mode != "initial", captureRefused = mode == "refused", pipeStreams = true;
    StreamCapture streams;
    streams.output = argv[2]; streams.error = argv[3];
    streams.outputEof = std::string(argv[4]) == "1";
    streams.errorEof = std::string(argv[5]) == "1";
    streams.peers.input.value = std::string(argv[6]) == "1" ? 0 : -1;
    try {
''' + call + r'''
        std::cout << streamReceipt;
        return 0;
    } catch (const std::runtime_error& failure) {
        std::cerr << failure.what();
        return 1;
    }
}
''')
        command = [*shlex.split(os.environ.get('CXX', 'c++')), '-std=c++17', '-Wall', '-Wextra',
                   str(translation_unit), '-lcrypto', '-o', str(cls.executable)]
        built = subprocess.run(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        if built.returncode:
            raise AssertionError(f'actual stream receipt compilation failed:\n{built.stdout}{built.stderr}')

    def receipt(self, mode, output, error, *, accepted=True, output_eof=True, error_eof=True, input_open=False):
        result = subprocess.run([str(self.executable), mode, output.decode(), error.decode(),
                                 str(int(output_eof)), str(int(error_eof)), str(int(input_open))],
                                text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=5)
        self.assertEqual(result.returncode, 0 if accepted else 1, result.stdout + result.stderr)
        if not accepted:
            self.assertEqual(result.stdout, '')
            self.assertTrue(result.stderr)
            return
        self.assertTrue(result.stdout.startswith(',"startup_streams":'))
        self.assertEqual(json.loads('{' + result.stdout[1:] + '}')['startup_streams'], {
            'stdin_payload_sent': True, 'stdin_peer_closed': True, 'stdout_eof': True, 'stderr_eof': True,
            'stdout_bytes': len(output), 'stderr_bytes': len(error),
            'stdout_sha256': hashlib.sha256(output).hexdigest(), 'stderr_sha256': hashlib.sha256(error).hexdigest(),
            'guest_contract_completed': mode == 'completed',
        })

    def test_invalid_policy_requires_exact_syntax_diagnostic(self):
        output = (c.PARSER_OUTPUT[0] + '\n').encode()
        error = f.STREAM_STDERR + c.PARSER_DIAGNOSTIC
        self.receipt('invalid', output, error)
        self.receipt('invalid', output, f.STREAM_STDERR, accepted=False)
        self.receipt('invalid', output, error.replace(b'1:14', b'1:15'), accepted=False)

    def test_version_refusal_requires_exact_non_setid_and_error_evidence(self):
        output = (f.replacement_output(c.SUDO_CASE)[0] + '\n').encode()
        error = f.STREAM_STDERR + c.SUDO_DIAGNOSTIC
        self.receipt('version', output, error)
        self.assertIn(b' policy_bundle=1 pam_service=1 stat_abis=2 hardlinks=1', output)
        for marker in (b' stat_abis=2', b' hardlinks=1'):
            self.receipt('version', output.replace(marker, b''), error, accepted=False)
        self.receipt('version', output.replace(b' pam_service=1', b''), error, accepted=False)
        self.receipt('version', output.replace(b' policy_bundle=1', b''), error, accepted=False)
        self.receipt('version', output, f.STREAM_STDERR, accepted=False)
        self.receipt('version', output, error + b'extra\n', accepted=False)
        self.receipt('version', output + b'extra\n', error, accepted=False)
        self.receipt('version', output, error, accepted=False, error_eof=False)
        self.receipt('completed', output, error, accepted=False)

    def test_initial_rejection_preserves_empty_stdout(self):
        self.receipt('initial', b'', b'signature refusal\n')
        self.receipt('initial', (f.REPLACEMENT_OUTPUT[0] + '\n').encode(), b'signature refusal\n', accepted=False)
        self.receipt('initial', b'', b'signature refusal\n', accepted=False, input_open=True)

    def test_completed_guest_preserves_exact_stderr(self):
        output = ('\n'.join(f.REPLACEMENT_OUTPUT) + '\n').encode()
        self.receipt('completed', output, f.STREAM_STDERR)
        for error in (b'', f.STREAM_STDERR + b'extra\n'):
            with self.subTest(error=error):
                self.receipt('completed', output, error, accepted=False)

    def test_refused_replacement_keeps_pre_and_loader_error_without_completion(self):
        self.receipt('refused', (f.REPLACEMENT_OUTPUT[0] + '\n').encode(), f.REFUSAL_STDERR)

    def test_refused_replacement_rejects_missing_extra_or_post_exec_output(self):
        pre = (f.REPLACEMENT_OUTPUT[0] + '\n').encode()
        for output in (b'', pre[:-1], pre + b'extra\n',
                       pre + (f.REPLACEMENT_OUTPUT[1] + '\n').encode(),
                       pre + (f.REPLACEMENT_OUTPUT[2] + '\n').encode()):
            with self.subTest(output=output):
                self.receipt('refused', output, f.REFUSAL_STDERR, accepted=False)

    def test_refused_replacement_requires_exact_loader_error(self):
        pre = (f.REPLACEMENT_OUTPUT[0] + '\n').encode()
        for error in (b'', f.STREAM_STDERR, f.REFUSAL_STDERR[:-1], f.REFUSAL_STDERR + b'extra\n'):
            with self.subTest(error=error):
                self.receipt('refused', pre, error, accepted=False)


class StartupStreamReceiptControls(unittest.TestCase):
    @staticmethod
    def native(name='signed'):
        value = ExecutionReceiptControls.native(name)
        stdout = ((f.POLICY + '\n' + f.MEMORY + '\n' + f.STAT + '\n' + f.STREAMS + '\n').encode()
                  if name == 'signed' else b'')
        stderr = f.STREAM_STDERR if name == 'signed' else b'signature refusal\n'
        value['startup_streams'] = {
            'stdin_payload_sent': True, 'stdin_peer_closed': True, 'stdout_eof': True, 'stderr_eof': True,
            'stdout_bytes': len(stdout), 'stdout_sha256': c.reference(stdout)['sha256'],
            'stderr_bytes': len(stderr), 'stderr_sha256': c.reference(stderr)['sha256'],
            'guest_contract_completed': name == 'signed'}
        return value

    def test_stream_acceptance_requires_guest_bytes_and_both_channel_eofs(self):
        value = self.native()
        f.validate_native(value, 'signed', f.POLICY, f.MEMORY, f.STAT,
                          startup_streams=True, stream_output=f.STREAMS)
        for key, changed in (('stdout_eof', False), ('stderr_eof', False),
                              ('stdin_peer_closed', False), ('stdout_bytes', 0),
                              ('stderr_sha256', '0' * 64), ('guest_contract_completed', False)):
            broken = copy.deepcopy(value); broken['startup_streams'][key] = changed
            with self.subTest(key=key), self.assertRaises(ValueError):
                f.validate_native(broken, 'signed', f.POLICY, f.MEMORY, f.STAT,
                                  startup_streams=True, stream_output=f.STREAMS)
        with self.assertRaises(ValueError):
            f.validate_native(value, 'signed', f.POLICY, f.MEMORY, f.STAT)
        with self.assertRaises(ValueError):
            f.validate_native(ExecutionReceiptControls.native(), 'signed', f.POLICY, f.MEMORY, f.STAT,
                              startup_streams=True, stream_output=f.STREAMS)
        for name in ('unsigned', 'tampered'):
            f.validate_native(self.native(name), name, None, None, None, startup_streams=True)
            with self.assertRaises(ValueError):
                f.validate_native(self.native(name), name, None, None, None,
                                  startup_streams=True, stream_output=f.STREAMS)

    def test_stream_line_is_explicit_ordered_and_cannot_replace_stat(self):
        def receive(lines, selected=True):
            actor = object.__new__(f.InitialActor)
            actor.pending = bytearray(('\n'.join(lines) + '\n').encode())
            actor.records = []
            return actor.receive_execution(startup_streams=selected)
        final = json.dumps(self.native())
        lines = [f.POLICY, f.MEMORY, f.STAT, f.STREAMS, final]
        self.assertEqual(receive(lines), (self.native(), f.POLICY, f.MEMORY, f.STAT, f.STREAMS))
        for changed in ([f.POLICY, f.MEMORY, f.STREAMS, f.STAT, final],
                        [f.POLICY, f.MEMORY, f.STAT, f.STREAMS, f.STREAMS, final]):
            with self.assertRaises(ValueError): receive(changed)
        with self.assertRaises(ValueError): receive(lines, selected=False)

    def test_channel_inventory_requires_distinct_pipes_and_loader_endpoint_directions(self):
        descriptors = list(range(14, 20))
        channels = [{'slot': slot, 'peer_fd': descriptors[slot], 'identity_fd': descriptors[slot + 3],
                     'device': 1, 'inode': slot + 1,
                     'peer_flags': os.O_CLOEXEC | (os.O_WRONLY if slot == 0 else os.O_RDONLY),
                     'child_flags': os.O_RDONLY if slot == 0 else os.O_WRONLY,
                     'identity_flags': os.O_PATH | os.O_CLOEXEC} for slot in range(3)]
        value = {'format': 1, 'scope': 'initial-owned-pipe', 'channels': channels}
        validate = lambda candidate: f.server.validate_startup_pipe_inventory(
            candidate, descriptors, list(range(20)), [0, 1, 2, 23])
        validate(value)
        for key, changed in (('peer_fd', 17), ('identity_fd', 14), ('inode', 2),
                              ('peer_flags', os.O_RDONLY | os.O_CLOEXEC),
                              ('child_flags', os.O_RDONLY | os.O_CLOEXEC),
                              ('identity_flags', os.O_RDONLY | os.O_CLOEXEC)):
            broken = copy.deepcopy(value); broken['channels'][0][key] = changed
            with self.subTest(key=key), self.assertRaises(ValueError): validate(broken)


class RegularFileReceiptControls(unittest.TestCase):
    """Modeled acceptance records test joins only; no native or guest execution."""
    @staticmethod
    def native(name='signed'):
        value = StartupStreamReceiptControls.native(name)
        if name == 'signed':
            stdout = ('\n'.join((f.POLICY, f.MEMORY, f.STAT, f.STREAMS, f.FILES)) + '\n').encode()
            value['startup_streams'].update(stdout_bytes=len(stdout), stdout_sha256=c.reference(stdout)['sha256'])
        value['initial_image_memory'] = {'format': 1, 'native_process': 41, 'process_identity': 7,
            'image_sequence': 0, 'memory_descriptor': 24, 'memory_device': 11, 'memory_inode': 105,
            'published_owner_observed': True, 'owner_retired': True}
        return value

    @staticmethod
    def external():
        credentials = {'uids': [1001] * 4, 'gids': [1001] * 4, 'groups': [1001],
            'no_new_privileges': 1, 'capabilities': {'effective': 0, 'permitted': 0, 'inheritable': 0,
                                                   'ambient': 0, 'bounding': 0}}
        descriptors = list(range(14, 20))
        channels = [{'slot': slot, 'peer_fd': descriptors[slot], 'identity_fd': descriptors[slot + 3],
                     'device': 1, 'inode': slot + 1,
                     'peer_flags': os.O_CLOEXEC | (os.O_WRONLY if slot == 0 else os.O_RDONLY),
                     'child_flags': os.O_RDONLY if slot == 0 else os.O_WRONLY,
                     'identity_flags': os.O_PATH | os.O_CLOEXEC} for slot in range(3)]
        return {'host_pid': 40, 'child_pid': 41, 'server_credentials': credentials,
            'child_credentials': copy.deepcopy(credentials), 'server_descriptors': list(range(21)),
            'child_descriptors': [0, 1, 2, 23], 'pidfd_processes': {'7': 41, '8': 41},
            'prefix': {'uid': 1001, 'gid': 1001, 'mode': 0o700, 'socket_mode': 0o600},
            'root_fd': 3, 'native_dumpable': 0, 'namespace_reservation_fd': 13,
            'namespace_reservation_exclusive': True, 'client_has_no_backing_descriptor': True,
            'legacy_prefix_has_no_private_payload': True,
            'phases': {key: c.reference(b'modeled') for key in ('initial', 'instance', 'ready', 'owner')},
            'startup_pipe_fds': descriptors,
            'startup_pipe_inventory': {'format': 1, 'scope': 'initial-owned-pipe', 'channels': channels},
            'memory_owner_channel_fds': [20], 'memory_owner_channel_inode': 104}

    @staticmethod
    def handoff(binding):
        return {'format': 1, 'scope': 'initial-selected-image', 'supervisor_pid': 1,
            'actor_pid': 40, 'child_pid': 41, 'channel_fd': 20, 'channel_inode': 104,
            'request': {'format': 1, 'child_pid': 41, 'process_identity': 7, 'image_sequence': 0},
            'request_credentials': {'pid': 40, 'uid': 1001, 'gid': 1001},
            'outer_actor_pid': 540, 'outer_child_pid': 541, 'child_native_ids': [1001] * 4,
            'memory_identity': [11, 105], 'memory_access': 'write-only',
            'source_identity': [12, 106], 'source_executable': copy.deepcopy(binding['mldr']),
            'source_uid': 0, 'source_gid': 0, 'source_mode': 0o555,
            **{key: True for key in ('source_retained_before_launch', 'post_exec_source_matched',
                'force_override_never', 'original_child_pidfd_bound', 'held_image_unchanged',
                'private_proc_readonly', 'one_response_sent', 'supervisor_memory_retired',
                'supervisor_source_retired', 'supervisor_channel_retired', 'actor_channel_eof',
                'actor_memory_retired')}}

    @classmethod
    def result(cls, binding):
        rows = []
        for name in c.CASES:
            observed = cls.native(name)
            rows.append({'name': name, 'status': 'completed', 'image': binding['images'][name],
                **{key: True for key in f.CASE_TRUE},
                **{key: c.reference(b'modeled') for key in
                    ('command', 'commands', 'live_gc', 'selector', 'retired_gc', 'prefix_cleanup')},
                'external': cls.external(), 'native': observed,
                **{key: value if name == 'signed' else None for key, value in (
                    ('policy_output', f.POLICY), ('memory_output', f.MEMORY), ('stat_output', f.STAT),
                    ('stream_output', f.STREAMS), ('file_output', f.FILES))},
                'initial_image_memory_handoff': cls.handoff(binding),
                'terminal': {'returncode': -signal.SIGKILL, 'child_reaped': True, 'parent_reaped': True,
                    'stderr': {'bytes': observed['startup_streams']['stderr_bytes'],
                               'sha256': observed['startup_streams']['stderr_sha256']}}})
        return {'format': 4, 'status': 'completed', 'binding': c.reference(c.encoded(binding)),
            'case_count': 3, 'cases': rows, 'initial_macho_joined': True,
            'macho_initial_execution_qualified': True, 'startup_pipe_streams_qualified': True,
            'regular_file_read_qualified': True, **{key: False for key in c.FALSE_SCOPES}}

    def test_file_marker_is_required_after_all_existing_guest_contracts(self):
        def receive(lines, selected=True):
            actor = object.__new__(f.InitialActor)
            actor.pending = bytearray(('\n'.join(lines) + '\n').encode()); actor.records = []
            return actor.receive_execution(startup_streams=True, regular_file_read=selected)
        final = json.dumps(self.native())
        lines = [f.POLICY, f.MEMORY, f.STAT, f.STREAMS, f.FILES, final]
        self.assertEqual(receive(lines), (self.native(), f.POLICY, f.MEMORY, f.STAT, f.STREAMS, f.FILES))
        for changed in ([f.POLICY, f.MEMORY, f.STAT, f.FILES, f.STREAMS, final],
                        lines[:-1] + [f.FILES, final],
                        lines[:-2] + [f.FILES.replace('vector_bytes=131072', 'vector_bytes=131071'), final],
                        lines[:-2] + [f.FILES.removesuffix(' snapshot_pread=1'), final]):
            with self.assertRaises(ValueError): receive(changed)
        with self.assertRaises(ValueError): receive(lines, selected=False)

    def test_file_execution_requires_exact_counts_and_owner_observation_for_each_image(self):
        for name in c.CASES:
            outputs = (f.POLICY, f.MEMORY, f.STAT) if name == 'signed' else (None,) * 3
            options = {'startup_streams': True, 'stream_output': f.STREAMS if name == 'signed' else None,
                       'regular_file_read': True, 'file_output': f.FILES if name == 'signed' else None}
            f.validate_native(self.native(name), name, *outputs, **options)
            for key, replacement in (('process_identity', 0), ('image_sequence', 1),
                                     ('memory_descriptor', 2), ('published_owner_observed', False),
                                     ('owner_retired', False), ('memory_inode', True)):
                changed = self.native(name); changed['initial_image_memory'][key] = replacement
                with self.subTest(name=name, key=key), self.assertRaises(ValueError):
                    f.validate_native(changed, name, *outputs, **options)
            with self.assertRaises(ValueError):
                f.validate_native(self.native(name), name, *outputs,
                                  **{**options, 'file_output': None if name == 'signed' else f.FILES})
        for token in ('first=6', 'alias=5', 'offset=11', 'partial=8', 'vector_partial=4', 'large=131089',
                      'vectors=1024', 'tail=17', 'eof=1', 'shared_mapping=1', 'writes_refused=1',
                      'snapshot_pread=1'):
            with self.subTest(token=token), self.assertRaises(ValueError):
                f.validate_native(self.native(), 'signed', f.POLICY, f.MEMORY, f.STAT,
                    startup_streams=True, stream_output=f.STREAMS, regular_file_read=True,
                    file_output=f.FILES.replace(token, token.split('=')[0] + '=0', 1))
        changed = self.native()
        changed['startup_streams'] = StartupStreamReceiptControls.native()['startup_streams']
        with self.assertRaises(ValueError):
            f.validate_native(changed, 'signed', f.POLICY, f.MEMORY, f.STAT,
                startup_streams=True, stream_output=f.STREAMS, regular_file_read=True, file_output=f.FILES)

    def test_owner_handoff_requires_the_independent_source_and_exact_published_image(self):
        binding = {'mldr': c.reference(b'modeled-source')}
        external, observed = self.external(), self.native()['initial_image_memory']
        proof = self.handoff(binding)
        validate = lambda candidate: f.server.validate_initial_image_memory_handoff(candidate, external, observed, binding)
        validate(proof)
        for key, replacement in (('scope', 'fixture-anonymous'), ('source_executable', c.reference(b'other')),
                ('source_identity', [1, 0]), ('source_mode', 0o5777), ('source_uid', 1001),
                ('source_retained_before_launch', False), ('post_exec_source_matched', False),
                ('force_override_never', False), ('actor_channel_eof', False),
                ('supervisor_source_retired', False), ('actor_memory_retired', False),
                ('channel_inode', 105), ('memory_identity', [11, 106]), ('memory_identity', [11.0, 105])):
            altered = copy.deepcopy(proof); altered[key] = replacement
            with self.subTest(key=key, replacement=replacement), self.assertRaises(ValueError): validate(altered)
        for key, replacement in (('process_identity', 8), ('image_sequence', 1), ('child_pid', 42)):
            altered = copy.deepcopy(proof); altered['request'][key] = replacement
            with self.subTest(key=key), self.assertRaises(ValueError): validate(altered)

    def test_initial_memory_channel_is_an_extra_distinct_observed_role(self):
        value = self.external()
        f.validate_external(value, startup_streams=True, regular_file_read=True)
        for descriptor in (2, 3, 7, 13, 14, 17, 99):
            altered = copy.deepcopy(value); altered['memory_owner_channel_fds'] = [descriptor]
            with self.subTest(descriptor=descriptor), self.assertRaises(ValueError):
                f.validate_external(altered, startup_streams=True, regular_file_read=True)
        del value['server_descriptors'][-1]
        with self.assertRaises(ValueError): f.validate_external(value, startup_streams=True, regular_file_read=True)


class DirectoryReceiptControls(unittest.TestCase):
    """Only modeled receipt joins; actual directory qualification stays hosted."""
    @staticmethod
    def native(name='signed'):
        value = RegularFileReceiptControls.native(name)
        if name == 'signed':
            stdout = ('\n'.join((f.POLICY, f.MEMORY, f.STAT, f.STREAMS, f.FILES, f.DIRECTORIES)) + '\n').encode()
            value['startup_streams'].update(stdout_bytes=len(stdout), stdout_sha256=c.reference(stdout)['sha256'])
        return value

    @classmethod
    def result(cls, binding):
        value = RegularFileReceiptControls.result(binding)
        value.update(format=5, directory_descriptions_qualified=True)
        for row in value['cases']:
            row['native'] = cls.native(row['name'])
            row['directory_output'] = f.DIRECTORIES if row['name'] == 'signed' else None
        return value

    def test_directory_marker_is_ordered_explicit_and_cannot_replace_file_results(self):
        def receive(lines, selected=True):
            actor = object.__new__(f.InitialActor)
            actor.pending = bytearray(('\n'.join(lines) + '\n').encode()); actor.records = []
            return actor.receive_execution(startup_streams=True, regular_file_read=True,
                                           directory_descriptions=selected)
        final = json.dumps(self.native())
        lines = [f.POLICY, f.MEMORY, f.STAT, f.STREAMS, f.FILES, f.DIRECTORIES, final]
        self.assertEqual(receive(lines),
            (self.native(), f.POLICY, f.MEMORY, f.STAT, f.STREAMS, f.FILES, f.DIRECTORIES))
        for changed in (lines[:4] + [f.DIRECTORIES, f.FILES, final],
                        lines[:-1] + [f.DIRECTORIES, final],
                        lines[:-2] + [f.DIRECTORIES.replace('getcwd=1', 'getcwd=0'), final]):
            with self.assertRaises(ValueError): receive(changed)
        with self.assertRaises(ValueError): receive(lines, selected=False)
        for name in c.CASES:
            yes = name == 'signed'
            options = {'startup_streams': True, 'stream_output': f.STREAMS if yes else None,
                'regular_file_read': True, 'file_output': f.FILES if yes else None,
                'directory_descriptions': True, 'directory_output': f.DIRECTORIES if yes else None}
            outputs = (f.POLICY, f.MEMORY, f.STAT) if yes else (None,) * 3
            f.validate_native(self.native(name), name, *outputs, **options)
            with self.assertRaises(ValueError):
                f.validate_native(self.native(name), name, *outputs,
                    **{**options, 'directory_output': None if yes else f.DIRECTORIES})


class EnumerationReceiptControls(unittest.TestCase):
    """Model receipt joins only; libc and selected syscall execution stay hosted."""
    @staticmethod
    def native(name='signed'):
        value = DirectoryReceiptControls.native(name)
        if name == 'signed':
            stdout = ('\n'.join((f.POLICY, f.MEMORY, f.STAT, f.STREAMS, f.FILES, f.DIRECTORIES, f.ENUMERATION)) + '\n').encode()
            value['startup_streams'].update(stdout_bytes=len(stdout), stdout_sha256=c.reference(stdout)['sha256'])
        return value

    @classmethod
    def result(cls, binding):
        value = DirectoryReceiptControls.result(binding)
        value.update(format=6, directory_enumeration_qualified=True)
        for row in value['cases']:
            row['native'] = cls.native(row['name'])
            row['enumeration_output'] = f.ENUMERATION if row['name'] == 'signed' else None
        return value

    def test_enumeration_marker_order_selection_and_refused_images(self):
        def receive(lines, selected=True):
            actor = object.__new__(f.InitialActor)
            actor.pending = bytearray(('\n'.join(lines) + '\n').encode()); actor.records = []
            return actor.receive_execution(startup_streams=True, regular_file_read=True,
                                           directory_descriptions=True, directory_enumeration=selected)
        final = json.dumps(self.native())
        lines = [f.POLICY, f.MEMORY, f.STAT, f.STREAMS, f.FILES, f.DIRECTORIES, f.ENUMERATION, final]
        self.assertEqual(receive(lines), (self.native(), *lines[:-1]))
        for changed in (lines[:5] + [f.ENUMERATION, f.DIRECTORIES, final],
                        lines[:-1] + [f.ENUMERATION, final],
                        lines[:-2] + [f.ENUMERATION.replace('multi_batch=1', 'multi_batch=0'), final]):
            with self.assertRaises(ValueError): receive(changed)
        with self.assertRaises(ValueError): receive(lines, selected=False)
        for name in c.CASES:
            yes = name == 'signed'
            options = {'startup_streams': True, 'stream_output': f.STREAMS if yes else None,
                'regular_file_read': True, 'file_output': f.FILES if yes else None,
                'directory_descriptions': True, 'directory_output': f.DIRECTORIES if yes else None,
                'directory_enumeration': True, 'enumeration_output': f.ENUMERATION if yes else None}
            outputs = (f.POLICY, f.MEMORY, f.STAT) if yes else (None,) * 3
            f.validate_native(self.native(name), name, *outputs, **options)
            with self.assertRaises(ValueError):
                f.validate_native(self.native(name), name, *outputs,
                    **{**options, 'enumeration_output': None if yes else f.ENUMERATION})


class PamStatReceiptControls(unittest.TestCase):
    """Model only the source-bound stat inventory receipt."""
    @staticmethod
    def native(name='signed'):
        value = EnumerationReceiptControls.native(name)
        if name == 'signed':
            lines = (f.POLICY, f.MEMORY, f.STAT, f.STREAMS, f.FILES, f.DIRECTORIES, f.ENUMERATION,
                     f.PAM_STAT_INVENTORY)
            stdout = ('\n'.join(lines) + '\n').encode()
            value['startup_streams'].update(stdout_bytes=len(stdout), stdout_sha256=c.reference(stdout)['sha256'])
        return value

    def test_pam_stat_marker_is_ordered_and_requires_the_signed_case(self):
        def receive(lines, selected=True):
            actor = object.__new__(f.InitialActor)
            actor.pending = bytearray(('\n'.join(lines) + '\n').encode()); actor.records = []
            return actor.receive_execution(startup_streams=True, regular_file_read=True,
                                           directory_descriptions=True, directory_enumeration=True,
                                           pam_stat_fixture=selected)

        prior = [f.POLICY, f.MEMORY, f.STAT, f.STREAMS, f.FILES, f.DIRECTORIES, f.ENUMERATION]
        final = json.dumps(self.native())
        lines = [*prior, f.PAM_STAT_INVENTORY, final]
        self.assertEqual(receive(lines), (self.native(), *lines[:-1]))
        for altered in ([*prior, final], [*prior[:-1], f.PAM_STAT_INVENTORY, f.ENUMERATION, final],
                        [*prior, f.PAM_STAT_INVENTORY, f.PAM_STAT_INVENTORY, final],
                        [f.PAM_STAT_INVENTORY, json.dumps(self.native('unsigned'))]):
            with self.subTest(lines=altered), self.assertRaises(ValueError):
                receive(altered)
        with self.assertRaises(ValueError):
            receive(lines, selected=False)

    @classmethod
    def result(cls, binding):
        value = EnumerationReceiptControls.result(binding)
        value.update(format=23, pam_stat_fixture_observed=True)
        for row in value['cases']:
            row['native'] = cls.native(row['name'])
            row['pam_stat_output'] = f.PAM_STAT_INVENTORY if row['name'] == 'signed' else None
        return value


class PathQueryReceiptControls(unittest.TestCase):
    """Model only the new receipt contract; these bytes are not guest evidence."""
    @staticmethod
    def native(name='signed'):
        value = EnumerationReceiptControls.native(name)
        if name == 'signed':
            stdout = ('\n'.join((f.POLICY, f.MEMORY, f.STAT, f.STREAMS, f.FILES,
                                   f.DIRECTORIES, f.ENUMERATION, f.PATH_QUERIES)) + '\n').encode()
            value['startup_streams'].update(stdout_bytes=len(stdout), stdout_sha256=c.reference(stdout)['sha256'])
        return value

    @classmethod
    def result(cls, binding):
        value = EnumerationReceiptControls.result(binding)
        value.update(format=7, path_queries_qualified=True)
        for row in value['cases']:
            row['native'] = cls.native(row['name'])
            row['path_query_output'] = f.PATH_QUERIES if row['name'] == 'signed' else None
        return value

    def test_path_query_marker_order_selection_and_refused_images(self):
        def receive(lines, selected=True):
            actor = object.__new__(f.InitialActor)
            actor.pending = bytearray(('\n'.join(lines) + '\n').encode()); actor.records = []
            return actor.receive_execution(startup_streams=True, regular_file_read=True,
                directory_descriptions=True, directory_enumeration=True, path_queries=selected)
        final = json.dumps(self.native())
        lines = [f.POLICY, f.MEMORY, f.STAT, f.STREAMS, f.FILES, f.DIRECTORIES,
                 f.ENUMERATION, f.PATH_QUERIES, final]
        self.assertEqual(receive(lines), (self.native(), *lines[:-1]))
        for changed in (lines[:6] + [f.PATH_QUERIES, f.ENUMERATION, final],
                        lines[:-1] + [f.PATH_QUERIES, final],
                        lines[:-2] + [f.PATH_QUERIES.replace('credentials=1', 'credentials=0'), final]):
            with self.assertRaises(ValueError): receive(changed)
        with self.assertRaises(ValueError): receive(lines, selected=False)
        for name in c.CASES:
            yes = name == 'signed'
            options = {'startup_streams': True, 'stream_output': f.STREAMS if yes else None,
                'regular_file_read': True, 'file_output': f.FILES if yes else None,
                'directory_descriptions': True, 'directory_output': f.DIRECTORIES if yes else None,
                'directory_enumeration': True, 'enumeration_output': f.ENUMERATION if yes else None,
                'path_queries': True, 'path_query_output': f.PATH_QUERIES if yes else None}
            outputs = (f.POLICY, f.MEMORY, f.STAT) if yes else (None,) * 3
            f.validate_native(self.native(name), name, *outputs, **options)
            with self.assertRaises(ValueError):
                f.validate_native(self.native(name), name, *outputs,
                    **{**options, 'path_query_output': None if yes else f.PATH_QUERIES})


class OrdinaryReplacementReceiptControls(unittest.TestCase):
    """Modeled framing and joins only; no modeled record qualifies execution."""
    @staticmethod
    def native():
        value = RegularFileReceiptControls.native()
        value.update(case=c.REPLACEMENT_CASE, signing_generation=3)
        stdout = ('\n'.join(f.REPLACEMENT_OUTPUT) + '\n').encode()
        value['startup_streams'].update(stdout_bytes=len(stdout), stdout_sha256=c.reference(stdout)['sha256'])
        credentials = {key: 0 for key in
            ('real_uid', 'effective_uid', 'saved_uid', 'real_gid', 'effective_gid', 'saved_gid')}
        credentials.update(tainted=False, supplementary_groups=[])
        value['ordinary_replacement'] = {
            'format': 1, 'scope': 'ordinary-selected-replacement', 'native_process': 41, 'process_identity': 7,
            'attempt': 1, 'image_sequence': 1, 'last_exec_attempt': 1,
            'signing_initial_generation': 2, 'signing_generation': 3, 'signing_status': 3, 'signing_policy': 2,
            'initial_credentials': copy.deepcopy(credentials), 'replacement_credentials': copy.deepcopy(credentials),
            'replacement_image_memory': {'format': 2, 'native_process': 41, 'process_identity': 7,
                'image_sequence': 1, 'memory_descriptor': 25, 'memory_device': 11, 'memory_inode': 109},
            **{key: True for key in ('accepted_image_observed', 'completed_idle', 'fresh_owner_observed',
                'initial_owner_retired', 'replacement_owner_retired', 'pre_guest_marker', 'post_guest_marker', 'post_guest_done')},
            **{key: False for key in ('restricted_startup_qualified', 'selected_fork_qualified', 'sudo_qualified')}}
        return value

    @classmethod
    def result(cls, binding):
        value = PathQueryReceiptControls.result(binding)
        row = copy.deepcopy(value['cases'][0])
        row.update(name=c.REPLACEMENT_CASE, native=cls.native(),
                   replacement_image=binding['images'][c.REPLACEMENT_IMAGE],
                   replacement_output=list(f.REPLACEMENT_OUTPUT))
        for key in ('policy_output', 'memory_output', 'stat_output', 'stream_output', 'file_output',
                    'directory_output', 'enumeration_output', 'path_query_output'):
            row[key] = None
        row['external'].update(server_descriptors=list(range(23)),
            replacement_memory_owner_channel_fds=[21], replacement_memory_owner_channel_inode=108,
            startup_null_fds=[22], startup_null_inventory={'format': 1, 'scope': 'selected-startup-null',
                'descriptor': 22, 'device': 1, 'inode': 110, 'mode': 0o20666,
                'rdev': os.makedev(1, 3), 'flags': os.O_RDWR | os.O_CLOEXEC})
        initial = row['initial_image_memory_handoff']
        capture = {'format': 2, 'child_pid': 41, 'process_identity': 7, 'image_sequence': 1,
            'outer_actor_pid': 540, 'outer_child_pid': 541, 'memory_identity': [11, 109],
            'memory_access': 'write-only', 'child_native_ids': [1001] * 4,
            **{key: True for key in ('private_proc_readonly', 'original_child_pidfd_bound',
                'post_exec_source_matched', 'force_override_never', 'one_response_sent')}}
        row['replacement_image_memory_transport'] = {
            'format': 2, 'scope': 'replacement-selected-image', 'actor_pid': 40, 'child_pid': 41,
            'process_identity': 7, 'channel_fd': 21, 'channel_inode': 108,
            'source_identity': initial['source_identity'], 'source_executable': initial['source_executable'],
            'capture_count': 1, 'last_capture': capture, 'runtime_qualified': False,
            **{key: True for key in ('actor_channel_eof', 'supervisor_memory_retired',
                                    'supervisor_source_retired', 'supervisor_channel_retired')}}
        admitted_slots = {'format': 3, 'scope': 'replacement-admit-standard-slots',
            'child_pid': 41, 'process_identity': 7, 'image_sequence': 1, 'attempt': 1, 'phase': 2,
            'outer_actor_pid': 540, 'outer_child_pid': 541,
            'source_identity': list(initial['source_identity']), 'source_executable': dict(initial['source_executable']),
            'slots': [{'present': 1, 'descriptor_flags': 0, 'status_flags': pipe['child_flags'],
                'mode': 0o10600, 'device': pipe['device'], 'inode': pipe['inode'], 'rdev': 0}
                for pipe in row['external']['startup_pipe_inventory']['channels']],
            **{key: True for key in ('private_proc_readonly', 'original_child_pidfd_bound',
                'post_exec_source_matched', 'one_response_sent')},
            'quiescence_qualified': False, 'restricted_startup_qualified': False}
        confirmed_slots = copy.deepcopy(admitted_slots)
        confirmed_slots.update(scope='replacement-confirm-standard-slots', phase=3)
        row['replacement_standard_slots'] = {'admit': admitted_slots, 'confirm': confirmed_slots}
        exec_stop = (4 << 16) | (signal.SIGTRAP << 8) | 0x7f
        held_stop = (128 << 16) | (signal.SIGTRAP << 8) | 0x7f
        row['native_exec_observation'] = {
            'format': 1, 'scope': 'ordinary-fixture-native-exec', 'actor_pid': 40, 'child_pid': 41,
            'outer_actor_pid': 540, 'outer_child_pid': 541, 'tracer_pid': 1, 'tracer_tid': 1,
            'source_identity': list(initial['source_identity']),
            'source_executable': dict(initial['source_executable']),
            'events': [{'generation': generation, 'child_pid': 41, 'former_tid': 41,
                        'wait_status': exec_stop} for generation in range(1, 5)],
            'captures': [{**initial['request'], 'generation': 2,
                          'memory_identity': list(initial['memory_identity'])},
                         {**{key: capture[key] for key in ('format', 'child_pid', 'process_identity', 'image_sequence')},
                          'generation': 4, 'memory_identity': list(capture['memory_identity'])}],
            'samples': [{**{key: admitted_slots[key] for key in
                         ('child_pid', 'process_identity', 'image_sequence', 'attempt')},
                         'phase': phase, 'generation': 4, 'wait_status': held_stop} for phase in (2, 3)],
            'detach': {'child_pid': 41, 'generation': 4, 'phase': 3, 'wait_status': held_stop, 'result': 0},
            'signal_mask_restored': True, 'restricted_startup_qualified': False,
            'continuous_quiescence_qualified': False, 'mach_observer_retirement_qualified': False}
        value['cases'].append(row)
        value.update(format=9, case_count=4, ordinary_replacement_qualified=True)
        return value

    def test_replacement_markers_are_exact_ordered_and_separate_from_baseline(self):
        def receive(lines):
            actor = object.__new__(f.InitialActor)
            actor.pending = bytearray(('\n'.join(lines) + '\n').encode()); actor.records = []
            return actor.receive_replacement()
        native = self.native()
        final = json.dumps(native)
        self.assertEqual(receive([*f.REPLACEMENT_OUTPUT, final]), (native, list(f.REPLACEMENT_OUTPUT)))
        f.validate_native_replacement(native, list(f.REPLACEMENT_OUTPUT))
        for lines in ([f.POLICY, *f.REPLACEMENT_OUTPUT, final],
                      [f.REPLACEMENT_OUTPUT[1], f.REPLACEMENT_OUTPUT[0], f.REPLACEMENT_OUTPUT[2], final],
                      [*f.REPLACEMENT_OUTPUT, f.REPLACEMENT_OUTPUT[2], final],
                      [*f.REPLACEMENT_OUTPUT[:2], final]):
            with self.subTest(lines=lines), self.assertRaises(ValueError): receive(lines)


class ReplacementRefusalReceipts:
    """Synthetic validation inputs; only the native fixture observes refusal and exit."""
    @staticmethod
    def submission(refused):
        return {'format': 1, 'scope': 'ordinary-replacement-submission', 'failure': 0, 'mode': int(refused),
            'process_identity': 7, 'thread_identity': 8, 'native_pid': 41, 'exec_checkin_count': 1,
            'request_process_identity': 7, 'request_attempt': 1, 'request_architecture': 2,
            'request_pid': 1, 'request_tid': 1, 'credential_pid': 41, 'credential_uid': 1001, 'credential_gid': 1001,
            'replacement_capture_count': 1, 'image_sequence': 1, 'exec_sequence': 1,
            'admission_observed': 2 if refused else 1, 'sent_exec_checkin_replies': 1,
            'reply_code': -5 if refused else 0, 'startup_bind_count': 1,
            'startup_admit_count': 0 if refused else 1, 'startup_confirm_count': 0 if refused else 1,
            'exec_complete_count': 0 if refused else 1, 'completed': not refused, 'failed': False,
            **{key: True for key in ('armed', 'exec_checkin_factory_bound', 'active_call_matches_request',
                'current_selection_observed', 'capture_unpublished', 'supplied_domain_matches_selected',
                'domain_idle_before', 'reply_destination_matched', 'weak_process_expired', 'weak_thread_expired',
                'weak_attempt_expired', 'weak_domain_expired')},
            **{key: refused for key in ('seal_attempted', 'seal_succeeded', 'current_after_refusal', 'unpublished_after_refusal')}}

    @classmethod
    def result(cls, binding):
        value = OrdinaryReplacementReceiptControls.result(binding)
        normal = value['cases'][-1]
        normal['native']['submission_observation'] = cls.submission(False)
        row = copy.deepcopy(normal)
        row.update(name=c.REFUSAL_CASE, replacement_output=list(f.REPLACEMENT_OUTPUT[:1]),
                   replacement_standard_slots={'admit': None, 'confirm': None})
        native = row['native']
        native.update(case=c.REFUSAL_CASE, child_status=256,
                      signing_generation=native['signing_initial_generation'],
                      submission_observation=cls.submission(True))
        del native['ordinary_replacement']
        stdout = (f.REPLACEMENT_OUTPUT[0] + '\n').encode()
        native['startup_streams'].update(stdout_bytes=len(stdout), stdout_sha256=c.reference(stdout)['sha256'],
            stderr_bytes=len(f.REFUSAL_STDERR), stderr_sha256=c.reference(f.REFUSAL_STDERR)['sha256'],
            guest_contract_completed=False)
        row['terminal']['stderr'] = c.reference(f.REFUSAL_STDERR)
        row['replacement_image_memory_transport'].update(capture_count=0, last_capture=None)
        observed = row['native_exec_observation']
        observed.update(format=2, scope='ordinary-fixture-native-exec-refusal',
            captures=observed['captures'][:1], samples=[], detach=None, abort_cleanup=False,
            terminal={'child_pid': 41, 'generation': len(observed['events']), 'wait_status': 256, 'exit_code': 1})
        value['cases'].append(row)
        value.update(format=14, case_count=5, ordinary_replacement_refusal_observed=True)
        return value


class OrdinaryContextLifecycleReceiptControls:
    """Modeled receipt join controls; only native guest execution observes release."""
    @classmethod
    def result(cls, binding):
        value = ClosedStderrReplacementReceiptControls.result(binding)
        for row in value['cases'][-2:]:
            replacement = row['native']['ordinary_replacement']
            replacement['ordinary_context_lifecycle'] = {
                'format': 1, 'scope': 'owned-current-context-and-retained-reference-release',
                **{key: replacement[key] for key in ('native_process', 'process_identity', 'attempt', 'image_sequence')},
                **{key: True for key in ('predecessor_current_observed', 'predecessor_refs_retained',
                    'replacement_current_observed', 'distinct_task_thread', 'predecessor_refs_released',
                    'replacement_survived_release', 'tracer_disposition_preserved', 'replacement_refs_released')},
                **{key: False for key in ('predecessor_final_destruction_observed', 'all_old_work_retired',
                    'mach_observer_retirement_qualified', 'observer_reset_qualified', 'guest_tracer_present')},
                'own_task_refs_released': 2, 'own_thread_refs_released': 2}
        value.update(format=11, ordinary_context_lifecycle_observed=True)
        return value


class NativeDestructionReceiptControls:
    """Modeled receipt controls, not evidence of real native destruction."""
    @classmethod
    def result(cls, binding, *, phase='before-guest-resume'):
        value = OrdinaryContextLifecycleReceiptControls.result(binding)
        for row in value['cases'][-2:]:
            lifecycle = row['native']['ordinary_replacement']['ordinary_context_lifecycle']
            lifecycle.update(format=2, scope='owned-current-context-and-native-predecessor-free',
                predecessor_final_destruction_observed=True,
                native_destruction={'format': 1, 'scope': 'exact-predecessor-native-allocations',
                    'mechanism': 'forwarded-free-return', 'forwarding_control': True,
                    'retained_negative_control': True, 'task_freed': True, 'thread_freed': True, 'phase': phase})
        value.update(format=12, predecessor_native_destruction_observed=True)
        return value


class InverseLifetimeReceiptControls:
    """Synthetic ordered lifetime joins only; native execution supplies evidence."""
    @classmethod
    def result(cls, binding):
        value = OrdinaryReplacementReceiptControls.result(binding)
        row = value['cases'][-1]
        row['name'] = row['native']['case'] = c.INVERSE_LIFETIME_CASE
        replacement = row['native']['ordinary_replacement']
        replacement['ordinary_inverse_lifetime'] = {
            'format': 1, 'scope': 'current-native-free-before-retained-predecessor-release',
            **{key: replacement[key] for key in ('native_process', 'process_identity', 'attempt', 'image_sequence')},
            **{key: True for key in ('forwarding_control', 'predecessor_current_observed', 'predecessor_refs_retained',
                'replacement_current_observed', 'distinct_task_thread', 'replacement_refs_released',
                'fixture_context_owners_released', 'current_task_freed', 'current_thread_freed',
                'registries_retired_before_predecessor_release', 'predecessor_retained_negative',
                'process_alive_while_predecessor_retained', 'thread_alive_while_predecessor_retained',
                'predecessor_refs_released', 'predecessor_task_freed', 'predecessor_thread_freed',
                'cpp_process_expired', 'cpp_thread_expired')},
            **{key: False for key in ('all_old_work_retired', 'mach_observer_retirement_qualified',
                                     'observer_reset_qualified')},
            'own_task_refs_released': 2, 'own_thread_refs_released': 2,
            'current_free_phase': 'after-guest-exit', 'predecessor_free_phase': 'after-current-free'}
        value.update(format=13, ordinary_inverse_lifetime_observed=True)
        return value


class ClosedStderrReplacementReceiptControls(unittest.TestCase):
    """Modeled profile/framing checks; the five-case guest gate is separate."""
    @classmethod
    def result(cls, binding):
        value = OrdinaryReplacementReceiptControls.result(binding)
        row = copy.deepcopy(value['cases'][-1])
        row.update(name=c.CLOSED_STDERR_CASE, replacement_output=list(f.CLOSED_STDERR_OUTPUT))
        row['native']['case'] = c.CLOSED_STDERR_CASE
        stdout = ('\n'.join(f.CLOSED_STDERR_OUTPUT) + '\n').encode()
        row['native']['startup_streams'].update(stdout_bytes=len(stdout), stdout_sha256=c.reference(stdout)['sha256'])
        row['actor_output_bytes'] = len(c.encoded(row['native'])) + len(stdout) + len(f.STREAM_STDERR) + 1024
        for phase in ('admit', 'confirm'):
            row['replacement_standard_slots'][phase]['slots'][2] = dict.fromkeys(f.server.STANDARD_SLOT_FIELDS, 0)
        value['cases'].append(row)
        value.update(format=10, case_count=5, ordinary_replacement_closed_stderr_qualified=True)
        return value

    def test_closed_stderr_markers_do_not_substitute_for_original_case(self):
        def receive(lines, name):
            actor = object.__new__(f.InitialActor)
            actor.pending = bytearray(('\n'.join(lines) + '\n').encode()); actor.records = []
            return actor.receive_replacement(name=name)
        value = OrdinaryReplacementReceiptControls.native()
        value['case'] = c.CLOSED_STDERR_CASE
        stdout = ('\n'.join(f.CLOSED_STDERR_OUTPUT) + '\n').encode()
        value['startup_streams'].update(stdout_bytes=len(stdout), stdout_sha256=c.reference(stdout)['sha256'])
        lines = [*f.CLOSED_STDERR_OUTPUT, json.dumps(value)]
        self.assertEqual(receive(lines, c.CLOSED_STDERR_CASE), (value, list(f.CLOSED_STDERR_OUTPUT)))
        f.validate_native_replacement(value, list(f.CLOSED_STDERR_OUTPUT), name=c.CLOSED_STDERR_CASE)
        for name, markers in ((c.REPLACEMENT_CASE, f.CLOSED_STDERR_OUTPUT),
                              (c.CLOSED_STDERR_CASE, f.REPLACEMENT_OUTPUT), ('arbitrary-mask', f.CLOSED_STDERR_OUTPUT)):
            with self.subTest(name=name), self.assertRaises(ValueError): receive([*markers, json.dumps(value)], name)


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
