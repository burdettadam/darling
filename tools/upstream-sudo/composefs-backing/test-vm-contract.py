#!/usr/bin/env python3
"""Check the native/authority VM boundary without launching a VM or changing mounts."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch


HERE = Path(__file__).resolve().parent
description = importlib.util.spec_from_file_location('composefs_vm_contract_test', HERE / 'vm-run.py')
api = importlib.util.module_from_spec(description)
description.loader.exec_module(api)


def openssl_link(raw=b'-lssl -lcrypto -l:libjitterentropy.a -lz -lzstd -ldl -pthread \n'):
    return {'command': list(api.OPENSSL_LINK_COMMAND), 'stdout': raw.decode('ascii'),
            'stdout_sha256': api.sha256(raw), 'rustc_args': api.openssl_link_arguments(raw)}


def contract(authority=False, *, server_startup=False):
    files = {name: '1' * 64 for name in api.source_names(authority, server_startup=server_startup)}
    patch_contract, contract_sha = api.dependency.contract(HERE)
    files[api.MODULE + '/' + api.dependency.CONTRACT] = contract_sha
    files[api.MODULE + '/' + api.dependency.PATCH] = patch_contract['patch_sha256']
    value = {'format': 1, 'kind': 'darling-composefs-vm-input', 'nonce': '2' * 32,
        'root_commit': '3' * 40, 'actor_uid': 1001, 'actor_gid': 1001,
        'source_files': files, 'source_digest': api.sha256(api.encoded(files)),
        'probe_sha256': '4' * 64, 'probe_runtime_sha256': api.sha256(api.encoded(api.RUNTIME_MANIFEST)),
        'payload_sha256': '5' * 64,
        'kernel': {'release': api.RELEASE, 'image_sha256': '6' * 64, 'config_sha256': '7' * 64},
        'runtime_files': {'ld-linux-x86-64.so.2': {'source_path': '/usr/lib/ld-linux-x86-64.so.2',
                                                  'bytes': 1024, 'sha256': '8' * 64}},
        'build': {'rust_version': api.RUST_VERSION, 'upstream_rev': api.UPSTREAM_REV,
                  'lockfile_sha256': files[api.MODULE + '/probe/Cargo.lock'],
                  'default_features': False, 'features': [], 'erofs_source_fd_required': True,
                  'proc_source_fallback': False, 'dependency_patch': {
                      'contract_sha256': contract_sha, **{key: patch_contract[key] for key in
                          ('patch_sha256', 'upstream_tree', 'patched_tree', 'source_digest',
                           'tracked_files', 'source_bytes')}},
                  'resolved_composefs': {name: {'features': [], 'source': None, 'version': '0.10.1',
                      'manifest': 'crates/' + name + '/Cargo.toml'} for name in api.dependency.PACKAGES}}}
    if authority:
        inputs = {api.SERVER + '/tests/host/composefs_authority_test.cpp': '9' * 64}
        value.update(format=3, mode='authority', mount_helper_sha256='c' * 64, authority={'server_commit': 'a' * 40,
            'source_files': inputs, 'source_digest': api.sha256(api.encoded(inputs)), 'consumer_sha256': 'b' * 64})
        value['build']['mount_helper'] = {**api.HELPER_BUILD, 'openssl_link': openssl_link(), 'elf': {
            'class': 'ELF64', 'machine': 'x86-64', 'type': 'static-pie', 'interpreter': False, 'needed': []}}
    if server_startup:
        value.update(format=4, server_startup={
            'format': 1, 'root_commit': value['root_commit'], 'server_commit': value['authority']['server_commit'],
            'bootstrap_commit': 'd' * 40, 'source_digest': 'e' * 64,
            'build_inventory': {'bytes': 4096, 'sha256': 'f' * 64},
            'build_receipt': {'bytes': 1024, 'sha256': 'a' * 64},
            'runtime_manifest': {'bytes': 512, 'sha256': 'b' * 64},
            'binaries': {name: {'bytes': 1024, 'sha256': 'c' * 64} for name in api.SERVER_BINARIES}})
    return value


def receipt(value):
    result = {key: value[key] for key in ('nonce', 'source_digest', 'actor_uid', 'actor_gid',
              'probe_sha256', 'probe_runtime_sha256', 'payload_sha256')}
    result.update(kind='darling-composefs-native', status='completed', **api.UNQUALIFIED)
    result.update({key: True for key in ('root_fixture_removed', 'all_children_reaped',
                   'outer_mounts_unchanged', 'private_proc_verified', 'private_proc_removed')})
    if value.get('mode') == 'authority':
        result.update(kind='darling-composefs-authority-native',
            mount_helper_sha256=value['mount_helper_sha256'],
            **{key: True for key in api.AUTHORITY_OUTCOMES},
            server_commit=value['authority']['server_commit'],
            authority_source_digest=value['authority']['source_digest'],
            consumer_sha256=value['authority']['consumer_sha256'])
    else:
        result.update(identity_gate=True, adoption_eligible=True, candidate_status='supported')
    return result


def server_payload(directory, value):
    """Inert bytes for packaging controls, never executed as a native proof."""
    binding = value['server_startup']
    def write(name, raw):
        (directory / name).write_bytes(raw)
        return {'bytes': len(raw), 'sha256': api.sha256(raw)}
    for name in api.SERVER_BINARIES:
        binding['binaries'][name] = write(name, b'\x7fELF-inert-contract-control-' + name.encode('ascii'))
    runtime = {'format': 1, 'libraries': value['runtime_files'],
               'ldd_output_sha256': {name: '1' * 64 for name in api.SERVER_BINARIES}}
    binding['runtime_manifest'] = write('runtime.json', api.encoded(runtime))
    build = {key: binding[key] for key in ('root_commit', 'server_commit', 'bootstrap_commit',
                                          'source_digest', 'build_inventory', 'runtime_manifest')}
    build.update(format=1, kind='actual-native-server-build',
                 binaries={name: {'built': entry, 'packaged': entry} for name, entry in binding['binaries'].items()},
                 source_files=100, compiled_project_inputs=80, generated_inputs=10, system_inputs=20,
                 production_sources=40, stubs=False, runtime_executed=False,
                 darwin_guest_qualified=False, launchd_qualified=False)
    binding['build_receipt'] = write('build-receipt.json', api.encoded(build))
    return build


class ContractTests(unittest.TestCase):
    def test_server_startup_has_an_explicit_fourth_format_and_source_closure(self):
        value = contract(True, server_startup=True)
        api.validate_contract(value)
        self.assertIn(api.SERVER_STARTUP + '/build.py', value['source_files'])
        self.assertNotIn(api.SERVER_STARTUP + '/build.py', contract(True)['source_files'])
        self.assertNotIn('server_startup', api.source_receipt(value['source_files'], value['authority']))
        for changed in ('format', 'mode', 'sources', 'root_commit', 'server_commit', 'missing-binding'):
            altered = copy.deepcopy(value)
            if changed == 'format':
                altered['format'] = 3
            elif changed == 'mode':
                del altered['mode']
            elif changed == 'sources':
                del altered['source_files'][api.SERVER_STARTUP + '/build.py']
                altered['source_digest'] = api.sha256(api.encoded(altered['source_files']))
            elif changed == 'missing-binding':
                del altered['server_startup']
            else:
                altered['server_startup'][changed] = '0' * 40
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                api.validate_contract(altered)
        with self.assertRaises(ValueError):
            api.source_names(False, server_startup=True)

    def test_server_startup_compact_binding_requires_both_binaries_and_full_inventory_digest(self):
        for changed in ('inventory', 'receipt', 'runtime', 'production', 'fixture', 'extra', 'size', 'digest'):
            binding = contract(True, server_startup=True)['server_startup']
            if changed in ('inventory', 'receipt', 'runtime'):
                del binding[{'inventory': 'build_inventory', 'receipt': 'build_receipt',
                             'runtime': 'runtime_manifest'}[changed]]
            elif changed in ('production', 'fixture'):
                del binding['binaries']['darlingserver' if changed == 'production' else 'server-startup-test']
            elif changed == 'extra':
                binding['binaries']['../unbound'] = binding['binaries']['darlingserver']
            elif changed == 'size':
                binding['build_inventory']['bytes'] = api.MAX_SERVER_INVENTORY + 1
            else:
                binding['source_digest'] = 'HEAD'
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                api.validate_server_binding(binding)

    def test_server_payload_binds_receipt_executables_and_copied_runtime(self):
        with tempfile.TemporaryDirectory(prefix='server-payload-contract-') as temporary:
            directory = Path(temporary)
            value = contract(True, server_startup=True)
            build = server_payload(directory, value)
            binding = value['server_startup']
            payload = api.server_runtime_matches(binding, directory, value['runtime_files'])
            self.assertEqual(set(payload), set(api.SERVER_BINARIES) | {'build-receipt.json', 'runtime.json'})
            with self.assertRaises(ValueError):
                api.server_runtime_matches(binding, directory, {})
            original = (directory / 'darlingserver').read_bytes()
            (directory / 'darlingserver').write_bytes(original + b'changed')
            with self.assertRaises(ValueError):
                api.server_payload(binding, directory)
            (directory / 'darlingserver').write_bytes(original)
            # Even a digest-bound receipt cannot turn a stub or different build
            # identity into the required actual native Server closure.
            for changed in ('stubs', 'root_commit', 'build_inventory', 'fixture'):
                altered = copy.deepcopy(build)
                if changed == 'stubs':
                    altered['stubs'] = True
                elif changed == 'root_commit':
                    altered['root_commit'] = '0' * 40
                elif changed == 'build_inventory':
                    altered['build_inventory']['sha256'] = '0' * 64
                else:
                    altered['binaries']['server-startup-test']['packaged']['sha256'] = '0' * 64
                raw = api.encoded(altered)
                (directory / 'build-receipt.json').write_bytes(raw)
                changed_binding = dict(binding, build_receipt={'bytes': len(raw), 'sha256': api.sha256(raw)})
                with self.subTest(changed=changed), self.assertRaises(ValueError):
                    api.server_payload(changed_binding, directory)

    def test_server_join_cannot_be_inferred_from_six_component_joins(self):
        value = contract(True, server_startup=True)
        native = receipt(value)
        for flag in (None, False, 0, 1):
            altered = dict(native)
            if flag is not None:
                altered['server_startup_joined'] = flag
            with self.subTest(flag=flag), self.assertRaises(ValueError):
                api.verify_native(altered, value)
        old = contract(True)
        with self.assertRaises(ValueError):
            api.verify_native(dict(receipt(old), server_startup_joined=True), old)
        blocked = dict(native, status='blocked', server_startup_joined=False,
                       **{key: False for key in api.AUTHORITY_OUTCOMES})
        api.verify_native(blocked, value)
        proof = {'contract-control': 'validation-must-run'}
        verifier = Mock()
        with patch.object(api, 'load', return_value=verifier):
            api.verify_native(dict(native, server_startup_joined=True,
                                   authority={'server_startup': proof}), value)
        verifier.validate_result.assert_called_once_with(proof, value['server_startup'])

    def test_openssl_static_closure_preserves_named_archive_order_and_repeats(self):
        # Ubuntu 26.04 libcrypto.pc uses GNU's named static archive form; the
        # pinned pkg-config crate's rustc-link-arg for it is not transitive.
        # https://lists.ubuntu.com/archives/foundations-bugs/2026-August/551051.html
        raw = (b'-L/usr/lib/x86_64-linux-gnu -lssl -lz -lcrypto '
               b'-l:libjitterentropy.a -lz -lzstd -ldl -pthread\n')
        self.assertEqual(api.openssl_link_arguments(raw), [
            '-L', 'native=/usr/lib/x86_64-linux-gnu',
            '-l', 'static:+verbatim=libssl.a', '-l', 'static:+verbatim=libz.a',
            '-l', 'static:+verbatim=libcrypto.a', '-l', 'static:+verbatim=libjitterentropy.a',
            '-l', 'static:+verbatim=libz.a', '-l', 'static:+verbatim=libzstd.a',
            '-l', 'static:+verbatim=libdl.a', '-l', 'static:+verbatim=libpthread.a'])
        self.assertNotIn('libjitterentropy.a', ' '.join(api.openssl_link_arguments(
            b'-lssl -lz -lzstd -ldl -pthread -lcrypto -lz -lzstd -ldl -pthread\n')))

    def test_openssl_static_closure_rejects_unbounded_or_nonlibrary_options(self):
        for raw in (b'', b' ' * 4097, b'-lssl -lcrypto ' + b'-lz ' * 63,
                    b'-lssl -lcrypto\xff', b'-lcrypto -lssl', b'-lssl', b'-lssl -lcrypto -lssl',
                    b'-lssl -lcrypto -Wl,-rpath,/tmp', b'-lssl -lcrypto @args',
                    b'-lssl -lcrypto -L/tmp', b'-lssl -lcrypto -L/usr/lib/../tmp',
                    b'-lssl -lcrypto -l:../libjitterentropy.a', b'-lssl -lcrypto -l:libcrypto.so',
                    b'-lssl -lcrypto -lm', b'-lssl -lcrypto $(command)'):
            with self.subTest(raw=raw[:100]), self.assertRaises(ValueError):
                api.openssl_link_arguments(raw)

    def test_openssl_static_receipt_binds_the_final_native_arguments(self):
        value = contract(True)
        api.validate_contract(value)
        for change in ('missing', 'extra', 'command', 'stdout', 'digest', 'arguments', 'order'):
            altered = copy.deepcopy(value)
            helper = altered['build']['mount_helper']
            link = helper['openssl_link']
            if change == 'missing':
                del helper['openssl_link']
            elif change == 'extra':
                link['unchecked_archive'] = '/tmp/extra.a'
            elif change == 'command':
                link['command'] = ['/bin/sh', '-c', 'pkg-config --libs openssl']
            elif change == 'stdout':
                link['stdout'] = '-lssl -lcrypto\n'
            elif change == 'digest':
                link['stdout_sha256'] = '0' * 64
            elif change == 'arguments':
                link['rustc_args'].extend(('-C', 'link-arg=-shared'))
            else:
                link['rustc_args'][1], link['rustc_args'][3] = link['rustc_args'][3], link['rustc_args'][1]
            with self.subTest(change=change), self.assertRaises(ValueError):
                api.validate_contract(altered)

    def test_static_helper_rejects_interpreter_dependencies_and_malformed_tables(self):
        def elf(*, kind=2, dynamic=(0, 0)):
            raw = bytearray(192)
            ident = b'\x7fELF\x02\x01\x01' + b'\0' * 9
            struct.pack_into('<16sHHIQQQIHHHHHH', raw, 0, ident, 3, 62, 1, 0, 64, 0, 0, 64, 56, 2, 0, 0, 0)
            struct.pack_into('<IIQQQQQQ', raw, 64, 1, 5, 0, 0, 0, len(raw), len(raw), 4096)
            struct.pack_into('<IIQQQQQQ', raw, 120, kind, 4, 176, 0, 0, 16, 16, 8)
            struct.pack_into('<qQ', raw, 176, *dynamic)
            return bytes(raw)
        self.assertEqual(api.static_helper_elf(elf()), contract(True)['build']['mount_helper']['elf'])
        rejected = [elf(kind=3), elf(dynamic=(1, 0)), elf(dynamic=(5, 0)), elf()[:175], b'#! /bin/sh\n']
        wrong_machine = bytearray(elf())
        struct.pack_into('<H', wrong_machine, 18, 183)
        rejected.append(bytes(wrong_machine))
        bad_table = bytearray(elf())
        struct.pack_into('<Q', bad_table, 32, 2**64 - 1)
        rejected.append(bytes(bad_table))
        for index, raw in enumerate(rejected):
            with self.subTest(index=index), self.assertRaises(ValueError):
                api.static_helper_elf(raw)

    def test_helper_identity_and_static_contract_cannot_be_omitted_or_softened(self):
        for change in ('missing', 'digest', 'dynamic', 'numeric-bool', 'float-fd', 'arguments'):
            value = contract(True)
            if change == 'missing':
                del value['mount_helper_sha256']
            elif change == 'digest':
                value['mount_helper_sha256'] = 'not-a-digest'
            elif change == 'dynamic':
                value['build']['mount_helper']['elf']['needed'] = ['libcrypto.so.3']
            elif change == 'numeric-bool':
                value['build']['mount_helper']['elf']['interpreter'] = 0
            elif change == 'float-fd':
                value['build']['mount_helper']['repository_fd'] = 3.0
            else:
                value['build']['mount_helper']['extra_args'] = []
            with self.subTest(change=change), self.assertRaises(ValueError):
                api.validate_contract(value)
        value = contract(True)
        evidence = receipt(value)
        evidence['mount_helper_sha256'] = '0' * 64
        with self.assertRaises(ValueError):
            api.verify_native(evidence, value)

    def test_helper_profile_requires_literal_enforcement_and_no_compatibility_features(self):
        controller = api.authority_controller().backing
        value = {'production_activation': False, 'erofs_source_fd_required': True,
            'proc_source_fallback': False, 'composefs_commit': api.UPSTREAM_REV,
            'composefs_optional_features': [], 'pre_6_15': False, 'rhel9': False}
        controller.validate_profile(value)
        for field in ('erofs_source_fd_required', 'proc_source_fallback', 'pre_6_15', 'rhel9'):
            for replacement in (None, 0, 1, 'true', not value[field]):
                with self.subTest(field=field, replacement=replacement), self.assertRaises(ValueError):
                    controller.validate_profile({**value, field: replacement})
        with self.assertRaises(ValueError):
            controller.validate_profile({**value, 'composefs_optional_features': ['pre-6.15']})

    def test_build_receipt_cannot_claim_pristine_git_or_substitute_patch_identity(self):
        for change in ('git-source', 'manifest', 'features', 'policy', 'fallback', 'tree', 'inventory'):
            value = contract(True)
            build = value['build']
            if change == 'git-source':
                build['resolved_composefs']['composefs']['source'] = 'git+' + api.dependency.UPSTREAM_URL
            elif change == 'manifest':
                build['resolved_composefs']['composefs']['manifest'] = 'unbound/Cargo.toml'
            elif change == 'features':
                build['resolved_composefs']['composefs']['features'] = ['rhel9']
            elif change == 'policy':
                build['erofs_source_fd_required'] = 1
            elif change == 'fallback':
                build['proc_source_fallback'] = 0
            elif change == 'tree':
                build['dependency_patch']['patched_tree'] = 'a' * 40
            else:
                build['dependency_patch']['source_digest'] = 'a' * 64
            with self.subTest(change=change), self.assertRaises(ValueError):
                api.validate_contract(value)

    def test_authority_consumes_the_flat_profile_before_building(self):
        controller = api.authority_controller()
        # Actual profile response recorded in fork run 47414213223; only the
        # build command nests these fields under "profile" (probe/src/main.rs).
        profile = {'command': 'profile', 'schema': 1, 'ok': True,
            'composefs_commit': api.UPSTREAM_REV, 'composefs_version': '0.10.1',
            'composefs_optional_features': [], 'content_verity': 'require',
            'fsverity_algorithm': 'fsverity-sha256-12', 'fsverity_block_size': 4096,
            'hardlinks': 'tracked', 'image_format': 'v1', 'integrity_policy': 'explicit-enabled',
            'pre_6_15': False, 'rhel9': False, 'target': 'x86_64-unknown-linux-gnu',
            'erofs_source_fd_required': True, 'proc_source_fallback': False,
            'production_activation': False}
        root = Path('/unused-composefs-profile-contract')
        fixture = {'probe': root / 'probe', 'runtime': {},
                   'generations': {label: {'tree': root / label} for label in ('a', 'b')}}
        for activation in (False, True, None, 0):
            value = dict(profile)
            if activation is None:
                del value['production_activation']
            else:
                value['production_activation'] = activation
            probe = Mock()
            probe.call.side_effect = [value, ValueError('test stopped before native build')]
            with self.subTest(activation=activation), \
                    patch.object(controller.backing, 'private_proc', return_value=(None, None)), \
                    patch.object(controller.backing, 'Probe', return_value=probe), \
                    patch.object(controller.os, 'waitpid', side_effect=ChildProcessError):
                result = controller.namespace_run(root, fixture, 1001, 1001)
            allowed = activation is False
            self.assertEqual([call.args[0] for call in probe.call.call_args_list],
                             ['profile', 'build'] if allowed else ['profile'])
            self.assertEqual(result['error'], 'ValueError: ' + ('test stopped before native build'
                if allowed else 'upstream helper selected production activation'))
            self.assertFalse(result['authority_joined'])
            self.assertFalse(result['capture_drop_joined'])
            self.assertFalse(result['startup_owner_joined'])
            self.assertFalse(result['source_fd_contract_joined'])
            self.assertFalse(result['startup_coordinator_joined'])
            self.assertFalse(result['installed_selector_joined'])
            self.assertFalse(result['runtime_admitted'])

    def test_native_schema_remains_accepted(self):
        value = contract()
        api.validate_contract(value)
        api.verify_native(receipt(value), value)
        self.assertEqual(api.source_names(), api.SOURCE_NAMES)
        self.assertNotIn('authority', value)
        self.assertNotIn('mode', value)

    def test_authority_schema_and_join_have_separate_evidence(self):
        value = contract(True)
        api.validate_contract(value)
        native = receipt(value)
        self.assertNotIn('identity_gate', native)
        api.verify_native(native, value)
        self.assertEqual(api.source_receipt(value['source_files'], value['authority'])['authority'],
            {key: value['authority'][key] for key in ('server_commit', 'source_files', 'source_digest')})

    def test_modes_require_their_exact_schema_and_source_set(self):
        cases = []
        value = contract(True)
        value['format'] = 1
        cases.append(value)
        value = contract()
        value['mode'] = 'native'
        cases.append(value)
        value = contract(True)
        del value['source_files'][api.MODULE + '/authority.py']
        value['source_digest'] = api.sha256(api.encoded(value['source_files']))
        cases.append(value)
        value = contract()
        value['source_files'][api.MODULE + '/authority.py'] = 'a' * 64
        value['source_digest'] = api.sha256(api.encoded(value['source_files']))
        cases.append(value)
        for index, value in enumerate(cases):
            with self.subTest(case=index), self.assertRaises(ValueError):
                api.validate_contract(value)

    def test_authority_contract_rejects_unbound_or_escaping_inputs(self):
        for change in ('digest', 'path', 'commit', 'extra'):
            value = contract(True)
            bound = value['authority']
            if change == 'digest':
                bound['source_digest'] = '0' * 64
            elif change == 'path':
                bound['source_files'] = {api.SERVER + '/../outside': 'a' * 64}
                bound['source_digest'] = api.sha256(api.encoded(bound['source_files']))
            elif change == 'commit':
                bound['server_commit'] = 'HEAD'
            else:
                bound['runtime_admitted'] = True
            with self.subTest(change=change), self.assertRaises(ValueError):
                api.validate_contract(value)

    def test_receipts_cannot_cross_modes_or_omit_join(self):
        authority, native = contract(True), contract()
        for evidence, value in ((receipt(native), authority), (receipt(authority), native)):
            with self.assertRaises(ValueError):
                api.verify_native(evidence, value)
        for field, replacement in (('authority_joined', False), ('capture_drop_joined', False),
                                    ('authority_joined', 1), ('capture_drop_joined', 1),
                                    ('startup_owner_joined', False), ('startup_owner_joined', 1),
                                    ('startup_coordinator_joined', False), ('startup_coordinator_joined', 1),
                                    ('installed_selector_joined', False), ('installed_selector_joined', 1),
                                    ('consumer_sha256', '0' * 64),
                                    ('authority_source_digest', '0' * 64), ('server_commit', '0' * 40)):
            evidence = receipt(authority)
            evidence[field] = replacement
            with self.subTest(field=field), self.assertRaises(ValueError):
                api.verify_native(evidence, authority)

    def test_capture_drop_requires_completed_evidence_and_literal_booleans(self):
        value = contract(True)
        for status in ('failed', 'blocked'):
            evidence = {**receipt(value), 'status': status, **{key: False for key in api.AUTHORITY_OUTCOMES}}
            api.verify_native(evidence, value)
            for field in api.AUTHORITY_OUTCOMES[1:]:
                with self.subTest(status=status, field=field), self.assertRaises(ValueError):
                    api.verify_native({**evidence, field: True}, value)
        for field in api.AUTHORITY_OUTCOMES:
            for replacement in (None, 0, 1, 'true'):
                evidence = {**receipt(value), field: replacement}
                with self.subTest(field=field, replacement=replacement), self.assertRaises(ValueError):
                    api.verify_native(evidence, value)

    def test_mount_attachment_is_owned_before_response_or_trace_validation(self):
        backing = api.authority_controller().backing
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for index, failure in enumerate(('helper-response', 'trace', 'no-attachment')):
                target, mounted = root / str(index), []
                probe = Mock()
                if failure == 'helper-response':
                    probe.call.side_effect = ValueError('invalid helper response after attach')
                else:
                    probe.call.return_value = {'ok': True, 'userspace_handles_closed': True}
                identities = [11, 11 if failure == 'no-attachment' else 12]
                with self.subTest(failure=failure), \
                        patch.object(backing.native, 'mount_id', side_effect=identities), \
                        patch.object(backing, 'trace_observation', return_value={},
                            side_effect=None if failure == 'no-attachment' else ValueError('invalid trace')), \
                        self.assertRaises(ValueError):
                    backing.compose_mount(probe, root / 'repo', '1' * 64, target, mounted, root / 'trace')
                self.assertEqual(mounted, [] if failure == 'no-attachment' else [target])

    def test_authority_completion_never_promotes_wider_qualification_or_hides_cleanup(self):
        value = contract(True)
        for field in api.UNQUALIFIED:
            evidence = receipt(value)
            evidence[field] = True
            with self.subTest(field=field), self.assertRaises(ValueError):
                api.verify_native(evidence, value)
        for field in ('root_fixture_removed', 'all_children_reaped', 'outer_mounts_unchanged',
                      'private_proc_verified', 'private_proc_removed'):
            evidence = receipt(value)
            evidence[field] = False
            with self.subTest(field=field), self.assertRaises(ValueError):
                api.verify_native(evidence, value)

    def test_runtime_manifest_and_inventory_remain_bounded(self):
        for change in ('manifest', 'loader', 'oversize', 'path'):
            value = contract()
            if change == 'manifest':
                value['probe_runtime_sha256'] = '0' * 64
            elif change == 'loader':
                value['runtime_files'] = {'libc.so.6': value['runtime_files']['ld-linux-x86-64.so.2']}
            elif change == 'oversize':
                value['runtime_files']['ld-linux-x86-64.so.2']['bytes'] = api.MAX_PROBE + 1
            else:
                value['runtime_files']['../loader'] = copy.deepcopy(value['runtime_files']['ld-linux-x86-64.so.2'])
            with self.subTest(change=change), self.assertRaises(ValueError):
                api.validate_contract(value)

    def test_authority_receipt_requires_the_actual_behavior_and_retirement(self):
        controller = api.authority_controller()
        value = {'checks': 123, 'entry_counts': [18, 18], 'descriptors_retired': True,
            'idle_backing_descriptors': 2, 'explicit_guest_policy_enforced': True,
            'shared_paths_and_descriptions': True, 'cross_generation_refused': True,
            'native_fid_collision_observed': False, 'policy_only_isolation': True,
            'old_description_lifetime': True, 'runtime_admitted': False}
        controller.validate_observations(value, [18, 18])
        for field in value:
            incomplete = dict(value)
            del incomplete[field]
            with self.subTest(missing=field), self.assertRaises(ValueError):
                controller.validate_observations(incomplete, [18, 18])
        for field, replacement in (('checks', True), ('entry_counts', [18, 17]),
                ('idle_backing_descriptors', 3), ('runtime_admitted', True),
                ('explicit_guest_policy_enforced', False), ('policy_only_isolation', False),
                ('old_description_lifetime', False), ('native_fid_collision_observed', 1)):
            with self.subTest(invalid=field), self.assertRaises(ValueError):
                controller.validate_observations({**value, field: replacement}, [18, 18])
        withdrawn = {'checks': 12, 'confinement_loss_refused': True, 'sticky_withdrawal': True,
            'descriptors_retired': True, 'runtime_admitted': False}
        controller.validate_observations(withdrawn, [18, 18], withdrawal=True)
        for field in ('confinement_loss_refused', 'sticky_withdrawal', 'descriptors_retired'):
            with self.subTest(withdrawal=field), self.assertRaises(ValueError):
                controller.validate_observations({**withdrawn, field: False}, [18, 18], withdrawal=True)

    def test_transition_receipt_requires_policy_drop_and_retirement_without_startup_promotion(self):
        controller = api.authority_controller()
        value = {'checks': 123, 'entry_count': 18, 'descriptors_retired': True,
            'idle_backing_descriptors': 1, 'explicit_guest_policy_enforced': True,
            'shared_paths_and_descriptions': True, 'native_transition_completed': True,
            'signal_mask_restored': True, 'runtime_admitted': False, 'production_startup': False}
        controller.validate_transition_observations(value, 18)
        for field in value:
            incomplete = dict(value)
            del incomplete[field]
            with self.subTest(missing=field), self.assertRaises(ValueError):
                controller.validate_transition_observations(incomplete, 18)
        for field, replacement in (('checks', True), ('entry_count', 17), ('entry_count', True),
                ('idle_backing_descriptors', True), ('idle_backing_descriptors', 2),
                ('native_transition_completed', 1), ('signal_mask_restored', False),
                ('runtime_admitted', 0), ('production_startup', True)):
            with self.subTest(invalid=field, replacement=replacement), self.assertRaises(ValueError):
                controller.validate_transition_observations({**value, field: replacement}, 18)

    def test_single_root_readiness_is_bound_to_the_transition_mode(self):
        controller = api.authority_controller()
        root = Path('/private/selected-composefs')
        initial = {'ready': True, 'host_pid': 123, 'root_fd': 7, 'root_fds': [7],
                   'retained_descriptors': 1, 'dumpable': 0, 'native_transition': True}
        with patch.object(controller.os, 'listdir', return_value=['0', '1', '2', '7']), \
                patch.object(controller.os, 'readlink', return_value=str(root)), \
                patch.object(controller.native, 'sibling', return_value={'denied': True}) as sibling:
            observed = controller.observe_actor(initial, [root], 1001, 1001, native_transition=True)
            self.assertEqual(observed['backing_roots'], 1)
            self.assertEqual(observed['descriptors'], [0, 1, 2, 7])
            sibling.assert_called_once_with(1001, 1001, root, initial)
            for changed in ({**initial, 'native_transition': 1}, {**initial, 'retained_descriptors': True},
                            {**initial, 'root_fds': [7, 8]}, {**initial, 'root_fd': 8}):
                with self.subTest(readiness=changed), self.assertRaises(ValueError):
                    controller.observe_actor(changed, [root], 1001, 1001, native_transition=True)
            with self.assertRaises(ValueError):
                controller.observe_actor(initial, [root], 1001, 1001)

    def test_terminal_transition_reaps_and_requires_exact_exit_without_readiness(self):
        controller = api.authority_controller()
        environment = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'LANG': 'C'}
        command = [sys.executable, '-I', '-B', '-c', 'import sys; sys.exit(71)']
        result = controller.terminal_transition(command, environment)
        self.assertEqual(result['returncode'], 71)
        self.assertTrue(result['child_reaped'])
        self.assertEqual(result['stdout'], '')
        for code in ('import sys; sys.exit(0)', 'import sys; print("ready"); sys.exit(71)'):
            with self.subTest(code=code), self.assertRaises(ValueError):
                controller.terminal_transition(command[:-1] + [code], environment)
        with tempfile.TemporaryDirectory() as directory:
            marker = Path(directory) / 'pid'
            code = 'import os,pathlib,sys,time; pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(30)'
            with self.assertRaises(subprocess.TimeoutExpired):
                controller.terminal_transition(command[:-1] + [code, str(marker)], environment, seconds=1)
            with self.assertRaises(ProcessLookupError):
                os.kill(int(marker.read_text()), 0)

    def test_reused_fixture_id_preserves_original_publication_and_exact_policy(self):
        controller = api.authority_controller()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifests = []
            for index in range(2):
                original = root / ('published-' + str(index))
                original.mkdir()
                (original / 'metadata').mkdir()
                manifest = {'generation_id': str(index + 1) * 32,
                            'entries': [{'path': 'private/config', 'uid': 999 + index, 'mode': '0000'}]}
                raw = api.encoded(manifest)
                (original / 'generation.json').write_bytes(raw)
                (original / 'input.json').write_bytes(b'{"fixture":true}\n')
                (original / 'metadata/core.json').write_bytes(b'authored catalog bytes\n')
                selected = controller.selected_policy(original, root / ('selected-' + str(index)))
                destination = selected['directory']
                self.assertEqual((original / 'generation.json').read_bytes(), raw)
                self.assertEqual(selected['original_manifest_sha256'], api.sha256(raw))
                self.assertTrue(selected['test_only_policy_copy'])
                self.assertEqual(selected['generation_id'], controller.COLLIDING_GENERATION)
                self.assertEqual(json.loads((destination / 'generation.json').read_bytes()),
                                 {**manifest, 'generation_id': controller.COLLIDING_GENERATION})
                for name in ('input.json', 'metadata/core.json'):
                    self.assertEqual((destination / name).read_bytes(), (original / name).read_bytes())
                self.assertEqual(selected['manifest_sha256'], api.sha256((destination / 'generation.json').read_bytes()))
                manifests.append(selected['manifest_sha256'])
            self.assertNotEqual(*manifests)
        self.assertEqual(len(controller.SOURCE_FILES), len(set(controller.SOURCE_FILES)))
        self.assertTrue({'tests/build-immutable-authority.sh', 'tests/build-composefs-authority.sh',
            'tests/host/immutable_authority_test_support.hpp'} <= set(controller.SOURCE_FILES))


@unittest.skipUnless(shutil.which('g++') and Path('/usr/bin/ldd').exists(), 'requires host C++ and ldd')
class RuntimeTests(unittest.TestCase):
    def test_cpp_runtime_is_packed_and_runs_through_the_copied_loader(self):
        loader = Path('/lib64/ld-linux-x86-64.so.2')
        if not loader.exists() or loader.stat().st_uid != 0:
            self.skipTest('requires native root-owned runtime libraries; this host maps the loader to another owner')
        class Commands:
            def run(self, label, argv, seconds):
                return {}, subprocess.check_output(argv, timeout=seconds), b''
        with tempfile.TemporaryDirectory(prefix='composefs-runtime-contract-') as directory:
            work = Path(directory).resolve()
            source, consumer = work / 'consumer.cpp', work / 'consumer'
            source.write_text('#include <iostream>\nint main() { std::cout << "runtime union verified\\n"; }\n')
            subprocess.run(['/usr/bin/g++', str(source), '-o', str(consumer)], check=True, timeout=30)
            files, _ = api.pack_runtime(Path('/usr/bin/true').resolve(), work, Commands(), (consumer,))
            self.assertIn('libstdc++.so.6', files)
            runtime = work / 'probe-runtime'
            loader = runtime / 'ld-linux-x86-64.so.2'
            loader.chmod(0o555)
            observed = subprocess.check_output([str(loader), '--library-path', str(runtime), str(consumer)], timeout=15)
            self.assertEqual(observed, b'runtime union verified\n')
            for name, entry in files.items():
                self.assertEqual(api.sha256((runtime / name).read_bytes()), entry['sha256'])


if __name__ == '__main__':
    unittest.main()
