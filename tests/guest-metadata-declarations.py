#!/usr/bin/env python3
"""Exercise the actual ordinary-install declaration API with private CMake projects."""
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / 'cmake/darling_guest_metadata.cmake'
CMAKE = os.environ.get('CMAKE', 'cmake')


def literal(value):
    value = str(value)
    equals = ''
    while (']' + equals + ']') in (value + (']' + equals)):
        equals += '='
    return '[' + equals + '[' + value + ']' + equals + ']'


def call(fields):
    return 'darling_declare_guest_metadata(' + ' '.join(
        key + ' ' + literal(value) for key, value in fields) + ')\n'


def record(path='private/example', kind='directory', uid='0', gid='0',
           mode='0755', component='core', target=None):
    fields = [('PATH', path), ('TYPE', kind), ('UID', uid), ('GID', gid),
              ('MODE', mode), ('COMPONENT', component)]
    if target is not None:
        fields.append(('TARGET', target))
    return fields


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON field: ' + key)
        result[key] = value
    return result


class GuestMetadataDeclarations(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='darling-guest-metadata-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.projects = 0
        self.installs = 0

    def configure(self, body, *, finalize=True, expect=True):
        self.projects += 1
        base = self.root / ('project-' + str(self.projects))
        source = base / 'source'
        source.mkdir(parents=True)
        build = base / 'build'
        prefix = base / 'prefix with spaces'
        header = ('cmake_minimum_required(VERSION 3.13)\n'
                  'project(guest_metadata_fixture NONE)\n'
                  'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME core)\n'
                  'include(' + literal(MODULE) + ')\n')
        (source / 'CMakeLists.txt').write_text(header + body + (
            'darling_install_guest_metadata_declarations()\n' if finalize else ''))
        result = self.command(CMAKE, '-S', source, '-B', build,
                              '-DCMAKE_INSTALL_PREFIX=' + str(prefix))
        project = SimpleNamespace(source=source, build=build, prefix=prefix, result=result)
        if expect:
            self.assertEqual(result.returncode, 0, result.stdout)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn('Guest metadata declarations:', result.stdout)
        return project

    def command(self, *arguments, env=None):
        environment = dict(os.environ) if env is None else dict(env)
        environment.pop('DESTDIR', None)
        if env is not None and 'DESTDIR' in env:
            environment['DESTDIR'] = env['DESTDIR']
        return subprocess.run([str(value) for value in arguments], cwd=self.root,
                              env=environment, text=True, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=25)

    def install(self, project, component=None, *, staged=True):
        self.installs += 1
        environment = dict(os.environ)
        environment.pop('DESTDIR', None)
        destination = project.prefix
        if staged:
            stage = self.root / ('stage with spaces-' + str(self.installs))
            environment['DESTDIR'] = str(stage)
            destination = stage / project.prefix.relative_to('/')
        arguments = [CMAKE]
        if component is not None:
            arguments.append('-DCOMPONENT=' + component)
        arguments += ['-P', project.build / 'cmake_install.cmake']
        result = self.command(*arguments, env=environment)
        self.assertEqual(result.returncode, 0, result.stdout)
        if staged:
            self.assertFalse(project.prefix.exists(), 'DESTDIR installation wrote to the host prefix')
        return destination

    def catalog(self, directory, component='core', *, installed=False):
        path = directory / ('share/darling/guest-metadata' if installed else 'guest-metadata') / (component + '.json')
        result = json.loads(path.read_text(), object_pairs_hook=unique_pairs)
        self.assertEqual(set(result), {'format', 'kind', 'component', 'coverage', 'runtime_admitted', 'entries'})
        self.assertEqual(result['format'], 1)
        self.assertEqual(result['kind'], 'darling-guest-metadata-declarations')
        self.assertEqual(result['component'], component)
        self.assertEqual(result['coverage'], 'partial')
        self.assertIs(result['runtime_admitted'], False)
        paths = [entry['path'] for entry in result['entries']]
        self.assertEqual(len(paths), len(set(paths)))
        for entry in result['entries']:
            expected = {'path', 'type', 'uid', 'gid', 'mode'}
            if entry['type'] == 'symlink':
                expected.add('target')
            self.assertEqual(set(entry), expected)
        return {entry['path']: entry for entry in result['entries']}

    def test_actual_core_layout_installs_28_partial_declarations(self):
        source = (ROOT / 'CMakeLists.txt').read_text()
        start = source.index('install(DIRECTORY DESTINATION libexec/darling/private)\n')
        end = source.index('\nif(NOT DEBIAN_PACKAGING)', start)
        body = ('include(' + literal(ROOT / 'cmake/InstallSymlink.cmake') + ')\n'
                'set(DARLING_ANDROID_HOST FALSE)\n' + source[start:end])
        project = self.configure(body, finalize=False)
        destination = self.install(project, 'core')
        entries = self.catalog(destination, installed=True)
        self.assertEqual(len(entries), 28)
        self.assertEqual(sum(entry['type'] == 'directory' for entry in entries.values()), 14)
        self.assertEqual(sum(entry['type'] == 'symlink' for entry in entries.values()), 14)
        lower = destination / 'libexec/darling'
        for path, entry in entries.items():
            with self.subTest(path=path):
                observed = (lower / path).lstat()
                self.assertEqual((entry['uid'], entry['gid']), (0, 0))
                if entry['type'] == 'directory':
                    self.assertTrue(stat.S_ISDIR(observed.st_mode))
                    wanted = '1777' if path in ('private/tmp', 'private/var/tmp') else '0755'
                    self.assertEqual(entry['mode'], wanted)
                    self.assertEqual(stat.S_IMODE(observed.st_mode), int(wanted, 8))
                else:
                    self.assertTrue(stat.S_ISLNK(observed.st_mode))
                    self.assertEqual(entry['mode'], '0777')
                    self.assertEqual(os.readlink(lower / path), entry['target'])
        self.assertEqual(entries['var']['target'], 'private/var')
        self.assertIn('private/var/root', entries)
        self.assertIn('private/var/run', entries)
        self.assertNotIn('var/root', entries)
        self.assertNotIn('var/run', entries)
        self.assertNotIn('System', entries)  # Implicitly installed parent; not implicitly declared.
        self.assertNotIn('Library', entries)
        self.assertNotIn('usr/bin/sudo', entries)
        self.assertEqual(entries['dev']['target'], '/Volumes/SystemRoot/dev')
        self.assertFalse((self.install(project, 'core_native') / 'share/darling/guest-metadata').exists())

    def test_explicit_values_are_independent_of_native_ownership_and_modes(self):
        body = ('file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/payload" "ordinary data")\n'
                'install(FILES "${CMAKE_CURRENT_BINARY_DIR}/payload" DESTINATION libexec/darling/share COMPONENT core)\n'
                + call(record('share/payload', 'file', '12345', '23456', '0701')))
        project = self.configure(body)
        destination = self.install(project, 'core')
        entry = self.catalog(destination, installed=True)['share/payload']
        self.assertEqual((entry['uid'], entry['gid'], entry['mode']), (12345, 23456, '0701'))
        native = (destination / 'libexec/darling/share/payload').stat()
        self.assertEqual((native.st_uid, native.st_gid), (os.getuid(), os.getgid()))
        self.assertEqual(stat.S_IMODE(native.st_mode), 0o644)
        self.assertNotEqual(entry['mode'], format(stat.S_IMODE(native.st_mode), '04o'))

    def test_component_selection_and_default_install(self):
        body = (call(record('private', component='core'))
                + call(record('usr/bin/tool', 'file', mode='0755', component='cli'))
                + 'file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/unlisted" "unlisted data")\n'
                + 'install(FILES "${CMAKE_CURRENT_BINARY_DIR}/unlisted" DESTINATION libexec/darling/usr/share COMPONENT cli)\n')
        project = self.configure(body)
        for component in ('core', 'cli'):
            with self.subTest(component=component):
                destination = self.install(project, component)
                paths = list((destination / 'share/darling/guest-metadata').iterdir())
                self.assertEqual([path.name for path in paths], [component + '.json'])
                self.catalog(destination, component, installed=True)
        all_destination = self.install(project)
        self.assertEqual({p.name for p in (all_destination / 'share/darling/guest-metadata').iterdir()}, {'core.json', 'cli.json'})
        cli = self.catalog(all_destination, 'cli', installed=True)
        self.assertEqual(set(cli), {'usr/bin/tool'})
        self.assertTrue((all_destination / 'libexec/darling/usr/share/unlisted').is_file())
        self.assertNotIn('usr/share/unlisted', cli)
        self.assertFalse((self.install(project, 'core_native') / 'share/darling/guest-metadata').exists())

    def test_direct_private_prefix_install(self):
        project = self.configure(call(record()))
        destination = self.install(project, staged=False)
        self.assertEqual(set(self.catalog(destination, installed=True)), {'private/example'})

    def test_catalog_bytes_do_not_depend_on_prefix_or_declaration_order(self):
        declarations = [record('z-file', 'file', '1', '2', '0640', 'cli'),
                        record('a-dir'), record('a-dir/link', 'symlink', mode='0777', target='../z-file')]
        first = self.configure(''.join(call(value) for value in declarations))
        second = self.configure(''.join(call(value) for value in reversed(declarations)))
        for component in ('core', 'cli'):
            self.assertEqual((first.build / 'guest-metadata' / (component + '.json')).read_bytes(),
                             (second.build / 'guest-metadata' / (component + '.json')).read_bytes())

    def test_cmake_and_json_metacharacters_remain_literal(self):
        path = 'odd ; " \\ ${not_expanded} @literal@/leaf [x]'
        target = '../raw ; " \\ ${not_expanded} @literal@ [x]'
        project = self.configure(call(record(path, 'symlink', mode='0777', target=target)))
        entry = self.catalog(project.build)[path]
        self.assertEqual(entry['target'], target)
        destination = self.install(project)
        self.assertEqual(self.catalog(destination, installed=True)[path], entry)

    def test_symlink_targets_are_not_resolved_or_classified(self):
        body = ''.join(call(record('links/' + str(index), 'symlink', mode='0777', target=target))
                       for index, target in enumerate(('/', '../../outside', '/Volumes/SystemRoot/etc/passwd', './local//raw')))
        project = self.configure(body)
        entries = self.catalog(project.build)
        self.assertEqual([entries['links/' + str(i)]['target'] for i in range(4)],
                         ['/', '../../outside', '/Volumes/SystemRoot/etc/passwd', './local//raw'])
        self.assertNotIn('links', entries)

    def test_all_fields_are_mandatory(self):
        original = record()
        for missing in ('PATH', 'TYPE', 'UID', 'GID', 'MODE', 'COMPONENT'):
            with self.subTest(missing=missing):
                self.configure(call([pair for pair in original if pair[0] != missing]), expect=False)

    def test_argument_pairs_are_strict(self):
        for fields in (record() + [('EXTRA', 'value')], record() + [('UID', '1')],
                       record() + [('PATH', 'other')], record() + [('TARGET', 'unexpected')]):
            with self.subTest(fields=fields):
                self.configure(call(fields), expect=False)
        self.configure('darling_declare_guest_metadata(PATH)\n', expect=False)

    def test_invalid_paths_are_rejected_without_normalization(self):
        paths = ('', '/', '/absolute', '.', '..', './relative', '../escape', 'a/../b', 'a/./b',
                 'a//b', 'trailing/', 'control\nname', 'control\tname', 'control\x7fname',
                 'nonascii-\N{LATIN SMALL LETTER E WITH ACUTE}', 'p' * 4096, '/'.join(['p'] * 65))
        for path in paths:
            with self.subTest(path=repr(path[:70])):
                self.configure(call(record(path)), expect=False)

    def test_path_and_target_bounds_are_accepted_at_the_boundary(self):
        for path in ('p' * 4095, '/'.join(['p'] * 64)):
            project = self.configure(call(record(path, 'symlink', mode='0777', target='t' * 4095)))
            self.assertEqual(self.catalog(project.build)[path]['target'], 't' * 4095)

    def test_invalid_types_and_targets_are_rejected(self):
        for kind in ('', 'Directory', 'socket', 'hardlink'):
            with self.subTest(kind=kind):
                self.configure(call(record(kind=kind)), expect=False)
        self.configure(call(record(kind='symlink')), expect=False)
        for target in ('', 'line\nbreak', 'tab\ttext', 'delete\x7f', 't' * 4096, '\N{SNOWMAN}'):
            with self.subTest(target=repr(target[:70])):
                self.configure(call(record(kind='symlink', target=target)), expect=False)

    def test_invalid_ids_and_reserved_sentinel_are_rejected(self):
        for identity in ('UID', 'GID'):
            for value in ('', '-1', '+1', '00', '01', ' 1', '1.0', '1e2', '0x10', '4294967295', '4294967296', '10000000000'):
                with self.subTest(identity=identity, value=value):
                    fields = [(key, value if key == identity else old) for key, old in record()]
                    self.configure(call(fields), expect=False)

    def test_non_sentinel_id_endpoints_remain_numeric(self):
        project = self.configure(call(record(uid='4294967294', gid='0')))
        entry = self.catalog(project.build)['private/example']
        self.assertEqual((entry['uid'], entry['gid']), (4294967294, 0))

    def test_modes_are_authored_four_digit_octal_strings(self):
        for invalid in ('', '755', '00000', '0888', '-001', '0o755', ' 755'):
            with self.subTest(invalid=invalid):
                self.configure(call(record(mode=invalid)), expect=False)
        body = ''.join(call(record('m' + mode, 'file', mode=mode)) for mode in ('0000', '0644', '1777', '4755', '7777'))
        entries = self.catalog(self.configure(body).build)
        self.assertEqual({entry['mode'] for entry in entries.values()}, {'0000', '0644', '1777', '4755', '7777'})

    def test_component_names_cannot_escape_or_select_all_components(self):
        invalid = ('', '..', '../core', 'core/cli', 'core;cli', 'core with spaces', 'x' * 65,
                   '0', 'OFF', 'NO', 'FALSE', 'N', 'IGNORE', 'NOTFOUND', 'missing-NOTFOUND')
        for component in invalid:
            with self.subTest(component=component):
                self.configure(call(record(component=component)), expect=False)

    def test_all_duplicate_paths_are_explicit_errors(self):
        first = record('shared', kind='directory')
        cases = (record('shared'), record('shared', uid='1'), record('shared', component='cli'),
                 record('shared', kind='file', component='cli'))
        for other in cases:
            with self.subTest(other=other):
                self.configure(call(first) + call(other), expect=False)

    def test_non_directory_ancestor_conflicts_in_both_orders_and_components(self):
        for kind in ('file', 'symlink'):
            for component in ('core', 'cli'):
                parent = record('parent', kind, component=component, target='elsewhere' if kind == 'symlink' else None)
                child = record('parent/child/grandchild')
                for order in ((parent, child), (child, parent)):
                    with self.subTest(kind=kind, component=component, reverse=order[0] is child):
                        self.configure(''.join(call(fields) for fields in order), expect=False)

    def test_directory_ancestor_and_similar_names_do_not_conflict(self):
        declarations = [record('dir', component='core'), record('dir/file', 'file', component='cli'),
                        record('direct', 'file'), record('dir2', 'symlink', target='elsewhere')]
        for order in (declarations, list(reversed(declarations))):
            project = self.configure(''.join(call(fields) for fields in order))
            self.assertEqual(set(self.catalog(project.build, 'cli')), {'dir/file'})
            self.assertEqual(set(self.catalog(project.build)), {'dir', 'direct', 'dir2'})

    def test_record_count_is_bounded(self):
        body = ('foreach(number RANGE 0 4096)\n'
                'darling_declare_guest_metadata(PATH "entry-${number}" TYPE file UID 0 GID 0 MODE 0644 COMPONENT core)\n'
                'endforeach()\n')
        project = self.configure(body, expect=False)
        self.assertIn('at most 4096 records', project.result.stdout)

    def test_finalization_is_once_and_before_no_later_declarations(self):
        self.configure(call(record()) + 'darling_install_guest_metadata_declarations()\n', expect=False)
        self.configure('darling_install_guest_metadata_declarations()\n' + call(record()), finalize=False, expect=False)
        self.configure('darling_install_guest_metadata_declarations(extra)\n', finalize=False, expect=False)

    def test_no_declarations_produces_no_catalog_or_install_rule(self):
        project = self.configure('')
        self.assertFalse((project.build / 'guest-metadata').exists())
        self.assertFalse((self.install(project) / 'share/darling/guest-metadata').exists())


if __name__ == '__main__':
    if not shutil.which(CMAKE):
        print('BLOCKED: a native CMake executable is required', flush=True)
        raise SystemExit(2)
    unittest.main()
