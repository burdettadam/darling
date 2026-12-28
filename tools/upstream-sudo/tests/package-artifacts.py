#!/usr/bin/env python3
"""Native Debian-format controls; no package install, guest or qualification."""
import copy
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

sys.dont_write_bytecode = True
RECIPE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RECIPE))
import package_artifacts as artifacts
import package_producer as producer
import package_candidate as candidate
import delivery

spec = importlib.util.spec_from_file_location('artifact_runner', RECIPE / 'run-package-artifacts.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
spec = importlib.util.spec_from_file_location('delivery_fixtures', RECIPE / 'tests/delivery.py')
fixtures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fixtures)
DPKG = sys.argv.pop(1) if len(sys.argv) == 2 else artifacts.DPKG_DEB


class DebianArchives(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='sudo-native-archive-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.work, self.checkout, self.source = [self.root / name for name in ('work', 'checkout', 'source')]
        for path in (self.work, self.checkout, self.source):
            path.mkdir()
        (self.work / 'results').mkdir()
        self.stage = self.work / 'sudo-system-stage'
        self.stage.mkdir()
        for name, content, mode in (
            ('usr/bin/sudo', b'synthetic signed sudo bytes\n', 0o4755),
            ('usr/sbin/visudo', b'synthetic signed visudo bytes\n', 0o755),
            ('usr/libexec/sudo/sudoers.so', b'synthetic signed policy plugin\n', 0o644),
            ('etc/sudo.conf', b'# reviewed default configuration\n', 0o644),
            ('etc/sudoers', b'root ALL=(ALL:ALL) ALL\n', 0o440),
            ('etc/pam.d/sudo', b'auth required pam_fixture.so\n', 0o644),
            ('usr/share/sudo/file with spaces', b'archive name control\n', 0o644)):
            path = self.stage / name
            producer.create_parents(self.stage, path.parent)
            path.write_bytes(content)
            path.chmod(mode)
        (self.stage / 'usr/bin/sudoedit').symlink_to('sudo')
        state = self.stage / 'var/db/sudo'
        producer.create_parents(self.stage, state.parent)
        state.mkdir()
        state.chmod(0o700)
        files = delivery.inventory(self.stage)
        self.selected = {'format': 1, 'kind': 'sudo-cli-package-selection', 'package': 'darling-cli',
            'component': 'cli', 'architecture': 'x86_64', 'package_manager_qualified': False,
            'work': str(self.work), 'verified_checkout': str(self.checkout), 'source': str(self.source),
            'source_sha': 'a' * 40, 'run_id': '1:1', 'system_inventory_sha256': 'b' * 64,
            'runtime_receipt_sha256': 'c' * 64, 'stage': str(self.stage), 'files': files,
            'destinations': {name: producer.package_path(name) for name in files}}
        self.selected['conffiles'] = sorted('/' + self.selected['destinations'][name]
            for name, value in files.items() if name.startswith('etc/') and value['kind'] == 'file')
        self.selection = self.root / 'selection.json'
        self.selection.write_text(json.dumps(self.selected))
        self.package = self.root / 'package'
        self.package.mkdir()
        for name, value in files.items():
            source, target = self.stage / name, self.package / self.selected['destinations'][name]
            producer.create_parents(self.package, target.parent)
            if value['kind'] == 'directory':
                target.mkdir(exist_ok=True)
                target.chmod(value['mode'])
            elif value['kind'] == 'symlink':
                target.symlink_to(value['target'])
            else:
                shutil.copyfile(source, target)
                target.chmod(value['mode'])
        control = self.package / 'DEBIAN'
        # dpkg-deb requires a traversable control directory even under umask 077.
        producer.create_parents(self.package, control)
        (control / 'control').write_text('Package: darling-cli\nVersion: 1.2.3-1\nArchitecture: all\n'
            'Maintainer: Fixture <fixture@example.invalid>\nDescription: Native archive control\n'
            'Depends: darling-system, darling-cli-gui-common, darling-cli-python2-common\n')
        (control / 'conffiles').write_text(''.join(name + '\n' for name in self.selected['conffiles']))
        self.archive = self.root / 'darling-cli_1.2.3-1_all.deb'
        self.build()

    def build(self, root=None, output=None):
        subprocess.run([DPKG, '--root-owner-group', '-Znone', '--build', str(root or self.package),
                        str(output or self.archive)], check=True, capture_output=True)

    def inspect(self, archives=None):
        return artifacts.inspect_payloads(self.selected, archives or [self.archive], dpkg=DPKG)

    def rewrite_tar(self, name, change, path=None):
        """Corrupt a dpkg-built fixture while retaining its actual native format."""
        path = path or self.archive
        data = path.read_bytes()
        parts, offset = [], 8
        while offset < len(data):
            header = data[offset:offset + 60]
            size = int(header[48:58])
            content = data[offset + 60:offset + 60 + size]
            if header[:16].decode().strip().removesuffix('/') == name:
                with tarfile.open(fileobj=io.BytesIO(content), mode='r:') as archive:
                    members = [(copy.copy(item), archive.extractfile(item).read() if item.isfile() else None)
                               for item in archive]
                change(members)
                output = io.BytesIO()
                with tarfile.open(fileobj=output, mode='w', format=tarfile.USTAR_FORMAT) as archive:
                    for item, payload in members:
                        if payload is not None:
                            item.size = len(payload)
                        archive.addfile(item, io.BytesIO(payload) if payload is not None else None)
                content = output.getvalue()
                header = header[:48] + str(len(content)).encode().ljust(10) + header[58:]
            parts.append(header + content + (b'\n' if len(content) % 2 else b''))
            offset += 60 + size + size % 2
        path.write_bytes(b'!<arch>\n' + b''.join(parts))

    def companion(self, name, *, kind='directory', mode=0o755):
        root = Path(tempfile.mkdtemp(prefix='companion-', dir=self.root))
        control = root / 'DEBIAN'
        producer.create_parents(root, control)
        (control / 'control').write_text('Package: darling-system\nVersion: 1.2.3-1\nArchitecture: all\n'
            'Maintainer: Fixture <fixture@example.invalid>\nDescription: Companion archive control\n')
        target = root / name
        producer.create_parents(root, target.parent)
        if kind == 'directory':
            target.mkdir()
            target.chmod(mode)
        elif kind == 'symlink':
            target.symlink_to('/another-runtime')
        else:
            target.write_bytes(b'conflicting directory object')
            target.chmod(mode)
        output = self.root / 'darling-system_1.2.3-1_all.deb'
        self.build(root=root, output=output)
        return output

    def change_sudo(self, **values):
        target = self.selected['destinations']['usr/bin/sudo']
        def mutate(members):
            for item, data in members:
                if item.name.removeprefix('./') == target:
                    for key, value in values.items():
                        setattr(item, key, value)
        self.rewrite_tar('data.tar', mutate)

    def test_real_dpkg_archive_preserves_bytes_numeric_owners_modes_links_and_config(self):
        receipt = self.inspect()
        self.assertFalse(receipt['guest_execution'])
        self.assertFalse(receipt['package_manager_qualified'])
        archive = receipt['archives'][0]
        sudo = archive['members'][self.selected['destinations']['usr/bin/sudo']]
        self.assertEqual((sudo['uid'], sudo['gid'], sudo['mode']), (0, 0, 0o4755))
        self.assertEqual(archive['conffiles'], self.selected['conffiles'])
        self.assertEqual(archive['members'][self.selected['destinations']['usr/bin/sudoedit']]['target'], 'sudo')
        self.assertIn('darling-system', archive['control']['depends'])
        self.assertEqual(archive['sha256'], artifacts.digest(self.archive))

    def test_changed_sudo_and_plugin_bytes_are_rejected(self):
        for guest in ('usr/bin/sudo', 'usr/libexec/sudo/sudoers.so'):
            path = self.package / self.selected['destinations'][guest]
            original = path.read_bytes()
            path.write_bytes(b'changed image')
            self.build()
            with self.subTest(guest=guest), self.assertRaisesRegex(ValueError, 'payload'):
                self.inspect()
            path.write_bytes(original)

    def test_setuid_and_private_configuration_modes_are_required(self):
        for guest, mode in (('usr/bin/sudo', 0o755), ('etc/sudoers', 0o644), ('var/db/sudo', 0o755)):
            path = self.package / self.selected['destinations'][guest]
            expected = self.selected['files'][guest]['mode']
            path.chmod(mode)
            self.build()
            with self.subTest(guest=guest), self.assertRaisesRegex(ValueError, 'mode differ'):
                self.inspect()
            path.chmod(expected)

    def test_wrong_numeric_uid_or_gid_in_native_tar_is_rejected(self):
        for key in ('uid', 'gid'):
            self.build()
            self.change_sudo(**{key: 60010})
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'ownership'):
                self.inspect()

    def test_changed_symlink_target_is_rejected(self):
        path = self.package / self.selected['destinations']['usr/bin/sudoedit']
        path.unlink()
        path.symlink_to('/outside/sudo')
        self.build()
        with self.assertRaisesRegex(ValueError, 'payload'):
            self.inspect()

    def test_missing_conffile_declaration_is_rejected(self):
        (self.package / 'DEBIAN/conffiles').write_text(self.selected['conffiles'][0] + '\n')
        self.build()
        with self.assertRaisesRegex(ValueError, 'configuration declarations'):
            self.inspect()

    def test_duplicate_normalized_tar_paths_are_rejected(self):
        def duplicate(members):
            item, data = next((item, data) for item, data in members if item.isfile())
            item = copy.copy(item)
            item.name = item.name.removeprefix('./')
            members.append((item, data))
        self.rewrite_tar('data.tar', duplicate)
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            self.inspect()

    def test_absolute_and_parent_traversal_members_are_rejected_without_extraction(self):
        for name in ('/outside', '../outside', './usr/../outside'):
            self.build()
            def append(members):
                item = tarfile.TarInfo(name)
                item.mode = 0o644
                members.append((item, b'outside'))
            self.rewrite_tar('data.tar', append)
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Unsafe'):
                self.inspect()
        self.assertFalse((self.root / 'outside').exists())

    def test_member_below_symlink_is_rejected(self):
        def append(members):
            link = tarfile.TarInfo('alias')
            link.type, link.linkname, link.mode = tarfile.SYMTYPE, '/outside', 0o777
            child = tarfile.TarInfo('alias/file')
            members.extend([(link, None), (child, b'outside')])
        self.rewrite_tar('data.tar', append)
        with self.assertRaisesRegex(ValueError, 'non-directory parent'):
            self.inspect()

    def test_hardlink_cycle_is_rejected(self):
        def append(members):
            for name, target in (('first', 'second'), ('second', 'first')):
                item = tarfile.TarInfo(name)
                item.type, item.linkname = tarfile.LNKTYPE, target
                members.append((item, None))
        self.rewrite_tar('data.tar', append)
        with self.assertRaisesRegex(ValueError, 'cycle'):
            self.inspect()

    def test_valid_native_hardlink_resolves_exact_bytes_and_metadata(self):
        target = self.selected['destinations']['usr/bin/sudo']
        def append(members):
            item = tarfile.TarInfo('usr/libexec/darling/usr/bin/sudo-link-control')
            item.type, item.linkname, item.mode = tarfile.LNKTYPE, target, 0o4755
            members.append((item, None))
        self.rewrite_tar('data.tar', append)
        receipt = self.inspect()
        resolved = artifacts.effective_file(receipt['archives'][0]['members'],
            'usr/libexec/darling/usr/bin/sudo-link-control')
        self.assertEqual(resolved['sha256'], self.selected['files']['usr/bin/sudo']['sha256'])

    def test_ambiguous_control_fields_and_duplicate_conffiles_are_rejected(self):
        for name, extra in (('control', b'Package: darling-core\n'),
                            ('conffiles', (self.selected['conffiles'][0] + '\n').encode())):
            self.build()
            def change(members):
                for index, (item, content) in enumerate(members):
                    if item.name.removeprefix('./') == name:
                        members[index] = (item, content + extra)
            self.rewrite_tar('control.tar', change)
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, '[Dd]uplicate'):
                self.inspect()

    def test_duplicate_or_truncated_ar_container_is_rejected(self):
        original = self.archive.read_bytes()
        for malformed in (original + original[8:72], original[:-1]):
            self.archive.write_bytes(malformed)
            with self.assertRaisesRegex(ValueError, 'Duplicate|Truncated'):
                self.inspect()

    def test_competing_package_owner_and_duplicate_package_are_rejected(self):
        other = self.root / 'other.deb'
        shutil.copyfile(self.archive, other)
        with self.assertRaisesRegex(ValueError, 'Multiple versions'):
            self.inspect([self.archive, other])
        control = self.package / 'DEBIAN/control'
        control.write_text(control.read_text().replace('Package: darling-cli', 'Package: darling-system'))
        self.build(output=other)
        with self.assertRaisesRegex(ValueError, 'competing package ownership'):
            self.inspect([self.archive, other])

    def test_compatible_shared_directories_are_bound_across_native_archives(self):
        name = self.selected['destinations']['var/db/sudo']
        other = self.companion(name, mode=0o700)
        receipt = self.inspect([self.archive, other])
        self.assertEqual(receipt['selected_payload_owners'][name], ['darling-cli', 'darling-system'])
        self.assertEqual(receipt['selected_directory_metadata'][name],
                         {'kind': 'directory', 'uid': 0, 'gid': 0, 'mode': 0o700,
                          'packages': ['darling-cli', 'darling-system']})
        self.assertEqual(receipt['selected_directory_metadata']['usr/libexec']['packages'],
                         ['darling-cli', 'darling-system'])

    def test_companion_archive_cannot_redirect_a_selected_parent(self):
        for name in ('usr/libexec/darling', self.selected['destinations']['usr/bin']):
            other = self.companion(name, kind='symlink')
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'ancestor.*conflicting'):
                self.inspect([self.archive, other])

    def test_companion_shared_directory_type_and_mode_must_match(self):
        name = self.selected['destinations']['var/db/sudo']
        for kind, mode in (('file', 0o700), ('directory', 0o755)):
            other = self.companion(name, kind=kind, mode=mode)
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, 'directory.*conflicting'):
                self.inspect([self.archive, other])

    def test_companion_shared_directory_numeric_owner_must_match(self):
        for name in ('usr/libexec', self.selected['destinations']['var/db/sudo']):
            for key in ('uid', 'gid'):
                other = self.companion(name, mode=0o700 if name.endswith('/sudo') else 0o755)
                def change(members):
                    for item, data in members:
                        if item.name.removeprefix('./').removesuffix('/') == name:
                            setattr(item, key, 60010)
                self.rewrite_tar('data.tar', change, other)
                with self.subTest(name=name, key=key), self.assertRaisesRegex(ValueError, 'ancestor.*conflicting'):
                    self.inspect([self.archive, other])

    def test_cli_implicit_parent_directory_metadata_is_required(self):
        for absent in (False, True):
            self.build()
            def change(members):
                index, item = next((index, item) for index, (item, data) in enumerate(members)
                                   if item.name.removeprefix('./').removesuffix('/') == 'usr/libexec')
                if absent:
                    del members[index]
                else:
                    item.mode = 0o777
            self.rewrite_tar('data.tar', change)
            with self.subTest(absent=absent), self.assertRaisesRegex(ValueError, 'ancestor'):
                self.inspect()

    def test_package_architecture_and_version_must_match_the_declared_scope(self):
        control = self.package / 'DEBIAN/control'
        control.write_text(control.read_text().replace('Architecture: all', 'Architecture: amd64'))
        self.build()
        with self.assertRaisesRegex(ValueError, 'architecture-all'):
            self.inspect()

    def test_archive_symlink_and_duplicate_argument_are_rejected(self):
        alias = self.root / 'alias.deb'
        alias.symlink_to(self.archive)
        with self.assertRaisesRegex(ValueError, 'canonical'):
            self.inspect([alias])
        with self.assertRaisesRegex(ValueError, 'unique archive'):
            self.inspect([self.archive, self.archive])

    def test_archive_changed_during_native_decode_is_rejected(self):
        original = artifacts.tar_entries
        def changed(path, argument, **kwargs):
            result = original(path, argument, **kwargs)
            if argument == '--fsys-tarfile':
                with path.open('ab') as stream:
                    stream.write(b'changed')
            return result
        with mock.patch.object(artifacts, 'tar_entries', side_effect=changed), \
                self.assertRaisesRegex(ValueError, 'changed during'):
            self.inspect()

    def test_production_inspector_rechecks_qualified_selection_before_and_after(self):
        with mock.patch.object(producer, 'load_selection', side_effect=[self.selected, dict(self.selected, run_id='2:1')]) as load, \
                self.assertRaisesRegex(ValueError, 'selection changed'):
            artifacts.inspect_artifacts(self.selection, [self.archive])
        self.assertEqual(load.call_count, 2)

    def test_production_inspector_does_not_bypass_canonical_sealed_inventory(self):
        report = {'receipt': {'status': 'passed', 'sha256': 'c' * 64},
            'gates': [{'gate': row[0], 'status': 'passed'} for row in producer.acceptance.REQUIREMENTS]}
        with mock.patch.object(producer.acceptance, 'collect', return_value=report), \
                mock.patch.object(producer, 'verify_sources') as sources, \
                mock.patch.object(producer.transaction, 'verified_system_inventory', side_effect=ValueError('sealed inventory drift')) as inventory, \
                mock.patch.object(artifacts, 'inspect_payloads') as decode, \
                self.assertRaisesRegex(ValueError, 'sealed inventory drift'):
            artifacts.inspect_artifacts(self.selection, [self.archive])
        sources.assert_called_once()
        inventory.assert_called_once_with(self.work, self.work / 'sudo-system-stage', Path('/usr/libexec/darling'),
                                         self.work / 'sudo-system-build', report)
        decode.assert_not_called()

    def test_cli_with_unqualified_selection_cannot_emit_archive_evidence(self):
        output = self.root / 'output.json'
        result = subprocess.run([sys.executable, str(RECIPE / 'package_artifacts.py'), '--selection', str(self.selection),
            '--archive', str(self.archive), '--output', str(output)], capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(output.exists())
        self.assertFalse((self.work / 'results/package-lifecycle.status').exists())

    def test_blocked_runner_does_not_copy_build_inspect_or_fill_lifecycle(self):
        report = {'receipt': {'status': 'passed', 'sha256': 'c' * 64}, 'gates': [
            {'gate': row[0], 'status': 'failed' if row[0] == 'Prefix lifecycle and shutdown' else 'passed'}
            for row in producer.acceptance.REQUIREMENTS]}
        published = io.StringIO()
        with contextlib.redirect_stdout(published), \
                mock.patch.object(runner.acceptance, 'collect', return_value=report), \
                mock.patch.object(runner, 'copy_sources') as source, mock.patch.object(runner, 'command') as build, \
                mock.patch.object(artifacts, 'inspect_artifacts') as inspect:
            self.assertEqual(runner.prepare(self.work, self.checkout, 'a' * 40, '1:1', {}), 1)
        source.assert_not_called()
        build.assert_not_called()
        inspect.assert_not_called()
        value = json.loads((self.work / 'package-artifacts/results/report.json').read_text())
        self.assertEqual(value['status'], 'blocked')
        self.assertEqual(value['commands'], [])
        self.assertFalse(value['guest_execution'])
        self.assertFalse(value['package_manager_qualified'])
        self.assertIsNone(value['support_scope']['observed_startup_mode'])
        self.assertEqual((self.work / 'results/package-artifacts.status').read_text(), 'blocked\n')
        self.assertFalse((self.work / 'package-artifacts/results/archives.json').exists())
        self.assertFalse((self.work / 'results/package-lifecycle.status').exists())
        public = json.loads(next(line.removeprefix('Debian artifact report: ')
            for line in published.getvalue().splitlines() if line.startswith('Debian artifact report: ')))
        self.assertEqual(public['status'], 'blocked')
        self.assertEqual(public['commands'], [])
        self.assertFalse(public['package_manager_qualified'])
        self.assertNotIn('tail (', published.getvalue())

    def test_changes_checksums_define_complete_new_archive_set(self):
        directory = self.root / 'outputs'
        directory.mkdir()
        path = directory / self.archive.name
        shutil.copyfile(self.archive, path)
        changes = directory / 'darling.changes'
        changes.write_text('Source: darling\nVersion: 1.2.3-1\nBinary: darling-cli\nChecksums-Sha256:\n '
            + artifacts.digest(path) + ' ' + str(path.stat().st_size) + ' ' + path.name + '\nFiles:\n '
            + '0' * 32 + ' ' + str(path.stat().st_size) + ' misc optional ' + path.name + '\n')
        archives, metadata = runner.changed_archives(directory)
        self.assertEqual(archives, [path])
        self.assertEqual(metadata['version'], '1.2.3-1')
        changes.write_text(changes.read_text().replace(artifacts.digest(path), '0' * 64))
        with self.assertRaisesRegex(ValueError, 'checksum'):
            runner.changed_archives(directory)
        changes.write_text(changes.read_text().replace('0' * 64, artifacts.digest(path)))
        shutil.copyfile(path, directory / 'unlisted.deb')
        with self.assertRaisesRegex(ValueError, 'omitted'):
            runner.changed_archives(directory)


class CandidateArchives(unittest.TestCase):
    """Real dpkg containers and compiled ELF bytes; nothing is installed/run."""
    build = DebianArchives.build
    rewrite_tar = DebianArchives.rewrite_tar

    @classmethod
    def setUpClass(cls):
        cls.native_directory = tempfile.TemporaryDirectory(prefix='sudo-package-elf-')
        cls.addClassCleanup(cls.native_directory.cleanup)
        image = Path(cls.native_directory.name) / 'native-control'
        subprocess.run(['cc', '-x', 'c', '-fPIE', '-pie', '-o', str(image), '-'],
                       input=b'int main(void) { return 0; }\n', capture_output=True, check=True)
        cls.native_bytes = image.read_bytes()

    def setUp(self):
        DebianArchives.setUp(self)
        self.package_roots = {'darling-cli': self.package}
        self.archive_paths = {'darling-cli': self.archive}
        control = self.package / 'DEBIAN/control'
        control.write_text(control.read_text() + 'Source: darling\n')
        for name, architecture, relationships in (
                ('darling-core-native', 'amd64', 'Depends: libc6 (>= 2.34)\n'
                 'Breaks: darling-core (<< 1.2.3-1)\nReplaces: darling-core (<< 1.2.3-1)\n'),
                ('darling-core', 'all', 'Depends: darling-core-native (= 1.2.3-1), xdg-user-dirs\n'
                 'Breaks: darling-system (<< 1.2.3-1)\n'),
                ('darling-system', 'all', 'Depends: darling-core\n'),
                ('darling-cli-gui-common', 'all', 'Depends: darling-system\n'),
                ('darling-cli-python2-common', 'all', 'Depends: darling-core\n'),
                ('darling-cli-devenv', 'all', 'Depends: darling-cli\nConflicts: darling-gui, darling-gui-stubs\n'),
                ('darling-gui', 'all', 'Depends: darling-system\n'),
                ('darling-gui-stubs', 'all', 'Depends: darling-gui\n')):
            self.new_package(name, architecture, relationships)
        files = {}
        for relative in producer.manifest.RUNTIME_FILES:
            path = 'usr/' + relative
            command = relative.removeprefix('libexec/darling') in producer.manifest.STARTUP_LIBRARIES
            owner = ('darling-core-native' if path in candidate.NATIVE_FILES else
                     'darling-core' if relative.endswith(('/usr/libexec/darling/vchroot', '/sbin/launchd',
                                                         '/bin/launchctl', '/usr/libexec/shellspawn')) else
                     'darling-cli' if command else 'darling-core')
            if owner == 'darling-core-native':
                data = self.native_bytes
            elif relative.endswith('/org.darlinghq.shellspawn.plist'):
                data = producer.manifest.SHELLSPAWN_SOURCE.read_bytes()
            elif command:
                data = fixtures.image(*producer.manifest.STARTUP_LIBRARIES[relative.removeprefix('libexec/darling')])
            elif relative.endswith('/usr/lib/dyld'):
                data = fixtures.image(kind=7)
            elif relative == 'libexec/darling/usr/lib/libiconv.2.dylib':
                data = fixtures.image('/usr/lib/libcharset.1.dylib', '/usr/lib/libSystem.B.dylib',
                                      kind=6, install_name='/usr/lib/libiconv.2.dylib')
            elif relative == 'libexec/darling/usr/lib/libSystem.B.dylib':
                data = fixtures.image('/usr/lib/system/libsystem_containermanager.dylib',
                                      kind=6, install_name='/usr/lib/libSystem.B.dylib')
            else:
                data = fixtures.image(kind=6, install_name=relative.removeprefix('libexec/darling'))
            mode = candidate.NATIVE_FILES.get(path, 0o755 if command else 0o644)
            target = self.payload(owner, path, data, mode)
            if relative.endswith('/bin/sh'):
                target.rename(target.with_name('bash'))
                target.symlink_to('bash')
            elif relative.endswith('/usr/bin/stat'):
                target.rename(self.package / 'usr/libexec/darling/bin/stat')
                target.symlink_to('../../bin/stat')
            files[relative] = hashlib.sha256(data).hexdigest()
        self.original = {'format': 1, 'darling': {'commit': 'a' * 40, 'submodules': {}},
                         'sudo': {'commit': producer.acceptance.SUDO_COMMIT}, 'runtime': {'files': files}}
        self.original_path = self.work / 'runtime-inputs.json'
        self.original_path.write_text(json.dumps(self.original, sort_keys=True) + '\n')
        self.original_digest = artifacts.digest(self.original_path)
        self.selected['runtime_receipt_sha256'] = self.original_digest
        self.selected['runtime_dependencies'] = {'libexec/darling/usr/lib/dyld': files['libexec/darling/usr/lib/dyld']}
        self.selection.write_text(json.dumps(self.selected))
        entries = []
        for name, item in self.selected['files'].items():
            path = self.selected['destinations'][name].removeprefix('usr/libexec/darling/')
            entry = dict(path=path, type=item['kind'], uid=0, gid=0, mode=format(item['mode'], '04o'))
            if item['kind'] == 'symlink':
                entry['target'] = item['target']
            entries.append(entry)
        self.catalog = dict(format=1, kind='darling-guest-metadata-declarations', component='cli',
                            coverage='partial', runtime_admitted=False, entries=entries)
        self.catalog_path = self.payload('darling-cli', 'usr/share/darling/guest-metadata/cli.json',
                                         json.dumps(self.catalog).encode())
        core = self.package_roots['darling-core'] / 'usr/libexec/darling'
        parents = [dict(path='private', type='directory', uid=0, gid=0, mode='0755')]
        for alias in ('etc', 'var'):
            (core / alias).symlink_to('private/' + alias)
            parents.append(dict(path=alias, type='symlink', uid=0, gid=0, mode='0777', target='private/' + alias))
        self.core_catalog = dict(self.catalog, component='core', entries=parents)
        self.core_path = self.payload('darling-core', 'usr/share/darling/guest-metadata/core.json',
                                      json.dumps(self.core_catalog).encode())
        for name in self.package_roots:
            self.rebuild(name)

    def new_package(self, name, architecture='all', relationships=''):
        root = self.root / name
        root.mkdir()
        producer.create_parents(root, root / 'DEBIAN')
        (root / 'DEBIAN/control').write_text('Package: ' + name + '\nVersion: 1.2.3-1\nSource: darling\n'
            'Architecture: ' + architecture + '\nMaintainer: Fixture <fixture@example.invalid>\n'
            'Description: Synthetic native candidate format control\n' + relationships)
        self.package_roots[name] = root
        self.archive_paths[name] = self.root / (name + '_1.2.3-1_' + architecture + '.deb')

    def payload(self, package, name, data, mode=0o644):
        path = self.package_roots[package] / name
        producer.create_parents(self.package_roots[package], path.parent)
        path.write_bytes(data)
        path.chmod(mode)
        return path

    def rebuild(self, name):
        self.build(root=self.package_roots[name], output=self.archive_paths[name])

    def field(self, name, key, value):
        path = self.package_roots[name] / 'DEBIAN/control'
        lines = [line for line in path.read_text().splitlines() if not line.startswith(key + ':')]
        if value is not None:
            lines.append(key + ': ' + value)
        path.write_text('\n'.join(lines) + '\n')
        self.rebuild(name)

    def parsed(self):
        return artifacts.inspect_payloads(self.selected, list(self.archive_paths.values()), dpkg=DPKG)

    def inspect(self):
        return candidate.inspect(self.selected, self.parsed()['archives'], self.original, self.original_digest)

    def test_combined_native_set_derives_exact_cli_closure_and_complete_runtime_expectation(self):
        receipt = self.inspect()
        closure = receipt['cli_closure']
        self.assertEqual({item['package'] for item in closure['packages']}, {
            'darling-cli', 'darling-core', 'darling-core-native', 'darling-system',
            'darling-cli-gui-common', 'darling-cli-python2-common'})
        self.assertEqual({item['package'] for item in closure['excluded_packages']},
                         {'darling-cli-devenv', 'darling-gui', 'darling-gui-stubs'})
        self.assertEqual({item['target'] for item in closure['excluded_conflicts']},
                         {'darling-gui', 'darling-gui-stubs'})
        self.assertIn('libc6 (>= 2.34)', [item['text'] for item in closure['external_dependencies']])
        projection = receipt['runtime_projection']
        self.assertEqual(set(projection['files']), set(producer.manifest.RUNTIME_FILES))
        self.assertIn('libexec/darling/usr/lib/libz.1.dylib', projection['files'])
        self.assertIn('libexec/darling/usr/lib/libncurses.5.4.dylib', projection['files'])
        self.assertIn('libexec/darling/usr/lib/system/libsystem_info.dylib', projection['files'])
        self.assertIn('libexec/darling/usr/lib/libc++abi.dylib', projection['files'])
        self.assertTrue(projection['all_files_match_original'])
        self.assertEqual(projection['differing_paths'], [])
        for name, mode in candidate.NATIVE_FILES.items():
            item = projection['files'][name.removeprefix('usr/')]
            self.assertEqual((item['package'], item['file']['mode']), ('darling-core-native', mode))
            self.assertEqual(item['native_elf']['machine'], 'EM_X86_64')
            self.assertEqual(item['archive_sha256'], artifacts.digest(self.archive_paths['darling-core-native']))
        for value in (receipt, projection, closure):
            for key in ('package_manager_qualified', 'guest_execution', 'baseline_supplied',
                        'runtime_qualified', 'observed_runtime', 'prior_qualification_inherited',
                        'native_dependency_resolution_qualified'):
                if key in value:
                    self.assertFalse(value[key], key)

    def test_delivery_dependency_must_be_in_cli_closure_and_changes_are_recorded(self):
        name = 'libexec/darling/usr/lib/pam/pam_opendirectory.so.2'
        self.selected['runtime_dependencies'][name] = '1' * 64
        self.payload('darling-gui', 'usr/' + name, b'excluded', 0o644)
        self.rebuild('darling-gui')
        with self.assertRaisesRegex(ValueError, 'Missing packaged runtime'):
            self.inspect()
        self.payload('darling-core', 'usr/' + name, b'rebuilt', 0o644)
        self.rebuild('darling-core')
        projection = self.inspect()['runtime_projection']
        self.assertEqual(projection['differing_paths'], [name])
        self.assertEqual(projection['files'][name]['package'], 'darling-core')
        self.assertEqual(projection['files'][name]['system_inventory_sha256'],
                         self.selected['system_inventory_sha256'])
        self.assertNotIn(name, self.original['runtime']['files'])
        self.assertFalse(projection['runtime_qualified'])

    def test_delivery_dependency_cannot_override_runtime_receipt(self):
        self.selected['runtime_dependencies']['libexec/darling/usr/lib/dyld'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'conflicting delivery dependency'):
            self.inspect()

    def test_rebuilt_native_and_guest_bytes_are_separate_unqualified_expectations(self):
        before = self.original_path.read_bytes()
        for owner, path in (('darling-core-native', 'usr/bin/darling'),
                            ('darling-core', 'usr/libexec/darling/usr/lib/dyld')):
            target = self.package_roots[owner] / path
            mode = target.stat().st_mode & 0o7777
            with target.open('ab') as stream:
                stream.write(b'changed build bytes')
            target.chmod(mode)  # An ordinary host write clears the fixture's set-ID bit.
            self.rebuild(owner)
        projection = self.inspect()['runtime_projection']
        self.assertEqual(projection['differing_paths'], ['bin/darling', 'libexec/darling/usr/lib/dyld'])
        self.assertFalse(projection['all_files_match_original'])
        self.assertFalse(projection['runtime_qualified'])
        self.assertFalse(projection['prior_qualification_inherited'])
        self.assertEqual(self.original_path.read_bytes(), before)

    def test_native_archive_is_mandatory_and_exact_architecture_source_version_is_required(self):
        path = self.archive_paths.pop('darling-core-native')
        with self.assertRaisesRegex(ValueError, 'actual amd64'):
            self.inspect()
        self.archive_paths['darling-core-native'] = path
        for key, bad, good in (('Architecture', 'arm64', 'amd64'),
                               ('Version', '1.2.4-1', '1.2.3-1'),
                               ('Source', 'other-source', 'darling'),
                               ('Source', 'darling (1.2.2-1)', 'darling')):
            self.field('darling-core-native', key, bad)
            with self.subTest(key=key, value=bad), self.assertRaises(ValueError):
                self.inspect()
            self.field('darling-core-native', key, good)

    def test_actual_elf_class_endianness_machine_type_and_bounds_are_checked(self):
        path = self.package_roots['darling-core-native'] / 'usr/bin/darling'
        for offset, data in ((4, b'\x01'), (5, b'\x02'), (18, struct.pack('<H', 183)),
                             (16, struct.pack('<H', 1)), (24, b'\0' * 8),
                             (32, struct.pack('<Q', 2 ** 63))):
            changed = bytearray(self.native_bytes)
            changed[offset:offset + len(data)] = data
            path.write_bytes(changed)
            path.chmod(0o4755)
            self.rebuild('darling-core-native')
            with self.subTest(offset=offset), self.assertRaisesRegex(ValueError, 'ELF|amd64'):
                self.inspect()

    def test_native_loader_copies_must_match_within_each_build(self):
        path = self.package_roots['darling-core-native'] / 'usr/libexec/darling/bin/mldr'
        path.write_bytes(self.native_bytes + b'changed')
        self.rebuild('darling-core-native')
        with self.assertRaisesRegex(ValueError, 'loader copies differ'):
            self.inspect()
        primary = self.package_roots['darling-core-native'] / 'usr/libexec/darling/usr/libexec/darling/mldr'
        primary.write_bytes(path.read_bytes())
        self.rebuild('darling-core-native')
        self.assertEqual(self.inspect()['runtime_projection']['differing_paths'],
                         sorted(producer.manifest.LOADER_PATHS))

    def test_native_launcher_and_ordinary_loader_modes_are_distinct(self):
        for name, wrong in (('usr/bin/darling', 0o755),
                             ('usr/libexec/darling/bin/mldr', 0o4755),
                             ('usr/libexec/darling/usr/libexec/darling/mldr', 0o4755),
                             ('usr/bin/darlingserver', 0o775)):
            path = self.package_roots['darling-core-native'] / name
            path.chmod(wrong)
            self.rebuild('darling-core-native')
            with self.subTest(path=name), self.assertRaisesRegex(ValueError, 'mode|writable'):
                self.inspect()
            path.chmod(candidate.NATIVE_FILES[name])

    def test_native_numeric_uid_gid_and_owner_package_are_required(self):
        for key in ('uid', 'gid'):
            self.rebuild('darling-core-native')
            def change(members):
                for item, unused in members:
                    if item.name.removeprefix('./') == 'usr/bin/darling':
                        setattr(item, key, 60010)
            self.rewrite_tar('data.tar', change, self.archive_paths['darling-core-native'])
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'root-owned'):
                self.inspect()
        source = self.package_roots['darling-core-native'] / 'usr/bin/darling'
        self.payload('darling-system', 'usr/bin/darling', source.read_bytes(), 0o4755)
        source.unlink()
        self.rebuild('darling-core-native')
        self.rebuild('darling-system')
        with self.assertRaisesRegex(ValueError, 'Native runtime owner'):
            self.inspect()

    def test_missing_and_competing_cli_closure_runtime_objects_fail(self):
        name = 'usr/libexec/darling/usr/lib/dyld'
        source = self.package_roots['darling-core'] / name
        data = source.read_bytes()
        source.unlink()
        self.rebuild('darling-core')
        with self.assertRaisesRegex(ValueError, 'Missing packaged runtime'):
            self.inspect()
        self.payload('darling-core', name, data)
        self.payload('darling-system', name, data)
        self.rebuild('darling-core')
        self.rebuild('darling-system')
        with self.assertRaisesRegex(ValueError, 'Competing packaged runtime owners'):
            self.inspect()

    def test_excluded_gui_variant_does_not_change_cli_runtime_projection(self):
        self.payload('darling-gui', 'usr/bin/darling', b'Excluded conflicting GUI payload')
        self.rebuild('darling-gui')
        receipt = self.inspect()
        self.assertEqual(receipt['runtime_projection']['files']['bin/darling']['package'], 'darling-core-native')
        self.assertIn('darling-gui', [item['package'] for item in receipt['cli_closure']['excluded_packages']])

    def test_package_local_absolute_and_relative_symlinks_are_bound(self):
        path = self.package / 'usr/libexec/darling/bin/sh'
        for target in ('bash', '../bin/bash', '/usr/libexec/darling/bin/bash'):
            path.unlink()
            path.symlink_to(target)
            self.rebuild('darling-cli')
            item = self.inspect()['runtime_projection']['files']['libexec/darling/bin/sh']
            self.assertEqual(item['resolved_path'], '/usr/libexec/darling/bin/bash')
            self.assertEqual(item['links'][0]['target'], target)

    def test_runtime_alias_escape_dangling_cycle_and_traversal_bound_fail(self):
        path = self.package / 'usr/libexec/darling/bin/sh'
        for target in ('/etc/passwd', '../../../../../outside', 'absent', 'sh', 'absent/../bash'):
            path.unlink()
            path.symlink_to(target)
            self.rebuild('darling-cli')
            with self.subTest(target=target), self.assertRaisesRegex(ValueError, 'escapes|Missing|cycle|parent traversal'):
                self.inspect()
        path.unlink()
        path.symlink_to('link-00')
        for index in range(42):
            path.with_name('link-%02d' % index).symlink_to('bash' if index == 41 else 'link-%02d' % (index + 1))
        self.rebuild('darling-cli')
        with self.assertRaisesRegex(ValueError, 'traversal bound'):
            self.inspect()

    def test_runtime_alias_cannot_borrow_another_packages_target(self):
        path = self.package / 'usr/libexec/darling/bin/bash'
        self.payload('darling-system', 'usr/libexec/darling/bin/bash', path.read_bytes(), 0o755)
        path.unlink()
        self.rebuild('darling-cli')
        self.rebuild('darling-system')
        with self.assertRaisesRegex(ValueError, 'another package'):
            self.inspect()

    def test_archive_runtime_hardlink_binds_the_same_unique_native_owner(self):
        name = 'usr/bin/darlingserver'
        source = self.package_roots['darling-core-native'] / name
        source.rename(source.with_name('darlingserver-image'))
        os.link(source.with_name('darlingserver-image'), source)
        self.rebuild('darling-core-native')
        item = self.inspect()['runtime_projection']['files']['bin/darlingserver']
        # dpkg chooses one inode name as the stored file and the other as a
        # hard link. Both are inspected, with identical metadata and bytes.
        archive = artifacts.inspect_deb(self.archive_paths['darling-core-native'])
        self.assertIn('hardlink', {archive['members'][name]['kind'], archive['members'][name + '-image']['kind']})
        self.assertEqual(item['file']['sha256'], self.original['runtime']['files']['bin/darlingserver'])
        self.payload('darling-system', 'usr/bin/darlingserver-image', self.native_bytes, 0o755)
        self.rebuild('darling-system')
        # The requested name may be the stored file. Inspect the aliased inode
        # name as well to force the competing-owner path to be observed.
        packages = {item['control']['package']: item for item in self.parsed()['archives']}
        with self.assertRaisesRegex(ValueError, 'Competing'):
            candidate.resolve_runtime(packages, name + '-image')

    def test_runtime_parent_conflict_is_checked_in_cli_closure(self):
        name = 'usr/libexec/darling/bin'
        for bad in ('mode', 'uid', 'type'):
            root = self.package_roots['darling-system']
            producer.create_parents(root, root / name)
            self.rebuild('darling-system')
            def change(members):
                for item, unused in members:
                    if item.name.removeprefix('./').removesuffix('/') == name:
                        if bad == 'type':
                            item.type, item.linkname = tarfile.SYMTYPE, '/outside'
                        else:
                            setattr(item, bad, 0o777 if bad == 'mode' else 60010)
            self.rewrite_tar('data.tar', change, self.archive_paths['darling-system'])
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, 'metadata|Competing'):
                self.inspect()

    def test_dependency_metadata_cannot_omit_ambiguate_or_conflict_the_cli_closure(self):
        original = (self.package / 'DEBIAN/control').read_text()
        for dependency in ('darling-absent', 'darling-system | darling-core',
                             'darling-system | external-provider'):
            self.field('darling-cli', 'Depends', dependency)
            with self.subTest(dependency=dependency), self.assertRaisesRegex(ValueError, 'dependency'):
                self.inspect()
        (self.package / 'DEBIAN/control').write_text(original)
        self.field('darling-system', 'Conflicts', 'darling-cli')
        self.rebuild('darling-cli')
        with self.assertRaisesRegex(ValueError, 'package conflict'):
            self.inspect()

    def test_native_split_requires_versioned_core_takeover(self):
        for field in ('Breaks', 'Replaces'):
            for value in (None, 'darling-core (<< 1.0)', 'darling-system (<< 1.2.3-1)'):
                with self.subTest(field=field, value=value):
                    self.field('darling-core-native', field, value)
                    with self.assertRaisesRegex(ValueError, 'native core split'):
                        self.inspect()
            self.field('darling-core-native', field, 'darling-core (<< 1.2.3-1)')

    def test_exact_native_dependency_and_concrete_provider_scope_are_enforced(self):
        for dependency in ('darling-core-native (>= 1.2.3-1)', 'darling-core-native (= 1.2.4-1)'):
            self.field('darling-core', 'Depends', dependency)
            with self.subTest(dependency=dependency), self.assertRaisesRegex(ValueError, 'native core|dependency'):
                self.inspect()
        self.field('darling-core', 'Depends', 'darling-core-native (= 1.2.3-1)')
        self.field('darling-system', 'Provides', 'virtual-darling-runtime')
        with self.assertRaisesRegex(ValueError, 'virtual package'):
            self.inspect()

    def test_native_debug_archive_can_be_retained_without_becoming_a_runtime_dependency(self):
        name = 'darling-core-native-dbgsym'
        self.new_package(name, 'amd64', 'Depends: darling-core-native (= 1.2.3-1)\n')
        self.field(name, 'Source', 'darling (1.2.3-1)')
        receipt = self.inspect()
        self.assertIn(name, [item['package'] for item in receipt['cli_closure']['excluded_packages']])

    def test_complete_original_runtime_and_source_binding_are_mandatory(self):
        receipt = self.parsed()
        for original, checksum in ((dict(self.original, darling={'commit': 'f' * 40}), self.original_digest),
                                   (dict(self.original, runtime={'files': {}}), self.original_digest),
                                   (self.original, 'f' * 64)):
            with self.subTest(original=original), self.assertRaisesRegex(ValueError, 'receipt|runtime'):
                candidate.inspect(self.selected, receipt['archives'], original, checksum)

    def test_rebuilt_shell_checked_at_packaged_alias_target(self):
        shell = self.package / 'usr/libexec/darling/bin/bash'
        for data, error in (
                (b'not an image', 'Mach-O'),
                (fixtures.image(kind=7), 'image type'),
                (fixtures.image('/usr/lib/libSystem.B.dylib', producer.manifest.SHELL_CURSES,
                                linker_commands=[(0xE, '/other')]), 'dynamic linker'),
                (fixtures.image('/usr/lib/libSystem.B.dylib'), 'required library'),
                (fixtures.image('/usr/lib/extra.dylib'), 'outside the projected runtime')):
            with self.subTest(error=error):
                shell.write_bytes(data)
                self.rebuild('darling-cli')
                with mock.patch.object(producer, 'load_selection', return_value=self.selected) as load, \
                        self.assertRaisesRegex(ValueError, error):
                    artifacts.inspect_artifacts(self.selection, list(self.archive_paths.values()))
                self.assertEqual(load.call_count, 2)

    def test_packaged_id_requires_an_executable_and_libsystem(self):
        path = self.package / 'usr/libexec/darling/usr/bin/id'
        for data, mode, error in (
                (fixtures.image('/usr/lib/libSystem.B.dylib'), 0o644, 'execute bits'),
                (fixtures.image(kind=6), 0o755, 'image type'),
                (fixtures.image(), 0o755, 'required library')):
            with self.subTest(error=error):
                path.write_bytes(data)
                path.chmod(mode)
                self.rebuild('darling-cli')
                with mock.patch.object(producer, 'load_selection', return_value=self.selected), \
                        self.assertRaisesRegex(ValueError, error):
                    artifacts.inspect_artifacts(self.selection, list(self.archive_paths.values()))

    def test_original_runtime_requires_matching_shellspawn_definition(self):
        service = 'libexec/darling/System/Library/LaunchDaemons/org.darlinghq.shellspawn.plist'
        self.original['runtime']['files'][service] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'org.darlinghq.shellspawn.plist'):
            self.inspect()

    def test_packaged_shellspawn_definition_must_match_the_source(self):
        service = 'libexec/darling/System/Library/LaunchDaemons/org.darlinghq.shellspawn.plist'
        path = self.package_roots['darling-core'] / 'usr' / service
        self.assertTrue(path.is_file())
        path.write_bytes(path.read_bytes().replace(b'<true/>', b'<false/>'))
        self.rebuild('darling-core')
        with self.assertRaisesRegex(ValueError, 'org.darlinghq.shellspawn.plist'):
            self.inspect()

    def test_packaged_vchroot_requires_libsystem(self):
        path = self.package_roots['darling-core'] / 'usr/libexec/darling/usr/libexec/darling/vchroot'
        path.write_bytes(fixtures.image())
        self.rebuild('darling-core')
        with mock.patch.object(producer, 'load_selection', return_value=self.selected), \
                self.assertRaisesRegex(ValueError, 'required library load: /usr/libexec/darling/vchroot'):
            artifacts.inspect_artifacts(self.selection, list(self.archive_paths.values()))

    def test_packaged_launchd_requires_bsm(self):
        path = self.package_roots['darling-core'] / 'usr/libexec/darling/sbin/launchd'
        path.write_bytes(fixtures.image('/usr/lib/libSystem.B.dylib'))
        self.rebuild('darling-core')
        with mock.patch.object(producer, 'load_selection', return_value=self.selected), \
                self.assertRaisesRegex(ValueError, 'required library load: /sbin/launchd'):
            artifacts.inspect_artifacts(self.selection, list(self.archive_paths.values()))

    def test_packaged_launchctl_requires_corefoundation(self):
        path = self.package_roots['darling-core'] / 'usr/libexec/darling/bin/launchctl'
        path.write_bytes(fixtures.image('/usr/lib/system/libxpc.dylib', '/usr/lib/libedit.3.dylib',
                                        '/usr/lib/libSystem.B.dylib'))
        self.rebuild('darling-core')
        with mock.patch.object(producer, 'load_selection', return_value=self.selected), \
                self.assertRaisesRegex(ValueError, 'required library load: /bin/launchctl'):
            artifacts.inspect_artifacts(self.selection, list(self.archive_paths.values()))

    def test_packaged_library_requires_matching_install_name(self):
        path = self.package_roots['darling-core'] / ('usr/libexec/darling' + producer.manifest.SHELL_CURSES)
        path.write_bytes(fixtures.image(kind=6, install_name='/usr/lib/other.dylib'))
        self.rebuild('darling-core')
        with mock.patch.object(producer, 'load_selection', return_value=self.selected), \
                self.assertRaisesRegex(ValueError, 'install name'):
            artifacts.inspect_artifacts(self.selection, list(self.archive_paths.values()))

    def test_guest_reinspection_is_bounded_and_bound_to_projected_member(self):
        archives = self.parsed()['archives']
        projection = candidate.inspect(self.selected, archives, self.original, self.original_digest)['runtime_projection']
        with mock.patch.object(artifacts, 'MAX_GUEST_IMAGE', 16), self.assertRaisesRegex(ValueError, 'bound'):
            artifacts.inspect_guest_images(projection, archives, dpkg=DPKG)
        projection['files']['libexec/darling/bin/sh']['file']['sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'changed during inspection'):
            artifacts.inspect_guest_images(projection, archives, dpkg=DPKG)

    def test_native_payload_cannot_substitute_for_selected_guest_declarations(self):
        for path, change in [('usr/bin/sudo', {'mode': '0755'}), ('private/etc/sudoers', {'uid': 501}),
                             ('usr/bin/sudoedit', {'target': 'other'}), ('usr', {'gid': 20}),
                             ('private/etc/sudoers', None)]:
            with self.subTest(path=path, change=change):
                catalog = copy.deepcopy(self.catalog)
                item = next(row for row in catalog['entries'] if row['path'] == path)
                if change:
                    item.update(change)
                else:
                    catalog['entries'].remove(item)
                self.catalog_path.write_text(json.dumps(catalog))
                self.rebuild('darling-cli')
                with mock.patch.object(producer, 'load_selection', return_value=self.selected), \
                        self.assertRaisesRegex(ValueError, 'guest declaration.*' + path):
                    artifacts.inspect_artifacts(self.selection, list(self.archive_paths.values()))

    def test_physical_destination_requires_the_packaged_guest_alias_and_its_declaration(self):
        core = self.package_roots['darling-core'] / 'usr/libexec/darling'
        for alias in ('etc', 'var'):
            link = core / alias
            for case in ('missing', 'redirected', 'undeclared'):
                with self.subTest(alias=alias, case=case):
                    link.unlink(missing_ok=True)
                    if case != 'missing':
                        link.symlink_to('private/other' if case == 'redirected' else 'private/' + alias)
                    if case == 'undeclared':
                        rows = [e for e in self.core_catalog['entries'] if e['path'] != alias]
                        self.core_path.write_text(json.dumps(dict(self.core_catalog, entries=rows)))
                    self.rebuild('darling-core')
                    with mock.patch.object(producer, 'load_selection', return_value=self.selected), \
                            self.assertRaisesRegex(ValueError, 'alias: ' + alias):
                        artifacts.inspect_artifacts(self.selection, list(self.archive_paths.values()))
                    link.unlink(missing_ok=True)
                    link.symlink_to('private/' + alias)
                    self.core_path.write_text(json.dumps(self.core_catalog))

    def test_production_inspector_binds_candidate_and_checks_again_after_bad_archive(self):
        with mock.patch.object(producer, 'load_selection', return_value=self.selected) as load:
            receipt = artifacts.inspect_artifacts(self.selection, list(self.archive_paths.values()))
        self.assertEqual(load.call_count, 2)
        self.assertEqual(receipt['candidate_set']['runtime_projection']['original_receipt_sha256'], self.original_digest)
        images = receipt['candidate_set']['runtime_projection']['guest_images']
        self.assertEqual(len(images), 63)
        self.assertIn('/usr/lib/libcharset.1.dylib', images)
        self.assertIn('/usr/lib/libcharset.1.dylib', images['/usr/lib/libiconv.2.dylib']['loads'])
        self.assertIn('/usr/lib/libiconv.2.dylib', images)
        self.assertIn('/usr/lib/system/libsystem_containermanager.dylib', images)
        self.assertIn('/usr/lib/libicucore.A.dylib', images)
        self.assertEqual(images['/bin/launchctl']['loads'], sorted([
            '/usr/lib/system/libxpc.dylib', '/usr/lib/libedit.3.dylib', '/usr/lib/libSystem.B.dylib',
            '/System/Library/Frameworks/CoreFoundation.framework/Versions/A/CoreFoundation']))
        self.assertEqual(images['/sbin/launchd']['loads'],
                         ['/usr/lib/libSystem.B.dylib', '/usr/lib/libbsm.0.dylib'])
        for command in ('/usr/libexec/darling/vchroot', '/usr/libexec/shellspawn',
                        '/usr/bin/id', '/bin/cat', '/usr/bin/stat'):
            self.assertEqual(images[command]['loads'], ['/usr/lib/libSystem.B.dylib'])
        files = receipt['candidate_set']['runtime_projection']['files']
        self.assertEqual(files['libexec/darling/usr/bin/stat']['resolved_path'],
                         '/usr/libexec/darling/bin/stat')
        self.assertIn(producer.manifest.SHELL_CURSES, images['/bin/sh']['loads'])
        self.assertIn('/usr/lib/libiconv.2.dylib', images['/bin/zsh']['loads'])
        self.assertEqual(images['/usr/lib/dyld']['filetype'], 7)
        self.assertEqual(images['/bin/sh']['dylinker'], images['/usr/lib/dyld']['dylinker_id'])
        with mock.patch.object(producer, 'load_selection', return_value=self.selected) as load, \
                self.assertRaisesRegex(ValueError, 'actual amd64'):
            artifacts.inspect_artifacts(self.selection, [self.archive])
        self.assertEqual(load.call_count, 2)

    @contextlib.contextmanager
    def qualified_runner(self, build, inspection=None):
        report = {'receipt': {'status': 'passed', 'sha256': self.original_digest},
                  'gates': [{'gate': row[0], 'status': 'passed'} for row in producer.acceptance.REQUIREMENTS]}
        is_file, access = Path.is_file, os.access
        def copy_sources(checkout, target, submodules):
            target.mkdir()
            return {'path': str(target), 'tracked_objects': 0, 'tracked_content_sha256': 'd' * 64}
        with contextlib.ExitStack() as stack:
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
            stack.enter_context(mock.patch.object(runner.acceptance, 'collect', return_value=report))
            stack.enter_context(mock.patch.object(producer, 'qualified_inventory',
                return_value=({}, 'b' * 64, self.original_digest)))
            sources = stack.enter_context(mock.patch.object(producer, 'verify_sources'))
            stack.enter_context(mock.patch.object(producer, 'verify_source_copy'))
            stack.enter_context(mock.patch.object(runner, 'copy_sources', side_effect=copy_sources))
            stack.enter_context(mock.patch.object(Path, 'is_file', lambda path: True if str(path) == '/usr/bin/debuild' else is_file(path)))
            stack.enter_context(mock.patch.object(os, 'access', side_effect=lambda path, mode:
                True if str(path) == '/usr/bin/debuild' else access(path, mode)))
            command = stack.enter_context(mock.patch.object(runner, 'command', side_effect=build))
            if inspection is not None:
                stack.enter_context(mock.patch.object(runner, 'changed_archives', return_value=(list(self.archive_paths.values()),
                    {'binary': ', '.join(self.archive_paths), 'version': '1.2.3-1', 'path': '/fixture/changes',
                     'sha256': 'e' * 64, 'outputs': {}})))
                stack.enter_context(mock.patch.object(artifacts, 'inspect_artifacts', side_effect=inspection))
            yield sources, command

    def test_failed_combined_build_still_checks_original_identity_and_keeps_exit_status(self):
        with self.qualified_runner(lambda *args: {'status': 17}) as (sources, command):
            status = runner.prepare(self.work, self.checkout, 'a' * 40, '1:1', {})
        self.assertEqual(status, 1)
        self.assertEqual(command.call_args.args[0], ['sh', str(self.work / 'package-artifacts/source/tools/debian/make-deb')])
        self.assertEqual(sources.call_args.args, (self.work, self.checkout, self.checkout, 'a' * 40))
        report = json.loads((self.work / 'package-artifacts/results/report.json').read_text())
        self.assertEqual(report['commands'][0]['status'], 17)
        self.assertEqual(report['identity_after']['status'], 'verified')
        self.assertEqual(report['identity_before']['runtime_receipt_sha256'], self.original_digest)
        self.assertFalse((self.work / 'package-artifacts/results/archives.json').exists())
        self.assertEqual(artifacts.digest(self.original_path), self.original_digest)

    def test_failed_candidate_inspection_still_checks_original_identity(self):
        with self.qualified_runner(lambda *args: {'status': 0},
                                   lambda *args: (_ for _ in ()).throw(ValueError('Actual archive failure'))) as (sources, unused):
            self.assertEqual(runner.prepare(self.work, self.checkout, 'a' * 40, '1:1', {}), 1)
        self.assertEqual(sources.call_args.args, (self.work, self.checkout, self.checkout, 'a' * 40))
        report = json.loads((self.work / 'package-artifacts/results/report.json').read_text())
        self.assertEqual(report['identity_after']['status'], 'verified')
        self.assertIn('Actual archive failure', report['problems'])
        self.assertFalse((self.work / 'package-artifacts/results/archives.json').exists())

    def test_rewriting_original_receipt_after_inspection_cannot_publish_candidate_evidence(self):
        def inspect(*unused):
            result = self.parsed()
            result['candidate_set'] = self.inspect()
            self.original_path.write_text(self.original_path.read_text() + '\n')
            return result
        with self.qualified_runner(lambda *args: {'status': 0}, inspect):
            self.assertEqual(runner.prepare(self.work, self.checkout, 'a' * 40, '1:1', {}), 1)
        report = json.loads((self.work / 'package-artifacts/results/report.json').read_text())
        self.assertEqual(report['identity_after']['status'], 'failed')
        self.assertIn('receipt bytes changed', report['identity_after']['problem'])
        self.assertEqual((self.work / 'results/package-artifacts.status').read_text(), '1\n')
        self.assertFalse((self.work / 'package-artifacts/results/archives.json').exists())
        self.assertFalse((self.work / 'results/package-lifecycle.status').exists())

    def test_successful_preparation_only_emits_unqualified_archives_after_final_identity(self):
        def inspect(*unused):
            result = self.parsed()
            result['candidate_set'] = self.inspect()
            return result
        with self.qualified_runner(lambda *args: {'status': 0}, inspect):
            self.assertEqual(runner.prepare(self.work, self.checkout, 'a' * 40, '1:1', {}), 0)
        report = json.loads((self.work / 'package-artifacts/results/report.json').read_text())
        self.assertEqual(report['identity_after']['status'], 'verified')
        self.assertEqual(report['archives_receipt_sha256'], artifacts.digest(self.work / 'package-artifacts/results/archives.json'))
        self.assertFalse(report['candidate_summary']['runtime_qualified'])
        self.assertFalse(report['candidate_summary']['baseline_supplied'])
        self.assertEqual(artifacts.digest(self.original_path), self.original_digest)
        self.assertFalse((self.work / 'results/package-lifecycle.status').exists())

    def test_failed_live_original_verification_prevents_successful_archive_publication(self):
        def inspect(*unused):
            result = self.parsed()
            result['candidate_set'] = self.inspect()
            return result
        with self.qualified_runner(lambda *args: {'status': 0}, inspect) as (sources, unused):
            def verify(work, checkout, source, source_sha):
                if source == checkout and sources.call_count > 1:
                    raise ValueError('Live original runtime changed')
            sources.side_effect = verify
            self.assertEqual(runner.prepare(self.work, self.checkout, 'a' * 40, '1:1', {}), 1)
        report = json.loads((self.work / 'package-artifacts/results/report.json').read_text())
        self.assertEqual(report['identity_after']['status'], 'failed')
        self.assertEqual(artifacts.digest(self.original_path), self.original_digest)
        self.assertFalse((self.work / 'package-artifacts/results/archives.json').exists())


class RunnerControls(unittest.TestCase):
    def test_public_report_keeps_hashes_without_archive_member_inventory(self):
        with tempfile.TemporaryDirectory(prefix='sudo-package-public-report-') as temporary:
            phase = Path(temporary)
            report = {'status': 'inspected', 'source_sha': 'a' * 40, 'run_id': '1:1',
                'guest_execution': False, 'package_manager_qualified': False,
                'commands': [{'status': 0, 'command_sha256': 'b' * 64}],
                'archives_receipt_sha256': 'c' * 64, 'archive_count': 65,
                'debian_build_metadata': {'path': '/fixture/darling.changes', 'sha256': 'd' * 64,
                    'version': '1.2.3-1', 'outputs': {f'fixture-{i:02d}.deb':
                        {'sha256': 'e' * 64, 'size': 123} for i in range(65)}},
                'archives': [{'members': {'never-print-large-member-inventory': {}}}]}
            before = copy.deepcopy(report)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                runner.publish_report(phase, report)
            public = json.loads(output.getvalue().removeprefix('Debian artifact report: '))
            self.assertEqual(public['commands'], report['commands'])
            self.assertEqual(public['archives_receipt_sha256'], 'c' * 64)
            self.assertEqual(public['debian_build_metadata']['output_count'], 65)
            self.assertEqual(public['debian_build_metadata']['outputs_omitted'], 1)
            self.assertEqual(len(public['debian_build_metadata']['outputs']), runner.PUBLISHED_OUTPUTS)
            self.assertNotIn('members', output.getvalue())
            self.assertEqual(report, before)

    def test_public_failure_keeps_status_and_bounded_native_command_tails(self):
        with tempfile.TemporaryDirectory(prefix='sudo-package-public-failure-') as temporary:
            phase = Path(temporary)
            (phase / 'logs').mkdir()
            result = runner.command([sys.executable, '-c',
                'import sys; print("EARLY-OMITTED\\n" + "x"*20000); '
                '[print("line-%03d" % n) for n in range(100)]; '
                'print("native-build-failure",file=sys.stderr); sys.exit(17)'],
                phase, os.environ.copy(), phase)
            report = {'status': 'failed', 'commands': [result], 'guest_execution': False,
                      'package_manager_qualified': False, 'problems': ['Native recipe failed']}
            before = copy.deepcopy(report)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                runner.publish_report(phase, report)
            text = output.getvalue()
            public = json.loads(text.splitlines()[0].removeprefix('Debian artifact report: '))
            self.assertEqual(public['commands'][0]['status'], 17)
            self.assertIn('native-build-failure', text)
            self.assertIn('line-099', text)
            self.assertNotIn('line-039', text)
            self.assertNotIn('EARLY-OMITTED', text)
            self.assertLess(len(text), 2 * runner.LOG_TAIL_BYTES + 4096)
            self.assertEqual(report, before)

    def test_source_copy_keeps_exact_tracked_materialized_bytes_and_links_only(self):
        with tempfile.TemporaryDirectory(prefix='sudo-package-source-copy-') as temporary:
            root = Path(temporary)
            checkout, copied = root / 'checkout', root / 'copy'
            checkout.mkdir()
            (checkout / 'source').write_bytes(b'actual materialized source bytes\0')
            (checkout / 'link').symlink_to('source')
            subprocess.run(['git', 'init', '-q', str(checkout)], check=True)
            subprocess.run(['git', '-C', str(checkout), 'add', '.'], check=True)
            subprocess.run(['git', '-C', str(checkout), '-c', 'user.name=Fixture', '-c',
                'user.email=fixture@example.invalid', 'commit', '-qm', 'fixture'], check=True)
            (checkout / 'untracked').write_text('must not enter build copy')
            receipt = runner.copy_sources(checkout, copied, {})
            self.assertEqual(receipt['tracked_objects'], 2)
            self.assertEqual((copied / 'source').read_bytes(), (checkout / 'source').read_bytes())
            self.assertEqual(os.readlink(copied / 'link'), 'source')
            self.assertFalse((copied / '.git').exists())
            self.assertFalse((copied / 'untracked').exists())

    def test_bounded_native_build_command_records_timeout_and_closed_stdin(self):
        with tempfile.TemporaryDirectory(prefix='sudo-package-command-') as temporary:
            phase = Path(temporary)
            (phase / 'logs').mkdir()
            result = runner.command([sys.executable, '-c',
                'import sys,time; assert sys.stdin.read()==""; print("started",flush=True); time.sleep(10)'],
                phase, os.environ.copy(), phase, timeout=0.1)
            self.assertEqual(result['status'], 124)
            self.assertEqual(result['stdout']['sha256'], artifacts.digest(phase / 'logs/build.stdout'))

    def test_local_cli_cannot_start_generation(self):
        environment = dict(os.environ)
        environment.pop('GITHUB_ACTIONS', None)
        result = subprocess.run([sys.executable, str(RECIPE / 'run-package-artifacts.py')],
                                env=environment, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('public disposable runner', result.stderr)


if __name__ == '__main__':
    unittest.main()
