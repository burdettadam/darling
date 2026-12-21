#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise normal installed-component metadata and actual maintainer scripts.

Native files and CMake component installs are real. The shutdown executable is
a test-owned stand-in; these controls run no Darling guest or package transaction.
"""

import errno
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
CMAKE = os.environ.get('CMAKE', 'cmake')
HELPER = ROOT / 'tools/debian/finalize-guest-metadata.py'
PRODUCER = ROOT / 'cmake/guest-metadata-payloads.py'
GENERATION = 'generation.manifest'
PAYLOADS = 'payloads.manifest'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def cmake_literal(value):
    value = str(value)
    equals = ''
    while ']' + equals + ']' in value + ']' + equals:
        equals += '='
    return '[' + equals + '[' + value + ']' + equals + ']'


class PackageMetadata(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='darling-package-metadata-')
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.install_root = self.base / 'root'
        self.prefix = self.install_root / 'usr'
        self.lower = self.prefix / 'libexec/darling'
        self.catalog = self.prefix / 'share/darling/guest-metadata'
        self.programs = self.prefix / 'lib/darling'
        for path in (self.lower / 'data', self.catalog, self.programs):
            path.mkdir(parents=True)
        (self.lower / 'data/core').write_bytes(b'core installed bytes\n')
        (self.lower / 'data/optional').write_bytes(b'optional installed bytes\n')
        (self.lower / 'alias').symlink_to('data/core')
        shutil.copyfile(HELPER, self.programs / HELPER.name)
        shutil.copyfile(PRODUCER, self.programs / PRODUCER.name)
        self.helper = load('package_metadata_' + self.base.name, self.programs / HELPER.name)
        self.producer = self.helper.load_producer()
        self.core_entries = [self.entry('data', 'directory'), self.entry('data/core'),
                             self.entry('alias', 'symlink', target='data/core')]
        self.optional_entries = [self.entry('data/optional')]
        self.write_catalog('core', self.core_entries)
        self.write_catalog('cli', self.optional_entries)
        self.shutdown('exit 0\n')

    @staticmethod
    def entry(path, kind='file', **extra):
        result = {'path': path, 'type': kind, 'uid': 123, 'gid': 456, 'mode': '0755'}
        result.update(extra)
        return result

    def write_catalog(self, component, entries):
        data = {'format': 1, 'kind': 'darling-guest-metadata-declarations', 'component': component,
                'coverage': 'partial', 'runtime_admitted': False, 'entries': entries}
        (self.catalog / (component + '.json')).write_text(json.dumps(data, separators=(',', ':')))

    def shutdown(self, body):
        (self.programs / 'shutdown-user.sh').write_text('#!/bin/sh\nset -e\n'
            '[ "$#" = 1 ] && [ "$1" = ' + shlex.quote(str(self.prefix)) + ' ] || exit 79\n' + body)

    def finalize(self):
        return self.helper.finalize(str(self.prefix), self.producer)

    def records(self):
        return ((self.catalog / GENERATION).read_bytes(), (self.catalog / PAYLOADS).read_bytes())

    def assert_no_records(self):
        self.assertFalse((self.catalog / GENERATION).exists())
        self.assertFalse((self.catalog / PAYLOADS).exists())

    def run_script(self, script, action, *arguments):
        environment = dict(os.environ, DPKG_ROOT=str(self.install_root))
        return subprocess.run(['/bin/sh', str(ROOT / 'debian' / script), action, *arguments],
                              env=environment, capture_output=True, text=True, timeout=5)

    def test_exact_installed_subset_and_explicit_metadata(self):
        result = self.finalize()
        self.assertEqual((result['catalogs'], result['regular_files']), (2, 2))
        generation, payloads = self.records()
        self.assertEqual(result['generation'], hashlib.sha256(generation).hexdigest())
        self.assertEqual(result['payloads_sha256'], hashlib.sha256(payloads).hexdigest())
        self.assertEqual(set(self.producer.manifest_entries(generation)), {'cli.json', 'core.json'})
        observed = json.loads(payloads)
        self.assertEqual(observed['declarations'], result['generation'])
        self.assertEqual({record['path'] for record in observed['files']}, {'data/core', 'data/optional'})
        for record in observed['files']:
            value = (self.lower / record['path']).read_bytes()
            self.assertEqual((record['size'], record['sha256']), (str(len(value)), hashlib.sha256(value).hexdigest()))
        self.assertEqual(json.loads((self.catalog / 'core.json').read_text())['entries'], self.core_entries)
        for name in (GENERATION, PAYLOADS):
            self.assertEqual(stat.S_IMODE((self.catalog / name).stat().st_mode), 0o644)

    def test_repeat_and_native_payload_transformation(self):
        self.finalize()
        first = self.records()
        self.finalize()
        self.assertEqual(self.records(), first)
        (self.lower / 'data/core').write_bytes(b'bytes after package transformations')
        os.chmod(self.lower / 'data/core', 0o600)
        self.finalize()
        self.assertEqual(self.records()[0], first[0])
        self.assertNotEqual(self.records()[1], first[1])
        self.assertEqual(json.loads((self.catalog / 'core.json').read_text())['entries'], self.core_entries)

    def test_component_addition_update_and_removal(self):
        self.finalize()
        (self.catalog / 'cli.json').unlink()
        (self.lower / 'data/optional').unlink()
        removed = self.finalize()
        self.assertEqual((removed['catalogs'], removed['regular_files']), (1, 1))
        (self.lower / 'new').write_bytes(b'new native component')
        self.write_catalog('core_native', [self.entry('new', uid=0, gid=0)])
        added = self.finalize()
        self.assertEqual((added['catalogs'], added['regular_files']), (2, 2))
        self.write_catalog('core_native', [self.entry('new', uid=100, gid=200, mode='0600')])
        updated = self.finalize()
        self.assertNotEqual(updated['generation'], added['generation'])

    def test_unknown_entry_and_empty_catalog_set_are_refused(self):
        self.finalize()
        unknown = self.catalog / 'administrator-note'
        unknown.write_bytes(b'keep this')
        with self.assertRaises(ValueError):
            self.finalize()
        self.assert_no_records()
        self.assertEqual(unknown.read_bytes(), b'keep this')
        unknown.unlink()
        for name in ('core.json', 'cli.json'):
            (self.catalog / name).unlink()
        with self.assertRaises(ValueError):
            self.finalize()
        self.assert_no_records()

    def test_malformed_and_conflicting_catalogs_withdraw_previous_records(self):
        self.finalize()
        (self.catalog / 'cli.json').write_bytes(b'{}')
        with self.assertRaises(ValueError):
            self.finalize()
        self.assert_no_records()
        self.write_catalog('cli', self.core_entries)
        with self.assertRaises(ValueError):
            self.finalize()
        self.assert_no_records()

    def test_missing_and_nonregular_regular_payloads_fail_without_blocking(self):
        path = self.lower / 'data/optional'
        path.unlink()
        for kind in ('missing', 'fifo', 'symlink', 'directory'):
            with self.subTest(kind=kind):
                if kind == 'fifo': os.mkfifo(path)
                elif kind == 'symlink': path.symlink_to('/dev/null')
                elif kind == 'directory': path.mkdir()
                result = subprocess.run([sys.executable, '-I', str(self.programs / HELPER.name),
                                         '--prefix', str(self.prefix)], capture_output=True, text=True, timeout=3)
                self.assertNotEqual(result.returncode, 0)
                self.assert_no_records()
                if path.is_dir() and not path.is_symlink(): path.rmdir()
                elif path.exists() or path.is_symlink(): path.unlink()

    def test_directory_and_literal_link_declarations_are_checked(self):
        link = self.lower / 'alias'
        link.unlink()
        link.symlink_to('data/optional')
        with self.assertRaises(ValueError):
            self.finalize()
        self.assert_no_records()
        link.unlink()
        link.symlink_to('data/core')
        self.write_catalog('core', self.core_entries + [self.entry('missing', 'directory')])
        with self.assertRaises(FileNotFoundError):
            self.finalize()
        self.assert_no_records()

    def test_zoneinfo_repair_preserves_unexpected_and_untrusted_links(self):
        relative = 'private/var/db/timezone/zoneinfo'
        link = self.lower / relative
        link.parent.mkdir(parents=True)
        self.write_catalog('core', self.core_entries + [
            self.entry(relative, 'symlink', target='/usr/share/zoneinfo',
                       uid=0, gid=0, mode='0777')])
        old_target = '../../../../../../share/zoneinfo'
        for action, target, message in (
                ('configure', '/some/other/target', 'different installed symlink target'),
                ('triggered', old_target, 'different installed symlink target'),
                ('configure', old_target, 'requires protected installation directories')):
            with self.subTest(action=action, target=target):
                link.symlink_to(target)
                result = self.run_script('darling-core.postinst', action)
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn(message, result.stderr)
                self.assertEqual(os.readlink(link), target)
                self.assert_no_records()
                link.unlink()

    def test_manifest_symlinks_preserve_referent(self):
        for name in (GENERATION, PAYLOADS):
            with self.subTest(name=name):
                self.finalize()
                (self.catalog / name).unlink()
                outside = self.base / ('outside-' + name)
                outside.write_bytes(b'preserve')
                (self.catalog / name).symlink_to(outside)
                with self.assertRaises(ValueError):
                    self.finalize()
                self.assertTrue((self.catalog / name).is_symlink())
                self.assertEqual(outside.read_bytes(), b'preserve')
                (self.catalog / name).unlink()

    def test_catalog_and_parent_symlinks_are_refused(self):
        original = (self.catalog / 'cli.json').read_bytes()
        outside = self.base / 'outside-catalog'
        outside.write_bytes(original)
        (self.catalog / 'cli.json').unlink()
        (self.catalog / 'cli.json').symlink_to(outside)
        with self.assertRaises(OSError): self.finalize()
        self.assertEqual(outside.read_bytes(), original)
        (self.catalog / 'cli.json').unlink()
        self.write_catalog('cli', self.optional_entries)
        self.finalize()
        expected = self.records()
        relocated = self.base / 'relocated-catalog'
        self.catalog.rename(relocated)
        self.catalog.symlink_to(relocated)
        with self.assertRaises(OSError): self.finalize()
        self.assertEqual(((relocated / GENERATION).read_bytes(), (relocated / PAYLOADS).read_bytes()), expected)

    def test_generation_write_and_readback_failures_leave_no_completion(self):
        with patch.object(self.producer.os, 'write', side_effect=OSError('injected write failure')):
            with self.assertRaises(OSError): self.finalize()
        self.assert_no_records()
        original = self.producer.read_regular
        def read(parent, name, limit):
            result = original(parent, name, limit)
            return result + b'changed' if name == GENERATION else result
        with patch.object(self.producer, 'read_regular', read):
            with self.assertRaises(ValueError): self.finalize()
        self.assert_no_records()
        self.assertEqual(set(os.listdir(self.catalog)), {'core.json', 'cli.json'})

    def test_failed_payload_publication_withdraws_own_generation(self):
        original = self.producer.publish
        def publish(parent, data, filename=PAYLOADS):
            if filename == PAYLOADS: raise OSError('injected payload publication failure')
            return original(parent, data, filename)
        with patch.object(self.producer, 'publish', publish):
            with self.assertRaises(OSError): self.finalize()
        self.assert_no_records()

    def test_descriptor_exhaustion_after_generation_publication_withdraws_it(self):
        original_open = self.producer.os.open
        original_publish = self.producer.publish
        generation_published = False
        def publish(*arguments):
            nonlocal generation_published
            result = original_publish(*arguments)
            if len(arguments) == 3 and arguments[2] == GENERATION:
                generation_published = True
            return result
        def open_file(*arguments, **keywords):
            if generation_published:
                raise OSError(errno.EMFILE, 'injected descriptor exhaustion')
            return original_open(*arguments, **keywords)
        with patch.object(self.producer, 'publish', publish), patch.object(self.producer.os, 'open', open_file):
            with self.assertRaises(OSError) as error: self.finalize()
        self.assertEqual(error.exception.errno, errno.EMFILE)
        self.assert_no_records()

    def test_catalog_mutation_during_hashing_is_refused(self):
        original = self.producer.payload_record
        def record(*arguments):
            result = original(*arguments)
            (self.catalog / 'cli.json').write_bytes(b'{}')
            return result
        with patch.object(self.producer, 'payload_record', record):
            with self.assertRaises(ValueError): self.finalize()
        self.assert_no_records()

    def test_failed_observation_preserves_other_publishers_generation(self):
        def record(*arguments):
            replacement = self.catalog / 'replacement'
            replacement.write_bytes(b'another publication')
            replacement.replace(self.catalog / GENERATION)
            raise OSError('injected observation failure')
        with patch.object(self.producer, 'record_opened', record):
            with self.assertRaises(OSError): self.finalize()
        self.assertEqual((self.catalog / GENERATION).read_bytes(), b'another publication')
        self.assertFalse((self.catalog / PAYLOADS).exists())

    def test_busy_finalizer_does_not_withdraw_active_records(self):
        self.finalize()
        expected = self.records()
        descriptor = os.open(self.catalog, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(BlockingIOError): self.finalize()
            self.assertEqual(self.records(), expected)
        finally:
            os.close(descriptor)

    def test_invalid_prefix_cannot_be_reinterpreted_as_root(self):
        for prefix in ('', 'relative', str(self.prefix) + '/..', str(self.prefix) + '//'):
            with self.subTest(prefix=prefix):
                with self.assertRaises(ValueError): self.helper.finalize(prefix, self.producer)
        self.assert_no_records()

    def test_metadata_and_payload_bounds(self):
        with patch.object(self.producer, 'MAX_CATALOGS', 1):
            with self.assertRaises(ValueError): self.finalize()
        with patch.object(self.producer, 'MAX_METADATA_BYTES', 8):
            with self.assertRaises(ValueError): self.finalize()
        with patch.object(self.producer, 'MAX_FILE_BYTES', 1):
            with self.assertRaises(ValueError): self.finalize()
        self.assert_no_records()

    def test_postinst_configure_and_triggered_finalize_after_shutdown(self):
        self.shutdown('printf after-shutdown > ' + shlex.quote(str(self.lower / 'data/core')) + '\n')
        for action in ('configure', 'triggered'):
            result = self.run_script('darling-core.postinst', action, '/usr/share/darling/guest-metadata')
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            records = {item['path']: item for item in json.loads(self.records()[1])['files']}
            self.assertEqual(records['data/core']['sha256'], hashlib.sha256(b'after-shutdown').hexdigest())

    def test_shutdown_failure_prevents_postinst_finalization(self):
        self.shutdown('exit 19\n')
        result = self.run_script('darling-core.postinst', 'configure')
        self.assertEqual(result.returncode, 19)
        self.assert_no_records()

    def test_prerm_selects_the_package_installation_for_shutdown(self):
        marker = self.base / 'selected-prefix'
        self.shutdown('printf selected > ' + shlex.quote(str(marker)) + '\n')
        result = self.run_script('darling-core.prerm', 'upgrade', 'next-version')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(marker.read_bytes(), b'selected')

    def test_abort_postinst_does_not_finalize_incomplete_set(self):
        (self.catalog / 'cli.json').write_bytes(b'{}')
        result = self.run_script('darling-core.postinst', 'abort-upgrade')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_no_records()

    def test_postrm_retains_catalogs_and_unknown_data(self):
        unknown = self.catalog / 'administrator-note'
        for action in ('remove', 'purge', 'disappear'):
            self.finalize()
            unknown.write_bytes(b'preserve')
            for _ in range(2):
                result = self.run_script('darling-core.postrm', action)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assert_no_records()
                self.assertEqual(unknown.read_bytes(), b'preserve')
                self.assertTrue((self.catalog / 'core.json').exists())
            unknown.unlink()

    def test_postrm_upgrade_retains_records(self):
        self.finalize()
        expected = self.records()
        result = self.run_script('darling-core.postrm', 'upgrade', 'next-version')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.records(), expected)

    def test_postrm_refuses_manifest_and_parent_redirects(self):
        outside = self.base / 'unrelated'
        outside.write_bytes(b'keep')
        (self.catalog / GENERATION).symlink_to(outside)
        result = self.run_script('darling-core.postrm', 'remove')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(outside.read_bytes(), b'keep')
        (self.catalog / GENERATION).unlink()
        self.finalize()
        expected = self.records()
        relocation = self.base / 'relocated-share'
        (self.prefix / 'share').rename(relocation)
        (self.prefix / 'share').symlink_to(relocation)
        result = self.run_script('darling-core.postrm', 'purge')
        self.assertNotEqual(result.returncode, 0)
        retained = relocation / 'darling/guest-metadata'
        self.assertEqual(((retained / GENERATION).read_bytes(), (retained / PAYLOADS).read_bytes()), expected)

    def test_real_component_install_is_finalized_by_normal_postinst(self):
        source = self.base / 'source'
        build = self.base / 'build'
        source.mkdir()
        module = cmake_literal(ROOT / 'cmake/darling_guest_metadata.cmake')
        (source / 'CMakeLists.txt').write_text(
            'cmake_minimum_required(VERSION 3.14)\nproject(package_fixture NONE)\n'
            'include(' + module + ')\n'
            'file(WRITE "${CMAKE_BINARY_DIR}/installed" "component-installed bytes")\n'
            'install(FILES "${CMAKE_BINARY_DIR}/installed" DESTINATION libexec/darling/bin COMPONENT addon)\n'
            'darling_declare_guest_metadata(PATH bin TYPE directory UID 0 GID 0 MODE 0755 COMPONENT addon)\n'
            'darling_declare_guest_metadata(PATH bin/installed TYPE file UID 1 GID 2 MODE 0755 COMPONENT addon)\n'
            'darling_install_guest_metadata_declarations()\n'
            'darling_install_guest_metadata_payloads()\n')
        configure = subprocess.run([CMAKE, '-S', str(source), '-B', str(build), '-DCMAKE_INSTALL_PREFIX=/usr'],
                                   capture_output=True, text=True, timeout=20)
        self.assertEqual(configure.returncode, 0, configure.stdout + configure.stderr)
        install = subprocess.run([CMAKE, '-DCOMPONENT=addon', '-P', str(build / 'cmake_install.cmake')],
                                 env=dict(os.environ, DESTDIR=str(self.install_root)),
                                 capture_output=True, text=True, timeout=20)
        self.assertEqual(install.returncode, 0, install.stdout + install.stderr)
        self.assert_no_records()
        self.assertTrue((self.catalog / 'addon.json').exists())
        postinst = self.run_script('darling-core.postinst', 'triggered', '/usr/share/darling/guest-metadata')
        self.assertEqual(postinst.returncode, 0, postinst.stdout + postinst.stderr)
        self.assertEqual(set(self.producer.manifest_entries(self.records()[0])),
                         {'addon.json', 'cli.json', 'core.json'})


if __name__ == '__main__':
    unittest.main()
