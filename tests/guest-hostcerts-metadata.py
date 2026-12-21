#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the actual hostcerts producer's install policy in private trees.

Only the imported executable and its certificate-generator dependency are
modeled: a tiny native executable and explicit backup bytes stand in for them.
The actual CMake producer, launch plist and bundled cert.pem are used. Nothing
installed is executed, and no certificate/trust behavior is tested here.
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
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = Path(os.environ.get('DARLING_HOSTCERTS_SOURCE_ROOT', ROOT)).resolve()
POLICY_ROOT = Path(os.environ.get('DARLING_HOSTCERTS_POLICY_SOURCE_ROOT', ROOT)).resolve()
PARENTS = ('System', 'System/Library', 'System/Library/LaunchDaemons', 'usr', 'usr/libexec')
OUTPUTS = {
    'usr/libexec/darling-hostcerts-import': ('file', '0755'),
    'System/Library/LaunchDaemons/org.darlinghq.hostcerts.plist': ('file', '0644'),
    'usr/libexec/darling-hostcerts': ('directory', '0755'),
    'usr/libexec/darling-hostcerts/certsIndex.data': ('file', '0644'),
    'usr/libexec/darling-hostcerts/certsTable.data': ('file', '0644'),
    'usr/libexec/darling-hostcerts/cert.pem': ('file', '0644'),
}


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


declarations = load('hostcerts_declarations', ROOT / 'tests/guest-metadata-declarations.py')
envelope = load('hostcerts_envelope', ROOT / 'tools/install/complete-image-envelope.py')
literal = declarations.literal


class RecordedFixture(declarations.GuestMetadataDeclarations):
    def setUp(self):
        super().setUp()
        self.commands = []
        if os.environ.get('DARLING_HOSTCERTS_METADATA_EVIDENCE'):
            base = Path(os.environ['DARLING_HOSTCERTS_METADATA_EVIDENCE'])
            base.mkdir(parents=True, exist_ok=True)
            self.root = Path(tempfile.mkdtemp(prefix='fixture-', dir=base))

    def command(self, *arguments, env=None):
        environment = {key: os.environ[key] for key in ('PATH', 'HOME', 'USER', 'LOGNAME', 'LD_LIBRARY_PATH') if key in os.environ}
        environment.update(LC_ALL='C', LANG='C', PYTHONDONTWRITEBYTECODE='1')
        if env is not None and 'DESTDIR' in env:
            environment['DESTDIR'] = env['DESTDIR']
        argv = [str(value) for value in arguments]
        result = subprocess.run(argv, cwd=self.root, env=environment, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
        log = self.root / ('command-%03d.log' % len(self.commands))
        log.write_text(result.stdout)
        self.commands.append({'argv': argv, 'cwd': str(self.root), 'environment': environment,
                              'returncode': result.returncode, 'output': str(log),
                              'output_sha256': hashlib.sha256(result.stdout.encode()).hexdigest()})
        (self.root / 'commands.json').write_text(json.dumps(self.commands, indent=2) + '\n')
        return result


def snapshot(directory):
    result = {}
    for item in directory.rglob('*'):
        value = item.lstat()
        name = item.relative_to(directory).as_posix()
        if stat.S_ISDIR(value.st_mode):
            result[name] = ('directory', stat.S_IMODE(value.st_mode), None)
        elif stat.S_ISREG(value.st_mode):
            result[name] = ('file', stat.S_IMODE(value.st_mode), hashlib.sha256(item.read_bytes()).hexdigest())
        else:
            raise AssertionError('unexpected installed object: ' + name)
    return result


class HostcertsMetadata(unittest.TestCase):
    def setUp(self):
        self.fixture = RecordedFixture()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def body(self, *, policy=True, system=True, macho=True, complete=False):
        source = (POLICY_ROOT / 'src/CMakeLists.txt').read_text()
        native_gate = re.search(r'if \(NOT DARLING_BUILD_MACHO\)\n\s*return\(\)\nendif\(\)\n'
                                r'set\(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME "core"\)', source)
        selected = re.search(r'if \(COMPONENT_system\)\n\s*add_subdirectory\(hostcerts\)\nendif\(\)', source)
        self.assertIsNotNone(native_gate, 'actual Mach-O/core ownership gate changed')
        self.assertIsNotNone(selected, 'actual hostcerts selection gate changed')
        text = ('enable_language(C)\n'
                'set(CMAKE_MODULE_PATH ' + literal(ROOT / 'cmake') + ')\n'
                'set(DARLING_BUILD_MACHO ' + ('TRUE' if macho else 'FALSE') + ')\n'
                'set(COMPONENT_system ' + ('TRUE' if system else 'FALSE') + ')\n'
                'file(WRITE "${CMAKE_SOURCE_DIR}/fixture.c" "int main(void) { return 0; }\\n")\n'
                'function(add_darling_executable name)\n'
                'add_executable(${name} "${CMAKE_SOURCE_DIR}/fixture.c")\nendfunction()\n'
                'function(target_link_libraries)\nendfunction()\n'
                'add_custom_target(build-security-certificates)\n')
        for name in PARENTS:
            text += ('install(DIRECTORY DESTINATION ' + literal('libexec/darling/' + name)
                     + ' COMPONENT core)\n' + declarations.call(declarations.record(name)))
        if macho and system:
            producer = POLICY_ROOT / 'src/hostcerts/CMakeLists.txt'
            text += ('file(MAKE_DIRECTORY "${CMAKE_SOURCE_DIR}/src/hostcerts")\n'
                     'configure_file(' + literal(producer) + ' "${CMAKE_SOURCE_DIR}/src/hostcerts/CMakeLists.txt" COPYONLY)\n'
                     'file(COPY ' + literal(SOURCE_ROOT / 'src/hostcerts/org.darlinghq.hostcerts.plist')
                     + ' DESTINATION "${CMAKE_SOURCE_DIR}/src/hostcerts")\n'
                     'file(MAKE_DIRECTORY "${CMAKE_SOURCE_DIR}/src/external/libressl-3.3.6")\n'
                     'file(COPY ' + literal(SOURCE_ROOT / 'src/external/libressl-3.3.6/cert.pem')
                     + ' DESTINATION "${CMAKE_SOURCE_DIR}/src/external/libressl-3.3.6")\n'
                     'file(MAKE_DIRECTORY "${CMAKE_BINARY_DIR}/certs/Certificates.bundle/Contents/Resources")\n'
                     'file(WRITE "${CMAKE_BINARY_DIR}/certs/Certificates.bundle/Contents/Resources/certsIndex.data" "modeled index bytes\\n")\n'
                     'file(WRITE "${CMAKE_BINARY_DIR}/certs/Certificates.bundle/Contents/Resources/certsTable.data" "modeled table bytes\\n")\n')
        if not policy:
            # Suppress only metadata emission, after the fixture parents were
            # authored. All actual native install and dependency clauses run.
            text += 'function(darling_declare_guest_metadata)\nendfunction()\n'
        text += ('file(MAKE_DIRECTORY "${CMAKE_SOURCE_DIR}/src")\n'
                 'file(WRITE "${CMAKE_SOURCE_DIR}/src/CMakeLists.txt" '
                 + literal(native_gate.group() + '\n' + selected.group() + '\n') + ')\n'
                 'add_subdirectory(src)\n')
        if complete:
            text += ('include(darling_complete_image)\n'
                     'darling_install_guest_metadata_declarations()\n'
                     'darling_generate_guest_image_declarations(ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755 COMPONENT core)\n'
                     'darling_install_guest_metadata_payloads()\n')
        return text

    def configure(self, **options):
        project = self.fixture.configure(self.body(**options), minimum='3.14', finalize=not options.get('complete', False))
        self.fixture.build(project)
        return project

    def records(self, destination):
        return self.fixture.catalog(destination, 'core', installed=True)

    def stage(self, destination, name):
        directory = self.fixture.root / name
        directory.mkdir(mode=0o700)
        shutil.copytree(destination / 'libexec/darling', directory / 'tree', symlinks=True)
        shutil.copytree(destination / 'share/darling/guest-metadata', directory / 'metadata', symlinks=True)
        (directory / 'tree').chmod(0o700)
        (directory / 'metadata').chmod(0o700)
        return directory

    def test_actual_producer_keeps_native_outputs_and_authors_six_objects(self):
        self.assertNotEqual(os.geteuid(), 0)
        baseline = self.configure(policy=False)
        native = snapshot(self.fixture.install(baseline) / 'libexec/darling')
        project = self.configure()
        destination = self.fixture.install(project)
        self.assertEqual(snapshot(destination / 'libexec/darling'), native)
        self.assertEqual(set(native), set(PARENTS) | set(OUTPUTS))
        records = self.records(destination)
        self.assertEqual(set(records), set(PARENTS) | set(OUTPUTS))
        for name, (kind, mode) in OUTPUTS.items():
            self.assertEqual((records[name]['type'], records[name]['uid'], records[name]['gid'], records[name]['mode']),
                             (kind, 0, 0, mode))
            value = (destination / 'libexec/darling' / name).lstat()
            self.assertEqual((value.st_uid, value.st_gid), (os.getuid(), os.getgid()))
        for name in PARENTS:
            self.assertEqual((records[name]['type'], records[name]['mode']), ('directory', '0755'))
        self.assertEqual((destination / 'libexec/darling/usr/libexec/darling-hostcerts/cert.pem').read_bytes(),
                         (SOURCE_ROOT / 'src/external/libressl-3.3.6/cert.pem').read_bytes())
        self.assertEqual((destination / 'libexec/darling/System/Library/LaunchDaemons/org.darlinghq.hostcerts.plist').read_bytes(),
                         (SOURCE_ROOT / 'src/hostcerts/org.darlinghq.hostcerts.plist').read_bytes())

    def test_actual_system_gate_retains_inherited_core_component(self):
        project = self.configure()
        core = self.fixture.install(project, 'core')
        self.assertEqual(set(self.records(core)), set(PARENTS) | set(OUTPUTS))
        system = self.fixture.install(project, 'system')
        self.assertFalse((system / 'libexec/darling').exists())
        self.assertFalse((system / 'share/darling/guest-metadata').exists())
        for options in ({'system': False}, {'macho': False}):
            with self.subTest(options=options):
                disabled = self.configure(**options)
                destination = self.fixture.install(disabled)
                self.assertEqual(set(self.records(destination)), set(PARENTS))
                self.assertFalse((disabled.source / 'src/hostcerts').exists())
                self.assertFalse((destination / 'libexec/darling/usr/libexec/darling-hostcerts-import').exists())

    def test_missing_backup_refuses_rebuild_and_install_requires_built_archive(self):
        project = self.configure(complete=True)
        sources = (project.build / 'certs/Certificates.bundle/Contents/Resources/certsIndex.data',
                   project.build / 'certs/Certificates.bundle/Contents/Resources/certsTable.data',
                   project.source / 'src/external/libressl-3.3.6/cert.pem')
        for number, source in enumerate(sources):
            with self.subTest(source=source.name):
                original = source.read_bytes()
                source.unlink()
                try:
                    # Installing an existing archive intentionally uses its
                    # completed snapshot. Remove that build output to exercise
                    # a new build with an unavailable selected input.
                    for artifact in project.build.glob('src/hostcerts/CMakeFiles/guest-archives/host-certificate-resources/*.tar*'):
                        artifact.unlink()
                    rebuilt = self.fixture.command(declarations.CMAKE, '--build', project.build,
                                                   '--target', 'guest-archive-host-certificate-resources')
                    self.assertNotEqual(rebuilt.returncode, 0)
                    self.assertIn(source.name, rebuilt.stdout)
                    stage = self.fixture.root / ('refused-' + str(number))
                    result = self.fixture.command(declarations.CMAKE, '-DCOMPONENT=core', '-P',
                                                  project.build / 'cmake_install.cmake', env={'DESTDIR': str(stage)})
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn('Guest archive installation failed', result.stdout)
                    destination = stage / project.prefix.relative_to('/')
                    self.assertFalse((destination / 'share/darling/guest-metadata/generation.manifest').exists())
                finally:
                    source.write_bytes(original)
                    self.fixture.build(project)

    def test_complete_payload_binding_rejects_backup_and_namespace_changes(self):
        project = self.configure(complete=True)
        destination = self.fixture.install(project)
        plan = project.build / 'guest-image/declarations.json'
        completed = self.stage(destination, 'complete')
        receipt = envelope.complete(completed, plan, 'a' * 32)
        self.assertEqual(receipt['entry_count'], 11)
        for flag in envelope.contract.FALSE_QUALIFICATIONS:
            self.assertIs(receipt[flag], False)
        for kind in ('backup', 'extra', 'kind'):
            with self.subTest(kind=kind):
                damaged = self.stage(destination, kind)
                if kind == 'backup':
                    (damaged / 'tree/usr/libexec/darling-hostcerts/certsTable.data').write_bytes(b'changed table')
                elif kind == 'extra':
                    (damaged / 'tree/usr/libexec/darling-hostcerts/unlisted.data').write_bytes(b'new')
                else:
                    target = damaged / 'tree/usr/libexec/darling-hostcerts-import'
                    target.unlink()
                    target.symlink_to('darling-hostcerts/certsTable.data')
                reason = {'backup': 'payload differs', 'extra': 'namespace',
                          'kind': 'physical type differs'}[kind]
                with self.assertRaisesRegex(envelope.EnvelopeError, reason):
                    envelope.complete(damaged, plan, 'b' * 32)
                self.assertFalse((damaged / 'image.json').exists())


if __name__ == '__main__':
    unittest.main(defaultTest='HostcertsMetadata')
