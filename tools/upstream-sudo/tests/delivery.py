#!/usr/bin/env python3
"""Host-only staged delivery checks. Synthetic images do not qualify a guest."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


sys.dont_write_bytecode = True
RECIPE = Path(__file__).resolve().parents[1]
SERVICE = 'System/Library/LaunchDaemons/org.darlinghq.shellspawn.plist'
SOURCE = RECIPE.parents[1] / 'src/shellspawn/org.darlinghq.shellspawn.plist'
sys.path.insert(0, str(RECIPE))
import pam_policy

spec = importlib.util.spec_from_file_location('sudo_delivery', RECIPE / 'delivery.py')
delivery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(delivery)


def image(*dependencies, kind=2, install_name=None, linker_commands=None):
    commands = []
    records = [(0xC, name) for name in dependencies]
    if install_name is not None:
        records.append((0xD, install_name))
    for opcode, name in records:
        raw = name.encode() + b'\0'
        size = (24 + len(raw) + 7) & ~7
        commands.append(struct.pack('<6I', opcode, size, 24, 0, 0, 0) + raw + b'\0' * (size - 24 - len(raw)))
    if linker_commands is None:
        linker_commands = {2: [(0xE, '/usr/lib/dyld')], 7: [(0xF, '/usr/lib/dyld')]}.get(kind, [])
    for opcode, name in linker_commands:
        raw = name.encode() + b'\0'
        size = (12 + len(raw) + 7) & ~7
        commands.append(struct.pack('<3I', opcode, size, 12) + raw.ljust(size - 12, b'\0'))
    return struct.pack('<8I', 0xFEEDFACF, 0x01000007, 3, kind, len(commands),
                       sum(map(len, commands)), 0, 0) + b''.join(commands)


def universal(*slices, wide=False, swapped=False):
    """Synthetic public fat_header/fat_arch records; never executable evidence."""
    endian = '<' if swapped else '>'
    row_size = 32 if wide else 20
    offset = (8 + len(slices) * row_size + 31) & ~31
    rows, payload = [], bytearray(offset)
    for cpu, subtype, contents in slices:
        fields = (cpu, subtype, offset, len(contents), 5)
        rows.append(struct.pack(endian + ('IIQQII' if wide else 'IIIII'),
                                *(fields + (0,) if wide else fields)))
        payload.extend(contents)
        payload.extend(b'\0' * (-len(payload) % 32))
        offset = len(payload)
    table = struct.pack(endian + 'II', 0xCAFEBABF if wide else 0xCAFEBABE,
                        len(slices)) + b''.join(rows)
    payload[:len(table)] = table
    return bytes(payload)


class ImageMetadata(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='macho-metadata-')
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / 'image'
        self.selected = image('/usr/lib/selected.dylib')
        other = bytearray(image('/usr/lib/other-architecture.dylib'))
        struct.pack_into('<I', other, 4, 0x0100000C)
        self.other = bytes(other)
        self.slices = ((0x0100000C, 3, self.other), (0x01000007, 3, self.selected))

    def read(self, data):
        self.path.write_bytes(data)
        return delivery.linked_images(self.path)

    def test_thin_and_all_four_universal_encodings_select_only_x86_64(self):
        self.assertEqual(self.read(self.selected), ['/usr/lib/selected.dylib'])
        for wide in (False, True):
            for swapped in (False, True):
                with self.subTest(wide=wide, swapped=swapped):
                    self.assertEqual(self.read(universal(*self.slices, wide=wide, swapped=swapped)),
                                     ['/usr/lib/selected.dylib'])

    def test_missing_or_duplicate_x86_64_slice_is_rejected(self):
        for data in (self.other, universal(self.slices[0]),
                     universal(self.slices[1], self.slices[1])):
            with self.subTest(data=data[:8]), self.assertRaises(ValueError):
                self.read(data)

    def test_truncated_empty_or_excessive_architecture_tables_are_rejected(self):
        for data in (b'\xca\xfe\xba\xbe', struct.pack('>II', 0xCAFEBABE, 0),
                     struct.pack('>II', 0xCAFEBABE, 1) + b'\0' * 19,
                     struct.pack('>II', 0xCAFEBABE, 129) + b'\0' * (129 * 20)):
            with self.subTest(length=len(data)), self.assertRaises(ValueError):
                self.read(data)

    def test_slice_bounds_alignment_and_reserved_fields_are_checked(self):
        for wide in (False, True):
            original = universal(self.slices[1], wide=wide)
            # Public table offsets: cputype(8), subtype(12), offset(16), then
            # size and alignment; fat_arch_64 adds a zero reserved word.
            fields = [(16, 'Q' if wide else 'I', 8),
                      (16, 'Q' if wide else 'I', 0xfffffff0),
                      (24 if wide else 20, 'Q' if wide else 'I', 0),
                      (24 if wide else 20, 'Q' if wide else 'I', len(original)),
                      (32 if wide else 24, 'I', 64 if wide else 32)]
            fields.append((16, 'Q' if wide else 'I', (64 if wide else 32) + 1))
            if wide:
                fields.append((36, 'I', 1))
            for offset, encoding, value in fields:
                with self.subTest(wide=wide, offset=offset, value=value):
                    data = bytearray(original)
                    struct.pack_into('>' + encoding, data, offset, value)
                    with self.assertRaises(ValueError):
                        self.read(data)

    def test_slices_cannot_overlap_even_for_an_unused_architecture(self):
        data = bytearray(universal(*self.slices))
        first_offset = struct.unpack_from('>I', data, 16)[0]
        struct.pack_into('>I', data, 36, first_offset)
        with self.assertRaisesRegex(ValueError, 'Overlapping'):
            self.read(data)

    def test_selected_slice_must_match_table_cpu_and_subtype(self):
        for offset, value in ((4, 0x0100000C), (8, 8), (0, 0xFEEDFACE)):
            changed = bytearray(self.selected)
            struct.pack_into('<I', changed, offset, value)
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                self.read(universal((0x01000007, 3, bytes(changed))))
        for contents in (self.selected[:31], universal(self.slices[1])):
            with self.assertRaises(ValueError):
                self.read(universal((0x01000007, 3, contents)))

    def test_load_commands_cannot_escape_the_selected_slice(self):
        changed = bytearray(self.selected)
        struct.pack_into('<I', changed, 20, len(changed))
        with self.assertRaises(ValueError):
            self.read(universal((0x01000007, 3, bytes(changed)), self.slices[0]))

    def test_dynamic_linker_name_is_bounded_by_its_own_command(self):
        for offset in (8, 32):
            changed = bytearray(image())
            struct.pack_into('<I', changed, 40, offset)
            with self.subTest(offset=offset), self.assertRaisesRegex(ValueError, 'name offset'):
                self.read(changed)
        with self.assertRaisesRegex(ValueError, 'Unterminated'):
            self.read(image()[:44] + b'x' * 20)

    def test_dynamic_linker_must_match_the_role_of_the_selected_slice(self):
        load, identity = (0xE, delivery.DYLD), (0xF, delivery.DYLD)
        for kind, commands in ((2, []), (2, [identity]), (2, [load, load]), (2, [load, identity]),
                               (6, [load]), (7, []), (7, [identity, identity]), (7, [identity, load])):
            data = image(kind=kind, linker_commands=commands)
            path = delivery.DYLD if kind == 7 else '/bin/sh' if kind == 2 else '/usr/lib/example.dylib'
            with self.subTest(kind=kind, commands=commands), self.assertRaisesRegex(ValueError, 'dynamic linker'):
                delivery.runtime_image(universal((0x01000007, 3, data)), path)


class Delivery(unittest.TestCase):
    tools = ('usr/bin/cvtsudoers', 'usr/bin/sudoreplay', 'usr/sbin/sudo_logsrvd', 'usr/sbin/sudo_sendlog')
    library = 'usr/libexec/sudo/libsudo_util.0.dylib'
    modules = {'usr/libexec/sudo/audit_json.so': 8, 'usr/libexec/sudo/group_file.so': 8,
               'usr/libexec/sudo/system_group.so': 8, 'usr/libexec/sudo/sudo_intercept.so': 6,
               'usr/libexec/sudo/sudo_noexec.so': 6}

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='delivery-test-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.stage, self.runtime, self.build = [self.root / name for name in ('stage', 'runtime', 'build')]
        for path in (self.stage, self.runtime, self.build):
            path.mkdir()
        for name in ('usr/bin/sudo', 'usr/sbin/visudo'):
            self.write(self.stage, name, image('/usr/lib/libSystem.B.dylib'))
        pam = '/usr/lib/libpam.2.dylib'
        self.write(self.runtime, pam[1:], image('/usr/lib/libSystem.B.dylib', kind=6, install_name=pam))
        self.write(self.stage, 'usr/libexec/sudo/sudoers.so', image(pam, kind=8))
        for name, kind in self.modules.items():
            self.write(self.stage, name, image('/usr/lib/libSystem.B.dylib', kind=kind,
                                               install_name='/' + name if kind == 6 else None))
        (self.stage / 'usr/bin/sudo').chmod(0o4755)
        (self.stage / 'usr/bin/sudoedit').symlink_to('sudo')
        (self.stage / 'usr/sbin/visudo').chmod(0o755)
        for name in self.tools:
            self.write(self.stage, name, image('/usr/lib/libSystem.B.dylib'), 0o755)
        self.write(self.stage, self.library, image('/usr/lib/libSystem.B.dylib', kind=6,
                                                  install_name='/' + self.library), 0o755)
        (self.stage / 'usr/libexec/sudo/libsudo_util.dylib').symlink_to('libsudo_util.0.dylib')
        for name in ('etc/sudoers', 'etc/sudoers.dist'):
            self.write(self.stage, name, b'fixture policy\n', 0o440)
        directory = self.stage / 'etc/sudoers.d'
        directory.mkdir()
        directory.chmod(0o750)
        for name, mode in (('var/db/sudo', 0o711), ('var/db/sudo/lectured', 0o700), ('var/run/sudo', 0o711)):
            directory = self.stage / name
            directory.mkdir(parents=True)
            directory.chmod(mode)
        self.write(self.stage, 'etc/sudo.conf', b'fixture configuration\n')
        for module in sorted({row[2] for row in pam_policy.STACK}):
            self.write(self.runtime, module[1:], image('/usr/lib/libSystem.B.dylib', kind=8))
        system = '/usr/lib/libSystem.B.dylib'
        self.write(self.runtime, system[1:], image(kind=6, install_name=system))
        self.write(self.runtime, 'usr/lib/dyld', image(kind=7))
        self.write(self.runtime, 'bin/bash', image('/usr/lib/libSystem.B.dylib',
                                                 '/usr/lib/libncurses.5.4.dylib'), 0o755)
        (self.runtime / 'bin/sh').symlink_to('bash')
        iconv = '/usr/lib/libiconv.2.dylib'
        charset = '/usr/lib/libcharset.1.dylib'
        self.write(self.runtime, charset[1:], image(system, kind=6, install_name=charset))
        self.write(self.runtime, iconv[1:], image(charset, system, kind=6, install_name=iconv))
        self.write(self.runtime, 'bin/zsh', image(system, '/usr/lib/libncurses.5.4.dylib', iconv), 0o755)
        bsm = '/usr/lib/libbsm.0.dylib'
        self.write(self.runtime, bsm[1:], image(system, kind=6, install_name=bsm))
        self.write(self.runtime, 'sbin/launchd', image(system, bsm), 0o755)
        xpc = '/usr/lib/system/libxpc.dylib'
        edit = '/usr/lib/libedit.3.dylib'
        cf = '/System/Library/Frameworks/CoreFoundation.framework/Versions/A/CoreFoundation'
        icu = '/usr/lib/libicucore.A.dylib'
        for name in (xpc, edit, icu):
            self.write(self.runtime, name[1:], image(system, kind=6, install_name=name))
        self.write(self.runtime, cf[1:], image(system, icu, kind=6, install_name=cf))
        self.write(self.runtime, 'bin/launchctl', image(xpc, cf, edit, system), 0o755)
        self.write(self.runtime, SERVICE, SOURCE.read_bytes())
        for name in ('usr/libexec/darling/vchroot', 'usr/libexec/shellspawn',
                     'usr/bin/id', 'bin/cat', 'bin/stat'):
            self.write(self.runtime, name, image('/usr/lib/libSystem.B.dylib'), 0o755)
        (self.runtime / 'usr/bin/stat').symlink_to('../../bin/stat')
        curses = '/usr/lib/libncurses.5.4.dylib'
        self.write(self.runtime, curses[1:], image(kind=6, install_name=curses))
        self.write(self.build, 'config.h', b'#define HAVE_PAM 1\n')
        pam_policy.stage_policy(self.stage, self.build / 'config.h', self.build / 'pam-policy.json')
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

    def receipt(self, extra_images=(), *, include_plugin=True, omit=None):
        try:
            policy = pam_policy.expected_receipt(self.build / 'config.h')
        except ValueError:
            pass  # Invalid build settings must remain an inspection failure.
        else:
            (self.build / 'pam-policy.json').write_text(json.dumps(policy))
        if include_plugin:
            extra_images = (*extra_images, 'usr/libexec/sudo/sudoers.so')
        images = [{'path': name, 'sha256': delivery.digest(self.stage / name)}
                  for name in ('usr/bin/sudo', 'usr/sbin/visudo', *self.tools, self.library, *self.modules, *extra_images)
                  if name != omit]
        (self.build / 'signing-manifest.json').write_text(json.dumps({'images': images}))
        # Use the real receipt producer without building or running a guest image.
        marker = """python3 - "$BUILD_DIR" "$SUDO_LAYOUT" "$STAGE_DIR" <<'PY'\n"""
        _, script = (RECIPE / 'build-and-stage.sh').read_text().split(marker)
        subprocess.run([sys.executable, '-I', '-B', '-', str(self.build), 'system', str(self.stage)],
                       input=script.split('\nPY\n', 1)[0], text=True, check=True, timeout=10)

    def inspect(self):
        return delivery.inspect(self.stage, self.runtime, self.build, ['sudo'])

    def test_records_exact_images_and_transitive_pam_dependencies(self):
        result = self.inspect()
        self.assertEqual(result['blockers'], [])
        self.assertFalse(result['guest_execution'])
        self.assertFalse(result['replacement_qualified'])
        self.assertEqual(set(result['dependencies']), {'/usr/bin/sudo', '/usr/sbin/visudo',
                                                       '/usr/libexec/sudo/sudoers.so', '/usr/lib/libpam.2.dylib',
                                                       '/usr/lib/libSystem.B.dylib', '/usr/lib/dyld'} |
                         {row[2] for row in pam_policy.STACK} |
                         {'/' + name for name in (*self.tools, self.library, *self.modules)})
        self.assertEqual(result['dependencies']['/usr/bin/sudo']['dylinker'], '/usr/lib/dyld')
        loader = result['dependencies']['/usr/lib/dyld']
        self.assertEqual(loader['dylinker_id'], '/usr/lib/dyld')
        self.assertEqual(loader['sha256'], delivery.digest(self.runtime / 'usr/lib/dyld'))
        self.assertEqual(result['production_pam']['configured_services'], ['sudo'])
        self.assertEqual(result['dependencies']['/usr/bin/sudo']['sha256'], delivery.digest(self.stage / 'usr/bin/sudo'))

    def test_system_delivery_requires_signed_policy_bundle_with_pam(self):
        plugin = 'usr/libexec/sudo/sudoers.so'
        self.receipt(include_plugin=False)
        with self.assertRaisesRegex(ValueError, 'sudoers.so'):
            self.inspect()
        (self.stage / plugin).unlink()
        with self.assertRaisesRegex(ValueError, 'sudoers.so'):
            self.inspect()
        for raw in (image('/usr/lib/libpam.2.dylib'), image('/usr/lib/libSystem.B.dylib', kind=8)):
            with self.subTest(raw=raw[:16]):
                self.write(self.stage, plugin, raw)
                self.receipt()
                self.assertIn('Expected a PAM-linked sudoers bundle: /' + plugin, self.inspect()['blockers'])

    def test_runtime_module_modes_are_checked_independently_of_signed_bytes(self):
        plugin = 'usr/libexec/sudo/sudoers.so'
        archive = 'usr/libexec/sudo/sudoers.la'
        self.write(self.stage, archive, b'library metadata')
        self.receipt()
        self.assertEqual(self.inspect()['blockers'], [])
        for name in (plugin, archive):
            with self.subTest(name=name):
                path = self.stage / name
                path.chmod(0o555)
                self.assertIn(f'Unexpected staged mode for /{name}: 555', self.inspect()['blockers'])
                path.chmod(0o644)

    def test_system_delivery_requires_all_ordinary_images_even_when_unstaged(self):
        for name in (*self.tools, self.library, *self.modules):
            with self.subTest(name=name):
                path = self.stage / name
                path.rename(self.root / 'omitted')
                try:
                    self.receipt(omit=name)
                    with self.assertRaisesRegex(ValueError, 'Signing receipt lacks required images: ' + name):
                        self.inspect()
                finally:
                    (self.root / 'omitted').rename(path)

    def test_signed_modules_must_match_their_macho_role(self):
        for name, kind in self.modules.items():
            with self.subTest(name=name):
                path = self.stage / name
                original = path.read_bytes()
                path.write_bytes(image(kind=6, install_name='/' + name) if kind == 8 else image(kind=8))
                try:
                    self.receipt()
                    reason = 'Expected a sudo plugin bundle: ' if kind == 8 else 'Unexpected guest image type or install name: '
                    self.assertIn(reason + '/' + name, self.inspect()['blockers'])
                finally:
                    path.write_bytes(original)

    def test_signed_utility_library_must_match_the_system_install_name_and_type(self):
        for kind, install_name in ((6, '/opt/sudo-upstream/libexec/sudo/libsudo_util.0.dylib'), (8, None)):
            with self.subTest(kind=kind):
                self.write(self.stage, self.library, image(kind=kind, install_name=install_name), 0o755)
                self.receipt()
                self.assertIn('Unexpected guest image type or install name: /' + self.library,
                              self.inspect()['blockers'])

    def test_signed_runtime_tools_and_library_require_executable_modes(self):
        self.assertEqual(self.inspect()['blockers'], [])
        for name in (*self.tools, self.library):
            with self.subTest(name=name):
                path = self.stage / name
                path.chmod(0o644)
                self.assertIn(f'Unexpected staged mode for /{name}: 644', self.inspect()['blockers'])
                path.chmod(0o755)

    def test_stage_aliases_must_match_the_installed_relative_targets(self):
        (self.stage / 'usr/libexec/sudo/libsudo_util.dylib').unlink()
        self.write(self.stage, 'usr/share/man/man8/sudo.8', b'manual')
        (self.stage / 'usr/bin/sudoedit').unlink()
        for name, target in (('usr/bin/sudoedit', 'sudo'),
                             ('usr/libexec/sudo/libsudo_util.dylib', 'libsudo_util.0.dylib'),
                             ('usr/share/man/man8/sudoedit.8', 'sudo.8')):
            with self.subTest(name=name):
                path = self.stage / name
                message = f'Unexpected staged link for /{name}'
                self.assertIn(message, self.inspect()['blockers'])
                path.symlink_to('./' + target)
                self.assertIn(message, self.inspect()['blockers'])
                path.unlink()
                path.symlink_to(target)
                self.assertNotIn(message, self.inspect()['blockers'])
        self.assertEqual(self.inspect()['blockers'], [])
        (self.stage / 'usr/share/man/man8/sudo.8').unlink()
        self.assertIn('Unexpected staged link for /usr/share/man/man8/sudoedit.8', self.inspect()['blockers'])

    def test_read_only_runtime_plugin_is_not_an_installed_plugin(self):
        plugin = self.stage / 'usr/libexec/sudo/sudoers.so'
        plugin.chmod(0o444)
        self.assertIn('Unexpected staged mode for /usr/libexec/sudo/sudoers.so: 444',
                      self.inspect()['blockers'])

    def test_visudo_requires_the_declared_executable_mode(self):
        (self.stage / 'usr/sbin/visudo').chmod(0o644)
        self.assertIn('Unexpected staged mode for /usr/sbin/visudo: 644', self.inspect()['blockers'])

    def test_package_runtime_includes_only_linked_images_and_the_installed_loader(self):
        prefix = self.root / 'install/usr'
        runtime = prefix / 'libexec/darling'
        runtime.parent.mkdir(parents=True)
        self.runtime.rename(runtime)
        self.runtime = runtime
        rows = [
            {'path': name, 'type': kind, 'uid': 0, 'gid': 0, 'mode': '0755'}
            for name, kind in (('usr', 'directory'), ('usr/lib', 'directory'),
                               ('usr/lib/libSystem.B.dylib', 'file'), ('private/etc', 'directory'))]
        rows.append({'path': 'etc', 'type': 'symlink', 'uid': 0, 'gid': 0, 'mode': '0777',
                     'target': 'private/etc'})
        core = {'kind': 'darling-guest-metadata-declarations', 'component': 'core',
                'runtime_admitted': False, 'entries': rows}
        catalog = self.write(prefix, 'share/darling/guest-metadata/core.json', json.dumps(core).encode())
        config = (RECIPE / 'initial-macho/examples/sudo.conf').read_bytes()
        staged = self.write(self.stage, 'etc/sudo.conf', config)
        private = '/usr/libexec/tools/libprivate.dylib'
        kernel = '/usr/lib/system/libsystem_kernel.dylib'
        mldr = '/usr/libexec/darling/mldr'
        system = '/usr/lib/libSystem.B.dylib'
        self.write(self.runtime, kernel[1:], image(kind=6, install_name=kernel))
        helper = image(kernel, kind=6, install_name=private)
        self.write(self.stage, private[1:], universal((0x01000007, 3, helper)))
        self.write(self.stage, 'usr/sbin/visudo', image(system, private), 0o755)
        loader = self.write(self.runtime, mldr[1:], b'installed loader', 0o755)
        inputs = self.build / 'input-manifest.json'
        data = json.loads(inputs.read_text())
        data['runtime']['files']['libexec/darling' + mldr] = delivery.digest(loader)
        inputs.write_text(json.dumps(data))
        self.receipt([private[1:]])
        receipt = self.inspect()
        self.assertFalse(receipt['blockers'])
        target = self.root / 'bundle'

        def package():
            delivery.package_runtime(self.stage, self.runtime, self.build, receipt, target)

        package()
        manifest = json.loads((target / 'runtime-manifest.json').read_text())
        members = {'/' + k for k, v in manifest['entries'].items() if v['kind'] == 'file'}
        self.assertEqual(members, {system, private, kernel, mldr, '/usr/lib/dyld'})
        selected = self.root / 'with-policy'
        previous = os.umask(0o077)
        try:
            delivery.package_runtime(self.stage, self.runtime, self.build, receipt, selected,
                                     include_policy_plugin=True)
        finally:
            os.umask(previous)
        self.assertEqual(selected.stat().st_mode & 0o7777, 0o700)
        self.assertEqual((selected / 'runtime').stat().st_mode & 0o7777, 0o755)
        entries = json.loads((selected / 'runtime-manifest.json').read_bytes())['entries']
        self.assertEqual({row['mode'] for row in entries.values() if row['kind'] == 'directory'}, {0o755})
        extra = {'/usr/libexec/sudo/sudoers.so', '/usr/lib/libpam.2.dylib'} | {row[2] for row in pam_policy.STACK}
        self.assertEqual({'/' + name for name, row in entries.items() if row['kind'] == 'file'},
                         members | extra)
        for name in extra:
            self.assertEqual(entries[name[1:]]['mode'], 0o444)
            self.assertEqual(delivery.digest(selected / 'runtime' / name[1:]),
                             receipt['dependencies'][name]['sha256'])
        plugin = self.stage / 'usr/libexec/sudo/sudoers.so'
        original = plugin.read_bytes()
        plugin.write_bytes(original + b'changed')
        with self.assertRaisesRegex(ValueError, 'Inspected dependency changed'):
            delivery.package_runtime(self.stage, self.runtime, self.build, receipt, self.root / 'changed-plugin',
                                     include_policy_plugin=True)
        plugin.write_bytes(original)
        self.assertEqual(delivery.digest(target / 'runtime' / private[1:]),
                         receipt['dependencies'][private]['sha256'])
        records = json.loads((target / 'installed-records.json').read_bytes())
        self.assertEqual(records['installed_library'], rows[:3])
        self.assertEqual(records['config_parents'], [rows[4], rows[3]])
        self.assertEqual(records['runtime_manifest']['sha256'], delivery.digest(target / 'runtime-manifest.json'))
        self.assertEqual(records['config_example']['sha256'], delivery.digest(staged))
        example = target / 'examples/sudo.conf'
        self.assertEqual(example.read_bytes(), config)
        self.assertFalse((target / 'images').exists())
        self.assertFalse((target / 'vm-inputs.json').exists())
        vm_build = self.root / 'cli-build'
        vm_output = self.root / 'vm'
        self.write(vm_build, 'src/startup/mldr/mldr', b'other build', 0o755)
        with self.assertRaisesRegex(ValueError, 'VM build loader differs'):
            delivery.package_runtime(self.stage, self.runtime, self.build, receipt, vm_output, vm_build=vm_build)
        self.assertFalse((vm_output / 'runtime-manifest.json').exists())
        self.assertFalse((vm_output / 'images').exists())
        self.assertEqual(loader.read_bytes(), b'installed loader')
        with self.assertRaisesRegex(ValueError, 'separate'):
            delivery.package_runtime(self.stage, self.runtime, self.build, receipt, vm_build / 'out', vm_build=vm_build)

        spec = importlib.util.spec_from_file_location('installed_pair', RECIPE / 'initial-macho/contract.py')
        api = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(api)
        tree = target / 'runtime'
        pair = api.installed_inputs(records, manifest, tree, example)
        self.assertEqual(pair['installed_library'][1], (tree / system[1:]).read_bytes())
        self.assertEqual(pair['installed_config'][1], config)
        with self.assertRaisesRegex(ValueError, 'runtime manifest'):
            api.installed_inputs(records, dict(manifest, bytes=manifest['bytes'] + 1), tree, example)
        with self.assertRaisesRegex(ValueError, 'configuration example'):
            api.installed_inputs(dict(records, config_example={}), manifest, tree, example)
        other = self.root / 'other'
        self.write(other, system[1:], b'other build')
        with self.assertRaisesRegex(ValueError, 'installed library differs'):
            api.installed_inputs(records, manifest, other, example)
        with self.assertRaises(FileExistsError):
            package()
        command = [sys.executable, '-I', '-B', str(RECIPE / 'delivery.py'), 'inspect',
                   '--stage', str(self.stage), '--runtime-root', str(self.runtime),
                   '--build', str(self.build), '--package-runtime', str(target)]
        refused = subprocess.run(command, capture_output=True, text=True, timeout=10)
        self.assertEqual(refused.returncode, 1)
        self.assertEqual(refused.stderr, '')
        report = json.loads(refused.stdout)
        self.assertIn('Runtime packaging failed', report['blockers'][0])
        self.assertEqual(report['dependencies'], receipt['dependencies'])
        for index, key, value in ((2, 'uid', 1000), (4, 'target', 'different')):
            target = self.root / key
            original = rows[index][key]
            rows[index][key] = value
            catalog.write_text(json.dumps(core))
            with self.assertRaisesRegex(ValueError, 'installed .* differ'):
                package()
            self.assertFalse((target / 'runtime-manifest.json').exists())
            rows[index][key] = original
        target = self.root / 'malformed'
        catalog.write_text(json.dumps(dict(core, entries=[None])))
        with self.assertRaisesRegex(ValueError, 'expected installed core declarations'):
            package()
        catalog.write_text(json.dumps(core))
        # A correct load graph alone cannot attest to the inspected installation.
        for name, mode in (('usr/sbin/visudo', 0o644), ('etc/sudoers.d', 0o700)):
            with self.subTest(name=name):
                target = self.root / ('changed-' + Path(name).name)
                path = self.stage / name
                path.chmod(mode)
                try:
                    with self.assertRaisesRegex(ValueError, 'Stage changed after inspection: /' + name):
                        package()
                finally:
                    path.chmod(receipt['files'][name]['mode'])
                self.assertFalse((target / 'runtime-manifest.json').exists())
                self.assertFalse((target / 'installed-records.json').exists())
        target = self.root / 'changed-mode'
        staged.chmod(0o600)
        with self.assertRaisesRegex(ValueError, 'mode changed'):
            package()
        staged.chmod(0o644)
        target = self.root / 'changed-config'
        staged.write_bytes(config + b'changed')
        with self.assertRaisesRegex(ValueError, 'configuration changed'):
            package()
        self.assertFalse((target / 'runtime-manifest.json').exists())
        staged.write_bytes(config)
        target = self.root / 'mismatch'
        self.write(self.stage, private[1:], image(kind=6, install_name=private))
        with self.assertRaisesRegex(ValueError, 'dependency changed'):
            package()
        self.assertFalse((target / 'runtime-manifest.json').exists())

    def test_native_packaging_failure_preserves_json_and_withholds_manifest(self):
        output = self.root / 'vm'
        argv = ['delivery.py', 'inspect', '--stage', str(self.stage), '--runtime-root', str(self.runtime),
                '--build', str(self.build), '--package-runtime', str(output), '--vm-build', str(self.build)]
        report = io.StringIO()
        with patch.object(sys, 'argv', argv), contextlib.redirect_stdout(report), \
                patch.object(delivery, 'package_runtime', side_effect=RuntimeError('unresolved runtime dependency')):
            self.assertEqual(delivery.main(), 1)
        self.assertEqual(json.loads(report.getvalue())['blockers'],
                         ['Runtime packaging failed: unresolved runtime dependency'])
        self.assertFalse((output / 'runtime-manifest.json').exists())

    def test_vm_build_requires_explicit_runtime_output(self):
        result = subprocess.run([sys.executable, '-I', '-B', str(RECIPE / 'delivery.py'),
                                 'inspect', '--vm-build', str(self.build)],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertIn('--vm-build requires --package-runtime', result.stderr)

    def test_package_output_cannot_change_inspection_inputs(self):
        receipt = self.inspect()
        for source in (self.stage, self.runtime, self.build):
            with self.subTest(source=source), self.assertRaisesRegex(ValueError, 'separate'):
                delivery.package_runtime(self.stage, self.runtime, self.build, receipt, source / 'output')
            self.assertFalse((source / 'output').exists())
        copied = self.root / 'copy'
        copied.mkdir()
        result = subprocess.run([sys.executable, '-I', '-B', str(RECIPE / 'delivery.py'), 'inspect',
            '--stage', str(self.stage), '--runtime-root', str(self.runtime), '--build', str(self.build),
            '--copied-runtime-root', str(copied), '--package-runtime', str(copied / 'output')],
            capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertIn('--copied-runtime-root', result.stderr)
        self.assertEqual(list(copied.iterdir()), [])

    def test_system_stage_requires_shared_pam_directory_mode(self):
        directory = self.stage / 'etc/pam.d'
        directory.chmod(0o700)
        self.assertIn('Expected staged directory /etc/pam.d with mode 0755', self.inspect()['blockers'])
        self.assertEqual(directory.stat().st_mode & 0o7777, 0o700)

    def test_system_stage_requires_the_declared_policy_directory(self):
        directory = self.stage / 'etc/sudoers.d'
        expected = 'Expected staged directory /etc/sudoers.d with mode 0750'
        directory.chmod(0o755)
        self.assertIn(expected, self.inspect()['blockers'])
        directory.rmdir()
        self.assertIn(expected, self.inspect()['blockers'])
        directory.symlink_to('pam.d')
        self.assertIn(expected, self.inspect()['blockers'])

    def test_fresh_policy_and_distribution_copy_match_the_build(self):
        policy = self.stage / 'etc/sudoers'
        expected = 'Staged /etc/sudoers differs from its build receipt'
        copy = self.stage / 'etc/sudoers.dist'
        for path in (policy, copy):
            path.unlink()
            self.write(path.parent, path.name, b'changed policy\n', 0o440)
            # A changed policy fails even if the two copies match each other.
            self.assertIn(expected, self.inspect()['blockers'])

    def test_fresh_policy_requires_regular_files_and_record(self):
        path = self.stage / 'etc/sudoers.dist'
        expected = 'Staged /etc/sudoers differs from its build receipt'
        path.chmod(0o640)
        self.assertIn(expected, self.inspect()['blockers'])
        path.unlink()
        path.symlink_to('sudoers')
        self.assertIn(expected, self.inspect()['blockers'])
        path.unlink()
        self.write(self.stage, 'etc/sudoers.dist', b'fixture policy\n', 0o440)
        self.assertEqual(self.inspect()['blockers'], [])
        receipt = self.build / 'build-configuration.json'
        record = json.loads(receipt.read_text())
        self.assertEqual(record.pop('sudoers'), {'path': '/etc/sudoers', 'mode': 0o440,
                                                'sha256': delivery.digest(path)})
        receipt.write_text(json.dumps(record))
        self.assertIn(expected, self.inspect()['blockers'])

    def test_fresh_policy_directory_cannot_add_unrecorded_inputs(self):
        self.write(self.stage, 'etc/sudoers.d/extra', b'# fixture only\n', 0o440)
        self.assertIn('Expected empty staged directory /etc/sudoers.d', self.inspect()['blockers'])

    def test_staged_state_requires_the_installed_directory_layout(self):
        for name, mode in (('var/db/sudo', 0o711), ('var/db/sudo/lectured', 0o700), ('var/run/sudo', 0o711)):
            with self.subTest(name=name):
                path = self.stage / name
                path.chmod(0o755)
                self.assertIn(f'Expected staged directory /{name} with mode {mode:04o}', self.inspect()['blockers'])
                path.chmod(mode)
        (self.stage / 'var/run/sudo').rmdir()
        self.assertIn('Expected staged directory /var/run/sudo with mode 0711', self.inspect()['blockers'])

    def test_only_the_fresh_stage_must_be_free_of_runtime_state(self):
        for name in ('var/db/sudo', 'var/db/sudo/lectured', 'var/run/sudo'):
            with self.subTest(name=name):
                extra = self.stage / name / 'unexpected'
                extra.touch()
                self.assertIn('Unexpected staged state: /' + name + '/unexpected', self.inspect()['blockers'])
                extra.unlink()

    def test_system_configuration_is_bound_before_delivery(self):
        config = self.stage / 'etc/sudo.conf'
        expected = 'Staged /etc/sudo.conf differs from its build receipt'
        original = config.read_bytes()
        config.write_bytes(original.upper())
        self.assertIn(expected, self.inspect()['blockers'])
        config.write_bytes(original)
        config.chmod(0o600)
        self.assertIn(expected, self.inspect()['blockers'])
        config.chmod(0o644)
        self.assertEqual(self.inspect()['blockers'], [])
        path = self.build / 'build-configuration.json'
        receipt = json.loads(path.read_text())
        self.assertEqual(receipt.pop('sudo_configuration'),
                         {'path': '/etc/sudo.conf', 'mode': 0o644, 'sha256': delivery.digest(config)})
        path.write_text(json.dumps(receipt))
        self.assertIn(expected, self.inspect()['blockers'])

    def test_startup_inputs_include_the_resolved_shell_loader_and_id(self):
        startup = delivery.inspect_startup(self.runtime)
        self.assertFalse(startup['guest_execution'] or startup['replacement_qualified'])
        self.assertEqual(startup['blockers'], [])
        files = startup['dependencies']
        self.assertEqual(self.inspect()['startup_dependencies'], files)
        self.assertEqual(set(files), {'/bin/sh', '/usr/bin/id', '/bin/cat', '/usr/bin/stat',
                                     '/bin/zsh', '/usr/lib/libiconv.2.dylib', '/usr/lib/libcharset.1.dylib',
                                     '/usr/libexec/darling/vchroot',
                                     '/sbin/launchd', '/usr/libexec/shellspawn', '/usr/lib/libbsm.0.dylib',
                                     '/bin/launchctl', '/usr/lib/system/libxpc.dylib', '/usr/lib/libedit.3.dylib',
                                     '/System/Library/Frameworks/CoreFoundation.framework/Versions/A/CoreFoundation',
                                     '/usr/lib/libicucore.A.dylib',
                                     '/usr/lib/libSystem.B.dylib',
                                     '/usr/lib/libncurses.5.4.dylib', '/usr/lib/dyld'})
        self.assertEqual(files['/bin/sh']['path'], '/bin/bash')
        self.assertEqual(files['/usr/bin/stat']['path'], '/bin/stat')
        self.assertEqual(files['/usr/bin/id']['sha256'], delivery.digest(self.runtime / 'usr/bin/id'))

    def test_missing_startup_inputs_cannot_be_supplied_by_the_later_stage(self):
        for name in ('usr/libexec/darling/vchroot', 'sbin/launchd',
                     'bin/zsh', 'usr/lib/libiconv.2.dylib', 'usr/lib/libcharset.1.dylib',
                     'usr/libexec/shellspawn', 'usr/lib/libbsm.0.dylib',
                     'bin/launchctl', 'usr/lib/libicucore.A.dylib',
                     'bin/bash', 'usr/bin/id', 'bin/cat', 'bin/stat', 'usr/lib/libncurses.5.4.dylib'):
            with self.subTest(name=name):
                runtime, staged = self.runtime / name, self.stage / name
                staged.parent.mkdir(exist_ok=True, parents=True)
                runtime.rename(staged)
                try:
                    startup = delivery.inspect_startup(self.runtime)
                    self.assertTrue(any(name in reason for reason in startup['blockers']))
                finally:
                    staged.rename(runtime)
        (self.runtime / 'usr/bin/id').unlink()
        self.assertTrue(any('Guest startup:' in reason and '/usr/bin/id' in reason
                            for reason in self.inspect()['blockers']))

    def test_shellspawn_service_must_match_before_staging(self):
        service = self.runtime / SERVICE
        self.assertEqual(self.inspect()['shellspawn_plist']['sha256'], delivery.digest(SOURCE))
        self.write(self.stage, SERVICE, SOURCE.read_bytes())
        service.unlink()
        for state in ('missing', 'changed', 'missing parent'):
            with self.subTest(state=state):
                if state == 'changed':
                    service.write_bytes(SOURCE.read_bytes().replace(b'/usr/libexec/shellspawn', b'/bin/sh'))
                elif state == 'missing parent':
                    service.parent.rename(self.runtime / 'removed-jobs')
                for result in (delivery.inspect_startup(self.runtime), self.inspect()):
                    self.assertTrue(any(SERVICE in reason for reason in result['blockers']))
                    self.assertIsNone(result['shellspawn_plist'])

    def test_launchd_requires_bsm_and_its_matching_install_name(self):
        system = '/usr/lib/libSystem.B.dylib'
        bsm = '/usr/lib/libbsm.0.dylib'
        self.write(self.runtime, 'sbin/launchd', image(system), 0o755)
        self.assertIn('required library', delivery.inspect_startup(self.runtime)['blockers'][0])
        self.write(self.runtime, 'sbin/launchd', image(system, bsm), 0o755)
        self.write(self.runtime, bsm[1:], image(kind=6, install_name=system))
        self.assertIn('install name', delivery.inspect_startup(self.runtime)['blockers'][0])

    def test_helper_and_state_commands_require_libsystem_and_execute_bits(self):
        for name, target in (('/usr/libexec/darling/vchroot', 'usr/libexec/darling/vchroot'),
                             ('/usr/libexec/shellspawn', 'usr/libexec/shellspawn'),
                             ('/bin/cat', 'bin/cat'), ('/usr/bin/stat', 'bin/stat')):
            for mode, data, reason in ((0o755, image(), 'required library'),
                                       (0o644, image('/usr/lib/libSystem.B.dylib'), 'execute bits')):
                with self.subTest(name=name, mode=mode):
                    self.write(self.runtime, target, data, mode)
                    problems = delivery.inspect_startup(self.runtime)['blockers']
                    self.assertEqual(len(problems), 1)
                    self.assertIn(name, problems[0])
                    self.assertIn(reason, problems[0])
            self.write(self.runtime, target, image('/usr/lib/libSystem.B.dylib'), 0o755)

    def test_startup_requires_matching_direct_and_transitive_library_images(self):
        system = '/usr/lib/libSystem.B.dylib'
        kernel = '/usr/lib/system/libsystem_kernel.dylib'
        curses = '/usr/lib/libncurses.5.4.dylib'
        self.write(self.runtime, system[1:], image(kernel, kind=6, install_name=system))
        target = self.write(self.runtime, 'usr/lib/system/kernel.dylib', image(kind=6, install_name=kernel))
        (self.runtime / kernel[1:]).symlink_to(target.name)
        valid = self.inspect()
        self.assertEqual(valid['blockers'], [])
        for section in ('startup_dependencies', 'dependencies'):
            self.assertEqual(valid[section][kernel]['path'], '/usr/lib/system/kernel.dylib')
        for name, data in ((curses, image(kind=6, install_name=system)),
                           (kernel, image(system)), (kernel, image(kind=6))):
            with self.subTest(name=name):
                path = self.runtime / name[1:]
                previous = path.read_bytes()
                path.write_bytes(data)
                try:
                    for result in (delivery.inspect_startup(self.runtime), self.inspect()):
                        self.assertNotIn(name, result['dependencies'])
                        self.assertTrue(any('install name' in reason and name in reason
                                            for reason in result['blockers']))
                finally:
                    path.write_bytes(previous)

    def test_startup_rejects_a_library_or_non_executable_command(self):
        for data, mode in ((image(kind=6), 0o755), (image(), 0o644)):
            with self.subTest(mode=mode):
                self.write(self.runtime, 'usr/bin/id', data, mode)
                self.assertTrue(any('/usr/bin/id' in problem for problem in self.inspect()['blockers']))

    def test_stopped_prefix_inventory_binds_runtime_and_literal_aliases(self):
        receipt = self.inspect()
        rows = delivery.copied_runtime_manifest(receipt, self.runtime).splitlines()
        self.assertIn('link\t/bin/sh\tbash\t-', rows)
        self.assertIn('link\t/usr/bin/stat\t../../bin/stat\t-', rows)
        self.assertIn('dir\t/usr/bin\t-\t-', rows)
        self.assertFalse(any('/usr/bin/sudo\t' in line for line in rows))
        self.assertEqual([row.split('\t')[1] for row in rows if row.startswith('file\t')],
                         sorted({item['path'] for item in delivery.copied_runtime_inputs(receipt).values()}))
        command = self.runtime / 'bin/bash'
        command.chmod(0o644)
        with self.assertRaisesRegex(ValueError, 'runtime mode'):
            delivery.copied_runtime_manifest(receipt, self.runtime)
        command.chmod(0o755)
        command.write_bytes(b'stale')
        with self.assertRaisesRegex(ValueError, 'runtime changed'):
            delivery.copied_runtime_manifest(receipt, self.runtime)

    def test_copied_startup_detects_stale_library_with_identical_timestamp(self):
        copy = self.root / 'copy'
        shutil.copytree(self.runtime, copy, symlinks=True)
        command = [sys.executable, '-I', '-B', str(RECIPE / 'delivery.py'), 'inspect-startup',
                   '--runtime-root', str(self.runtime), '--copied-runtime-root', str(copy)]
        clean = subprocess.run(command, capture_output=True)
        self.assertEqual(clean.returncode, 0, clean.stderr)
        receipt = json.loads(clean.stdout)
        self.assertFalse(receipt['guest_execution'] or receipt['replacement_qualified'])
        self.assertIn('/bin/sh', receipt['copied_runtime'])
        same = subprocess.run(command[:-1] + [str(self.runtime)], capture_output=True)
        self.assertEqual(same.returncode, 2)
        self.assertIn(b'must be separate', same.stderr)
        name = 'usr/lib/libSystem.B.dylib'
        old = copy / name
        old.write_bytes(old.read_bytes() + b'old')
        os.utime(old, (0, 0))
        os.utime(self.runtime / name, (0, 0))
        result = subprocess.run(command, capture_output=True)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('Copied runtime bytes differ: /' + name, json.loads(result.stdout)['blockers'])
        self.assertTrue(old.read_bytes().endswith(b'old'))

    def test_copied_inputs_must_be_independent_of_all_installed_inputs(self):
        copy = self.root / 'copy'
        shutil.copytree(self.runtime, copy, symlinks=True)
        command = [sys.executable, '-I', '-B', str(RECIPE / 'delivery.py'), 'inspect-startup',
                   '--runtime-root', str(self.runtime), '--copied-runtime-root', str(copy)]
        # The fixture commands have identical bytes. Links within the prefix are fine.
        alias = copy / 'bin/stat'
        alias.unlink()
        os.link(copy / 'bin/cat', alias)
        self.assertEqual(subprocess.run(command, capture_output=True).returncode, 0)
        alias.unlink()
        os.link(self.runtime / 'bin/cat', alias)
        result = subprocess.run(command, capture_output=True)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('Copied runtime shares an installed file: /usr/bin/stat',
                      json.loads(result.stdout)['blockers'])
        self.assertTrue(alias.samefile(self.runtime / 'bin/cat'))

    def test_copy_checks_runtime_and_startup_inputs_without_requiring_staged_files(self):
        copy = self.root / 'copy'
        shutil.copytree(self.runtime, copy, symlinks=True)
        receipt = self.inspect()
        delivery.check_copied_runtime(receipt, copy, self.runtime)
        self.assertEqual(receipt['blockers'], [])
        self.assertNotIn('/usr/bin/sudo', receipt['copied_runtime'])
        for name, item in receipt['dependencies'].items():
            if item['source'] == 'runtime':
                self.assertEqual(receipt['copied_runtime'][name]['sha256'], item['sha256'])
        self.assertIn('/' + SERVICE, receipt['copied_runtime'])
        # The same bytes behind another guest target do not identify the installed alias.
        shutil.copy2(copy / 'bin/bash', copy / 'bin/other')
        (copy / 'bin/sh').unlink()
        (copy / 'bin/sh').symlink_to('/bin/other')
        (copy / 'usr/bin/id').chmod(0o644)
        (copy / SERVICE).unlink()
        changed = self.inspect()
        delivery.check_copied_runtime(changed, copy, self.runtime)
        self.assertIn('Copied runtime target differs: /bin/sh', changed['blockers'])
        self.assertIn('Copied command has no execute bits: /usr/bin/id', changed['blockers'])
        self.assertTrue(any(SERVICE in item for item in changed['blockers']))

    def test_runtime_only_cli_reports_missing_command_without_a_stage(self):
        command = [sys.executable, '-I', '-B', str(RECIPE / 'delivery.py'),
                   'inspect-startup', '--runtime-root', str(self.runtime)]
        def run(*args):
            return subprocess.run([*command, *args], capture_output=True, text=True, timeout=10)
        result = run()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), delivery.inspect_startup(self.runtime))
        (self.runtime / 'usr/bin/id').unlink()
        result = run()
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn('/usr/bin/id', json.loads(result.stdout)['blockers'][0])
        self.assertEqual(run('--stage', str(self.stage)).returncode, 2)

    def test_unavailable_or_mismatched_loader_blocks_delivery(self):
        loader = self.runtime / 'usr/lib/dyld'
        loader.unlink()
        self.assertIn('Missing guest dependency: /usr/lib/dyld', self.inspect()['blockers'])
        for data in (image(kind=6), image(kind=7, linker_commands=[(0xF, '/usr/lib/other')])):
            loader.write_bytes(data)
            self.assertTrue(any('/usr/lib/dyld' in reason for reason in self.inspect()['blockers']))
        loader.write_bytes(image(kind=7))
        self.write(self.stage, 'usr/sbin/visudo', image(linker_commands=[(0xE, '/other')]))
        self.receipt()
        self.assertIn('Unexpected dynamic linker command: /usr/sbin/visudo', self.inspect()['blockers'])

    def test_missing_service_or_dependency_is_a_failure(self):
        for root, name in ((self.stage, 'etc/pam.d/sudo'), (self.runtime, 'usr/lib/pam/pam_opendirectory.so.2'),
                           (self.runtime, 'usr/lib/libpam.2.dylib'), (self.runtime, 'usr/lib/libSystem.B.dylib')):
            with self.subTest(name=name):
                path = root / name
                saved = path.read_bytes()
                path.unlink()
                self.assertTrue(self.inspect()['blockers'])
                self.write(root, name, saved)

    def test_changed_signed_file_or_build_configuration_is_rejected(self):
        for root, name in ((self.stage, 'usr/bin/sudo'), (self.build, 'config.h'),
                           (self.build, 'input-manifest.json'), (self.build, 'signing-manifest.json'),
                           (self.build, 'pam-policy.json')):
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

    def test_runtime_service_cannot_replace_required_staged_production_policy(self):
        (self.stage / 'etc/pam.d/sudo').unlink()
        self.write(self.runtime, 'private/etc/pam.d/sudo', pam_policy.policy_bytes())
        (self.runtime / 'etc').symlink_to('/private/etc')
        label, path, resolved = delivery.virtual_file([('runtime', self.runtime)], '/etc/pam.d/sudo')
        self.assertEqual((label, resolved), ('runtime', '/private/etc/pam.d/sudo'))
        self.assertEqual(path, self.runtime / 'private/etc/pam.d/sudo')
        result = self.inspect()
        self.assertTrue(result['blockers'])

    def test_extra_image_and_changed_recorded_runtime_are_rejected(self):
        for contents in (image(), universal((0x01000007, 3, image()))):
            extra = self.write(self.stage, 'usr/libexec/sudo/extra.dylib', contents)
            with self.assertRaises(ValueError):
                self.inspect()
            extra.unlink()
        inputs = json.loads((self.build / 'input-manifest.json').read_text())
        inputs['runtime']['files']['libexec/darling/usr/lib/libSystem.B.dylib'] = '0' * 64
        (self.build / 'input-manifest.json').write_text(json.dumps(inputs))
        self.receipt()
        with self.assertRaises(ValueError):
            self.inspect()

    def test_universal_dependency_receipt_hashes_the_complete_file(self):
        library = image(kind=6, install_name='/usr/lib/libSystem.B.dylib')
        contents = universal((0x01000007, 3, library), (0x0100000C, 3, b'unselected slice'))
        path = self.write(self.runtime, 'usr/lib/libSystem.B.dylib', contents)
        result = self.inspect()
        self.assertEqual(result['blockers'], [])
        self.assertEqual(result['dependencies']['/usr/lib/libSystem.B.dylib']['sha256'],
                         delivery.digest(path))
        inputs = json.loads((self.build / 'input-manifest.json').read_text())
        inputs['runtime']['files']['libexec/darling/usr/lib/libSystem.B.dylib'] = delivery.digest(path)
        (self.build / 'input-manifest.json').write_text(json.dumps(inputs))
        self.receipt()
        path.write_bytes(contents.replace(b'unselected slice', b'modified--slice!'))
        with self.assertRaisesRegex(ValueError, 'runtime differs'):
            self.inspect()

    def test_unresolved_context_and_malformed_images_block_delivery(self):
        path = self.runtime / 'usr/lib/libSystem.B.dylib'
        missing = image('@rpath/missing.dylib', kind=6, install_name='/usr/lib/libSystem.B.dylib')
        for data in (missing, b'not an image',
                     struct.pack('<8I', 0xFEEDFACF, 0x01000007, 3, 2, 1, 8, 0, 0) + struct.pack('<II', 12, 0)):
            path.write_bytes(data)
            self.assertTrue(self.inspect()['blockers'])

    def test_fresh_and_existing_file_install_preserve_state_and_rollback(self):
        result = delivery.rehearse(self.stage)
        self.assertEqual([row['scenario'] for row in result['scenarios']], ['fresh', 'existing'])
        self.assertTrue(all(row['rollback_matches'] for row in result['scenarios']))
        self.assertFalse(result['replacement_qualified'])

    def test_cli_rehearsal_keeps_guest_links_and_private_configuration(self):
        target, backup = self.root / 'target', self.root / 'backup'
        target.mkdir()
        backup.mkdir()
        for name in ('etc', 'var'):
            (target / name).symlink_to('private/' + name)
        self.write(target, 'private/etc/sudo.conf', b'local settings')
        self.write(target, 'private/var/db/sudo/preserved-state', b'local state')
        self.write(target, 'usr/bin/sudo', b'shim', 0o755)
        before = delivery.inventory(target)
        change = delivery.apply_files(self.stage, target, backup)
        self.assertIn('private/etc/sudoers', change['files'])
        self.assertEqual((target / 'etc/sudoers').read_bytes(), b'fixture policy\n')
        self.assertEqual((target / 'etc/sudo.conf').read_bytes(), b'local settings')
        self.assertEqual((target / 'var/db/sudo/preserved-state').read_bytes(), b'local state')
        self.assertEqual(os.readlink(target / 'etc'), 'private/etc')
        self.assertEqual(os.readlink(target / 'var'), 'private/var')
        delivery.rollback_files(target, backup, change)
        self.assertEqual(delivery.inventory(target), before)

    def test_cli_rehearsal_refuses_partial_or_redirected_layout_before_copy(self):
        target, backup = self.root / 'target', self.root / 'backup'
        target.mkdir()
        backup.mkdir()
        (target / 'etc').symlink_to('private/etc')
        (target / 'private/etc').mkdir(parents=True)
        (target / 'private/var').mkdir()
        (target / 'alternate').mkdir()
        for invalid in ('missing', 'wrong', 'indirect'):
            with self.subTest(layout=invalid):
                if invalid == 'wrong':
                    (target / 'var').symlink_to('alternate')
                elif invalid == 'indirect':
                    (target / 'var').unlink()
                    (target / 'var').symlink_to('private/var')
                    (target / 'private').rename(target / 'saved')
                    (target / 'private').symlink_to('saved')
                before = delivery.inventory(target)
                with self.assertRaises(ValueError):
                    delivery.apply_files(self.stage, target, backup)
                self.assertEqual(delivery.inventory(target), before)
                self.assertEqual(delivery.inventory(backup), {})

    def test_new_directory_modes_match_stage_under_restrictive_umask(self):
        target, backup = self.root / 'target', self.root / 'backup'
        backup.mkdir()
        (target / 'etc').mkdir(parents=True)
        (target / 'etc').chmod(0o700)
        directory = self.stage / 'etc/sudoers.d'
        before = delivery.inventory(target)
        previous = os.umask(0o077)
        try:
            change = delivery.apply_files(self.stage, target, backup)
        finally:
            os.umask(previous)
        self.assertEqual(delivery.entry(target / 'etc/sudoers.d'), delivery.entry(directory))
        self.assertEqual(delivery.entry(target / 'etc'), before['etc'])
        delivery.rollback_files(target, backup, change)
        self.assertEqual(delivery.inventory(target), before)

    def test_rollback_refuses_changed_cli_link_before_restoring_any_file(self):
        target, backup = self.root / 'target', self.root / 'backup'
        backup.mkdir()
        for name in ('etc', 'var'):
            (target / 'private' / name).mkdir(parents=True)
            (target / name).symlink_to('private/' + name)
        change = delivery.apply_files(self.stage, target, backup)
        (target / 'etc').unlink()
        (target / 'etc').symlink_to('private/var')
        before = delivery.inventory(target)
        with self.assertRaises(ValueError):
            delivery.rollback_files(target, backup, change)
        self.assertEqual(delivery.inventory(target), before)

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
        sdk = 'Developer/Platforms/MacOSX.platform/Developer/SDKs/MacOSX.sdk'
        self.write(self.root / 'darling', sdk + '/SDKSettings.json', b'{"Version":"10.13"}')
        self.write(source, 'configure',
                   b'#!/bin/sh\ntest -z "${LIBRARY_PATH+x}" || exit 1\nprintf "%s\\n" "$LDFLAGS" "$@"\n', 0o755)
        env = dict(os.environ, DARLING_SRC=str(self.root / 'darling'),
                   DARLING_PREFIX=str(self.runtime), SUDO_SRC=str(source), BUILD_DIR=str(self.build))
        for layout, prefix in (('isolated', '/opt/sudo-upstream'), ('system', '/usr')):
            result = subprocess.run(['sh', str(RECIPE / 'configure-sudo.sh')],
                                    env=dict(env, SUDO_LAYOUT=layout, LIBRARY_PATH='/host/lib'),
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(f'-Wl,-syslibroot,{self.runtime}/libexec/darling -Wl,-sdk_version,10.13',
                          result.stdout.splitlines())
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
