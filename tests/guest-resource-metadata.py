#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Private installs of pinned resource producers and their authored guest policy.

The actual selected resource DIRECTORY/FILES and literal-link clauses run.
Unrelated target construction, compiler detection and unselected producer
clauses are suppressed. No staged program is executed and no host installation
or guest qualification is implied.
"""
import copy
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
POLICY_ROOT = Path(os.environ.get('DARLING_RESOURCE_POLICY_SOURCE_ROOT', ROOT)).resolve()
SOURCE_ROOT = Path(os.environ.get('DARLING_RESOURCE_SOURCE_ROOT', ROOT / 'src/external')).resolve()
FAMILIES = {
    'vim': ('vim', 'vim', 'cli_python_common', 2017),
    'zsh-shared': ('zsh', 'zsh', 'system', 1259),
    'libc-locales': ('libc', 'libc/locale', 'core', 1683),
    'curl-manuals': ('curl', 'curl', 'cli', 497),
    'groff-static': ('groff', 'groff', 'cli', 405),
    'file-magic': ('file', 'file/file', 'cli', 325),
    'pcre-manuals': ('pcre', 'pcre', 'cli', 51),
    'system-resources': ('files', 'files', 'system', 305),
    'certificate-resources': ('openssl_certificates', 'openssl_certificates', 'system', 310),
}
PARENTS = ('Library', 'System', 'System/Library', 'usr', 'usr/bin', 'usr/lib', 'usr/share')
SHARED_DIRECTORIES = ('usr/share/man', 'usr/share/man/man1', 'usr/share/man/man3',
                      'usr/share/man/man5', 'usr/share/man/man6', 'usr/share/man/man7', 'usr/share/man/man8',
                      'Library/LaunchDaemons', 'Library/LaunchAgents')
ALL_PARENTS = PARENTS + SHARED_DIRECTORIES
EXECUTABLES = {
    'usr/bin/afmtodit', 'usr/bin/gdiffmk', 'usr/bin/grog', 'usr/bin/groffer',
    'usr/bin/mmroff', 'usr/bin/neqn', 'usr/bin/nroff',
    'usr/lib/groff/groffer/groffer2.sh',
    'usr/share/groff/1.19.2/font/devdvi/generate/CompileFonts',
    'usr/share/groff/1.19.2/font/devps/generate/afmname',
    'usr/share/groff/1.19.2/font/devps/generate/symbol.sed',
}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


declarations = load('resource_metadata_declarations', ROOT / 'tests/guest-metadata-declarations.py')
envelope = load('resource_metadata_envelope', ROOT / 'tools/install/complete-image-envelope.py')
verifier = load('resource_metadata_verifier', ROOT / 'cmake/verify-resource-source.py')
literal = declarations.literal
INVENTORIES = {name: json.loads((ROOT / 'cmake/resource-source-inventories' / (name + '.json')).read_text())
               for name in FAMILIES}


class RecordedFixture(declarations.GuestMetadataDeclarations):
    def setUp(self):
        super().setUp()
        self.commands = []
        if os.environ.get('DARLING_RESOURCE_METADATA_EVIDENCE'):
            base = Path(os.environ['DARLING_RESOURCE_METADATA_EVIDENCE'])
            base.mkdir(parents=True, exist_ok=True)
            self.root = Path(tempfile.mkdtemp(prefix='fixture-', dir=base))

    def command(self, *arguments, env=None):
        environment = {key: os.environ[key] for key in ('PATH', 'HOME', 'USER', 'LOGNAME', 'LD_LIBRARY_PATH') if key in os.environ}
        environment.update(LC_ALL='C', LANG='C', PYTHONDONTWRITEBYTECODE='1')
        temporary = self.root / 'tmp'
        temporary.mkdir(exist_ok=True)
        environment['TMPDIR'] = str(temporary)
        if env is not None and 'DESTDIR' in env:
            environment['DESTDIR'] = env['DESTDIR']
        argv = [str(value) for value in arguments]
        result = subprocess.run(argv, cwd=self.root, env=environment, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
        log = self.root / ('command-%03d.log' % len(self.commands))
        log.write_text(result.stdout)
        self.commands.append({'argv': argv, 'cwd': str(self.root), 'environment': environment,
                              'returncode': result.returncode, 'output': str(log),
                              'output_sha256': hashlib.sha256(result.stdout.encode()).hexdigest()})
        (self.root / 'commands.json').write_text(json.dumps(self.commands, indent=2) + '\n')
        return result


def native_snapshot(directory):
    result = {}
    for item in directory.rglob('*'):
        value = item.lstat()
        name = item.relative_to(directory).as_posix()
        mode = stat.S_IMODE(value.st_mode)
        if stat.S_ISLNK(value.st_mode):
            result[name] = ('symlink', mode, os.readlink(item))
        elif stat.S_ISDIR(value.st_mode):
            result[name] = ('directory', mode, None)
        elif stat.S_ISREG(value.st_mode):
            result[name] = ('file', mode, hashlib.sha256(item.read_bytes()).hexdigest())
        else:
            raise AssertionError('unexpected installed object: ' + name)
    return result


class ResourceMetadata(unittest.TestCase):
    def setUp(self):
        self.fixture = RecordedFixture()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def hook(self, family):
        source = (POLICY_ROOT / 'src/CMakeLists.txt').read_text()
        producer = 'libc' if family == 'libc-locales' else FAMILIES[family][1]
        expression = (r'(?m)^([ \t]*darling_declare_guest_resource_metadata\(FAMILY '
                      + re.escape(family) + r' COMPONENT "\$\{CMAKE_INSTALL_DEFAULT_COMPONENT_NAME\}"\)\n)'
                      + r'(?:[ \t]*endif\(\)\n)?'
                      + r'[ \t]*(?:add_subdirectory\(|darling_add_unit\(core )external/'
                      + re.escape(producer) + r'\)')
        match = re.search(expression, source)
        # An exact previous root has no hook. Let it install the real producer
        # and reach missing-declaration assertions, not a fixture setup error.
        return match.group(1) if match else ''

    def copy_source(self, family, destination, *, trees=True):
        source = SOURCE_ROOT / FAMILIES[family][0]
        inventory = INVENTORIES[family]
        destination.mkdir(parents=True, exist_ok=True)
        for entry in inventory['inputs']:
            target = destination / entry['path']
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / entry['path'], target)
        if trees:
            for tree in inventory['trees']:
                target = destination / tree['path']
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(source / tree['path'], target, symlinks=True)
        return destination

    def shared_directory_owner(self):
        # Consume the actual core owner, including its selected directories,
        # native install policy and declarations. Synthesizing the three
        # previously missing manual parents here hid a real integration gap.
        source = (POLICY_ROOT / 'src/launchd/CMakeLists.txt').read_text()
        start = source.index('foreach(guest_directory IN ITEMS\n')
        end = source.index('endforeach()', start) + len('endforeach()')
        return source[start:end] + '\n'

    def body(self, *, families=None, complete=False, policy=True, no_executables=False,
             macho=True, vim_component='cli_python_common', modules=None, late=''):
        families = tuple(FAMILIES) if families is None else tuple(families)
        modules = ROOT / 'cmake' if modules is None else modules
        text = ('set(CMAKE_MODULE_PATH ' + literal(modules) + ' ' + literal(ROOT / 'cmake') + ')\n'
                'include(darling_resource_metadata)\ninclude(InstallSymlink)\n'
                'set(DARLING_BUILD_MACHO ' + ('TRUE' if macho else 'FALSE') + ')\n'
                'set(DARLING_NO_EXECUTABLES ' + ('TRUE' if no_executables else 'FALSE') + ')\n'
                'set(TARGET_i386 FALSE)\n'
                'file(MAKE_DIRECTORY "${CMAKE_BINARY_DIR}/fixture-modules")\n'
                'file(WRITE "${CMAKE_BINARY_DIR}/fixture-modules/darling_exe.cmake" "")\n'
                'file(WRITE "${CMAKE_BINARY_DIR}/fixture-modules/darling_static_lib.cmake" "")\n'
                'list(PREPEND CMAKE_MODULE_PATH "${CMAKE_BINARY_DIR}/fixture-modules")\n')
        for command in ('project', 'add_darling_executable', 'add_darling_library',
                        'add_darling_static_library', 'add_darling_object_library',
                        'add_darling_bundle', 'make_fat', 'target_link_libraries',
                        'target_compile_definitions', 'target_compile_options',
                        'target_link_options', 'target_include_directories', 'set_target_properties'):
            text += 'function(' + command + ')\nendfunction()\n'
        text += ('function(add_subdirectory directory)\n'
                 'if(CMAKE_CURRENT_SOURCE_DIR STREQUAL "${CMAKE_SOURCE_DIR}/src/external/groff" OR\n'
                 ' (CMAKE_CURRENT_SOURCE_DIR STREQUAL "${CMAKE_SOURCE_DIR}/src/external/vim" AND directory STREQUAL "src"))\n'
                 'return()\nendif()\n_add_subdirectory(${ARGV})\nendfunction()\n'
                 'function(install)\n'
                 'if(ARGV0 STREQUAL "TARGETS")\nreturn()\nendif()\n'
                 'if(CMAKE_CURRENT_SOURCE_DIR STREQUAL "${CMAKE_SOURCE_DIR}/src/external/zsh" AND ARGV0 STREQUAL "FILES")\nreturn()\nendif()\n'
                 'if(CMAKE_CURRENT_SOURCE_DIR STREQUAL "${CMAKE_SOURCE_DIR}/src/external/curl" AND ARGV0 STREQUAL "CODE")\nreturn()\nendif()\n'
                 # Private account/service files have a separate ownership
                 # contract. The three selected DIRECTORY clauses run intact.
                 'if(CMAKE_CURRENT_SOURCE_DIR STREQUAL "${CMAKE_SOURCE_DIR}/src/external/files" AND ARGV0 STREQUAL "DIRECTORY" AND ARGV1 STREQUAL "private")\nreturn()\nendif()\n'
                 '_install(${ARGV})\nendfunction()\n')
        # PCRE's library aliases belong to the suppressed native targets,
        # independently of its unchanged, explicitly listed manual installs.
        text += ('function(InstallSymlink)\n'
                 'if(CMAKE_CURRENT_SOURCE_DIR STREQUAL "${CMAKE_SOURCE_DIR}/src/external/pcre")\nreturn()\nendif()\n'
                 '_InstallSymlink(${ARGV})\nendfunction()\n')
        for name in PARENTS:
            text += ('install(DIRECTORY DESTINATION ' + literal('libexec/darling/' + name)
                     + ' COMPONENT core)\n' + declarations.call(declarations.record(name)))
        text += self.shared_directory_owner()
        selected_components = {'core'}
        for family in families:
            module, producer, component, unused = FAMILIES[family]
            if family == 'vim':
                component = vim_component
            selected_components.add(component)
            # A source archive is enough: the production checks use no Git.
            # Copy exactly bound trees and input files, preserving literal links.
            if macho:
                inventory = INVENTORIES[family]
                selected = [entry['path'] for entry in inventory['inputs']]
                if not (no_executables and family in ('libc-locales', 'file-magic')):
                    selected += [tree['path'] for tree in inventory['trees']]
                for path in selected:
                    parent = Path(path).parent.as_posix()
                    destination = '${CMAKE_SOURCE_DIR}/src/external/' + module + '/' + parent
                    text += ('file(MAKE_DIRECTORY "' + destination + '")\nfile(COPY '
                             + literal(SOURCE_ROOT / module / path) + ' DESTINATION "' + destination + '")\n')
            text += 'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME ' + literal(component) + ')\n'
            if policy:
                text += self.hook(family)
            if macho:
                text += 'add_subdirectory(src/external/' + producer + ' selected-' + family + ')\n'
        text += late
        if complete:
            text += 'include(darling_complete_image)\ndarling_install_guest_metadata_declarations()\nset(catalogs_complete TRUE)\n'
            for component in sorted(selected_components):
                text += ('if(NOT EXISTS "${CMAKE_BINARY_DIR}/guest-metadata/' + component + '.json")\n'
                         'set(catalogs_complete FALSE)\nendif()\n')
            text += ('if(catalogs_complete)\ndarling_generate_guest_image_declarations(ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755 '
                     + ' '.join('COMPONENT ' + component for component in sorted(selected_components))
                     + ')\ndarling_install_guest_metadata_payloads()\nendif()\n')
        return text

    def configure(self, **options):
        project = self.fixture.configure(self.body(**options), minimum='3.14', finalize=not options.get('complete', False))
        if options.get('macho', True) and 'certificate-resources' in options.get('families', FAMILIES):
            result = self.fixture.command(declarations.CMAKE, '--build', project.build,
                                          '--target', 'build-security-certificates', '--parallel', '2')
            self.assertEqual(result.returncode, 0, result.stdout)
        return project

    def records(self, destination):
        directory = destination / 'share/darling/guest-metadata'
        output = {}
        for path in directory.glob('*.json'):
            output.update(self.fixture.catalog(destination, path.stem, installed=True))
        return output

    def stage(self, destination, name):
        directory = self.fixture.root / name
        directory.mkdir(mode=0o700)
        shutil.copytree(destination / 'libexec/darling', directory / 'tree', symlinks=True)
        shutil.copytree(destination / 'share/darling/guest-metadata', directory / 'metadata', symlinks=True)
        (directory / 'tree').chmod(0o700)
        (directory / 'metadata').chmod(0o700)
        return directory

    def test_actual_producers_keep_native_outputs_and_complete_6868_entries(self):
        self.assertNotEqual(os.geteuid(), 0, 'use an ordinary native installer for this control')
        baseline = self.configure(policy=False)
        previous = self.fixture.install(baseline)
        native = native_snapshot(previous / 'libexec/darling')
        expected = {name: dict(path=name, type='directory') for name in ALL_PARENTS}
        components = {name: 'core' for name in ALL_PARENTS}
        for family, inventory in INVENTORIES.items():
            self.assertEqual(len(inventory['outputs']), FAMILIES[family][3])
            expected.update((entry['path'], entry) for entry in inventory['outputs'])
            components.update((entry['path'], FAMILIES[family][2]) for entry in inventory['outputs'])
        self.assertEqual(len(expected), 6868)
        self.assertEqual(set(native), set(expected), 'the unchanged producer namespace differs from the authored family')
        project = self.configure(complete=True)
        for component in (None, 'core', 'system', 'cli_python_common', 'cli', 'unrelated'):
            with self.subTest(component=component):
                destination = self.fixture.install(project, component)
                observed = self.records(destination)
                selected = {name for name, owner in components.items() if component is None or owner == component}
                missing = selected - set(observed)
                self.assertEqual(len(missing), 0, 'missing %d authored paths; examples: %r' % (len(missing), sorted(missing)[:8]))
                self.assertEqual(set(observed), selected)
                lower = destination / 'libexec/darling'
                for name in selected:
                    entry, planned, item = observed[name], expected[name], lower / name
                    self.assertEqual((entry['uid'], entry['gid']), (0, 0))
                    self.assertEqual(entry['type'], planned['type'])
                    mode = '0777' if entry['type'] == 'symlink' else '0755' if entry['type'] == 'directory' or name in EXECUTABLES else '0644'
                    mode = planned.get('mode', mode)
                    self.assertEqual(entry['mode'], mode, name)
                    self.assertEqual((item.lstat().st_uid, item.lstat().st_gid), (os.getuid(), os.getgid()))
                    if entry['type'] == 'symlink':
                        self.assertEqual(os.readlink(item), planned['target'])
                if component is None:
                    self.assertEqual(native_snapshot(lower), native)
                    plan = project.build / 'guest-image/declarations.json'
                    completed = self.stage(destination, 'completed')
                    receipt = envelope.complete(completed, plan, 'a' * 32)
                    self.assertEqual(receipt['entry_count'], 6868)
                    for flag in envelope.contract.FALSE_QUALIFICATIONS:
                        self.assertIs(receipt[flag], False)
                    for kind in ('extra', 'bytes', 'link'):
                        damaged = self.stage(destination, kind)
                        if kind == 'extra':
                            (damaged / 'tree/usr/share/vim/unlisted').write_bytes(b'unknown')
                        elif kind == 'bytes':
                            (damaged / 'tree/usr/share/vim/vimrc').write_bytes(b'changed')
                        else:
                            link = next(entry for entry in INVENTORIES['libc-locales']['outputs'] if entry['type'] == 'symlink')
                            item = damaged / 'tree' / link['path']
                            item.unlink(); item.symlink_to('./' + link['target'])
                        reason = {'extra': 'exactly covered', 'bytes': 'content binding',
                                  'link': 'symlink text'}[kind]
                        with self.assertRaisesRegex(envelope.EnvelopeError, reason):
                            envelope.complete(damaged, plan, 'b' * 32)
                        self.assertFalse((damaged / 'image.json').exists())
                else:
                    self.assertFalse((destination / 'share/darling/guest-metadata/generation.manifest').exists())

    def test_vim_caller_component_and_disabled_family_selection(self):
        alternate = self.configure(families=('vim',), vim_component='caller_component')
        destination = self.fixture.install(alternate, 'caller_component')
        self.assertEqual(len(self.fixture.catalog(destination, 'caller_component', installed=True)), 2017)
        self.assertFalse((destination / 'share/darling/guest-metadata/cli.json').exists())
        no_exec = self.configure(families=('libc-locales', 'file-magic', 'curl-manuals'), no_executables=True)
        destination = self.fixture.install(no_exec)
        self.assertEqual(set(self.records(destination)), set(ALL_PARENTS) | {entry['path'] for entry in INVENTORIES['curl-manuals']['outputs']})
        self.assertFalse((destination / 'libexec/darling/usr/share/locale').exists())
        self.assertFalse((destination / 'libexec/darling/usr/share/file').exists())
        disabled = self.configure(macho=False)
        self.assertEqual(set(self.records(self.fixture.install(disabled))), set(ALL_PARENTS))
        self.assertFalse((disabled.source / 'src/external').exists())

    def test_explicit_script_policy_is_independent_of_native_permissions(self):
        project = self.configure(families=('groff-static', 'zsh-shared'))
        script = project.source / 'src/external/groff/gen/usr/bin/nroff'
        function = project.source / 'src/external/zsh/gen/install-this/usr/share/zsh/5.7.1/functions/_sudo'
        script.chmod(0o600)
        function.chmod(0o700)
        destination = self.fixture.install(project)
        records = self.records(destination)
        self.assertEqual(records['usr/bin/nroff']['mode'], '0755')
        self.assertEqual(stat.S_IMODE((destination / 'libexec/darling/usr/bin/nroff').stat().st_mode), 0o600)
        self.assertEqual(records['usr/share/zsh/5.7.1/functions/_sudo']['mode'], '0644')
        self.assertEqual(stat.S_IMODE((destination / 'libexec/darling/usr/share/zsh/5.7.1/functions/_sudo').stat().st_mode), 0o644)
        actual_scripts = {name for name, entry in records.items() if entry['type'] == 'file' and entry['mode'] == '0755'}
        self.assertEqual(actual_scripts, EXECUTABLES)

    def test_pcre_explicit_manuals_keep_cli_selection_without_executables(self):
        expected = {entry['path'] for entry in INVENTORIES['pcre-manuals']['outputs']}
        self.assertEqual(len(expected), 51)
        self.assertEqual(sum(name.startswith('usr/share/man/man1/') for name in expected), 3)
        for no_executables in (False, True):
            with self.subTest(no_executables=no_executables):
                project = self.configure(families=('pcre-manuals',), no_executables=no_executables)
                # The producer lists FILES explicitly: an adjacent unlisted
                # manual must acquire neither installation nor guest policy.
                docs = project.source / 'src/external/pcre/pcre/doc'
                (docs / 'unlisted.3').write_bytes(b'not a selected manual')
                (docs / 'pcre.3').chmod(0o600)
                destination = self.fixture.install(project, 'cli')
                records = self.records(destination)
                self.assertEqual(set(records), expected)
                for name, entry in records.items():
                    self.assertEqual((entry['type'], entry['uid'], entry['gid'], entry['mode']),
                                     ('file', 0, 0, '0644'))
                    self.assertEqual(stat.S_IMODE((destination / 'libexec/darling' / name).stat().st_mode), 0o644)
                self.assertFalse((destination / 'libexec/darling/usr/share/man/man3/unlisted.3').exists())
                core = self.fixture.install(project, 'core')
                self.assertEqual(set(self.records(core)), set(ALL_PARENTS))
                self.assertFalse((core / 'libexec/darling/usr/share/man/man3/pcre.3').exists())

    def test_pcre_selected_manual_changes_refuse_before_copy(self):
        project = self.configure(families=('pcre-manuals',))
        manual = project.source / 'src/external/pcre/pcre/doc/pcre.3'
        original = manual.read_bytes()
        for kind in ('bytes', 'missing', 'symlink'):
            with self.subTest(kind=kind):
                if manual.is_symlink() or manual.exists():
                    manual.unlink()
                if kind == 'bytes':
                    manual.write_bytes(original + b'changed after configuration')
                elif kind == 'symlink':
                    manual.symlink_to('../LICENCE')
                destination = self.fixture.root / ('pcre-refused-' + kind)
                result = self.fixture.command(declarations.CMAKE, '-DCOMPONENT=cli', '-P',
                                              project.build / 'cmake_install.cmake',
                                              env={'DESTDIR': str(destination)})
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('Resource source inventory:', result.stdout)
                self.assertFalse((destination / project.prefix.relative_to('/') /
                                  'libexec/darling/usr/share/man/man3/pcre.3').exists())
                core = self.fixture.install(project, 'core')
                self.assertEqual(set(self.records(core)), set(ALL_PARENTS))
                if manual.is_symlink() or manual.exists():
                    manual.unlink()
                manual.write_bytes(original)

    def test_system_resources_preserve_native_outputs_and_restrictive_template_policy(self):
        self.assertNotEqual(os.geteuid(), 0, 'use an ordinary native installer for this control')
        inventory = INVENTORIES['system-resources']
        expected = {entry['path'] for entry in inventory['outputs']}
        self.assertEqual(len(expected), 305)
        baseline = self.configure(families=('system-resources',), policy=False)
        native = native_snapshot(self.fixture.install(baseline) / 'libexec/darling')
        self.assertEqual(set(native), expected | set(ALL_PARENTS))
        defaults = 'System/Library/DirectoryServices/DefaultLocalDB/Default'
        for no_executables in (False, True):
            with self.subTest(no_executables=no_executables):
                project = self.configure(families=('system-resources',), no_executables=no_executables)
                # Native mode observations cannot grant guest permissions.
                source = project.source / 'src/external/files'
                (source / defaults).chmod(0o777)
                (source / defaults / 'users/root.plist').chmod(0o755)
                full = self.fixture.install(project)
                records = self.records(full)
                missing = expected - set(records)
                self.assertEqual(len(missing), 0, 'missing %d authored system resource paths' % len(missing))
                self.assertEqual(set(records), expected | set(ALL_PARENTS))
                self.assertEqual(native_snapshot(full / 'libexec/darling'), native)
                selected = self.fixture.install(project, 'system')
                records = self.records(selected)
                self.assertEqual(set(records), expected)
                self.assertEqual(sum(entry['type'] == 'file' for entry in records.values()), 292)
                self.assertEqual(sum(entry['type'] == 'directory' for entry in records.values()), 13)
                modes = {mode: sum(entry['mode'] == mode for entry in records.values())
                         for mode in ('0600', '0700', '0644', '0755')}
                self.assertEqual(modes, {'0600': 258, '0700': 6, '0644': 34, '0755': 7})
                self.assertEqual(records[defaults]['mode'], '0700')
                self.assertEqual(records[defaults + '/users/root.plist']['mode'], '0600')
                for name, entry in records.items():
                    self.assertEqual((entry['uid'], entry['gid']), (0, 0))
                    item = selected / 'libexec/darling' / name
                    self.assertEqual((item.stat().st_uid, item.stat().st_gid), (os.getuid(), os.getgid()))
                self.assertFalse((selected / 'libexec/darling/private').exists())
                for name in inventory['excluded_sources']:
                    self.assertFalse((selected / 'libexec/darling' / name).exists())
                core = self.fixture.install(project, 'core')
                self.assertEqual(set(self.records(core)), set(ALL_PARENTS))
                self.assertFalse((core / 'libexec/darling' / defaults).exists())

    def test_system_resource_changes_refuse_before_selected_copy(self):
        project = self.configure(families=('system-resources',))
        source = project.source / 'src/external/files'
        selected = source / 'System/Library/DirectoryServices/DefaultLocalDB/Default/users/root.plist'
        for kind in ('bytes', 'missing', 'symlink', 'new-name', 'policy-input'):
            with self.subTest(kind=kind):
                item = source / 'hierarchy.osx' if kind == 'policy-input' else selected
                original = item.read_bytes()
                extra = selected.with_name('new-unlisted.plist')
                try:
                    if kind in ('bytes', 'policy-input'):
                        item.write_bytes(original + b'changed after configuration')
                    elif kind in ('missing', 'symlink'):
                        item.unlink()
                        if kind == 'symlink':
                            item.symlink_to('nobody.plist')
                    else:
                        extra.write_bytes(b'not authored')
                    destination = self.fixture.root / ('system-refused-' + kind)
                    result = self.fixture.command(declarations.CMAKE, '-DCOMPONENT=system', '-P',
                                                  project.build / 'cmake_install.cmake',
                                                  env={'DESTDIR': str(destination)})
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn('Resource source inventory:', result.stdout)
                    self.assertFalse((destination / project.prefix.relative_to('/') / 'libexec/darling/Library').exists())
                    core = self.fixture.install(project, 'core')
                    self.assertEqual(set(self.records(core)), set(ALL_PARENTS))
                finally:
                    if item.exists() or item.is_symlink():
                        item.unlink()
                    item.write_bytes(original)
                    if extra.exists():
                        extra.unlink()

    def test_system_resource_mode_and_copy_policy_cannot_broaden(self):
        path = self.fixture.root / 'system-policy.json'
        defaults = 'System/Library/DirectoryServices/DefaultLocalDB/Default'
        for name, mode in ((defaults, None), (defaults, '0755'),
                           (defaults + '/users/root.plist', None),
                           (defaults + '/users/root.plist', '0644'),
                           ('usr/share/dict/web2', '0600')):
            with self.subTest(path=name, mode=mode):
                inventory = copy.deepcopy(INVENTORIES['system-resources'])
                entry = next(item for item in inventory['outputs'] if item['path'] == name)
                if mode is None:
                    entry.pop('mode')
                else:
                    entry['mode'] = mode
                path.write_text(json.dumps(inventory))
                with self.assertRaisesRegex(verifier.InvalidSource, 'mode policy'):
                    verifier.load_inventory(path, 'system-resources')
        inventory = copy.deepcopy(INVENTORIES['system-resources'])
        entry = next(item for item in inventory['outputs'] if item['path'] == 'usr/share/dict/web2')
        entry['path'] = 'usr/share/dict/unlisted'
        path.write_text(json.dumps(inventory))
        with self.assertRaisesRegex(verifier.InvalidSource, 'copy mapping'):
            verifier.load_inventory(path, 'system-resources')

    def test_certificate_resources_keep_native_outputs_components_and_policy(self):
        self.assertNotEqual(os.geteuid(), 0, 'use an ordinary native installer for this control')
        expected = {entry['path'] for entry in INVENTORIES['certificate-resources']['outputs']}
        baseline = self.configure(families=('certificate-resources',), policy=False)
        native = native_snapshot(self.fixture.install(baseline) / 'libexec/darling')
        self.assertEqual(len(expected), 310)
        self.assertEqual(set(native), expected | set(ALL_PARENTS))
        for no_executables in (False, True):
            with self.subTest(no_executables=no_executables):
                project = self.configure(families=('certificate-resources',), no_executables=no_executables)
                source = project.source / 'src/external/openssl_certificates'
                next((source / 'certs').iterdir()).chmod(0o600)
                (project.build / 'certs/Certificates.bundle/Contents/Resources').chmod(0o777)
                full = self.fixture.install(project)
                self.assertEqual(native_snapshot(full / 'libexec/darling'), native)
                selected = self.fixture.install(project, 'system')
                records = self.records(selected)
                self.assertEqual(set(records), expected)
                self.assertEqual({kind: sum(entry['type'] == kind for entry in records.values())
                                  for kind in ('file', 'directory', 'symlink')},
                                 {'file': 157, 'directory': 6, 'symlink': 147})
                for name, entry in records.items():
                    self.assertEqual((entry['uid'], entry['gid']), (0, 0))
                    self.assertEqual(entry['mode'], verifier.POLICY[entry['type']]['mode'])
                    value = (selected / 'libexec/darling' / name).lstat()
                    self.assertEqual((value.st_uid, value.st_gid), (os.getuid(), os.getgid()))
                core = self.fixture.install(project, 'core')
                self.assertEqual(set(self.records(core)), set(ALL_PARENTS))
                self.assertFalse((core / 'libexec/darling/System/Library/OpenSSL').exists())

    def test_certificate_source_changes_refuse_before_selected_copy(self):
        project = self.configure(families=('certificate-resources',))
        source = project.source / 'src/external/openssl_certificates'
        selected = source / 'certs/isrgrootx1.crt'
        for kind in ('bytes', 'missing', 'symlink', 'new-name', 'generator'):
            with self.subTest(kind=kind):
                item = source / 'scripts/generate-ca-bundle.py' if kind == 'generator' else selected
                original = item.read_bytes()
                mode = stat.S_IMODE(item.stat().st_mode)
                extra = selected.with_name('unlisted.crt')
                try:
                    if kind in ('bytes', 'generator'):
                        item.write_bytes(original + b'changed after configuration')
                    elif kind in ('missing', 'symlink'):
                        item.unlink()
                        if kind == 'symlink':
                            item.symlink_to('ISRG Root X2.crt')
                    else:
                        extra.write_bytes(original)
                    destination = self.fixture.root / ('cert-source-refused-' + kind)
                    result = self.fixture.command(declarations.CMAKE, '-DCOMPONENT=system', '-P',
                                                  project.build / 'cmake_install.cmake',
                                                  env={'DESTDIR': str(destination)})
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn('Resource source inventory:', result.stdout)
                    self.assertFalse((destination / project.prefix.relative_to('/') / 'libexec/darling/System/Library/OpenSSL').exists())
                    core = self.fixture.install(project, 'core')
                    self.assertEqual(set(self.records(core)), set(ALL_PARENTS))
                finally:
                    if item.exists() or item.is_symlink():
                        item.unlink()
                    item.write_bytes(original)
                    item.chmod(mode)
                    if extra.exists():
                        extra.unlink()

    def test_certificate_generated_membership_kind_and_copies_are_checked(self):
        project = self.configure(families=('certificate-resources',))
        generated = project.build / 'certs'
        original = native_snapshot(generated)
        alias = next(path for path in generated.iterdir() if path.is_symlink())
        copied = generated / 'Certificates.bundle/Contents/Info.plist'
        table = generated / 'Certificates.bundle/Contents/Resources/certsTable.data'
        resources = table.parent
        for kind in ('extra', 'missing', 'alias', 'copy', 'file-kind', 'directory-kind'):
            with self.subTest(kind=kind):
                item = (alias if kind == 'alias' else copied if kind in ('copy', 'missing')
                        else table if kind == 'file-kind' else resources)
                extra = generated / 'unlisted.data'
                saved = self.fixture.root / ('saved-' + kind)
                item.rename(saved)
                try:
                    if kind == 'extra':
                        saved.rename(item)
                        extra.write_bytes(b'undeclared output')
                    elif kind == 'alias':
                        item.symlink_to('./' + os.readlink(saved))
                    elif kind == 'copy':
                        item.write_bytes(saved.read_bytes() + b'changed output')
                    elif kind in ('file-kind', 'directory-kind'):
                        item.symlink_to(saved)
                    destination = self.fixture.root / ('cert-generated-refused-' + kind)
                    result = self.fixture.command(declarations.CMAKE, '-DCOMPONENT=system', '-P',
                                                  project.build / 'cmake_install.cmake',
                                                  env={'DESTDIR': str(destination)})
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn('Resource source inventory:', result.stdout)
                    self.assertFalse((destination / project.prefix.relative_to('/') / 'libexec/darling/System/Library/OpenSSL').exists())
                    core = self.fixture.install(project, 'core')
                    self.assertEqual(set(self.records(core)), set(ALL_PARENTS))
                finally:
                    if saved.exists() or saved.is_symlink():
                        if item.exists() or item.is_symlink():
                            item.unlink()
                        saved.rename(item)
                    if extra.exists():
                        extra.unlink()
                self.assertEqual(native_snapshot(generated), original)

    def test_certificate_mappings_cannot_change_or_add_generated_outputs(self):
        path = self.fixture.root / 'certificate-policy.json'
        for kind in ('alias-target', 'alias-source', 'copy-name', 'generated-name',
                     'generated-source', 'missing', 'permission'):
            with self.subTest(kind=kind):
                inventory = copy.deepcopy(INVENTORIES['certificate-resources'])
                if kind.startswith('alias'):
                    aliases = [entry for entry in inventory['outputs'] if entry.get('alias')]
                    if kind == 'alias-target':
                        aliases[0]['target'] = './' + aliases[0]['target']
                    else:
                        aliases[0]['source'] = aliases[1]['source']
                elif kind.startswith('generated'):
                    entry = next(entry for entry in inventory['outputs'] if entry.get('generated'))
                    entry['path' if kind == 'generated-name' else 'source'] = (
                        verifier.CERTIFICATE_RESOURCES + '/unlisted.data' if kind == 'generated-name'
                        else 'CMakeLists.txt')
                elif kind == 'copy-name':
                    entry = next(entry for entry in inventory['outputs'] if entry['type'] == 'file' and not entry.get('generated'))
                    entry['path'] += '.unlisted'
                elif kind == 'missing':
                    inventory['outputs'].pop()
                else:
                    inventory['policy']['file']['mode'] = '0666'
                path.write_text(json.dumps(inventory))
                with self.assertRaises(verifier.InvalidSource):
                    verifier.load_inventory(path, 'certificate-resources')
        inventory = copy.deepcopy(INVENTORIES['certificate-resources'])
        alias = next(entry for entry in inventory['outputs'] if entry.get('alias'))
        alias['path'] = verifier.CERTIFICATE_DIRECTORY + '/00000000.0'
        path.write_text(json.dumps(inventory))
        value, sources, trees = verifier.load_inventory(path, 'certificate-resources')
        with self.assertRaisesRegex(verifier.InvalidSource, 'subject hash aliases'):
            verifier.verify(SOURCE_ROOT / 'openssl_certificates', value, sources, trees)

    def test_install_rechecks_selected_source_before_copy_and_ignores_unselected_family(self):
        project = self.configure(families=('vim', 'libc-locales'))
        item = project.source / 'src/external/vim/local/vimrc'
        original = item.read_bytes()
        for kind in ('bytes', 'link', 'missing'):
            with self.subTest(kind=kind):
                if item.exists() or item.is_symlink():
                    item.unlink()
                if kind == 'bytes':
                    item.write_bytes(original + b'changed after configure')
                elif kind == 'link':
                    item.symlink_to('../LICENSE')
                directory = self.fixture.root / ('refused-' + kind)
                result = self.fixture.command(declarations.CMAKE, '-DCOMPONENT=cli_python_common', '-P', project.build / 'cmake_install.cmake', env={'DESTDIR': str(directory)})
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('Resource source inventory:', result.stdout)
                self.assertFalse((directory / project.prefix.relative_to('/') / 'libexec/darling/usr/share/vim').exists())
                # The selected core family must not read broken Vim inputs.
                destination = self.fixture.install(project, 'core')
                self.assertEqual(len(self.records(destination)), len(ALL_PARENTS) + 1683)
        item.write_bytes(original)

    def test_changed_inventory_or_verifier_refuses_selected_install(self):
        modules = self.fixture.root / 'copied-modules'
        modules.mkdir()
        for name in ('darling_resource_metadata.cmake', 'verify-resource-source.py'):
            shutil.copy2(ROOT / 'cmake' / name, modules / name)
        shutil.copytree(ROOT / 'cmake/resource-source-inventories', modules / 'resource-source-inventories')
        project = self.configure(families=('curl-manuals',), modules=modules)
        for path in (modules / 'verify-resource-source.py', modules / 'resource-source-inventories/curl-manuals.json'):
            original = path.read_bytes()
            path.write_bytes(original + b'\n')
            result = self.fixture.command(declarations.CMAKE, '-DCOMPONENT=cli', '-P', project.build / 'cmake_install.cmake', env={'DESTDIR': str(self.fixture.root / 'refused-tools')})
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Resource source inventory: configured', result.stdout)
            path.write_bytes(original)

    def verify_source(self, family, source):
        inventory, sources, trees = verifier.load_inventory(ROOT / 'cmake/resource-source-inventories' / (family + '.json'), family)
        verifier.verify(source, inventory, sources, trees)

    def test_source_membership_content_kind_and_literal_links_are_bound(self):
        source = self.copy_source('libc-locales', self.fixture.root / 'locale-source')
        self.verify_source('libc-locales', source)
        tree = INVENTORIES['libc-locales']['trees'][0]
        base = source / tree['path']
        regular = next(base / entry['path'] for entry in tree['entries'] if entry['type'] == 'file')
        symlink = next(base / entry['path'] for entry in tree['entries'] if entry['type'] == 'symlink')
        original = regular.read_bytes()
        mode = stat.S_IMODE(regular.stat().st_mode)
        regular.chmod(0o600)
        self.verify_source('libc-locales', source)
        regular.chmod(mode)
        for kind in ('unknown', 'missing', 'bytes', 'symlink', 'directory', 'rename'):
            with self.subTest(kind=kind):
                extra = base / 'unknown-input'
                moved = base / 'renamed-input'
                if kind == 'unknown':
                    extra.write_bytes(b'unknown')
                elif kind == 'missing':
                    regular.unlink()
                elif kind == 'bytes':
                    regular.write_bytes(original + b'changed')
                elif kind == 'symlink':
                    regular.unlink(); regular.symlink_to('../unlisted')
                elif kind == 'directory':
                    regular.unlink(); regular.mkdir()
                else:
                    regular.rename(moved)
                with self.assertRaises((verifier.InvalidSource, OSError)):
                    self.verify_source('libc-locales', source)
                if extra.exists(): extra.unlink()
                if moved.exists(): moved.unlink()
                if regular.is_symlink() or regular.is_file(): regular.unlink()
                if regular.is_dir(): regular.rmdir()
                regular.write_bytes(original); regular.chmod(mode)
        target = os.readlink(symlink)
        symlink.unlink(); symlink.symlink_to('./' + target)
        with self.assertRaisesRegex(verifier.InvalidSource, 'literal source link'):
            self.verify_source('libc-locales', source)
        symlink.unlink(); symlink.symlink_to(target)
        parent = base / next(entry['path'] for entry in tree['entries'] if entry['type'] == 'directory' and entry['path'])
        saved = parent.with_name(parent.name + '-saved')
        parent.rename(saved); parent.symlink_to(saved.name, target_is_directory=True)
        with self.assertRaises((verifier.InvalidSource, OSError)):
            self.verify_source('libc-locales', source)

    def test_bound_producer_and_generated_aliases_cannot_drift(self):
        source = self.copy_source('zsh-shared', self.fixture.root / 'zsh-source')
        producer = source / 'CMakeLists.txt'
        original = producer.read_bytes()
        producer.write_bytes(original + b'\n# changed producer\n')
        with self.assertRaises(verifier.InvalidSource):
            self.verify_source('zsh-shared', source)
        producer.write_bytes(original)
        inventory = copy.deepcopy(INVENTORIES['zsh-shared'])
        entry = next(row for row in inventory['outputs'] if row.get('alias'))
        entry['target'] = './' + entry['target']
        path = self.fixture.root / 'aliases.json'
        path.write_text(json.dumps(inventory))
        value, sources, trees = verifier.load_inventory(path, 'zsh-shared')
        with self.assertRaisesRegex(verifier.InvalidSource, 'authored aliases differ'):
            verifier.verify(source, value, sources, trees)

    def test_malformed_inventory_and_finite_bounds_refuse(self):
        path = self.fixture.root / 'invalid.json'
        cases = []
        value = copy.deepcopy(INVENTORIES['libc-locales']); value['unexpected'] = True; cases.append(value)
        value = copy.deepcopy(INVENTORIES['libc-locales']); value['outputs'].append(value['outputs'][0]); cases.append(value)
        value = copy.deepcopy(INVENTORIES['libc-locales']); value['inputs'].append(value['inputs'][0]); cases.append(value)
        value = copy.deepcopy(INVENTORIES['libc-locales']); value['trees'][0]['git_tree'] = 'a' * 40; cases.append(value)
        value = copy.deepcopy(INVENTORIES['libc-locales']); value['outputs'].pop(); cases.append(value)
        value = copy.deepcopy(INVENTORIES['libc-locales']); value['policy']['file']['uid'] = True; cases.append(value)
        value = copy.deepcopy(INVENTORIES['libc-locales']); value['outputs'] = [value['outputs'][0]] * 4097; cases.append(value)
        value = copy.deepcopy(INVENTORIES['libc-locales']); value['inputs'][0]['size'] = 8 * 1024 * 1024 + 1; cases.append(value)
        value = copy.deepcopy(INVENTORIES['libc-locales']); value['outputs'][0]['path'] = '../escape'; cases.append(value)
        for index, value in enumerate(cases):
            with self.subTest(case=index):
                path.write_text(json.dumps(value))
                with self.assertRaises(verifier.InvalidSource):
                    verifier.load_inventory(path, 'libc-locales')
        path.write_text('{"format":1,"format":1}')
        with self.assertRaisesRegex(verifier.InvalidSource, 'duplicate inventory field'):
            verifier.load_inventory(path, 'libc-locales')
        path.write_bytes(b' ' * (2 * 1024 * 1024 + 1))
        with self.assertRaisesRegex(verifier.InvalidSource, 'bounded regular'):
            verifier.load_inventory(path, 'libc-locales')
        for mode in ('0644', '4755', None):
            value = copy.deepcopy(INVENTORIES['groff-static'])
            script = next(entry for entry in value['outputs'] if entry['path'] == 'usr/bin/nroff')
            if mode is None:
                script.pop('mode')
            else:
                script['mode'] = mode
            path.write_text(json.dumps(value))
            with self.assertRaisesRegex(verifier.InvalidSource, 'mode policy'):
                verifier.load_inventory(path, 'groff-static')

    def test_duplicate_hooks_and_invalid_components_refuse(self):
        duplicate = self.body(families=('curl-manuals',), late=self.hook('curl-manuals'))
        self.fixture.configure(duplicate, expect=False, minimum='3.14')
        for component in ('', '../core', 'bad;component', 'x' * 129):
            body = ('set(CMAKE_MODULE_PATH ' + literal(ROOT / 'cmake') + ')\ninclude(darling_resource_metadata)\n'
                    'darling_declare_guest_resource_metadata(FAMILY vim COMPONENT ' + literal(component) + ')\n')
            self.fixture.configure(body, expect=False, minimum='3.14', error_prefix='Resource source inventory:')


if __name__ == '__main__':
    # Importing reusable fixtures must not collect their historical test suite.
    unittest.main(defaultTest='ResourceMetadata')
