#!/usr/bin/env python3
"""Offline controls for actual-Server evidence; modeled records execute nothing.

The synthetic acceptance model only tests the verifier's shape and joins. It
cannot qualify Server startup, native mounting, launchd, or a Darwin guest.
"""
import copy
import errno
import importlib.util
from pathlib import Path
import shutil
import signal
import tempfile
import unittest
from unittest.mock import patch


HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


api = load('composefs_server_contract', HERE / 'server.py')
selector_controls = load('composefs_server_selector_model', HERE / 'test-startup-contract.py')


def build_model():
    receipt = {'format': 1, 'kind': 'actual-native-server-build',
        'root_commit': '1' * 40, 'server_commit': '2' * 40, 'bootstrap_commit': '3' * 40,
        'source_digest': '4' * 64, 'build_inventory': {'bytes': 4096, 'sha256': '5' * 64},
        'runtime_manifest': {'bytes': 512, 'sha256': '6' * 64},
        'binaries': {name: {'built': {'bytes': 2 * 1024**2, 'sha256': '7' * 64},
                            'packaged': {'bytes': 1024**2, 'sha256': '8' * 64}}
                     for name in ('darlingserver', 'server-startup-test')},
        'source_files': 100, 'compiled_project_inputs': 80, 'generated_inputs': 10,
        'system_inputs': 20, 'production_sources': 40, 'elapsed_seconds': 1.0,
        'stubs': False, 'runtime_executed': False, 'darwin_guest_qualified': False,
        'launchd_qualified': False}
    return {'receipt': receipt, 'receipt_file': api.reference(api.encoded(receipt)),
            'fixture_binary': copy.deepcopy(receipt['binaries']['server-startup-test']['packaged'])}


def binding_model(build):
    receipt = build['receipt']
    binding = {key: receipt[key] for key in ('root_commit', 'server_commit', 'bootstrap_commit',
        'source_digest', 'build_inventory', 'runtime_manifest')}
    binding.update(format=1, build_receipt=build['receipt_file'],
                   binaries={name: row['packaged'] for name, row in receipt['binaries'].items()})
    return copy.deepcopy(binding)


def model(*, counted_read=False):
    """A deliberately invented record, never a replacement for a VM receipt."""
    selected = 'a' * 64
    root = '/root/darling-image-control-server-normal'
    installed = root + '/installed'
    lower = {'path': root + '/legacy-lower', 'identity': [10, 21],
             'uid': 0, 'gid': 0, 'mode': 0o700, 'entries': []}
    initial = {'phase': 'instance', 'host_pid': 40, 'launchd_pid': 41, 'native_client_pid': 41,
               'protocol_fds': [4], 'child_control_fd': 5, 'startup_directory_fds': [5, 6]}
    ready = {key: True for key in ('ready', 'native_transition', 'startup_owner',
        'typed_handoff_completed', 'startup_owner_consumed', 'startup_coordinator_joined',
        'installed_selector_joined', 'selector_invoked', 'strict_helper_policy_enforced',
        'launchd_waiting', 'single_native_thread_before_owner', 'prefix_writable_overlay',
        'namespace_reservation_held')}
    ready.update(phase='server-ready', source_mode='composefs', dumpable=0, retained_descriptors=1,
        prefix_native_uid=1001, prefix_native_gid=1001, prefix_native_mode=0o700,
        host_pid=40, launchd_pid=41, native_client_pid=41, root_fd=3, root_fds=[3], protocol_fds=[4],
        startup_directory_fds=[5, 6], child_guard_fds=[7], startup_process_fds=[8],
        namespace_reservation_fds=[13], server_fds=[9, 10, 11, 12])
    credentials = {'uids': [1001] * 4, 'gids': [1001] * 4, 'groups': [1001],
        'no_new_privileges': 1, 'capabilities': {'effective': 0, 'permitted': 0, 'inheritable': 0,
                                               'ambient': 0, 'bounding': 0}}
    owner = {key: True for key in ('namespace_unchanged', 'initial_process_lifetime_retained',
        'legacy_directories_separate_from_private_image', 'client_has_no_backing_descriptor',
        'legacy_prefix_has_no_private_payload', 'namespace_reservation_exclusive')}
    owner.update(independent_credentials=copy.deepcopy(credentials), client_credentials=copy.deepcopy(credentials),
        prefix={'uid': 1001, 'gid': 1001, 'mode': 0o700, 'socket_mode': 0o600},
        pidfd_processes={'7': 41, '8': 41}, legacy_lower_identity=list(lower['identity']),
        descriptors={'descriptors': list(range(14)), 'targets': {'5': lower['path'], '9': 'socket:[100]',
            '10': 'anon_inode:[eventfd]', '11': 'anon_inode:[eventpoll]', '12': 'anon_inode:[timerfd]',
            '13': 'mnt:[4026531840]'}},
        same_uid_sibling={'observations': {'denials': {name: errno.EACCES for name in
            ('direct_tree', 'direct_payload', 'broker_root_fd', 'broker_proc_root')}}})
    value = {'kind': 'darling-composefs-actual-native-server', 'name': 'server-normal', 'status': 'completed',
        'server_startup_joined': True, **api.QUALIFICATIONS,
        **{key: True for key in ('all_children_reaped', 'namespace_retired', 'root_fixture_removed',
            'prefix_fixture_removed', 'outside_mountpoint_empty', 'outer_mounts_unchanged',
            'executables_unchanged', 'supervisor_teardown_observed', 'legacy_lower_unchanged')},
        'build': build_model(), 'initial': initial, 'ready': ready, 'owner': owner,
        'legacy_lower': lower,
        'observations': {**{key: True for key in api.OBSERVATIONS},
                         **{key: False for key in api.FINAL_FALSE}, 'checks': 40, 'client_status': 0,
                         'readonly_transport': {**api.READONLY_PROTOCOL,
                             **{key: True for key in api.READONLY_OBSERVATIONS},
                             **{key: False for key in api.READONLY_UNQUALIFIED},
                             'regular_stat': {
                                 'selection_format': 2, 'source': 'backing-observation',
                                 'present': 31, 'device': 301, 'inode': 2, 'links': 1,
                                 'size': 42,
                                 'blocks512': 1, 'block_size': 4096, 'uid': 999, 'gid': 888,
                                 'permissions': 0, 'flags': 0, 'generation': 57,
                                 'access': {'seconds': 1, 'nanoseconds': 2},
                                 'modification': {'seconds': 3, 'nanoseconds': 4},
                                 'change': {'seconds': 5, 'nanoseconds': 6},
                                 'birth': {'seconds': 0, 'nanoseconds': 0}}}},
        'fixture': {'path': root}, 'selector': selector_controls.model_selector('server-normal'),
        'independently_selected_digest': selected, 'installed_helper_sha256': 'f' * 64,
        'build_images': {'images': {'a': {'digest': selected}, 'b': {'digest': 'b' * 64}}},
        'command': ['/modeled-loader', '--library-path', '/modeled-runtime', '/modeled-fixture', '--installed',
            installed + '/generation', 'a' * 32, 'b' * 64, installed + '/image', selected,
            installed + '/mount', '1001', '1001', installed, lower['path'], '/modeled-prefix'],
        'terminal': {'returncode': -signal.SIGKILL, 'parent_reaped': True, 'terminal_stdout_empty': True,
                     'stdout_records': 3, 'launchd': {'pid': 41, 'reaped': True,
                         'adopted_by_observer': False, 'returncode': None}},
        'prefix_cleanup': {'exact_root_retired': True}}
    for name, retained in (('live_gc', True), ('retired_gc', False)):
        lock = {'digest': selected, 'locked': retained}
        value[name] = {'selected_unique_retained': retained, 'selected_image_retained': retained,
            'remaining_generation_preserved': True, 'observer_outside_instance': True,
            'image_lock': lock, 'lock_observations': [copy.deepcopy(lock)]}
    if counted_read:
        value['command'].append('--counted-read-fixture')
        value['observations']['counted_read_delivery'] = {
            'format': 1, 'scope': 'fixture-anonymous',
            **{key: True for key in api.COUNTED_READ_OBSERVATIONS},
            **{key: False for key in api.COUNTED_READ_UNQUALIFIED},
            'full_requested': 6, 'full_delivered': 6, 'full_offset': 6,
            'short_requested': 16, 'short_delivered': 8, 'short_offset': 14,
            'zero_delivered': 0, 'zero_offset': 14,
            'fault_errno': errno.EFAULT, 'fault_offset': 14,
            'eof_delivered': 0, 'eof_offset': 42, 'source_size': 42}
    return value


class ActualServerEvidence(unittest.TestCase):
    def test_selected_counted_mode_reaches_the_actual_server_launch(self):
        # Execute the real command-construction path and stop at Actor before
        # launching anything. Installation preparation and ownership changes
        # are modeled; no native identity or mount operation is performed.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binary = b'\x7fELF-inert-counted-control'
            build = build_model()['receipt']
            build['binaries']['server-startup-test']['packaged'] = api.reference(binary)
            executable, receipt = root / 'fixture', root / 'build.json'
            executable.write_bytes(binary)
            receipt.write_bytes(api.encoded(build))
            make_directory = tempfile.mkdtemp
            inputs = {'image': {'digest': 'a' * 64},
                'selection': {'generation_id': 'b' * 32, 'manifest_sha256': 'c' * 64},
                'built': {}, 'parts': {}, 'selector': {}, 'helper_sha256': 'd' * 64,
                **{name: root / name for name in ('generation', 'image_path', 'target', 'installed')}}
            for selected in (False, True):
                supplied = {'fixture': str(executable), 'fixture_sha256': api.sha256(binary),
                    'receipt': str(receipt), 'receipt_sha256': api.sha256(receipt.read_bytes())}
                if selected:
                    supplied['counted_read_fixture'] = True
                fixture = {'server_startup': supplied, 'probe': root / 'unused-probe',
                    'runtime': {'loader': '/modeled-loader', 'library_path': '/modeled-runtime'}}
                with self.subTest(selected=selected), \
                        patch.object(api.tempfile, 'mkdtemp',
                            side_effect=lambda **kwargs: make_directory(prefix=kwargs['prefix'], dir=directory)), \
                        patch.object(api.os, 'fchown'), \
                        patch.object(api.startup, 'installation_fixture', return_value=copy.deepcopy(inputs)), \
                        patch.object(api.startup, 'Actor', side_effect=ValueError('test stopped at launch')) as launch, \
                        patch.object(api, 'cleanup_prefix', side_effect=lambda path, *args: shutil.rmtree(path)), \
                        patch.object(api.native, 'cleanup', side_effect=lambda path, *args: shutil.rmtree(path)):
                    result = api.run_case(Path('/root/modeled-input'), fixture, 1001, 1001)
                self.assertEqual(result['error'], 'ValueError: test stopped at launch')
                launch.assert_called_once()
                command = launch.call_args.args[0]
                self.assertEqual(command, result['command'])
                self.assertEqual(command.count('--counted-read-fixture'), int(selected))
                self.assertEqual(len(command), 16 + int(selected))
                self.assertEqual(command[-1], '--counted-read-fixture' if selected else
                                 str(Path(result['prefix_fixture']['path']) / 'mount'))
                self.assertFalse(result['server_startup_joined'])

    def test_counted_read_requires_its_selected_invocation_and_complete_bounded_evidence(self):
        api.validate_result(model())
        api.validate_result(model(counted_read=True), counted_read=True)
        for selected, supplied in ((False, True), (True, False)):
            with self.subTest(selected=selected, supplied=supplied), self.assertRaises(ValueError):
                api.validate_result(model(counted_read=supplied), counted_read=selected)
        for change in ('omitted-flag', 'duplicate-flag', 'misplaced-flag', 'missing-evidence'):
            value = model(counted_read=True)
            if change == 'omitted-flag':
                value['command'].pop()
            elif change == 'duplicate-flag':
                value['command'].append('--counted-read-fixture')
            elif change == 'misplaced-flag':
                value['command'].insert(0, value['command'].pop())
            else:
                del value['observations']['counted_read_delivery']
            with self.subTest(change=change), self.assertRaises(ValueError):
                api.validate_result(value, counted_read=True)

    def test_counted_read_counts_cursor_and_source_extent_must_agree(self):
        proof = model(counted_read=True)['observations']['counted_read_delivery']
        for key, number in proof.items():
            if type(number) is not int:
                continue
            for replacement in (None, True, number + 1):
                value = model(counted_read=True)
                value['observations']['counted_read_delivery'][key] = replacement
                with self.subTest(key=key, replacement=replacement), self.assertRaises(ValueError):
                    api.validate_result(value, counted_read=True)
        value = model(counted_read=True)
        value['observations']['readonly_transport']['regular_stat']['size'] += 1
        with self.assertRaises(ValueError):
            api.validate_result(value, counted_read=True)

    def test_counted_read_cannot_promote_general_scope_or_skip_controls(self):
        for fields, replacements in ((api.COUNTED_READ_OBSERVATIONS, (None, False, 1)),
                                    (api.COUNTED_READ_UNQUALIFIED, (None, True, 0))):
            for key in fields:
                for replacement in replacements:
                    value = model(counted_read=True)
                    value['observations']['counted_read_delivery'][key] = replacement
                    with self.subTest(key=key, replacement=replacement), self.assertRaises(ValueError):
                        api.validate_result(value, counted_read=True)
        for key, replacement in (('scope', 'general'), ('extra', True)):
            value = model(counted_read=True)
            value['observations']['counted_read_delivery'][key] = replacement
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.validate_result(value, counted_read=True)

    def test_readonly_transport_cannot_be_missing_or_partially_observed(self):
        for replacement in (None, {}, False):
            value = model()
            value['observations']['readonly_transport'] = replacement
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                api.validate_result(value)
        for key in api.READONLY_OBSERVATIONS:
            for replacement in (None, False, 1):
                value = model()
                value['observations']['readonly_transport'][key] = replacement
                with self.subTest(key=key, replacement=replacement), self.assertRaises(ValueError):
                    api.validate_result(value)

    def test_readonly_protocol_bounds_and_version_are_exact(self):
        for key in api.READONLY_PROTOCOL:
            for replacement in (None, True, api.READONLY_PROTOCOL[key] + 1):
                value = model()
                value['observations']['readonly_transport'][key] = replacement
                with self.subTest(key=key, replacement=replacement), self.assertRaises(ValueError):
                    api.validate_result(value)
        value = model()
        value['observations']['readonly_transport']['invented'] = True
        with self.assertRaises(ValueError):
            api.validate_result(value)

    def test_authenticated_regular_stat_is_bound_to_format2_selection(self):
        mutations = (
            ('selection_format', 1), ('source', 'native-stat'), ('present', 0),
            ('device', 302), ('inode', 0), ('links', 2), ('size', 0),
            ('blocks512', -1), ('block_size', 0), ('uid', 1001), ('gid', 1001),
            ('permissions', 0o644), ('flags', 1), ('generation', 58))
        for key, replacement in mutations:
            value = model()
            value['observations']['readonly_transport']['regular_stat'][key] = replacement
            with self.subTest(key=key, replacement=replacement), self.assertRaises(ValueError):
                api.validate_result(value)
        for name in ('access', 'modification', 'change', 'birth'):
            value = model()
            value['observations']['readonly_transport']['regular_stat'][name]['nanoseconds'] = 1000000000
            with self.subTest(timestamp=name), self.assertRaises(ValueError):
                api.validate_result(value)
        value = model()
        value['observations']['readonly_transport']['regular_stat']['present'] = 63
        api.validate_result(value)
        value = model()
        value['observations']['readonly_transport']['regular_stat']['birth']['seconds'] = 1
        with self.assertRaises(ValueError):
            api.validate_result(value)

    def test_regular_stat_record_shape_is_exact(self):
        for replacement in (None, {}, False):
            value = model()
            value['observations']['readonly_transport']['regular_stat'] = replacement
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                api.validate_result(value)
        value = model()
        value['observations']['readonly_transport']['regular_stat']['unexpected'] = True
        with self.assertRaises(ValueError):
            api.validate_result(value)

    def test_native_transport_does_not_qualify_public_guest_io(self):
        for key in api.READONLY_UNQUALIFIED:
            for replacement in (None, True, 0):
                value = model()
                value['observations']['readonly_transport'][key] = replacement
                with self.subTest(key=key, replacement=replacement), self.assertRaises(ValueError):
                    api.validate_result(value)

    def test_complete_synthetic_model_only_checks_the_verifier(self):
        value = model()
        api.validate_result(value, binding_model(value['build']))
        self.assertTrue(all(value[key] is False for key in api.QUALIFICATIONS))
        self.assertLess(len(api.encoded(value)), api.MAX_RESULT)

    def test_every_native_runtime_observation_is_required(self):
        for key in api.OBSERVATIONS:
            for replacement in (None, False, 1):
                value = model()
                value['observations'][key] = replacement
                with self.subTest(key=key, replacement=replacement), self.assertRaises(ValueError):
                    api.validate_result(value)

    def test_qualification_cannot_be_promoted_or_replaced_by_integer_booleans(self):
        for section, fields in ((None, api.QUALIFICATIONS), ('observations', api.FINAL_FALSE)):
            for key in fields:
                for replacement in (True, 0, None):
                    value = model()
                    (value if section is None else value[section])[key] = replacement
                    with self.subTest(section=section, key=key, replacement=replacement), self.assertRaises(ValueError):
                        api.validate_result(value)

    def test_coherent_substituted_build_cannot_match_the_host_binding(self):
        for key in ('root_commit', 'server_commit', 'bootstrap_commit', 'source_digest',
                    'build_inventory', 'runtime_manifest', 'production', 'fixture'):
            value = model()
            binding = binding_model(value['build'])
            receipt = value['build']['receipt']
            if key in ('build_inventory', 'runtime_manifest'):
                receipt[key]['sha256'] = '0' * 64
            elif key in ('production', 'fixture'):
                name = 'darlingserver' if key == 'production' else 'server-startup-test'
                receipt['binaries'][name]['packaged']['sha256'] = '0' * 64
                value['build']['fixture_binary'] = copy.deepcopy(receipt['binaries']['server-startup-test']['packaged'])
            else:
                receipt[key] = '0' * (64 if key == 'source_digest' else 40)
            value['build']['receipt_file'] = api.reference(api.encoded(receipt))
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.validate_result(value, binding)

    def test_build_keeps_large_original_and_bounded_packaged_stages_distinct(self):
        build = build_model()
        build['receipt']['binaries']['darlingserver']['built']['bytes'] = 64 * 1024**2
        build['receipt_file'] = api.reference(api.encoded(build['receipt']))
        api.validate_build(build, binding_model(build))
        for stage, limit in (('built', 256 * 1024**2), ('packaged', 32 * 1024**2)):
            altered = copy.deepcopy(build)
            altered['receipt']['binaries']['darlingserver'][stage]['bytes'] = limit + 1
            altered['receipt_file'] = api.reference(api.encoded(altered['receipt']))
            with self.subTest(stage=stage), self.assertRaises(ValueError):
                api.validate_build(altered)

    def test_original_child_pidfd_and_native_process_must_agree(self):
        for section, key, replacement in (
                ('initial', 'native_client_pid', 42), ('initial', 'launchd_pid', 42),
                ('ready', 'native_client_pid', 42), ('ready', 'host_pid', 41),
                ('ready', 'startup_process_fds', []), ('ready', 'child_guard_fds', [8]),
                ('owner', 'pidfd_processes', {'7': 41, '8': 42})):
            value = model()
            value[section][key] = replacement
            with self.subTest(section=section, key=key), self.assertRaises(ValueError):
                api.validate_result(value)

    def test_descriptor_roles_cannot_alias_replace_or_hide_extra_handles(self):
        for role, replacement in (('root_fds', [5]), ('root_fd', 6), ('protocol_fds', [6]),
                                  ('startup_directory_fds', [5, 7]), ('namespace_reservation_fds', [12]),
                                  ('server_fds', [9, 10, 11, 3])):
            value = model()
            value['ready'][role] = replacement
            with self.subTest(role=role), self.assertRaises(ValueError):
                api.validate_result(value)
        for change in ('extra', 'missing', 'socket', 'timer', 'namespace'):
            value = model()
            descriptors = value['owner']['descriptors']
            if change == 'extra':
                descriptors['descriptors'].append(14)
            elif change == 'missing':
                descriptors['descriptors'].remove(3)
            elif change == 'namespace':
                descriptors['targets']['13'] = 'anon_inode:[eventfd]'
            else:
                descriptors['targets']['9' if change == 'socket' else '12'] = 'anon_inode:[eventpoll]'
            with self.subTest(change=change), self.assertRaises(ValueError):
                api.validate_result(value)
        value = model()
        value['ready']['namespace_reservation_held'] = False
        with self.assertRaises(ValueError):
            api.validate_result(value)
        value = model()
        value['owner']['namespace_reservation_exclusive'] = False
        with self.assertRaises(ValueError):
            api.validate_result(value)

    def test_empty_legacy_lower_cannot_reexpose_the_private_projection(self):
        for change in ('projected-path', 'nonempty', 'uid', 'gid', 'mode', 'identity',
                       'descriptor-target', 'command-path', 'missing-absence', 'changed-lower'):
            value = model()
            lower, owner = value['legacy_lower'], value['owner']
            lower_argument = value['command'].index('--installed') + 10
            if change == 'projected-path':
                # Refuse even a coherent pathname substitution: the lower must
                # be the separately created empty input, never a payload tree.
                projected = value['fixture']['path'] + '/projected-tree'
                lower['path'] = owner['descriptors']['targets']['5'] = projected
                value['command'][lower_argument] = projected
            elif change == 'nonempty':
                lower['entries'] = ['private']
            elif change in ('uid', 'gid'):
                lower[change] = 1001
            elif change == 'mode':
                lower['mode'] = 0o755
            elif change == 'identity':
                owner['legacy_lower_identity'][1] += 1
            elif change == 'descriptor-target':
                owner['descriptors']['targets']['5'] = '/modeled-projected-tree'
            elif change == 'command-path':
                value['command'][lower_argument] = '/modeled-projected-tree'
            elif change == 'missing-absence':
                del owner['legacy_prefix_has_no_private_payload']
            else:
                value['legacy_lower_unchanged'] = False
            with self.subTest(change=change), self.assertRaises(ValueError):
                api.validate_result(value)

    def test_gc_is_bound_to_selected_digest_and_live_then_retired_owner(self):
        for section in ('live_gc', 'retired_gc'):
            for key in ('selected_unique_retained', 'selected_image_retained', 'image_lock',
                        'remaining_generation_preserved', 'observer_outside_instance', 'digest', 'lock_observations'):
                value = model()
                row = value[section]
                if key == 'digest':
                    row['image_lock']['digest'] = 'b' * 64
                elif key == 'image_lock':
                    row[key]['locked'] = not row[key]['locked']
                elif key == 'lock_observations':
                    row[key][0]['digest'] = 'b' * 64
                else:
                    row[key] = not row[key]
                with self.subTest(section=section, key=key), self.assertRaises(ValueError):
                    api.validate_result(value)
        value = model()
        value['build_images']['images']['a']['digest'] = 'b' * 64
        with self.assertRaises(ValueError):
            api.validate_result(value)

    def test_both_native_clients_and_same_uid_observer_remain_unprivileged(self):
        for section in ('independent_credentials', 'client_credentials'):
            for key in ('uids', 'gids', 'groups', 'no_new_privileges', 'capabilities'):
                value = model()
                credentials = value['owner'][section]
                credentials[key] = ({'effective': 1} if key == 'capabilities' else
                    0 if key == 'no_new_privileges' else [0])
                with self.subTest(section=section, key=key), self.assertRaises(ValueError):
                    api.validate_result(value)
        for key in ('direct_tree', 'direct_payload', 'broker_root_fd', 'broker_proc_root'):
            for code in (0, errno.ENOENT, None):
                value = model()
                value['owner']['same_uid_sibling']['observations']['denials'][key] = code
                with self.subTest(key=key, code=code), self.assertRaises(ValueError):
                    api.validate_result(value)

    def test_every_cleanup_claim_and_exact_child_retirement_is_required(self):
        for key in ('all_children_reaped', 'namespace_retired', 'root_fixture_removed', 'prefix_fixture_removed',
                    'outside_mountpoint_empty', 'outer_mounts_unchanged', 'executables_unchanged',
                    'supervisor_teardown_observed'):
            value = model()
            value[key] = False
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.validate_result(value)
        for key, replacement in (('returncode', 0), ('parent_reaped', False), ('terminal_stdout_empty', False),
                                 ('stdout_records', 2), ('launchd', {'pid': 42, 'reaped': True,
                                     'adopted_by_observer': False, 'returncode': None})):
            value = model()
            value['terminal'][key] = replacement
            with self.subTest(key=key), self.assertRaises(ValueError):
                api.validate_result(value)
        value = model()
        value['prefix_cleanup']['exact_root_retired'] = False
        with self.assertRaises(ValueError):
            api.validate_result(value)


if __name__ == '__main__':
    unittest.main()
