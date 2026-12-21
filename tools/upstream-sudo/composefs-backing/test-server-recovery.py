#!/usr/bin/env python3
"""Focused offline recovery controls using temporary Git objects and model JSON.

No build, protected capture, mount, Server execution or guest result is modeled
as measured evidence. These controls exercise rejection and exact byte binding.
"""
import contextlib
import copy
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest


HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location('native_server_recovery_control', HERE / 'recover-server.py')
recovery = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(recovery)

# Filenames observed in pinned XNU 70339e50e7926448f75f7591e5b5723b8c06b8e5.
# Temporary repositories use synthetic bytes, not the original image contents.
XNU_ART_PATHS = tuple('osfmk/console/art/ProgressBar' + state + position + '@2x.png'
                     for state in ('Empty', 'Full')
                     for position in ('LeftEndcap', 'Middle', 'RightEndcap'))


def reference(raw):
    return {'bytes': len(raw), 'sha256': recovery.sha(raw)}


class GitSources:
    def __init__(self, root, *, initial_macho=False):
        self.root = root
        self.files = {}
        self.repositories = {}
        self.commits = {}
        root.mkdir()
        self.git(root, 'init', '--quiet', '--initial-branch=offline-control')
        roots = recovery.SOURCE_ROOTS + (recovery.INITIAL_MACHO_SOURCE_ROOTS if initial_macho else ())
        for name in roots:
            if name.endswith(('.txt', '.c', '.h')):
                path = name
            else:
                path = name + '/control-source.h'
            self.file('', path, ('offline source: ' + path + '\n').encode())
        if initial_macho:
            for name in (*recovery.REQUIRED_INITIAL_MACHO_COMPILED,
                         *(name for name in (*recovery.REQUIRED_NATIVE_DEALLOCATION_COMPILED,
                                            *recovery.REQUIRED_NATIVE_SUBMISSION_COMPILED)
                           if not name.startswith(recovery.SERVER + '/'))):
                self.file('', name, ('offline initial input: ' + name + '\n').encode())
        self.file('', 'src/include/control-target.h', b'offline target\n')
        self.link('', 'src/include/control-link.h', 'control-target.h')
        for relative in recovery.SOURCE_REPOSITORIES[1:]:
            repository = root / relative
            repository.mkdir(parents=True)
            self.git(repository, 'init', '--quiet', '--initial-branch=offline-control')
            self.file(relative, 'CMakeLists.txt', ('offline repository: ' + relative + '\n').encode())
            if relative == recovery.SERVER:
                for name in (*recovery.REQUIRED_COMPILED, *recovery.REQUIRED_READONLY_COMPILED,
                             *recovery.REQUIRED_NATIVE_PIPE_COMPILED,
                             *(name for name in recovery.REQUIRED_NATIVE_SUBMISSION_COMPILED
                               if initial_macho and name.startswith(relative + '/'))):
                    self.file(relative, name[len(relative) + 1:], ('offline input: ' + name + '\n').encode())
                for name in ('task', 'thread'):
                    self.file(relative, 'duct-tape/src/' + name + '.c', b'offline duct-tape input\n')
            elif relative == recovery.BOOTSTRAP:
                self.file(relative, 'migcom.tproj/mig.c', b'offline bootstrap input\n')
            else:
                self.file(relative, 'include/native-header.h', ('offline header: ' + relative + '\n').encode())
                if relative == 'src/external/xnu':
                    for name in (*recovery.REQUIRED_READONLY_ADAPTER_COMPILED,
                                 *recovery.REQUIRED_READONLY_MEMORY_COMPILED):
                        self.file(relative, name[len(relative) + 1:], ('offline adapter: ' + name + '\n').encode())
                    for name in XNU_ART_PATHS:
                        self.file(relative, name, ('offline image-name control: ' + name + '\n').encode())
            self.commit(relative)
        for name in roots:
            self.git(root, 'add', '--', name)
        for relative, commit in self.commits.items():
            self.git(root, 'update-index', '--add', '--cacheinfo', '160000,' + commit + ',' + relative)
        self.commit('', add=False)

    @staticmethod
    def git(root, *arguments):
        return subprocess.check_output(['/usr/bin/git', '-c', 'user.name=Offline recovery control',
            '-c', 'user.email=offline-control@example.invalid', '-c', 'commit.gpgsign=false',
            '-C', str(root), *arguments], stderr=subprocess.PIPE).decode().strip()

    def file(self, relative, name, raw):
        path = self.root / relative / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        self.files[path.relative_to(self.root).as_posix()] = {'kind': 'file', **reference(raw)}

    def link(self, relative, name, target):
        path = self.root / relative / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.symlink_to(target)
        self.files[path.relative_to(self.root).as_posix()] = {
            'kind': 'symlink', 'target': target, 'sha256': recovery.sha(target.encode())}

    def commit(self, relative, add=True):
        repository = self.root / relative
        if add:
            self.git(repository, 'add', '--all')
        self.git(repository, 'commit', '--quiet', '-m', 'Create isolated offline source control')
        commit = self.git(repository, 'rev-parse', 'HEAD')
        tree = self.git(repository, 'rev-parse', 'HEAD^{tree}')
        self.commits[relative] = commit
        self.repositories[relative or '.'] = {'commit': commit, 'tree': tree}

    @property
    def sources(self):
        return {'repositories': copy.deepcopy(self.repositories), 'files': copy.deepcopy(self.files)}


class ServerRecovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='darling-server-recovery-git-')
        cls.fixture = GitSources(Path(cls.temporary.name) / 'checkout')
        cls.builder = SimpleNamespace(SOURCE_ROOTS=recovery.SOURCE_ROOTS,
                                      SOURCE_REPOSITORIES=recovery.SOURCE_REPOSITORIES)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.work = tempfile.TemporaryDirectory(prefix='darling-server-recovery-files-')
        self.addCleanup(self.work.cleanup)
        base = Path(self.work.name)
        self.args = SimpleNamespace(checkout=self.fixture.root,
            root_commit=self.fixture.commits[''], server_commit=self.fixture.commits[recovery.SERVER],
            work=base / 'work', evidence=base / 'evidence', raw_log=base / 'job.log',
            workflow=base / 'workflow.json')

    def model(self):
        sources = self.fixture.sources
        tools = {name: {'path': '/usr/bin/' + name, 'resolved_path': '/usr/bin/' + name,
                        'version': 'offline tool identity control', **reference(name.encode())}
                 for name in recovery.TOOLS}
        binaries = {name: {'built': reference(('unexecuted built ' + name).encode()),
                           'packaged': reference(('unexecuted packaged ' + name).encode())}
                    for name in recovery.BINARIES}
        runtime = {'format': 1, 'libraries': {'ld-linux-x86-64.so.2': {
            'source_path': '/usr/lib/ld-linux-x86-64.so.2', **reference(b'unexecuted loader')}},
            'ldd_output_sha256': {name: recovery.sha(name.encode()) for name in recovery.BINARIES}}
        compiled = {name: copy.deepcopy(sources['files'][name]) for name in recovery.REQUIRED_COMPILED}
        for name in (recovery.SERVER + '/duct-tape/src/task.c', recovery.BOOTSTRAP + '/migcom.tproj/mig.c'):
            compiled[name] = copy.deepcopy(sources['files'][name])
        generated = {name: reference(('unexecuted generated ' + name).encode())
                     for name in (*recovery.REQUIRED_GENERATED, 'CMakeFiles/native.dir/link.txt',
                                  'CMakeFiles/native.dir/flags.make')}
        configuration = {'commands': [
            ['/usr/bin/cmake', '-S', '/pinned/checkout/' + recovery.BUILD_MODULE, '-B', '/native/build',
             '-G', 'Unix Makefiles', '-DDARLING_CHECKOUT=/pinned/checkout',
             '-DCMAKE_C_COMPILER=/usr/bin/clang', '-DCMAKE_CXX_COMPILER=/usr/bin/clang++',
             '-DCMAKE_BUILD_TYPE=Release', '-DDSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION=OFF'],
            ['/usr/bin/cmake', '--build', '/native/build', '--parallel', '4',
             '--target', 'darlingserver', 'server-startup-test']],
            'target_summary': {'production': '/native/build/' + recovery.SERVER + '/darlingserver',
                'fixture': '/native/build/server-startup-test', 'production_source_count': 40}}
        inventory = {'format': 1, 'sources': sources, 'tools': tools, 'configuration': configuration,
            'compiled_project_inputs': compiled, 'generated_inputs': generated,
            'system_inputs': {'/usr/include/stdio.h': {'resolved_path': '/usr/include/stdio.h',
                                                     **reference(b'unexecuted system header')}},
            'binaries': binaries, 'runtime': runtime}
        return inventory

    def package(self, inventory=None, receipt_changes=None, binding_changes=None, vm_runtime=None, write=True):
        inventory = self.model() if inventory is None else inventory
        runtime_raw = recovery.encoded(inventory['runtime'])
        inventory_raw = recovery.encoded(inventory)
        receipt = {'format': 1, 'kind': 'actual-native-server-build',
            'root_commit': self.args.root_commit, 'server_commit': self.args.server_commit,
            'bootstrap_commit': self.fixture.commits[recovery.BOOTSTRAP],
            'source_digest': recovery.sha(recovery.encoded(inventory['sources'])),
            'build_inventory': reference(inventory_raw), 'runtime_manifest': reference(runtime_raw),
            'binaries': copy.deepcopy(inventory['binaries']), 'source_files': len(inventory['sources']['files']),
            'compiled_project_inputs': len(inventory['compiled_project_inputs']),
            'generated_inputs': len(inventory['generated_inputs']), 'system_inputs': len(inventory['system_inputs']),
            'elapsed_seconds': 0.5, 'production_sources': 40, 'stubs': False,
            'runtime_executed': False, 'darwin_guest_qualified': False, 'launchd_qualified': False}
        receipt.update(receipt_changes or {})
        receipt_raw = recovery.encoded(receipt)
        binding = {key: receipt[key] for key in ('root_commit', 'server_commit', 'bootstrap_commit',
            'source_digest', 'build_inventory', 'runtime_manifest')}
        binding.update(format=1, build_receipt=reference(receipt_raw),
                       binaries={name: row['packaged'] for name, row in inventory['binaries'].items()})
        binding.update(binding_changes or {})
        contract = {'format': 4, 'server_startup': binding,
                    'runtime_files': inventory['runtime']['libraries'] if vm_runtime is None else vm_runtime}
        groups = dict(zip(recovery.BUILD_FILES, (inventory_raw, receipt_raw, runtime_raw)))
        if write:
            for parent in (self.args.work, self.args.evidence):
                for name, raw in groups.items():
                    path = parent / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(raw)
        return contract, groups

    def extraction_groups(self):
        contract, groups = self.package(write=False)
        native = {'status': 'failed', **{name: False for name in recovery.selection.OUTCOMES}}
        guest_outputs = {'native.json': recovery.encoded(native), 'native.stderr': b'offline model\n',
            'guest-report.json': recovery.encoded({'status': 'failed'}),
            'sources-before.json': b'{"offline-source":true}\n', 'sources-after.json': b'{"offline-source":true}\n',
            'tools-before.json': b'{"offline-tools":true}\n', 'tools-after.json': b'{"offline-tools":true}\n'}
        host = {'status': 'failed', 'transport': {'files': {
            name: {'status': 'extracted', **reference(raw)} for name, raw in guest_outputs.items()}}}
        groups.update({'report.json': recovery.encoded(host), 'build-report.json': b'{}\n',
            'guest-input.json': recovery.encoded(contract), 'probe-runtime.json': b'{}\n',
            'sources-before.json': guest_outputs['sources-before.json'],
            'sources-after.json': guest_outputs['sources-after.json'],
            'tools-before.json': b'{"host-tools":true}\n', 'tools-after.json': b'{"host-tools":true}\n'})
        groups.update({'guest/' + name: raw for name, raw in guest_outputs.items()})
        return groups, guest_outputs, host

    @staticmethod
    def grouped_log(groups, inventory_separator=b'\n'):
        return b''.join(('::group::composefs-authority-linux73/' + name + '\n').encode() + raw +
                       (inventory_separator if name == recovery.BUILD_FILES[0] else b'\n') +
                       b'::endgroup::\n' for name, raw in groups.items())

    def test_complete_git_and_build_model_has_explicit_nonexecution_scope(self):
        contract, _ = self.package()
        proof = recovery.build_evidence(self.args, contract, self.builder)
        self.assertEqual(set(proof['repositories']), {name or '.' for name in recovery.SOURCE_REPOSITORIES})
        self.assertTrue(proof['validated'])
        self.assertFalse(proof['binary_reproduced'])
        self.assertFalse(proof['generated_bytes_preserved'])
        self.assertFalse(proof['readonly_transport_sources_checked'])
        self.assertFalse(proof['readonly_adapter_sources_checked'])

    def test_readonly_transport_requires_its_actual_compiled_source_closure(self):
        inventory = self.model()
        for name in recovery.REQUIRED_READONLY_COMPILED:
            inventory['compiled_project_inputs'][name] = copy.deepcopy(inventory['sources']['files'][name])
        contract, _ = self.package(inventory)
        proof = recovery.build_evidence(self.args, contract, self.builder, readonly_transport=True)
        self.assertTrue(proof['readonly_transport_sources_checked'])
        self.assertFalse(proof['binary_reproduced'])
        for name in recovery.REQUIRED_READONLY_COMPILED:
            changed = copy.deepcopy(inventory)
            del changed['compiled_project_inputs'][name]
            contract, _ = self.package(changed)
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'transport compilation is absent'):
                recovery.build_evidence(self.args, contract, self.builder, readonly_transport=True)

    def test_legacy_server_build_cannot_be_promoted_to_readonly_transport(self):
        contract, _ = self.package()
        self.assertTrue(recovery.build_evidence(self.args, contract, self.builder)['validated'])
        with self.assertRaisesRegex(ValueError, 'transport compilation is absent'):
            recovery.build_evidence(self.args, contract, self.builder, readonly_transport=True)

    def test_adapter_join_requires_actual_xnu_source_and_header_compilation(self):
        inventory = self.model()
        for name in (*recovery.REQUIRED_READONLY_COMPILED, *recovery.REQUIRED_READONLY_ADAPTER_COMPILED):
            inventory['compiled_project_inputs'][name] = copy.deepcopy(inventory['sources']['files'][name])
        contract, _ = self.package(inventory)
        proof = recovery.build_evidence(self.args, contract, self.builder,
                                        readonly_transport=True, readonly_adapter=True)
        self.assertTrue(proof['readonly_adapter_sources_checked'])
        self.assertFalse(proof['binary_reproduced'])
        for name in recovery.REQUIRED_READONLY_ADAPTER_COMPILED:
            changed = copy.deepcopy(inventory)
            del changed['compiled_project_inputs'][name]
            contract, _ = self.package(changed)
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'adapter compilation is absent'):
                recovery.build_evidence(self.args, contract, self.builder,
                                        readonly_transport=True, readonly_adapter=True)
        contract, _ = self.package(inventory)
        with self.assertRaisesRegex(ValueError, 'adapter compilation is absent'):
            recovery.build_evidence(self.args, contract, self.builder, readonly_adapter=True)

    def test_counted_memory_and_owned_pipe_require_their_compiled_inputs(self):
        inventory = self.model()
        for name in (*recovery.REQUIRED_READONLY_COMPILED, *recovery.REQUIRED_READONLY_ADAPTER_COMPILED,
                     *recovery.REQUIRED_READONLY_MEMORY_COMPILED, *recovery.REQUIRED_NATIVE_PIPE_COMPILED):
            inventory['compiled_project_inputs'][name] = copy.deepcopy(inventory['sources']['files'][name])
        flags = dict(readonly_transport=True, readonly_adapter=True, readonly_memory=True, native_pipes=True)
        contract, _ = self.package(inventory)
        proof = recovery.build_evidence(self.args, contract, self.builder, **flags)
        self.assertTrue(proof['readonly_memory_sources_checked'])
        self.assertTrue(proof['native_pipe_sources_checked'])
        for name in (*recovery.REQUIRED_READONLY_MEMORY_COMPILED, *recovery.REQUIRED_NATIVE_PIPE_COMPILED):
            changed = copy.deepcopy(inventory)
            del changed['compiled_project_inputs'][name]
            contract, _ = self.package(changed)
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'compilation is absent'):
                recovery.build_evidence(self.args, contract, self.builder, **flags)
        contract, _ = self.package()
        for flag in ('readonly_memory', 'native_pipes'):
            with self.subTest(flag=flag), self.assertRaisesRegex(ValueError, 'compilation is absent'):
                recovery.build_evidence(self.args, contract, self.builder, **{flag: True})

    def initial_model(self):
        self.fixture = GitSources(Path(self.work.name) / 'initial-checkout', initial_macho=True)
        self.args.checkout = self.fixture.root
        self.args.root_commit = self.fixture.commits['']
        self.args.server_commit = self.fixture.commits[recovery.SERVER]
        self.builder = SimpleNamespace(SOURCE_ROOTS=recovery.SOURCE_ROOTS,
            SOURCE_REPOSITORIES=recovery.SOURCE_REPOSITORIES,
            INITIAL_MACHO_SOURCE_ROOTS=recovery.INITIAL_MACHO_SOURCE_ROOTS)
        inventory = self.model()
        for name in recovery.REQUIRED_INITIAL_MACHO_COMPILED:
            inventory['compiled_project_inputs'][name] = copy.deepcopy(inventory['sources']['files'][name])
        configuration = inventory['configuration']
        configuration['commands'][0].append('-DDARLING_INITIAL_MACHO_FIXTURE=ON')
        configuration['commands'][1].append('initial-macho-test')
        configuration['target_summary']['initial_fixture'] = '/native/build/initial-macho-test'
        runtime = copy.deepcopy(inventory['runtime'])
        runtime['ldd_output_sha256'] = {'initial-macho-test': recovery.sha(b'unexecuted initial inspection')}
        inventory['initial_macho'] = {'fixture': {'built': reference(b'unexecuted initial built'),
            'packaged': reference(b'unexecuted initial packaged')}, 'runtime': runtime, 'shared_sources': 39}
        return inventory

    def test_optional_initial_build_has_explicit_closure_targets_and_runtime(self):
        inventory = self.initial_model()
        contract, _ = self.package(inventory)
        with self.assertRaisesRegex(ValueError, 'inventory schema differs'):
            recovery.build_evidence(self.args, contract, self.builder)
        contract.update(format=5, initial_macho={'offline-model': True})
        proof = recovery.build_evidence(self.args, contract, self.builder)
        self.assertEqual(proof['initial_macho_native_build'], inventory['initial_macho'])
        for change in ('source', 'configure', 'target', 'count', 'runtime'):
            altered = copy.deepcopy(inventory)
            if change == 'source':
                del altered['compiled_project_inputs'][recovery.REQUIRED_INITIAL_MACHO_COMPILED[0]]
            elif change == 'configure':
                altered['configuration']['commands'][0].pop()
            elif change == 'target':
                altered['configuration']['target_summary']['initial_fixture'] = '/foreign/initial-macho-test'
            elif change == 'count':
                altered['initial_macho']['shared_sources'] -= 1
            else:
                altered['initial_macho']['runtime']['libraries']['ld-linux-x86-64.so.2']['sha256'] = 'a' * 64
            contract, _ = self.package(altered)
            contract.update(format=5, initial_macho={'offline-model': True})
            with self.subTest(change=change), self.assertRaises(ValueError):
                recovery.build_evidence(self.args, contract, self.builder)

    def deallocation_model(self):
        inventory = self.initial_model()
        for name in recovery.REQUIRED_NATIVE_DEALLOCATION_COMPILED:
            inventory['compiled_project_inputs'][name] = copy.deepcopy(inventory['sources']['files'][name])
        links, objects = {}, {}
        for name, path in (('production', recovery.SERVER + '/CMakeFiles/darlingserver.dir/link.txt'),
                           ('fixture', 'CMakeFiles/initial-macho-test.dir/link.txt')):
            links[name] = reference(('unexecuted link ' + name).encode())
            inventory['generated_inputs'][path] = copy.deepcopy(links[name])
        for name in ('task', 'thread'):
            path = recovery.SERVER + '/duct-tape/CMakeFiles/darlingserver_duct_tape.dir/src/' + name + '.c.o'
            identity = reference(('unexecuted object ' + name).encode())
            objects[name] = {'path': path, **identity, 'free_relocations': 1}
            inventory['generated_inputs'][path] = identity
        symbols = ('dtape_task_destroy', 'dtape_thread_destroy')
        inventory['initial_macho']['native_deallocation_link'] = {
            'format': 1, 'mechanism': 'gnu-ld-wrap-free',
            'tool': {'path': '/usr/bin/objdump', 'resolved_path': '/usr/bin/x86_64-linux-gnu-objdump',
                     'version': 'offline inspection tool control', **reference(b'unexecuted objdump')},
            'binaries': {'production': inventory['binaries']['darlingserver']['built'],
                         'fixture': inventory['initial_macho']['fixture']['built']},
            'link_commands': links, 'objects': objects,
            'calls': {'production': {symbol: ['free@plt'] for symbol in symbols},
                      'fixture': {symbol: ['__wrap_free'] for symbol in symbols}, 'forwarder': ['free@plt']},
            'inspections': {name: reference(('unexecuted inspection ' + name).encode())
                for name in ('task-relocations', 'thread-relocations', 'fixture-forwarder',
                             *(target + '-' + symbol for target in ('production', 'fixture') for symbol in symbols))}}
        inventory['generated_inputs']['native-deallocation-link.json'] = reference(
            recovery.encoded(inventory['initial_macho']['native_deallocation_link']))
        return inventory

    def test_native_deallocation_proof_is_optional_for_history_required_by_new_selection(self):
        inventory = self.deallocation_model()
        contract, _ = self.package(inventory)
        contract.update(format=5, initial_macho={'offline-model': True})
        proof = recovery.build_evidence(self.args, contract, self.builder)
        self.assertFalse(proof['binary_reproduced'])
        for selection in ('predecessor_native_destruction', 'ordinary_inverse_lifetime'):
            contract['initial_macho'] = {selection: True}
            with self.subTest(selection=selection):
                self.assertTrue(recovery.build_evidence(self.args, contract, self.builder)['validated'])
        del inventory['initial_macho']['native_deallocation_link']
        contract, _ = self.package(inventory)
        contract.update(format=5, initial_macho={'offline-model': True})
        self.assertTrue(recovery.build_evidence(self.args, contract, self.builder)['validated'])
        for selection in ('predecessor_native_destruction', 'ordinary_inverse_lifetime'):
            contract['initial_macho'] = {selection: True}
            with self.subTest(selection=selection), self.assertRaisesRegex(
                    ValueError, 'lacks its bound native allocator link proof'):
                recovery.build_evidence(self.args, contract, self.builder)

    def test_native_deallocation_proof_requires_exact_binary_object_link_and_allocator_routes(self):
        inventory = self.deallocation_model()
        for change in ('binary', 'tool', 'compiled-source', 'object', 'object-path', 'relocations', 'link',
                       'fixture-route', 'production-route', 'forwarder', 'inspection', 'extra-claim', 'projection'):
            altered = copy.deepcopy(inventory)
            proof = altered['initial_macho']['native_deallocation_link']
            if change == 'binary': proof['binaries']['fixture'] = reference(b'foreign binary')
            elif change == 'tool': proof['tool']['sha256'] = 'not-a-digest'
            elif change == 'compiled-source':
                del altered['compiled_project_inputs'][recovery.REQUIRED_NATIVE_DEALLOCATION_COMPILED[0]]
            elif change == 'object': proof['objects']['task']['sha256'] = 'a' * 64
            elif change == 'object-path': proof['objects']['task']['path'] = proof['objects']['thread']['path']
            elif change == 'relocations': proof['objects']['task']['free_relocations'] = 0
            elif change == 'link': proof['link_commands']['fixture'] = reference(b'foreign link')
            elif change == 'fixture-route': proof['calls']['fixture']['dtape_task_destroy'] = ['free@plt']
            elif change == 'production-route': proof['calls']['production']['dtape_thread_destroy'] = ['__wrap_free']
            elif change == 'forwarder': proof['calls']['forwarder'] = ['__wrap_free']
            elif change == 'inspection': del proof['inspections']['fixture-forwarder']
            elif change == 'projection':
                altered['generated_inputs']['native-deallocation-link.json'] = reference(b'foreign projection')
            else: proof['native_destruction_observed'] = True
            if change != 'projection':
                altered['generated_inputs']['native-deallocation-link.json'] = reference(recovery.encoded(proof))
            contract, _ = self.package(altered)
            contract.update(format=5, initial_macho={'predecessor_native_destruction': True})
            with self.subTest(change=change), self.assertRaises(ValueError):
                recovery.build_evidence(self.args, contract, self.builder)

    def submission_model(self):
        inventory = self.initial_model()
        for name in recovery.REQUIRED_NATIVE_SUBMISSION_COMPILED:
            inventory['compiled_project_inputs'][name] = copy.deepcopy(inventory['sources']['files'][name])
        links, objects = {}, {}
        for name, path in (('production', recovery.SERVER + '/CMakeFiles/darlingserver.dir/link.txt'),
                           ('fixture', 'CMakeFiles/initial-macho-test.dir/link.txt')):
            links[name] = reference(('unexecuted submission link ' + name).encode())
            inventory['generated_inputs'][path] = copy.deepcopy(links[name])
        symbols, callers = recovery.SUBMISSION_SYMBOLS, recovery.SUBMISSION_CALLERS
        begin = callers['capture'][1]
        definitions = {'process': [begin], 'thread': [symbols['submission'], symbols['reply_entry']],
            'call': [symbols['request'], recovery.EXEC_CHECKIN_SYMBOL, recovery.EXEC_STARTUP_SYMBOL],
            'message': [callers['reply'][1]], 'server': [callers['request'][1]]}
        relocations = {'process': [symbols['submission']], 'thread': [], 'call': [begin, symbols['reply_entry']],
                      'message': [symbols['reply']], 'server': [symbols['request']]}
        for kind in ('production', 'fixture'):
            prefix = recovery.SERVER + '/CMakeFiles/darlingserver.dir/src/' if kind == 'production' else \
                'CMakeFiles/initial-macho-test.dir/model/' + recovery.SERVER + '/src/'
            for name in definitions:
                label = kind + '-' + name
                path, identity = prefix + name + '.cpp.o', reference(('unexecuted object ' + label).encode())
                objects[label] = {'path': path, **identity, 'definitions': list(definitions[name]),
                                  'relocations': {symbol: 1 for symbol in relocations[name]}}
                inventory['generated_inputs'][path] = identity
        path = 'CMakeFiles/initial_macho_submission_observer.dir/model/' + \
            'tools/upstream-sudo/initial-macho/native-submission-observer.cpp.o'
        identity = reference(b'unexecuted submission observer object')
        objects['observer'] = {'path': path, **identity,
            'relocations': {'__real_' + symbol: 1 for symbol in symbols.values()},
            'definitions': ['__wrap_' + symbol for symbol in symbols.values()]}
        inventory['generated_inputs'][path] = identity
        calls = {}
        for kind in ('production', 'fixture'):
            calls[kind] = {name: {'symbol': caller,
                'targets': [('__wrap_' if kind == 'fixture' else '') + symbols[called]]}
                for name, (_, caller, called) in callers.items()}
            calls[kind]['dispatch'] = {'symbol': recovery.EXEC_CHECKIN_SYMBOL, 'targets': [begin]}
        calls['forwarders'] = {name: {'symbol': '__wrap_' + symbol, 'targets': [symbol]}
                               for name, symbol in symbols.items()}
        reply_entry_routes = {kind: {'dispatch': {'symbol': recovery.EXEC_STARTUP_SYMBOL,
            'targets': [('__wrap_' if kind == 'fixture' else '') + symbols['reply_entry']]}, 'outlined': None}
            for kind in ('production', 'fixture')}
        inspections = tuple(label + suffix for label in objects for suffix in ('-relocations', '-symbols')) + \
            ('production-symbols', 'fixture-symbols') + tuple(kind + '-' + name
                for kind in ('production', 'fixture') for name in (*callers, 'dispatch')) + \
            tuple('forwarder-' + name for name in symbols) + tuple(
                kind + '-reply-entry-dispatch' for kind in ('production', 'fixture'))
        proof = {'format': 2, 'mechanism': 'gnu-ld-wrap-submission-rpc', 'wrapped_symbols': copy.deepcopy(symbols),
            'tool': {'path': '/usr/bin/objdump', 'resolved_path': '/usr/bin/x86_64-linux-gnu-objdump',
                     'version': 'offline submission tool control', **reference(b'unexecuted objdump')},
            'binaries': {'production': inventory['binaries']['darlingserver']['built'],
                         'fixture': inventory['initial_macho']['fixture']['built']},
            'link_commands': links,
            'sources': {name: {key: inventory['sources']['files'][name][key] for key in ('bytes', 'sha256')}
                        for name in recovery.REQUIRED_NATIVE_SUBMISSION_COMPILED},
            'objects': objects, 'calls': calls, 'reply_entry_routes': reply_entry_routes,
            'inspections': {name: reference(('unexecuted inspection ' + name).encode()) for name in inspections}}
        inventory['initial_macho']['native_submission_link'] = proof
        inventory['generated_inputs']['native-submission-link.json'] = reference(recovery.encoded(proof))
        return inventory

    def test_native_submission_proof_is_optional_for_history_required_by_refusal_selection(self):
        inventory = self.submission_model()
        contract, _ = self.package(inventory)
        contract.update(format=5, initial_macho={'ordinary_replacement_refusal': True})
        result = recovery.build_evidence(self.args, contract, self.builder)
        self.assertTrue(result['validated'])
        self.assertFalse(result['binary_reproduced'])
        self.assertEqual(result['initial_macho_native_build'], inventory['initial_macho'])
        for invalid in (None, 0, 1, 'true'):
            contract['initial_macho'] = {'ordinary_replacement_refusal': invalid}
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, 'selected replacement refusal'):
                recovery.build_evidence(self.args, contract, self.builder)
        for other in ('ordinary_replacement_closed_stderr', 'ordinary_context_lifecycle',
                      'predecessor_native_destruction', 'ordinary_inverse_lifetime'):
            contract['initial_macho'] = {'ordinary_replacement_refusal': True, other: True}
            with self.subTest(other=other), self.assertRaises(ValueError):
                recovery.build_evidence(self.args, contract, self.builder)
        del inventory['initial_macho']['native_submission_link']
        del inventory['generated_inputs']['native-submission-link.json']
        contract, _ = self.package(inventory)
        contract.update(format=5, initial_macho={'offline-model': True})
        self.assertTrue(recovery.build_evidence(self.args, contract, self.builder)['validated'])
        contract['initial_macho'] = {'ordinary_replacement_refusal': False}
        self.assertTrue(recovery.build_evidence(self.args, contract, self.builder)['validated'])
        contract['initial_macho'] = {'ordinary_replacement_refusal': True}
        with self.assertRaisesRegex(ValueError, 'selected replacement refusal lacks its bound native submission link proof'):
            recovery.build_evidence(self.args, contract, self.builder)

    def test_shared_object_receipt_requires_matching_pairs(self):
        inventory = self.submission_model()
        initial = inventory['initial_macho']
        proof = initial['native_submission_link']
        proof['format'] = 3
        for name in ('call', 'message', 'process', 'server', 'thread'):
            row = proof['objects']['production-' + name]
            row['path'] = 'CMakeFiles/server_common.dir/src/' + name + '.cpp.o'
            inventory['generated_inputs'][row['path']] = {k: row[k] for k in ('bytes', 'sha256')}
            proof['objects']['fixture-' + name] = copy.deepcopy(row)
        def verify():
            inventory['generated_inputs']['native-submission-link.json'] = reference(recovery.encoded(proof))
            recovery.native_submission_evidence(proof, inventory, initial)
        verify()
        proof['objects']['fixture-call']['path'] = 'CMakeFiles/server_common.dir/other/call.cpp.o'
        with self.assertRaisesRegex(ValueError, 'shared Server object differs'):
            verify()

    def test_native_submission_proof_requires_exact_sources_objects_and_real_routes(self):
        inventory = self.submission_model()
        for change in ('binary', 'tool', 'symbols', 'source', 'source-membership', 'compiled-source', 'link',
                       'object', 'object-target', 'object-source', 'definitions', 'relocations', 'boolean-count',
                       'production-route', 'fixture-route', 'request-route', 'reply-route', 'dispatch',
                       'forwarder', 'inspection', 'projection', 'extra-claim'):
            altered = copy.deepcopy(inventory)
            proof = altered['initial_macho']['native_submission_link']
            if change == 'binary': proof['binaries']['fixture'] = reference(b'foreign binary')
            elif change == 'tool': proof['tool']['sha256'] = 'not-a-digest'
            elif change == 'symbols': proof['wrapped_symbols']['reply'] = 'unbound_send'
            elif change == 'source': proof['sources'][recovery.REQUIRED_NATIVE_SUBMISSION_COMPILED[0]]['sha256'] = 'a' * 64
            elif change == 'source-membership': del proof['sources'][recovery.REQUIRED_NATIVE_SUBMISSION_COMPILED[-1]]
            elif change == 'compiled-source':
                del altered['compiled_project_inputs'][recovery.REQUIRED_NATIVE_SUBMISSION_COMPILED[-1]]
            elif change == 'link': proof['link_commands']['fixture'] = reference(b'foreign link')
            elif change == 'object': proof['objects']['fixture-process']['sha256'] = 'a' * 64
            elif change == 'object-target':
                proof['objects']['fixture-process']['path'] = proof['objects']['production-process']['path']
            elif change == 'object-source':
                row = proof['objects']['fixture-process']
                old_path = row['path']
                row['path'] = old_path.rsplit('/', 1)[0] + '/unbound.cpp.o'
                altered['generated_inputs'][row['path']] = altered['generated_inputs'].pop(old_path)
            elif change == 'definitions': proof['objects']['fixture-call']['definitions'].pop()
            elif change in ('relocations', 'boolean-count'):
                proof['objects']['fixture-process']['relocations'][recovery.SUBMISSION_SYMBOLS['submission']] = \
                    True if change == 'boolean-count' else 0
            elif change == 'production-route':
                proof['calls']['production']['capture']['targets'] = ['__wrap_' + recovery.SUBMISSION_SYMBOLS['submission']]
            elif change == 'fixture-route':
                proof['calls']['fixture']['capture']['targets'] = [recovery.SUBMISSION_SYMBOLS['submission']]
            elif change == 'request-route':
                proof['calls']['fixture']['request']['targets'] = [recovery.SUBMISSION_SYMBOLS['request']]
            elif change == 'reply-route': proof['calls']['fixture']['reply']['targets'] = ['sendmmsg@plt']
            elif change == 'dispatch': proof['calls']['fixture']['dispatch']['targets'] = ['unbound_capture']
            elif change == 'forwarder': proof['calls']['forwarders']['reply']['targets'] = ['__wrap_sendmmsg']
            elif change == 'inspection': del proof['inspections']['fixture-symbols']
            elif change == 'projection':
                altered['generated_inputs']['native-submission-link.json'] = reference(b'foreign projection')
            else: proof['refusal_observed'] = True
            if change != 'projection':
                altered['generated_inputs']['native-submission-link.json'] = reference(recovery.encoded(proof))
            contract, _ = self.package(altered)
            contract.update(format=5, initial_macho={'ordinary_replacement_refusal': True})
            with self.subTest(change=change), self.assertRaises(ValueError):
                recovery.build_evidence(self.args, contract, self.builder)

    def test_native_reply_entry_accepts_only_the_exact_generated_helper_hop(self):
        # These are offline proof-schema controls, not native observer execution.
        inventory = self.submission_model()
        proof = inventory['initial_macho']['native_submission_link']
        helper = recovery.EXEC_STARTUP_REPLY_SYMBOL
        for kind in ('production', 'fixture'):
            route = proof['reply_entry_routes'][kind]
            route['outlined'] = {'symbol': helper, 'targets': route['dispatch']['targets']}
            route['dispatch']['targets'] = [helper]
            proof['objects'][kind + '-call']['definitions'].append(helper)
            proof['inspections'][kind + '-reply-entry-outlined'] = reference(b'unexecuted outlined inspection')
        inventory['generated_inputs']['native-submission-link.json'] = reference(recovery.encoded(proof))
        contract, _ = self.package(inventory)
        contract.update(format=5, initial_macho={'ordinary_replacement': True, 'ordinary_returning_exec': True})
        self.assertTrue(recovery.build_evidence(self.args, contract, self.builder)['validated'])
        for change in ('old-format', 'foreign-helper', 'wrong-target', 'unused-helper', 'extraneous-edge',
                       'missing-definition', 'missing-inspection'):
            altered = copy.deepcopy(inventory)
            value = altered['initial_macho']['native_submission_link']
            route = value['reply_entry_routes']['fixture']
            if change == 'old-format': value['format'] = 1
            elif change == 'foreign-helper': route['outlined']['symbol'] = 'unbound_reply_helper'
            elif change == 'wrong-target': route['outlined']['targets'] = [recovery.SUBMISSION_SYMBOLS['reply_entry']]
            elif change == 'unused-helper':
                route['dispatch']['targets'] = ['__wrap_' + recovery.SUBMISSION_SYMBOLS['reply_entry']]
            elif change == 'extraneous-edge':
                route['dispatch']['targets'] = sorted([helper, 'unbound_reply_helper'])
            elif change == 'missing-definition': value['objects']['fixture-call']['definitions'].remove(helper)
            else: del value['inspections']['fixture-reply-entry-outlined']
            altered['generated_inputs']['native-submission-link.json'] = reference(recovery.encoded(value))
            changed_contract, _ = self.package(altered)
            changed_contract.update(format=5, initial_macho={
                'ordinary_replacement': True, 'ordinary_returning_exec': True})
            with self.subTest(change=change), self.assertRaises(ValueError):
                recovery.build_evidence(self.args, changed_contract, self.builder)

    def test_returning_exec_recovery_requires_separate_profile_and_submission_build_proof(self):
        # These source/build models validate packaging only, never guest cancellation.
        inventory = self.submission_model()
        contract, _ = self.package(inventory)
        selection = {'ordinary_replacement': True, 'ordinary_returning_exec': True}
        contract.update(format=5, initial_macho=selection)
        result = recovery.build_evidence(self.args, contract, self.builder)
        self.assertTrue(result['validated'])
        self.assertFalse(result['binary_reproduced'])
        for change in ({'ordinary_replacement': False}, {'ordinary_returning_exec': 1},
                       {'ordinary_returning_exec': None}, {'ordinary_replacement_closed_stderr': True},
                       {'ordinary_context_lifecycle': True}, {'predecessor_native_destruction': True},
                       {'ordinary_inverse_lifetime': True}, {'ordinary_replacement_refusal': True}):
            contract['initial_macho'] = {**selection, **change}
            with self.subTest(change=change), self.assertRaises(ValueError):
                recovery.build_evidence(self.args, contract, self.builder)
        del inventory['initial_macho']['native_submission_link']
        del inventory['generated_inputs']['native-submission-link.json']
        contract, _ = self.package(inventory)
        contract.update(format=5, initial_macho=selection)
        with self.assertRaisesRegex(ValueError, 'selected returning exec lacks its bound native submission link proof'):
            recovery.build_evidence(self.args, contract, self.builder)

    def test_pinned_xnu_image_names_retain_exact_git_blob_binding(self):
        entries = recovery.tree_files(self.fixture.root / 'src/external/xnu',
                                      self.fixture.commits['src/external/xnu'])
        self.assertTrue(set(XNU_ART_PATHS).issubset(entries))
        self.assertTrue(all(entries[name][0] == '100644' for name in XNU_ART_PATHS))
        contract, _ = self.package()
        self.assertTrue(recovery.build_evidence(self.args, contract, self.builder)['validated'])
        name = 'src/external/xnu/' + XNU_ART_PATHS[0]
        for alteration in ('omit', 'substitute', 'symlink'):
            with self.subTest(alteration=alteration):
                inventory = self.model()
                if alteration == 'omit':
                    del inventory['sources']['files'][name]
                elif alteration == 'substitute':
                    inventory['sources']['files'][name] = {'kind': 'file', **reference(b'foreign image bytes')}
                else:
                    inventory['sources']['files'][name] = {'kind': 'symlink', 'target': 'different.png',
                                                          'sha256': recovery.sha(b'different.png')}
                contract, _ = self.package(inventory)
                with self.assertRaisesRegex(ValueError, 'Git source content or kind differs'):
                    recovery.build_evidence(self.args, contract, self.builder)

    def test_git_name_extension_preserves_path_and_generated_input_refusals(self):
        for value in ('', None, '/asset@2x.png', '../asset@2x.png', 'dir/../asset@2x.png',
                      'dir/./asset@2x.png', 'dir//asset@2x.png', 'dir/asset@2x.png/',
                      'dir/asset@2x.png/..', 'dir/asset @2x.png', 'dir/asset:@2x.png',
                      'dir/asset\\@2x.png', 'dir/asset\n@2x.png', 'dir/asset\x00@2x.png',
                      'dir/asset$@2x.png', 'dir/asset;@2x.png', 'a' * 4097):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, 'path is unsafe'):
                    recovery.relative_path(value, 'Git source', git_source=True)
        for name in XNU_ART_PATHS:
            with self.subTest(frozen_name=name):
                with self.assertRaisesRegex(ValueError, 'path is unsafe'):
                    recovery.relative_path(name, 'frozen source')
        inventory = self.model()
        inventory['generated_inputs']['CMakeFiles/native.dir/asset@2x.o'] = reference(b'generated model')
        contract, _ = self.package(inventory)
        with self.assertRaisesRegex(ValueError, 'generated native input path is unsafe'):
            recovery.build_evidence(self.args, contract, self.builder)

    def test_coherent_source_substitution_still_fails_against_exact_git_blob(self):
        inventory = self.model()
        name = recovery.SERVER + '/src/process.cpp'
        inventory['sources']['files'][name] = {'kind': 'file', **reference(b'substituted source')}
        inventory['compiled_project_inputs'][name] = inventory['sources']['files'][name]
        contract, _ = self.package(inventory)
        with self.assertRaisesRegex(ValueError, 'Git source content or kind differs'):
            recovery.build_evidence(self.args, contract, self.builder)

    def test_omitted_unused_source_extra_source_and_changed_symlink_are_refused(self):
        for alteration in ('omit', 'extra', 'symlink'):
            with self.subTest(alteration=alteration):
                inventory = self.model()
                files = inventory['sources']['files']
                if alteration == 'omit':
                    del files['cmake/control-source.h']
                elif alteration == 'extra':
                    files['undeclared/native.c'] = {'kind': 'file', **reference(b'extra')}
                else:
                    files['src/include/control-link.h'] = {'kind': 'symlink', 'target': 'different.h',
                                                          'sha256': recovery.sha(b'different.h')}
                contract, _ = self.package(inventory)
                with self.assertRaisesRegex(ValueError, 'Git source (content or kind|membership) differs'):
                    recovery.build_evidence(self.args, contract, self.builder)

    def test_dependency_gitlinks_and_repository_trees_are_independent_authority(self):
        for alteration in ('bootstrap', 'xnu-tree'):
            with self.subTest(alteration=alteration):
                inventory = self.model()
                if alteration == 'bootstrap':
                    inventory['sources']['repositories'][recovery.BOOTSTRAP]['commit'] = 'a' * 40
                    contract, _ = self.package(inventory, receipt_changes={'bootstrap_commit': 'a' * 40})
                else:
                    inventory['sources']['repositories']['src/external/xnu']['tree'] = 'b' * 40
                    contract, _ = self.package(inventory)
                with self.assertRaisesRegex(ValueError, '(gitlink|tree) differs'):
                    recovery.build_evidence(self.args, contract, self.builder)

    def test_recovery_reads_the_selected_commit_not_changed_working_sources(self):
        path = self.fixture.root / recovery.SERVER / 'src/process.cpp'
        original = path.read_bytes()
        try:
            path.write_bytes(b'uncommitted unrelated work\n')
            contract, _ = self.package()
            self.assertTrue(recovery.build_evidence(self.args, contract, self.builder)['validated'])
        finally:
            path.write_bytes(original)

    def test_compiled_inputs_cannot_escape_or_omit_actual_process_source(self):
        for alteration in ('value', 'omit'):
            with self.subTest(alteration=alteration):
                inventory = self.model()
                name = recovery.SERVER + '/src/process.cpp'
                if alteration == 'value':
                    inventory['compiled_project_inputs'][name] = {'kind': 'file', **reference(b'unbound compiler input')}
                else:
                    del inventory['compiled_project_inputs'][name]
                contract, _ = self.package(inventory)
                with self.assertRaisesRegex(ValueError, '(compiled input escapes|compilation is absent)'):
                    recovery.build_evidence(self.args, contract, self.builder)

    def test_generated_inventory_requires_rpc_and_safe_relative_names(self):
        for alteration in ('rpc', 'escape'):
            with self.subTest(alteration=alteration):
                inventory = self.model()
                if alteration == 'rpc':
                    del inventory['generated_inputs'][recovery.SERVER + '/src/rpc.c']
                else:
                    inventory['generated_inputs']['../escape'] = reference(b'outside build')
                contract, _ = self.package(inventory)
                with self.assertRaisesRegex(ValueError, '(generated build inventory is incomplete|path is unsafe)'):
                    recovery.build_evidence(self.args, contract, self.builder)

    def test_binary_identity_and_runtime_payload_are_separately_bound(self):
        contract, _ = self.package(binding_changes={'binaries': {
            name: reference(b'another binary') for name in recovery.BINARIES}})
        with self.assertRaisesRegex(ValueError, 'packaged native binary identity differs'):
            recovery.build_evidence(self.args, contract, self.builder)
        contract, _ = self.package(vm_runtime={})
        with self.assertRaisesRegex(ValueError, 'runtime is absent from the actual VM payload'):
            recovery.build_evidence(self.args, contract, self.builder)

    def test_build_cannot_claim_execution_and_receipt_hashes_cannot_be_stale(self):
        contract, _ = self.package(receipt_changes={'runtime_executed': True})
        with self.assertRaisesRegex(ValueError, 'promotes execution'):
            recovery.build_evidence(self.args, contract, self.builder)
        contract, _ = self.package()
        changed = self.args.evidence / recovery.BUILD_FILES[0]
        changed.write_bytes(changed.read_bytes() + b' ')
        with self.assertRaisesRegex(ValueError, 'preserved native build bytes differ'):
            recovery.build_evidence(self.args, contract, self.builder)

    def test_host_group_parser_preserves_original_bytes_and_refuses_substitution_paths(self):
        _, groups = self.package(write=False)
        log = b''.join(('::group::composefs-authority-linux73/' + name + '\n').encode() + raw +
                       b'\n::endgroup::\n' for name, raw in groups.items())
        self.assertEqual(recovery.build_log_groups(log), groups)
        stamped = b''.join(b'2026-12-05T01:02:03.1234567Z ' + line for line in log.splitlines(keepends=True))
        self.assertEqual(recovery.build_log_groups(stamped), groups)
        with self.assertRaisesRegex(ValueError, 'duplicate native build evidence group'):
            recovery.build_log_groups(log + log)
        with self.assertRaisesRegex(ValueError, 'absent or truncated'):
            recovery.build_log_groups(log.rsplit(b'::endgroup::', 1)[0])
        with self.assertRaisesRegex(ValueError, 'unsafe evidence group'):
            recovery.build_log_groups(log + b'::group::composefs-authority-linux73/../escape\n{}\n\n::endgroup::\n')

    def test_actual_extractor_keeps_all_seven_guest_outputs_unchanged(self):
        groups, guest_outputs, host = self.extraction_groups()
        self.args.raw_log.write_bytes(self.grouped_log(groups))
        self.args.workflow.write_bytes(b'{"offline-model":true}\n')
        with contextlib.redirect_stdout(io.StringIO()):
            recovery.extract(self.args)
        extraction = recovery.read_json(self.args.work / 'extraction.json')
        recovery.selection.transport(self.args, host, extraction)
        self.assertEqual(len(extraction['guest_transport_reconciliation']), 7)
        for name, raw in guest_outputs.items():
            self.assertEqual((self.args.work / 'guest' / name).read_bytes(), raw)
        self.assertEqual({path.relative_to(self.args.evidence).as_posix()
                          for path in self.args.evidence.rglob('*') if path.is_file()}, set(recovery.ORIGINAL_FILES))

    def test_chunk_bom_timestamp_framing_preserves_exact_build_payloads(self):
        _, groups = self.package(write=False)
        timestamp = b'2026-12-05T02:31:45.0688137Z '
        plain = self.grouped_log(groups)
        stamped = b''.join(timestamp + line for line in plain.splitlines(keepends=True))
        stamped = stamped.replace(timestamp + b'\n', b'\xef\xbb\xbf' + timestamp + b'\n', 1)
        raw = b'\xef\xbb\xbf' + timestamp + b'runner log chunk\n' + stamped
        self.assertEqual(recovery.build_log_groups(raw), groups)
        self.assertEqual(recovery.transport_log(raw), 'runner log chunk\n' + plain.decode())

    def test_payload_bom_and_malformed_or_repeated_prefixes_are_refused(self):
        _, groups = self.package(write=False)
        timestamp = b'2026-12-05T02:31:45.0688137Z '
        for separator in (b'\xef\xbb\xbf\n', b'\xef\xbb\xbf2026-12-05T02:31:45Z\n',
                          timestamp + timestamp + b'\n', b'\xef\xbb\xbf\xef\xbb\xbf' + timestamp + b'\n',
                          b' ' + b'\xef\xbb\xbf' + timestamp + b'\n'):
            with self.subTest(separator=separator):
                with self.assertRaisesRegex(ValueError, '(payload|separator)'):
                    recovery.build_log_groups(self.grouped_log(groups, separator))
        changed = dict(groups)
        changed[recovery.BUILD_FILES[0]] = changed[recovery.BUILD_FILES[0]].replace(b'{', b'{\xef\xbb\xbf', 1)
        with self.assertRaisesRegex(ValueError, 'payload has a BOM'):
            recovery.build_log_groups(self.grouped_log(changed))
        changed = dict(groups)
        changed[recovery.BUILD_FILES[0]] = timestamp + timestamp + changed[recovery.BUILD_FILES[0]]
        with self.assertRaisesRegex(ValueError, 'repeated transport prefix'):
            recovery.build_log_groups(self.grouped_log(changed))

    def test_corrected_host_groups_keep_historical_copy_and_original_log(self):
        groups, guest_outputs, host = self.extraction_groups()
        prefix = b'\xef\xbb\xbf2026-12-05T02:31:45.0688137Z '
        raw_log = self.grouped_log(groups, prefix + b'\n')
        self.args.raw_log.write_bytes(raw_log)
        self.args.workflow.write_bytes(b'{"offline-model":true}\n')
        with contextlib.redirect_stdout(io.StringIO()):
            recovery.extract(self.args)
        self.assertEqual(self.args.raw_log.read_bytes(), raw_log)
        extraction = recovery.read_json(self.args.work / 'extraction.json')
        self.assertEqual(extraction['full_job_log_sha256'], recovery.sha(raw_log))
        recovery.selection.transport(self.args, host, extraction)
        for name in recovery.BUILD_FILES:
            self.assertEqual((self.args.work / name).read_bytes(), groups[name])
            self.assertEqual((self.args.evidence / name).read_bytes(), groups[name])
        historical = self.args.work / 'historical-build-groups' / recovery.BUILD_FILES[0]
        self.assertEqual(historical.read_bytes(), groups[recovery.BUILD_FILES[0]] + prefix)
        for name, raw in guest_outputs.items():
            self.assertEqual((self.args.work / 'guest' / name).read_bytes(), raw)
        self.assertEqual({path.relative_to(self.args.evidence).as_posix()
                          for path in self.args.evidence.rglob('*') if path.is_file()}, set(recovery.ORIGINAL_FILES))
        with self.assertRaisesRegex(ValueError, 'fresh evidence directory'):
            recovery.extract(self.args)
        self.assertEqual(historical.read_bytes(), groups[recovery.BUILD_FILES[0]] + prefix)

    def test_host_payload_hash_must_match_before_any_group_is_promoted(self):
        groups, _, _ = self.extraction_groups()
        name = recovery.BUILD_FILES[0]
        groups[name] = groups[name].replace(b'"format":1', b'"format":2', 1)
        raw_log = self.grouped_log(groups, b'\xef\xbb\xbf2026-12-05T02:31:45.0688137Z \n')
        self.args.raw_log.write_bytes(raw_log)
        self.args.workflow.write_bytes(b'{"offline-model":true}\n')
        with contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError, 'build_inventory bytes differ'):
                recovery.extract(self.args)
        self.assertEqual(self.args.raw_log.read_bytes(), raw_log)
        self.assertTrue(all(not (self.args.evidence / entry).exists() for entry in recovery.BUILD_FILES))
        self.assertFalse((self.args.work / 'historical-build-groups').exists())

    def test_failed_server_proof_stays_failed_and_qualification_cannot_expand(self):
        flags = {'launchd_executed': False, 'public_guest_syscalls': False,
                 'production_startup': False, 'runtime_admitted': False, 'production_main_executed': False}
        calls = []
        validator = SimpleNamespace(QUALIFICATIONS=flags,
                                   validate_result=lambda *args: calls.append(args))
        value = {'status': 'failed', 'server_startup_joined': False, **flags}
        before = copy.deepcopy(value)
        result = recovery.server_summary(value, validator, {}, None, None)
        self.assertFalse(result['validated'])
        self.assertEqual(value, before)
        self.assertEqual(calls, [])
        value['launchd_executed'] = True
        with self.assertRaisesRegex(ValueError, 'unsupported runtime scope'):
            recovery.server_summary(value, validator, {}, None, None)

    def test_completed_subproof_cannot_replace_independent_policy_or_gc_image(self):
        flags = {'launchd_executed': False, 'public_guest_syscalls': False, 'runtime_admitted': False}
        validator = SimpleNamespace(QUALIFICATIONS=flags, validate_result=lambda *args: None)
        policy = {'generation_id': 'a' * 32, 'manifest_sha256': 'b' * 64}
        helper, image = 'c' * 64, 'd' * 64
        value = {'status': 'completed', 'server_startup_joined': True, **flags,
            'installed_helper_sha256': helper, 'independently_selected_digest': image,
            'selector': {'expected': {**policy, 'helper_sha256': helper, 'image_fsverity_sha256': image}},
            'build_images': {'images': {'a': {'digest': image}}},
            'live_gc': {'image_lock': {'digest': image}, 'lock_observations': [{'digest': image}]},
            'retired_gc': {'image_lock': {'digest': image}, 'lock_observations': [{'digest': image}]}}
        self.assertTrue(recovery.server_summary(value, validator, {}, policy, helper)['validated'])
        changed = copy.deepcopy(value)
        changed['selector']['expected']['generation_id'] = 'e' * 32
        with self.assertRaisesRegex(ValueError, 'independent outer selection'):
            recovery.server_summary(changed, validator, {}, policy, helper)
        changed = copy.deepcopy(value)
        changed['retired_gc']['lock_observations'][0]['digest'] = 'e' * 64
        with self.assertRaisesRegex(ValueError, 'GC observation differs'):
            recovery.server_summary(changed, validator, {}, policy, helper)

    def test_actor_counts_follow_frozen_authorship_for_old_and_expanded_fixtures(self):
        validators = recovery.load('authority_membership_controls', HERE / 'authority.py')
        common = {'runtime_admitted': False, 'descriptors_retired': True, 'checks': 1,
                  'explicit_guest_policy_enforced': True, 'shared_paths_and_descriptions': True}
        for count in (12, 14):
            calls = []
            def authored(payload, generation, *, authority):
                calls.append((generation, authority))
                return {'entries': [{'path': str(index)} for index in range(count)]}, {}, {}
            frozen = SimpleNamespace(backing=SimpleNamespace(fixture_module=SimpleNamespace(authored=authored)),
                validate_observations=validators.validate_observations,
                validate_transition_observations=validators.validate_transition_observations)
            namespace = {
                'actor': {'observations': {**common, 'entry_counts': [count, count],
                    'idle_backing_descriptors': 2, 'cross_generation_refused': True,
                    'policy_only_isolation': True, 'old_description_lifetime': True,
                    'native_fid_collision_observed': False}},
                'capture_drop_actor': {'observations': {**common, 'entry_count': count,
                    'idle_backing_descriptors': 1, 'production_startup': False,
                    'native_transition_completed': True, 'signal_mask_restored': True}}}
            with self.subTest(authored_count=count):
                before = copy.deepcopy(namespace)
                self.assertEqual(recovery.authority_actors(namespace, frozen), namespace)
                self.assertEqual(namespace, before)
                self.assertEqual(calls, [('a', True), ('b', True)])
                for name, field, value in (('actor', 'entry_counts', [count + 1, count + 1]),
                                           ('capture_drop_actor', 'entry_count', count + 1)):
                    changed = copy.deepcopy(namespace)
                    changed[name]['observations'][field] = value
                    with self.subTest(actor=name), self.assertRaises(ValueError):
                        recovery.authority_actors(changed, frozen)

    def test_duplicate_json_members_and_old_input_format_are_refused(self):
        path = Path(self.work.name) / 'ambiguous.json'
        path.write_bytes(b'{"format":1,"format":2}\n')
        with self.assertRaisesRegex(ValueError, 'duplicate JSON member'):
            recovery.read_json(path)
        with self.assertRaisesRegex(ValueError, 'requires authority input format 4'):
            recovery.freeze(self.args, {'format': 3, 'mode': 'authority'}, {})

    def test_six_ci_suites_and_both_cpp_assertion_groups_are_counted_separately(self):
        args = SimpleNamespace(expected_vm_tests=30, expected_startup_tests=48, expected_server_tests=10, expected_build_tests=6,
            expected_dependency_tests=11, expected_source_fd_tests=19,
            expected_coordinator_checks=3, expected_startup_filesystem_checks=2)
        raw = ''.join('Ran %d tests in 0.01s\n\nOK\n' % count for count in (30, 48, 10, 6, 11, 19))
        raw += 'PASS: first\nPASS: second\nPASS: third\n3 coordinator checks passed\n'
        raw += 'PASS: owner first\nPASS: owner second\n2 startup filesystem checks passed\n'
        result = recovery.ci_checks(raw.encode(), args)
        self.assertEqual(result['coordinator']['assertions'], 3)
        self.assertEqual(result['startup-filesystem']['assertions'], 2)
        self.assertEqual(result['server']['tests'], 10)
        self.assertEqual(result['build']['tests'], 6)
        with self.assertRaisesRegex(ValueError, 'startup filesystem CI assertion count'):
            recovery.ci_checks(raw.replace('PASS: owner second\n', '').encode(), args)
        with self.assertRaisesRegex(ValueError, 'exactly six'):
            recovery.ci_checks(raw.replace('Ran 10 tests in 0.01s\n\nOK\n', '').encode(), args)
        args.expected_user_memory_checks = 30
        args.expected_readonly_adapter_checks = 102
        args.expected_native_pipe_checks = 2
        phase = ('BEGIN counted memory and owned pipe controls\n'
                 'counted user memory: 30 checks, 0 failures\n'
                 'dormant readonly adapter: 102 checks, 0 failures\n'
                 'PASS: pipe first\nPASS: pipe second\nnative pipe controls: 2 checks passed\n'
                 'END counted memory and owned pipe controls\n')
        result = recovery.ci_checks((raw + phase).encode(), args, counted_controls=True)
        self.assertEqual(result['counted-native-controls']['readonly_adapter']['checks'], 102)
        for changed in ('', phase.replace('102 checks', '101 checks'),
                        phase.replace('PASS: pipe second\n', ''), phase.replace('0 failures', '1 failures', 1)):
            with self.subTest(phase=changed), self.assertRaises(ValueError):
                recovery.ci_checks((raw + changed).encode(), args, counted_controls=True)
        with self.assertRaisesRegex(ValueError, 'unreviewed counted'):
            recovery.ci_checks((raw + phase).encode(), args)


class ReturningDiagnostic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reader = recovery.load('returning_diagnostic_control', HERE / 'read-returning-result.py')
        cls.contract = cls.reader.c

    def setUp(self):
        names = (*self.contract.CASES, self.contract.REPLACEMENT_CASE, self.contract.RETURNING_EXEC_CASE)
        rows = [{'name': name, 'status': 'completed'} for name in names]
        rows[-1].update(status='failed', actor_diagnostics={'last_returning_marker': 'RETURN'},
                        error='private error text')
        self.result = {'format': 15, 'status': 'failed', 'case_count': 5, 'cases': rows}
        self.native = self.contract.encoded({'authority': {'initial_macho': self.result}})

    def group(self, *, payload=None, native=None, **changes):
        raw = self.contract.encoded(self.result) if payload is None else payload
        report = self.native if native is None else native
        header = {'format': 1, 'scope': 'diagnostic-only', 'json_path': ['authority', 'initial_macho'],
                  'native_report_bytes': len(report), 'native_report_sha256': recovery.sha(report),
                  'initial_result_bytes': len(raw), 'initial_result_sha256': recovery.sha(raw), **changes}
        return b'##[group]Complete returning initial Mach-O result\n' + self.contract.encoded(header) + raw + \
            b'##[endgroup]\n'

    def test_exact_diagnostic_survives_actions_prefix_and_direct_logger_markers(self):
        group = self.group()
        processed = b''.join(b'2026-12-14T01:02:03.456Z ' + line + b'\r\n' for line in group.splitlines())
        token = b'a' * 32
        direct = group.replace(b'##[group]', b'::group::').replace(b'\n', b'\n::stop-commands::' + token + b'\n', 1)
        direct = direct.replace(b'##[endgroup]', b'::' + token + b'::\n::endgroup::')
        for source, native in ((processed, None), (direct, self.native)):
            raw, summary = self.reader.read_result(source, native)
            self.assertEqual(raw, self.contract.encoded(self.result))
            self.assertEqual(summary['scope'], 'diagnostic-only')
            self.assertEqual(summary['reported_status'], 'failed')
            self.assertEqual(summary['reported_last_marker'], 'RETURN')
            self.assertIs(summary['native_report_matched'], native is not None)
            self.assertNotIn('private error text', json.dumps(summary))
        with self.assertRaises(ValueError):
            self.reader.read_result(direct.replace(token, b'b' * 32, 1))

    def test_actions_masked_pair_requires_processed_group_and_both_markers(self):
        start, end = b'::stop-commands::***\n', b'::***::\n'
        group = self.group().replace(b'\n', b'\n' + start, 1).replace(b'##[endgroup]', end + b'##[endgroup]')
        raw, _ = self.reader.read_result(group)
        self.assertEqual(raw, self.contract.encoded(self.result))
        for bad in (group.replace(start, b''), group.replace(end, b''),
                    group.replace(b'***', b'a' * 32, 1), group.replace(end, b'::' + b'a' * 32 + b'::\n'),
                    group.replace(b'***', b'**'), group.replace(start, start * 2),
                    group.replace(b'##[group]', b'::group::'), group.replace(b'##[endgroup]', b'::endgroup::'),
                    group.replace(b'"case_count":5', b'"case_count":6')):
            with self.subTest(bad=bad[:80]), self.assertRaises(ValueError):
                self.reader.read_result(bad)

    def test_refused_namespace_sizes_never_produce_a_returning_result(self):
        authority = recovery.load('returning_size_controls', HERE / 'authority.py')
        startup = recovery.load('returning_startup_controls', HERE / 'startup.py')
        source = {'status': 'failed', 'startup': {'cases': {}, 'status': 'failed'}, 'error': 'private'}
        source['error'] += 'x' * (256013 - len(startup.encoded(source)))
        with self.assertRaisesRegex(ValueError, 'namespace receipt exceeds') as overflow:
            authority.bounded_namespace_result(source, startup)
        frame = authority.native.namespace_failure_frame(overflow.exception)
        with self.assertRaisesRegex(ValueError, 'namespace supervisor failed') as refusal:
            authority.native.checked_namespace_result(frame, 1)
        report = self.contract.encoded({'kind': 'darling-composefs-authority-native', 'status': 'failed',
            'error': 'ValueError: ' + str(refusal.exception), 'cleanup_error': 'private'})
        missing = (b'##[group]Complete returning initial Mach-O result\n' +
                   self.contract.encoded({'full_initial_result_unavailable': "'authority'"}) + b'##[endgroup]\n')
        group = (b'##[group]composefs-vm-123-1/guest/native.json (%d bytes)\n' % len(report) +
                 report + b'\n##[endgroup]\n')
        with self.assertRaisesRegex(self.reader.DiagnosticError, 'could not export'):
            self.reader.read_result(missing + group)
        for native in (None, report):
            with self.assertRaisesRegex(self.reader.DiagnosticError,
                    'reported 256013 bytes.*smallest attempt 256013 bytes.*13 bytes over') as error:
                self.reader.read_result(missing + group, native, check_sizes=True)
            self.assertNotIn('private', str(error.exception))
        for bad, native in ((group, self.native), (group + group, None), (group[:-5], None),
                            (group.replace(b'256013', b'256000'), None),
                            (group.replace(b'256013', b'256012', 1), None),
                            (group.replace(b'failed', b'passed'), None)):
            with self.assertRaises(ValueError) as error:
                self.reader.read_result(missing + bad, native, check_sizes=True)
            self.assertNotIn('bytes over', str(error.exception))
            self.assertNotIn('private', str(error.exception))

    def measurement_group(self, native, *, before=None, after=None, **changes):
        encode = self.contract.encoded
        authority = json.loads(native)['authority']
        sizes = {'format': 1, 'namespace_before_parent_bytes': before,
                 'namespace_after_parent_bytes': len(encode(authority)) if after is None else after,
                 'namespace_producer_limit_bytes': 256000, 'namespace_pipe_limit_bytes': 262144,
                 'initial_result_bytes': len(encode(self.result)), 'initial_result_limit_bytes': 49152,
                 'outer_file_limit_bytes': 2097152}
        header = {'profile': 'returning', 'case_count': 5, 'initial_result_format': 15,
                  'native_report_bytes': len(native), 'native_report_sha256': recovery.sha(native),
                  'receipt_boundaries': sizes, **changes}
        projection = [dict(name=row['name'], status=row['status'], receipt_bytes=len(encode(row)),
                           error='private error text') for row in self.result['cases']]
        return b'##[group]Initial Mach-O case summaries\n' + encode(header) + \
            b''.join(map(encode, projection)) + b'##[endgroup]\n'

    def test_receipt_measurements_at_both_limits_and_without_parent_evidence(self):
        encode = self.contract.encoded
        self.result['padding'] = ''
        self.result['padding'] = 'x' * (49152 - len(encode(self.result)))
        namespace = {'initial_macho': self.result, 'padding': ''}
        namespace['padding'] = 'x' * (256000 - len(encode(namespace)))
        for parent in (True, False, None):
            authority = dict(namespace)
            if parent is not None:
                authority['namespace_reaped'] = parent
            native = encode({'authority': authority})
            before = 256000 if parent else None
            log = self.measurement_group(native, before=before) + self.group(native=native)
            for report in (None, native):
                raw, summary = self.reader.read_result(log, report, check_sizes=True)
                self.assertEqual(raw, encode(self.result))
                sizes = summary['receipt_sizes']
                self.assertEqual(sizes['namespace_before_parent_bytes'], before)
                self.assertEqual(sizes['namespace_remaining_bytes'], 0 if parent else None)
                self.assertEqual(sizes['initial_remaining_bytes'], 0)
                self.assertEqual(sizes['case_bytes'],
                    {row['name']: len(encode(row)) for row in self.result['cases']})
                self.assertNotIn('private', json.dumps(summary))

    def test_receipt_measurements_require_matching_groups_and_native_sizes(self):
        group = self.measurement_group(self.native)
        export = self.group()
        self.assertNotIn('receipt_sizes', self.reader.read_result(export)[1])
        for bad in (b'', group * 2, group.split(b'##[endgroup]')[0],
                    self.measurement_group(self.native, native_report_sha256='a' * 64),
                    self.measurement_group(self.native, profile='ordinary'),
                    self.measurement_group(self.native, before=1),
                    group.replace(b'256000', b'256001'),
                    group.replace(b'"format":1', b'"format":true'),
                    group.replace(b'"receipt_bytes":', b'"receipt_bytes":1,"receipt_bytes":', 1),
                    group.replace(b'"receipt_bytes":', b'"receipt_bytes":1,"other":', 1),
                    group.replace(b'"signed"', b'"unsigned"', 1),
                    group.replace(b'"completed"', b'"failed"', 1)):
            with self.subTest(length=len(bad)), self.assertRaises(ValueError):
                self.reader.read_result(bad + export, check_sizes=True)
        # A plausible measurement from the log must also match the original file.
        different = self.measurement_group(self.native, after=len(self.native) - 1)
        with self.assertRaisesRegex(ValueError, 'native report'):
            self.reader.read_result(different + export, self.native, check_sizes=True)

    def test_partial_changed_and_wrong_profile_groups_are_refused(self):
        group = self.group()
        payload = self.contract.encoded(self.result)
        for bad in (b'', group + group, group.split(b'##[endgroup]')[0],
                    group.replace(payload, b'{"full_initial_result_unavailable":"private"}\n'),
                    self.group(format=True), self.group(scope='accepted'), self.group(initial_result_bytes=1),
                    self.group(initial_result_sha256='a' * 64), self.group(native_report_bytes=2 * 1024**2 + 1),
                    self.group(payload=payload.replace(b'{', b'{"format":15,', 1)),
                    self.group(payload=payload.replace(b':15,', b':14,')),
                    self.group(payload=payload.replace(b'returning-exec', b'closed-stderr'))):
            with self.assertRaises(ValueError):
                self.reader.read_result(bad)
        other = self.contract.encoded({'authority': {'initial_macho': {}}})
        with self.assertRaisesRegex(ValueError, 'native report differs'):
            self.reader.read_result(group, other)
        with self.assertRaisesRegex(ValueError, 'different initial result'):
            self.reader.read_result(self.group(native=other), other)

    def test_exact_result_limit_and_unrecognized_marker(self):
        self.result['cases'][-1]['actor_diagnostics']['last_returning_marker'] = 'private'
        self.result['padding'] = ''
        self.result['padding'] = 'x' * (48 * 1024 - len(self.contract.encoded(self.result)))
        raw, summary = self.reader.read_result(self.group())
        self.assertEqual(len(raw), 48 * 1024)
        self.assertIsNone(summary['reported_last_marker'])
        self.result['padding'] += 'x'
        with self.assertRaisesRegex(ValueError, 'oversized'):
            self.reader.read_result(self.group())

    def test_late_cleanup_preserves_output_and_separates_case_errors(self):
        first, returning = self.result['cases'][0], self.result['cases'][-1]
        first.update(status='failed', error='private failure', cleanup_error='private close')
        del returning['actor_diagnostics'], returning['error']
        returning.update(replacement_output=list(self.contract.RETURNING_EXEC_OUTPUT),
                         cleanup_error='private root path', all_children_reaped=True,
                         namespace_retired=True, prefix_fixture_removed=True, root_fixture_removed=False)
        native = self.contract.encoded({'authority': {'initial_macho': self.result}})
        raw, summary = self.reader.read_result(self.group(native=native), native)
        self.assertEqual(raw, self.contract.encoded(self.result))
        self.assertEqual(summary['reported_status'], 'failed')
        self.assertEqual(summary['reported_last_marker'], 'DONE')
        self.assertEqual(summary['marker_source'], 'replacement_output')
        self.assertEqual(summary['case_errors'], [first['name']])
        self.assertEqual(summary['cleanup_errors'], [first['name'], returning['name']])
        self.assertEqual(summary['returning_retirement'], {
            'all_children_reaped': True, 'namespace_retired': True,
            'prefix_fixture_removed': True, 'root_fixture_removed': False})
        self.assertNotIn('private', json.dumps(summary))

    @unittest.skipUnless(sys.platform == 'linux', 'uses Linux returning fixture validators')
    def test_returning_checks_stop_at_the_first_gap_even_with_done(self):
        row = self.result['cases'][-1]
        row['actor_diagnostics']['last_returning_marker'] = 'DONE'
        row['native'] = {'returning_exec_observation': {'retry_released': True}}
        self.assertNotIn('returning_checks', self.reader.read_result(self.group())[1])
        for controls, expected in (({}, 'missing'), (None, 'inconsistent'),
                                   ({'bind': {'phase': 'private'}}, 'inconsistent')):
            row['returning_exec_controls'] = controls
            raw, summary = self.reader.read_result(self.group(), check_stages=True)
            self.assertEqual(raw, self.contract.encoded(self.result))
            self.assertEqual(summary['reported_last_marker'], 'DONE')
            self.assertEqual(summary['returning_checks'], {
                'bind': expected, 'bind_sent': 'not_checked', 'cancelled': 'not_checked',
                'native_return': 'not_checked', 'retry': 'not_checked'})
            self.assertNotIn('private', json.dumps(summary))

    @unittest.skipUnless(sys.platform == 'linux', 'uses Linux returning fixture validators')
    def test_returning_checks_reuse_the_format15_witnesses(self):
        model = recovery.load('returning_checks_model', HERE.parent / 'initial-macho/test-returning-exec.py')
        payload = model.helpers.PayloadControls(methodName='runTest')
        payload.setUp()
        self.addCleanup(payload.tearDown)
        binding = payload.streams_binding(regular_file_read=True, directory_descriptions=True,
            directory_enumeration=True, path_queries=True, ordinary_replacement=True, ordinary_returning_exec=True)
        complete = model.complete_result(binding)
        stages = ('bind', 'bind_sent', 'cancelled', 'native_return', 'retry')

        def check(first=None, state='inconsistent'):
            native = self.contract.encoded({'authority': {'initial_macho': self.result}})
            raw, summary = self.reader.read_result(self.group(native=native), native, check_stages=True)
            self.assertEqual(raw, self.contract.encoded(self.result))
            self.assertEqual(summary['scope'], 'diagnostic-only')
            expected = dict.fromkeys(stages, 'matched')
            if first:
                expected[first] = state
                expected.update(dict.fromkeys(stages[stages.index(first) + 1:], 'not_checked'))
            self.assertEqual(summary['returning_checks'], expected)
            self.assertNotIn('private', json.dumps(summary))
            return summary

        self.result = copy.deepcopy(complete)
        check()
        self.result['status'] = 'failed'
        self.result['cases'][-1].update(status='failed', cleanup_error='private', root_fixture_removed=False)
        late = check()
        self.assertEqual(late['reported_status'], 'failed')
        self.assertIs(late['returning_retirement']['root_fixture_removed'], False)
        for stage, path, value in (
                ('bind', 'replacement_output', []),
                ('bind', 'replacement_output', None),
                ('bind', 'returning_exec_controls.bind.phase', 'private'),
                ('bind_sent', 'returning_exec_controls.bind_sent.thread_identity', 19),
                ('cancelled', 'replacement_output', list(self.contract.RETURNING_EXEC_OUTPUT[:1])),
                ('cancelled', 'returning_exec_controls.cancelled.cancel_replies', 0),
                ('native_return', 'native_exec_return_observation.exit.return_value', -1),
                ('retry', 'native.returning_exec_observation.attempt_b.attempt', 1),
                ('retry', 'native_exec_observation.captures', [])):
            with self.subTest(field=path):
                self.result = copy.deepcopy(complete)
                target = self.result['cases'][-1]
                *parents, field = path.split('.')
                for key in parents:
                    target = target[key]
                target[field] = value
                check(stage)
        for stage, field in (('bind_sent', 'bind_sent'), ('cancelled', 'cancelled'),
                             ('native_return', 'native_exec_return_observation'), ('retry', 'native')):
            with self.subTest(missing=field):
                self.result = copy.deepcopy(complete)
                row = self.result['cases'][-1]
                target = row['returning_exec_controls'] if field in stages[:3] else row
                del target[field]
                check(stage, 'missing')

    def test_marker_fallback_requires_an_exact_ordered_prefix(self):
        row = self.result['cases'][-1]
        lines = list(self.contract.RETURNING_EXEC_OUTPUT)
        row.update(replacement_output=lines[:1], all_children_reaped=1,
                   namespace_retired='private', prefix_fixture_removed=[])
        _, summary = self.reader.read_result(self.group())
        self.assertEqual(summary['reported_last_marker'], 'RETURN')
        self.assertEqual(summary['marker_source'], 'actor')
        self.assertTrue(all(value is None for value in summary['returning_retirement'].values()))
        row['actor_diagnostics']['last_returning_marker'] = 'private'
        self.assertIsNone(self.reader.read_result(self.group())[1]['reported_last_marker'])
        del row['actor_diagnostics']
        for count, name in enumerate(('PRE', 'RETURN', 'POST', 'DONE'), 1):
            row['replacement_output'] = lines[:count]
            self.assertEqual(self.reader.read_result(self.group())[1]['reported_last_marker'], name)
        for bad in ([], lines[-1], [lines[-1]], lines[::-1], lines + lines[:1],
                    [lines[0], lines[0]], [lines[0], 'private'], [{'private': True}]):
            row['replacement_output'] = bad
            _, summary = self.reader.read_result(self.group())
            self.assertIsNone(summary['reported_last_marker'])
            self.assertIsNone(summary['marker_source'])
            self.assertNotIn('private', json.dumps(summary))


if __name__ == '__main__':
    unittest.main()
