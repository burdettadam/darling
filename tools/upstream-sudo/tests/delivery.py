#!/usr/bin/env python3
"""Host-only staged delivery checks. Synthetic images do not qualify a guest."""
import importlib.util
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest


sys.dont_write_bytecode = True
RECIPE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('sudo_delivery', RECIPE / 'delivery.py')
delivery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(delivery)


def image(*dependencies):
    commands = []
    for name in dependencies:
        raw = name.encode() + b'\0'
        size = (24 + len(raw) + 7) & ~7
        commands.append(struct.pack('<6I', 0xC, size, 24, 0, 0, 0) + raw + b'\0' * (size - 24 - len(raw)))
    return struct.pack('<8I', 0xFEEDFACF, 0x01000007, 3, 2, len(commands),
                       sum(map(len, commands)), 0, 0) + b''.join(commands)


class Delivery(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='delivery-test-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.stage, self.runtime, self.build = [self.root / name for name in ('stage', 'runtime', 'build')]
        for path in (self.stage, self.runtime, self.build):
            path.mkdir()
        for name in ('usr/bin/sudo', 'usr/sbin/visudo'):
            self.write(self.stage, name, image('/usr/lib/libSystem.B.dylib'))
        (self.stage / 'usr/bin/sudo').chmod(0o4755)
        self.write(self.stage, 'etc/sudoers', b'fixture policy\n', 0o440)
        self.write(self.stage, 'etc/sudo.conf', b'fixture configuration\n')
        self.write(self.stage, 'etc/pam.d/sudo',
                   b'auth required fixture.so\naccount required fixture.so\nsession required fixture.so\n')
        self.write(self.runtime, 'usr/lib/pam/fixture.so.2', image('/usr/lib/libSystem.B.dylib'))
        self.write(self.runtime, 'usr/lib/libSystem.B.dylib', image())
        self.write(self.build, 'config.h', b'#define HAVE_PAM 1\n')
        inputs = {'darling': {'commit': 'd' * 40}, 'sudo': {'commit': 'a' * 40},
                  'runtime': {'files': {}}}
        self.write(self.build, 'input-manifest.json', json.dumps(inputs).encode())
        self.receipt()

    def write(self, root, name, data, mode=0o644):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        path.chmod(mode)
        return path

    def receipt(self):
        images = [{'path': name, 'sha256': delivery.digest(self.stage / name)}
                  for name in ('usr/bin/sudo', 'usr/sbin/visudo')]
        (self.build / 'signing-manifest.json').write_text(json.dumps({'images': images}))
        receipt = {'format': 1, 'layout': 'system'}
        for key, filename in (('inputs_sha256', 'input-manifest.json'), ('config_sha256', 'config.h'),
                              ('signing_sha256', 'signing-manifest.json')):
            receipt[key] = delivery.digest(self.build / filename)
        (self.build / 'build-configuration.json').write_text(json.dumps(receipt))

    def inspect(self):
        return delivery.inspect(self.stage, self.runtime, self.build, ['sudo'])

    def test_records_exact_images_and_transitive_pam_dependencies(self):
        result = self.inspect()
        self.assertEqual(result['blockers'], [])
        self.assertFalse(result['guest_execution'])
        self.assertFalse(result['replacement_qualified'])
        self.assertEqual(set(result['dependencies']), {'/usr/bin/sudo', '/usr/sbin/visudo',
                                                       '/usr/lib/pam/fixture.so.2', '/usr/lib/libSystem.B.dylib'})
        self.assertEqual(result['dependencies']['/usr/bin/sudo']['sha256'], delivery.digest(self.stage / 'usr/bin/sudo'))

    def test_missing_service_or_dependency_is_a_failure(self):
        for root, name in ((self.stage, 'etc/pam.d/sudo'), (self.runtime, 'usr/lib/pam/fixture.so.2'),
                           (self.runtime, 'usr/lib/libSystem.B.dylib')):
            with self.subTest(name=name):
                path = root / name
                saved = path.read_bytes()
                path.unlink()
                self.assertTrue(self.inspect()['blockers'])
                self.write(root, name, saved)

    def test_changed_signed_file_or_build_configuration_is_rejected(self):
        for root, name in ((self.stage, 'usr/bin/sudo'), (self.build, 'config.h'),
                           (self.build, 'input-manifest.json'), (self.build, 'signing-manifest.json')):
            with self.subTest(name=name):
                path = root / name
                original = path.read_bytes()
                path.write_bytes(original + b'changed')
                with self.assertRaises(ValueError):
                    self.inspect()
                path.write_bytes(original)

    def test_modes_layout_and_pam_session_are_not_silently_accepted(self):
        for name, mode in (('usr/bin/sudo', 0o755), ('etc/sudoers', 0o666), ('etc/sudo.conf', 0o666)):
            path = self.stage / name
            original = path.stat().st_mode & 0o7777
            path.chmod(mode)
            self.assertTrue(self.inspect()['blockers'])
            path.chmod(original)
        self.write(self.build, 'config.h', b'#define HAVE_PAM 1\n#define NO_PAM_SESSION 1\n')
        self.receipt()
        self.assertTrue(self.inspect()['blockers'])
        self.write(self.stage, 'etc/pam.d/sudo', b'auth required fixture.so\naccount required fixture.so\n')
        self.assertTrue(self.inspect()['blockers'])

    def test_virtual_absolute_links_resolve_inside_guest(self):
        path = self.runtime / 'usr/lib/libSystem.B.dylib'
        path.rename(path.with_name('real.dylib'))
        path.symlink_to('/usr/lib/real.dylib')
        self.assertEqual(self.inspect()['blockers'], [])
        path.unlink()
        path.symlink_to('/../../outside')
        self.assertTrue(self.inspect()['blockers'])

    def test_installed_service_symlinks_do_not_follow_host_root(self):
        (self.stage / 'etc/pam.d/sudo').unlink()
        self.write(self.runtime, 'private/etc/pam.d/sudo',
                   b'auth required fixture.so\naccount required fixture.so\nsession required fixture.so\n')
        (self.runtime / 'etc').symlink_to('/private/etc')
        result = self.inspect()
        self.assertEqual(result['blockers'], [])
        self.assertEqual(result['pam_services']['/etc/pam.d/sudo']['path'], '/private/etc/pam.d/sudo')

    def test_extra_image_and_changed_recorded_runtime_are_rejected(self):
        extra = self.write(self.stage, 'usr/libexec/sudo/extra.dylib', image())
        with self.assertRaises(ValueError):
            self.inspect()
        extra.unlink()
        inputs = json.loads((self.build / 'input-manifest.json').read_text())
        inputs['runtime']['files']['libexec/darling/usr/lib/libSystem.B.dylib'] = '0' * 64
        (self.build / 'input-manifest.json').write_text(json.dumps(inputs))
        self.receipt()
        with self.assertRaises(ValueError):
            self.inspect()

    def test_unresolved_context_and_malformed_images_block_delivery(self):
        path = self.runtime / 'usr/lib/libSystem.B.dylib'
        for data in (image('@rpath/missing.dylib'), b'not an image',
                     struct.pack('<8I', 0xFEEDFACF, 0x01000007, 3, 2, 1, 8, 0, 0) + struct.pack('<II', 12, 0)):
            path.write_bytes(data)
            self.assertTrue(self.inspect()['blockers'])

    def test_fresh_and_existing_file_install_preserve_state_and_rollback(self):
        result = delivery.rehearse(self.stage)
        self.assertEqual([row['scenario'] for row in result['scenarios']], ['fresh', 'existing'])
        self.assertTrue(all(row['rollback_matches'] for row in result['scenarios']))
        self.assertFalse(result['replacement_qualified'])

    def test_rollback_preserves_intervening_changes_and_does_no_partial_restore(self):
        target, backup = self.root / 'target', self.root / 'backup'
        target.mkdir()
        backup.mkdir()
        change = delivery.apply_files(self.stage, target, backup)
        (target / 'usr/bin/sudo').write_bytes(b'intervening change')
        before = delivery.inventory(target)
        with self.assertRaises(ValueError):
            delivery.rollback_files(target, backup, change)
        self.assertEqual(delivery.inventory(target), before)

    def test_layout_options_are_explicit_and_keep_pam(self):
        source = self.root / 'source'
        (source / 'scripts').mkdir(parents=True)
        self.write(source, 'scripts/config.guess', b'echo x86_64-pc-linux-gnu\n')
        self.write(source, 'configure', b'#!/bin/sh\nprintf "%s\\n" "$@"\n', 0o755)
        env = dict(os.environ, DARLING_SRC=str(self.root / 'darling'),
                   DARLING_PREFIX=str(self.runtime), SUDO_SRC=str(source), BUILD_DIR=str(self.build))
        for layout, prefix in (('isolated', '/opt/sudo-upstream'), ('system', '/usr')):
            result = subprocess.run(['sh', str(RECIPE / 'configure-sudo.sh')],
                                    env=dict(env, SUDO_LAYOUT=layout), text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('--prefix=' + prefix, result.stdout.splitlines())
            self.assertIn('--with-pam', result.stdout.splitlines())
            if layout == 'system':
                self.assertIn('--sysconfdir=/etc', result.stdout.splitlines())
                self.assertNotIn('/opt/sudo-upstream', result.stdout)
        result = subprocess.run(['sh', str(RECIPE / 'configure-sudo.sh')],
                                env=dict(env, SUDO_LAYOUT='invalid'), text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)


if __name__ == '__main__':
    unittest.main()
