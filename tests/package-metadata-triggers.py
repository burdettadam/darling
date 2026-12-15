#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check normal metadata trigger ordering using test-owned native dpkg fixtures.

Every dpkg and dpkg-query call names a private temporary root and database.
Archives retain the invoking ordinary user's uid/gid; no root ownership is
simulated. The supported chrootless mode uses the host shell and Python. The
production metadata programs and maintainer scripts are copied verbatim, with
a test-only shutdown stand-in that accepts only the fixture's exact prefix.
No Darling runtime is executed. These controls establish neither native package
ownership/isolation nor full package or guest qualification.

The awaited lane is an explicit diagnostic control: a dependency reinstall can
exit zero while the dependent package still has a pending trigger and its
dependency is awaiting that trigger. The production lane requires settled
package states as well as the expected generation and payload observations.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCES = (
    'cmake/guest-metadata-payloads.py',
    'tools/debian/finalize-guest-metadata.py',
    'debian/darling-core.postinst',
    'debian/darling-core.prerm',
    'debian/darling-core.postrm',
    'debian/darling-core.triggers',
)
SOURCE_BYTES = {name: (ROOT / name).read_bytes() for name in SOURCES}
CORE = 'darling-metadata-test-core'
NATIVE = 'darling-metadata-test-native'
PAYLOAD = 'darling-metadata-test-payload'
ADDON = 'darling-metadata-test-addon'
CATALOG = 'usr/share/darling/guest-metadata/'
LOWER = 'usr/libexec/darling/'
CORE_BYTES = b'test-owned core payload\n'
NATIVE_BYTES = b'test-owned native payload\n'
REPORT = {
    'scope': 'ordinary-user test-owned dpkg trigger ordering and metadata composition',
    'uid': os.getuid(),
    'gid': os.getgid(),
    'qualification': {
        'root_ownership': False,
        'native_package_isolation': False,
        'target_dependencies': False,
        'real_darling_package': False,
        'guest_runtime': False,
    },
    'sources': {name: hashlib.sha256(data).hexdigest() for name, data in SOURCE_BYTES.items()},
    'tests': [],
}


def declaration(component, paths, mode='0644'):
    return (json.dumps({
        'format': 1,
        'kind': 'darling-guest-metadata-declarations',
        'component': component,
        'coverage': 'partial',
        'runtime_admitted': False,
        'entries': [{'path': path, 'type': 'file', 'uid': 123, 'gid': 456, 'mode': mode}
                    for path in paths],
    }, separators=(',', ':')) + '\n').encode('ascii')


class PackageMetadataTriggers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not sys.platform.startswith('linux') or os.geteuid() == 0:
            raise unittest.SkipTest('requires Linux and an ordinary non-root test user')
        cls.executables = {name: shutil.which(name) for name in ('dpkg', 'dpkg-deb', 'dpkg-query')}
        if not all(cls.executables.values()) or not Path('/usr/bin/python3').is_file():
            raise unittest.SkipTest('requires native dpkg tools and /usr/bin/python3')

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='darling-metadata-dpkg-')
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()
        self.root = self.base / 'root'
        self.admin = self.root / 'var/lib/dpkg'
        self.admin.mkdir(parents=True)
        (self.admin / 'status').touch()
        self.catalog = self.root / CATALOG
        self.environment = {name: value for name, value in os.environ.items()
                            if not name.startswith('DPKG_')}
        self.environment.update(LC_ALL='C', DPKG_COLORS='never')
        self.receipt = {'name': self._testMethodName, 'commands': [], 'packages': [], 'observations': []}
        REPORT['tests'].append(self.receipt)
        self.serial = 0
        self.core_catalog = declaration('core', ['data/core'])
        self.native_catalog = declaration('native', ['data/native'])
        self.command('dpkg', '--version')

    def command(self, executable, *arguments):
        argv = [self.executables[executable]]
        if executable in ('dpkg', 'dpkg-query'):
            # Even read-only/version calls explicitly select the private database.
            argv += ['--root=' + str(self.root), '--admindir=' + str(self.admin)]
        if executable == 'dpkg':
            argv += ['--force-not-root', '--force-script-chrootless',
                     '--log=' + str(self.base / 'dpkg.log')]
        argv += [str(argument) for argument in arguments]
        result = subprocess.run(argv, env=self.environment, capture_output=True,
                                text=True, timeout=15)
        self.receipt['commands'].append({
            'argv': argv, 'exit': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr,
        })
        display = ' '.join(shlex.quote(argument) for argument in argv)
        self.assertEqual(result.returncode, 0, '\n'.join([display, result.stdout, result.stderr]))
        return result

    def package(self, name, version, files, *, depends=None, controls=None):
        self.serial += 1
        source = self.base / ('source-' + str(self.serial))
        control = source / 'DEBIAN'
        control.mkdir(parents=True)
        fields = ('Package: ' + name + '\nVersion: ' + version + '\nArchitecture: all\n'
                  'Section: misc\nPriority: optional\n'
                  'Maintainer: Darling metadata fixture <fixture@example.invalid>\n')
        if depends:
            fields += 'Depends: ' + depends + '\n'
        fields += 'Description: Test-owned metadata trigger ordering fixture\n'
        (control / 'control').write_text(fields, encoding='ascii')
        for path, data in files.items():
            destination = source / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
            destination.chmod(0o644)
        for name_control, data in (controls or {}).items():
            destination = control / name_control
            destination.write_bytes(data)
            destination.chmod(0o644 if name_control == 'triggers' else 0o755)
        archive = self.base / (name + '-' + str(self.serial) + '.deb')
        # No --root-owner-group or fake ownership: dpkg unpacks the real uid/gid.
        self.command('dpkg-deb', '-Zgzip', '-z1', '--build', source, archive)
        self.receipt['packages'].append({
            'name': name, 'version': version, 'depends': depends,
            'archive': str(archive), 'sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
            'files': sorted(files),
            'controls': {key: hashlib.sha256(value).hexdigest()
                         for key, value in (controls or {}).items()},
            'uid': source.stat().st_uid, 'gid': source.stat().st_gid,
        })
        return archive

    def core_package(self, *, awaited=False):
        shutdown = ('#!/bin/sh\nset -eu\n: "${DPKG_ROOT:?fixture requires DPKG_ROOT}"\n'
                    '[ "$DPKG_ROOT" = ' + shlex.quote(str(self.root)) + ' ] || exit 78\n'
                    '[ "$#" = 1 ] && [ "$1" = "${DPKG_ROOT%/}/usr" ] || exit 79\n'
                    'printf "called\\n" >> "$DPKG_ROOT/shutdown-calls"\n').encode('ascii')
        files = {
            CATALOG + 'core.json': self.core_catalog,
            LOWER + 'data/core': CORE_BYTES,
            'usr/lib/darling/shutdown-user.sh': shutdown,
            'usr/lib/darling/finalize-guest-metadata.py': SOURCE_BYTES[SOURCES[1]],
            'usr/lib/darling/guest-metadata-payloads.py': SOURCE_BYTES[SOURCES[0]],
        }
        controls = {name: SOURCE_BYTES['debian/darling-core.' + name]
                    for name in ('postinst', 'prerm', 'postrm', 'triggers')}
        if awaited:
            # Diagnostic-only variant of the unpublished initially reviewed directives.
            controls['triggers'] = controls['triggers'].replace(b'interest-noawait ', b'interest-await ')
        return self.package(CORE, '1', files, depends=NATIVE + ' (= 1)', controls=controls)

    def native_package(self, data=NATIVE_BYTES, *, payload=False, mode='0644'):
        paths = ['data/native'] + (['data/payload'] if payload else [])
        self.native_catalog = declaration('native', paths, mode)
        return self.package(NATIVE, '1', {
            CATALOG + 'native.json': self.native_catalog, LOWER + 'data/native': data,
        }, depends=PAYLOAD + ' (>= 1)' if payload else None)

    def initial_install(self, *, awaited=False, payload=None):
        archives = []
        if payload is not None:
            archives.append(self.package(PAYLOAD, '1', {LOWER + 'data/payload': payload}))
        archives += [self.native_package(payload=payload is not None), self.core_package(awaited=awaited)]
        self.command('dpkg', '--install', *archives)
        names = {CORE, NATIVE} | ({PAYLOAD} if payload is not None else set())
        self.assert_settled(names)
        files = {'data/core': CORE_BYTES, 'data/native': NATIVE_BYTES}
        if payload is not None:
            files['data/payload'] = payload
        return self.assert_completion({'core.json': self.core_catalog, 'native.json': self.native_catalog}, files)

    def states(self):
        result = self.command('dpkg-query', '--no-pager', '--show',
                              '--showformat=${Package}\t${Status}\t${Version}\t'
                              '${Triggers-Awaited}\t${Triggers-Pending}\n')
        states = {}
        for line in result.stdout.splitlines():
            name, status, version, awaited, pending = line.split('\t')
            states[name] = {'status': status, 'version': version, 'awaited': awaited, 'pending': pending}
        self.receipt['observations'].append({'package_states': states})
        return states

    def assert_settled(self, expected):
        states = self.states()
        self.assertEqual(set(states), set(expected))
        for name, value in states.items():
            with self.subTest(package=name):
                self.assertEqual(value['status'], 'install ok installed')
                self.assertEqual(value['awaited'], '')
                self.assertEqual(value['pending'], '')

    def assert_completion(self, catalogs, files):
        generation = (self.catalog / 'generation.manifest').read_bytes()
        payloads = (self.catalog / 'payloads.manifest').read_bytes()
        expected_generation = ('darling-guest-metadata-generation 1\n' + ''.join(
            hashlib.sha256(data).hexdigest() + ' ' + name + '\n'
            for name, data in sorted(catalogs.items()))).encode('ascii')
        self.assertEqual(generation, expected_generation)
        self.assertEqual({path.name for path in self.catalog.iterdir()},
                         set(catalogs) | {'generation.manifest', 'payloads.manifest'})
        observed = json.loads(payloads)
        self.assertEqual(set(observed), {'format', 'kind', 'declarations', 'files'})
        self.assertEqual((observed['format'], observed['kind'], observed['declarations']),
                         (1, 'darling-guest-payloads', hashlib.sha256(generation).hexdigest()))
        self.assertEqual(len(observed['files']), len(files))
        self.assertEqual({value['path']: value for value in observed['files']}, {
            path: {'path': path, 'size': str(len(data)), 'sha256': hashlib.sha256(data).hexdigest()}
            for path, data in files.items()
        })
        self.receipt['observations'].append({
            'generation_sha256': hashlib.sha256(generation).hexdigest(),
            'payloads_sha256': hashlib.sha256(payloads).hexdigest(),
            'catalogs': sorted(catalogs), 'files': observed['files'],
        })
        return generation, payloads

    def shutdown_count(self):
        return (self.root / 'shutdown-calls').read_text().splitlines().count('called')

    def test_awaited_dependency_control_retains_pending_state_despite_exit_zero(self):
        before = self.initial_install(awaited=True)
        replacement = self.native_package(b'changed dependency payload\n', mode='0600')
        reinstall = self.command('dpkg', '--install', replacement)
        states = self.states()
        self.assertEqual(states[CORE]['status'], 'install ok triggers-pending')
        self.assertTrue(states[CORE]['pending'])
        self.assertEqual(states[NATIVE]['status'], 'install ok triggers-awaited')
        self.assertIn(CORE, states[NATIVE]['awaited'].split())
        self.assertEqual(self.shutdown_count(), 1)
        self.assertNotIn('Darling package metadata: finalized', reinstall.stdout)
        self.assertEqual(((self.catalog / 'generation.manifest').read_bytes(),
                          (self.catalog / 'payloads.manifest').read_bytes()), before)
        self.receipt['observations'].append({
            'diagnostic_control': 'awaited dependency reinstall returned zero without completion',
            'exit': reinstall.returncode, 'old_records_retained': True,
            'production_directives': False,
        })

    def test_production_dependency_reinstall_settles_and_refreshes(self):
        before = self.initial_install()
        changed = b'changed dependency payload\n'
        self.command('dpkg', '--install', self.native_package(changed, mode='0600'))
        self.assert_settled({CORE, NATIVE})
        after = self.assert_completion(
            {'core.json': self.core_catalog, 'native.json': self.native_catalog},
            {'data/core': CORE_BYTES, 'data/native': changed})
        self.assertNotEqual(before[0], after[0])
        self.assertNotEqual(before[1], after[1])
        self.assertEqual(self.shutdown_count(), 2)

    def test_production_payload_only_update_refreshes_without_catalog_change(self):
        before = self.initial_install(payload=b'payload-only initial bytes\n')
        changed = b'payload-only replacement bytes\n'
        # This archive has no catalog or helper paths, so the lower-file
        # interest is necessary even if dpkg skips byte-identical catalogs.
        replacement = self.package(PAYLOAD, '2', {LOWER + 'data/payload': changed})
        self.command('dpkg', '--install', replacement)
        self.assert_settled({CORE, NATIVE, PAYLOAD})
        after = self.assert_completion(
            {'core.json': self.core_catalog, 'native.json': self.native_catalog},
            {'data/core': CORE_BYTES, 'data/native': NATIVE_BYTES, 'data/payload': changed})
        self.assertEqual(before[0], after[0])
        self.assertNotEqual(before[1], after[1])
        self.assertEqual(self.shutdown_count(), 2)

    def test_production_component_addition_and_removal_refresh_exact_set(self):
        before = self.initial_install()
        addon_catalog = declaration('addon', ['data/addon'])
        addon_bytes = b'optional test-owned component\n'
        addon = self.package(ADDON, '1', {
            CATALOG + 'addon.json': addon_catalog, LOWER + 'data/addon': addon_bytes,
        }, depends=CORE + ' (= 1)')
        self.command('dpkg', '--install', addon)
        self.assert_settled({CORE, NATIVE, ADDON})
        self.assert_completion(
            {'core.json': self.core_catalog, 'native.json': self.native_catalog, 'addon.json': addon_catalog},
            {'data/core': CORE_BYTES, 'data/native': NATIVE_BYTES, 'data/addon': addon_bytes})
        self.command('dpkg', '--remove', ADDON)
        self.assert_settled({CORE, NATIVE})
        after = self.assert_completion(
            {'core.json': self.core_catalog, 'native.json': self.native_catalog},
            {'data/core': CORE_BYTES, 'data/native': NATIVE_BYTES})
        self.assertFalse((self.root / (LOWER + 'data/addon')).exists())
        self.assertEqual(after, before)
        self.assertEqual(self.shutdown_count(), 3)

    def test_production_core_remove_and_purge_withdraw_records(self):
        self.initial_install()
        self.command('dpkg', '--remove', CORE)
        self.assertEqual(self.shutdown_count(), 2)
        self.assertFalse((self.root / 'usr/lib/darling/finalize-guest-metadata.py').exists())
        self.assertEqual({path.name for path in self.catalog.iterdir()}, {'native.json'})
        self.assertEqual((self.catalog / 'native.json').read_bytes(), self.native_catalog)
        states = self.states()
        self.assertEqual(states[CORE]['status'], 'deinstall ok config-files')
        self.assertEqual(states[NATIVE]['status'], 'install ok installed')
        self.assertTrue(all(not value['pending'] and not value['awaited'] for value in states.values()))
        # The copied postrm still works after the helper has been removed.
        self.command('dpkg', '--purge', CORE)
        self.assert_settled({NATIVE})
        self.assertEqual({path.name for path in self.catalog.iterdir()}, {'native.json'})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--evidence', type=Path)
    options, remaining = parser.parse_known_args()
    program = unittest.main(argv=[sys.argv[0], *remaining], exit=False, verbosity=2)
    result = program.result
    REPORT['result'] = {
        'run': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
        'skipped': len(result.skipped),
    }
    REPORT['sources']['tests/package-metadata-triggers.py'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if options.evidence:
        options.evidence.parent.mkdir(parents=True, exist_ok=True)
        options.evidence.write_text(json.dumps(REPORT, indent=2) + '\n', encoding='utf-8')
    if result.skipped or result.testsRun == 0:
        print('BLOCKED: native metadata trigger controls did not all execute')
        sys.exit(2)
    sys.exit(not result.wasSuccessful())
