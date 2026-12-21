#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Run the selected command producers' unchanged manual installation clauses.

The fixtures suppress compilation and privately stage real manual bytes.
No installed program is run and no whole-image qualification is implied.
"""
import copy
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
POLICY_ROOT = Path(os.environ.get('DARLING_COMMAND_POLICY_SOURCE_ROOT', ROOT)).resolve()
SOURCE_ROOT = Path(os.environ.get('DARLING_COMMAND_SOURCE_ROOT', ROOT / 'src/external')).resolve()
FAMILIES = {
    'shell-manuals': ('shell_cmds', 59),
    'file-command-manuals': ('file_cmds', 41),
    'text-manuals': ('text_cmds', 33),
    'misc-manuals': ('misc_cmds', 6),
}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


resources = load('command_manual_resource_fixture', ROOT / 'tests/guest-resource-metadata.py')
declarations = resources.declarations
verifier = resources.verifier
envelope = resources.envelope
literal = declarations.literal
INVENTORIES = {family: json.loads((ROOT / 'cmake/resource-source-inventories' / (family + '.json')).read_text())
               for family in FAMILIES}
EXPECTED = {entry['path']: entry for inventory in INVENTORIES.values() for entry in inventory['outputs']}


class CommandManualMetadata(unittest.TestCase):
    def setUp(self):
        self.fixture = resources.RecordedFixture()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def hook(self, family):
        source = (POLICY_ROOT / 'src/CMakeLists.txt').read_text()
        expression = (r'(?m)^([ \t]*darling_declare_guest_resource_metadata\(FAMILY '
                      + re.escape(family) + r' COMPONENT "\$\{CMAKE_INSTALL_DEFAULT_COMPONENT_NAME\}"\)\n)'
                      + r'[ \t]*(?:add_subdirectory\(|darling_add_unit\('
                      + re.escape(FAMILIES[family][0]) + r' )external/' + re.escape(FAMILIES[family][0]) + r'\)')
        found = re.search(expression, source)
        return found.group(1) if found else ''

    def directory_owner(self):
        source = (POLICY_ROOT / 'src/launchd/CMakeLists.txt').read_text()
        begin = source.index('foreach(guest_directory IN ITEMS\n')
        end = source.index('endforeach()', begin) + len('endforeach()')
        return source[begin:end] + '\n'

    def body(self, *, policy=True, selected=True, macho=True, no_executables=False, complete=False):
        body = ('set(CMAKE_MODULE_PATH ' + literal(ROOT / 'cmake') + ')\n'
                'include(darling_resource_metadata)\ninclude(InstallSymlink)\n'
                'set(DARLING_BUILD_MACHO ' + ('TRUE' if macho else 'FALSE') + ')\n'
                'set(DARLING_NO_EXECUTABLES ' + ('TRUE' if no_executables else 'FALSE') + ')\n'
                'set(COMPONENT_cli_extra FALSE)\n'
                'file(MAKE_DIRECTORY "${CMAKE_BINARY_DIR}/fixture-modules")\n'
                'file(WRITE "${CMAKE_BINARY_DIR}/fixture-modules/InstallSymlink.cmake" "")\n'
                'list(PREPEND CMAKE_MODULE_PATH "${CMAKE_BINARY_DIR}/fixture-modules")\n')
        for command in ('project', 'BISON_TARGET', 'add_darling_executable', 'target_link_libraries',
                        'target_compile_definitions', 'target_compile_options',
                        'target_include_directories', 'set_target_properties'):
            body += 'function(' + command + ')\nendfunction()\n'
        # Keep the existing manual FILES lists and their destinations intact.
        # Suppress binaries, scripts, calendars and other unrelated outputs.
        body += ('function(install)\n'
                 'if(CMAKE_CURRENT_SOURCE_DIR MATCHES "/src/external/(shell_cmds|file_cmds|text_cmds|misc_cmds)$")\n'
                 'if(ARGV0 STREQUAL "FILES")\n'
                 # CMake lists cannot represent an unmatched '[' in one
                 # element safely. Keep individual ARGVn boundaries, including
                 # the actual test/[.1 manual, through filtering and forwarding.
                 'set(destination "")\nmath(EXPR last "${ARGC} - 1")\n'
                 'foreach(index RANGE 0 ${last})\n'
                 'if("${ARGV${index}}" STREQUAL "DESTINATION")\n'
                 'math(EXPR value_index "${index} + 1")\nset(destination "${ARGV${value_index}}")\n'
                 'break()\nendif()\nendforeach()\n'
                 'if(NOT destination MATCHES "^libexec/darling/usr/share/man/man[1-8]$")\nreturn()\nendif()\n'
                 'elseif(NOT ARGV0 STREQUAL "CODE" OR NOT CMAKE_CURRENT_SOURCE_DIR STREQUAL "${CMAKE_SOURCE_DIR}/src/external/misc_cmds")\n'
                 'return()\nendif()\nendif()\n'
                 'set(forward "_install(")\nmath(EXPR last "${ARGC} - 1")\n'
                 'foreach(index RANGE 0 ${last})\n'
                 '_darling_guest_metadata_literal("${ARGV${index}}" argument)\n'
                 'string(APPEND forward " ${argument}")\nendforeach()\n'
                 'string(APPEND forward ")")\ncmake_language(EVAL CODE "${forward}")\nendfunction()\n'
                 'function(InstallSymlink target destination)\n'
                 'if(CMAKE_CURRENT_SOURCE_DIR STREQUAL "${CMAKE_SOURCE_DIR}/src/external/misc_cmds")\n'
                 '_InstallSymlink(${ARGV})\nendif()\nendfunction()\n')
        # Use the real core owner rather than synthesizing the newly required
        # man6 parent; this catches a missing production directory declaration.
        for parent in ('Library', 'usr', 'usr/share'):
            body += ('install(DIRECTORY DESTINATION ' + literal('libexec/darling/' + parent)
                     + ' COMPONENT core)\n' + declarations.call(declarations.record(parent)))
        body += self.directory_owner()
        if selected:
            for family, (module, unused_count) in FAMILIES.items():
                body += 'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME cli)\n'
                if macho:
                    for entry in INVENTORIES[family]['inputs']:
                        path = entry['path']
                        destination = '${CMAKE_SOURCE_DIR}/src/external/' + module + '/' + Path(path).parent.as_posix()
                        body += ('file(MAKE_DIRECTORY "' + destination + '")\nfile(COPY '
                                 + literal(SOURCE_ROOT / module / path) + ' DESTINATION "' + destination + '")\n')
                if policy:
                    body += self.hook(family)
                if macho:
                    body += 'add_subdirectory(src/external/' + module + ' selected-' + family + ')\n'
        if complete:
            body += ('include(darling_complete_image)\ndarling_install_guest_metadata_declarations()\n'
                     'darling_generate_guest_image_declarations(ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755 COMPONENT core COMPONENT cli)\n'
                     'darling_install_guest_metadata_payloads()\n')
        return body

    def configure(self, **options):
        return self.fixture.configure(self.body(**options), minimum='3.18', finalize=not options.get('complete', False))

    def stage(self, destination, name):
        stage = self.fixture.root / name
        stage.mkdir(mode=0o700)
        shutil.copytree(destination / 'libexec/darling', stage / 'tree', symlinks=True)
        shutil.copytree(destination / 'share/darling/guest-metadata', stage / 'metadata', symlinks=True)
        (stage / 'tree').chmod(0o700)
        (stage / 'metadata').chmod(0o700)
        return stage

    def test_external_manuals_follow_configured_subdirectories(self):
        hook = 'include(darling_manual_metadata)\ndarling_declare_manual_metadata()\n'
        self.assertIn(hook, (POLICY_ROOT / 'src/CMakeLists.txt').read_text())
        body = ('set(CMAKE_MODULE_PATH ' + literal(ROOT / 'cmake') + ')\n'
                'include(darling_unit)\ninclude(InstallSymlink)\n')
        # Exercise a new section, a relative alias and a producer with a glob.
        # Keep the producers' FILES and InstallSymlink clauses intact.
        for module, component, start, inputs in (
                ('libkqueue', 'core', 'install(FILES kqueue.2', ['kqueue.2']),
                ('less', 'cli', 'install(FILES less.1', ['less.1', 'lessecho.1']),
                ('libpcap', 'cli', 'file(GLOB pcap_man3', ['libpcap/*.3pcap'])):
            source = SOURCE_ROOT / module
            dest = 'external/' + module
            rules = (source / 'CMakeLists.txt').read_text()
            body += ('file(MAKE_DIRECTORY ' + dest + ')\nfile(WRITE ' + dest + '/CMakeLists.txt '
                     + literal(rules[rules.index(start):]) + ')\n')
            for pattern in inputs:
                for path in sorted(source.glob(pattern)):
                    body += ('file(COPY ' + literal(path) + ' DESTINATION "${CMAKE_CURRENT_SOURCE_DIR}/'
                             + str(Path(dest) / path.relative_to(source).parent) + '")\n')
            body += ('set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME ' + component + ')\n'
                     'darling_add_unit(' + module + ' ' + dest + ')\n')
        project = self.fixture.configure(body + hook)
        root = 'usr/share/man/'
        for component, count in (('core', 2), ('cli', 61)):
            stage = self.fixture.install(project, component)
            catalog = self.fixture.catalog(stage, component, installed=True)
            self.assertEqual(len(catalog), count)
            tree = stage / 'libexec/darling'
            self.assertEqual({str(p.relative_to(tree)) for p in (tree / root).rglob('*')
                              if not p.is_dir()}, {k for k, v in catalog.items() if v['type'] != 'directory'})
            for key, item in catalog.items():
                path = tree / key
                if path.is_symlink():
                    self.assertEqual(os.readlink(path), 'less.1')
                    self.assertEqual(item['target'], 'less.1')
                    kind, mode = 'symlink', '0777'
                elif path.is_dir():
                    self.assertEqual(key, root + 'man2')
                    kind, mode = 'directory', '0755'
                else:
                    self.assertTrue(path.is_file())
                    kind, mode = 'file', '0644'
                self.assertEqual((item['type'], item['mode'], item['uid'], item['gid']), (kind, mode, 0, 0))
        skipped = self.fixture.configure('set(DARLING_SKIP_UNITS "libkqueue;libpcap" CACHE STRING "")\n'
                                         + body + hook)
        self.assertFalse((skipped.build / 'guest-metadata/core.json').exists())
        self.assertEqual(set(self.fixture.catalog(skipped.build, 'cli')),
                         {root + 'man1/' + name for name in ('less.1', 'lessecho.1', 'more.1')})

    def test_actual_manual_producers_preserve_bytes_modes_and_component_selection(self):
        self.assertNotEqual(os.geteuid(), 0, 'ordinary native installer required')
        baseline = self.configure(policy=False)
        old = self.fixture.install(baseline)
        prior = resources.native_snapshot(old / 'libexec/darling')
        for no_executables in (False, True):
            with self.subTest(no_executables=no_executables):
                project = self.configure(no_executables=no_executables)
                # Native source mode changes must not author guest data modes.
                (project.source / 'src/external/shell_cmds/test/[.1').chmod(0o600)
                destination = self.fixture.install(project)
                self.assertEqual(resources.native_snapshot(destination / 'libexec/darling'), prior)
                catalog = self.fixture.catalog(destination, 'cli', installed=True)
                self.assertEqual(set(catalog), set(EXPECTED))
                self.assertEqual(len(catalog), 139)
                for family, (module, count) in FAMILIES.items():
                    outputs = INVENTORIES[family]['outputs']
                    self.assertEqual(len(outputs), count)
                    for entry in outputs:
                        path = entry['path']
                        installed = destination / 'libexec/darling' / path
                        intended = dict(path=path, type=entry['type'], uid=0, gid=0,
                                        mode='0777' if entry['type'] == 'symlink' else '0644')
                        if entry['type'] == 'symlink':
                            intended['target'] = entry['target']
                            self.assertEqual(os.readlink(installed), entry['target'])
                        else:
                            self.assertEqual(installed.read_bytes(), (SOURCE_ROOT / module / entry['source']).read_bytes())
                            self.assertEqual(stat.S_IMODE(installed.stat().st_mode), 0o644)
                            self.assertEqual(installed.stat().st_uid, os.getuid())
                        self.assertEqual(catalog[path], intended)
                core = self.fixture.catalog(destination, 'core', installed=True)
                self.assertEqual(core['usr/share/man/man6'], dict(path='usr/share/man/man6', type='directory', uid=0, gid=0, mode='0755'))
                cli = self.fixture.install(project, 'cli')
                self.assertEqual(set(self.fixture.catalog(cli, 'cli', installed=True)), set(EXPECTED))
                core_only = self.fixture.install(project, 'core')
                self.assertFalse((core_only / 'libexec/darling/usr/share/man/man1/apply.1').exists())
                self.assertFalse((core_only / 'share/darling/guest-metadata/cli.json').exists())

    def test_complete_fixture_rejects_extra_changed_and_retargeted_outputs(self):
        project = self.configure(complete=True)
        destination = self.fixture.install(project)
        plan = project.build / 'guest-image/declarations.json'
        receipt = envelope.complete(self.stage(destination, 'complete'), plan, 'a' * 32)
        self.assertEqual((receipt['entry_count'], receipt['declared_regular_files']), (152, 138))
        for flag in envelope.contract.FALSE_QUALIFICATIONS:
            self.assertIs(receipt[flag], False)
        for kind in ('extra', 'changed', 'link'):
            with self.subTest(kind=kind):
                stage = self.stage(destination, kind)
                if kind == 'extra':
                    (stage / 'tree/usr/share/man/man1/unlisted.1').write_bytes(b'unlisted manual')
                elif kind == 'changed':
                    item = stage / 'tree/usr/share/man/man1/[.1'
                    item.write_bytes(item.read_bytes() + b'changed after recording')
                else:
                    item = stage / 'tree/usr/share/man/man1/cal.1'
                    item.unlink()
                    item.symlink_to('units.1')
                with self.assertRaises(envelope.EnvelopeError):
                    envelope.complete(stage, plan, 'b' * 32)
                self.assertFalse((stage / 'image.json').exists())

    def test_selected_source_and_producer_drift_refuse_before_manual_copy(self):
        project = self.configure()
        counter = 0
        for family, (module, unused) in FAMILIES.items():
            selected = next(entry['source'] for entry in INVENTORIES[family]['outputs'] if entry['type'] == 'file')
            for relative in (selected, 'CMakeLists.txt'):
                item = project.source / 'src/external' / module / relative
                original = item.read_bytes()
                for kind in ('changed', 'missing', 'symlink'):
                    with self.subTest(family=family, relative=relative, kind=kind):
                        item.unlink()
                        if kind == 'changed':
                            item.write_bytes(original + b'\nchanged input\n')
                        elif kind == 'symlink':
                            item.symlink_to(self.fixture.root / 'unused-source')
                        counter += 1
                        stage = self.fixture.root / ('refused-' + str(counter))
                        result = self.fixture.command(declarations.CMAKE, '-DCOMPONENT=cli', '-P',
                                                      project.build / 'cmake_install.cmake',
                                                      env=dict(os.environ, DESTDIR=str(stage)))
                        self.assertNotEqual(result.returncode, 0, result.stdout)
                        self.assertIn('Resource source inventory:', result.stdout)
                        installed = stage / project.prefix.relative_to('/') / 'libexec/darling'
                        self.assertFalse(any((installed / entry['path']).exists() for entry in INVENTORIES[family]['outputs']))
                        # Component filtering must skip the damaged CLI input.
                        if relative == selected and kind == 'changed':
                            core = self.fixture.install(project, 'core')
                            self.assertFalse((core / 'share/darling/guest-metadata/cli.json').exists())
                        if item.is_symlink() or item.exists():
                            item.unlink()
                        item.write_bytes(original)

    def test_unselected_and_unlisted_manuals_gain_no_declarations(self):
        for options in (dict(selected=False), dict(macho=False)):
            project = self.configure(**options)
            self.assertFalse((project.build / 'guest-metadata/cli.json').exists())
        project = self.configure()
        extra = project.source / 'src/external/shell_cmds/test/unlisted.1'
        extra.write_bytes(b'adjacent unselected manual')
        destination = self.fixture.install(project)
        self.assertFalse((destination / 'libexec/darling/usr/share/man/man1/unlisted.1').exists())
        self.assertEqual(set(self.fixture.catalog(destination, 'cli', installed=True)), set(EXPECTED))

    def test_inventory_remapping_alias_and_policy_changes_are_rejected(self):
        for family in FAMILIES:
            for kind in ('path', 'mode', 'omission'):
                with self.subTest(family=family, kind=kind):
                    changed = copy.deepcopy(INVENTORIES[family])
                    entry = next(row for row in changed['outputs'] if row['type'] == 'file')
                    if kind == 'path':
                        entry['path'] = 'usr/share/man/man1/remapped.1'
                    elif kind == 'mode':
                        entry['mode'] = '0755'
                    else:
                        changed['outputs'].remove(entry)
                    path = self.fixture.root / 'changed-inventory.json'
                    path.write_text(json.dumps(changed))
                    with self.assertRaises(verifier.InvalidSource):
                        verifier.load_inventory(path, family)
        changed = copy.deepcopy(INVENTORIES['misc-manuals'])
        next(row for row in changed['outputs'] if row['type'] == 'symlink')['target'] = 'units.1'
        path = self.fixture.root / 'changed-alias.json'
        path.write_text(json.dumps(changed))
        with self.assertRaises(verifier.InvalidSource):
            verifier.load_inventory(path, 'misc-manuals')


if __name__ == '__main__':
    unittest.main()
