#!/usr/bin/env python3
"""Ordinary parser and authored-input checks; no simulated native success."""
import importlib.util
from pathlib import Path
import stat
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('composefs_fixture_checks', HERE / 'run.py')
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


class AuthoredPolicy(unittest.TestCase):
    def test_direct_pam_stat_fixture_uses_only_inert_payloads_and_the_complete_inventory(self):
        fixture = run.fixture_module
        account = fixture.load('pam_stat_test_account', HERE.parent / 'pam-contracts/prepare-account.py')
        metadata = fixture.load('pam_stat_test_metadata', HERE.parent / 'pam_fixture_metadata.py')
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            etc = root / 'prefix/private/etc'
            etc.mkdir(parents=True)
            for leaf, row in {
                'passwd': 'root:*:0:0:System:/var/root:/bin/sh\n',
                'master.passwd': 'root:*:0:0::0:0:System:/var/root:/bin/sh\n',
                'group': 'wheel:*:0:root\n',
            }.items():
                target = etc / leaf
                target.write_text(row)
                target.chmod(0o600 if leaf == 'master.passwd' else 0o644)
            manifest = account.prepare(root / 'prefix', root / 'stage',
                                       'darling-sudo-test-auth', 60010, 60020, include_sudo_service=True)
        rows = metadata.direct_stat_rows(manifest)
        self.assertEqual(len(rows), 11)
        self.assertEqual(set(rows), set(metadata.direct_stat_rows(metadata.stat_probe_manifest())))
        profile = dict(authority=True, regular_file_read=True, directory_enumeration=True)
        for generation in ('a', 'b'):
            original, original_contents, original_expected = fixture.authored(b'task', generation, **profile)
            policy, contents, expected = fixture.authored(
                b'task', generation, **profile, pam_stat_manifest=manifest)
            self.assertEqual({name: expected[name] for name in original_expected}, original_expected)
            self.assertEqual({name: contents[name] for name in original_contents}, original_contents)
            self.assertEqual(policy['regular_aliases'], original['regular_aliases'])
            self.assertIs(policy['runtime_admitted'], False)
            added = set(expected) - set(original_expected)
            self.assertTrue(all(name == metadata.PAM_STAT_ROOT or name.startswith(metadata.PAM_STAT_ROOT + '/')
                                for name in added))
            for name, uid, gid, mode in rows:
                path = metadata.PAM_STAT_ROOT + name
                declaration = expected[path]
                self.assertEqual((declaration['guest_uid'], declaration['guest_gid'], declaration['guest_mode']),
                                 (uid, gid, f'{stat.S_IMODE(mode):04o}'))
                if stat.S_ISREG(mode):
                    self.assertEqual(contents[path], b'Darling stat fixture\n')
        with self.assertRaises(ValueError):
            fixture.authored(b'task', 'a', pam_stat_manifest=manifest)
        with self.assertRaises(ValueError):
            fixture.authored(b'task', 'a', **profile, path_queries=True,
                             replacement_image=b'x' * 40, pam_stat_manifest=manifest)
        with self.assertRaises(ValueError):
            fixture.authored(b'task', 'a', **profile, pam_stat_manifest=dict(manifest, files=manifest['files'][:-1]))

    def test_packaged_example_requires_installed_etc_and_exact_public_bytes(self):
        api = run.vm.initial_macho_api()
        raw = (api.HERE / 'examples/sudo.conf').read_bytes()
        self.assertTrue(all(not line or line.startswith(b'#') for line in raw.splitlines()))
        self.assertIn(api.MODULE + '/examples/sudo.conf', api.source_names())
        parents = [run.fixture_module.shared.spec.entry('etc', 'symlink', 0, 0, '0777', target='private/etc'),
                   run.fixture_module.shared.spec.entry('private/etc', 'directory', 0, 0, '0755')]
        sample = api.installed_config(parents, raw)
        for bad in (parents[:1], [dict(parents[0], target='other'), parents[1]],
                    [parents[0], dict(parents[1], uid=501)]):
            with self.subTest(parents=bad), self.assertRaises(ValueError):
                api.installed_config(bad, raw)
        with self.assertRaises(ValueError):
            api.installed_config(parents, raw[:-1] + b'!')
        with self.assertRaises(ValueError):
            run.fixture_module.authored(b'task', 'a', installed_config=sample)
        profile = dict(authority=True, regular_file_read=True, directory_enumeration=True,
                       path_queries=True, replacement_image=b'x' * 40)
        _, contents, view = run.fixture_module.authored(b'task', 'a', **profile, installed_config=sample)
        self.assertEqual(view['etc']['target'], 'private/etc')
        self.assertEqual(contents['private/etc/sudo.conf'], raw)
        self.assertNotIn('private/etc/passwd', view)
        self.assertNotIn('private/etc/group', view)
        entry = view['private/etc/sudo.conf']
        self.assertEqual((entry['guest_uid'], entry['guest_gid'], entry['guest_mode'], entry['native_mode']),
                         (0, 0, '0644', '0444'))

    def test_parser_uses_installed_parent_and_ordinary_fixture_ownership(self):
        api = run.vm.initial_macho_api()
        fixture = run.fixture_module
        image = b'bounded non-executable test data for the parser'
        profile = dict(authority=True, regular_file_read=True, directory_enumeration=True, path_queries=True,
                       replacement_image=image, visudo_parser=True)
        with self.assertRaises(ValueError):
            fixture.authored(b'task', 'a', **profile)
        parents = [fixture.shared.spec.entry('etc', 'symlink', 0, 0, '0777', target='private/etc'),
                   fixture.shared.spec.entry('private/etc', 'directory', 0, 0, '0755')]
        config = api.installed_config(parents, (api.HERE / api.CONFIG_EXAMPLE).read_bytes())
        rows = [fixture.shared.spec.entry(p, 'file' if p in api.STARTUP_IMAGES else 'directory', 0, 0, '0755')
                for p in api.STARTUP_PATHS]
        images = {name: name.encode() for name in api.STARTUP_IMAGES}
        library = (rows + [api.PARSER_DIRECTORY], images)
        with self.assertRaises(ValueError):
            fixture.authored(b'task', 'a', **profile, installed_library=library, installed_config=config)
        sample = b'# ordinary file fixture\n'
        distribution = ([fixture.shared.spec.entry('private/etc/sudoers', 'file', 0, 0, '0440'),
                         fixture.shared.spec.entry('private/etc/sudoers.d', 'directory', 0, 0, '0750')], sample)
        for generation in ('a', 'b'):
            policy, contents, expected = fixture.authored(b'task', generation, **profile,
                installed_library=library, installed_config=config, installed_policy=distribution)
            for name, raw in images.items():
                self.assertEqual(contents[name], raw)
                self.assertEqual(expected[name]['native_mode'], '0444')
                self.assertEqual(expected[name]['guest_mode'], '0755')
            self.assertEqual(contents['private/etc/sudoers'], sample)
            for path, guest, native in (('private/etc/sudoers', '0440', '0444'),
                                        ('private/etc/sudoers.d', '0750', '0555')):
                entry = expected[path]
                self.assertEqual((entry['guest_uid'], entry['guest_gid'], entry['guest_mode'], entry['native_mode']),
                                 (0, 0, guest, native))
            self.assertEqual(expected['etc']['target'], 'private/etc')
            self.assertNotIn('private/etc/master.passwd', expected)
            for path, raw in (
                    ('private/etc/parser-check', b'User_Alias BUILDERS = guest\n'),
                    ('private/etc/parser-local', b'Runas_Alias RUN_TARGET = guest\n'),
                    ('private/etc/parser.d/commands', b'Cmnd_Alias CHECK_ID = /usr/bin/id\n'),
                    ('private/etc/parser.d/.draft', b'root ALL=(ALL\n'),
                    ('private/etc/passwd', b'guest:*:503:504:Guest User:/Users/guest:/bin/zsh\n'),
                    ('private/etc/group', b'guest:*:504:guest\n')):
                self.assertEqual(contents[path], raw)
                self.assertEqual([e for e in policy['entries'] if e['path'] == path],
                                 [fixture.shared.spec.entry(path, 'file', 0, 0, '0644')])
                self.assertEqual(expected[path]['native_mode'], '0444')
                self.assertEqual(expected[path]['sha256'], fixture.sha256(raw))
        self.assertEqual(contents['usr/sbin/visudo'], image)
        self.assertNotIn('bin/replacement', expected)
        self.assertNotIn('usr/bin/sudo', expected)
        version = dict(profile, visudo_parser=False, sudo_version=True, installed_config=config,
                       installed_policy=distribution, installed_library=(rows + [api.SUDO_DIRECTORY], images))
        _, program, view = fixture.authored(b'task', 'a', **version)
        self.assertNotIn('usr/sbin/visudo', view)
        self.assertNotIn('private/etc/parser-check', view)
        self.assertNotIn('private/etc/parser-local', view)
        self.assertNotIn('private/etc/parser.d', view)
        self.assertNotIn('bin/replacement', view)
        self.assertEqual(program['usr/bin/sudo'], image)
        for bad in ({api.SYSTEM_LIBRARY: b'library'}, dict(images, extra=b'unexpected')):
            with self.assertRaisesRegex(ValueError, 'installed startup images'):
                fixture.authored(b'task', 'a', **dict(version, installed_library=(rows + [api.SUDO_DIRECTORY], bad)))
        entry = view['usr/bin/sudo']
        self.assertEqual((entry['guest_uid'], entry['guest_gid'], entry['guest_mode'], entry['native_mode']),
                         (501, 502, '0755', '0555'))
        with self.assertRaises(ValueError):
            fixture.authored(b'task', 'b', **dict(version, visudo_parser=True))
        row = expected['usr/sbin/visudo']
        self.assertEqual((row['guest_uid'], row['guest_gid'], row['guest_mode'], row['native_mode']),
                         (501, 502, '0755', '0555'))

    def test_returning_library_uses_only_the_installed_core_subset(self):
        api = run.vm.initial_macho_api()
        raw = b'bounded library test content'
        rows = [run.fixture_module.shared.spec.entry(path, kind, 0, 0, '0755')
                for path, kind in [('usr', 'directory'), ('usr/lib', 'directory'),
                                   ('usr/lib/libSystem.B.dylib', 'file')]]
        profile = dict(authority=True, regular_file_read=True, directory_enumeration=True,
                       path_queries=True, replacement_image=b'x' * 40)
        library = api.installed_library(rows, raw, api.reference(raw))
        for generation in ('a', 'b'):
            baseline = run.fixture_module.authored(b'task', generation, **profile)
            policy, contents, expected = run.fixture_module.authored(
                b'task', generation, **profile, installed_library=library)
            self.assertEqual([e for e in policy['entries'] if e not in baseline[0]['entries']], rows)
            self.assertEqual(contents, {**baseline[1], api.SYSTEM_LIBRARY: raw})
            self.assertEqual({p: expected[p] for p in baseline[2]}, baseline[2])
            self.assertEqual(expected[api.SYSTEM_LIBRARY]['native_mode'], '0444')
        for bad in (rows[:-1], rows + rows[:1], [*rows[:2], dict(rows[2], uid=False)],
                    [*rows[:2], dict(rows[2], mode='4755')], [*rows[:2], dict(rows[2], path='../lib')]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                api.installed_library(bad, raw, api.reference(raw))
        with self.assertRaises(ValueError):
            api.installed_library(rows, raw + b'!', api.reference(raw))
        with self.assertRaises(ValueError):
            run.fixture_module.authored(b'task', 'a', installed_library=library)

    def test_ordinary_replacement_adds_only_bound_bytes_and_authored_ordinary_metadata(self):
        fixture = run.fixture_module
        profile = dict(authority=True, regular_file_read=True, directory_enumeration=True, path_queries=True)
        image = b'independent bounded signed-image fixture bytes'
        for generation in ('a', 'b'):
            baseline, original, expected = fixture.authored(b'inert-test-payload', generation, **profile)
            policy, contents, actual = fixture.authored(b'inert-test-payload', generation,
                **profile, replacement_image=image)
            self.assertEqual({key: actual[key] for key in expected}, expected)
            self.assertEqual({key: contents[key] for key in original}, original)
            self.assertEqual(set(actual) - set(expected), {'bin/replacement'})
            self.assertEqual(contents['bin/replacement'], image)
            self.assertEqual([row for row in policy['entries'] if row['path'] == 'bin/replacement'],
                             [fixture.shared.spec.entry('bin/replacement', uid=501, gid=502, mode='0755')])
            self.assertEqual(policy['regular_aliases'], baseline['regular_aliases'])
            self.assertEqual(actual['bin/replacement']['native_mode'], '0555')
        for options in ({'replacement_image': image}, {**profile, 'path_queries': False, 'replacement_image': image},
                        {**profile, 'replacement_image': b'short'}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                fixture.authored(b'inert-test-payload', 'a', **options)

    def test_path_queries_reuse_payloads_and_declare_distinct_credentials(self):
        fixture = run.fixture_module
        for generation in ('a', 'b'):
            with self.subTest(generation=generation):
                baseline, contents, expected = fixture.authored(b'inert-test-payload', generation,
                    authority=True, regular_file_read=True, directory_enumeration=True)
                selected, actual_contents, actual = fixture.authored(b'inert-test-payload', generation,
                    authority=True, regular_file_read=True, directory_enumeration=True, path_queries=True)
                self.assertEqual(actual_contents, contents)
                self.assertEqual(selected['regular_aliases'], baseline['regular_aliases'])
                self.assertEqual(set(actual) - set(expected), {'path-query-dangling', 'private/tmp', 'tmp'})
                self.assertEqual(len(selected['entries']), len(baseline['entries']) + 3)
                self.assertEqual(actual['private/tmp']['guest_mode'], '1777')
                self.assertEqual(actual['tmp']['target'], 'private/tmp')
                for index, values in enumerate(((501, 999, '0400'), (502, 999, '0400'),
                        (999, 504, '0040'), (999, 505, '0040'), (999, 503, '0040'))):
                    path = fixture.ENUMERATION_ROOT + '/' + fixture.enumeration_name(index)
                    self.assertEqual(tuple(actual[path][key] for key in ('guest_uid', 'guest_gid', 'guest_mode')), values)
                    self.assertEqual(actual[path]['native_mode'], expected[path]['native_mode'])
                for name, owner in (('nested', 501), ('empty', 502)):
                    row = actual[fixture.ENUMERATION_ROOT + '/' + name]
                    self.assertEqual((row['guest_uid'], row['guest_mode'], row['native_mode']), (owner, '0100', '0555'))
                self.assertEqual(actual['path-query-dangling']['target'], 'data/path-query-absent')
                self.assertNotIn('data/path-query-absent', actual)

    def test_path_queries_require_the_composed_profile(self):
        for options in ({'path_queries': True}, {'authority': True, 'regular_file_read': True, 'path_queries': True},
                        {'authority': True, 'regular_file_read': True, 'directory_enumeration': True, 'path_queries': 1}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                run.fixture_module.authored(b'inert-test-payload', 'a', **options)

    def test_shared_native_bytes_have_independent_guest_declarations(self):
        a, ca, ea = run.fixture_module.authored(b'inert-test-payload', 'a')
        b, cb, eb = run.fixture_module.authored(b'inert-test-payload', 'b')
        self.assertEqual(ca['data/partial'], cb['data/partial'])
        self.assertEqual(ca['private/config'], cb['private/config'])
        self.assertEqual(ea['private/config']['guest_mode'], '0000')
        self.assertEqual(eb['private/config']['guest_mode'], '0000')
        self.assertNotEqual(ea['private/config']['guest_uid'], eb['private/config']['guest_uid'])
        self.assertEqual(ea['private/config']['native_mode'], eb['private/config']['native_mode'])
        for policy, expected in ((a, ea), (b, eb)):
            row = next(row for row in policy['entries'] if row['path'] == 'private/config')
            self.assertEqual(row['uid'], expected['private/config']['guest_uid'])
            self.assertEqual(policy['regular_aliases'], [['bin/task', 'bin/task-alias']])
            self.assertFalse(policy['runtime_admitted'])
        self.assertEqual(len(ca['data/a-only']), 3 * 1024**2 + 4096)
        self.assertEqual(len(cb['data/b-only']), 128 * 1024)
        self.assertNotIn('data/a-only', cb)
        self.assertNotIn('data/b-only', ca)

    def test_enumeration_fixture_adds_long_nested_and_empty_members_only_when_selected(self):
        fixture = run.fixture_module
        prefix = fixture.ENUMERATION_ROOT + '/'
        for generation in ('a', 'b'):
            with self.subTest(generation=generation):
                baseline, base_contents, base_expected = fixture.authored(b'inert-test-payload', generation,
                    authority=True, regular_file_read=True)
                policy, contents, expected = fixture.authored(b'inert-test-payload', generation,
                    authority=True, regular_file_read=True, directory_enumeration=True)
                self.assertFalse(any(name.startswith(prefix) for name in base_expected))
                self.assertEqual({name: expected[name] for name in base_expected}, base_expected)
                self.assertEqual({name: contents[name] for name in base_contents}, base_contents)
                self.assertEqual([row for row in policy['entries']
                    if row['path'] != fixture.ENUMERATION_ROOT and not row['path'].startswith(prefix)],
                    baseline['entries'])
                self.assertEqual(policy['regular_aliases'], baseline['regular_aliases'])
                children = {name[len(prefix):]: value for name, value in expected.items()
                    if name.startswith(prefix) and '/' not in name[len(prefix):]}
                names = {fixture.enumeration_name(index) for index in range(96)}
                self.assertEqual(set(children), names | {'empty', 'nested', 'nested-link', 'leaf-link'})
                self.assertTrue(all(len(name.encode('ascii')) == 255 for name in names))
                self.assertTrue(all(children[name]['type'] == 'file' for name in names))
                self.assertTrue(all(contents[prefix + name] == base_contents['bin/task'] for name in names))
                self.assertEqual(contents[prefix + 'nested/leaf'], base_contents['bin/task'])
                self.assertEqual(children['empty']['type'], 'directory')
                self.assertFalse(any(name.startswith(prefix + 'empty/') for name in expected))
                self.assertEqual(children['nested']['type'], 'directory')
                self.assertEqual(expected[prefix + 'nested/leaf']['type'], 'file')
                self.assertEqual(children['nested-link']['target'], 'nested')
                self.assertEqual(children['leaf-link']['target'], 'nested/leaf')
                record_names = list(children) + ['.', '..']
                self.assertEqual(len(record_names), 102)
                for header, alignment in ((8, 4), (21, 8)):
                    encoded_bytes = sum((header + len(name) + 1 + alignment - 1) // alignment * alignment
                                        for name in record_names)
                    self.assertGreater(encoded_bytes, 3 * 8192)

    def test_enumeration_fixture_requires_its_composed_profile(self):
        fixture = run.fixture_module
        for options in ({'directory_enumeration': True},
                        {'authority': True, 'directory_enumeration': True},
                        {'authority': True, 'regular_file_read': True, 'directory_enumeration': 1}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                fixture.authored(b'inert-test-payload', 'a', **options)


class SourceFdTrace(unittest.TestCase):
    def observe(self, lines):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'observation.strace'
            path.write_text('\n'.join(lines) + '\n')
            return run.trace_observation(path)

    def test_overlay_source_and_reused_fd_are_not_erofs_fallback(self):
        observed = self.observe([
            '74  fsopen("erofs", FSOPEN_CLOEXEC) = 5',
            '74  fsconfig(5, FSCONFIG_SET_FD, "source", NULL, 4) = 0',
            '74  close(5) = 0',
            '74  fsopen("overlay", FSOPEN_CLOEXEC) = 5',
            '74  fsconfig(5, FSCONFIG_SET_STRING, "source", "composefs:digest", 0) = 0',
        ])
        self.assertTrue(observed['source_fd_observed'])
        self.assertFalse(observed['proc_path_fallback_observed'])
        self.assertEqual([row['filesystem'] for row in observed['source_options']], ['erofs', 'overlay'])

    def test_proc_path_fallback_is_retained_and_refused(self):
        observed = self.observe([
            '74  fsopen("erofs", FSOPEN_CLOEXEC) = 5',
            '74  fsconfig(5, FSCONFIG_SET_FD, "source", NULL, 4) = -1 EINVAL (Invalid argument)',
            '74  fsconfig(5, FSCONFIG_SET_STRING, "source", "/proc/self/fd/4", 0) = 0',
        ])
        self.assertFalse(observed['source_fd_observed'])
        self.assertTrue(observed['proc_path_fallback_observed'])

    def test_unobserved_context_is_not_source_evidence(self):
        observed = self.observe(['74  fsconfig(5, FSCONFIG_SET_FD, "source", NULL, 4) = 0'])
        self.assertFalse(observed['source_fd_observed'])
        self.assertTrue(observed['unknown_source_contexts'])

    def test_context_from_other_pid_cannot_authorize_source(self):
        observed = self.observe([
            '74  fsopen("erofs", FSOPEN_CLOEXEC) = 5',
            '75  fsconfig(5, FSCONFIG_SET_FD, "source", NULL, 4) = 0',
        ])
        self.assertFalse(observed['source_fd_observed'])

    def test_close_retires_the_observed_context(self):
        observed = self.observe([
            '74  fsopen("erofs", FSOPEN_CLOEXEC) = 5',
            '74  close(5) = 0',
            '74  fsconfig(5, FSCONFIG_SET_FD, "source", NULL, 4) = 0',
        ])
        self.assertFalse(observed['source_fd_observed'])


class NegativeClassification(unittest.TestCase):
    def test_wrong_image_requires_actual_digest_comparison(self):
        a, b = 'a' * 64, 'b' * 64
        self.assertFalse(run.image_selection_refused({'ok': True}, 'different-valid-verity-image', a, b))
        self.assertFalse(run.image_selection_refused({'ok': False, 'error': 'No such file or directory'},
                         'different-valid-verity-image', a, b))
        self.assertFalse(run.image_selection_refused({'ok': False, 'error': 'Permission denied'},
                         'different-valid-verity-image', a, b))
        value = {'ok': False, 'error': 'opening selected image by digest: Verifying fs-verity digest of image ' +
                 a + ': Expected digest ' + a + ' but found ' + b, 'errno': None}
        self.assertTrue(run.image_selection_refused(value, 'different-valid-verity-image', a, b))

    def test_missing_verity_is_not_generic_ioctl_failure(self):
        self.assertTrue(run.object_verity_absent({'ok': False, 'errno': None, 'error':
            'measuring fs-verity: FS_IOC_MEASURE_VERITY: fs-verity is not enabled on file'}))
        for reason in ('Permission denied', 'fs-verity is not supported by filesystem', 'invalid descriptor'):
            self.assertFalse(run.object_verity_absent({'ok': False, 'error': reason, 'errno': None}))

    def test_compaction_keeps_only_exact_duplicate_json(self):
        first = {'ok': True, 'schema': 1, 'command': 'profile'}
        second = {'ok': False, 'schema': 1, 'command': 'mount', 'errno': None, 'error': 'example'}
        result = {'profile': first, 'commands': [
            {'stdout': run.encoded(first).decode('ascii'), 'stderr': ''},
            {'stdout': run.encoded(second).decode('ascii'), 'stderr': ''}]}
        run.compact_command_duplicates(result)
        duplicate, retained = result['commands']
        self.assertEqual(duplicate['stdout_json_at'], ['profile'])
        self.assertEqual(duplicate['stdout_sha256'], run.sha256(run.encoded(first)))
        self.assertNotIn('stdout', duplicate)
        self.assertEqual(retained['stdout'], run.encoded(second).decode('ascii'))


if __name__ == '__main__':
    unittest.main()
