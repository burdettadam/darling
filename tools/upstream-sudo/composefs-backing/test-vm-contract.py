#!/usr/bin/env python3
"""Check the native/authority VM boundary without launching a VM or changing mounts."""
from concurrent.futures import ThreadPoolExecutor
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import textwrap
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


HERE = Path(__file__).resolve().parent
description = importlib.util.spec_from_file_location('composefs_vm_contract_test', HERE / 'vm-run.py')
api = importlib.util.module_from_spec(description)
description.loader.exec_module(api)


def openssl_link(raw=b'-lssl -lcrypto -l:libjitterentropy.a -lz -lzstd -ldl -pthread \n'):
    return {'command': list(api.OPENSSL_LINK_COMMAND), 'stdout': raw.decode('ascii'),
            'stdout_sha256': api.sha256(raw), 'rustc_args': api.openssl_link_arguments(raw)}


def contract(authority=False, *, server_startup=False, initial_macho=False, retained_memory=False):
    files = {name: '1' * 64 for name in api.source_names(authority,
        server_startup=server_startup, initial_macho=initial_macho, retained_memory=retained_memory)}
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
    if initial_macho:
        value.update(format=5, initial_macho={
            'format': 1, 'root_commit': value['root_commit'],
            'server_commit': value['authority']['server_commit'], 'xnu_commit': 'd' * 40,
            **{name: {'bytes': 1024, 'sha256': 'e' * 64} for name in
               ('core_receipt', 'core_inventory', 'runtime_manifest', 'native_runtime',
                'fixture_receipt', 'fixture', 'mldr')},
            'images': {name: {'bytes': 1024, 'sha256': digit * 64} for name, digit in
                       (('signed', '1'), ('unsigned', '2'), ('tampered', '3'))}})
    if retained_memory:
        value.update(format=6, retained_memory={
            'format': 1, 'source_sha256': files[api.RETAINED_MEMORY_MODULE + '/probe.c'],
            'binary': {'bytes': 1024, 'sha256': 'a' * 64},
            'elf': {'class': 'ELF64', 'machine': 'x86-64', 'type': 'static-pie',
                    'interpreter': False, 'needed': []},
            'kernel_parameter': api.RETAINED_MEMORY_PARAMETER, 'runtime_qualified': False})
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


def retained_memory_result(value, input_sha):
    observation = {'schema': 1, 'result': 'bounded_compatible', 'failure': '',
        'kernel_release': api.RELEASE, 'uids': [1001] * 3, 'gids': [1001] * 3,
        'supplementary_groups': 0, 'runtime_qualified': False,
        **{key: True for key in ('permission_controls', 'image_binding',
            'same_address_after_exec', 'post_exit_no_delivery')},
        'transfers': {name: {'count': count, 'errno': 0} for name, count in
            (('whole', 16), ('zero', 0), ('partial', 8), ('old_image', 0),
             ('new_image', 16), ('dead_old', 0), ('dead_new', 0))}}
    observation['transfers'].update({name: {'count': -1, 'errno': 5}
                                    for name in ('inaccessible', 'readonly', 'unmapped')})
    cmdline = api.vm_commandline(value, input_sha) + '\n'
    return {'binding_sha256': api.sha256(api.encoded(value['retained_memory'])),
        'kernel_parameter': api.RETAINED_MEMORY_PARAMETER, 'cmdline': cmdline,
        'cmdline_sha256': api.sha256(cmdline.encode('ascii')),
        'binary_before_sha256': 'a' * 64, 'binary_after_sha256': 'a' * 64,
        'returncode': 0, 'process_reaped': True, 'stdout': api.encoded(observation).decode('ascii'),
        'stderr': '', 'observation': observation, 'runtime_qualified': False, 'special_vma_qualified': False}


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
    def test_path_query_profile_requires_enumeration_and_counted_memory_binding(self):
        value = contract(True, server_startup=True, initial_macho=True, retained_memory=True)
        value['initial_macho'].update(format=6, startup_pipe_streams=True, regular_file_read=True,
            directory_descriptions=True, directory_enumeration=True, path_queries=True)
        api.validate_contract(value)
        self.assertEqual(api.vm_commandline(value, 'f' * 64).split().count(api.RETAINED_MEMORY_PARAMETER), 1)
        for field in ('directory_enumeration', 'regular_file_read'):
            altered = copy.deepcopy(value); del altered['initial_macho'][field]
            with self.subTest(field=field), self.assertRaises(ValueError): api.validate_contract(altered)
        old = contract(True, server_startup=True, initial_macho=True)
        old['initial_macho'].update(value['initial_macho'])
        with self.assertRaisesRegex(ValueError, 'counted-memory controls'): api.validate_contract(old)

    def test_enumeration_profile_retains_directory_and_counted_memory_bindings(self):
        value = contract(True, server_startup=True, initial_macho=True, retained_memory=True)
        value['initial_macho'].update(format=5, startup_pipe_streams=True, regular_file_read=True,
                                      directory_descriptions=True, directory_enumeration=True)
        api.validate_contract(value)
        self.assertEqual(api.vm_commandline(value, 'f' * 64).split().count(api.RETAINED_MEMORY_PARAMETER), 1)
        for change in ('directory_descriptions', 'regular_file_read'):
            malformed = copy.deepcopy(value)
            del malformed['initial_macho'][change]
            with self.subTest(change=change), self.assertRaises(ValueError): api.validate_contract(malformed)
        old = contract(True, server_startup=True, initial_macho=True)
        old['initial_macho'].update(value['initial_macho'])
        with self.assertRaisesRegex(ValueError, 'counted-memory controls'): api.validate_contract(old)

    def test_directory_profile_retains_the_file_and_memory_bindings(self):
        value = contract(True, server_startup=True, initial_macho=True, retained_memory=True)
        value['initial_macho'].update(format=4, startup_pipe_streams=True, regular_file_read=True,
                                      directory_descriptions=True)
        api.validate_contract(value)
        self.assertEqual(api.vm_commandline(value, 'f' * 64).split().count(api.RETAINED_MEMORY_PARAMETER), 1)
        old = contract(True, server_startup=True, initial_macho=True)
        old['initial_macho'].update(value['initial_macho'])
        with self.assertRaisesRegex(ValueError, 'counted-memory controls'): api.validate_contract(old)
        malformed = copy.deepcopy(value)
        del malformed['initial_macho']['regular_file_read']
        with self.assertRaises(ValueError): api.validate_contract(malformed)

    def test_regular_file_profile_retains_bound_no_force_memory_controls(self):
        value = contract(True, server_startup=True, initial_macho=True, retained_memory=True)
        value['initial_macho'].update(format=3, startup_pipe_streams=True, regular_file_read=True)
        api.validate_contract(value)
        self.assertEqual(api.vm_commandline(value, 'f' * 64).split().count(api.RETAINED_MEMORY_PARAMETER), 1)
        old = contract(True, server_startup=True, initial_macho=True)
        old['initial_macho'].update(format=3, startup_pipe_streams=True, regular_file_read=True)
        with self.assertRaisesRegex(ValueError, 'counted-memory controls'): api.validate_contract(old)

    def test_selected_large_file_witness_preserves_existing_authority_payloads(self):
        authored = api.authority_controller().backing.fixture_module
        for generation in ('a', 'b'):
            policy, contents, expected = authored.authored(b'inert guest', generation, authority=True)
            selected_policy, selected, selected_expected = authored.authored(
                b'inert guest', generation, authority=True, regular_file_read=True)
            name = authored.READ_WITNESS
            self.assertNotIn(name, contents)
            self.assertEqual({key: row for key, row in selected.items() if key != name}, contents)
            self.assertEqual({key: row for key, row in selected_expected.items() if key != name}, expected)
            original_policy = copy.deepcopy(selected_policy)
            original_policy['entries'] = [row for row in original_policy['entries'] if row['path'] != name]
            self.assertEqual(original_policy, policy)
            raw = selected[name]
            self.assertEqual(len(raw), 131089)
            self.assertTrue(all(byte == (index * 17 + 3) % 251 for index, byte in enumerate(raw)))
            self.assertEqual(len(contents['private/config']), 42)
            self.assertEqual(len(contents[authored.SHARED]), 64 * 1024)
        with self.assertRaises(ValueError): authored.authored(b'inert guest', 'a', regular_file_read=True)

    def test_guest_authority_handoff_preserves_the_selected_source_profile(self):
        guest = api.load('composefs_guest_source_handoff_test', HERE / 'vm-guest.py')
        controller = api.authority_controller()
        checkout = HERE.parents[2]
        read_text = Path.read_text

        def identity_map(path, *args, **kwargs):
            if str(path) in ('/proc/self/uid_map', '/proc/self/gid_map'):
                return '0 0 4294967295\n'
            return read_text(path, *args, **kwargs)

        for startup, initial, retained, omit_flag in ((False, False, False, False),
                (True, False, False, False), (True, True, False, False),
                (True, True, True, False), (True, True, True, True)):
            with self.subTest(startup=startup, initial=initial, retained=retained, omit_flag=omit_flag):
                value = contract(True, server_startup=startup, initial_macho=initial, retained_memory=retained)
                files = api.source_inventory(checkout, committed=False, authority=True,
                    server_startup=startup, initial_macho=initial, retained_memory=retained)
                value.update(source_files=files, source_digest=api.sha256(api.encoded(files)))
                value['build']['lockfile_sha256'] = files[api.MODULE + '/probe/Cargo.lock']
                if retained:
                    value['retained_memory']['source_sha256'] = files[api.RETAINED_MEMORY_MODULE + '/probe.c']
                api.validate_contract(value)
                with patch.object(guest, 'CHECKOUT', checkout):
                    command = guest.native_command(value, api.execution_timeouts(
                        initial_macho=initial, retained_memory=retained))
                self.assertEqual('--retained-memory-probe' in command, retained)
                if omit_flag:
                    command.remove('--retained-memory-probe')
                args = controller.parse_arguments(command[command.index('--checkout'):])
                # Exercise the actual controller source check, with only its
                # VM entry observations supplied by the unit fixture. Stop at
                # the first payload read, before runtime preparation or launch.
                with patch.object(controller, 'sys', SimpleNamespace(
                            flags=SimpleNamespace(isolated=True), dont_write_bytecode=True)), \
                        patch.object(controller, 'platform', SimpleNamespace(machine=lambda: 'x86_64')), \
                        patch.object(controller.shared, 'credentials', return_value={'uids': [0] * 4, 'gids': [0] * 4}), \
                        patch.object(Path, 'read_text', identity_map), \
                        patch.object(controller, 'os', SimpleNamespace(stat=lambda path: SimpleNamespace(st_ino=1))), \
                        patch.object(controller.resource, 'setrlimit'), \
                        patch.object(controller, 'source_files', return_value=value['authority']['source_files']), \
                        patch.object(controller, 'read_regular', side_effect=ValueError('test reached payload input')) as payload:
                    observed = controller.run(args)
                expected = 'authority source binding differs' if omit_flag else 'test reached payload input'
                self.assertEqual(observed['error'], 'ValueError: ' + expected)
                self.assertEqual(observed['status'], 'blocked')
                if omit_flag:
                    payload.assert_not_called()
                else:
                    payload.assert_called_once_with(args.payload, 1024**2)
                self.assertFalse(observed['authority_joined'])
                self.assertFalse(observed['runtime_admitted'])

    def test_retained_memory_is_an_explicit_bound_profile_with_unchanged_defaults(self):
        ordinary = contract(True, server_startup=True, initial_macho=True)
        value = contract(True, server_startup=True, initial_macho=True, retained_memory=True)
        api.validate_contract(ordinary)
        api.validate_contract(value)
        self.assertEqual(ordinary['format'], 5)
        self.assertEqual(value['format'], 6)
        self.assertEqual(set(value['source_files']) - set(ordinary['source_files']), set(api.RETAINED_MEMORY_SOURCES))
        before = api.vm_commandline(ordinary, 'b' * 64)
        self.assertNotIn('proc_mem', before)
        self.assertEqual(api.vm_commandline(value, 'b' * 64), before + ' proc_mem.force_override=never')
        baseline = api.execution_timeouts(initial_macho=True)
        extra = api.execution_timeouts(initial_macho=True, retained_memory=True)
        self.assertEqual(extra, {key: seconds + (30 if key in ('qemu', 'watch') else 0)
                                 for key, seconds in baseline.items()})
        for changed in ('format', 'source', 'kernel_parameter', 'binary', 'runtime_qualified', 'initial'):
            altered = copy.deepcopy(value)
            if changed == 'format':
                altered['format'] = 5
            elif changed == 'source':
                altered['retained_memory']['source_sha256'] = '0' * 64
            elif changed == 'kernel_parameter':
                altered['retained_memory']['kernel_parameter'] = 'proc_mem.force_override=always'
            elif changed == 'binary':
                altered['retained_memory']['binary']['bytes'] = 3 * 1024**2
            elif changed == 'runtime_qualified':
                altered['retained_memory']['runtime_qualified'] = True
            else:
                del altered['initial_macho']
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                api.validate_contract(altered)

    def test_retained_memory_result_requires_actual_permission_counts_and_image_controls(self):
        value = contract(True, server_startup=True, initial_macho=True, retained_memory=True)
        input_sha = 'b' * 64
        proof = retained_memory_result(value, input_sha)
        cmdline = proof['cmdline']
        api.validate_retained_memory_result(proof, value, input_sha)
        for changed in ('permission', 'partial', 'readonly', 'exec', 'exit', 'root', 'binary',
                        'status', 'cmdline', 'override-alias', 'qualification', 'boolean-count'):
            altered = copy.deepcopy(proof)
            seen = altered['observation']
            if changed == 'permission': seen['permission_controls'] = False
            elif changed == 'partial': seen['transfers']['partial']['count'] = 16
            elif changed == 'readonly': seen['transfers']['readonly'] = {'count': 8, 'errno': 0}
            elif changed == 'exec': seen['same_address_after_exec'] = False
            elif changed == 'exit': seen['post_exit_no_delivery'] = False
            elif changed == 'root': seen['uids'] = [0] * 3
            elif changed == 'binary': altered['binary_after_sha256'] = '0' * 64
            elif changed == 'status': altered['returncode'] = 2
            elif changed == 'qualification': altered['special_vma_qualified'] = True
            elif changed == 'boolean-count': seen['transfers']['zero']['count'] = False
            else:
                altered['cmdline'] = (cmdline.replace('=never', '=always') if changed == 'cmdline' else
                                      cmdline.strip() + ' proc-mem.force-override=always\n')
                altered['cmdline_sha256'] = api.sha256(altered['cmdline'].encode('ascii'))
            altered['stdout'] = api.encoded(seen).decode('ascii')
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                api.validate_retained_memory_result(altered, value, input_sha)

    def test_initial_macho_has_a_distinct_fifth_format_and_source_membership(self):
        value = contract(True, server_startup=True, initial_macho=True)
        api.validate_contract(value)
        name = 'tools/upstream-sudo/initial-macho/contract.py'
        self.assertIn(name, value['source_files'])
        self.assertNotIn(name, contract(True, server_startup=True)['source_files'])
        for changed in ('format', 'format-type', 'mode', 'server', 'binding', 'sources', 'root_commit', 'server_commit', 'extra'):
            altered = copy.deepcopy(value)
            if changed == 'format':
                altered['format'] = 4
            elif changed == 'format-type':
                altered['format'] = 5.0
            elif changed == 'mode':
                del altered['mode']
            elif changed == 'server':
                del altered['server_startup']
            elif changed == 'binding':
                del altered['initial_macho']
            elif changed == 'sources':
                del altered['source_files'][name]
                altered['source_digest'] = api.sha256(api.encoded(altered['source_files']))
            elif changed == 'extra':
                altered['initial_macho_directory'] = '/tmp/unbound'
            else:
                altered['initial_macho'][changed] = '0' * 40
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                api.validate_contract(altered)
        for authority, server in ((False, False), (False, True), (True, False)):
            with self.subTest(authority=authority, server=server), self.assertRaises(ValueError):
                api.source_names(authority, server_startup=server, initial_macho=True)

    def test_initial_macho_workflow_does_not_reuse_a_historical_profile(self):
        self.assertEqual(api.workflow_profile(), (api.REF, api.WORKFLOW))
        self.assertEqual(api.workflow_profile(authority=True), (api.AUTHORITY_REF, api.AUTHORITY_WORKFLOW))
        self.assertEqual(api.workflow_profile(authority=True, server_startup=True),
                         (api.AUTHORITY_REF, api.AUTHORITY_WORKFLOW))
        self.assertEqual(api.workflow_profile(authority=True, server_startup=True, initial_macho=True),
                         ('refs/heads/test/sudo-directory-enumeration-linux73', 'Initial directory enumeration on Linux 7.3'))
        for options in ({'server_startup': True}, {'initial_macho': True},
                        {'authority': True, 'initial_macho': True}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                api.workflow_profile(**options)

    def test_initial_macho_profile_matches_the_committed_workflow(self):
        # Catch stale milestone identity before the expensive source build.
        workflow = (HERE.parents[2] / '.github/workflows/initial-macho-vm.yaml').read_text()
        name = re.search(r'^name: (.+)$', workflow, re.MULTILINE)
        branch = re.search(r'^    branches: \[([^\]\n]+)\]$', workflow, re.MULTILINE)
        self.assertIsNotNone(name)
        self.assertIsNotNone(branch)
        profile = api.workflow_profile(authority=True, server_startup=True, initial_macho=True)
        branches = ['refs/heads/' + item.strip() for item in branch.group(1).split(',')]
        self.assertEqual(profile, (branches[0], name.group(1)))
        self.assertEqual(branches, [api.INITIAL_MACHO_REF, api.PAM_STAT_REF])
        self.assertIn("github.ref == '" + profile[0] + "'", workflow)
        self.assertIn("github.ref == '" + api.PAM_STAT_REF + "'", workflow)
        self.assertIn('    environment: ci-approval\n', workflow)
        self.assertTrue(api.workflow_allowed(api.PAM_STAT_REF, api.INITIAL_MACHO_WORKFLOW,
                                            authority=True, server_startup=True, initial_macho=True))
        self.assertFalse(api.workflow_allowed(api.PAM_STAT_REF, api.INITIAL_MACHO_WORKFLOW, authority=True))

    def test_managed_exec_command_limits_and_reaping(self):
        with tempfile.TemporaryDirectory() as tmp:
            commands = api.shared.Commands(Path(tmp))
            with self.assertRaisesRegex(ValueError, 'time limit'):
                commands.run('timeout', ['/bin/sleep', '10'], 0.05)
            self.assertTrue(commands.receipts[-1]['killed'])
            with patch.object(api.shared, 'MAX_LOG', 3), self.assertRaisesRegex(ValueError, 'output limit'):
                commands.run('oversize', ['/bin/echo', 'abcd'], 3)
            self.assertTrue(all(row['process_reaped'] for row in commands.receipts))

    def test_managed_exec_kernel_downloads(self):
        pins = [{'name': name, 'filename': name, 'url': 'https://example.invalid/' + name,
                 'max_bytes': 32, 'sha256': api.sha256(name.encode())}
                for name in ('kernel-image.deb', 'kernel-modules.deb')]
        checksums = [item['sha256'] + '  ' + item['filename'] for item in pins]
        fetch = api.shared.download_artifacts
        with patch.object(api.shared, 'download') as transfer:
            for items, lines in ((pins, checksums[:1]), (pins * 2, checksums)):
                with self.assertRaises(ValueError):
                    fetch(None, None, items, lines)
            transfer.assert_not_called()

        for corrupt in (False, True):
            with self.subTest(corrupt=corrupt), tempfile.TemporaryDirectory() as tmp:
                barrier = threading.Barrier(2, timeout=5)
                def transfer(commands, url, path, limit):
                    barrier.wait()
                    bad = corrupt and path.name == pins[0]['name']
                    path.write_bytes(b'wrong' if bad else path.name.encode())
                with patch.object(api.shared, 'download', transfer):
                    if corrupt:
                        with self.assertRaisesRegex(ValueError, 'authenticated checksum'):
                            fetch(None, Path(tmp), pins, checksums)
                    else:
                        rows = fetch(None, Path(tmp), pins, checksums)
                        self.assertEqual([row['sha256'] for row in rows], [item['sha256'] for item in pins])
                self.assertTrue(all((Path(tmp) / item['name']).is_file() for item in pins))

    def test_managed_exec_archive_cache_verifies_or_fetches_fresh_bytes(self):
        name = 'rootfs.tar.xz'
        raw = b'upstream archive fixture'
        item = {'name': name, 'filename': name, 'url': 'https://example.invalid/' + name,
                'max_bytes': 64, 'sha256': api.sha256(raw)}
        checksums = [item['sha256'] + '  ' + name]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache, output = root / 'cache', root / 'downloads'
            cache.mkdir(); output.mkdir()
            path = cache / name
            for kind in ('valid', 'corrupt', 'oversized', 'symlink', 'absent'):
                with self.subTest(kind=kind):
                    target = output / name
                    if path.exists() or path.is_symlink():
                        path.unlink()
                    if kind == 'symlink':
                        other = root / 'other'; other.write_bytes(raw); path.symlink_to(other)
                    elif kind != 'absent':
                        path.write_bytes(raw if kind == 'valid' else
                                         b'x' * (65 if kind == 'oversized' else 2))
                    def transfer(commands, url, destination, limit):
                        destination.write_bytes(raw)
                    with patch.object(api.shared, 'download', side_effect=transfer) as download:
                        with self.assertRaisesRegex(ValueError, 'signed checksum'):
                            api.shared.download_artifacts(None, output, [item], [], cache=cache)
                        download.assert_not_called()
                        rows = api.shared.download_artifacts(None, output, [item], checksums, cache=cache)
                        self.assertEqual(download.call_count, 0 if kind == 'valid' else 1)
                    self.assertEqual(target.read_bytes(), raw)
                    self.assertEqual(rows[0]['sha256'], item['sha256'])
                    target.unlink()

    def test_managed_exec_download_families_parallel(self):
        from types import SimpleNamespace
        families = ('kernel', 'rootfs')
        names = ('kernel-image.deb', 'rootfs.tar.xz')
        fingerprint = 'A' * 40
        pins = {'format': 1}
        for family, name in zip(families, names):
            pins[family] = {'signer_fingerprint': fingerprint,
                'manifest_url': 'https://example.invalid/' + family + '.checksums',
                'signature_url': 'https://example.invalid/' + family + '.checksums.gpg',
                'artifacts': [{'name': name, 'filename': name,
                    'url': 'https://example.invalid/' + name, 'max_bytes': 32,
                    'sha256': api.sha256(name.encode())}]}

        for corrupt in (False, True):
            with self.subTest(corrupt=corrupt), tempfile.TemporaryDirectory() as tmp:
                barrier = threading.Barrier(2, timeout=5)
                def transfer(commands, url, path, limit):
                    if path.name.endswith('.asc'):
                        barrier.wait()
                    if path.name.endswith('.checksums'):
                        family = path.name.split('.')[0]
                        item = pins[family]['artifacts'][0]
                        path.write_text(item['sha256'] + '  ' + item['filename'] + '\n')
                    else:
                        bad = corrupt and path.name == names[0]
                        path.write_bytes(b'wrong' if bad else path.name.encode())

                def command(label, argv, seconds):
                    if label.startswith('identify '):
                        return None, ('pub:::::::::\nfpr:::::::::' + fingerprint + ':\n').encode(), b''
                    if label.startswith('verify '):
                        return None, ('[GNUPG:] VALIDSIG ' + fingerprint + '\n').encode(), b''
                    return None, b'', b''

                with patch.object(api.shared, 'download', transfer):
                    if corrupt:
                        with self.assertRaisesRegex(ValueError, 'authenticated checksum'):
                            api.shared.download_families(Path(tmp), SimpleNamespace(run=command), pins, families)
                    else:
                        result = api.shared.download_families(Path(tmp), SimpleNamespace(run=command), pins, families)
                        self.assertEqual(tuple(result), families)
                self.assertTrue(all((Path(tmp) / 'downloads' / name).is_file() for name in names))

    def test_managed_exec_packed_ext4_retains_fresh_image_contract(self):
        prepare = (HERE / 'vm-prepare.py').read_text()
        self.assertIn("arguments[1:1] = ['-O', 'verity']", prepare)
        self.assertIn("arguments[1:1] = ['-E', 'packed_meta_blocks=1']", prepare)
        self.assertIn("require('flex_bg' in features[0].split()", prepare)
        self.assertIn("getattr(self.args, 'packed_ext4_metadata', False)", prepare)
        shared = (HERE.parent / 'erofs-backing/vm-prepare.py').read_text()
        self.assertIn('IMAGE_BYTES = 4 * 1024**3', shared)
        self.assertIn('os.ftruncate(descriptor, IMAGE_BYTES)', shared)

    def test_managed_exec_vm_conversion_only_changes_scheduling(self):
        with patch.object(api.shared, 'extract_guest') as shared_extract:
            def invoke(work, transport):
                transport.run('convert', ['/usr/bin/qemu-img', 'convert', '-f', 'qcow2',
                                          '-O', 'raw', 'run.qcow2', 'completed.raw'], 120)
                transport.run('replay', ['/usr/sbin/e2fsck', '-p', '-E', 'journal_only', 'completed.raw'], 60)
                return {'result': 'model'}
            shared_extract.side_effect = invoke
            commands = Mock()
            self.assertEqual(api.extract_guest(Path('/tmp/model'), commands, convert_jobs=2), {'result': 'model'})
            self.assertEqual(commands.run.call_args_list[0].args[1],
                ['/usr/bin/qemu-img', 'convert', '-m', '2', '-f', 'qcow2', '-O', 'raw', 'run.qcow2', 'completed.raw'])
            self.assertEqual(commands.run.call_args_list[1].args[1],
                ['/usr/sbin/e2fsck', '-p', '-E', 'journal_only', 'completed.raw'])
            with self.assertRaises(ValueError):
                api.extract_guest(Path('/tmp/model'), commands, convert_jobs=100)

    def test_managed_exec_package_archives_require_fresh_exact_catalog(self):
        prepare = api.load('composefs_prepare_packages_test', HERE / 'vm-prepare.py')
        data = b'verified archive candidate'
        name = 'sample_1%3a2.3-1_amd64.deb'
        rows = {name: {'bytes': len(data), 'sha256': api.sha256(data)}}
        for bad in ('../sample_1_amd64.deb', 'sample_1%2f2_amd64.deb', 'sample_1_all.deb/'):
            with self.assertRaises(ValueError):
                api.validate_package_archive_manifest({bad: rows[name]})
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            seed = work / 'apt-seed'; seed.mkdir()
            raw = api.encoded(rows)
            (seed / 'manifest.json').write_bytes(raw)
            (seed / name).write_bytes(data)
            archive_dir = work / 'archives'; archive_dir.mkdir()
            stage = prepare.Preparation.__new__(prepare.Preparation)
            stage.work = work
            stage.report = {'commands': []}
            stage.inside = lambda path: archive_dir / Path(path).name
            catalog = ('Package: sample\nVersion: 1:2.3-1\nArchitecture: amd64\n'
                       f'Size: {len(data)}\nSHA256: {api.sha256(data)}\n').encode()
            def refresh(label, argv, seconds):
                self.assertEqual(label, 'apt-seed-catalog')
                self.assertEqual(argv, ['/usr/bin/apt-cache', 'show', 'sample'])
                (work / 'catalog.log').write_bytes(catalog)
                stage.report['commands'].append({'log': 'catalog.log'})
            with patch.object(prepare.shared.Preparation, 'chroot', side_effect=refresh):
                self.assertEqual(stage.import_package_archives(api.sha256(raw)), 1)
                self.assertEqual((archive_dir / name).read_bytes(), data)
                (archive_dir / name).unlink()
                catalog = catalog.replace(api.sha256(data).encode(), b'0' * 64)
                self.assertEqual(stage.import_package_archives(api.sha256(raw)), 0)
                self.assertFalse((archive_dir / name).exists())
                with self.assertRaisesRegex(ValueError, 'manifest differs'):
                    stage.import_package_archives('0' * 64)

    def test_managed_exec_package_archive_stage_rejects_tamper(self):
        data = b'archive bytes'
        name = 'sample_1.2-3_all.deb'
        rows = {name: {'bytes': len(data), 'sha256': api.sha256(data)}}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            origin, fresh, failed = (root / name for name in ('origin', 'fresh', 'failed'))
            for path in (origin, fresh, failed): path.mkdir()
            (origin / 'apt-export').mkdir()
            (origin / 'apt-export' / name).write_bytes(data)
            (origin / 'prepare-report.json').write_bytes(api.encoded({'package_archive_export': rows}))
            self.assertEqual(api.stage_paired_package_archives(fresh, origin), api.sha256(api.encoded(rows)))
            self.assertEqual((fresh / 'apt-seed' / name).read_bytes(), data)
            (origin / 'apt-export' / name).write_bytes(b'tampered')
            with self.assertRaisesRegex(ValueError, 'previous package archive differs'):
                api.stage_paired_package_archives(failed, origin)

    def test_managed_exec_apt_update(self):
        prepare = api.load('composefs_prepare_test', HERE / 'vm-prepare.py')
        stage = prepare.Preparation.__new__(prepare.Preparation)
        stage.args = SimpleNamespace(initrd_seed_sha256=None)
        apt = ['/usr/bin/apt-get', '-o', 'Acquire::AllowInsecureRepositories=false',
               '-o', 'Acquire::Retries=1']
        with patch.object(prepare.shared.Preparation, 'chroot') as chroot:
            stage.chroot('apt-update', apt + ['update'], 120)
            name, command, seconds = chroot.call_args.args
            self.assertEqual((name, command[:len(apt)], command[-1], seconds),
                             ('apt-update', apt, 'update', 240))
            options = command[len(apt):-1]
            self.assertEqual(options[::2], ['-o'] * 4)
            self.assertCountEqual(options[1::2], [
                'Acquire::Languages=none', 'Acquire::IndexTargets::deb::DEP-11::DefaultEnabled=false',
                'Acquire::IndexTargets::deb::CNF::DefaultEnabled=false', 'APT::Update::Error-Mode=any'])
            chroot.side_effect = ValueError('command failed: apt-update')
            with self.assertRaisesRegex(ValueError, 'command failed: apt-update'):
                stage.chroot('apt-update', apt + ['update'], 120)
            chroot.side_effect = None
            stage.chroot('apt-install', apt + ['install', 'gcc'], 240)
            chroot.assert_called_with('apt-install', apt + ['install', 'gcc', 'fsverity', 'strace'], 420)
            stage.chroot('dracut', ['/usr/bin/dracut'], 180)
            chroot.assert_called_with('dracut', ['/usr/bin/dracut'], 180)

    def test_fast_initrd_benchmark_uses_same_root_and_boots_candidate(self):
        prepare = api.load('composefs_prepare_initrd_test', HERE / 'vm-prepare.py')
        stage = prepare.Preparation.__new__(prepare.Preparation)
        stage.args = SimpleNamespace(initrd_fast_benchmark=True)
        stage.report = {}
        with patch.object(stage, 'inside', return_value=Path('/boot/config')), \
             patch.object(prepare, 'regular', return_value=b'CONFIG_RD_ZSTD=y\n'), \
             patch.object(prepare.shared.Preparation, 'chroot') as chroot:
            args = ['/usr/bin/dracut', '--force', '/boot/initrd']
            stage.chroot('dracut', args, 180)
            calls = [call.args for call in chroot.call_args_list]
            self.assertEqual([call[0] for call in calls],
                ['dracut-baseline-first', 'dracut-fast-first', 'dracut-baseline-second', 'dracut'])
            self.assertEqual(calls[0][1], calls[2][1])
            self.assertEqual(calls[1][1], calls[3][1])
            self.assertEqual(calls[3][1], args[:-1] + ['--compress', 'zstd -1 -q -T2', args[-1]])
            self.assertTrue(stage.report['initrd_fast_benchmark'])
        with patch.object(stage, 'inside', return_value=Path('/boot/config')), \
             patch.object(prepare, 'regular', return_value=b'CONFIG_RD_ZSTD=n\n'):
            with self.assertRaisesRegex(ValueError, 'kernel lacks zstd'):
                stage.chroot('dracut', args, 180)

    def test_managed_exec_download_join(self):
        for failure in (None, 'download', 'build', 'authority'):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                commands = api.shared.Commands(work)
                barrier = threading.Barrier(3, timeout=5)
                authority_done = threading.Event()
                probe_started = threading.Event()
                def probe():
                    self.assertTrue(authority_done.is_set())
                    probe_started.set()
                    return 'built'
                def download(directory, recorder, pins):
                    barrier.wait()
                    if not failure:
                        self.assertTrue(probe_started.wait(5))
                    recorder.run('download model', ['/bin/echo', 'verified'], 3)
                    if failure == 'download':
                        raise ValueError('download refused')
                    return pins
                def build_and_join():
                    run = commands.run
                    def step(label, *args, **kwargs):
                        if label != 'download model':
                            barrier.wait()
                        if not failure and label.startswith('build actual native Server'):
                            self.assertTrue(probe_started.wait(5))
                        result = run(label, *args, **kwargs)
                        if label.startswith('compile production-linked'):
                            authority_done.set()
                        return result
                    with patch.object(api.shared, 'download_inputs', download), patch.object(commands, 'run', step):
                        with ThreadPoolExecutor(max_workers=3) as pool:
                            inputs, future = api.build_server_and_download(pool, work, commands, {'model': True},
                                ['/bin/false' if failure == 'build' else '/bin/true'],
                                ['/bin/false' if failure == 'authority' else '/bin/true'], probe)
                            self.assertEqual(future.result(), 'built')
                            return inputs
                if failure:
                    with self.assertRaisesRegex(ValueError, 'download refused' if failure == 'download' else 'returned 1'):
                        build_and_join()
                else:
                    self.assertEqual(build_and_join(), {'model': True})
                if failure == 'authority':
                    self.assertFalse(probe_started.is_set())
                self.assertEqual(len({r['stdout'] for r in commands.receipts}), 3)
                self.assertTrue(all(r['process_reaped'] for r in commands.receipts))

    def test_vm_host_overlap_starts_probe_before_authority_and_joins(self):
        for failure in (None, 'authority', 'probe', 'server', 'download'):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                commands = api.shared.Commands(work)
                probe_started = threading.Event()
                authority_done = threading.Event()
                workers_done = set()
                def probe():
                    probe_started.set()
                    self.assertTrue(authority_done.wait(5))
                    workers_done.add('probe')
                    if failure == 'probe':
                        raise ValueError('probe refused')
                    return 'built'
                def download(*args, **kwargs):
                    workers_done.add('download')
                    if failure == 'download':
                        raise ValueError('download refused')
                    return {'model': True}
                def step(label, *args, **kwargs):
                    if label.startswith('compile production-linked'):
                        self.assertTrue(probe_started.wait(5))
                        authority_done.set()
                        workers_done.add('authority')
                        if failure == 'authority':
                            raise ValueError('authority refused')
                    else:
                        workers_done.add('server')
                        if failure == 'server':
                            raise ValueError('server refused')
                def build():
                    with patch.object(api.shared, 'download_inputs', download), patch.object(commands, 'run', step):
                        with ThreadPoolExecutor(max_workers=3) as pool:
                            inputs, future = api.build_server_and_download(pool, work, commands, {},
                                ['server'], ['authority'], probe, overlap_builds=True)
                            return inputs, future.result()
                if failure:
                    with self.assertRaisesRegex(ValueError, failure + ' refused'):
                        build()
                else:
                    self.assertEqual(build(), ({'model': True}, 'built'))
                self.assertEqual(workers_done, {'probe', 'authority', 'server', 'download'})

    def test_native_batch_retains_every_serial_contract(self):
        workflow = (HERE.parents[2] / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        focused = workflow.split('      - name: Run focused Server', 1)[1].split('      - name:', 1)[0]
        batch = focused.split('batch_started=$SECONDS', 1)[1].split('# The five run-host invocations', 1)[0]
        self.assertIn('"$NATIVE_CONTRACT_BATCH" == true', batch)
        self.assertIn('available_kib >= 8*1024*1024', batch)
        self.assertIn('$(nproc) >= 4', batch)
        parallel = re.findall(r'queue_check (server-[^ ]+) (?:"\$\{authority_env\[@\]\}" )?sh (.+)', batch)
        serial = re.findall(r'run_check (server-[^ ]+) (?:"\$\{authority_env\[@\]\}" )?sh (.+)', batch)
        self.assertEqual(len(parallel), 8)
        self.assertEqual(len(serial), 8)
        self.assertEqual(sorted(parallel), sorted(serial))
        self.assertEqual(len(set(parallel)), 8)
        self.assertIn('join_checks', batch)
        self.assertIn('Native contract batch elapsed:', batch)
        self.assertIn('if (( status != 0 )); then failed=1; fi', focused)

    def test_authority_compiler_reuse_isolated_from_benchmarks(self):
        workflow = (HERE.parents[2] / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        focused = workflow.split('      - name: Run focused Server', 1)[1].split('      - name:', 1)[0]
        setup = focused.split('authority_env=()', 1)[1].split('batch_started=$SECONDS', 1)[0]
        self.assertIn(' "$NATIVE_COMPILER_CACHE" == true', setup)
        self.assertIn('"$OPTIMIZATION_LANE" == ""', setup)
        self.assertIn('authority-cache.XXXXXXXX', setup)
        self.assertIn('compiler_check = content', setup)
        self.assertIn('direct_mode = false', setup)
        self.assertIn('hard_link = false', setup)
        self.assertIn('sloppiness =', setup)
        for worker in ('run_check', 'queue_check'):
            self.assertIn(worker + ' server-filesystem-authority "${authority_env[@]}" sh', focused)
        self.assertEqual(focused.count('"${authority_env[@]}" sh'), 2)
        self.assertIn('rm -rf -- "$authority_cache"', focused)

    def test_managed_exec_host_inputs_preserve_kernel_binding(self):
        config = (b'CONFIG_FS_VERITY=y\nCONFIG_OVERLAY_FS=m\nCONFIG_EROFS_FS=m\n'
                  b'CONFIG_EROFS_FS_BACKED_BY_FILE=y\n')
        for failure in (None, 'pin', 'features', 'extract', 'compile'):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as directory:
                work = Path(directory)
                labels = []
                def step(label, *args, **kwargs):
                    labels.append(label)
                    if failure == 'extract' and label.endswith('kernel-modules.deb'):
                        raise ValueError('extract refused')
                    if label.endswith('kernel-image.deb'):
                        boot = work / 'kernel-extract/boot'
                        boot.mkdir()
                        (boot / ('config-' + api.RELEASE)).write_bytes(config if failure != 'features' else b'')
                        (boot / ('vmlinuz-' + api.RELEASE)).write_bytes(b'kernel')
                    if label.startswith('compile'):
                        if failure == 'compile':
                            raise ValueError('compile refused')
                        (work / 'native-payload').write_bytes(b'payload')
                recorder = SimpleNamespace(run=step)
                pins = {'kernel': {'release': 'wrong' if failure == 'pin' else api.RELEASE}}
                tools = {'gcc': {'path': '/usr/bin/gcc'}}
                if failure:
                    with self.assertRaises(ValueError):
                        api.prepare_host_inputs(work, recorder, pins, tools)
                    if failure != 'compile':
                        self.assertFalse((work / 'native-payload').exists())
                else:
                    kernel, features, payload = api.prepare_host_inputs(work, recorder, pins, tools)
                    self.assertEqual(kernel, {'release': api.RELEASE, 'image_sha256': api.sha256(b'kernel'),
                        'config_sha256': api.sha256(config)})
                    self.assertEqual(features['CONFIG_EROFS_FS_BACKED_BY_FILE'], 'y')
                    self.assertEqual(payload.read_bytes(), b'payload')
                    self.assertEqual(labels, ['inspect selected kernel-image.deb',
                        'inspect selected kernel-modules.deb', 'compile inert native payload on host'])

    def test_managed_exec_packs_only_after_probe_and_native_checks(self):
        for failure in (None, 'probe', 'server', 'commit'):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                consumer = work / 'authority-consumer'
                barrier = threading.Barrier(2, timeout=5)
                def probe(*args):
                    barrier.wait()
                    if failure == 'probe':
                        raise ValueError('probe failed')
                    return {}, 'digest'
                def verify(*args, **kwargs):
                    barrier.wait()
                    if failure == 'server':
                        raise ValueError('server failed')
                    return {'server_commit': 'server'}
                initial = Mock()
                initial.make_binding.return_value = {'root_commit': 'other' if failure == 'commit' else 'root',
                                                     'server_commit': 'server'}
                initial.runtime_loader.return_value = work / 'loader'
                with ThreadPoolExecutor(max_workers=1) as pool, patch.object(api, 'verify_server_build', verify), \
                        patch.object(api, 'initial_macho_api', return_value=initial), \
                        patch.object(api, 'pack_runtime', return_value=({}, 'ldd')) as pack:
                    args = (work, work, None, consumer, {}, work / 'core', 'root', pool.submit(probe))
                    if failure:
                        with self.assertRaisesRegex(ValueError, 'different source commits' if failure == 'commit'
                                                    else failure + ' failed'):
                            api.build_runtime(*args)
                        pack.assert_not_called()
                        self.assertFalse((work / 'build-report.json').exists())
                    else:
                        build, _, digest, _, _ = api.build_runtime(*args)
                        self.assertEqual((build['runtime_ldd_sha256'], digest), ('ldd', 'digest'))
                        initial.stage_payload.assert_called_once()
                        server = work / api.SERVER_PAYLOAD
                        self.assertEqual(pack.call_args.args[-1], (consumer, *(server / name for name in
                            api.SERVER_BINARIES), server / 'initial-macho-test', work / 'loader'))

    def test_managed_exec_admission_requires_its_exact_initial_macho_pair(self):
        original = ('refs/heads/test/sudo-directory-enumeration-linux73',
                    'Initial directory enumeration on Linux 7.3')
        managed = ('refs/heads/work/sudo-managed-exec', 'Managed exec validation on Linux 7.3')
        xar = ('refs/heads/work/sudo-xar-integration', managed[1])
        disk_image = (api.DISK_IMAGE_REF, managed[1])
        selected = (api.SELECTED_FORK_REF, api.MANAGED_EXEC_WORKFLOW)
        merged = (api.SELECTED_MERGE_REF, api.MANAGED_EXEC_WORKFLOW)
        childexec = (api.SELECTED_CHILD_EXEC_REF, api.MANAGED_EXEC_WORKFLOW)
        handoff = (api.SELECTED_HANDOFF_REF, api.SELECTED_HANDOFF_WORKFLOW)
        combined = (api.COMBINED_HANDOFF_REF, api.COMBINED_HANDOFF_WORKFLOW)
        initial = {'authority': True, 'server_startup': True, 'initial_macho': True}
        for pair in (original, managed, xar, disk_image, selected, merged, childexec, handoff, combined):
            with self.subTest(pair=pair):
                self.assertTrue(api.workflow_allowed(*pair, **initial))
        for pair in ((original[0], managed[1]), (managed[0], original[1]),
                     (selected[0], original[1]),
                     (merged[0], original[1]),
                     (childexec[0], original[1]),
                     (handoff[0], managed[1]), (managed[0], handoff[1]),
                     (handoff[0] + '-copy', handoff[1]),
                     (combined[0], handoff[1]), (handoff[0], combined[1]),
                     (combined[0] + '-copy', combined[1]), (managed[0], combined[1]),
                     (api.AUTHORITY_REF, managed[1]), (managed[0], api.AUTHORITY_WORKFLOW),
                     (xar[0], original[1]), (xar[0] + '-copy', managed[1]),
                     (disk_image[0], original[1]), (disk_image[0] + '-copy', managed[1]),
                     ('refs/tags/work/sudo-xar-integration', managed[1]),
                     ('refs/heads/work/sudo-managed-exec-other', managed[1]),
                     ('refs/tags/work/sudo-managed-exec', managed[1]),
                     (managed[0], managed[1] + ' other'), (None, managed[1]),
                     (managed[0], None)):
            with self.subTest(pair=pair):
                self.assertFalse(api.workflow_allowed(*pair, **initial))
        for options in ({}, {'authority': True}, {'authority': True, 'server_startup': True}):
            with self.subTest(options=options):
                expected = api.workflow_profile(**options)
                self.assertTrue(api.workflow_allowed(*expected, **options))
                self.assertFalse(api.workflow_allowed(*managed, **options))
                self.assertFalse(api.workflow_allowed(*xar, **options))
                self.assertFalse(api.workflow_allowed(*disk_image, **options))
                self.assertFalse(api.workflow_allowed(*selected, **options))
                self.assertFalse(api.workflow_allowed(*merged, **options))
                self.assertFalse(api.workflow_allowed(*childexec, **options))
                self.assertFalse(api.workflow_allowed(*handoff, **options))
                self.assertFalse(api.workflow_allowed(*combined, **options))
                self.assertFalse(api.workflow_allowed(*original, **options))
        for options in ({'server_startup': True}, {'initial_macho': True},
                        {'authority': True, 'initial_macho': True}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                api.workflow_allowed(*managed, **options)

    def test_managed_exec_workflow_is_bound_only_to_initial_macho_sources(self):
        name = '.github/workflows/managed-exec-validation.yaml'
        self.assertEqual(api.MANAGED_EXEC_WORKFLOW_SOURCE, name)
        initial = {'authority': True, 'server_startup': True, 'initial_macho': True}
        for retained in (False, True):
            with self.subTest(retained=retained):
                value = contract(**initial, retained_memory=retained)
                self.assertIn(name, value['source_files'])
                api.validate_contract(value)
                del value['source_files'][name]
                value['source_digest'] = api.sha256(api.encoded(value['source_files']))
                with self.assertRaisesRegex(ValueError, 'source map differs'):
                    api.validate_contract(value)
        for options in ({}, {'authority': True}, {'authority': True, 'server_startup': True}):
            with self.subTest(options=options):
                self.assertNotIn(name, api.source_names(**options))

    def test_managed_exec_pair_matches_the_approved_workflow(self):
        workflow = (HERE.parents[2] / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        name = re.search(r'^name: (.+)$', workflow, re.MULTILINE)
        branch = re.search(r'^    branches: \[([^\]\n]+)\]$', workflow, re.MULTILINE)
        self.assertIsNotNone(name)
        self.assertIsNotNone(branch)
        refs = ['refs/heads/' + item.strip() for item in branch.group(1).split(',')]
        self.assertEqual(refs, [api.MANAGED_EXEC_REF, api.XAR_INTEGRATION_REF, api.DISK_IMAGE_REF])
        pair = (refs[0], name.group(1))
        self.assertEqual(pair, (api.MANAGED_EXEC_REF, api.MANAGED_EXEC_WORKFLOW))
        self.assertTrue(api.workflow_allowed(*pair, authority=True, server_startup=True, initial_macho=True))
        self.assertIn("github.repository == 'burdettadam/darling'", workflow)
        self.assertIn('github.event.repository.private == false', workflow)
        self.assertIn("github.ref == '" + pair[0] + "'", workflow)
        self.assertIn('    environment: ci-approval\n', workflow)
        self.assertIn('[[ "$RUNNER_ENVIRONMENT" == github-hosted ]]', workflow)
        self.assertIn("'[\"ordinary\",\"inverse\",\"refusal\"]'", workflow)
        self.assertIn('      fail-fast: false\n', workflow)
        self.assertIn('      group: managed-exec-validation-${{ github.ref }}-${{ matrix.profile }}${{', workflow)
        self.assertIn("&& '-ninja' || '' }}", workflow)
        self.assertIn("options: [auto, make, ninja]", workflow)
        self.assertIn("default: auto", workflow)
        self.assertIn('lifetime_options+=(--generator ninja)', workflow)
        self.assertIn("        if: matrix.profile == 'ordinary' || matrix.profile == 'returning' || matrix.profile == 'user' || matrix.profile == 'parser' || matrix.profile == 'version' || matrix.profile == 'selected' || matrix.profile == 'childexec'\n", workflow)

    def test_managed_exec_returning_selection_is_explicit_and_single_profile(self):
        workflow = (HERE.parents[2] / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        selected = re.search(r'^        profile: \$\{\{ (.+) \}\}$', workflow, re.MULTILINE)
        self.assertIsNotNone(selected)
        # Evaluate only the checked-in boolean selector, using the same truthy
        # JSON strings. This does not emulate Actions scheduling or run a job.
        expression = selected.group(1).replace('&&', ' and ').replace('||', ' or ')
        for ref in (api.MANAGED_EXEC_REF, api.XAR_INTEGRATION_REF):
            github = SimpleNamespace(ref=ref, event_name='push', event=SimpleNamespace(
                head_commit=SimpleNamespace(message='[ci managed-exec] [ci xar-qualification]')))
            cases = ['ordinary', 'inverse', 'refusal']
            if ref == api.XAR_INTEGRATION_REF:
                cases += ['fork', 'version', 'parser']
            self.assertEqual(eval(expression, {'__builtins__': {}, 'fromJSON': json.loads,
                'contains': lambda value, fragment: fragment in value, 'github': github}), cases)
        for ref in (api.MANAGED_EXEC_REF, api.DISK_IMAGE_REF):
            github = SimpleNamespace(ref=ref, event_name='push', event=SimpleNamespace(
                head_commit=SimpleNamespace(message='Qualify disk-image selected transport [ci disk-selected]')))
            self.assertEqual(eval(expression, {'__builtins__': {}, 'fromJSON': json.loads,
                'contains': lambda value, fragment: fragment in value, 'github': github}),
                ['disk-a', 'disk-b'])
        for event, choice, message, expected in (
                ('push', '', '[ci managed-exec]', ['ordinary', 'inverse', 'refusal']),
                ('push', '', '[ci returning-exec]', ['returning']),
                ('push', '', '[ci user-exec]', ['user']),
                ('push', '', '[ci visudo-parser]', ['parser']),
                ('push', '', '[ci sudo-version]', ['version']),
                ('push', '', '[ci visudo-parser] [ci sudo-version]', ['parser']),
                ('push', '', '[ci visudo-parser] [ci returning-exec]', ['returning']),
                ('push', '', '[ci visudo-parser] [ci user-exec]', ['user']),
                ('push', '', '[ci user-exec] [ci returning-exec]', ['returning']),
                ('push', '', '[ci managed-exec] [ci user-exec]', ['user']),
                ('push', '', '[ci managed-exec] [ci returning-exec]', ['returning']),
                ('push', 'returning', 'unmarked', ['ordinary', 'inverse', 'refusal']),
                ('workflow_dispatch', 'all', '[ci returning-exec]', ['ordinary', 'inverse', 'refusal']),
                ('workflow_dispatch', 'returning', '', ['returning']),
                ('workflow_dispatch', 'returning-and-user', '', ['returning']),
                ('push', '', '[ci returning-and-user]', ['returning']),
                ('workflow_dispatch', 'user', '', ['user']),
                ('workflow_dispatch', 'parser', '', ['parser']),
                ('workflow_dispatch', 'birth', '[ci ordinary-fork]', ['birth']),
                ('push', '', '[ci ordinary-birth]', ['birth']),
                ('push', '', '[ci ordinary-fork] [ci ordinary-birth]', ['fork']),
                ('workflow_dispatch', 'fork', '', ['fork']),
                ('push', '', '[ci ordinary-fork]', ['fork']),
                ('push', '', '[ci ordinary-fork] [ci sudo-version]', ['version']),
                ('workflow_dispatch', 'version', '', ['version']),
                ('workflow_dispatch', 'selected', '', ['selected']),
                ('workflow_dispatch', 'childexec', '', ['childexec']),
                ('workflow_dispatch', 'version', '[ci returning-exec]', ['version'])):
            with self.subTest(event=event, choice=choice, message=message):
                context = {'__builtins__': {}, 'fromJSON': json.loads,
                    'contains': lambda value, fragment: fragment in value,
                    'inputs': SimpleNamespace(profile=choice, group_related=False),
                    'github': SimpleNamespace(event_name=event, event=SimpleNamespace(
                        head_commit=SimpleNamespace(message=message)))}
                self.assertEqual(eval(expression, context), expected)
                context['inputs'].group_related = True
                grouped = ['ordinary'] if event == 'workflow_dispatch' and choice == 'all' else expected
                self.assertEqual(eval(expression, context), grouped)
        self.assertIn('        default: all\n        type: choice\n        options: [all, returning, user, returning-and-user, parser, version, fork, birth, selected, childexec, refusal]\n', workflow)
        self.assertIn("contains(github.event.head_commit.message, '[ci returning-exec]')", workflow)
        self.assertIn("timeout-minutes: ${{ (matrix.profile == 'disk-a' || matrix.profile == 'disk-b') && 180 || ((github.event_name == 'push' && (contains(github.event.head_commit.message, '[ci ordinary-group]') || contains(github.event.head_commit.message, '[ci selected-group]'))) || (github.event_name == 'workflow_dispatch' && inputs.group_related) || ((github.event_name == 'workflow_dispatch' && inputs.profile == 'returning-and-user') || (github.event_name == 'push' && (contains(github.event.head_commit.message, '[ci returning-and-user]') || (contains(github.event.head_commit.message, '[ci grouped-profiles]') && contains(github.event.head_commit.message, '[ci returning-exec]')))))) && 180 || (matrix.profile == 'version' && ((github.event_name == 'workflow_dispatch' && inputs.pair_parser) || (github.event_name == 'push' && contains(github.event.head_commit.message, '[ci paired-programs]')))) && 100 || (matrix.profile == 'selected' || matrix.profile == 'childexec') && 90 || (matrix.profile == 'parser' || matrix.profile == 'version') && 65 || (matrix.profile == 'returning' || matrix.profile == 'user') && 45 || (matrix.profile == 'fork' || matrix.profile == 'birth') && 75 || 240 }}", workflow)
        self.assertIn("contains(github.event.head_commit.message, '[ci user-exec]')", workflow)
        self.assertIn("contains(github.event.head_commit.message, '[ci visudo-parser]')", workflow)
        self.assertIn("contains(github.event.head_commit.message, '[ci sudo-version]')", workflow)
        application = workflow.split('            parser|version)', 1)[1].split(';;', 1)[0]
        self.assertEqual(re.findall(r'core_seconds=([0-9]+)', application), ['2400'])
        self.assertLess(application.index('core_seconds=2400'), application.index('if [[ "$MANAGED_EXEC_PROFILE"'))
        self.assertIn('lifetime_options=(--ordinary-user-exec --sudo-version-source "$source_dir")', workflow)
        self.assertIn('lifetime_options=(--ordinary-user-exec --visudo-source "$source_dir")', workflow)
        self.assertIn('commit=' + api.initial_macho_api().SUDO_COMMIT, workflow)
        self.assertIn('user) lifetime_options=(--ordinary-user-exec) ; core_seconds=1440 ;;', workflow)
        self.assertIn('returning) lifetime_options=(--ordinary-returning-exec) ; core_seconds=1440 ;;', workflow)
        narrow = workflow.split('if [[ "$MANAGED_EXEC_PROFILE" == returning ]]; then\n', 1)[1]
        narrow = narrow.split('\n          fi\n', 1)[0]
        self.assertIn('profile_check returning-exec-contract ', narrow)
        self.assertIn('profile_check native-exec-return ', narrow)
        self.assertEqual(narrow.count('NativeExecControls.test_exec_return_'), 5)
        self.assertIn('exit "$failed"', narrow)
        self.assertIn('if [[ "$RELATED_PROFILES" == true ]]; then', narrow)
        self.assertIn('profile_check user-exec-contract ', narrow)
        self.assertIn('profile_check user-exec-workflow ', narrow)
        self.assertIn("contains(github.event.head_commit.message, '[ci grouped-profiles]')", workflow)
        self.assertNotIn('run-host.sh', narrow)
        self.assertIn('join_checks', narrow)
        self.assertIn('PARALLEL_HOST_CHECKS', workflow)
        # Each sibling retains its own workdir and explicit result, with a
        # resource-gated opt-in and serial fallback.
        related = workflow.split('      - name: Qualify related callers', 1)[1].split('      - name:', 1)[0]
        self.assertIn('available_kib >= 8*1024*1024', related)
        self.assertIn('free_kib >= 28*1024*1024', related)
        self.assertIn('RUNNER_TEMP="$parent/related-profiles/$profile"', related)
        self.assertIn('wait "${pids[$i]}"', related)
        self.assertIn('if ! run_related "$profile"', related)

    def test_native_filesystem_parallel_experiment_keeps_both_checks_and_serial_fallback(self):
        workflow = (HERE.parents[2] / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        focused = workflow.split('      - name: Run focused Server', 1)[1].split('      - name:', 1)[0]
        pair = focused.split('native_pair_check=run_check', 1)[1].split('run_check xnu-exec-prepare', 1)[0]
        self.assertIn('available_kib >= 8*1024*1024', pair)
        self.assertIn('$(nproc) >= 4', pair)
        self.assertIn('"$PARALLEL_HOST_CHECKS" == true', pair)
        self.assertIn('native_pair_check=queue_check', pair)
        self.assertEqual(pair.count('"$native_pair_check" server-process-filesystem '), 1)
        self.assertEqual(pair.count('"$native_pair_check" server-open-description '), 1)
        self.assertIn('join_checks', pair)
        self.assertIn("if (( status != 0 )); then failed=1; fi", focused)
        self.assertIn('TMPDIR="$scratch"', focused)
        self.assertIn('exit "$failed"', focused)

    def test_core_jobs_benchmark_is_scoped_and_resource_gated(self):
        workflow = (HERE.parents[2] / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        row = next(line for line in workflow.splitlines() if line.startswith('        core_jobs:'))
        expression = row.split('${{ ', 1)[1].rsplit(' }}', 1)[0].replace('&&', ' and ').replace('||', ' or ').replace('!contains', 'not contains')
        for event, message, expected in (
                ('push', '[ci selected-group] [ci core-jobs-benchmark]', [4, 6]),
                ('push', '[ci selected-group]', [0]),
                ('push', '[ci user-exec] [ci core-jobs-benchmark]', [0]),
                ('push', '[ci selected-group] [ci ordinary-group] [ci core-jobs-benchmark]', [0]),
                ('workflow_dispatch', '[ci selected-group] [ci core-jobs-benchmark]', [0])):
            context = {'__builtins__': {}, 'fromJSON': json.loads,
                       'contains': lambda value, fragment: fragment in value,
                       'github': SimpleNamespace(event_name=event, event=SimpleNamespace(
                           head_commit=SimpleNamespace(message=message)))}
            self.assertEqual(eval(expression, context), expected)
        core = workflow.split('      - name: Build production core', 1)[1].split('      - name:', 1)[0]
        self.assertIn('CORE_BUILD_JOBS: ${{ matrix.core_jobs || 4 }}', workflow)
        self.assertIn("format('-core-jobs-{0}', matrix.core_jobs)", workflow)
        self.assertIn('available_kib < 12*1024*1024', core)
        self.assertIn('core_jobs=4', core)
        self.assertIn('requested=%s effective=%s', core)
        self.assertIn('--jobs "$core_jobs"', core)

    def test_full_generator_benchmark_is_version_pair_only(self):
        workflow = (HERE.parents[2] / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        row = next(line for line in workflow.splitlines() if line.startswith('        core_generator:'))
        generator = next(line for line in workflow.splitlines() if line.startswith('      CORE_GENERATOR:'))
        def expression(line):
            return line.split('${{ ', 1)[1].rsplit(' }}', 1)[0].replace('&&', ' and ').replace('||', ' or ').replace('!contains', 'not contains')
        base = '[ci full-generator-benchmark] [ci sudo-version] [ci paired-programs]'
        for event, message, expected in (
                ('push', base, ['make', 'ninja']),
                ('push', '[ci sudo-version] [ci paired-programs]', ['']),
                ('push', '[ci full-generator-benchmark] [ci sudo-version]', ['']),
                ('push', base + ' [ci selected-group]', ['']),
                ('push', base + ' [ci user-exec]', ['']),
                ('push', base + ' [ci xar-qualification]', ['']),
                ('push', base + ' [ci qualification-ninja]', ['']),
                ('workflow_dispatch', base, [''])):
            with self.subTest(event=event, message=message):
                context = {'__builtins__': {}, 'fromJSON': json.loads,
                           'contains': lambda value, fragment: fragment in value,
                           'inputs': SimpleNamespace(generator='make'),
                           'github': SimpleNamespace(event_name=event, event=SimpleNamespace(
                               head_commit=SimpleNamespace(message=message)))}
                self.assertEqual(eval(expression(row), context), expected)
                for value in expected:
                    selected = ('selected' if '[ci selected-group]' in message else
                                'user' if '[ci user-exec]' in message else 'version')
                    context['matrix'] = SimpleNamespace(core_generator=value, optimization='', profile=selected)
                    context['inputs'] = SimpleNamespace(generator='make', profile='version', pair_parser=False)
                    result = eval(expression(generator), context)
                    paired = (event == 'push' and selected == 'version' and '[ci sudo-version]' in message
                              and '[ci paired-programs]' in message)
                    self.assertEqual(result, value or ('ninja' if event == 'push' and
                        (paired or selected == 'selected' or '[ci qualification-ninja]' in message) else 'make'))
        self.assertIn("format('-generator-benchmark-{0}', matrix.core_generator)", workflow)
        self.assertIn('Core build generator: %s', workflow)
        self.assertIn('Primary VM elapsed:', workflow)
        self.assertIn('Paired parser VM elapsed:', workflow)
        self.assertIn('export RUNNER_TEMP="$RUNNER_TEMP/paired-parser"', workflow)

    def test_managed_exec_optimization_round_is_scoped_and_independent(self):
        workflow = (HERE.parents[2] / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        def expression(prefix):
            row = next(line for line in workflow.splitlines() if line.startswith(prefix))
            return row.split('${{ ', 1)[1].rsplit(' }}', 1)[0].replace('&&', ' and ').replace('||', ' or ').replace('!contains', 'not contains')
        base = '[ci optimization-round] [ci selected-group]'
        six = '[ci six-optimization-benchmark] [ci selected-group]'
        critical = '[ci critical-path-benchmark] [ci selected-group]'
        critical_lanes = ['critical-baseline', 'icu-pch', 'libcxx-cache', 'server-objects',
                          'expanded-native-cache', 'rust-budget', 'inventory6', 'image-verify', 'timing-profile']
        six_lanes = ['six-baseline', 'icu-pipe', 'cmake-cache', 'server-cache',
                     'vm-overlap', 'source-workers', 'rust-overlap']
        lanes = ['make', 'ninja', 'link1', 'inventory', 'host-tail', 'pristine', 'source-priority', 'crate-prefetch']
        for event, message, expected in (
                ('push', base, lanes), ('push', '[ci selected-group]', ['']),
                ('push', '[ci optimization-round] [ci sudo-version]', ['']),
                ('push', base + ' [ci ordinary-group]', ['']),
                ('push', base + ' [ci core-jobs-benchmark]', ['']),
                ('push', base + ' [ci qualification-ninja]', ['']),
                ('push', '[ci returning-and-user] [ci returning-generator-benchmark]', ['make', 'ninja']),
                ('push', '[ci returning-generator-benchmark]', ['']),
                ('push', '[ci vm-prep-benchmark] [ci selected-group]', ['vm-baseline', 'vm-io2', 'vm-apt']),
                ('push', '[ci vm-prep-benchmark]', ['']),
                ('push', '[ci native-image-benchmark] [ci selected-group]', ['vm-baseline', 'vm-io2', 'vm-packed', 'vm-native-cache']),
                ('push', '[ci native-image-benchmark]', ['']),
                ('push', '[ci native-image-benchmark] [ci selected-group] [ci ordinary-group]', ['']),
                ('push', '[ci vm-prep-benchmark] [ci selected-group] [ci ordinary-group]', ['']),
                ('push', '[ci returning-and-user] [ci returning-generator-benchmark] [ci selected-group]', ['']),
                ('push', six, six_lanes),
                ('push', critical, critical_lanes),
                ('push', critical + ' [ci timing-profile-only]', ['timing-profile']),
                ('push', critical + ' [ci authority-cache-only]', ['authority-cache']),
                ('push', critical + ' [ci initrd-fast-only]', ['initrd-fast']),
                ('push', critical + ' [ci core-targets-only]', ['server-all-cache']),
                ('push', critical + ' [ci authority-direct-only]', ['authority-direct']),
                ('push', critical + ' [ci cache-compression-only]', ['cache-compression']),
                ('push', '[ci critical-path-benchmark]', ['']),
                ('push', critical + ' [ci ordinary-group]', ['']),
                ('workflow_dispatch', critical, ['']),
                ('push', six + ' [ci cache-targets-only]', ['cmake-cache', 'server-cache']),
                ('push', '[ci six-optimization-benchmark]', ['']),
                ('push', six + ' [ci ordinary-group]', ['']),
                ('push', six + ' [ci core-jobs-benchmark]', ['']),
                ('push', six + ' [ci native-image-benchmark]', ['vm-baseline', 'vm-io2', 'vm-packed', 'vm-native-cache']),
                ('workflow_dispatch', six, ['']),
                ('workflow_dispatch', base, [''])):
            context = {'__builtins__': {}, 'fromJSON': json.loads, 'contains': lambda v, f: f in v,
                'github': SimpleNamespace(event_name=event, event=SimpleNamespace(head_commit=SimpleNamespace(message=message))),
                'inputs': SimpleNamespace(generator='auto', profile='selected', pair_parser=False, group_related=False)}
            self.assertEqual(eval(expression('        optimization:'), context), expected)
            for lane in expected:
                selected = 'selected' if '[ci selected-group]' in message else 'returning'
                context['matrix'] = SimpleNamespace(optimization=lane, core_generator='', profile=selected)
                default_ninja = event == 'push' and (selected == 'selected' or '[ci qualification-ninja]' in message)
                self.assertEqual(eval(expression('      CORE_GENERATOR:'), context),
                                 lane if lane in ('make', 'ninja') else ('ninja' if lane or default_ninja else 'make'))
        self.assertIn("format('-opt-{0}', matrix.optimization)", workflow)
        self.assertIn('runs-on: ubuntu-26.04', workflow)
        focused = workflow.split('# The five run-host invocations', 1)[1].split('# Both suites compile', 1)[0]
        self.assertIn('available_kib >= 8*1024*1024', focused)
        self.assertIn('join_checks', focused)
        parallel = re.findall(r'queue_check (server-[^ ]+) (.+)', focused)
        serial = re.findall(r'run_check (server-[^ ]+) (.+)', focused)
        self.assertEqual(len(parallel), 5)
        self.assertEqual(sorted(parallel), sorted(serial))

    def test_critical_path_diagnostic_and_parallel_image_hashes(self):
        import runpy
        diagnostic = runpy.run_path(str(HERE.parent / 'ci-critical-path.py'))
        graph = ('digraph ninja {\n"0x1" [label="a"]\n"0x2" [label="b"]\n'
                 '"0x3" [label="all"]\n"0x1" -> "0x2"\n"0x2" -> "0x3"\n}')
        self.assertEqual(diagnostic['critical_path'](graph, {'a': 2, 'b': 3}),
                         (5, [('a', 2), ('b', 3)]))
        # Real Ninja GraphViz emits a sibling output without a node label.
        graph = ('digraph ninja {\n"0x1" [label="input"]\n"0x2" [label="rule", shape=ellipse]\n'
                 '"0x3" [label="out"]\n"0x4" [label="all"]\n'
                 '"0x1" -> "0x2" [arrowhead=none]\n"0x2" -> "0x3"\n'
                 '"0x2" -> "0x5"\n"0x3" -> "0x4" [label=" phony"]\n}')
        self.assertEqual(diagnostic['critical_path'](graph, {'input': 2, 'out': 7, 'rule': 99}),
                         (9, [('input', 2), ('out', 7)]))
        with self.assertRaises(ValueError):
            diagnostic['critical_path'](graph.replace('"0x1" ->', '"0x6" ->'), {'out': 7})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'guest-input.json').write_bytes(b'input')
            artifacts = {}
            for name in ('base.raw', 'kernel', 'initrd', 'kernel.config'):
                path = root / name
                path.write_bytes(name.encode())
                path.chmod(0o444)
                artifacts[name] = {'bytes': len(name), 'sha256': api.sha256(name.encode())}
            contract = dict(root_commit='a', source_digest='b', vm_source_digest='c',
                kernel={'image_sha256': artifacts['kernel']['sha256'],
                        'config_sha256': artifacts['kernel.config']['sha256']})
            report = {**contract, 'status': 'passed', 'native_executed': False,
                      'rootfs_removed': True, 'mounts_removed': True, 'artifacts': artifacts,
                      'input_sha256': api.sha256(b'input')}
            for parallel in (False, True):
                api.shared.verify_preparation(root, report, contract, parallel_artifacts=parallel)
            (root / 'base.raw').chmod(0o644)
            for parallel in (False, True):
                with self.assertRaises(ValueError):
                    api.shared.verify_preparation(root, report, contract, parallel_artifacts=parallel)

    def test_validated_full_generator_and_host_batch_defaults(self):
        workflow = (HERE.parents[2] / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        def evaluate(key, event, profile, *, pair=False, group=False, generator='auto', message='', lane=''):
            row = next(line for line in workflow.splitlines() if line.lstrip().startswith(key + ':'))
            expression = row.split('${{ ', 1)[1].rsplit(' }}', 1)[0].replace('&&', ' and ').replace('||', ' or ')
            context = {'__builtins__': {}, 'contains': lambda value, fragment: fragment in value,
                'fromJSON': json.loads,
                'matrix': SimpleNamespace(profile=profile, core_generator='', optimization=lane),
                'inputs': SimpleNamespace(profile=profile, pair_parser=pair, group_related=group, generator=generator, wide_source_batches=False),
                'github': SimpleNamespace(event_name=event, event=SimpleNamespace(
                    head_commit=SimpleNamespace(message=message)))}
            return eval(expression, context)
        self.assertEqual(evaluate('CORE_GENERATOR', 'workflow_dispatch', 'version', pair=True), 'ninja')
        self.assertEqual(evaluate('CORE_GENERATOR', 'workflow_dispatch', 'version', pair=True, generator='make'), 'make')
        self.assertEqual(evaluate('CORE_GENERATOR', 'workflow_dispatch', 'user', generator='ninja'), 'ninja')
        self.assertEqual(evaluate('CORE_GENERATOR', 'workflow_dispatch', 'version'), 'make')
        self.assertEqual(evaluate('CORE_GENERATOR', 'push', 'version', message='[ci sudo-version] [ci paired-programs]'), 'ninja')
        self.assertEqual(evaluate('CORE_GENERATOR', 'push', 'selected', message='[ci selected-group]'), 'ninja')
        self.assertEqual(evaluate('CORE_GENERATOR', 'workflow_dispatch', 'selected', group=True), 'ninja')
        self.assertEqual(evaluate('CORE_GENERATOR', 'workflow_dispatch', 'selected', group=True, generator='make'), 'make')
        self.assertEqual(evaluate('CORE_GENERATOR', 'workflow_dispatch', 'selected'), 'make')
        self.assertEqual(evaluate('CORE_GENERATOR', 'push', 'returning', message='[ci returning-and-user]'), 'make')
        self.assertEqual(evaluate('NATIVE_TAIL_BATCH', 'workflow_dispatch', 'selected', group=True), 'true')
        self.assertEqual(evaluate('NATIVE_TAIL_BATCH', 'push', 'selected', message='[ci selected-group]'), 'true')
        self.assertEqual(evaluate('NATIVE_TAIL_BATCH', 'workflow_dispatch', 'selected'), 'false')
        self.assertEqual(evaluate('NATIVE_CONTRACT_BATCH', 'workflow_dispatch', 'selected', group=True), 'true')
        self.assertEqual(evaluate('NATIVE_CONTRACT_BATCH', 'push', 'selected', message='[ci selected-group]'), 'true')
        self.assertEqual(evaluate('NATIVE_CONTRACT_BATCH', 'push', 'ordinary', message='[ci ordinary-group]'), 'false')
        self.assertEqual(evaluate('NATIVE_CONTRACT_BATCH', 'workflow_dispatch', 'selected'), 'false')
        self.assertEqual(evaluate('OVERLAP_VM_BUILD', 'push', 'selected', message='[ci selected-group]'), 'false')
        self.assertEqual(evaluate('CI_SOURCE_WORKERS', 'push', 'selected', message='[ci selected-group]'), '6')
        self.assertEqual(evaluate('CI_SOURCE_WORKERS', 'workflow_dispatch', 'selected', group=True), '6')
        self.assertEqual(evaluate('CI_SOURCE_WORKERS', 'workflow_dispatch', 'selected'), '4')
        self.assertEqual(evaluate('CI_SOURCE_WORKERS', 'push', 'ordinary', message='[ci ordinary-group]'), '4')
        self.assertEqual(evaluate('CI_CORE_OPTIMIZATION', 'push', 'selected', message='[ci selected-group]'), 'cmake-cache')
        self.assertEqual(evaluate('CI_CORE_OPTIMIZATION', 'workflow_dispatch', 'selected', group=True), 'cmake-cache')
        self.assertEqual(evaluate('CI_CORE_OPTIMIZATION', 'workflow_dispatch', 'selected', group=True, generator='make'), '')
        self.assertEqual(evaluate('CI_CORE_OPTIMIZATION', 'workflow_dispatch', 'selected'), '')
        self.assertEqual(evaluate('CI_CORE_OPTIMIZATION', 'push', 'ordinary', message='[ci ordinary-group]'), '')
        for lane in ('six-baseline', 'icu-pipe', 'cmake-cache', 'server-cache',
                     'vm-overlap', 'source-workers', 'rust-overlap'):
            with self.subTest(lane=lane):
                def selected(key):
                    return evaluate(key, 'push', 'selected',
                        message='[ci six-optimization-benchmark] [ci selected-group]', lane=lane)
                self.assertEqual(selected('CORE_GENERATOR'), 'ninja')
                self.assertEqual(selected('NATIVE_COMPILER_CACHE'), 'true')
                self.assertEqual(selected('NATIVE_TAIL_BATCH'), 'true')
                self.assertEqual(selected('NATIVE_CONTRACT_BATCH'), 'true')
                self.assertTrue(selected('WIDE_SOURCE_BATCHES'))
                self.assertEqual(selected('OVERLAP_VM_BUILD'), 'true' if lane == 'vm-overlap' else 'false')
                self.assertEqual(selected('CI_SOURCE_WORKERS'), '6' if lane == 'source-workers' else '4')
                self.assertEqual(selected('CI_CORE_OPTIMIZATION'), lane if lane in ('icu-pipe', 'cmake-cache', 'server-cache') else '')
                self.assertEqual(selected('RUST_OVERLAP'), 'true' if lane == 'rust-overlap' else 'false')
        for lane in ('critical-baseline', 'icu-pch', 'libcxx-cache', 'server-objects',
                     'expanded-native-cache', 'rust-budget', 'inventory6', 'image-verify', 'timing-profile', 'authority-cache', 'initrd-fast', 'server-all-cache', 'authority-direct', 'cache-compression'):
            with self.subTest(critical_lane=lane):
                def selected(key):
                    return evaluate(key, 'push', 'selected',
                        message='[ci critical-path-benchmark] [ci selected-group]', lane=lane)
                self.assertEqual(selected('CI_CRITICAL_BENCHMARK'), 'true')
                self.assertEqual(selected('CORE_GENERATOR'), 'ninja')
                self.assertEqual(selected('CI_SOURCE_WORKERS'), '6')
                self.assertEqual(selected('NATIVE_COMPILER_CACHE'), 'true')
                self.assertEqual(selected('NATIVE_TAIL_BATCH'), 'true')
                self.assertEqual(selected('NATIVE_CONTRACT_BATCH'), 'true')
                self.assertTrue(selected('WIDE_SOURCE_BATCHES'))
                self.assertEqual(selected('CI_CORE_OPTIMIZATION'), lane if lane in
                    ('icu-pch', 'libcxx-cache', 'server-objects', 'expanded-native-cache', 'server-all-cache') else 'cmake-cache')
        report = workflow.split('      - name: Report fresh Ninja target timings', 1)[1].split('      - name:', 1)[0]
        self.assertIn("steps.core.outcome == 'success' && env.CORE_GENERATOR == 'ninja'", report)
        self.assertIn('--ninja-timings', report)
        self.assertIn('|| echo', report)

    def test_core_target_benchmarks_preserve_independent_defaults(self):
        root = HERE.parents[2]
        cmake = (root / 'CMakeLists.txt').read_text()
        server = cmake.split('STREQUAL "server-all-cache"', 1)[1].split('elseif (', 1)[0]
        self.assertIn('PROPERTY BUILDSYSTEM_TARGETS', server)
        self.assertIn('TYPE', server)
        self.assertIn('STREQUAL "EXECUTABLE"', server)
        self.assertIn('^dserver_.+_test$', server)
        self.assertNotIn('EXCLUDE_FROM_ALL', server)
        self.assertNotIn('target_compile_options', server)
        self.assertNotIn('UNITY_BUILD ON', cmake)
        self.assertNotIn('icu-unity2', (root / 'tools/upstream-sudo/initial-macho/build.py').read_text())

    def test_authority_direct_benchmark_isolated(self):
        workflow = (HERE.parents[2] / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        experiment = workflow.split('if [[ "$OPTIMIZATION_LANE" == authority-direct ]]; then', 1)[1]
        experiment = experiment.split('# Enable the measured reuse', 1)[0]
        self.assertIn('preprocessed-first direct-first direct-second preprocessed-last', experiment)
        self.assertIn('mode=false', experiment)
        self.assertIn('mode=true', experiment)
        self.assertIn('direct_mode = $mode', experiment)
        self.assertIn('compiler_check = content', experiment)
        self.assertIn('sloppiness =', experiment)
        self.assertIn('rm -rf -- "$authority_cache"', experiment)
        default = workflow.split('# Enable the measured reuse', 1)[1].split('batch_started=$SECONDS', 1)[0]
        self.assertIn('direct_mode = false', default)

    def test_native_cache_compression_benchmark_isolated(self):
        workflow = (HERE.parents[2] / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        experiment = workflow.split('if [[ "$OPTIMIZATION_LANE" == cache-compression ]]; then', 1)[1]
        experiment = experiment.split('run_check xnu-exec-prepare', 1)[0]
        self.assertIn('compressed-first uncompressed-first uncompressed-second compressed-last', experiment)
        self.assertIn('compression=true', experiment)
        self.assertIn('compression=false', experiment)
        self.assertIn('direct_mode = false', experiment)
        self.assertIn('compiler_check = content', experiment)
        self.assertIn('sloppiness =', experiment)
        self.assertIn('"${trial_env[@]}" sh "$server_source/tests/run-process-filesystem.sh"', experiment)
        self.assertIn('"${trial_env[@]}" sh "$server_source/tests/run-open-file-description.sh"', experiment)
        self.assertEqual(experiment.count('"$native_pair_check"'), 2)
        self.assertIn('join_checks', experiment)
        self.assertIn('EPOCHREALTIME', experiment)
        self.assertIn('rm -rf -- "$trial_root"', experiment)

    def test_validated_native_compiler_default_keeps_benchmark_controls_isolated(self):
        workflow = (HERE.parents[2] / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        def evaluate(key, event, profile, lane='', group=False, message='', choice=None):
            row = next(line for line in workflow.splitlines() if line.startswith('      ' + key + ':'))
            expr = row.split('${{ ', 1)[1].rsplit(' }}', 1)[0].replace('&&', ' and ').replace('||', ' or ')
            return eval(expr, {'__builtins__': {}, 'fromJSON': json.loads, 'contains': lambda v, f: f in v,
                'matrix': SimpleNamespace(profile=profile, optimization=lane),
                'inputs': SimpleNamespace(profile=choice or profile, group_related=group),
                'github': SimpleNamespace(event_name=event, event=SimpleNamespace(
                    head_commit=SimpleNamespace(message=message)))})
        for event, profile, group, message, choice, expected in (
                ('push', 'selected', False, '[ci selected-group]', None, 'true'),
                ('workflow_dispatch', 'selected', True, '', None, 'true'),
                ('workflow_dispatch', 'selected', False, '', None, 'false'),
                ('workflow_dispatch', 'selected', True, '', 'all', 'false'),
                ('push', 'selected', False, '', None, 'false'),
                ('push', 'childexec', False, '[ci selected-group]', None, 'false'),
                ('push', 'ordinary', False, '[ci ordinary-group]', None, 'false'),
                ('push', 'returning', False, '[ci returning-and-user]', None, 'false'),
                ('push', 'version', False, '[ci sudo-version] [ci paired-programs]', None, 'false')):
            with self.subTest(profile=profile, event=event, group=group):
                self.assertEqual(evaluate('NATIVE_COMPILER_CACHE', event, profile,
                    group=group, message=message, choice=choice), expected)
                self.assertEqual(evaluate('VM_PACKED_METADATA', event, profile,
                    group=group, message=message, choice=choice), 'false')
                self.assertEqual(evaluate('VM_CONVERT_JOBS', event, profile,
                    group=group, message=message, choice=choice), '0')
        for lane in ('vm-baseline', 'vm-io2', 'vm-apt', 'vm-packed', 'vm-native-cache',
                     'make', 'ninja', 'host-tail', 'inventory'):
            with self.subTest(lane=lane):
                args = ('push', 'selected', lane, False, '[ci selected-group] [ci native-image-benchmark]')
                self.assertEqual(evaluate('NATIVE_COMPILER_CACHE', *args),
                                 'true' if lane == 'vm-native-cache' else 'false')
                self.assertEqual(evaluate('VM_PACKED_METADATA', *args),
                                 'true' if lane == 'vm-packed' else 'false')
                self.assertEqual(evaluate('VM_CONVERT_JOBS', *args), '2' if lane == 'vm-io2' else '0')

    def test_native_worker_budget_only_applies_to_fresh_server_build(self):
        self.assertEqual(api.native_server_worker_options(None, None), [])
        self.assertEqual(api.native_server_worker_options(3, None), ['--jobs', '3'])
        self.assertEqual(api.native_server_worker_options(4, None), ['--jobs', '4'])
        for jobs, origin in ((2, None), (8, None), (3, Path('/old-build'))):
            with self.assertRaises(ValueError):
                api.native_server_worker_options(jobs, origin)
        workflow = (HERE.parents[2] / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        row = next(line for line in workflow.splitlines() if 'native_jobs: ' in line)
        self.assertIn("'[3,4]' || '[0]'", row)
        self.assertIn("'[ci user-exec]'", row)
        baseline = workflow.split('      - name: Run initial Mach-O', 1)[1].split('      - name:', 1)[0]
        self.assertIn('--native-server-jobs "$NATIVE_SERVER_JOBS"', baseline)
        self.assertIn("format('-native-jobs-{0}', matrix.native_jobs)", workflow)

    def test_related_kvm_boot_lock_only_wraps_qemu_and_preserves_timeout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'related-profiles'
            work = root / 'refusal' / 'composefs-vm-1-1'
            work.mkdir(parents=True)
            lock = root / 'boot.lock'
            lock.touch(mode=0o600)
            argv = ['/usr/bin/timeout', '100', '/usr/bin/qemu-system-x86_64']
            self.assertEqual(api.coordinated_boot_command(work, argv, 110, None), (argv, 110))
            command, deadline = api.coordinated_boot_command(work, argv, 110, lock)
            self.assertEqual(command[-len(argv):], argv)
            self.assertIn('--no-fork', command)
            self.assertEqual(deadline, 1010)
            lock.chmod(0o644)
            with self.assertRaises(ValueError):
                api.coordinated_boot_command(work, argv, 110, lock)

    def test_host_apt_failover_preserves_package_and_qualification_contract(self):
        workflow = (HERE.parents[2] / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        prepare = workflow.split('      - name: Prepare dependencies and recursive sources in parallel', 1)[1].split('      - name:', 1)[0]
        self.assertIn('bash tools/upstream-sudo/test-ci-host-apt.sh', prepare)
        self.assertIn('source "$GITHUB_WORKSPACE/tools/upstream-sudo/ci-host-apt.sh"', prepare)
        self.assertIn('ci_host_apt_fetch update', prepare)
        self.assertIn('ci_host_apt_install -y --no-install-recommends install git-lfs', prepare)
        self.assertIn('ci_host_apt_install -y --no-install-recommends install "${host_packages[@]}"', prepare)
        self.assertIn('ci_host_apt_install -y --no-install-recommends --no-remove build-dep ./', prepare)
        self.assertIn('dpkg-checkbuilddeps debian/control', prepare)
        packages = re.search(r'host_packages=\(([^)]+)\)', prepare).group(1).split()
        self.assertCountEqual(packages, ('dpkg-dev erofs-utils gcc g++ linux-libc-dev pkg-config libssl-dev '
            'libjitterentropy3-dev qemu-system-x86 qemu-utils gnupg gpgv curl e2fsprogs acl clang cmake '
            'make bison flex libxml2-dev patchelf').split())
        self.assertIn('host_packages+=(busybox-static cpio zstd)', prepare)
        self.assertIn('host_packages+=(ninja-build)', prepare)
        self.assertIn('host_packages+=(ccache)', prepare)
        self.assertNotIn('sudo -n apt-get install', prepare)
        self.assertIn('rustup toolchain install 1.100.1 --profile minimal', prepare)
        self.assertIn('bash tools/upstream-sudo/ci-kvm-ready.sh', prepare)
        self.assertIn('if wait "$pid"; then', prepare)
        self.assertIn('git diff --cached --exit-code', prepare)

    def test_hosted_kvm_refresh_runs_inside_lock_before_boot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'related-profiles'
            work = root / 'refusal' / 'composefs-vm-1-1'
            work.mkdir(parents=True)
            lock = root / 'boot.lock'
            lock.touch(mode=0o600)
            helper = root / 'ready.sh'
            marker = root / 'ready'
            helper.write_text('test "$RUNNER_ENVIRONMENT" = github-hosted || exit 1\n'
                              f'if /usr/bin/flock -n {lock} true; then exit 9; fi\n'
                              f'touch {marker}\n')
            argv = ['/usr/bin/test', '-f', str(marker)]
            command, deadline = api.coordinated_boot_command(work, argv, 110, lock, ready_script=helper)
            self.assertEqual(deadline, 1030)
            self.assertEqual(command[0], '/usr/bin/flock')
            self.assertEqual(command[-len(argv):], argv)
            result = subprocess.run(command, capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(marker.exists())
            helper.write_text('exit 9\n')
            marker.unlink()
            self.assertEqual(subprocess.run(command, timeout=5).returncode, 9)
            self.assertFalse(marker.exists())

    def test_missing_serial_retains_qemu_exit_and_bounded_diagnostic(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            report = {}
            boot = {'exit_code': 1, 'process_reaped': True}
            with self.assertRaisesRegex(ValueError, 'did not produce a serial log'):
                api.record_boot_result(work, report, boot, b'x' * 4096)
            self.assertEqual(report['qemu_exit_code'], 1)
            self.assertTrue(report['qemu_startup_stderr_truncated'])
            self.assertEqual(len(report['qemu_startup_stderr']), api.MAX_FAILURE_STDERR_TEXT)
            (work / 'serial.log').write_bytes(b'guest')
            report = {}
            api.record_boot_result(work, report, boot, b'')
            self.assertEqual(report['serial_sha256'], api.sha256(b'guest'))

    def test_pristine_base_preparation_separates_payload_and_disk_creation(self):
        # Composefs inherits these phases; the default order remains identical
        # and a reusable base must never contain the caller-specific payload.
        prepare = api.load('composefs_base_phase_test', HERE / 'vm-prepare.py')
        stage = prepare.shared.Preparation.__new__(prepare.shared.Preparation)
        stage.args = SimpleNamespace(pristine_packages_first=False)
        stage.report = {}
        calls = []
        stage.extract_verified_base = lambda value: (calls.append('verified-base') or ('image', 'config'))
        stage.stage_invocation = lambda *args: (calls.append('stage-invocation') or 'checkout')
        stage.prepare_base_packages = lambda consumer: calls.append('fresh-packages')
        stage.finish_image = lambda *args: calls.append(('fresh-image', args[-3:]))
        stage.build({}, b'input', {}, b'payload', None)
        self.assertEqual(calls, ['verified-base', 'stage-invocation', 'fresh-packages',
                                 ('fresh-image', ('checkout', 'image', 'config'))])
        calls.clear()
        stage.args.pristine_packages_first = True
        stage.build({}, b'input', {}, b'payload', None)
        self.assertEqual(calls, ['verified-base', 'fresh-packages', 'stage-invocation',
                                 ('fresh-image', ('checkout', 'image', 'config'))])
        self.assertTrue(stage.report['pristine_packages_first'])

    def test_same_run_crate_archive_seed_is_lock_bound_and_excludes_build_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lock = root / 'Cargo.lock'
            origin = root / 'prior'
            index = origin / 'cargo-home/registry/cache/index.crates.io-0123456789abcdef'
            index.mkdir(parents=True)
            data = b'locked package bytes'
            lock.write_text('[[package]]\nname = "example"\nversion = "1.0.0"\n'
                            'source = "registry+https://github.com/rust-lang/crates.io-index"\n'
                            'checksum = "' + api.sha256(data) + '"\n')
            (index / 'example-1.0.0.crate').write_bytes(data)
            (index / 'unlocked-2.0.0.crate').write_bytes(b'unlocked')
            (origin / 'cargo-target').mkdir()
            (origin / 'cargo-target/compiled').write_bytes(b'not an archive')
            target = root / 'new-cargo-home'
            self.assertEqual(api.seed_locked_crates(lock, origin, target), 1)
            self.assertEqual((target / 'registry/cache' / index.name / 'example-1.0.0.crate').read_bytes(), data)
            self.assertFalse((target / 'registry/cache' / index.name / 'unlocked-2.0.0.crate').exists())
            self.assertFalse((target / 'cargo-target').exists())
            (index / 'example-1.0.0.crate').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'cached crate differs from lock'):
                api.seed_locked_crates(lock, origin, root / 'different')

    def test_prefetched_crates_marker_binds_lock_and_run(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            origin = root / 'cli-crate-prefetch'
            origin.mkdir()
            lock = root / 'Cargo.lock'
            lock.write_text('locked')
            commit = 'a' * 40
            identity = {'root_commit': commit, 'github_run_id': '123',
                        'github_run_attempt': '2', 'lock_sha256': api.file_digest(lock)}
            api.write_json(origin / 'complete.json', identity)
            with patch.dict(os.environ, {'GITHUB_RUN_ID': '123', 'GITHUB_RUN_ATTEMPT': '2'}):
                api.verify_prefetched_crates(root, origin, lock, commit)
                with self.assertRaisesRegex(ValueError, 'identity differs'):
                    api.verify_prefetched_crates(root, origin, lock, 'b' * 40)
                with patch.dict(os.environ, {'GITHUB_RUN_ATTEMPT': '3'}):
                    with self.assertRaisesRegex(ValueError, 'identity differs'):
                        api.verify_prefetched_crates(root, origin, lock, commit)
                lock.write_text('changed')
                with self.assertRaisesRegex(ValueError, 'identity differs'):
                    api.verify_prefetched_crates(root, origin, lock, commit)
                with self.assertRaisesRegex(ValueError, 'origin differs'):
                    api.verify_prefetched_crates(root, root / 'elsewhere', lock, commit)

    def test_paired_native_reuse_requires_completed_same_run_and_copies_only_host_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            origin, work = root / 'version', root / 'parser'
            origin.mkdir(); work.mkdir()
            payload = origin / api.SERVER_PAYLOAD
            payload.mkdir()
            projections = origin / 'server-startup-build/build'
            projections.mkdir(parents=True)
            for name in ('build-receipt.json', 'build-inventory.json', 'runtime.json',
                        'darlingserver', 'server-startup-test', 'initial-macho-receipt.json', 'initial-macho-test'):
                (payload / name).write_bytes(name.encode())
            for name in ('native-deallocation-link.json', 'native-submission-link.json'):
                (projections / name).write_bytes(b'projection')
            (origin / 'run.qcow2').write_bytes(b'not a cached payload')
            report = dict(status='completed', root_commit='a' * 40, github_run_id='42', github_run_attempt='1',
                          server_startup_build_stable=True, initial_macho_stable=True, source_stable=True,
                          initial_macho={'sudo_version': True}, server_startup={'bound': True})
            (origin / 'report.json').write_text(json.dumps(report))
            with patch.dict(os.environ, {'GITHUB_RUN_ID': '42', 'GITHUB_RUN_ATTEMPT': '1'}), \
                    patch.object(api, 'verify_server_build', return_value={'bound': True}) as verify, \
                    patch.object(api, 'server_payload') as inspect:
                self.assertEqual(api.reuse_paired_server(root, work, origin, {}, 'a' * 40), {'bound': True})
                verify.assert_called_once_with(root, origin, {}, {'bound': True}, initial_macho=True)
                inspect.assert_called_once_with({'bound': True}, work / api.SERVER_PAYLOAD)
                self.assertFalse((work / 'run.qcow2').exists())
                self.assertEqual((work / api.SERVER_PAYLOAD / 'darlingserver').read_bytes(), b'darlingserver')
                (origin / 'report.json').write_text(json.dumps({**report,
                    'initial_macho': {'ordinary_context_lifecycle': True}}))
                related_work = root / 'inverse'
                related_work.mkdir()
                self.assertEqual(api.reuse_paired_server(root, related_work, origin, {}, 'a' * 40,
                    primary='ordinary_context_lifecycle'), {'bound': True})
                with self.assertRaises(ValueError):
                    api.reuse_paired_server(root, related_work, origin, {}, 'a' * 40,
                        primary='ordinary_returning_exec')
                for field, value in (('status', 'blocked'), ('github_run_id', '43'),
                                     ('server_startup_build_stable', False)):
                    (origin / 'report.json').write_text(json.dumps({**report, field: value}))
                    with self.assertRaises(ValueError):
                        api.reuse_paired_server(root, work, origin, {}, 'a' * 40)

    def test_cli_metadata_covers_new_openssh_and_dstools_install_targets(self):
        metadata = (HERE.parents[2] / 'cmake/darling_runtime_file_metadata.cmake').read_text()
        ssh = re.search(r'_darling_external_programs\(cli openssh usr/libexec ([^)]*)\)', metadata)
        self.assertIsNotNone(ssh)
        self.assertTrue({'ssh-sk-helper', 'sshd-auth', 'sshd-session'} <= set(ssh.group(1).split()))
        self.assertIn('_darling_external_programs(cli DSTools usr/sbin dseditgroup)', metadata)
        # Declarations remain producer-gated and use the existing executable mode.
        self.assertIn('IN_LIST selected_producers', metadata)
        self.assertIn('_darling_runtime_target("${component}" "${target}" "${path}" 0755)', metadata)

    def test_group_markers_admit_exact_compatible_profiles(self):
        workflow = (HERE.parents[2] / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        matrix = next(line for line in workflow.splitlines() if 'profile: ${{ fromJSON' in line)
        self.assertIn("'[\\\"ordinary\\\",\\\"selected\\\"]'".replace('\\\"', '"'), matrix)
        self.assertIn("'[\\\"ordinary\\\"]'".replace('\\\"', '"'), matrix)
        self.assertIn("'[\\\"selected\\\"]'".replace('\\\"', '"'), matrix)
        for line in (next(line for line in workflow.splitlines() if 'RELATED_PROFILES:' in line),
                     next(line for line in workflow.splitlines() if 'timeout-minutes: ${{' in line and '[ci ordinary-group]' in line),
                     next(line for line in workflow.splitlines() if 'group: managed-exec-validation-' in line)):
            self.assertIn('[ci ordinary-group]', line)
            self.assertIn('[ci selected-group]', line)

    def test_prior_initrd_seed_uses_only_verified_same_run_boot_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            origin, work = root / 'prior', root / 'fresh'
            origin.mkdir()
            work.mkdir()
            before = {'source': '1' * 64}
            kernel = {'image_sha256': '2' * 64}
            commit = 'a' * 40
            packages, image = b'package\t1\n', b'boot archive'
            source_digest = api.sha256(api.encoded(before))
            prior = {'status': 'completed', 'root_commit': commit, 'github_run_id': '42',
                     'github_run_attempt': '1', 'source_stable': True, 'tools_stable': True,
                     'base_and_boot_artifacts_stable': True, 'expected_kernel': kernel,
                     'source_digest': source_digest, 'input_sha256': 'b' * 64}
            log = 'prepare-08-package-inventory.log'
            prep = {'status': 'passed', 'input_sha256': prior['input_sha256'],
                    'root_commit': commit, 'source_digest': source_digest,
                    'artifacts': {'initrd': {'bytes': len(image), 'sha256': api.sha256(image)}},
                    'commands': [{'name': 'package-inventory', 'exit_code': 0, 'process_reaped': True,
                                  'log': log, 'bytes': len(packages), 'sha256': api.sha256(packages)}]}
            (origin / 'report.json').write_text(json.dumps(prior))
            (origin / 'prepare-report.json').write_text(json.dumps(prep))
            (origin / log).write_bytes(packages)
            (origin / 'initrd').write_bytes(image)
            (origin / 'base.raw').write_bytes(b'never reused')
            with patch.dict(os.environ, {'GITHUB_RUN_ID': '42', 'GITHUB_RUN_ATTEMPT': '1'}):
                digest = api.stage_paired_initrd(work, origin, commit, before, kernel)
                self.assertEqual(digest, api.sha256((work / 'initrd-seed.json').read_bytes()))
                self.assertEqual({x.name for x in work.iterdir()},
                                 {'initrd-seed.json', 'initrd-seed-packages', 'initrd-seed-image'})
                (origin / log).write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError, 'package inventory bytes differ'):
                    api.stage_paired_initrd(work, origin, commit, before, kernel)

    def test_initrd_seed_requires_exact_current_guest_packages_and_kernel(self):
        prepare = api.load('prepare_seed_contract_test', HERE / 'vm-prepare.py')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            image, packages = b'boot archive', b'pkg\t1.0\n'
            value = {'root_commit': 'a' * 40, 'source_digest': 'b' * 64,
                     'kernel': {'image_sha256': 'c' * 64}}
            seed = {**value, 'packages_sha256': api.sha256(packages),
                    'initrd': {'bytes': len(image), 'sha256': api.sha256(image)}}
            raw = api.encoded(seed)
            (root / 'initrd-seed.json').write_bytes(raw)
            (root / 'initrd-seed-packages').write_bytes(packages)
            (root / 'initrd-seed-image').write_bytes(image)
            self.assertEqual(prepare.matching_initrd_seed(root, value, api.sha256(raw), packages), image)
            self.assertIsNone(prepare.matching_initrd_seed(root, value, api.sha256(raw), b'pkg\t2.0\n'))
            with self.assertRaisesRegex(ValueError, 'source or kernel differs'):
                prepare.matching_initrd_seed(root, {**value, 'kernel': {}}, api.sha256(raw), packages)
            (root / 'initrd-seed-image').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'boot archive differs'):
                prepare.matching_initrd_seed(root, value, api.sha256(raw), packages)

    def test_shared_helpers_bind_sources_tools_receipts_and_binary_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            origin, fresh = root / 'origin', root / 'fresh'
            origin.mkdir()
            fresh.mkdir()
            before = {'source': '1' * 64}
            authority = {'server_commit': 'a' * 40, 'source_files': {}, 'source_digest': '2' * 64}
            tools = {'rust': {'cargo': 'pinned'}}
            binary = b'\x7fELF' + b'fixture'
            digest = api.sha256(binary)
            bound_authority = {**authority, 'consumer_sha256': digest}
            build = {'compilers': tools['rust'], 'mount_helper': {'elf': {'fixture': True}},
                     'runtime_ldd_sha256': {'old': 'receipt'}}
            value = {'root_commit': 'a' * 40, 'source_files': before, 'source_digest': '3' * 64,
                     'authority': bound_authority, 'build': build, 'probe_sha256': digest,
                     'mount_helper_sha256': digest}
            raw = api.encoded(value)
            (origin / 'guest-input.json').write_bytes(raw)
            (origin / 'build-report.json').write_text(json.dumps(build))
            for name in ('sources-before.json', 'sources-after.json'):
                (origin / name).write_text(json.dumps(api.source_receipt(before, authority)))
            for name in ('tools-before.json', 'tools-after.json'):
                (origin / name).write_text(json.dumps(tools))
            for name in ('composefs-probe', api.MOUNT_HELPER, 'authority-consumer'):
                (origin / name).write_bytes(binary)
            (origin / 'run.qcow2').write_bytes(b'guest state must not be reused')
            previous = dict(status='completed', root_commit='a' * 40, github_run_id='42',
                            github_run_attempt='1', input_sha256=api.sha256(raw),
                            source_digest=value['source_digest'], authority=bound_authority,
                            build=build, probe_sha256=digest, mount_helper_sha256=digest)
            previous.update({key: True for key in ('source_stable', 'tools_stable',
                'authority_source_stable', 'consumer_stable', 'mount_helper_stable',
                'initial_macho_stable', 'server_startup_build_stable')})
            (origin / 'report.json').write_text(json.dumps(previous))
            with patch.dict(os.environ, {'GITHUB_RUN_ID': '42', 'GITHUB_RUN_ATTEMPT': '1'}), \
                    patch.object(api, 'validate_contract'), \
                    patch.object(api, 'static_helper_elf', return_value={'fixture': True}), \
                    patch.object(api, 'authority_controller', return_value=SimpleNamespace(MAX_CONSUMER=4096)):
                result, probe = api.reuse_paired_helpers(fresh, origin, 'a' * 40, before, tools, authority)
                self.assertEqual(probe, digest)
                self.assertNotIn('runtime_ldd_sha256', result)
                self.assertEqual({path.name for path in fresh.iterdir()},
                                 {'composefs-probe', api.MOUNT_HELPER, 'authority-consumer'})
                with self.assertRaisesRegex(ValueError, 'toolchain differs'):
                    api.reuse_paired_helpers(fresh, origin, 'a' * 40, before, {'rust': {}}, authority)
                (origin / 'composefs-probe').write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError, 'binary differs'):
                    api.reuse_paired_helpers(fresh, origin, 'a' * 40, before, tools, authority)

    def test_validated_user_host_parallelism_and_development_retry_defaults(self):
        root = HERE.parents[2]
        managed = (root / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        cached = (root / '.github/workflows/cached-cli-development.yaml').read_text()
        for name in ('PARALLEL_HOST_CHECKS', 'PREFETCH_ARCHIVES'):
            line = next(row for row in managed.splitlines() if row.startswith('      ' + name + ':'))
            self.assertIn("matrix.profile == 'user'", line)
        retry = next(row for row in managed.splitlines() if row.startswith('      CI_SOURCE_FIRST_TIMEOUT:'))
        self.assertIn("inputs.fast_source_retry", retry)
        self.assertIn("&& '55' || '150'", retry)
        retry = next(row for row in cached.splitlines() if row.startswith('      CI_SOURCE_FIRST_TIMEOUT:'))
        self.assertIn("matrix.source_variant == 'retry-55'", retry)
        self.assertIn("matrix.scope != '' && '150'", retry)
        self.assertIn("inputs.source_first_timeout", retry)
        self.assertTrue(retry.endswith("|| '55' }}"))

    def test_validated_paired_upstream_build_is_default_only_for_explicit_pair(self):
        workflow = (HERE.parents[2] / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        option = workflow.split('      share_upstream:\n', 1)[1].split('      profile_compiles:', 1)[0]
        self.assertIn('default: true', option)
        row = next(line for line in workflow.splitlines() if line.startswith('      SHARE_UPSTREAM:'))
        self.assertIn("inputs.profile == 'version' && inputs.pair_parser && inputs.share_upstream", row)
        self.assertIn("contains(github.event.head_commit.message, '[ci sudo-version]') && contains(github.event.head_commit.message, '[ci paired-programs]')", row)
        self.assertIn('if [[ "$SHARE_UPSTREAM" == true && "$PAIR_PARSER" != true ]]; then exit 64; fi', workflow)

    def test_validated_version_parser_pair_reuses_only_proven_inputs(self):
        workflow = (HERE.parents[2] / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        scoped = "inputs.profile == 'version' && inputs.pair_parser"
        push_scoped = "contains(github.event.head_commit.message, '[ci sudo-version]') && contains(github.event.head_commit.message, '[ci paired-programs]')"
        for name in ('PREFETCH_ARCHIVES', 'SHARE_NATIVE', 'SHARE_CRATES', 'SHARE_HELPERS', 'SHARE_INITRD'):
            line = next(row for row in workflow.splitlines() if row.startswith('      ' + name + ':'))
            self.assertIn(scoped, line)
            self.assertIn(push_scoped, line)

    def test_managed_exec_pair_keeps_separate_vm_invocations_and_diagnostics(self):
        workflow = (HERE.parents[2] / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        self.assertIn("      pair_parser:\n", workflow)
        self.assertIn('lifetime_options+=(--paired-parser-root "$RUNNER_TEMP/paired-parser")', workflow)
        paired = workflow.split('      - name: Run independent visudo parser cases', 1)[1].split('      - name:', 1)[0]
        self.assertIn("!cancelled() && env.PAIR_PARSER == 'true'", paired)
        self.assertIn("steps.core.outcome == 'success' && steps.native_host.outcome == 'success'", paired)
        self.assertIn('export RUNNER_TEMP="$RUNNER_TEMP/paired-parser"', paired)
        self.assertIn('export MANAGED_EXEC_PROFILE=parser', paired)
        self.assertIn('--initial-macho-build "$RUNNER_TEMP/initial-macho-core"', paired)
        self.assertIn('--work "$RUNNER_TEMP/composefs-vm-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"', paired)
        self.assertIn('export BASELINE_OUTCOME="$PAIRED_PARSER_OUTCOME"', workflow)
        self.assertIn("with Path(os.environ['GITHUB_STEP_SUMMARY']).open('a')", workflow)
        self.assertIn("'parser': 21, 'version': 18", workflow)

    def test_managed_exec_performance_choices_preserve_source_and_cache_boundaries(self):
        root = HERE.parents[2]
        workflow = (root / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        cached = (root / '.github/workflows/cached-cli-development.yaml').read_text()
        for source in (workflow, cached):
            # All Git trees are selected before LFS pulls; no build can start
            # with the checkout intentionally left in pointer-only mode.
            select = source.index('export GIT_LFS_SKIP_SMUDGE=1')
            reset = source.index('unset GIT_LFS_SKIP_SMUDGE', select)
            self.assertLess(select, source.index('bash tools/upstream-sudo/ci-checkout-submodules.sh', select))
            self.assertLess(source.index('bash tools/upstream-sudo/ci-checkout-submodules.sh', select), reset)
            self.assertLess(reset, source.index('git lfs pull', reset))
            self.assertLess(source.index('git lfs pull', reset),
                            source.index('bash tools/upstream-sudo/pull-submodule-lfs.sh', reset))
        self.assertIn("github.event_name == 'workflow_dispatch' && inputs.profile_compiles", workflow)
        self.assertIn("contains(github.event.head_commit.message, '[ci compile-profile]')", workflow)
        # Qualification still has no compiler, build, runtime, VM disk or
        # receipt cache. Only explicit, independently re-verified upstream
        # archive bytes may be cached by the opt-in experiment.
        self.assertEqual(workflow.count('actions/cache/'), 2)
        self.assertIn("inputs.archive_cache", workflow)
        self.assertIn("env.VM_ARCHIVE_CACHE == 'true'", workflow)
        for block in workflow.split('uses: actions/cache/')[1:]:
            paths = block.split('path: |', 1)[1].split('key:', 1)[0]
            self.assertEqual([line.strip() for line in paths.splitlines() if line.strip()],
                ['${{ runner.temp }}/vm-archive-cache/' + name for name in
                    ('kernel-image.deb', 'kernel-modules.deb', 'rootfs.tar.xz')])
            self.assertIn("hashFiles('tools/upstream-sudo/erofs-backing/vm-kernel.json')", block)
        self.assertIn('default: direct', cached)
        self.assertIn('options: [direct, preprocessed]', cached)
        self.assertIn('preprocessed) cache_mode_env=CCACHE_NODIRECT=1', cached)
        self.assertIn('direct) cache_mode_env=CCACHE_DIRECT=1', cached)
        self.assertIn('(( misses >= 64 )); then', cached)
        self.assertIn('PORTABLE_REFRESHED:-false', cached)
        self.assertIn('portable-seed-created', cached)
        # Direct caches may seed only from the toolchain-matched preprocessed namespace.
        prefix = '${{ steps.toolchain.outputs.prefix }}'
        self.assertIn('key: ' + prefix + '${{ github.run_id }}-${{ github.run_attempt }}', cached)
        restore = cached.split('restore-keys: |', 1)[1].split('\n      - name:', 1)[0]
        self.assertEqual([line.strip() for line in restore.strip().splitlines()], [prefix, '${{ steps.toolchain.outputs.fallback }}'])
        self.assertIn('fallback="burdettie-cli-objects-v1-$fingerprint-"', cached)
        self.assertIn('steps.objects.outputs.cache-matched-key', cached)
        self.assertIn('"$CACHE_MATCHED_KEY" == "$PREPROCESSED_PREFIX"*', cached)
        self.assertIn('options: [build, contracts, loader, sudo-pair, dependencies, benchmark, profile]', cached)
        self.assertIn('key: ${{ steps.cache_time.outputs.save-key }}', cached)
        self.assertIn('CACHE_PRIMARY_KEY: ${{ steps.objects.outputs.cache-primary-key }}', cached)
        # Prove seeding in a scratch cache without importing another revision's manifests.
        probe = cached.split('if [[ "$CACHE_MODE" == direct ]]; then', 1)[1].split('          fi', 1)[0]
        offset = 0
        for step in ('seed_probe_dir=$(mktemp -d)', 'export CCACHE_DIR="$seed_probe_dir/cache"',
                     'CCACHE_NODIRECT=1', '-o first.o', 'ccache --zero-stats', 'CCACHE_DIRECT=1',
                     '-o seeded.o', 'ccache --print-stats', '"preprocessed_cache_hit" && $2 == 1',
                     'ccache --zero-stats', 'CCACHE_DIRECT=1', '-o direct.o', 'ccache --print-stats',
                     '"direct_cache_hit" && $2 == 1'):
            offset = probe.index(step, offset) + len(step)
        # Test the actual shell namespace selection, not a second model of it.
        start = cached.index('          case "$CACHE_MODE" in')
        stop = cached.index('          echo "prefix=$prefix" >> "$GITHUB_OUTPUT"', start)
        selector = textwrap.dedent(cached[start:stop]) + 'printf "%s" "$prefix"'
        fingerprint = 'b' * 64
        for mode, revision, expected in (
                ('preprocessed', 'a' * 40, 'burdettie-cli-objects-v1-' + fingerprint + '-'),
                ('direct', 'a' * 40, 'burdettie-cli-direct-v1-' + fingerprint + '-' + 'a' * 40 + '-'),
                ('direct', 'c' * 40, 'burdettie-cli-direct-v1-' + fingerprint + '-' + 'c' * 40 + '-')):
            with self.subTest(mode=mode, revision=revision):
                result = subprocess.run(['bash', '-eu', '-c', selector], text=True, check=True,
                    capture_output=True, env={**os.environ, 'CACHE_MODE': mode,
                        'fingerprint': fingerprint, 'GITHUB_SHA': revision})
                self.assertEqual(result.stdout.strip(), expected)
        result = subprocess.run(['bash', '-eu', '-c', selector], text=True, capture_output=True,
            env={**os.environ, 'CACHE_MODE': 'direct', 'fingerprint': fingerprint, 'GITHUB_SHA': 'invalid'})
        self.assertNotEqual(result.returncode, 0)

    def test_validated_cache_and_combined_profile_defaults(self):
        root = HERE.parents[2]
        cached = (root / '.github/workflows/cached-cli-development.yaml').read_text()
        validation = (root / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        def expression(line):
            return line.split('${{ ', 1)[1].rsplit(' }}', 1)[0].replace('&&', ' and ').replace('||', ' or ')

        def evaluate(source, key, event, profile='', mode='', message='', group=False,
                     pair=False, shared_upstream=True, scope='', variant='', first_timeout='55'):
            line = next(line for line in source.splitlines() if line.startswith('      ' + key + ': '))
            context = {'__builtins__': {}, 'contains': lambda value, fragment: fragment in value,
                'fromJSON': json.loads,
                'inputs': SimpleNamespace(profile=profile, cache_mode=mode, group_related=group,
                    pair_parser=pair, share_upstream=shared_upstream,
                    share_native=False, share_crates=False, share_helpers=False, share_initrd=False,
                    prefetch_archives=False, parallel_host_checks=False, fast_source_retry=False,
                    source_first_timeout=first_timeout, git_seed=False, lfs_cache=False),
                'matrix': SimpleNamespace(scope=scope, source_variant=variant),
                'github': SimpleNamespace(event_name=event, event=SimpleNamespace(
                    head_commit=SimpleNamespace(message=message)))}
            if source == validation:
                selector = next(row for row in source.splitlines() if 'profile: ${{ fromJSON(' in row)
                selected = eval(expression(selector), context)
                results = []
                for chosen in selected:
                    context['matrix'].profile = chosen
                    results.append(eval(expression(line), context))
                self.assertEqual(len(set(results)), 1, f'{key}: matrix profiles disagree for test input')
                return results[0]
            return eval(expression(line), context)
        for event, mode, message, expected in (
                ('push', '', '[ci cached-cli]', 'direct'),
                ('push', '', '[ci cached-cli-direct]', 'direct'),
                ('push', '', '[ci cached-cli-preprocessed]', 'preprocessed'),
                ('push', '', '[ci warm-cli]', 'preprocessed'),
                ('workflow_dispatch', 'direct', '', 'direct'),
                ('workflow_dispatch', 'preprocessed', '', 'preprocessed')):
            self.assertEqual(evaluate(cached, 'CACHE_MODE', event, mode=mode, message=message), expected)
        for key in ('RELATED_PROFILES', 'PREFETCH_ARCHIVES', 'SHARE_CRATES', 'SHARE_NATIVE', 'SHARE_HELPERS', 'SHARE_INITRD'):
            self.assertEqual(evaluate(validation, key, 'workflow_dispatch', 'returning-and-user'), 'true')
            self.assertEqual(evaluate(validation, key, 'push', message='[ci returning-and-user]'), 'true')
            self.assertEqual(evaluate(validation, key, 'push',
                message='[ci returning-exec] [ci grouped-profiles]'), 'true')
            for profile in ('all', 'returning', 'user', 'parser', 'version', 'selected', 'fork'):
                expected = 'true' if key == 'PREFETCH_ARCHIVES' and profile == 'user' else 'false'
                self.assertEqual(evaluate(validation, key, 'workflow_dispatch', profile), expected)
            self.assertEqual(evaluate(validation, key, 'push', message='[ci returning-exec]'), 'false')
        for key in ('PREFETCH_ARCHIVES', 'SHARE_CRATES', 'SHARE_NATIVE'):
            self.assertEqual(evaluate(validation, key, 'workflow_dispatch', 'selected', group=True), 'true')
            self.assertEqual(evaluate(validation, key, 'push', message='[ci selected-group]'), 'true')
        for key in ('SHARE_INITRD', 'SHARE_HELPERS'):
            self.assertEqual(evaluate(validation, key, 'workflow_dispatch', 'selected', group=True), 'true')
            self.assertEqual(evaluate(validation, key, 'push', message='[ci selected-group]'), 'true')
            self.assertEqual(evaluate(validation, key, 'push', message='[ci ordinary-group]'), 'false')
            self.assertEqual(evaluate(validation, key, 'workflow_dispatch', 'selected'), 'false')
        for key in ('PREFETCH_ARCHIVES', 'SHARE_CRATES', 'SHARE_NATIVE', 'SHARE_UPSTREAM'):
            self.assertEqual(evaluate(validation, key, 'workflow_dispatch', 'version', pair=True), 'true')
            self.assertEqual(evaluate(validation, key, 'push', message='[ci sudo-version] [ci paired-programs]'), 'true')
            self.assertEqual(evaluate(validation, key, 'workflow_dispatch', 'version'), 'false')
        for key in ('SHARE_HELPERS', 'SHARE_INITRD'):
            self.assertEqual(evaluate(validation, key, 'workflow_dispatch', 'version', pair=True), 'true')
            self.assertEqual(evaluate(validation, key, 'push', message='[ci sudo-version] [ci paired-programs]'), 'true')
            self.assertEqual(evaluate(validation, key, 'workflow_dispatch', 'version'), 'false')
        self.assertEqual(evaluate(validation, 'SHARE_UPSTREAM', 'workflow_dispatch', 'version',
                                  pair=True, shared_upstream=False), 'false')
        self.assertEqual(evaluate(validation, 'PARALLEL_HOST_CHECKS', 'workflow_dispatch', 'user'), 'true')
        self.assertEqual(evaluate(validation, 'PARALLEL_HOST_CHECKS', 'push', message='[ci user-exec]'), 'true')
        self.assertEqual(evaluate(validation, 'PARALLEL_HOST_CHECKS', 'workflow_dispatch', 'returning'), 'false')
        for key, on, off in (('PARALLEL_HOST_CHECKS', 'true', 'false'), ('CI_SOURCE_FIRST_TIMEOUT', '55', '150')):
            self.assertEqual(evaluate(validation, key, 'workflow_dispatch', 'selected', group=True), on)
            self.assertEqual(evaluate(validation, key, 'push', message='[ci selected-group]'), on)
            self.assertEqual(evaluate(validation, key, 'workflow_dispatch', 'selected'), off)
            self.assertEqual(evaluate(validation, key, 'push', message='[ci ordinary-group]'), off)
        self.assertEqual(evaluate(validation, 'CI_SOURCE_FIRST_TIMEOUT', 'push', message='[ci user-exec]'), '150')
        self.assertEqual(evaluate(validation, 'CI_SOURCE_FIRST_TIMEOUT', 'push', message='[ci user-exec] [ci fast-source-qualification]'), '55')
        self.assertEqual(evaluate(cached, 'CI_SOURCE_FIRST_TIMEOUT', 'push', message='[ci cached-cli]'), '55')
        self.assertEqual(evaluate(cached, 'CI_SOURCE_FIRST_TIMEOUT', 'workflow_dispatch', first_timeout='150'), '150')
        self.assertEqual(evaluate(cached, 'CI_SOURCE_FIRST_TIMEOUT', 'push', scope='dependencies', variant='retry-150'), '150')
        self.assertEqual(evaluate(cached, 'CI_SOURCE_FIRST_TIMEOUT', 'push', scope='dependencies', variant='retry-55'), '55')
        self.assertEqual(evaluate(cached, 'BUILD_SCOPE', 'push', message='[ci source-cache]'), 'dependencies')
        for key in ('GIT_SEED', 'LFS_CACHE'):
            self.assertEqual(evaluate(cached, key, 'push', message='[ci source-cache]'), 'true')
            self.assertEqual(evaluate(cached, key, 'push', message='[ci cached-cli]'), 'false')

    def test_cached_cli_ninja_generator_defaults_and_stage_timings_are_reported(self):
        root = HERE.parents[2]
        workflow = (root / '.github/workflows/cached-cli-development.yaml').read_text()
        dockerfile = (root / 'ci/Debian.Dockerfile').read_text()
        validation = (root / '.github/workflows/managed-exec-validation.yaml').read_text()
        self.assertIn('options: [make, ninja]', workflow)
        self.assertIn('actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1', workflow)
        self.assertIn('actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1', validation)
        self.assertIn('actions/cache/restore@8ff5423e8b66eacab4e638ee52abbd2cb831366a # v5.0.1', workflow)
        self.assertIn('actions/cache/save@8ff5423e8b66eacab4e638ee52abbd2cb831366a # v5.0.1', workflow)
        self.assertNotIn('\\\\n', workflow)
        self.assertIn("contains(github.event.head_commit.message, '[ci cached-cli-ninja]')", workflow)
        self.assertIn("inputs.generator == 'make'", workflow)
        self.assertIn("default: ninja", workflow)
        self.assertIn("default: auto", validation)
        self.assertIn("os.environ.get('BUILD_GENERATOR', 'ninja')", workflow)
        self.assertIn('    BUILD_GENERATOR: ${{', workflow)
        self.assertIn('            -e BUILD_GENERATOR="$BUILD_GENERATOR"', workflow)
        self.assertIn('config = list(config)', workflow)
        self.assertIn("config[config.index('Unix Makefiles')] = 'Ninja'", workflow)
        self.assertIn('ninja-build', dockerfile)
        for metric in ('Dependency image seconds:', 'CMake configure seconds:',
                       'Git checkout seconds:', 'LFS materialization seconds:',
                       'Source preparation seconds:', 'Install and contract seconds:'):
            self.assertIn(metric, workflow)

        selected = next(line for line in workflow.splitlines()
                        if line.startswith('      BUILD_GENERATOR: '))
        expression = selected.split('${{ ', 1)[1].rsplit(' }}', 1)[0]
        expression = expression.replace('&&', ' and ').replace('||', ' or ')
        for event, generator, message, expected in (
                ('push', 'make', '[ci cached-cli]', 'ninja'),
                ('push', 'make', '[ci cached-cli-direct]', 'ninja'),
                ('push', 'make', '[ci cache-replay]', 'ninja'),
                ('push', 'make', '[ci cached-cli-ninja]', 'ninja'),
                ('workflow_dispatch', 'make', '', 'make'),
                ('workflow_dispatch', 'ninja', '', 'ninja')):
            with self.subTest(event=event, generator=generator, message=message):
                context = {'__builtins__': {},
                    'contains': lambda value, fragment: fragment in value,
                    'inputs': SimpleNamespace(generator=generator),
                    'matrix': SimpleNamespace(generator=''),
                    'github': SimpleNamespace(event_name=event, event=SimpleNamespace(
                        head_commit=SimpleNamespace(message=message)))}
                self.assertEqual(eval(expression, context), expected)
                for matrix_generator in ('make', 'ninja'):
                    context['matrix'] = SimpleNamespace(generator=matrix_generator)
                    self.assertEqual(eval(expression, context), matrix_generator)

        builder = api.load('cached_cli_ninja_config_test', HERE.parent / 'initial-macho' / 'build.py')
        config, _, _ = builder.build_profile(True, regular_file_read=True,
            directory_descriptions=True, directory_enumeration=True, path_queries=True,
            ordinary_replacement=True, ordinary_user_exec=True, sudo_version=True)
        self.assertIsInstance(config, tuple)
        config = list(config)
        config[config.index('Unix Makefiles')] = 'Ninja'
        self.assertEqual(config[config.index('-G') + 1], 'Ninja')

    def test_dependency_only_feedback_restores_without_default_export(self):
        workflow = (HERE.parents[2] / '.github/workflows/cached-cli-development.yaml').read_text()
        self.assertIn('cache-from: type=gha,scope=burdettie-cli-toolchain-amd64-v1', workflow)
        self.assertIn("matrix.source_variant == 'image-export'", workflow)
        self.assertIn("matrix.scope == '' && env.BUILD_SCOPE != 'benchmark' && (env.BUILD_SCOPE != 'dependencies'", workflow)
        self.assertIn("inputs.publish_dependency_image", workflow)
        self.assertIn('publish_dependency_image:\n', workflow)

    def test_cached_cli_extended_development_scopes(self):
        root = HERE.parents[2]
        workflow = (root / '.github/workflows/cached-cli-development.yaml').read_text()
        self.assertIn('options: [build, contracts, loader, sudo-pair, dependencies, benchmark, profile]', workflow)
        self.assertIn('options: [baseline, o1, o2, o2-lines, icu-o1, icu-o2]', workflow)
        self.assertIn("assert scope in ('benchmark', 'profile')", workflow)
        self.assertEqual(workflow.count('ci-lfs-objects.py "$cache/objects"'), 2)
        self.assertNotIn('git lfs fsck --objects HEAD', workflow)
        self.assertIn('path: ${{ runner.temp }}/cli-lfs-cache/objects', workflow)
        self.assertIn('-le 131072', workflow)
        self.assertIn('docker run --rm --network none', workflow)
        self.assertIn("if scope not in ('benchmark', 'profile', 'dependencies')", workflow)
        self.assertIn("if scope == 'profile':", workflow)
        self.assertIn("builder.profile_options(Path('/work/compile-times.log'))", workflow)
        self.assertIn('if: contains(fromJSON(', workflow)
        self.assertIn('["build","loader","sudo-pair"]', workflow)
        self.assertIn("(env.BUILD_SCOPE == 'build' || env.BUILD_SCOPE == 'sudo-pair')", workflow)
        self.assertIn("env.CLOSURE_STAGE != 'true'", workflow)
        self.assertIn('receipt[\'replacement_qualified\'] is False', workflow)
        self.assertEqual(workflow.count('"$recipe/build-and-stage.sh"'), 1)
        self.assertIn("('usr/bin/sudo', 0o4755), ('usr/sbin/visudo', 0o755)", workflow)
        self.assertIn('ci-target-closure.py /work/build', workflow)
        self.assertIn("[ci benchmark-cli]", workflow)
        matrix_line = next(line for line in workflow.splitlines() if 'include: ${{ fromJSON(' in line)
        arms = json.loads("[" + matrix_line.split("contains(github.event.head_commit.message, '[ci benchmark-cli]') && '[", 1)[1].split("]' ||", 1)[0] + "]")
        self.assertEqual([(arm['scope'], arm['generator'], arm['variant']) for arm in arms],
                         [('benchmark', 'make', 'full'), ('benchmark', 'ninja', 'full'),
                          ('benchmark', 'make', 'reduced')])
        self.assertIn("assert scope == 'benchmark'", workflow)
        self.assertIn("-DDARLING_SKIP_UNITS=libressl-2.2.9;libressl-2.5.5;libressl-2.6.5", workflow)
        validation = (root / '.github/workflows/managed-exec-validation.yaml').read_text()
        self.assertNotIn('DARLING_SKIP_UNITS', validation)
        self.assertIn('Dependency fingerprint:', workflow)
        closure = api.load('ci_target_closure_test', root / 'tools/upstream-sudo/ci-target-closure.py')
        with tempfile.TemporaryDirectory() as directory:
            reply = Path(directory)
            targets = []
            for identifier, name, dependencies in (('a', 'mldr', ['b', 'c']),
                    ('b', 'lib', ['c']), ('c', 'common', ['a']), ('d', 'other', [])):
                filename = identifier + '.json'
                (reply / filename).write_text(json.dumps({'id': identifier,
                    'dependencies': [{'id': dep} for dep in dependencies]}))
                targets.append({'id': identifier, 'name': name, 'jsonFile': filename})
            model = {'configurations': [{'targets': targets}]}
            records, result = closure.closures(model, reply, ('mldr', 'lib', 'missing'))
            self.assertEqual(set(records), {'a', 'b', 'c', 'd'})
            self.assertEqual(result, {'mldr': {'a', 'b', 'c'}, 'lib': {'a', 'b', 'c'}, 'missing': set()})
            (reply / 'c.json').write_text(json.dumps({'id': 'c', 'dependencies': [{'id': 'missing'}]}))
            with self.assertRaisesRegex(ValueError, 'unknown dependency'):
                closure.closures(model, reply, ('mldr',))

    def _managed_exec_case_summaries(self, cases, *, result_format=None, namespace_reaped=None,
                                   link_projection=None, submission_projection=None):
        workflow = (HERE.parents[2] / api.MANAGED_EXEC_WORKFLOW_SOURCE).read_text()
        profile = ('returning' if result_format == 15 else 'refusal' if result_format == 14
                   else 'inverse' if result_format == 13 else 'ordinary')
        start = "          python3 -I -B - <<'PY'\n"
        diagnostics = textwrap.dedent(workflow.split(start, 1)[1].split('\n          PY', 1)[0])
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            native = work / 'composefs-vm-123-1/guest/native.json'
            native.parent.mkdir(parents=True)
            initial = {'cases': cases}
            if result_format is not None:
                initial['format'] = result_format
            authority = {'initial_macho': initial}
            if namespace_reaped is not None:
                authority['namespace_reaped'] = namespace_reaped
            native.write_text(json.dumps({'left': 'x' * 40000, 'authority': authority, 'right': 'x' * 40000}))
            for name, value in (('native-deallocation-link.json', link_projection),
                                ('native-submission-link.json', submission_projection)):
                if value is not None:
                    projection = work / 'composefs-vm-123-1/server-startup-build/build' / name
                    projection.parent.mkdir(parents=True, exist_ok=True)
                    projection.write_bytes(api.encoded(value))
            summary = work / 'summary'
            output = subprocess.run([sys.executable, '-I', '-B', '-c', diagnostics], check=True,
                text=True, capture_output=True, env={**os.environ, 'RUNNER_TEMP': directory,
                'GITHUB_RUN_ID': '123', 'GITHUB_RUN_ATTEMPT': '1', 'GITHUB_SHA': 'a' * 40,
                'MANAGED_EXEC_PROFILE': profile,
                'GITHUB_STEP_SUMMARY': str(summary), 'BASELINE_OUTCOME': 'failure'}).stdout
            self.assertIn('| baseline | failure |', summary.read_text())
            if result_format == 13:
                self.assertIn('current native objects freed before the retained predecessors', summary.read_text())
        group = output.split('::group::Initial Mach-O case summaries\n', 1)[1].split('::endgroup::', 1)[0]
        rows = [json.loads(line) for line in group.splitlines() if line.startswith('{')]
        self.assertEqual(rows[0]['case_count'], len(cases))
        self.assertEqual(rows[0]['profile'], profile)
        self.assertEqual(rows[0]['initial_result_format'], result_format)
        self.assertEqual(len(rows), len(cases) + 1)
        self.assertIn('[truncated; final 32 KiB follows]', output)
        return rows[1:], output

    def test_managed_exec_preserves_complete_native_link_projection(self):
        # Exercise the actual workflow logger with a bounded report model.
        # Its contents are not a claim that any native teardown was executed.
        projection = {'format': 1, 'mechanism': 'gnu-ld-wrap-free', 'model_padding': 'x' * 8192}
        submission = {'format': 1, 'mechanism': 'gnu-ld-wrap-submission-rpc', 'model_padding': 'x' * 40000}
        _, output = self._managed_exec_case_summaries([], result_format=14, namespace_reaped=True,
            link_projection=projection, submission_projection=submission)
        for name, value in (('native-deallocation-link.json', projection), ('native-submission-link.json', submission)):
            group = output.split('::group::composefs-vm-123-1/server-startup-build/build/' + name + ' ', 1)[1]
            group = group.split('::endgroup::', 1)[0]
            with self.subTest(projection=name):
                self.assertNotIn('[truncated;', group)
                self.assertEqual([json.loads(line) for line in group.splitlines() if line.startswith('{')], [value])

    def test_managed_exec_sizes_distinguish_each_receipt_boundary_and_missing_evidence(self):
        cases = [{'name': 'ordinary-replacement-closed-stderr', 'status': 'completed', 'actor_output_bytes': 302},
                 {'name': 'failed', 'status': 'failed', 'actor_diagnostics': {'output_bytes_observed': 401}},
                 {'name': 'unretained', 'status': 'completed'}]
        for result_format, aggregate_limit in ((7, 24 * 1024), (9, 32 * 1024), (10, 48 * 1024),
                                                (11, 48 * 1024), (12, 48 * 1024), (13, 32 * 1024),
                                                (14, 48 * 1024)):
            for parent_reaped in (None, False, True):
                with self.subTest(result_format=result_format, namespace_reaped=parent_reaped):
                    rows, output = self._managed_exec_case_summaries(cases, result_format=result_format,
                                                                    namespace_reaped=parent_reaped)
                    group = output.split('::group::Initial Mach-O case summaries\n', 1)[1].split('::endgroup::', 1)[0]
                    header = next(json.loads(line) for line in group.splitlines() if line.startswith('{'))
                    measured = header['receipt_boundaries']
                    initial = {'format': result_format, 'cases': cases}
                    namespace = {'initial_macho': initial}
                    after_parent = {**namespace, **({'namespace_reaped': parent_reaped} if parent_reaped is not None else {})}
                    self.assertEqual(measured['namespace_before_parent_bytes'],
                                     len(api.encoded(namespace)) if parent_reaped is True else None)
                    self.assertEqual(measured['namespace_after_parent_bytes'], len(api.encoded(after_parent)))
                    self.assertEqual(measured['initial_result_bytes'], len(api.encoded(initial)))
                    self.assertEqual(measured['initial_result_limit_bytes'], aggregate_limit)
                    self.assertEqual(measured['namespace_producer_limit_bytes'], 250 * 1024)
                    self.assertEqual(measured['namespace_pipe_limit_bytes'], 256 * 1024)
                    self.assertEqual(measured['guest_stream_limit_bytes'], 16 * 1024)
                    self.assertEqual(measured['actor_combined_output_limit_bytes'], 128 * 1024)
                    self.assertEqual(measured['outer_file_limit_bytes'], 2 * 1024 * 1024)
                    self.assertEqual(measured['diagnostic_read_limit_bytes'], 1024 * 1024)
                    self.assertGreater(header['native_report_bytes'], measured['namespace_after_parent_bytes'] + 80000)
                    self.assertEqual([row['receipt_bytes'] for row in rows], [len(api.encoded(case)) for case in cases])
                    self.assertEqual([row['actor_output_bytes'] for row in rows], [302, 401, None])

    def test_managed_exec_keeps_bounded_slot_evidence_outside_raw_log_excerpt(self):
        observation = {'slots': [{'present': 1, 'inode': 10}, {'present': 1}, {'present': 0}],
                       'quiescence_qualified': False, 'restricted_startup_qualified': False,
                       'do_not_project': 'bounded-private-detail'}
        cases = [{'name': 'signed', 'status': 'completed'},
                 {'name': 'ordinary-replacement', 'status': 'failed',
                  'replacement_standard_slots': observation}]
        rows, output = self._managed_exec_case_summaries(cases)
        self.assertNotIn('replacement_standard_slots', rows[0])
        self.assertEqual(rows[1]['status'], 'failed')
        self.assertEqual(rows[1]['replacement_standard_slots'], {
            'observation_sha256': hashlib.sha256(json.dumps(observation, sort_keys=True,
                separators=(',', ':')).encode()).hexdigest(),
            'slot_presence': [1, 1, 0], 'quiescence_qualified': False,
            'restricted_startup_qualified': False})
        self.assertNotIn('bounded-private-detail', output)

    def test_managed_exec_projects_both_slot_phases_without_filling_missing_evidence(self):
        admit = {'format': 3, 'phase': 2, 'scope': 'replacement-admit-standard-slots',
                 'slots': [{'present': 1, 'inode': 10}, {'present': 1}, {'present': 0}],
                 'quiescence_qualified': False, 'restricted_startup_qualified': False,
                 'do_not_project': 'private-phase-detail:' + 'p' * 10000}
        confirm = {**admit, 'phase': 3, 'scope': 'replacement-confirm-standard-slots'}
        malformed_slots = {**confirm, 'slots': [{'present': True}, {'present': 1}, {'present': 0}]}
        nonboolean_flags = {**confirm, 'quiescence_qualified': 0, 'restricted_startup_qualified': 'false'}
        observations = [
            ('preserved', {'admit': admit, 'confirm': confirm}),
            ('missing-confirm', {'admit': admit}),
            ('missing-admit', {'confirm': confirm}),
            ('malformed-confirm', {'admit': admit, 'confirm': ['private-phase-detail']}),
            ('wrong-confirm-phase', {'admit': admit, 'confirm': admit}),
            ('malformed-slots', {'admit': admit, 'confirm': malformed_slots}),
            ('nonboolean-flags', {'admit': admit, 'confirm': nonboolean_flags}),
            ('missing-both', {}),
        ]
        cases = [{'name': name, 'status': 'completed' if name == 'preserved' else 'failed',
                  'replacement_standard_slots': observation} for name, observation in observations]
        rows, output = self._managed_exec_case_summaries(cases)
        before = {'observation_sha256': hashlib.sha256(json.dumps(admit, sort_keys=True,
                      separators=(',', ':')).encode()).hexdigest(),
                  'slot_presence': [1, 1, 0], 'quiescence_qualified': False,
                  'restricted_startup_qualified': False}
        after = {**before, 'observation_sha256': hashlib.sha256(json.dumps(confirm, sort_keys=True,
                     separators=(',', ':')).encode()).hexdigest()}
        self.assertNotEqual(before['observation_sha256'], after['observation_sha256'])
        self.assertEqual(rows[0]['replacement_standard_slots'], {'admit': before, 'confirm': after})
        for index in (1, 3, 4, 5):
            with self.subTest(case=rows[index]['name']):
                self.assertEqual(rows[index]['replacement_standard_slots'], {'admit': before, 'confirm': None})
        self.assertEqual(rows[2]['replacement_standard_slots'], {'admit': None, 'confirm': after})
        self.assertEqual(rows[6]['replacement_standard_slots'], {'admit': before, 'confirm': {
            'observation_sha256': hashlib.sha256(json.dumps(nonboolean_flags, sort_keys=True,
                separators=(',', ':')).encode()).hexdigest(),
            'slot_presence': [1, 1, 0], 'quiescence_qualified': None,
            'restricted_startup_qualified': None}})
        self.assertEqual(rows[7]['replacement_standard_slots'], {'admit': None, 'confirm': None})
        for case, row in zip(cases, rows):
            self.assertEqual(row['status'], case['status'])
            self.assertLess(len(json.dumps(row).encode()), 1024)
        self.assertNotIn('private-phase-detail', output)

    def test_managed_exec_retains_native_events_without_inventing_missing_evidence(self):
        observation = {'format': 1, 'scope': 'ordinary-fixture-native-exec',
            'events': [{'generation': index, 'child_pid': 41, 'former_tid': 41, 'wait_status': 263551}
                       for index in range(1, 5)],
            'captures': [{'generation': 2}, {'generation': 4}],
            'samples': [{'phase': phase, 'generation': 4, 'wait_status': 8390015} for phase in (2, 3)],
            'detach': {'phase': 3, 'generation': 4, 'wait_status': 8390015, 'result': 0},
            'signal_mask_restored': True, 'restricted_startup_qualified': False,
            'continuous_quiescence_qualified': False, 'mach_observer_retirement_qualified': False,
            'do_not_project': 'private-native-detail:' + 'n' * 10000}
        variants = [('complete', observation), ('missing-record', None),
            ('wrong-format', {**observation, 'format': True}),
            ('nonboolean-flags', {**observation, 'signal_mask_restored': 1,
                'restricted_startup_qualified': 'false'}),
            ('malformed-samples', {**observation, 'samples': [observation['samples'][0]]}),
            ('missing-detach', {key: value for key, value in observation.items() if key != 'detach'}),
            ('oversized-events', {**observation, 'events': observation['events'] * 5})]
        cases = [{'name': 'signed', 'status': 'completed'}] + [
            {'name': name, 'status': 'failed', 'native_exec_observation': value} for name, value in variants]
        rows, output = self._managed_exec_case_summaries(cases)
        self.assertNotIn('native_exec_observation', rows[0])
        projected = rows[1]['native_exec_observation']
        self.assertEqual(projected, {
            'observation_sha256': hashlib.sha256(json.dumps(observation, sort_keys=True,
                separators=(',', ':')).encode()).hexdigest(),
            'event_count': 4, 'capture_generations': [2, 4], 'samples': observation['samples'],
            'detach': observation['detach'], 'signal_mask_restored': True,
            'restricted_startup_qualified': False, 'continuous_quiescence_qualified': False,
            'mach_observer_retirement_qualified': False})
        self.assertIsNone(rows[2]['native_exec_observation'])
        self.assertIsNone(rows[3]['native_exec_observation'])
        self.assertIsNone(rows[4]['native_exec_observation']['signal_mask_restored'])
        self.assertIsNone(rows[4]['native_exec_observation']['restricted_startup_qualified'])
        self.assertIsNone(rows[5]['native_exec_observation']['samples'])
        self.assertIsNone(rows[6]['native_exec_observation']['detach'])
        self.assertIsNone(rows[7]['native_exec_observation']['event_count'])
        for case, row in zip(cases, rows):
            self.assertEqual(row['status'], case['status'])
            self.assertLess(len(json.dumps(row).encode()), 1024)
        self.assertNotIn('private-native-detail', output)

    def test_managed_exec_retains_bounded_refusal_receipts_without_filling_missing_evidence(self):
        # Inert logging models: semantic acceptance remains the native fixture
        # validator's job; the workflow must preserve its bounded observations.
        observation = {'format': 2, 'scope': 'ordinary-fixture-native-exec-refusal',
            'events': [{'generation': 1}, {'generation': 2}, {'generation': 3}],
            'captures': [{'generation': 2}], 'samples': [], 'terminal': {'wait_status': 256},
            'abort_cleanup': False, 'signal_mask_restored': True}
        submission = {'format': 1, 'scope': 'ordinary-replacement-submission',
                      'admission_observed': 2, 'completed': False, 'reply_code': -5}
        variants = [('complete', observation), ('missing', None),
            ('wrong-format', {**observation, 'format': True}),
            ('wrong-scope', {**observation, 'scope': 'ordinary-fixture-native-exec'}),
            ('oversized', {**observation, 'padding': 'x' * 4096})]
        cases = [{'name': 'signed', 'status': 'completed'}] + [
            {'name': name, 'status': 'failed', 'native_exec_observation': value,
             'native': {'submission_observation': submission if name == 'complete' else None},
             'replacement_image_memory_transport': {'capture_count': 0,
                 **({'last_capture': None} if name == 'complete' else {})}}
            for name, value in variants]
        rows, _ = self._managed_exec_case_summaries(cases, result_format=14)
        self.assertNotIn('native_exec_observation', rows[0])
        self.assertNotIn('submission_observation', rows[0]['native'])
        self.assertEqual(rows[1]['native_exec_observation'], {
            'observation_sha256': hashlib.sha256(json.dumps(observation, sort_keys=True,
                separators=(',', ':')).encode()).hexdigest(), 'format': 2, 'detail': observation})
        self.assertEqual(rows[1]['native']['submission_observation'], submission)
        self.assertIsNone(rows[1]['replacement_image_memory_transport']['last_capture'])
        for row in rows[2:]:
            self.assertIsNone(row['native_exec_observation'])
            self.assertIsNone(row['native']['submission_observation'])
            self.assertNotIn('last_capture', row['replacement_image_memory_transport'])
        self.assertEqual([row['status'] for row in rows], [case['status'] for case in cases])

    def test_managed_exec_retains_complete_returning_receipts_with_explicit_bounds(self):
        # Reuse the complete, independently validated result model. These are
        # logger controls, not observations of a guest transaction.
        path = HERE.parent / 'initial-macho/test-returning-exec.py'
        description = importlib.util.spec_from_file_location('returning_projection_model', path)
        modeled = importlib.util.module_from_spec(description)
        description.loader.exec_module(modeled)
        payload = modeled.helpers.PayloadControls(methodName='runTest')
        payload.setUp()
        self.addCleanup(payload.tearDown)
        binding = payload.streams_binding(regular_file_read=True, directory_descriptions=True,
            directory_enumeration=True, path_queries=True, ordinary_replacement=True, ordinary_returning_exec=True)
        complete = modeled.complete_result(binding)['cases'][-1]
        fields = ('returning_exec_controls', 'native_exec_return_observation')
        cases = [complete, {'name': 'missing', 'status': 'failed'}]
        for name, value in (('malformed', []), ('oversized', {'padding': 'x' * 8192})):
            cases.append({'name': name, 'status': 'failed', **dict.fromkeys(fields, value),
                          'native': {'returning_exec_observation': value}})
        rows, output = self._managed_exec_case_summaries(cases, result_format=15, namespace_reaped=True)
        self.assertEqual(rows[0]['native']['returning_exec_observation'],
                         complete['native']['returning_exec_observation'])
        for field in fields:
            self.assertEqual(rows[0][field], complete[field])
            self.assertNotIn(field, rows[1])
            for row in rows[2:]:
                self.assertIsNone(row[field])
        self.assertNotIn('returning_exec_observation', rows[1]['native'])
        for row in rows[2:]:
            self.assertIsNone(row['native']['returning_exec_observation'])
        self.assertLessEqual(len(json.dumps(rows[0], sort_keys=True).encode()), 16 * 1024)
        header = next(json.loads(line) for line in output.splitlines()
                      if line.startswith('{') and 'receipt_boundaries' in line)
        self.assertEqual(header['receipt_boundaries']['initial_result_limit_bytes'], 48 * 1024)

    def test_managed_exec_exports_full_returning_result_outside_truncated_native_report(self):
        # Run the actual logger on a complete receipt model. The surrounding
        # padding tests export bounds only; no guest transaction runs here.
        path = HERE.parent / 'initial-macho/test-returning-exec.py'
        description = importlib.util.spec_from_file_location('returning_full_export_model', path)
        modeled = importlib.util.module_from_spec(description)
        description.loader.exec_module(modeled)
        payload = modeled.helpers.PayloadControls(methodName='runTest')
        payload.setUp()
        self.addCleanup(payload.tearDown)
        binding = payload.streams_binding(regular_file_read=True, directory_descriptions=True,
            directory_enumeration=True, path_queries=True, ordinary_replacement=True, ordinary_returning_exec=True)
        complete = modeled.complete_result(binding)
        modeled.f.validate_result(complete, binding)
        self.assertLessEqual(len(api.encoded(complete)), 48 * 1024)
        # A test-only override permits this same control against a frozen old
        # workflow. It does not alter workflow selection or runtime inputs.
        workflow_path = Path(os.environ.get('MANAGED_EXEC_DIAGNOSTIC_WORKFLOW_SOURCE',
            str(HERE.parents[2] / api.MANAGED_EXEC_WORKFLOW_SOURCE)))
        workflow = workflow_path.read_text()
        start = "          python3 -I -B - <<'PY'\n"
        diagnostics = textwrap.dedent(workflow.split(start, 1)[1].split('\n          PY', 1)[0])
        marker = '::group::Complete returning initial Mach-O result\n'
        oversized = {**complete, 'logger_model_padding': 'x' * (48 * 1024)}
        failed = modeled.returning_result(binding, modeled.failed_rows(complete, b'x' * 8192))
        too_large = modeled.failed_rows(complete, b'x' * 8192)
        too_large[-1]['error'] = 'x' * (48 * 1024)
        irreducible = modeled.returning_result(binding, too_large)
        for label, profile, initial in (('complete', 'returning', complete),
                ('user', 'user', {'format': 16, 'status': 'failed', 'cases': []}),
                ('parser', 'parser', {'format': 21, 'status': 'failed', 'cases': []}),
                ('parser-five', 'parser', {'format': 21, 'padding': 'x' * (35 * 1024)}),
                ('parser-oversized', 'parser', {'format': 21, 'padding': 'x' * (48 * 1024)}),
                ('version', 'version', {'format': 18, 'status': 'failed', 'cases': []}),
                ('user-oversized', 'user', {'format': 16, 'padding': 'x' * (32 * 1024)}),
                ('late-failure', 'returning', failed),
                ('irreducible', 'returning', irreducible),
                ('oversized', 'returning', oversized), ('ordinary-unchanged', 'ordinary', complete)):
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                expected = api.encoded(initial)
                work = Path(directory)
                native = work / 'composefs-vm-123-1/guest/native.json'
                native.parent.mkdir(parents=True)
                raw = json.dumps({'left': 'x' * (600 * 1024),
                    'authority': {'initial_macho': initial}, 'right': 'x' * (600 * 1024)}).encode()
                self.assertGreater(len(raw), 1024 * 1024)
                self.assertLessEqual(len(raw), 2 * 1024 * 1024)
                native.write_bytes(raw)
                summary = work / 'summary'
                output = subprocess.run([sys.executable, '-I', '-B', '-c', diagnostics], check=True,
                    text=True, capture_output=True, timeout=5, env={**os.environ, 'RUNNER_TEMP': directory,
                    'GITHUB_RUN_ID': '123', 'GITHUB_RUN_ATTEMPT': '1', 'GITHUB_SHA': 'a' * 40,
                    'MANAGED_EXEC_PROFILE': profile, 'GITHUB_STEP_SUMMARY': str(summary),
                    'BASELINE_OUTCOME': 'failure'}).stdout
                self.assertIn('| baseline | failure |', summary.read_text())
                self.assertIn('[truncated; final 32 KiB follows]', output)
                self.assertIn('native report exceeds diagnostic read bound', output)
                if profile in ('user', 'parser', 'version'):
                    self.assertNotIn(marker, output)
                    user_marker = f'::group::Complete {profile} initial Mach-O result\n'
                    self.assertIn(user_marker, output)
                    group = output.split(user_marker, 1)[1].split('::endgroup::', 1)[0]
                    if label == 'parser-oversized':
                        self.assertIn('initial result exceeds 48 KiB export bound', group)
                        self.assertNotIn('initial_result_sha256', group)
                    elif label == 'user-oversized':
                        self.assertIn('initial result exceeds 32 KiB export bound', group)
                    else:
                        self.assertIn(expected.decode(), group)
                    continue
                if profile != 'returning':
                    self.assertNotIn(marker, output)
                    continue
                self.assertTrue(marker in output, 'complete returning result export is absent')
                group = output.split(marker, 1)[1].split('::endgroup::', 1)[0]
                rows = [line for line in group.splitlines(keepends=True) if line.startswith('{')]
                self.assertNotIn('[truncated;', group)
                if label in ('oversized', 'irreducible'):
                    self.assertEqual(len(rows), 1)
                    self.assertEqual(json.loads(rows[0]), {
                        'full_initial_result_unavailable': 'initial result exceeds 48 KiB export bound'})
                    continue
                self.assertEqual(len(rows), 2)
                self.assertEqual(rows[1].encode(), expected)
                self.assertEqual(json.loads(rows[0]), {'format': 1, 'scope': 'diagnostic-only',
                    'json_path': ['authority', 'initial_macho'],
                    'native_report_bytes': len(raw), 'native_report_sha256': hashlib.sha256(raw).hexdigest(),
                    'initial_result_bytes': len(expected),
                    'initial_result_sha256': hashlib.sha256(expected).hexdigest()})

    def test_initial_macho_timeout_budget_preserves_historical_ceilings(self):
        ordinary = {'namespace': 95, 'native': 180, 'controller': 190, 'qemu': 360, 'watch': 370}
        initial = {'namespace': 815, 'native': 900, 'controller': 910, 'qemu': 1080, 'watch': 1090}
        self.assertEqual(api.execution_timeouts(), ordinary)
        self.assertEqual(api.execution_timeouts(initial_macho=False), ordinary)
        self.assertEqual(api.execution_timeouts(initial_macho=True), initial)
        self.assertEqual({key: initial[key] - ordinary[key] for key in ordinary},
                         {key: 3 * 240 for key in ordinary})
        for invalid in (None, 0, 1, 'initial'):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                api.execution_timeouts(initial_macho=invalid)

    def test_ordinary_replacement_adds_exactly_one_bounded_case(self):
        baseline = api.execution_timeouts(initial_macho=True)
        selected = api.execution_timeouts(initial_macho=True, ordinary_replacement=True)
        self.assertEqual(selected, {key: seconds + 240 for key, seconds in baseline.items()})
        self.assertEqual(api.execution_timeouts(initial_macho=True, ordinary_replacement=False), baseline)
        self.assertEqual(api.execution_timeouts(initial_macho=True, retained_memory=True, ordinary_replacement=True),
                         {key: seconds + (30 if key in ('qemu', 'watch') else 0) for key, seconds in selected.items()})
        for options in ({'ordinary_replacement': True}, {'initial_macho': True, 'ordinary_replacement': 1}):
            with self.subTest(options=options), self.assertRaises(ValueError): api.execution_timeouts(**options)

    def test_closed_stderr_adds_one_case_only_to_the_bound_ordinary_profile(self):
        options = {'initial_macho': True, 'ordinary_replacement': True}
        baseline = api.execution_timeouts(**options)
        selected = api.execution_timeouts(**options, ordinary_replacement_closed_stderr=True)
        self.assertEqual(selected, {key: seconds + 240 for key, seconds in baseline.items()})
        self.assertEqual(api.execution_timeouts(**options, ordinary_replacement_closed_stderr=False), baseline)
        self.assertEqual(api.execution_timeouts(**options, ordinary_replacement_closed_stderr=True,
                                               retained_memory=True),
                         {key: seconds + (30 if key in ('qemu', 'watch') else 0) for key, seconds in selected.items()})
        for changed in ({'ordinary_replacement_closed_stderr': True},
                        {'initial_macho': True, 'ordinary_replacement_closed_stderr': True},
                        {**options, 'ordinary_replacement_closed_stderr': 1},
                        {**options, 'ordinary_replacement_closed_stderr': None}):
            with self.subTest(options=changed), self.assertRaises(ValueError): api.execution_timeouts(**changed)

    def test_inverse_lifetime_uses_the_existing_four_case_timeout_budget(self):
        options = {'initial_macho': True, 'ordinary_replacement': True}
        baseline = api.execution_timeouts(**options)
        self.assertEqual(api.execution_timeouts(**options, ordinary_inverse_lifetime=True), baseline)
        self.assertEqual(api.execution_timeouts(**options, ordinary_inverse_lifetime=False), baseline)
        self.assertEqual(api.execution_timeouts(**options, ordinary_inverse_lifetime=True, retained_memory=True),
                         {key: seconds + (30 if key in ('qemu', 'watch') else 0) for key, seconds in baseline.items()})
        for changed in ({'ordinary_inverse_lifetime': True},
                        {'initial_macho': True, 'ordinary_inverse_lifetime': True},
                        {**options, 'ordinary_inverse_lifetime': 1},
                        {**options, 'ordinary_inverse_lifetime': None},
                        {**options, 'ordinary_inverse_lifetime': True, 'ordinary_replacement_closed_stderr': True}):
            with self.subTest(options=changed), self.assertRaises(ValueError):
                api.execution_timeouts(**changed)

    def test_replacement_refusal_reuses_the_existing_five_case_timeout_budget(self):
        options = {'initial_macho': True, 'ordinary_replacement': True}
        baseline = api.execution_timeouts(**options)
        selected = api.execution_timeouts(**options, ordinary_replacement_refusal=True)
        self.assertEqual(selected, {key: seconds + 240 for key, seconds in baseline.items()})
        self.assertEqual(selected, api.execution_timeouts(**options, ordinary_replacement_closed_stderr=True))
        self.assertEqual(api.execution_timeouts(**options, ordinary_replacement_refusal=False), baseline)
        self.assertEqual(api.execution_timeouts(**options, ordinary_replacement_refusal=True, retained_memory=True),
                         {key: seconds + (30 if key in ('qemu', 'watch') else 0) for key, seconds in selected.items()})
        for changed in ({'ordinary_replacement_refusal': True},
                        {'initial_macho': True, 'ordinary_replacement_refusal': True},
                        *({**options, 'ordinary_replacement_refusal': invalid}
                          for invalid in (None, 0, 1, 'refusal')),
                        {**options, 'ordinary_replacement_refusal': True,
                         'ordinary_replacement_closed_stderr': True},
                        {**options, 'ordinary_replacement_refusal': True, 'ordinary_inverse_lifetime': True}):
            with self.subTest(options=changed), self.assertRaises(ValueError):
                api.execution_timeouts(**changed)

    def test_guest_timeout_selection_uses_the_validated_replacement_binding(self):
        guest = api.load('composefs_guest_closed_stderr_timeout_test', HERE / 'vm-guest.py')
        for closed_stderr, inverse, refusal, returning in ((False, False, False, False),
                (True, False, False, False), (False, True, False, False),
                (False, False, True, False), (False, False, False, True)):
            value = contract(True, server_startup=True, initial_macho=True, retained_memory=True)
            value['initial_macho'].update(format=7, startup_pipe_streams=True, regular_file_read=True,
                directory_descriptions=True, directory_enumeration=True, path_queries=True, ordinary_replacement=True)
            value['initial_macho']['images']['replacement'] = {'bytes': 1024, 'sha256': '4' * 64}
            if closed_stderr:
                value['initial_macho'].update(format=8, ordinary_replacement_closed_stderr=True)
            if inverse:
                value['initial_macho'].update(format=11, ordinary_inverse_lifetime=True)
            if refusal:
                value['initial_macho'].update(format=12, ordinary_replacement_refusal=True)
            if returning:
                value['initial_macho'].update(format=13, ordinary_returning_exec=True)
            api.validate_contract(value)
            # Exercise the actual guest entry and stop after its validated
            # selection, before tools, mounts, payloads or native execution.
            with self.subTest(closed_stderr=closed_stderr, inverse=inverse, refusal=refusal, returning=returning), \
                    patch.object(guest, 'sys', SimpleNamespace(flags=SimpleNamespace(isolated=True), dont_write_bytecode=True)), \
                    patch.object(guest, 'platform', SimpleNamespace(machine=lambda: 'x86_64')), \
                    patch.object(guest, 'os', SimpleNamespace(getresuid=lambda: (0, 0, 0),
                        getresgid=lambda: (0, 0, 0), stat=lambda path: SimpleNamespace(st_ino=1))), \
                    patch.object(Path, 'read_text', return_value='0 0 4294967295\n'), \
                    patch.object(guest, 'CHECKOUT', HERE.parents[2]), \
                    patch.object(guest, 'read_owned_file', return_value=api.encoded(value)), \
                    patch.object(guest.api, 'execution_timeouts', side_effect=ValueError('test stopped at timeout selection')) as selected, \
                    patch('builtins.print') as printed:
                self.assertEqual(guest.run(), 2)
            selected.assert_called_once_with(initial_macho=True, retained_memory=True,
                ordinary_replacement=True, ordinary_replacement_closed_stderr=closed_stderr,
                ordinary_inverse_lifetime=inverse, ordinary_replacement_refusal=refusal,
                ordinary_returning_exec=returning)
            result = json.loads(printed.call_args.args[0])
            self.assertEqual(result['error'], 'ValueError: test stopped at timeout selection')
            self.assertFalse(result['native_launched'])
            self.assertFalse(result['runtime_admitted'])

    def test_returning_exec_uses_a_separate_five_case_timeout_budget(self):
        options = {'initial_macho': True, 'ordinary_replacement': True}
        ordinary = api.execution_timeouts(**options)
        selected = api.execution_timeouts(**options, ordinary_returning_exec=True)
        self.assertEqual(selected, {key: seconds + 240 for key, seconds in ordinary.items()})
        self.assertEqual(selected, api.execution_timeouts(**options, ordinary_replacement_refusal=True))
        self.assertEqual(api.execution_timeouts(**options, ordinary_returning_exec=False), ordinary)
        for changed in ({'ordinary_returning_exec': True},
                        {'initial_macho': True, 'ordinary_returning_exec': True},
                        *({**options, 'ordinary_returning_exec': invalid} for invalid in (None, 0, 1, 'return')),
                        *({**options, 'ordinary_returning_exec': True, other: True}
                          for other in ('ordinary_replacement_closed_stderr', 'ordinary_inverse_lifetime',
                                        'ordinary_replacement_refusal'))):
            with self.subTest(options=changed), self.assertRaises(ValueError): api.execution_timeouts(**changed)

    def test_namespace_timeout_is_validated_and_forwarded_without_global_changes(self):
        native = api.load('initial_namespace_timeout_control', HERE.parent / 'erofs-backing/native.py')
        # Exercise the real wrapper's wait forwarding with controlled namespace
        # primitives. This never opens or changes a real namespace.
        for options, expected in (({}, 95), ({'observation_seconds': 815}, 815),
                ({'observation_seconds': 1055, 'observation_limit_seconds': 1140}, 1055),
                ({'observation_seconds': 1295, 'observation_limit_seconds': 1380}, 1295)):
            with self.subTest(options=options), \
                 patch.object(native.os, 'open', return_value=11), \
                 patch.object(native.os, 'pidfd_open', side_effect=[12, 15]), \
                 patch.object(native.os, 'pipe', return_value=(13, 14)), \
                 patch.object(native.os, 'fork', return_value=12345), \
                 patch.object(native.os, 'close'), \
                 patch.object(native.os, 'waitpid', return_value=(12345, 0)), \
                 patch.object(native, 'LIBC', Mock(unshare=Mock(return_value=0), setns=Mock(return_value=0))), \
                 patch.object(native.select, 'select', side_effect=[([13], [], []), ([15], [], [])]) as select_call, \
                 patch.object(native.shared, 'receive', return_value={'status': 'completed'}):
                result = native.isolated(Path('/root/control'), {}, 1001, 1001, **options)
                self.assertIs(result['namespace_reaped'], True)
                self.assertEqual(select_call.call_args_list[0].args[-1], expected)
                self.assertEqual(select_call.call_args_list[1].args[-1], 10)
        for invalid in (None, True, False, 0, -1, 901, '95', 1.5):
            with self.subTest(invalid=invalid), \
                 patch.object(native.os, 'open', side_effect=AssertionError('must reject before native resources')), \
                 self.assertRaises(ValueError):
                native.isolated(Path('/root/control'), {}, 1001, 1001, observation_seconds=invalid)
        for options in ({'observation_seconds': 1141, 'observation_limit_seconds': 1140},
                        {'observation_limit_seconds': 1141}, {'observation_limit_seconds': True},
                        {'observation_limit_seconds': 0}, {'observation_limit_seconds': 1381},
                        {'observation_seconds': 1381, 'observation_limit_seconds': 1380}):
            with self.subTest(options=options), \
                 patch.object(native.os, 'open', side_effect=AssertionError('must reject before native resources')), \
                 self.assertRaises(ValueError):
                native.isolated(Path('/root/control'), {}, 1001, 1001, **options)

    def test_initial_macho_completion_needs_its_own_validated_fixture_result(self):
        value = contract(True, server_startup=True, initial_macho=True)
        proof = {'fixture-control': 'the initial validator must run'}
        native = dict(receipt(value), server_startup_joined=True,
            initial_macho_joined=True, macho_initial_execution_qualified=True,
            initial_macho_binding_sha256=api.sha256(api.encoded(value['initial_macho'])),
            authority={'server_startup': {'server-control': True}, 'initial_macho': proof,
                       'initial_macho_joined': True, 'macho_initial_execution_qualified': True})
        server, initial = Mock(), Mock()
        with patch.object(api, 'load', return_value=server), patch.object(api, 'initial_macho_fixture', return_value=initial):
            api.verify_native(native, value)
        server.validate_result.assert_called_once_with(native['authority']['server_startup'], value['server_startup'],
                                                     counted_read=False)
        initial.validate_result.assert_called_once_with(proof, value['initial_macho'])
        for field in ('initial_macho_joined', 'macho_initial_execution_qualified'):
            for changed in (None, False, 0, 1):
                altered = copy.deepcopy(native)
                if changed is None:
                    del altered[field]
                else:
                    altered[field] = changed
                with self.subTest(field=field, changed=changed), patch.object(api, 'load', return_value=server), \
                     self.assertRaises(ValueError):
                    api.verify_native(altered, value)
        with patch.object(api, 'load', return_value=server), self.assertRaises(ValueError):
            api.verify_native(dict(native, initial_macho_binding_sha256='0' * 64), value)
        for field in ('initial_macho_joined', 'macho_initial_execution_qualified'):
            altered = copy.deepcopy(native)
            altered['authority'][field] = False
            with self.subTest(namespace_field=field), patch.object(api, 'load', return_value=server), \
                 self.assertRaises(ValueError):
                api.verify_native(altered, value)
        initial.validate_result.side_effect = ValueError('incomplete initial cases')
        with patch.object(api, 'load', return_value=server), patch.object(api, 'initial_macho_fixture', return_value=initial), \
             self.assertRaises(ValueError):
            api.verify_native(native, value)

    def test_initial_macho_failed_or_unrequested_results_cannot_promote_execution(self):
        value = contract(True, server_startup=True, initial_macho=True)
        blocked = dict(receipt(value), status='blocked', server_startup_joined=False,
            initial_macho_joined=False, macho_initial_execution_qualified=False,
            initial_macho_binding_sha256=api.sha256(api.encoded(value['initial_macho'])),
            **{key: False for key in api.AUTHORITY_OUTCOMES})
        api.verify_native(blocked, value)
        for key in ('initial_macho_joined', 'macho_initial_execution_qualified'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.verify_native(dict(blocked, **{key: True}), value)
        old = contract(True)
        for extra in ({'initial_macho_joined': False}, {'macho_initial_execution_qualified': True},
                      {'initial_macho_binding_sha256': '0' * 64},
                      {'initial_macho': {}}, {'authority': {'initial_macho': {}}},
                      {'authority': {'macho_initial_execution_qualified': True}}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                api.verify_native(dict(receipt(old), **extra), old)

    def test_initial_macho_runtime_is_bound_to_the_copied_loader_dependencies(self):
        # This checks packaging/delegation only, with inert manifest bytes.
        # It does not synthesize a native execution or a valid core build.
        with tempfile.TemporaryDirectory(prefix='initial-runtime-contract-') as temporary:
            directory = Path(temporary)
            value = contract(True, server_startup=True, initial_macho=True)
            binding = value['initial_macho']
            manifest = {'format': 1, 'libraries': value['runtime_files'],
                        'ldd_output_sha256': {'mldr': 'f' * 64}}
            raw = api.encoded(manifest)
            (directory / 'native-runtime.json').write_bytes(raw)
            binding['native_runtime'] = {'bytes': len(raw), 'sha256': api.sha256(raw)}
            verifier = Mock()
            verifier.verify_payload.return_value = {'manifest-control': 'payload was checked'}
            with patch.object(api, 'initial_macho_api', return_value=verifier):
                self.assertEqual(api.initial_macho_runtime_matches(binding, directory, value['runtime_files']),
                                 verifier.verify_payload.return_value)
                verifier.verify_payload.assert_called_once_with(binding, directory)
                with self.assertRaises(ValueError):
                    api.initial_macho_runtime_matches(binding, directory, {})
                altered = copy.deepcopy(value['runtime_files'])
                altered['ld-linux-x86-64.so.2']['sha256'] = '0' * 64
                with self.assertRaises(ValueError):
                    api.initial_macho_runtime_matches(binding, directory, altered)
                (directory / 'native-runtime.json').write_bytes(raw + b' ')
                with self.assertRaises(ValueError):
                    api.initial_macho_runtime_matches(binding, directory, value['runtime_files'])

    def test_initial_macho_authority_reads_only_fixed_runtime_paths(self):
        value = contract(True, server_startup=True, initial_macho=True)
        binding = value['initial_macho']
        library = b'inert-native-library-control'
        libraries = {'ld-linux-x86-64.so.2': {'source_path': '/unavailable/host/path',
            'bytes': len(library), 'sha256': api.sha256(library)}}
        manifest = {'format': 1, 'libraries': libraries, 'ldd_output_sha256': {'mldr': 'f' * 64}}
        raw = api.encoded(manifest)
        binding['native_runtime'] = {'bytes': len(raw), 'sha256': api.sha256(raw)}
        directory = Path(api.INITIAL_MACHO_DIRECTORY)
        reads = []
        def reader(path, maximum):
            reads.append(path)
            if path == directory / 'native-runtime.json':
                return raw
            self.assertEqual(path, Path(api.RUNTIME_DIRECTORY) / 'ld-linux-x86-64.so.2')
            self.assertEqual(maximum, len(library))
            return library
        verifier = Mock()
        with patch.object(api, 'initial_macho_api', return_value=verifier):
            api.initial_macho_runtime_matches(binding, directory, reader=reader)
        self.assertEqual(reads, [directory / 'native-runtime.json',
                                 Path(api.RUNTIME_DIRECTORY) / 'ld-linux-x86-64.so.2'])

    def test_initial_server_build_rechecks_the_same_optional_source_profile(self):
        # Packaging controls use inert bytes and a controlled source collector.
        # Both the first validation and later stability check must select the
        # optional fixture closure; the default closure cannot substitute for it.
        with tempfile.TemporaryDirectory(prefix='initial-source-profile-') as temporary:
            work = Path(temporary)
            checkout = work / 'checkout'
            checkout.mkdir()
            directory = work / api.SERVER_PAYLOAD
            directory.mkdir()
            build_dir = work / 'server-startup-build/build'
            build_dir.mkdir(parents=True)
            value = contract(True, server_startup=True)
            build = server_payload(directory, value)
            # Use a different production membership to ensure the shared count
            # is derived from this receipt rather than a historical literal.
            build['production_sources'] = 41
            binding = value['server_startup']
            def artifact(path, raw):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
                return {'bytes': len(raw), 'sha256': api.sha256(raw)}
            project = {'src/native.cpp': {'bytes': 5, 'sha256': api.sha256(b'base\n')},
                       'tools/upstream-sudo/initial-macho/initial_macho_test.cpp':
                           {'bytes': 8, 'sha256': api.sha256(b'initial\n')}}
            sources = {'files': project, 'repositories': {
                '.': {'commit': binding['root_commit']},
                api.SERVER: {'commit': binding['server_commit']},
                'src/external/xnu': {'commit': 'd' * 40},
                'src/external/bootstrap_cmds': {'commit': binding['bootstrap_commit']}}}
            original = copy.deepcopy(sources)
            del original['files']['tools/upstream-sudo/initial-macho/initial_macho_test.cpp']
            generated = artifact(build_dir / 'generated/header.h', b'generated header\n')
            system_path = work / 'system-header.h'
            system = artifact(system_path, b'system header\n')
            targets = {}
            for kind, name in (('production', 'darlingserver'), ('fixture', 'server-startup-test')):
                targets[kind] = str(build_dir / name)
                artifact(build_dir / name, (directory / name).read_bytes())
            initial_bytes = b'\x7fELF-inert-initial-fixture-control'
            initial_built = artifact(build_dir / 'initial-macho-test', initial_bytes)
            initial_packaged = artifact(directory / 'initial-macho-test', initial_bytes)
            targets['initial_fixture'] = str(build_dir / 'initial-macho-test')
            link_proofs = {
                'native_deallocation_link': {'format': 1, 'mechanism': 'gnu-ld-wrap-free',
                                            'offline-recheck-model': True},
                'native_submission_link': {'format': 3, 'mechanism': 'gnu-ld-wrap-submission-rpc',
                                          'offline-recheck-model': True}}
            link_profiles = (
                ('native_deallocation_link', 'native-deallocation-link.json', 'native deallocation', 16 * 1024),
                ('native_submission_link', 'native-submission-link.json', 'native submission', 64 * 1024))
            projections = {name: artifact(build_dir / name, api.encoded(link_proofs[key]))
                           for key, name, _, _ in link_profiles}
            initial = {'fixture': {'built': initial_built, 'packaged': initial_packaged},
                'runtime': {'format': 1, 'libraries': value['runtime_files'],
                            'ldd_output_sha256': {'initial-macho-test': 'f' * 64}}, 'shared_sources': 40,
                **link_proofs}
            tools = {'control': 'fixed tools'}
            inventory = {'format': 1, 'sources': sources, 'binaries': build['binaries'],
                'runtime': json.loads((directory / 'runtime.json').read_bytes()), 'tools': tools,
                'compiled_project_inputs': project, 'generated_inputs': {'generated/header.h': generated, **projections},
                'system_inputs': {str(system_path): {**system, 'resolved_path': str(system_path)}},
                'configuration': {'commands': [['cmake']], 'target_summary': targets}, 'initial_macho': initial}
            build.update(source_digest=api.sha256(api.encoded(sources)), source_files=2,
                         compiled_project_inputs=2, generated_inputs=3, system_inputs=1,
                         build_inventory=artifact(directory / 'build-inventory.json', api.encoded(inventory)))
            server_receipt = artifact(directory / 'build-receipt.json', api.encoded(build))
            optional = {'format': 1, 'kind': 'actual-native-initial-macho-build',
                'root_commit': binding['root_commit'], 'server_commit': binding['server_commit'],
                'xnu_commit': 'd' * 40, 'fixture': initial['fixture'], 'server_build_receipt': server_receipt,
                'build_inventory': build['build_inventory'], 'shared_sources': 40,
                'native_only': True, 'macho_guest_executed': False}
            artifact(directory / 'initial-macho-receipt.json', api.encoded(optional))
            builder = Mock()
            builder.tool_inventory.return_value = tools
            builder.source_inventory.side_effect = lambda path, **options: \
                sources if options.get('initial_macho') is True else original
            for key, proof in link_proofs.items():
                getattr(builder, key).return_value = copy.deepcopy(proof)
            with patch.object(api, 'server_build_api', return_value=builder):
                expected = api.verify_server_build(checkout, work, sources, initial_macho=True)
                self.assertEqual(api.verify_server_build(checkout, work, sources, expected,
                                                        initial_macho=True), expected)
                for key, _, _, _ in link_profiles:
                    options = {'shared_objects': True} if key == 'native_submission_link' else {}
                    self.assertEqual([call.kwargs for call in getattr(builder, key).call_args_list],
                                     [options, options])
                    self.assertEqual([call.args for call in getattr(builder, key).call_args_list],
                        [(checkout, build_dir, Path(targets['production']), Path(targets['initial_fixture']))] * 2)
                for key, _, label, _ in link_profiles:
                    inspect = getattr(builder, key)
                    inspect.return_value = {**link_proofs[key], 'changed-output': True}
                    with self.subTest(link=key), self.assertRaisesRegex(ValueError, label + ' link'):
                        api.verify_server_build(checkout, work, sources, expected, initial_macho=True)
                    inspect.return_value = copy.deepcopy(link_proofs[key])
                    inspect.side_effect = RuntimeError('controlled ' + label + ' route refusal')
                    with self.subTest(link=key), self.assertRaisesRegex(ValueError, 'controlled ' + label + ' route refusal'):
                        api.verify_server_build(checkout, work, sources, expected, initial_macho=True)
                    inspect.side_effect = None
                # Even freshly rehashed inventory/receipts cannot omit the
                # current adapter's proof; history is read by recovery instead.
                files = ('build-inventory.json', 'build-receipt.json', 'initial-macho-receipt.json')
                saved = {name: (directory / name).read_bytes() for name in files}
                def replace_receipts():
                    changed_inventory = artifact(directory / files[0], api.encoded(inventory))
                    changed_build = dict(build, build_inventory=changed_inventory,
                                         generated_inputs=len(inventory['generated_inputs']))
                    changed_receipt = artifact(directory / files[1], api.encoded(changed_build))
                    artifact(directory / files[2], api.encoded(dict(optional,
                        build_inventory=changed_inventory, server_build_receipt=changed_receipt)))
                for key, name, label, maximum in link_profiles:
                    proof, inspect = link_proofs[key], getattr(builder, key)
                    del initial[key]
                    replace_receipts()
                    with self.subTest(link=key), self.assertRaisesRegex(ValueError, 'optional native fixture inventory differs'):
                        api.verify_server_build(checkout, work, sources, initial_macho=True)
                    initial[key] = proof
                    # Each durable projection must bind the same bounded proof
                    # even when every enclosing receipt and file hash is fresh.
                    for mode in ('missing', 'foreign', 'oversized'):
                        if mode == 'missing':
                            del inventory['generated_inputs'][name]
                        else:
                            other = {**proof, 'model_padding': 'x' * maximum} if mode == 'oversized' else \
                                {**proof, 'foreign-projection': True}
                            inventory['generated_inputs'][name] = artifact(build_dir / name, api.encoded(other))
                            if mode == 'oversized':
                                initial[key] = other
                                inspect.return_value = copy.deepcopy(other)
                        replace_receipts()
                        with self.subTest(link=key, projection=mode), \
                                self.assertRaisesRegex(ValueError, label + ' link projection'):
                            api.verify_server_build(checkout, work, sources, initial_macho=True)
                        initial[key] = proof
                        inspect.return_value = copy.deepcopy(proof)
                        inventory['generated_inputs'][name] = projections[name]
                        (build_dir / name).write_bytes(api.encoded(proof))
                for name, raw in saved.items(): (directory / name).write_bytes(raw)
                (build_dir / 'initial-macho-test').write_bytes(initial_bytes + b'changed')
                with self.assertRaisesRegex(ValueError, 'built initial Mach-O fixture changed'):
                    api.verify_server_build(checkout, work, sources, expected, initial_macho=True)
                (build_dir / 'initial-macho-test').write_bytes(initial_bytes)
                altered = dict(optional, server_build_receipt={'bytes': 1, 'sha256': '0' * 64})
                (directory / 'initial-macho-receipt.json').write_bytes(api.encoded(altered))
                with self.assertRaisesRegex(ValueError, 'not linked'):
                    api.verify_server_build(checkout, work, sources, expected, initial_macho=True)
                (directory / 'initial-macho-receipt.json').write_bytes(api.encoded(optional))
                with self.assertRaises(ValueError):
                    api.verify_server_build(checkout, work, sources, expected)
                builder.source_inventory.return_value = original
                builder.source_inventory.side_effect = None
                with self.assertRaises(ValueError):
                    api.verify_server_build(checkout, work, sources, expected, initial_macho=True)
            self.assertEqual(builder.source_inventory.call_args_list[0].kwargs, {'initial_macho': True})
            self.assertEqual(builder.source_inventory.call_args_list[1].kwargs, {'initial_macho': True})
            self.assertEqual(builder.source_inventory.call_args_list[-2].kwargs, {})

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

    def test_server_runtime_identifies_missing_or_changed_library_in_shared_package(self):
        with tempfile.TemporaryDirectory(prefix='server-runtime-contract-') as temporary:
            directory = Path(temporary)
            value = contract(True, server_startup=True)
            name = 'libxml2.so.16'
            value['runtime_files'][name] = {'source_path': '/usr/lib/' + name,
                                            'bytes': 123, 'sha256': '3' * 64}
            server_payload(directory, value)
            binding = value['server_startup']
            runtime = copy.deepcopy(value['runtime_files'])
            runtime['libextra.so'] = {'source_path': '/usr/lib/libextra.so',
                                      'bytes': 456, 'sha256': '4' * 64}
            api.server_runtime_matches(binding, directory, runtime)
            for field in ('missing', 'bytes', 'sha256', 'source_path'):
                with self.subTest(field=field):
                    altered = copy.deepcopy(runtime)
                    if field == 'missing':
                        del altered[name]
                    else:
                        altered[name][field] = runtime['libextra.so'][field]
                    with self.assertRaisesRegex(ValueError, re.escape(name)):
                        api.server_runtime_matches(binding, directory, altered)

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
        verifier.validate_result.assert_called_once_with(proof, value['server_startup'], counted_read=False)

    def test_retained_memory_profile_requires_the_bound_counted_server_result(self):
        server_controls = api.load('composefs_counted_server_contract', HERE / 'test-server-contract.py')
        value = contract(True, server_startup=True, initial_macho=True, retained_memory=True)
        proof = server_controls.model(counted_read=True)
        value['server_startup'] = server_controls.binding_model(proof['build'])
        native = dict(receipt(value), server_startup_joined=True,
            initial_macho_joined=True, macho_initial_execution_qualified=True,
            initial_macho_binding_sha256=api.sha256(api.encoded(value['initial_macho'])),
            authority={'server_startup': proof, 'initial_macho': {'modeled': True},
                       'initial_macho_joined': True, 'macho_initial_execution_qualified': True})
        # The real Server verifier must join the source-bound profile to its
        # actual invocation and counted result. Only the unrelated initial
        # Mach-O fixture validation is stubbed in this offline control.
        with patch.object(api, 'initial_macho_fixture', return_value=Mock()):
            api.verify_native(native, value)
            for change in ('default-server', 'missing-counts', 'changed-cursor'):
                changed = copy.deepcopy(native)
                server = changed['authority']['server_startup']
                if change == 'default-server':
                    changed['authority']['server_startup'] = server_controls.model()
                elif change == 'missing-counts':
                    del server['observations']['counted_read_delivery']
                else:
                    server['observations']['counted_read_delivery']['short_offset'] = 22
                with self.subTest(change=change), self.assertRaises(ValueError):
                    api.verify_native(changed, value)

    def test_guest_preserves_native_failure_without_promoting_counted_completion(self):
        server_controls = api.load('composefs_guest_failure_server_contract', HERE / 'test-server-contract.py')
        value = contract(True, server_startup=True, initial_macho=True, retained_memory=True)
        proof = server_controls.model(counted_read=True)
        value['server_startup'] = server_controls.binding_model(proof['build'])
        counted = proof['observations']['counted_read_delivery']
        cause = b'FAIL actual Server observer: Blocking work provenance has a different originating thread (errno=22)\n'
        for case in ('failed', 'blocked', 'failed-after-server', 'failed-with-join',
                     'completed-without-join', 'completed-with-changed-counts', 'completed'):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temporary:
                work = Path(temporary)
                (work / 'guest').mkdir()
                (work / 'guest-input.json').write_bytes(api.encoded(value))
                complete = case.startswith('completed')
                status = 'completed' if complete else ('blocked' if case == 'blocked' else 'failed')
                stderr = b'!' + '\u20ac'.encode() * 1000 if case == 'blocked' else b'x' * 10000 if case == 'failed-with-join' else cause
                stderr_capture = {'bytes': len(stderr), 'sha256': api.sha256(stderr),
                    'text': stderr[:8192].decode('utf-8', 'replace'), 'truncated': len(stderr) > 8192}
                native = dict(receipt(value), status=status, server_startup_joined=complete,
                    initial_macho_joined=complete, macho_initial_execution_qualified=complete,
                    initial_macho_binding_sha256=api.sha256(api.encoded(value['initial_macho'])),
                    **{key: complete for key in api.AUTHORITY_OUTCOMES},
                    authority={'status': status, 'startup': {'status': 'completed'},
                        'server_startup': {'status': status, 'error': 'controlled Server fixture failure',
                            'actor_diagnostics': {'stderr': stderr_capture}}})
                if complete or case == 'failed-after-server':
                    native['authority']['server_startup'] = copy.deepcopy(proof)
                if complete:
                    native['authority'].update(initial_macho={'modeled': True},
                        initial_macho_joined=True, macho_initial_execution_qualified=True)
                else:
                    native['error'] = 'controlled native failure'
                    native['authority']['error'] = 'controlled authority failure'
                report = {key: copy.deepcopy(value[key]) for key in ('nonce', 'root_commit',
                    'source_digest', 'actor_uid', 'actor_gid', 'probe_sha256', 'probe_runtime_sha256',
                    'payload_sha256', 'runtime_files', 'build', 'mode', 'authority',
                    'mount_helper_sha256', 'server_startup', 'initial_macho', 'retained_memory')}
                report.update(format=1, kind='darling-composefs-linux-vm-result', status=status,
                    input_sha256=api.file_digest(work / 'guest-input.json'), native_status=status,
                    native_exit_code=0 if complete else 2, server_startup_joined=complete,
                    initial_macho_joined=complete, macho_initial_execution_qualified=complete,
                    kernel={**value['kernel'], 'observed_uname': {'release': api.RELEASE}},
                    **api.UNQUALIFIED, **{key: complete for key in api.AUTHORITY_OUTCOMES})
                report.update({key: True for key in ('native_launched', 'native_process_reaped',
                    'source_stable', 'tools_stable', 'kernel_artifacts_stable', 'runtime_stable',
                    'mount_helper_stable', 'authority_source_stable', 'consumer_stable',
                    'server_startup_stable', 'initial_macho_stable', 'retained_memory_anonymous_qualified')})
                report['retained_memory_probe'] = retained_memory_result(value, report['input_sha256'])
                if case in ('failed-with-join', 'completed-with-changed-counts', 'completed'):
                    report.update(counted_read_fixture_joined=True, counted_read_delivery=copy.deepcopy(counted))
                if case == 'completed-with-changed-counts':
                    report['counted_read_delivery']['short_offset'] = 22
                sources = api.encoded(api.source_receipt(value['source_files'], value['authority']))
                files = {'native.json': api.encoded(native), 'native.stderr': b'',
                    'sources-before.json': sources, 'sources-after.json': sources,
                    'tools-before.json': b'[]\n', 'tools-after.json': b'[]\n'}
                report.update(native_stdout_sha256=api.sha256(files['native.json']),
                              native_stderr_sha256=api.sha256(files['native.stderr']))
                files['guest-report.json'] = api.encoded(report)
                self.assertEqual(set(files), set(api.shared.GUEST_FILES))
                for name, raw in files.items():
                    (work / 'guest' / name).write_bytes(raw)
                transport = {'files': {name: {'status': 'extracted', 'sha256': api.sha256(raw)}
                                       for name, raw in files.items()}}
                observation = {'native_launched': False, **api.UNQUALIFIED}
                # Exercise actual guest/native/Server validators. Only the
                # unrelated initial-image fixture is modeled in this control.
                with patch.object(api, 'initial_macho_fixture', return_value=Mock()):
                    if case in ('failed-with-join', 'completed-without-join', 'completed-with-changed-counts'):
                        expected = ('incomplete native run supplied guest counted-read completion'
                                    if case == 'failed-with-join' else 'guest counted-read result is absent or differs')
                        with self.assertRaisesRegex(ValueError, expected):
                            api.verify_guest(work, value, transport, observation)
                    else:
                        returned_guest, returned_native = api.verify_guest(work, value, transport, observation)
                        self.assertEqual(returned_guest, report)
                        self.assertEqual(returned_native, native)
                        self.assertEqual(returned_native['status'], status)
                self.assertTrue(observation['native_launched'])
                self.assertEqual(observation['native_status'], status)
                self.assertTrue(all(observation[key] is False for key in api.UNQUALIFIED))
                if not complete:
                    self.assertEqual(observation['native_failure']['status'], status)
                    self.assertEqual(observation['native_failure']['error'], native['error'])
                    self.assertEqual(observation['native_failure']['server_startup_error'],
                                     native['authority']['server_startup'].get('error'))
                    projected = observation['native_failure']['server_startup_actor_stderr']
                    if case == 'failed-after-server':
                        self.assertIsNone(projected)
                    else:
                        self.assertEqual(set(projected), {'bytes', 'sha256', 'text', 'truncated'})
                        self.assertEqual((projected['bytes'], projected['sha256']), (len(stderr), api.sha256(stderr)))
                        expected_text = '!' + '\u20ac' * 682 if case == 'blocked' else 'x' * 2048 if case == 'failed-with-join' else cause.decode()
                        self.assertEqual(projected['text'], expected_text)
                        self.assertLessEqual(len(projected['text'].encode('utf-8')), 2048)
                        self.assertIs(projected['truncated'], case in ('blocked', 'failed-with-join'))
                if case == 'completed':
                    self.assertIs(observation['counted_read_fixture_joined'], True)
                    self.assertEqual(observation['counted_read_delivery'], counted)
                else:
                    self.assertNotIn('counted_read_fixture_joined', observation)
                    self.assertNotIn('counted_read_delivery', observation)
                for name, raw in files.items():
                    self.assertEqual((work / 'guest' / name).read_bytes(), raw)
        self.assertIsNone(api.bounded_actor_stderr({**stderr_capture, 'bytes': True}))

    def test_openssl_static_closure_preserves_named_archive_order_and_repeats(self):
        # Ubuntu 26.04 libcrypto.pc uses GNU's named static archive form; the
        # pinned pkg-config crate's rustc-link-arg for it is not transitive.
        # https://lists.ubuntu.com/archives/foundations-bugs/2026-August/551051.html
        raw = (b'-L/usr/lib/x86_64-linux-gnu -lssl -lz -lcrypto '
               b'-l:libjitterentropy.a -lz -lzstd -ldl -pthread\n')
        self.assertEqual(api.openssl_link_arguments(raw), [
            '-L', 'native=/usr/lib/x86_64-linux-gnu',
            '-l', 'static=ssl', '-l', 'static=z',
            '-l', 'static=crypto', '-l', 'static=jitterentropy',
            '-l', 'static=z', '-l', 'static=zstd',
            '-l', 'static=dl', '-l', 'static=pthread'])
        self.assertEqual(api.openssl_link_arguments(
            b'-lssl -lz -lzstd -ldl -pthread -lcrypto -lz -lzstd -ldl -pthread\n'),
            [arg for name in ('ssl', 'z', 'zstd', 'dl', 'pthread',
                              'crypto', 'z', 'zstd', 'dl', 'pthread')
             for arg in ('-l', 'static=' + name)])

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
