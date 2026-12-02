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
import delivery

spec = importlib.util.spec_from_file_location('artifact_runner', RECIPE / 'run-package-artifacts.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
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
        for name, content, mode in (
            ('usr/bin/sudo', b'synthetic signed sudo bytes\n', 0o4755),
            ('usr/sbin/visudo', b'synthetic signed visudo bytes\n', 0o755),
            ('usr/libexec/sudo/sudoers.so', b'synthetic signed policy plugin\n', 0o644),
            ('etc/sudo.conf', b'# reviewed default configuration\n', 0o644),
            ('etc/sudoers', b'root ALL=(ALL:ALL) ALL\n', 0o440),
            ('etc/pam.d/sudo', b'auth required pam_fixture.so\n', 0o644),
            ('usr/share/sudo/file with spaces', b'archive name control\n', 0o644)):
            path = self.stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            path.chmod(mode)
        (self.stage / 'usr/bin/sudoedit').symlink_to('sudo')
        state = self.stage / 'var/db/sudo'
        state.mkdir(parents=True)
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
            target.parent.mkdir(parents=True, exist_ok=True)
            if value['kind'] == 'directory':
                target.mkdir(exist_ok=True)
                target.chmod(value['mode'])
            elif value['kind'] == 'symlink':
                target.symlink_to(value['target'])
            else:
                shutil.copyfile(source, target)
                target.chmod(value['mode'])
        control = self.package / 'DEBIAN'
        control.mkdir()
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
        control.mkdir()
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
