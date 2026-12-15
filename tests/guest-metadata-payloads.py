#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise ordinary payload publication with native files and real CMake installs."""

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shlex
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
PRODUCER = ROOT / 'cmake/guest-metadata-payloads.py'
MODULE = ROOT / 'cmake/darling_guest_metadata.cmake'
CMAKE = os.environ.get('CMAKE', 'cmake')
SPEC = importlib.util.spec_from_file_location('guest_metadata_payload_producer', PRODUCER)
producer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(producer)


def literal(value):
    value = str(value)
    equals = ''
    while ']' + equals + ']' in value + ']' + equals:
        equals += '='
    return '[' + equals + '[' + value + ']' + equals + ']'


class Payloads(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='darling-payloads-')
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.lower = self.base / 'lower'
        self.lower.mkdir()
        self.catalog = self.base / 'catalog'
        self.catalog.mkdir()
        (self.lower / 'data').mkdir()
        (self.lower / 'data/file').write_bytes(b'installed file\x00contents\n')
        self.entries = [self.entry('data', 'directory'), self.entry('data/file')]
        self.generation = self.write_catalogs({'core': self.entries})

    def entry(self, path, kind='file', **extra):
        value = dict(path=path, type=kind, uid=123, gid=456, mode='0600')
        value.update(extra)
        return value

    def write_catalogs(self, components):
        records = []
        for component, entries in components.items():
            value = {'format': 1, 'kind': 'darling-guest-metadata-declarations',
                     'component': component, 'coverage': 'partial', 'runtime_admitted': False,
                     'entries': entries}
            data = json.dumps(value, separators=(',', ':')).encode('ascii')
            name = component + '.json'
            (self.catalog / name).write_bytes(data)
            records.append((name, hashlib.sha256(data).hexdigest()))
        data = ('darling-guest-metadata-generation 1\n' + ''.join(
            digest + ' ' + name + '\n' for name, digest in sorted(records))).encode('ascii')
        (self.catalog / producer.GENERATION_NAME).write_bytes(data)
        return hashlib.sha256(data).hexdigest()

    def run_producer(self):
        return producer.produce(str(self.lower), str(self.catalog), self.generation)

    def result(self):
        return json.loads((self.catalog / producer.PAYLOAD_NAME).read_bytes())

    def assert_refused(self, *exceptions):
        with self.assertRaises(exceptions or (ValueError, OSError)):
            self.run_producer()
        self.assertFalse((self.catalog / producer.PAYLOAD_NAME).exists())

    def test_exact_bytes_and_explicit_metadata_remain_separate(self):
        count, digest = self.run_producer()
        value = self.result()
        self.assertEqual(count, 1)
        self.assertEqual(value['format'], 1)
        self.assertEqual(value['kind'], 'darling-guest-payloads')
        self.assertEqual(value['declarations'], self.generation)
        data = (self.lower / 'data/file').read_bytes()
        self.assertEqual(value['files'], [{'path': 'data/file', 'size': str(len(data)),
                                          'sha256': hashlib.sha256(data).hexdigest()}])
        self.assertEqual(digest, hashlib.sha256((self.catalog / producer.PAYLOAD_NAME).read_bytes()).hexdigest())
        self.assertEqual(stat.S_IMODE((self.catalog / producer.PAYLOAD_NAME).stat().st_mode), 0o644)
        self.assertEqual(json.loads((self.catalog / 'core.json').read_bytes())['entries'], self.entries)
        self.assertEqual(set(os.listdir(self.catalog)), {'core.json', producer.GENERATION_NAME, producer.PAYLOAD_NAME})

    def test_repeat_is_deterministic_and_payload_change_changes_only_payload_identity(self):
        self.run_producer()
        first = (self.catalog / producer.PAYLOAD_NAME).read_bytes()
        self.run_producer()
        self.assertEqual((self.catalog / producer.PAYLOAD_NAME).read_bytes(), first)
        (self.lower / 'data/file').write_bytes(b'next installed payload')
        self.run_producer()
        self.assertNotEqual((self.catalog / producer.PAYLOAD_NAME).read_bytes(), first)
        self.assertEqual(self.result()['declarations'], self.generation)

    def test_empty_regular_file_and_nonfile_only_generation(self):
        (self.lower / 'data/file').write_bytes(b'')
        self.run_producer()
        self.assertEqual(self.result()['files'][0]['size'], '0')
        self.assertEqual(self.result()['files'][0]['sha256'], hashlib.sha256(b'').hexdigest())
        self.generation = self.write_catalogs({'core': [self.entry('data', 'directory')]})
        self.run_producer()
        self.assertEqual(self.result()['files'], [])

    def test_hardlink_names_and_literal_path_characters(self):
        odd = 'data/odd ; " \\ ${literal} @text@ [x]'
        os.link(self.lower / 'data/file', self.lower / odd)
        self.generation = self.write_catalogs({'payloads': [self.entry(odd), self.entry('data/file')]})
        (self.catalog / 'core.json').unlink()
        self.run_producer()
        entries = self.result()['files']
        self.assertEqual([item['path'] for item in entries], sorted(
            [odd, 'data/file'], key=lambda name: hashlib.sha256(name.encode('ascii')).hexdigest()))
        self.assertEqual(entries[0]['sha256'], entries[1]['sha256'])

    def test_component_false_suffix_case_matches_declaration_contract(self):
        self.generation = self.write_catalogs({'abc-notfound': self.entries,
                                               'abc-NotFound': [self.entry('extra', 'directory')]})
        (self.catalog / 'core.json').unlink()
        self.run_producer()
        self.assertEqual(len(self.result()['files']), 1)

    def test_negative_zero_json_identity_is_rejected(self):
        data = (self.catalog / 'core.json').read_bytes().replace(b'"uid":123', b'"uid":-0')
        (self.catalog / 'core.json').write_bytes(data)
        manifest = ('darling-guest-metadata-generation 1\n' + hashlib.sha256(data).hexdigest() + ' core.json\n').encode()
        (self.catalog / producer.GENERATION_NAME).write_bytes(manifest)
        self.generation = hashlib.sha256(manifest).hexdigest()
        self.assert_refused(ValueError)

    def test_missing_and_nonregular_payloads_are_refused_without_blocking(self):
        path = self.lower / 'data/file'
        for kind in ('missing', 'directory', 'symlink', 'fifo'):
            with self.subTest(kind=kind):
                if path.exists() or path.is_symlink():
                    path.rmdir() if path.is_dir() and not path.is_symlink() else path.unlink()
                if kind == 'directory':
                    path.mkdir()
                elif kind == 'symlink':
                    path.symlink_to('/dev/null')
                elif kind == 'fifo':
                    os.mkfifo(path)
                result = subprocess.run([sys.executable, '-I', str(PRODUCER), '--lower', str(self.lower),
                                         '--catalog-directory', str(self.catalog), '--declarations', self.generation],
                                        capture_output=True, text=True, timeout=3)
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn('Guest metadata payloads:', result.stderr)
                self.assertFalse((self.catalog / producer.PAYLOAD_NAME).exists())

    def test_intermediate_symlink_does_not_read_outside_tree(self):
        (self.lower / 'data').rename(self.base / 'outside')
        (self.lower / 'data').symlink_to(self.base / 'outside')
        self.assert_refused()
        self.assertEqual((self.base / 'outside/file').read_bytes(), b'installed file\x00contents\n')

    def test_stale_catalogs_and_changed_generation_are_refused(self):
        self.run_producer()
        (self.catalog / 'extra.json').write_bytes(b'{}')
        self.assert_refused()
        (self.catalog / 'extra.json').unlink()
        self.run_producer()
        self.generation = '0' * 64
        self.assert_refused()

    def test_changed_catalog_and_duplicate_fields_are_refused(self):
        self.run_producer()
        original = (self.catalog / 'core.json').read_bytes()
        (self.catalog / 'core.json').write_bytes(original + b' ')
        self.assert_refused()
        data = original.replace(b'"format":1', b'"format":1,"format":1')
        (self.catalog / 'core.json').write_bytes(data)
        manifest = ('darling-guest-metadata-generation 1\n' + hashlib.sha256(data).hexdigest() + ' core.json\n').encode()
        (self.catalog / producer.GENERATION_NAME).write_bytes(manifest)
        self.generation = hashlib.sha256(manifest).hexdigest()
        self.assert_refused(ValueError)

    def test_invalid_declarations_cannot_select_other_paths_or_values(self):
        invalid = [self.entry('../outside'), self.entry('/absolute'), self.entry('data//file'),
                   self.entry('data/file', uid=True), self.entry('data/file', mode='0999')]
        # Keyword overwrites are represented explicitly to keep the base helper
        # concerned with ordinary authored metadata.
        for value in invalid:
            with self.subTest(value=value):
                self.generation = self.write_catalogs({'core': [value]})
                self.assert_refused(ValueError)

    def test_duplicate_paths_and_nondirectory_ancestors_are_refused(self):
        for entries in ([self.entry('data/file'), self.entry('data/file')],
                        [self.entry('data'), self.entry('data/file')]):
            self.generation = self.write_catalogs({'core': entries})
            self.assert_refused(ValueError)

    def test_per_file_and_aggregate_limits_leave_no_payload_record(self):
        self.run_producer()
        with patch.object(producer, 'MAX_FILE_BYTES', 2):
            self.assert_refused(ValueError)
        self.run_producer()
        with patch.object(producer, 'MAX_TOTAL_BYTES', 2):
            self.assert_refused(ValueError)

    def test_changed_payload_during_read_is_refused(self):
        real_read = producer.os.read
        changed = False

        def read(descriptor, size):
            nonlocal changed
            data = real_read(descriptor, size)
            if data.startswith(b'installed file') and not changed:
                changed = True
                with (self.lower / 'data/file').open('ab') as stream:
                    stream.write(b'concurrent edit')
            return data

        with patch.object(producer.os, 'read', read):
            self.assert_refused(ValueError)
        self.assertTrue(changed)

    def test_catalog_change_after_payload_read_is_refused(self):
        real_record = producer.payload_record

        def record(*args):
            result = real_record(*args)
            (self.catalog / 'core.json').write_bytes(b'{}')
            return result

        with patch.object(producer, 'payload_record', record):
            self.assert_refused(ValueError)

    def test_output_symlink_is_preserved_without_modifying_referent(self):
        outside = self.base / 'unrelated'
        outside.write_bytes(b'preserve')
        (self.catalog / producer.PAYLOAD_NAME).symlink_to(outside)
        with self.assertRaises(ValueError):
            self.run_producer()
        self.assertTrue((self.catalog / producer.PAYLOAD_NAME).is_symlink())
        self.assertEqual(outside.read_bytes(), b'preserve')

    def test_failed_write_cleans_only_its_temporary_file(self):
        with patch.object(producer.os, 'write', side_effect=OSError('injected write failure')):
            self.assert_refused(OSError)
        self.assertEqual(set(os.listdir(self.catalog)), {'core.json', producer.GENERATION_NAME})

    def test_failed_publication_readback_withdraws_its_record(self):
        original = producer.read_regular

        def read(parent, name, limit):
            data = original(parent, name, limit)
            return data + b'changed' if name == producer.PAYLOAD_NAME else data

        with patch.object(producer, 'read_regular', read):
            self.assert_refused(ValueError)
        self.assertEqual(set(os.listdir(self.catalog)), {'core.json', producer.GENERATION_NAME})

    def configure(self, body='', *, finalize=True, declarations=True, minimum='3.14'):
        source = self.base / 'source'
        source.mkdir()
        build = self.base / 'build'
        prefix = self.base / 'installed with spaces'
        code = ('cmake_minimum_required(VERSION ' + minimum + ')\nproject(payload_fixture NONE)\n'
                'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME core)\n'
                'include(' + literal(MODULE) + ')\n'
                'file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/file" "native installed bytes\\n")\n'
                'install(FILES "${CMAKE_CURRENT_BINARY_DIR}/file" DESTINATION libexec/darling/data COMPONENT core)\n'
                'darling_declare_guest_metadata(PATH data/file TYPE file UID 123 GID 456 MODE 0600 COMPONENT core)\n'
                + body + ('darling_install_guest_metadata_declarations()\n' if declarations else '')
                + ('darling_install_guest_metadata_payloads()\n' if finalize else ''))
        (source / 'CMakeLists.txt').write_text(code)
        result = self.command(CMAKE, '-S', source, '-B', build, '-DCMAKE_INSTALL_PREFIX=' + str(prefix))
        return build, prefix, result

    def command(self, *args, env=None):
        environment = dict(os.environ)
        environment.pop('DESTDIR', None)
        if env:
            environment.update(env)
        return subprocess.run([str(arg) for arg in args], env=environment, capture_output=True,
                              text=True, timeout=25)

    def test_real_full_install_destdir_runtime_prefix_and_component_invalidation(self):
        build, prefix, result = self.configure()
        self.assertEqual(result.returncode, 0, result.stderr)
        stage = self.base / 'stage'
        runtime_prefix = self.base / 'runtime prefix'
        result = self.command(CMAKE, '-DCMAKE_INSTALL_PREFIX=' + str(runtime_prefix),
                              '-P', build / 'cmake_install.cmake', env={'DESTDIR': str(stage)})
        self.assertEqual(result.returncode, 0, result.stderr)
        destination = stage / runtime_prefix.relative_to('/')
        manifest = destination / 'share/darling/guest-metadata/payloads.manifest'
        value = json.loads(manifest.read_bytes())
        self.assertEqual(value['files'][0]['sha256'], hashlib.sha256(
            (destination / 'libexec/darling/data/file').read_bytes()).hexdigest())
        self.assertIn(str(runtime_prefix / 'share/darling/guest-metadata/payloads.manifest'),
                      (build / 'install_manifest.txt').read_text().splitlines())
        self.assertFalse(prefix.exists())
        self.assertFalse(runtime_prefix.exists())
        result = self.command(CMAKE, '-DCOMPONENT=core', '-DCMAKE_INSTALL_PREFIX=' + str(runtime_prefix),
                              '-P', build / 'cmake_install.cmake', env={'DESTDIR': str(stage)})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(manifest.exists())
        result = self.command(CMAKE, '-DCMAKE_INSTALL_PREFIX=' + str(runtime_prefix),
                              '-P', build / 'cmake_install.cmake', env={'DESTDIR': str(stage)})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(manifest.read_bytes()), value)

    def test_failed_catalog_update_invalidates_previous_payload_record(self):
        build, prefix, result = self.configure()
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self.command(CMAKE, '-P', build / 'cmake_install.cmake')
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = prefix / 'share/darling/guest-metadata/payloads.manifest'
        self.assertTrue(manifest.exists())
        (build / 'guest-metadata/core.json').unlink()
        result = self.command(CMAKE, '-P', build / 'cmake_install.cmake')
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(manifest.exists())

    def test_missing_real_installed_payload_fails_full_finalizer(self):
        body = 'darling_declare_guest_metadata(PATH missing TYPE file UID 0 GID 0 MODE 0755 COMPONENT core)\n'
        build, prefix, result = self.configure(body)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self.command(CMAKE, '-P', build / 'cmake_install.cmake')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('installed payload recording failed', result.stderr)
        self.assertFalse((prefix / 'share/darling/guest-metadata/payloads.manifest').exists())

    def test_component_named_payloads_remains_a_catalog(self):
        body = ('darling_declare_guest_metadata(PATH data TYPE directory UID 0 GID 0 MODE 0755 COMPONENT payloads)\n')
        build, prefix, result = self.configure(body)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self.command(CMAKE, '-P', build / 'cmake_install.cmake')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((prefix / 'share/darling/guest-metadata/payloads.json').is_file())
        self.assertTrue((prefix / 'share/darling/guest-metadata/payloads.manifest').is_file())

    def test_finalizer_requires_declarations_first(self):
        _, _, result = self.configure(declarations=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('finalize once', result.stderr)

    def test_finalizer_rejects_parallel_install(self):
        _, _, result = self.configure('set_property(GLOBAL PROPERTY INSTALL_PARALLEL TRUE)\n')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('parallel installation', result.stderr)

    def test_finalizer_refuses_old_subdirectory_install_order(self):
        _, _, result = self.configure(minimum='3.13')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('CMP0082 NEW', result.stderr)

    def test_finalizer_cannot_be_registered_twice(self):
        _, _, result = self.configure('darling_install_guest_metadata_declarations()\n'
                                      'darling_install_guest_metadata_payloads()\n', declarations=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('finalize once', result.stderr)

    def child_install(self, *, root_aliases=False):
        source = self.base / 'child-source'
        child = source / 'child'
        tools = source / 'tools'
        child.mkdir(parents=True)
        tools.mkdir()
        event_file = self.base / 'shutdown-events.jsonl'
        helper = tools / 'shutdown-user.sh'
        # The complete root hook is exercised with an inert shutdown endpoint.
        # Its real helper has its separate bounded fourteen-scenario fixture.
        helper.write_text('#!/bin/sh\nexec ' + shlex.quote(sys.executable) +
                          ' -I "$0.py" "$1"\n')
        helper.with_suffix('.sh.py').write_text(
            'import json, os, pathlib, sys\n'
            'prefix = pathlib.Path(sys.argv[1])\n'
            'payload = prefix / "libexec/darling/data/child"\n'
            'with open(' + repr(str(event_file)) + ', "a") as output:\n'
            '    output.write(json.dumps({"prefix": str(prefix), "before": '
            'payload.read_text() if payload.exists() else None}) + "\\n")\n'
            'sys.exit(17 if os.environ.get("PAYLOAD_TEST_SHUTDOWN_FAIL") else 0)\n')
        helper.chmod(0o755)
        (child / 'payload').write_text('first child bytes\n')
        child_rules = (
            'install(FILES "${CMAKE_CURRENT_SOURCE_DIR}/payload" DESTINATION libexec/darling/data RENAME child)\n'
            'install(CODE [==[if(DEFINED ENV{PAYLOAD_TEST_CHILD_FAIL})\n'
            'message(FATAL_ERROR "intentional child install failure")\nendif()]==])\n')
        if root_aliases:
            child_rules += (
                'install(FILES "${CMAKE_CURRENT_SOURCE_DIR}/payload" DESTINATION libexec/darling/etc RENAME alias-child)\n'
                'install(FILES "${CMAKE_CURRENT_SOURCE_DIR}/payload" DESTINATION libexec/darling/var RENAME alias-child)\n'
                'darling_declare_guest_metadata(PATH private/etc/alias-child TYPE file UID 123 GID 456 MODE 0600 COMPONENT core)\n'
                'darling_declare_guest_metadata(PATH private/var/alias-child TYPE file UID 123 GID 456 MODE 0600 COMPONENT core)\n')
        (child / 'CMakeLists.txt').write_text(child_rules)
        root_source = (ROOT / 'CMakeLists.txt').read_text()
        start = root_source.index('if(NOT DEBIAN_PACKAGING)', root_source.index('darling_host_is_android(DARLING_ANDROID_HOST)'))
        end = root_source.index('endif(NOT DEBIAN_PACKAGING)', start) + len('endif(NOT DEBIAN_PACKAGING)')
        hook = root_source[start:end]
        layout_start = root_source.index('install(DIRECTORY DESTINATION libexec/darling/private)\n', end)
        src_start = root_source.index('add_subdirectory(src)')
        self.assertLess(end, layout_start)
        self.assertLess(layout_start, src_start)
        self.assertLess(root_source.index('InstallSymlink(private/etc '), src_start)
        self.assertLess(root_source.index('InstallSymlink(private/var '), src_start)
        self.assertLess(src_start, root_source.index('\ndarling_install_guest_metadata_declarations()'))
        self.assertGreater(root_source.index('\ndarling_install_guest_metadata_payloads()'),
                           root_source.index('\ndarling_install_guest_metadata_declarations()'))
        layout = ''
        if root_aliases:
            layout = ('include(' + literal(ROOT / 'cmake/InstallSymlink.cmake') + ')\n'
                      'set(DARLING_ANDROID_HOST FALSE)\n' + root_source[layout_start:src_start])
        minimum = root_source.splitlines()[0]
        (source / 'CMakeLists.txt').write_text(minimum + '\nproject(child_payload_fixture NONE)\n'
            'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME core)\n'
            'set(DARLING_TOP_DIRECTORY ' + literal(source) + ')\n'
            'include(' + literal(MODULE) + ')\n' + hook + '\n' + layout + '\n'
            'add_subdirectory(child)\n'
            'darling_declare_guest_metadata(PATH data/child TYPE file UID 0 GID 0 MODE 0755 COMPONENT core)\n'
            'darling_install_guest_metadata_declarations()\n'
            'darling_install_guest_metadata_payloads()\n')
        build = self.base / 'child-build'
        prefix = self.base / 'configured-prefix'
        result = self.command(CMAKE, '-S', source, '-B', build, '-DCMAKE_INSTALL_PREFIX=' + str(prefix))
        self.assertEqual(result.returncode, 0, result.stderr)
        return child, build, prefix, event_file

    def test_root_order_stops_before_child_and_hashes_current_updated_bytes(self):
        child, build, configured, events = self.child_install()
        runtime = self.base / 'actual prefix'
        command = (CMAKE, '-DCMAKE_INSTALL_PREFIX=' + str(runtime), '-P', build / 'cmake_install.cmake')
        result = self.command(*command)
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = runtime / 'share/darling/guest-metadata/payloads.manifest'
        self.assertEqual(json.loads(manifest.read_bytes())['files'][0]['sha256'],
                         hashlib.sha256(b'first child bytes\n').hexdigest())
        self.assertEqual(json.loads(events.read_text()), {'prefix': str(runtime), 'before': None})
        (child / 'payload').write_text('replacement child payload\n')
        result = self.command(*command, env={'CMAKE_INSTALL_ALWAYS': '1'})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(events.read_text().splitlines()[1]),
                         {'prefix': str(runtime), 'before': 'first child bytes\n'})
        self.assertEqual(json.loads(manifest.read_bytes())['files'][0]['sha256'],
                         hashlib.sha256(b'replacement child payload\n').hexdigest())
        self.assertFalse(configured.exists())

    def test_root_layout_aliases_precede_real_child_installs(self):
        _, build, prefix, _ = self.child_install(root_aliases=True)
        result = self.command(CMAKE, '-P', build / 'cmake_install.cmake')
        self.assertEqual(result.returncode, 0, result.stderr)
        lower = prefix / 'libexec/darling'
        records = json.loads((prefix / 'share/darling/guest-metadata/payloads.manifest').read_bytes())
        files = {entry['path']: entry for entry in records['files']}
        self.assertEqual(set(files), {'data/child', 'private/etc/alias-child', 'private/var/alias-child'})
        for alias in ('etc', 'var'):
            with self.subTest(alias=alias):
                self.assertTrue((lower / alias).is_symlink())
                self.assertEqual(os.readlink(lower / alias), 'private/' + alias)
                physical = lower / 'private' / alias / 'alias-child'
                self.assertEqual(physical.read_bytes(), b'first child bytes\n')
                self.assertTrue(os.path.samefile(physical, lower / alias / 'alias-child'))
                self.assertEqual(files['private/' + alias + '/alias-child']['sha256'],
                                 hashlib.sha256(physical.read_bytes()).hexdigest())

    def test_root_shutdown_failure_prevents_child_replacement(self):
        child, build, prefix, events = self.child_install()
        result = self.command(CMAKE, '-P', build / 'cmake_install.cmake',
                              env={'PAYLOAD_TEST_SHUTDOWN_FAIL': '1'})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('could not be shut down', result.stderr)
        self.assertTrue(events.is_file())
        self.assertFalse(prefix.exists())

    def test_child_failure_keeps_prior_receipt_historical_without_false_new_completion(self):
        child, build, prefix, _ = self.child_install()
        result = self.command(CMAKE, '-P', build / 'cmake_install.cmake')
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = prefix / 'share/darling/guest-metadata/payloads.manifest'
        earlier = manifest.read_bytes()
        (child / 'payload').write_text('changed before child failure\n')
        result = self.command(CMAKE, '-P', build / 'cmake_install.cmake',
                              env={'CMAKE_INSTALL_ALWAYS': '1', 'PAYLOAD_TEST_CHILD_FAIL': '1'})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('intentional child install failure', result.stderr)
        self.assertEqual(manifest.read_bytes(), earlier)
        actual = (prefix / 'libexec/darling/data/child').read_bytes()
        self.assertNotEqual(json.loads(earlier)['files'][0]['sha256'], hashlib.sha256(actual).hexdigest())

    def test_staged_child_install_skips_shutdown_and_completes_payloads(self):
        _, build, prefix, events = self.child_install()
        stage = self.base / 'child-stage'
        result = self.command(CMAKE, '-P', build / 'cmake_install.cmake', env={'DESTDIR': str(stage)})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(events.exists())
        destination = stage / prefix.relative_to('/')
        self.assertTrue((destination / 'share/darling/guest-metadata/payloads.manifest').is_file())
        self.assertFalse(prefix.exists())


if __name__ == '__main__':
    unittest.main()
