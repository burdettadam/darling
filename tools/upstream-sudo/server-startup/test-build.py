#!/usr/bin/env python3
"""Source/build refusal controls and a small CMake scope model, not Server proof."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('server_startup_build', HERE / 'build.py')
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


def git(path, *arguments):
    return subprocess.check_output(['git', '-C', str(path), *arguments], stderr=subprocess.PIPE).decode().strip()


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


class SourceClosure(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / 'checkout'
        for relative in reversed(build.SOURCE_REPOSITORIES):
            repository = self.root / relative
            repository.mkdir(parents=True, exist_ok=True)
            git(repository, 'init', '-q')
            git(repository, 'config', 'user.name', 'Native closure test')
            git(repository, 'config', 'user.email', 'closure-test@example.invalid')
            # Root XNU is a source/header provider with a Makefile, not a
            # CMake project. Do not let synthetic fixtures hide that boundary.
            marker = 'Makefile' if relative == 'src/external/xnu' else 'CMakeLists.txt'
            write(repository / marker, '# source-inventory fixture only\n')
            if relative == 'src/external/darlingserver':
                for source in ('src/server.cpp', 'src/process.cpp', 'src/thread.cpp', 'duct-tape/src/init.c',
                               'tests/host/server_startup_test.cpp'):
                    write(repository / source, '// inventory fixture\n')
            if relative == 'src/external/xnu':
                write(repository / 'osfmk/mach/message.h', '// pinned public-header fixture\n')
                write(repository / 'darling/src/libsystem_kernel/emulation/include/common/base.h',
                      '// pinned adapter-header fixture\n')
            if relative:
                git(repository, 'add', '.')
                git(repository, 'commit', '-qm', 'source fixture')
        sdk = self.root / build.SDK_INCLUDE / 'mach/message.h'
        sdk.parent.mkdir(parents=True)
        sdk.symlink_to(os.path.relpath(self.root / 'src/external/xnu/osfmk/mach/message.h', sdk.parent))
        for relative in build.SOURCE_REPOSITORIES[1:]:
            commit = git(self.root / relative, 'rev-parse', 'HEAD')
            git(self.root, 'update-index', '--add', '--cacheinfo', '160000,' + commit + ',' + relative)
        git(self.root, 'add', 'CMakeLists.txt', 'Developer')
        git(self.root, 'commit', '-qm', 'root fixture with exact native header gitlinks')

    def dependencies(self, additional=''):
        directory = Path(self.temporary.name) / 'build'
        directory.mkdir(exist_ok=True)
        server = self.root / 'src/external/darlingserver'
        names = [str(server / path) for path in ('src/server.cpp', 'src/process.cpp', 'src/thread.cpp', 'duct-tape/src/init.c')]
        names.append(str(self.root / build.SDK_INCLUDE / 'mach/message.h'))
        if additional:
            names.append(str(additional))
        write(directory / 'actual.o.d', 'actual.o: ' + ' \\\n '.join(names) + '\n')
        return directory

    def test_exact_gitlinks_and_resolved_header_bound(self):
        sources = build.source_inventory(self.root)
        result = build.dependency_inventory(self.root, self.dependencies(), sources)
        self.assertIn('src/external/xnu/osfmk/mach/message.h', result['compiled_project_inputs'])
        self.assertEqual(result['compiled_project_inputs']['src/external/xnu/osfmk/mach/message.h'],
                         sources['files']['src/external/xnu/osfmk/mach/message.h'])
        self.assertEqual(sources['files'][build.SDK_INCLUDE + 'mach/message.h']['kind'], 'symlink')
        self.assertEqual(len(sources['repositories']), len(build.SOURCE_REPOSITORIES))

    def test_header_only_repository_needs_no_cmake_project(self):
        self.assertFalse((self.root / 'src/external/xnu/CMakeLists.txt').exists())
        sources = build.source_inventory(self.root)
        self.assertIn('src/external/xnu/Makefile', sources['files'])
        self.assertEqual(sources['repositories']['src/external/xnu']['commit'],
                         git(self.root / 'src/external/xnu', 'rev-parse', 'HEAD'))

    def test_adapter_include_mapping_retains_exact_project_input(self):
        directory = self.dependencies()
        link = directory / build.ADAPTER_INCLUDE_LINK
        link.parent.mkdir(parents=True)
        link.symlink_to(self.root / build.ADAPTER_SOURCE_INCLUDE)
        sources = build.source_inventory(self.root)
        result = build.dependency_inventory(self.root, self.dependencies(link / 'common/base.h'), sources)
        key = build.ADAPTER_SOURCE_INCLUDE + '/common/base.h'
        self.assertEqual(result['compiled_project_inputs'][key], sources['files'][key])
        self.assertNotIn(build.ADAPTER_INCLUDE_LINK + '/common/base.h', result['generated_inputs'])

    def test_adapter_mapping_cannot_admit_another_tree_or_untracked_header(self):
        directory = self.dependencies()
        link = directory / build.ADAPTER_INCLUDE_LINK
        link.parent.mkdir(parents=True)
        sources = build.source_inventory(self.root)
        link.symlink_to(self.root / 'src/external/xnu/osfmk/mach')
        with self.assertRaisesRegex(RuntimeError, 'approved adapter mapping'):
            build.dependency_inventory(self.root, self.dependencies(link / 'message.h'), sources)
        link.unlink()
        link.symlink_to(self.root / build.ADAPTER_SOURCE_INCLUDE)
        write(self.root / build.ADAPTER_SOURCE_INCLUDE / 'untracked.h', '// not in the selected tree\n')
        with self.assertRaisesRegex(RuntimeError, 'outside bound source closure'):
            build.dependency_inventory(self.root, self.dependencies(link / 'untracked.h'), sources)

    def test_dirty_compiler_source_refused(self):
        write(self.root / 'src/external/darlingserver/src/server.cpp', '// changed\n')
        with self.assertRaisesRegex(RuntimeError, 'dirty'):
            build.source_inventory(self.root)

    def test_moved_header_gitlink_refused(self):
        repository = self.root / 'src/external/xnu'
        write(repository / 'extra.h', '// changed commit\n')
        git(repository, 'add', 'extra.h'); git(repository, 'commit', '-qm', 'changed source')
        with self.assertRaisesRegex(RuntimeError, 'dirty|gitlink'):
            build.source_inventory(self.root)

    def test_untracked_compiler_header_refused(self):
        header = self.root / 'src/external/darlingserver/foreign.h'
        write(header, '// not bound by source tree\n')
        sources = build.source_inventory(self.root)
        with self.assertRaisesRegex(RuntimeError, 'outside bound source closure'):
            build.dependency_inventory(self.root, self.dependencies(header), sources)

    def test_generated_parent_components_are_canonical(self):
        directory = self.dependencies()
        (directory / 'duct-tape').mkdir()
        write(directory / 'include/rpc.h', '// actual generated-input fixture\n')
        directory = self.dependencies(directory / 'duct-tape/../include/rpc.h')
        result = build.dependency_inventory(self.root, directory, build.source_inventory(self.root))
        self.assertEqual(set(result['generated_inputs']), {'include/rpc.h', 'actual.o.d'})
        self.assertEqual(result['generated_inputs']['include/rpc.h'], build.regular(directory / 'include/rpc.h'))

    def test_system_parent_components_are_canonical(self):
        system = Path(self.temporary.name) / 'system'
        (system / 'gcc/version').mkdir(parents=True)
        header = system / 'include/cxx.h'
        write(header, '// native compiler system-header fixture\n')
        directory = self.dependencies(system / 'gcc/version/../../include/cxx.h')
        result = build.dependency_inventory(self.root, directory, build.source_inventory(self.root))
        self.assertEqual(result['system_inputs'], {
            str(header): {'resolved_path': str(header), **build.regular(header)}})

    def test_project_symlink_escape_refused(self):
        target = Path(self.temporary.name) / 'outside.h'
        write(target, '// outside project\n')
        link = self.root / 'src/external/darlingserver/escape.h'
        link.symlink_to(target)
        repository = self.root / 'src/external/darlingserver'
        git(repository, 'add', 'escape.h'); git(repository, 'commit', '-qm', 'escape control')
        commit = git(repository, 'rev-parse', 'HEAD')
        git(self.root, 'update-index', '--cacheinfo', '160000,' + commit + ',src/external/darlingserver')
        git(self.root, 'commit', '-qm', 'bound escaped symlink control')
        sources = build.source_inventory(self.root)
        with self.assertRaisesRegex(RuntimeError, 'escapes checkout'):
            build.dependency_inventory(self.root, self.dependencies(link), sources)

    def test_non_materialized_component_refused(self):
        # A directory accidentally interpreted as the parent checkout must not
        # inherit the parent's HEAD and look like the required source module.
        repository = self.root / 'src/external/libpthread'
        os.rename(repository / '.git', Path(self.temporary.name) / 'retired-git')
        with self.assertRaises(RuntimeError):
            build.source_inventory(self.root)

    def test_real_compiler_and_linker_records_use_target_directory(self):
        directory = self.dependencies()
        cwd = directory / 'src/external/darlingserver'
        object_name = 'CMakeFiles/dependency-model.dir/model.c.o'
        dep_name = object_name + '.d'
        link_name = 'CMakeFiles/dependency-model.dir/link.d'
        (cwd / object_name).parent.mkdir(parents=True)
        write(directory / 'model.h', '/* generated header in dependency model */\n')
        source = directory / 'model.c'
        write(source, '#include "model.h"\nint main(void) { return 0; }\n')
        compiler = shutil.which('gcc')
        self.assertIsNotNone(compiler, 'GCC is required for the emitted-dependency model')
        for command in ([compiler, '-MD', '-MP', '-MF', dep_name, '-c', str(source), '-o', object_name],
                        [compiler, object_name, '-Wl,--dependency-file=' + link_name, '-o', 'dependency-model']):
            result = subprocess.run(command, cwd=cwd, env=build.ENVIRONMENT,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout.decode())
        link_raw = (cwd / link_name).read_text()
        prerequisites = build.make_dependencies(link_raw)
        self.assertIn(object_name, prerequisites)
        self.assertIn('\n' + object_name + ':', link_raw)
        result = build.dependency_inventory(self.root, directory, build.source_inventory(self.root))
        for name in (object_name, dep_name, link_name):
            key = str((cwd / name).relative_to(directory))
            self.assertEqual(result['generated_inputs'][key], build.regular(cwd / name))
        self.assertTrue(any(Path(name).name in ('Scrt1.o', 'crt1.o') for name in result['system_inputs']))
        self.assertTrue(any(Path(name).name == 'libgcc.a' for name in result['system_inputs']))
        self.assertTrue(all('..' not in Path(name).parts and not name.endswith(':')
                            for name in result['system_inputs']))

    def test_later_rule_missing_input_keeps_depfile_context(self):
        directory = self.dependencies()
        cwd = directory / 'nested'
        depfile = cwd / 'CMakeFiles/example.dir/link.d'
        write(cwd / 'present.o', 'dependency model bytes\n')
        write(depfile, 'program: present.o\npresent.o:\nother: absent.a\n')
        with self.assertRaisesRegex(RuntimeError, re.escape(str(depfile)) + '.*missing compiler/linker dependency'):
            build.dependency_inventory(self.root, directory, build.source_inventory(self.root))

    def test_unrecoverable_dependency_names_are_explicitly_refused(self):
        directory = self.dependencies()
        for target in (directory / 'space name.h', Path(self.temporary.name) / 'system/space name.h'):
            with self.subTest(path=str(target)):
                write(target, '// literal prerequisite must not be silently split\n')
                depfile = directory / 'unsupported.d'
                write(depfile, 'target: ' + str(target).replace(' ', '\\ ') + '\n')
                with self.assertRaisesRegex(RuntimeError, re.escape(str(depfile)) + '.*unsupported .* dependency path'):
                    build.dependency_inventory(self.root, directory, build.source_inventory(self.root))

    def custom_dependency(self):
        """Real CMake/GCC preprocessing with the native MIG depfile layout."""
        directory = self.dependencies()
        source = directory / 'custom-input/model.defs'
        write(source, '#include "message.h"\n')
        header = self.root / 'src/external/xnu/osfmk/mach/message.h'
        generated = directory / 'custom-output/UserNotification/UNDReplyUser.c'
        depfile = generated.with_suffix('.c.d')
        cmake = shutil.which(os.environ.get('CMAKE', 'cmake'))
        compiler = shutil.which('gcc')
        self.assertIsNotNone(cmake, 'CMake is required for the custom dependency model')
        self.assertIsNotNone(compiler, 'GCC is required for the custom dependency model')
        cmake_source = directory / 'custom-command-source'
        write(cmake_source / 'CMakeLists.txt', '''cmake_minimum_required(VERSION 3.20)
project(absolute_depfile_model NONE)
add_custom_command(OUTPUT "''' + str(generated) + '''"
    COMMAND "${CMAKE_COMMAND}" -E make_directory "''' + str(generated.parent) + '''"
    COMMAND "''' + compiler + '''" -x c -M -MT "''' + str(generated) + '''" -MF "''' + str(depfile) + '''"
        -D__MACH30__ -I "''' + str(header.parent) + '''" "''' + str(source) + '''"
    COMMAND "${CMAKE_COMMAND}" -E touch "''' + str(generated) + '''"
    DEPENDS "''' + str(source) + '''" "''' + str(header) + '''"
    DEPFILE "''' + str(depfile) + '''"
    VERBATIM)
add_custom_target(native_mig_dependency_model ALL DEPENDS "''' + str(generated) + '''")
''')
        configured = directory / 'custom-command-build'
        for command in ([cmake, '-S', str(cmake_source), '-B', str(configured), '-G', 'Unix Makefiles'],
                        [cmake, '--build', str(configured), '--target', 'native_mig_dependency_model']):
            result = subprocess.run(command, env=build.ENVIRONMENT, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout.decode())
        return directory, depfile, source, header

    def test_real_custom_command_absolute_prerequisites_need_no_directory(self):
        directory, depfile, source, header = self.custom_dependency()
        prerequisites = build.make_dependencies(depfile.read_text())
        self.assertTrue(prerequisites and all(Path(name).is_absolute() for name in prerequisites))
        self.assertIn(str(source), prerequisites)
        self.assertIn(str(header), prerequisites)
        self.assertNotIn('CMakeFiles', depfile.parts)
        result = build.dependency_inventory(self.root, directory, build.source_inventory(self.root))
        self.assertEqual(result['generated_inputs'][str(depfile.relative_to(directory))], build.regular(depfile))
        self.assertEqual(result['generated_inputs'][str(source.relative_to(directory))], build.regular(source))
        self.assertIn(str(header.relative_to(self.root)), result['compiled_project_inputs'])

    def test_custom_command_missing_absolute_prerequisite_refused(self):
        directory, depfile, source, _ = self.custom_dependency()
        source.unlink()
        with self.assertRaisesRegex(RuntimeError, re.escape(str(depfile)) + '.*missing compiler/linker dependency'):
            build.dependency_inventory(self.root, directory, build.source_inventory(self.root))

    def test_custom_command_relative_prerequisite_still_refused(self):
        directory, depfile, _, _ = self.custom_dependency()
        # Neither a file beside the record nor one at the build root authorizes
        # guessing the custom command's working directory for a relative input.
        for parent in (directory, depfile.parent):
            write(parent / 'unknown-relative.h', '// plausible but unproven working directory\n')
        with depfile.open('a') as output:
            output.write('additional: unknown-relative.h\n')
        with self.assertRaisesRegex(RuntimeError, re.escape(str(depfile)) + '.*unknown dependency working directory'):
            build.dependency_inventory(self.root, directory, build.source_inventory(self.root))


class MakeDependencyRules(unittest.TestCase):
    def test_all_rules_continuations_and_empty_phony_targets(self):
        raw = 'one.o two.o: first.h \\\n second.h first.h\nfirst.h:\nthird.o: third.h \\\n fourth.h\nthird.h:\n'
        self.assertEqual(build.make_dependencies(raw), ['first.h', 'second.h', 'first.h', 'third.h', 'fourth.h'])
        self.assertEqual(build.make_dependencies('empty:# emitted comment\n'), [])

    def test_make_literal_escaping_is_not_shell_quoting(self):
        raw = r'''object: a\ b hash\#name dollar$$name quote'name double"quote back\slash slash\\\ space colon\:name'''
        self.assertEqual(build.make_dependencies(raw), [
            'a b', 'hash#name', 'dollar$name', "quote'name", 'double"quote',
            'back\\slash', 'slash\\ space', 'colon:name'])

    def test_long_path_keeps_embedded_escapes_and_rule_boundaries(self):
        prefix = '../build.sdk/include-2/libc++/' * 16
        raw = f'obj: {prefix}a\\ b.h {prefix}c$$d.h \\\n {prefix}e\\#f.h# comment\nnext: tail.h\n'
        self.assertEqual(build.make_dependencies(raw),
                         [prefix + 'a b.h', prefix + 'c$d.h', prefix + 'e#f.h', 'tail.h'])
        for operator in (';', '|', '=', '$(VAR)', ':'):
            with self.subTest(operator=operator), self.assertRaises(RuntimeError):
                build.make_dependencies(f'obj: {prefix}a{operator}b.h\n')

    def test_unsupported_or_malformed_make_syntax_refused(self):
        for raw in ('', 'no-rule\n', 'out: $(HEADERS)\n', 'out: ${HEADERS}\n',
                    'out: input | order-only\n', 'out: input ; recipe\n',
                    'out: input\n\trecipe\n', 'out:: input\n', 'out: first:second\n',
                    'out: bad\x00name\n', 'out: input \\', 'VARIABLE = value\n'):
            with self.subTest(raw=repr(raw)):
                with self.assertRaises(RuntimeError):
                    build.make_dependencies(raw)

    def test_cmake_working_directory_is_explicit_or_refused(self):
        directory = Path('/build-model')
        for name, expected in (
                ('root.d', directory),
                ('CMakeFiles/root.dir/link.d', directory),
                ('src/server/CMakeFiles/server.dir/link.d', directory / 'src/server'),
                ('src/server/CMakeFiles/server.dir/src/source.cpp.o.d', directory / 'src/server')):
            self.assertEqual(build.dependency_directory(directory / name, directory), expected)
        for name in ('CMakeFiles/CMakeConfigureLog.d', 'unknown/nested.d',
                     'CMakeFiles/one.dir/CMakeFiles/two.dir/input.d'):
            with self.subTest(path=name):
                with self.assertRaisesRegex(RuntimeError, 'working directory'):
                    build.dependency_directory(directory / name, directory)

    def test_real_compiler_escaped_names_and_phony_rules(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            names = ['normal.h', 'space name.h', 'hash#name.h', 'dollar$name.h',
                     "quote'name.h", 'back\\slash.h']
            for name in names:
                write(directory / name, '/* emitted-dependency model */\n')
            write(directory / 'model.c', ''.join('#include "' + name + '"\n' for name in names))
            compiler = shutil.which('gcc')
            self.assertIsNotNone(compiler, 'GCC is required for the emitted-dependency model')
            result = subprocess.run([compiler, '-MD', '-MP', '-MF', 'compiler.d', '-c', 'model.c', '-o', 'model.o'],
                                    cwd=directory, env=build.ENVIRONMENT, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout.decode())
            prerequisites = build.make_dependencies((directory / 'compiler.d').read_text())
            self.assertTrue(set(names).issubset(prerequisites))
            self.assertTrue(all((directory / name).is_file() for name in prerequisites))


class CompileCommands(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / 'checkout'
        self.directory = Path(self.temporary.name) / 'build'
        self.directory.mkdir()
        server = self.root / 'src/external/darlingserver'
        shared = server / 'src/server.cpp'
        self.rows = []
        for target, sources in (
                ('darlingserver', (shared, server / 'src/darlingserver.cpp')),
                ('server-startup-test', (shared, server / 'tests/host/server_startup_test.cpp'))):
            cwd = self.directory / ('src/external/darlingserver' if target == 'darlingserver' else '')
            for source in sources:
                destination = 'CMakeFiles/' + target + '.dir/' + source.name + '.o'
                self.rows.append({'directory': str(cwd), 'file': str(source), 'arguments': [
                    '/usr/bin/c++', '-DDARLING', '-DDSERVER_SINGLE_THREADED=1',
                    '-I' + str(self.root / 'first'), '-I' + str(self.root / 'second'),
                    '-O3', '-pthread', '-std=c++17', '-MD', '-MT', destination,
                    '-MF', destination + '.d', '-o', destination, '-c', str(source)]})

    def verify(self, rows=None, *, initial_macho=False):
        write(self.directory / 'compile_commands.json', json.dumps(self.rows if rows is None else rows))
        return build.compile_equivalence(self.root, self.directory, initial_macho=initial_macho)

    def initial_rows(self):
        rows = copy.deepcopy(self.rows)
        for source in (self.rows[0]['file'], str(self.root / 'tools/upstream-sudo/initial-macho/initial_macho_test.cpp')):
            row = copy.deepcopy(self.rows[2])
            row['file'] = source
            arguments = row['arguments']
            arguments[-1] = source
            for index, word in enumerate(arguments):
                arguments[index] = word.replace('server-startup-test.dir', 'initial-macho-test.dir')
            rows.append(row)
        return rows

    def test_initial_fixture_requires_complete_production_membership(self):
        result = self.verify(self.initial_rows(), initial_macho=True)
        self.assertEqual(result['initial_fixture_sources'], result['production_sources'])
        for rows in (self.rows, self.initial_rows()[:-2] + self.initial_rows()[-1:]):
            with self.assertRaisesRegex(RuntimeError, 'initial Mach-O fixture source membership'):
                self.verify(rows, initial_macho=True)

    def test_initial_fixture_compiler_settings_cannot_drift(self):
        rows = self.initial_rows()
        rows[-2]['arguments'].insert(1, '-I' + str(self.root / 'loader-only-headers'))
        with self.assertRaisesRegex(RuntimeError, 'initial Mach-O fixture compiler options differ'):
            self.verify(rows, initial_macho=True)

    def test_initial_fixture_entrypoint_has_private_includes(self):
        rows = self.initial_rows()
        rows[-1]['arguments'].insert(1, '-I' + str(self.root / 'src/startup/mldr'))
        self.assertEqual(self.verify(rows, initial_macho=True)['shared_sources'], 1)

    def test_only_output_destinations_may_differ(self):
        rows = copy.deepcopy(self.rows)
        # CMake may emit either argv or a shell-quoted command; compare tokens.
        rows[2]['command'] = shlex.join(rows[2].pop('arguments'))
        result = self.verify(rows)
        self.assertEqual(result['shared_sources'], 1)
        self.assertEqual(result['production_sources'], 2)

    def test_known_c_ring_source_keeps_exact_membership_and_flags(self):
        rows = copy.deepcopy(self.rows)
        server = self.root / 'src/external/darlingserver'
        source = server / 'rpc/rpc-ring-memory.c'
        for target in ('darlingserver', 'server-startup-test'):
            template = next(row for row in rows if target + '.dir' in row['arguments'][row['arguments'].index('-o') + 1]
                            and row['file'].endswith('/src/server.cpp'))
            row = copy.deepcopy(template)
            row['file'] = str(source)
            row['arguments'][0] = '/usr/bin/cc'
            row['arguments'][row['arguments'].index('-std=c++17')] = '-std=c11'
            row['arguments'][-1] = str(source)
            rows.append(row)
        self.assertEqual(self.verify(rows)['shared_sources'], 2)
        bad_source = copy.deepcopy(rows)
        bad_source[-1]['file'] = str(server / 'rpc/unreviewed.c')
        bad_source[-1]['arguments'][-1] = bad_source[-1]['file']
        with self.assertRaisesRegex(RuntimeError, 'unexpected native Server translation unit'):
            self.verify(bad_source)
        bad_flags = copy.deepcopy(rows)
        bad_flags[-1]['arguments'].insert(1, '-DOTHER')
        with self.assertRaisesRegex(RuntimeError, 'compiler options differ'):
            self.verify(bad_flags)

    def test_definition_compiler_and_language_changes_refused(self):
        for old, new in (('-DDSERVER_SINGLE_THREADED=1', '-DDSERVER_SINGLE_THREADED=0'),
                         ('-DDARLING', '-DOTHER'), ('/usr/bin/c++', '/usr/bin/other-c++'),
                         ('-std=c++17', '-std=c++20'), ('-O3', '-O0'), ('-pthread', '-fno-exceptions')):
            with self.subTest(option=old):
                rows = copy.deepcopy(self.rows)
                row = rows[2]['arguments']
                row[row.index(old)] = new
                with self.assertRaisesRegex(RuntimeError, 'compiler options differ'):
                    self.verify(rows)
        rows = copy.deepcopy(self.rows)
        rows[2]['arguments'].remove('-DDSERVER_SINGLE_THREADED=1')
        with self.assertRaisesRegex(RuntimeError, 'compiler options differ'):
            self.verify(rows)

    def test_include_leaks_order_and_relative_inputs_refused(self):
        first, second = '-I' + str(self.root / 'first'), '-I' + str(self.root / 'second')
        for change in ('leak', 'order', 'relative'):
            with self.subTest(change=change):
                rows = copy.deepcopy(self.rows)
                arguments = rows[2]['arguments']
                if change == 'leak':
                    arguments.insert(1, '-I' + str(self.root / 'basic-headers'))
                elif change == 'order':
                    index = arguments.index(first)
                    arguments[index:index + 2] = [second, first]
                else:
                    arguments[arguments.index(first)] = '-Irelative-headers'
                with self.assertRaisesRegex(RuntimeError, 'compiler (options differ|include input)'):
                    self.verify(rows)

    def test_shared_membership_or_duplicates_refused(self):
        for rows in (self.rows[:2] + self.rows[3:], self.rows + [self.rows[2]]):
            with self.subTest(entries=len(rows)):
                with self.assertRaisesRegex(RuntimeError, 'membership differs|duplicate'):
                    self.verify(rows)

    def test_dependency_mode_changes_refused(self):
        rows = copy.deepcopy(self.rows)
        arguments = rows[2]['arguments']
        arguments[arguments.index('-MD')] = '-MMD'
        with self.assertRaisesRegex(RuntimeError, 'compiler options differ'):
            self.verify(rows)


class CMakeScopeModel(unittest.TestCase):
    """Exercise the actual inheritance helper in a tiny independent C++ model."""
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / 'checkout'
        self.cmake = shutil.which(os.environ.get('CMAKE', 'cmake'))
        self.compiler = shutil.which('g++')
        self.assertIsNotNone(self.cmake, 'CMake is required; set CMAKE to its absolute path if needed')
        self.assertIsNotNone(self.compiler, 'G++ is required for the CMake scope model')
        write(self.root / 'CMakeLists.txt', '''cmake_minimum_required(VERSION 3.20)
project(native_scope_model C CXX)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
add_compile_definitions(ROOT_DEFINITION=1)
add_compile_options(-DROOT_OPTION=1)
include_directories("${CMAKE_CURRENT_SOURCE_DIR}/root-include")
add_subdirectory(src/external/darlingserver)
# Reproduce the adapter's later bootstrap include and unrelated parent options.
include_directories("${CMAKE_CURRENT_SOURCE_DIR}/basic-headers")
add_compile_options(-DROOT_LATE_OPTION=1)
add_executable(server-startup-test
    src/external/darlingserver/src/shared.cpp
    src/external/darlingserver/tests/host/server_startup_test.cpp)
include("''' + str(HERE / 'NativeTarget.cmake') + '''")
if(MODEL_OLD_COPY)
    foreach(property INCLUDE_DIRECTORIES COMPILE_DEFINITIONS COMPILE_OPTIONS LINK_LIBRARIES LINK_OPTIONS)
        get_target_property(value darlingserver ${property})
        if(value)
            set_property(TARGET server-startup-test PROPERTY ${property} "${value}")
        endif()
    endforeach()
else()
    inherit_native_target(server-startup-test darlingserver)
endif()
''')
        server = self.root / 'src/external/darlingserver'
        write(server / 'CMakeLists.txt', '''option(MODEL_SINGLE_THREADED "Scope model policy" ON)
add_compile_definitions(DIRECTORY_BEFORE=1 MODEL_SINGLE_THREADED=$<BOOL:${MODEL_SINGLE_THREADED}>)
add_compile_options(-DDIRECTORY_OPTION=1)
add_library(scope_contract INTERFACE)
target_compile_definitions(scope_contract INTERFACE INTERFACE_DEFINITION=1)
add_executable(darlingserver src/darlingserver.cpp src/shared.cpp)
target_compile_definitions(darlingserver PRIVATE TARGET_DEFINITION=1)
target_compile_options(darlingserver PRIVATE -DTARGET_OPTION=1)
target_link_libraries(darlingserver PRIVATE scope_contract)
# Definitions apply to an existing target; later options do not.
add_compile_definitions(DIRECTORY_AFTER=1)
add_compile_options(-DLATE_OPTION=1)
''')
        write(server / 'src/shared.cpp', '''#if !defined(ROOT_DEFINITION) || !defined(ROOT_OPTION) || \\
    !defined(DIRECTORY_BEFORE) || !defined(DIRECTORY_AFTER) || \\
    !defined(DIRECTORY_OPTION) || !defined(TARGET_DEFINITION) || \\
    !defined(TARGET_OPTION) || !defined(INTERFACE_DEFINITION) || \\
    !defined(MODEL_SINGLE_THREADED)
#error effective production compilation policy was not inherited
#endif
#if defined(LATE_OPTION) || defined(ROOT_LATE_OPTION)
#error later directory options leaked into an existing production target
#endif
int shared() { return 0; }
''')
        for name in ('src/darlingserver.cpp', 'tests/host/server_startup_test.cpp'):
            write(server / name, 'int shared(); int main() { return shared(); }\n')

    def command(self, arguments):
        result = subprocess.run(arguments, env=build.ENVIRONMENT, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout.decode('utf-8', errors='replace'))

    def configure(self, name, *options):
        directory = Path(self.temporary.name) / name
        self.command([self.cmake, '-S', str(self.root), '-B', str(directory), '-G', 'Unix Makefiles',
                      '-DCMAKE_CXX_COMPILER=' + self.compiler, *options])
        return directory

    def build_binaries(self, directory):
        self.command([self.cmake, '--build', str(directory), '--parallel', '2',
                      '--target', 'server-startup-binaries'])
        self.assertTrue((directory / 'src/external/darlingserver/darlingserver').is_file())
        self.assertTrue((directory / 'server-startup-test').is_file())

    def test_effective_directory_and_target_settings_compile(self):
        model = self.root / 'CMakeLists.txt'
        write(model, model.read_text() + 'add_server_startup_binaries()\n')
        for mode in ('ON', 'OFF'):
            with self.subTest(policy=mode):
                directory = self.configure('fixed-' + mode, '-DMODEL_SINGLE_THREADED=' + mode)
                result = build.compile_equivalence(self.root, directory)
                self.assertEqual(result['shared_sources'], 1)
                self.build_binaries(directory)
                self.assertEqual(result, build.compile_equivalence(self.root, directory))

    def test_three_links_use_the_same_compiled_object(self):
        model = self.root / 'CMakeLists.txt'
        entry = self.root / 'tools/upstream-sudo/initial-macho/initial_macho_test.cpp'
        write(entry, 'int shared(); int main() { return shared(); }\n')
        write(self.root / 'src/external/darlingserver/rpc/rpc-ring-memory.c',
              'int ring_memory(void) { return 0; }\n')
        write(model, model.read_text() + """
share_native_sources(darlingserver src/darlingserver.cpp
    src/external/darlingserver/src/shared.cpp src/external/darlingserver/rpc/rpc-ring-memory.c)
set_property(TARGET server-startup-test PROPERTY SOURCES
    src/external/darlingserver/tests/host/server_startup_test.cpp "$<TARGET_OBJECTS:server_common>")
add_executable(initial-macho-test tools/upstream-sudo/initial-macho/initial_macho_test.cpp
    $<TARGET_OBJECTS:server_common>)
add_custom_target(unrelated ALL COMMAND "${CMAKE_COMMAND}" -E false)
add_server_startup_binaries()
""")
        directory = self.configure('shared', '-DDARLING_INITIAL_MACHO_FIXTURE=ON')
        def verify():
            return build.compile_equivalence(self.root, directory, initial_macho=True, shared_objects=True)
        result = verify()
        self.assertEqual(result['shared_sources'], 2)
        self.build_binaries(directory)
        self.assertTrue((directory / 'initial-macho-test').is_file())
        self.assertEqual(result, verify())
        self.assertEqual(len(list(directory.rglob('shared.cpp.o'))), 1)
        link = directory / 'CMakeFiles/initial-macho-test.dir/link.txt'
        write(link, link.read_text().replace('shared.cpp.o', 'unrelated.cpp.o'))
        with self.assertRaisesRegex(RuntimeError, 'link object set differs'):
            verify()

    def test_old_target_only_copy_refused_before_compile(self):
        directory = self.configure('old-copy', '-DMODEL_OLD_COPY=ON')
        with self.assertRaisesRegex(RuntimeError, 'compiler options differ'):
            build.compile_equivalence(self.root, directory)
        self.assertFalse(any(directory.glob('**/CMakeFiles/darlingserver.dir/**/*.o')))
        self.assertFalse(any(directory.glob('**/CMakeFiles/server-startup-test.dir/**/*.o')))


class NativeDeallocationLink(unittest.TestCase):
    """Actual linker models; these small C functions are not Server substitutes."""
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='native-deallocation-link-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / 'checkout'
        self.directory = Path(self.temporary.name) / 'build'
        self.directory.mkdir()
        self.compiler = shutil.which('gcc')
        self.assertIsNotNone(self.compiler)
        self.rows, self.objects = [], []
        for name in ('task', 'thread'):
            source = self.root / ('src/external/darlingserver/duct-tape/src/' + name + '.c')
            write(source, '#include <stdlib.h>\nvoid dtape_' + name + '_destroy(void *p) { free(p); }\n')
            destination = self.directory / (name + '.c.o')
            command = [self.compiler, '-O2', '-c', str(source), '-o', str(destination)]
            self.execute(command)
            self.rows.append({'directory': str(self.directory), 'file': str(source), 'arguments': command})
            self.objects.append(str(destination))
        write(self.directory / 'compile_commands.json', json.dumps(self.rows))
        write(self.directory / 'entry.c', 'int main(void) { return 0; }\n')
        write(self.directory / 'observer.c', 'void __real_free(void *);\n'
              'void __wrap_free(void *p) { __real_free(p); }\n')
        self.production, self.fixture = self.directory / 'darlingserver', self.directory / 'initial-macho-test'
        self.production_link = self.directory / 'src/external/darlingserver/CMakeFiles/darlingserver.dir/link.txt'
        self.fixture_link = self.directory / 'CMakeFiles/initial-macho-test.dir/link.txt'
        command = [self.compiler, '-O2', str(self.directory / 'entry.c'), *self.objects, '-o', str(self.production)]
        self.execute(command)
        write(self.production_link, shlex.join(command))
        self.fixture_command = [self.compiler, '-O2', str(self.directory / 'entry.c'), *self.objects,
                                str(self.directory / 'observer.c'), *build.NATIVE_FIXTURE_WRAP_FLAGS,
                                '-o', str(self.fixture)]
        self.execute(self.fixture_command)
        write(self.fixture_link, shlex.join(self.fixture_command))

    def execute(self, command):
        result = subprocess.run(command, env=build.ENVIRONMENT, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout.decode('utf-8', errors='replace'))

    def verify(self):
        return build.native_deallocation_link(self.root, self.directory, self.production, self.fixture)

    def test_actual_external_calls_are_wrapped_only_in_fixture(self):
        result = self.verify()
        self.assertEqual(result['binaries']['fixture'], build.regular(self.fixture))
        for name in ('task', 'thread'):
            self.assertGreater(result['objects'][name]['free_relocations'], 0)
            self.assertIn('__wrap_free', result['calls']['fixture']['dtape_' + name + '_destroy'])
        self.assertTrue(any(target.startswith('free@') for target in result['calls']['forwarder']))

    def test_advertised_link_flag_does_not_substitute_for_effective_calls(self):
        shutil.copyfile(self.production, self.fixture)
        with self.assertRaisesRegex(RuntimeError, 'required allocator route: fixture'):
            self.verify()

    def test_production_wrapper_and_missing_actual_object_are_refused(self):
        original = self.production_link.read_text()
        write(self.production_link, original + ' -Wl,--wrap=free')
        with self.assertRaisesRegex(RuntimeError, 'escaped its exact fixture link'):
            self.verify()
        write(self.production_link, original)
        write(self.directory / 'compile_commands.json', json.dumps(self.rows[:1]))
        with self.assertRaisesRegex(RuntimeError, 'absent or ambiguous: thread'):
            self.verify()


class NativeSubmissionLink(unittest.TestCase):
    """Tiny owned ELF link graphs, not Process/Thread or admission substitutes.

    Explicit assembly labels exercise route validation. No executable is run;
    no modeled callback or RPC result qualifies native execution.
    """
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='native-submission-link-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / 'checkout'
        self.directory = Path(self.temporary.name) / 'build'
        self.directory.mkdir()
        self.compiler = shutil.which('gcc')
        self.assertIsNotNone(self.compiler)
        for name in build.NATIVE_SUBMISSION_SOURCES:
            write(self.root / name, '/* bounded link-graph control only */\n')
        self.rows, self.objects = [], {'production': [], 'fixture': []}
        symbols = build.SUBMISSION_SYMBOLS
        begin = build.SUBMISSION_CALLERS['capture'][1]
        def declaration(name, symbol):
            return 'int ' + name + '(int value) __asm__("' + symbol + '");\n'
        texts = {
            'process': declaration('submit', symbols['submission']) + declaration('capture', begin) +
                       'int capture(int value) { return submit(value); }\n',
            'thread': declaration('submit', symbols['submission']) +
                      declaration('enter_reply', symbols['reply_entry']) +
                      'int submit(int value) { return value + 1; }\n'
                      'int enter_reply(int value) { return value + 3; }\n',
            'call': declaration('request', symbols['request']) + declaration('capture', begin) +
                    declaration('dispatch', build.EXEC_CHECKIN_SYMBOL) +
                    declaration('enter_reply', symbols['reply_entry']) +
                    declaration('startup', build.EXEC_STARTUP_SYMBOL) +
                    'int request(int value) { return value + 2; }\n'
                    'int dispatch(int value) { return capture(value); }\n'
                    'int startup(int value) { return enter_reply(value); }\n',
            'server': declaration('request', symbols['request']) +
                      declaration('start', build.SUBMISSION_CALLERS['request'][1]) +
                      'int start(int value) { return request(value); }\n',
            'message': '#define _GNU_SOURCE\n#include <sys/socket.h>\n' +
                       declaration('send_many', build.SUBMISSION_CALLERS['reply'][1]) +
                       'int send_many(int value) { return sendmmsg(value, 0, 0, 0); }\n',
        }
        self.source_texts = texts
        for name, text in texts.items():
            source = self.root / ('src/external/darlingserver/src/' + name + '.cpp')
            write(source, text)
            for label, target in (('production', 'darlingserver'), ('fixture', 'initial-macho-test')):
                self.objects[label].append(self.compile(source, target, name))
        self.observer_source = self.root / 'tools/upstream-sudo/initial-macho/native-submission-observer.cpp'
        self.observer_text = '#define _GNU_SOURCE\n#include <sys/socket.h>\n'
        for name in ('submission', 'request', 'reply_entry'):
            self.observer_text += declaration('real_' + name, '__real_' + symbols[name])
            self.observer_text += declaration('wrapped_' + name, '__wrap_' + symbols[name])
            self.observer_text += 'int wrapped_' + name + '(int value) { return real_' + name + '(value); }\n'
        self.observer_text += ('int __real_sendmmsg(int, struct mmsghdr*, unsigned int, int);\n'
            'int __wrap_sendmmsg(int fd, struct mmsghdr* m, unsigned int n, int f) {\n'
            ' return __real_sendmmsg(fd, m, n, f); }\n')
        write(self.observer_source, self.observer_text)
        self.observer_object = self.compile(self.observer_source, 'initial_macho_submission_observer', 'observer')
        write(self.directory / 'compile_commands.json', json.dumps(self.rows))
        write(self.directory / 'entry.c', 'int main(void) { return 0; }\n')
        self.production, self.fixture = self.directory / 'darlingserver', self.directory / 'initial-macho-test'
        self.production_link = self.directory / 'src/external/darlingserver/CMakeFiles/darlingserver.dir/link.txt'
        self.fixture_link = self.directory / 'CMakeFiles/initial-macho-test.dir/link.txt'
        command = [self.compiler, str(self.directory / 'entry.c'), *self.objects['production'], '-o', str(self.production)]
        self.production_command = command
        self.execute(command)
        write(self.production_link, shlex.join(command))
        self.fixture_command = [self.compiler, str(self.directory / 'entry.c'), *self.objects['fixture'],
                                self.observer_object, *build.NATIVE_FIXTURE_WRAP_FLAGS, '-o', str(self.fixture)]
        self.execute(self.fixture_command)
        write(self.fixture_link, shlex.join(self.fixture_command))

    def execute(self, command):
        result = subprocess.run(command, env=build.ENVIRONMENT, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout.decode('utf-8', errors='replace'))

    def compile(self, source, target, name):
        path = self.directory / 'CMakeFiles' / (target + '.dir') / (name + '.cpp.o')
        path.parent.mkdir(parents=True, exist_ok=True)
        command = [self.compiler, '-x', 'c', '-O2', '-fno-inline', '-c', str(source), '-o', str(path)]
        self.execute(command)
        self.rows.append({'directory': str(self.directory), 'file': str(source), 'arguments': command})
        return str(path)

    def verify(self):
        return build.native_submission_link(self.root, self.directory, self.production, self.fixture,
                                            shared_objects=False)

    def rebuild_sources(self, texts):
        for name, text in texts.items():
            source = self.root / ('src/external/darlingserver/src/' + name + '.cpp')
            write(source, text)
            for row in self.rows:
                if row['file'] == str(source):
                    self.execute(row['arguments'])
        self.execute(self.production_command)
        self.execute(self.fixture_command)

    def outlined_call(self, symbol, *, body=True):
        replacement = ('int reply_body(int value) __asm__("' + symbol + '");\n'
                       'int startup(int value) { return reply_body(value); }\n')
        if body:
            replacement += 'int reply_body(int value) { return enter_reply(value); }\n'
        return self.source_texts['call'].replace(
            'int startup(int value) { return enter_reply(value); }\n', replacement)

    def test_effective_fixture_routes_and_real_forwarders(self):
        # Incidental compiled calls remain in the complete disassembly receipt,
        # but cannot inflate the retained reply-entry target projection.
        text = 'int unrelated_reply_edge(int value) { return value + 4; }\n' + self.source_texts['call']
        text = text.replace('return enter_reply(value);', 'return enter_reply(unrelated_reply_edge(value));')
        self.rebuild_sources({'call': text})
        result = self.verify()
        self.assertEqual(result['format'], 2)
        self.assertEqual(set(result['sources']), set(build.NATIVE_SUBMISSION_SOURCES))
        self.assertEqual(len(result['objects']), 11)
        self.assertEqual(len(result['inspections']), 38)
        self.assertLessEqual(len(build.encoded(result)), 64 * 1024)
        for name, (_, _, called) in build.SUBMISSION_CALLERS.items():
            symbol = build.SUBMISSION_SYMBOLS[called]
            self.assertTrue(any(target.split('@')[0] == symbol
                                for target in result['calls']['production'][name]['targets']))
            self.assertIn('__wrap_' + symbol, result['calls']['fixture'][name]['targets'])
        for label in ('production', 'fixture'):
            route = result['reply_entry_routes'][label]
            self.assertEqual(route['dispatch']['symbol'], build.EXEC_STARTUP_SYMBOL)
            self.assertIsNone(route['outlined'])
            symbol = build.SUBMISSION_SYMBOLS['reply_entry']
            self.assertEqual(route['dispatch']['targets'],
                             [('__wrap_' if label == 'fixture' else '') + symbol])

    def test_exact_generated_reply_body_route_is_bound_to_call_object(self):
        text = ('int unrelated_dispatch_edge(int value) { return value + 4; }\n'
                'int unrelated_helper_edge(int value) { return value + 5; }\n' +
                self.outlined_call(build.EXEC_STARTUP_REPLY_SYMBOL))
        text = text.replace('return reply_body(value);', 'return reply_body(unrelated_dispatch_edge(value));')
        text = text.replace('return enter_reply(value);', 'return enter_reply(unrelated_helper_edge(value));')
        self.rebuild_sources({'call': text})
        result = self.verify()
        self.assertEqual(len(result['inspections']), 40)
        self.assertLessEqual(len(build.encoded(result)), 64 * 1024)
        for label in ('production', 'fixture'):
            route = result['reply_entry_routes'][label]
            self.assertEqual(route['outlined']['symbol'], build.EXEC_STARTUP_REPLY_SYMBOL)
            self.assertEqual(route['dispatch']['targets'], [build.EXEC_STARTUP_REPLY_SYMBOL])
            self.assertEqual(route['outlined']['targets'],
                             [('__wrap_' if label == 'fixture' else '') + build.SUBMISSION_SYMBOLS['reply_entry']])
            self.assertIn(build.EXEC_STARTUP_REPLY_SYMBOL, result['objects'][label + '-call']['definitions'])

    def test_renamed_generated_reply_body_is_refused(self):
        self.rebuild_sources({'call': self.outlined_call(build.EXEC_STARTUP_REPLY_SYMBOL + '_renamed')})
        with self.assertRaisesRegex(RuntimeError, 'no exact generated route'):
            self.verify()

    def test_generated_reply_body_in_another_object_is_refused(self):
        call = self.outlined_call(build.EXEC_STARTUP_REPLY_SYMBOL, body=False) + \
            'int retain_entry_reference(int value) { return enter_reply(value); }\n'
        message = self.source_texts['message'] + \
            'int enter_reply(int value) __asm__("' + build.SUBMISSION_SYMBOLS['reply_entry'] + '");\n' + \
            'int reply_body(int value) __asm__("' + build.EXEC_STARTUP_REPLY_SYMBOL + '");\n' + \
            'int reply_body(int value) { return enter_reply(value); }\n'
        self.rebuild_sources({'call': call, 'message': message})
        with self.assertRaisesRegex(RuntimeError, 'not defined in the actual Call object'):
            self.verify()

    def test_link_flags_do_not_replace_actual_fixture_routes(self):
        shutil.copyfile(self.production, self.fixture)
        with self.assertRaisesRegex(RuntimeError, 'definition escaped its fixture executable'):
            self.verify()

    def test_production_wrap_and_missing_actual_object_refused(self):
        original = self.production_link.read_text()
        write(self.production_link, original + ' -Wl,--wrap=sendmmsg')
        with self.assertRaisesRegex(RuntimeError, 'escaped its exact fixture link'):
            self.verify()
        write(self.production_link, original)
        rows = [row for row in self.rows if not (
            'initial-macho-test.dir' in row['arguments'][-1] and row['file'].endswith('/call.cpp'))]
        write(self.directory / 'compile_commands.json', json.dumps(rows))
        with self.assertRaisesRegex(RuntimeError, 'object absent or ambiguous'):
            self.verify()

    def test_wrapper_cannot_substitute_an_unforwarded_result(self):
        for name in ('submission', 'reply_entry'):
            with self.subTest(wrapper=name):
                write(self.observer_source, self.observer_text.replace('return real_' + name + '(value);', 'return value;'))
                self.execute(self.rows[-1]['arguments'])
                self.execute(self.fixture_command)
                with self.assertRaisesRegex(RuntimeError, 'external relocation absent: observer/'):
                    self.verify()

    def test_observer_target_rejects_an_unlisted_source(self):
        extra = copy.deepcopy(self.rows[-1])
        extra['file'] = str(self.root / 'tools/upstream-sudo/initial-macho/unlisted.cpp')
        write(self.directory / 'compile_commands.json', json.dumps(self.rows + [extra]))
        with self.assertRaisesRegex(RuntimeError, 'unexpected native submission observer source'):
            self.verify()


if __name__ == '__main__':
    unittest.main()
