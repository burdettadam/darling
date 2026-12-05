#!/usr/bin/env python3
"""Source-closure refusal controls; no native qualification is claimed here."""
import importlib.util
import os
from pathlib import Path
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
        self.assertEqual(list(result['generated_inputs']), ['include/rpc.h'])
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


if __name__ == '__main__':
    unittest.main()
