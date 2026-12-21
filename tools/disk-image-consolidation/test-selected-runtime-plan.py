#!/usr/bin/env python3
"""Local selected-shaped packaging controls; no guest execution or admission."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('disk_selected_plan', HERE / 'prepare-selected-runtime.py')
plan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plan)


def entry(name, size=123, marker='a'):
    return {'source_path': '/usr/lib/' + name, 'bytes': size, 'sha256': marker * 64}


def closure(purpose, libraries):
    return {'format': 1, 'libraries': libraries, 'ldd_output_sha256': {purpose: 'b'*64}}


class SelectedPlan(unittest.TestCase):
    def setUp(self):
        self.loader = closure('mldr', {
            'ld-linux-x86-64.so.2': entry('ld-linux-x86-64.so.2'),
            'libc.so.6': entry('libc.so.6')})
        self.bridge = closure('disk-image-bridge', {
            'ld-linux-x86-64.so.2': entry('ld-linux-x86-64.so.2'),
            'libc.so.6': entry('libc.so.6'),
            'libblkid.so.1': entry('libblkid.so.1')})

    def test_join_deduplicates_identical_libraries(self):
        joined = plan.join_native_closures(self.loader, self.bridge, 456)
        self.assertEqual(set(joined['libraries']),
                         {'ld-linux-x86-64.so.2', 'libc.so.6', 'libblkid.so.1'})
        self.assertEqual(set(joined['ldd_output_sha256']), {'mldr', 'disk-image-bridge'})
        self.assertEqual(joined['libraries']['libc.so.6'], self.loader['libraries']['libc.so.6'])

    def test_different_shared_bytes_refused(self):
        self.bridge['libraries']['libc.so.6'] = entry('libc.so.6', marker='c')
        with self.assertRaisesRegex(ValueError, 'Conflicting'):
            plan.join_native_closures(self.loader, self.bridge, 456)

    def test_missing_bridge_dependency_refused(self):
        del self.bridge['libraries']['libblkid.so.1']
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            plan.join_native_closures(self.loader, self.bridge, 456)

    def test_bridge_name_collision_refused(self):
        name = Path(plan.inspector.HOST_BRIDGE).name
        self.loader['libraries'][name] = entry(name)
        with self.assertRaisesRegex(ValueError, 'Invalid'):
            plan.join_native_closures(self.loader, self.bridge, 456)

    def test_confined_spelling_and_bound(self):
        self.bridge['libraries']['../liboutside.so'] = entry('liboutside.so')
        with self.assertRaises(ValueError):
            plan.join_native_closures(self.loader, self.bridge, 456)
        del self.bridge['libraries']['../liboutside.so']
        for index in range(30):
            name = f'libfixture{index}.so'
            self.bridge['libraries'][name] = entry(name)
        with self.assertRaisesRegex(ValueError, 'bound'):
            plan.join_native_closures(self.loader, self.bridge, 456)

    def test_byte_bound_and_provenance(self):
        for index in range(4):
            name = f'libfixture{index}.so'
            self.bridge['libraries'][name] = entry(name, size=32 * 1024**2)
        with self.assertRaisesRegex(ValueError, 'bound'):
            plan.join_native_closures(self.loader, self.bridge, 456)
        self.loader['ldd_output_sha256'] = {'other': 'b'*64}
        with self.assertRaisesRegex(ValueError, 'inventory'):
            plan.join_native_closures(self.loader, self.bridge, 456)

    def test_selected_guest_manifest_uses_existing_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp)
            for name in (plan.contract.MLDR, *plan.contract.CORE_IMAGES,
                         plan.inspector.PARSER[1:]):
                path = stage / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(name.encode())
            manifest = plan.contract.tree_manifest(stage)
            self.assertIn(plan.inspector.PARSER[1:], manifest['entries'])
            invalid = stage / plan.contract.MLDR
            invalid.chmod(0o777)
            with self.assertRaisesRegex(ValueError, 'unsafe'):
                plan.contract.tree_manifest(stage)

    def test_install_prefix(self):
        self.assertEqual(plan.installation_prefix(Path('/tmp/stage/usr/libexec/darling')),
                         Path('/tmp/stage'))
        with self.assertRaises(ValueError):
            plan.installation_prefix(Path('/tmp/not-darling'))


if __name__ == '__main__':
    unittest.main()
