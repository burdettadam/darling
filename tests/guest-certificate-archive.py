#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the certificate producer and its archive-backed install in private trees.

The existing certificate generator is executed unchanged. Its implementation is
not imported or inspected by this test. This checks packaging, dependency and
selection behavior; it does not qualify certificate trust or guest execution.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(os.environ.get(
    'DARLING_CERTIFICATE_SOURCE_ROOT', ROOT / 'src/external/openssl_certificates')).resolve()
CMAKE = os.environ.get('CMAKE', 'cmake')
CERTS = 'System/Library/OpenSSL/certs'
BUNDLE = 'System/Library/Security/Certificates.bundle'
DIRECTORIES = {
    'System/Library/OpenSSL', CERTS, 'System/Library/Security',
    BUNDLE, BUNDLE + '/Contents', BUNDLE + '/Contents/Resources',
}
COPIED = {
    'Info.plist': 'Contents/Info.plist',
    'version.plist': 'Contents/version.plist',
    'Allowed.plist': 'Contents/Resources/Allowed.plist',
    'AppleESCertificates.plist': 'Contents/Resources/AppleESCertificates.plist',
    'AssetVersion.plist': 'Contents/Resources/AssetVersion.plist',
    'Blocked.plist': 'Contents/Resources/Blocked.plist',
    'GrayListedKeys.plist': 'Contents/Resources/GrayListedKeys.plist',
}
GENERATED = ('EVRoots.plist', 'certsIndex.data', 'certsTable.data')


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


declarations = load('certificate_archive_declarations', ROOT / 'tests/guest-metadata-declarations.py')
literal = declarations.literal


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot(directory):
    result = {}
    for path in directory.rglob('*'):
        info = path.lstat()
        name = path.relative_to(directory).as_posix()
        if stat.S_ISLNK(info.st_mode):
            kind, payload = 'symlink', os.readlink(path)
        elif stat.S_ISDIR(info.st_mode):
            kind, payload = 'directory', None
        elif stat.S_ISREG(info.st_mode):
            kind, payload = 'file', digest(path)
        else:
            raise AssertionError('unexpected installed type: ' + name)
        result[name] = (kind, stat.S_IMODE(info.st_mode), payload)
    return result


class RecordedFixture(declarations.GuestMetadataDeclarations):
    def setUp(self):
        super().setUp()
        self.commands = []
        evidence = os.environ.get('DARLING_CERTIFICATE_ARCHIVE_EVIDENCE')
        if evidence:
            Path(evidence).mkdir(parents=True, exist_ok=True)
            self.root = Path(tempfile.mkdtemp(prefix='fixture-', dir=evidence))

    def command(self, *arguments, env=None):
        environment = {key: os.environ[key] for key in
                       ('PATH', 'HOME', 'USER', 'LOGNAME', 'LD_LIBRARY_PATH') if key in os.environ}
        environment.update(LC_ALL='C', LANG='C', PYTHONDONTWRITEBYTECODE='1')
        if env is not None and 'DESTDIR' in env:
            environment['DESTDIR'] = env['DESTDIR']
        argv = [str(value) for value in arguments]
        result = subprocess.run(argv, cwd=self.root, env=environment, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
        output = self.root / ('command-%03d.log' % len(self.commands))
        output.write_text(result.stdout)
        self.commands.append({'argv': argv, 'cwd': str(self.root), 'environment': environment,
                              'returncode': result.returncode, 'output': str(output),
                              'output_sha256': hashlib.sha256(result.stdout.encode()).hexdigest()})
        (self.root / 'commands.json').write_text(json.dumps(self.commands, indent=2) + '\n')
        return result


class CertificateArchive(unittest.TestCase):
    subject_hashes = {}

    def setUp(self):
        self.fixture = RecordedFixture()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.provider = self.fixture.root / 'provider with spaces'
        shutil.copytree(SOURCE, self.provider, symlinks=True,
                        ignore=shutil.ignore_patterns('.git', '__pycache__'))

    def configure(self, *, system=True, macho=True, no_executables=False, expect=True,
                  error_prefix='Certificate input is not a regular source file:'):
        # Pin the actual parent's selection boundary without configuring its
        # unrelated framework and command producers in this focused fixture.
        parent = (ROOT / 'src/CMakeLists.txt').read_text()
        block = re.search(r'if \(COMPONENT_system\)\n\s*set\(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME "system"\)'
                          r'(?P<body>.*?)\nendif\(\)', parent, re.S)
        self.assertIsNotNone(block)
        self.assertIn('darling_add_unit(openssl_certificates external/openssl_certificates)', block['body'])
        self.assertNotIn('DARLING_NO_EXECUTABLES', block['body'])
        self.assertIn('if (NOT DARLING_BUILD_MACHO)\n\treturn()\nendif()', parent)
        body = ('set(CMAKE_MODULE_PATH ' + literal(ROOT / 'cmake') + ')\n'
                'set(DARLING_BUILD_MACHO ' + ('TRUE' if macho else 'FALSE') + ')\n'
                'set(COMPONENT_system ' + ('TRUE' if system else 'FALSE') + ')\n'
                'set(DARLING_NO_EXECUTABLES ' + ('TRUE' if no_executables else 'FALSE') + ')\n')
        for name in ('System', 'System/Library'):
            body += ('install(DIRECTORY DESTINATION ' + literal('libexec/darling/' + name)
                     + ' COMPONENT core)\n' + declarations.call(declarations.record(name)))
        body += ('if(DARLING_BUILD_MACHO AND COMPONENT_system)\n'
                 'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME system)\n'
                 'include(darling_unit)\n'
                 'darling_add_unit(openssl_certificates ' + literal(self.provider) + ' certificates)\n'
                 'endif()\n')
        return self.fixture.configure(body, minimum='3.14', expect=expect,
                                      error_prefix=error_prefix)

    def build(self, project, target=None, expect=True):
        arguments = [CMAKE, '--build', project.build, '--parallel', '2']
        if target:
            arguments += ['--target', target]
        result = self.fixture.command(*arguments)
        if expect:
            self.assertEqual(result.returncode, 0, result.stdout)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout)
        return result

    def expected(self, project):
        records = {path: ('directory', 0o755, None) for path in DIRECTORIES}
        collisions = {}
        for source in sorted((self.provider / 'certs').glob('*.crt')):
            content = digest(source)
            if content not in self.subject_hashes:
                result = self.fixture.command('openssl', 'x509', '-noout', '-subject_hash_old', '-in', source)
                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertRegex(result.stdout.strip(), r'^[0-9a-f]{8}$')
                self.subject_hashes[content] = result.stdout.strip()
            subject = self.subject_hashes[content]
            suffix = collisions.get(subject, 0)
            collisions[subject] = suffix + 1
            records[CERTS + '/' + source.name] = ('file', 0o644, content)
            records[CERTS + '/' + subject + '.' + str(suffix)] = ('symlink', 0o777, source.name)
        for source, destination in COPIED.items():
            records[BUNDLE + '/' + destination] = (
                'file', 0o644, digest(self.provider / 'security-bundle-resources' / source))
        for name in GENERATED:
            source = project.build / 'certs/Certificates.bundle/Contents/Resources' / name
            records[BUNDLE + '/Contents/Resources/' + name] = ('file', 0o644, digest(source))
        return records

    def assert_package(self, project, destination, expected):
        native = snapshot(destination / 'libexec/darling')
        self.assertEqual(native, {'System': ('directory', 0o755, None),
                                  'System/Library': ('directory', 0o755, None), **expected})
        records = self.fixture.catalog(destination, 'system', installed=True)
        self.assertEqual(set(records), set(expected))
        for path, (kind, mode, payload) in expected.items():
            record = records[path]
            self.assertEqual((record['type'], record['uid'], record['gid'], record['mode']),
                             (kind, 0, 0, format(mode, '04o')), path)
            if kind == 'symlink':
                self.assertEqual(record['target'], payload, path)
        plans = [path for path in project.build.rglob('plan.json')
                 if path.parent.name == 'certificate-resources']
        self.assertEqual(len(plans), 1, 'one certificate archive selection must be configured')
        archive_path = plans[0].parent / ('certificate-resources-' + digest(plans[0]) + '.tar')
        self.assertTrue(archive_path.is_file(), 'the archive for the current selection must be built')
        with tarfile.open(archive_path, 'r:') as archive:
            members = archive.getmembers()
            self.assertEqual(len(members), len(expected))
            self.assertEqual({member.name.rstrip('/') for member in members}, set(expected))
            for member in members:
                name = member.name.rstrip('/')
                kind, mode, payload = expected[name]
                self.assertEqual((member.uid, member.gid, member.mode), (0, 0, mode), name)
                actual_kind = ('directory' if member.isdir() else 'symlink' if member.issym()
                               else 'file' if member.isfile() else 'unsupported')
                self.assertEqual(actual_kind, kind, name)
                if kind == 'symlink':
                    self.assertEqual(member.linkname, payload, name)
                elif kind == 'file':
                    self.assertEqual(hashlib.sha256(archive.extractfile(member).read()).hexdigest(), payload, name)
        return native

    def test_actual_producer_covers_all_310_objects_and_aliases(self):
        self.assertNotEqual(os.geteuid(), 0)
        project = self.configure()
        self.build(project)
        expected = self.expected(project)
        self.assertEqual(len(expected), 310)
        destination = self.fixture.install(project)
        self.assert_package(project, destination, expected)

    def test_selected_snapshot_excludes_generated_extras_and_unused_copies(self):
        project = self.configure()
        self.build(project, 'build-security-certificates')
        expected = self.expected(project)
        resources = project.build / 'certs/Certificates.bundle/Contents/Resources'
        (resources / 'unselected-extra').write_bytes(b'not an installed input\n')
        (resources / 'Allowed.plist').write_bytes(b'ignored generated copy\n')
        alias = next(path for path in (project.build / 'certs').iterdir() if path.is_symlink())
        alias.unlink()
        alias.symlink_to('ignored-build-link')
        self.build(project)
        destination = self.fixture.install(project)
        installed = self.assert_package(project, destination, expected)

        # Installation consumes the built archive. Changing source or generated
        # input bytes afterward does not silently rebuild or authorize them.
        (self.provider / 'security-bundle-resources/Allowed.plist').write_bytes(b'after-build input\n')
        (resources / 'certsTable.data').write_bytes(b'after-build generated bytes\n')
        again = self.fixture.install(project)
        self.assertEqual(snapshot(again / 'libexec/darling'), installed)
        self.assertEqual(self.fixture.catalog(again, 'system', installed=True),
                         self.fixture.catalog(destination, 'system', installed=True))

    def test_policy_is_independent_and_source_recipe_rebuilds(self):
        certificate = sorted((self.provider / 'certs').glob('*.crt'))[0]
        certificate.chmod(0o600)
        resource = self.provider / 'security-bundle-resources/Allowed.plist'
        resource.write_bytes(resource.read_bytes() + b'\n')
        resource.chmod(0o600)
        project = self.configure()
        self.build(project)
        expected = self.expected(project)
        self.assert_package(project, self.fixture.install(project), expected)

        generated = project.build / 'certs/Certificates.bundle/Contents/Resources/certsTable.data'
        before = generated.stat().st_mtime_ns
        changed = max(time.time_ns(), before + 1_000_000)
        os.utime(certificate, ns=(changed, changed))
        self.build(project)
        self.assertGreater(generated.stat().st_mtime_ns, before,
                           'selected certificate changes must rebuild the bundle')

        # A new valid source is selected only through the configure-time recipe.
        # Sorting before the original also exercises collision suffix ordering.
        added = self.provider / 'certs/0000 Fixture Duplicate.crt'
        shutil.copy2(certificate, added)
        self.build(project)
        updated = self.expected(project)
        self.assertEqual(len(updated), len(expected) + 2)
        destination = self.fixture.install(project)
        self.assert_package(project, destination, updated)
        subject = self.subject_hashes[digest(added)]
        self.assertEqual(os.readlink(destination / 'libexec/darling' / CERTS / (subject + '.0')), added.name)

    def test_source_symlink_and_selected_generated_kind_are_rejected(self):
        certificate = sorted((self.provider / 'certs').glob('*.crt'))[0]
        saved = self.fixture.root / 'saved-certificate.crt'
        certificate.rename(saved)
        certificate.symlink_to(saved)
        self.configure(expect=False)
        certificate.unlink()
        certificate.mkdir()
        self.configure(expect=False)
        certificate.rmdir()
        saved.rename(certificate)

        certificate_directory = self.provider / 'certs'
        saved_directory = self.fixture.root / 'saved-certificates'
        certificate_directory.rename(saved_directory)
        certificate_directory.mkdir()
        self.configure(expect=False, error_prefix='Certificate source recipe selected no certificates')
        certificate_directory.rmdir()
        saved_directory.rename(certificate_directory)

        project = self.configure()
        self.build(project, 'build-security-certificates')
        selected = project.build / 'certs/Certificates.bundle/Contents/Resources/certsTable.data'
        selected.unlink()
        selected.mkdir()
        result = self.build(project, expect=False)
        self.assertRegex(result.stdout.lower(), r'regular|directory|file type|kind')
        self.assertFalse(list(project.build.rglob('certificate-resources-*.tar')))

        resources = self.provider / 'security-bundle-resources'
        saved_resources = self.fixture.root / 'saved-resources'
        resources.rename(saved_resources)
        resources.symlink_to(saved_resources, target_is_directory=True)
        parent_link = self.configure()
        result = self.build(parent_link, expect=False)
        self.assertRegex(result.stdout.lower(), r'symlink|symbolic|directory|ancestor')
        self.assertFalse(list(parent_link.build.rglob('certificate-resources-*.tar')))

    def test_component_and_no_executables_selection(self):
        project = self.configure(no_executables=True)
        self.build(project)
        expected = self.expected(project)
        self.assertEqual(len(expected), 310)
        core = self.fixture.install(project, component='core')
        self.assertEqual(set(snapshot(core / 'libexec/darling')), {'System', 'System/Library'})
        self.assertFalse((core / 'share/darling/guest-metadata/system.json').exists())
        system = self.fixture.install(project, component='system')
        self.assert_package(project, system, expected)
        self.assertFalse((system / 'share/darling/guest-metadata/core.json').exists())
        for options in ({'system': False}, {'macho': False}):
            with self.subTest(options=options):
                excluded = self.configure(**options)
                self.build(excluded)
                destination = self.fixture.install(excluded)
                self.assertEqual(set(snapshot(destination / 'libexec/darling')), {'System', 'System/Library'})
                self.assertFalse((destination / 'share/darling/guest-metadata/system.json').exists())


def load_tests(loader, tests, pattern):
    # The recorder reuses the declaration fixture implementation. Its inherited
    # test methods belong to that separate suite, not this producer's coverage.
    return loader.loadTestsFromTestCase(CertificateArchive)


if __name__ == '__main__':
    unittest.main()
