#!/usr/bin/env python3
"""Ordinary input/receipt controls; never fabricate successful native capture."""
import hashlib
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest


HERE = Path(__file__).resolve().parent


def load(name, filename):
    description = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(description)
    description.loader.exec_module(module)
    return module


authority = load('erofs_authority_controls', 'authority.py')
guest = load('erofs_vm_guest_controls', 'vm-guest.py')
host = load('erofs_vm_host_controls', 'vm-run.py')
preparation = load('erofs_vm_preparation_controls', 'vm-prepare.py')
fixture = load('erofs_fixture_controls', 'fixture.py')


def contract():
    native = {name: '1' * 64 for name in guest.controller.SOURCE_NAMES}
    vm = {name: '2' * 64 for name in guest.VM_SOURCE_NAMES}
    return {'format': 1, 'kind': 'darling-erofs-vm-input', 'nonce': '3' * 32,
            'root_commit': '4' * 40, 'actor_uid': 1001, 'actor_gid': 1001,
            'native_source_files': native, 'source_digest': authority.sha256(authority.encoded(native)),
            'vm_source_files': vm, 'vm_source_digest': authority.sha256(authority.encoded(vm)),
            'payload_sha256': '5' * 64,
            'kernel': {'release': '7.3.7-070307-generic', 'image_sha256': '6' * 64, 'config_sha256': '7' * 64}}


def component():
    sources = {authority.SERVER + '/src/image-generation.cpp': '8' * 64}
    return {'server_commit': '9' * 40, 'source_files': sources,
            'source_digest': authority.sha256(authority.encoded(sources)), 'consumer_sha256': 'a' * 64}


class Controls(unittest.TestCase):
    def test_comparison_contract_retains_exact_format_one(self):
        value = contract()
        guest.validate_contract(value)
        for altered in ({**value, 'mode': 'comparison'}, {**value, 'format': 2},
                        {**value, 'authority': component()}, {**value, 'actor_uid': 0}):
            with self.assertRaises(ValueError):
                guest.validate_contract(altered)

    def test_authority_requires_explicit_format_and_source_contract(self):
        value = {**contract(), 'format': 2, 'mode': 'authority', 'authority': component()}
        guest.validate_contract(value)
        authority.validate_contract(value['authority'])
        with self.assertRaises(ValueError):
            guest.validate_contract({**value, 'format': 1})
        with self.assertRaises(ValueError):
            guest.validate_contract({**value, 'mode': 'arbitrary-command'})
        with self.assertRaises(ValueError):
            authority.validate_contract({**component(), 'runtime_admitted': True})

    def test_authority_source_map_cannot_escape_the_server_tree(self):
        for path in ('/etc/passwd', authority.SERVER + '/../outside', authority.SERVER + '//src/file',
                     authority.SERVER + '/./src/file', 'tools/upstream-sudo/erofs-backing/native.py'):
            value = component()
            value['source_files'] = {path: 'a' * 64}
            value['source_digest'] = authority.sha256(authority.encoded(value['source_files']))
            with self.subTest(path=path), self.assertRaises(ValueError):
                authority.validate_contract(value)

    def test_altered_source_and_binary_digests_refuse(self):
        altered = component()
        altered['source_files'][next(iter(altered['source_files']))] = 'b' * 64
        with self.assertRaises(ValueError):
            authority.validate_contract(altered)
        for field, invalid in (('consumer_sha256', 'xyz'), ('server_commit', 'a' * 39)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                authority.validate_contract({**component(), field: invalid})

    def test_source_count_is_bounded(self):
        value = component()
        value['source_files'] = {authority.SERVER + '/src/' + str(index) + '.cpp': 'a' * 64
                                for index in range(authority.MAX_SOURCES + 1)}
        value['source_digest'] = authority.sha256(authority.encoded(value['source_files']))
        with self.assertRaises(ValueError):
            authority.validate_contract(value)

    def test_regular_input_refuses_links_and_oversize(self):
        with tempfile.TemporaryDirectory(prefix='erofs-vm-input-control-') as directory:
            root = Path(directory)
            source = root / 'source'
            source.write_bytes(b'bounded')
            self.assertEqual(authority.read_regular(source, 7), b'bounded')
            with self.assertRaises(ValueError):
                authority.read_regular(source, 6)
            alias = root / 'alias'
            alias.symlink_to(source)
            with self.assertRaises(OSError):
                authority.read_regular(alias)
            alias.unlink()
            os.link(source, alias)
            with self.assertRaises(ValueError):
                authority.read_regular(source)

    def test_authority_fixture_is_an_explicit_variant(self):
        spec = authority.shared.spec
        baseline = fixture.authored_inputs(b'inert fixture bytes', spec)
        variant = fixture.authored_inputs(b'inert fixture bytes', spec, authority=True)
        repeated = fixture.authored_inputs(b'inert fixture bytes', spec)
        self.assertEqual(baseline, repeated)
        self.assertNotEqual(baseline[2]['link']['target'], variant[2]['link']['target'])
        self.assertEqual(variant[2]['link']['target'], 'bin/task')
        self.assertEqual(variant[2]['absolute-link']['target'], '/bin/task')
        self.assertEqual(variant[2]['bin/up-link']['target'], '../bin/task')
        self.assertEqual(variant[2]['config-link']['target'], 'private/config')
        self.assertEqual(variant[2]['private-link']['target'], 'private')
        self.assertEqual(set(variant[2]) - set(baseline[2]),
                         {'absolute-link', 'bin/up-link', 'config-link', 'private-link'})
        self.assertEqual(baseline[2]['private/config'], variant[2]['private/config'])
        self.assertEqual(baseline[1], variant[1])

    def test_authority_cannot_relabel_a_passing_comparison_receipt(self):
        value = {**contract(), 'format': 2, 'mode': 'authority', 'authority': component()}
        with tempfile.TemporaryDirectory(prefix='erofs-vm-receipt-control-') as directory:
            root = Path(directory)
            (root / 'guest').mkdir()
            raw = authority.encoded(value)
            (root / 'guest-input.json').write_bytes(raw)
            (root / 'guest/guest-report.json').write_bytes(authority.encoded({
                'kind': 'darling-erofs-linux-vm-result', 'mode': 'authority',
                'input_sha256': hashlib.sha256(raw).hexdigest()}))
            # A deliberately incomplete validator control, not native evidence.
            (root / 'guest/authority.json').write_bytes(authority.encoded({
                'kind': 'darling-erofs-backing-native', 'status': 'passed'}))
            transport = {'files': {name: {'status': 'extracted'} for name in host.guest_files('authority')}}
            with self.assertRaisesRegex(ValueError, 'native component kind differs'):
                host.verify_guest(root, value, transport, {})

    def test_output_profiles_are_separate_and_fixed(self):
        comparison, joined = set(host.guest_files('comparison')), set(host.guest_files('authority'))
        self.assertEqual(len(comparison), 7)
        self.assertEqual(len(joined), 7)
        self.assertEqual(comparison - joined, {'native.json', 'native.stderr'})
        self.assertEqual(joined - comparison, {'authority.json', 'authority.stderr'})
        self.assertEqual(tuple(host.VM_SOURCE_NAMES), tuple(guest.VM_SOURCE_NAMES))
        self.assertEqual(tuple(host.VM_SOURCE_NAMES), tuple(preparation.VM_NAMES))

    def test_actual_ordinary_proc_view_matches_its_process(self):
        observed = authority.proc_identity(os.getpid())
        self.assertEqual(observed['pid_scope'], 'observer proc-visible PID')
        self.assertEqual(observed['proc_pid'], os.getpid())

    def test_actual_proc_observation_refuses_a_different_expected_pid(self):
        with self.assertRaisesRegex(ValueError, 'procfs view differs'):
            authority.proc_identity(os.getpid() + 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
