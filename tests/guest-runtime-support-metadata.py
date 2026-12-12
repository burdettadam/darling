#!/usr/bin/env python3
"""Private actual-producer installs for committed terminfo and generated MIG policy.

No installed payload is executed. The ncurses data/install clause is real;
unrelated ncurses compilation is suppressed. The actual mig() command/output
and install graph uses a small native generator and native shared libraries.
"""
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
POLICY_ROOT = Path(os.environ.get('DARLING_RUNTIME_SUPPORT_POLICY_SOURCE_ROOT', ROOT)).resolve()
TERMINFO = Path(os.environ.get('DARLING_TERMINFO_SOURCE_ROOT', ROOT / 'src/external/ncurses')).resolve()
CLANG = os.environ.get('CLANG', shutil.which('clang') or 'clang')


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


declarations = load('runtime_metadata_declarations', ROOT / 'tests/guest-metadata-declarations.py')
envelope = load('runtime_metadata_envelope', ROOT / 'tools/install/complete-image-envelope.py')
literal = declarations.literal
INVENTORY = json.loads((ROOT / 'cmake/terminfo-source-inventory.json').read_text())
TERM_PATHS = {'usr/share/terminfo' + ('/' + e['path'] if e['path'] else ''): e for e in INVENTORY['entries']}
PARENTS = ('usr', 'usr/lib', 'usr/lib/darling', 'usr/share')
MIG_DIRECTORY = 'usr/lib/darling/xtrace-mig'
# Exact selected normal-CLI target names from root1d8f70d's install graph. The
# producer helper is unchanged at the unit's520b102 predecessor. These names
# are checks, not a production inventory or a replacement for mig() selection.
MIG_NAMES = {
    'core': ('asl_ipc', 'clock_priv', 'clock_reply', 'clock', 'config', 'exc',
             'firehose_reply', 'firehose', 'helper', 'host_priv', 'host_security',
             'internal', 'job_forward', 'job_reply', 'job', 'lock_set',
             'mach_eventlink', 'mach_exc', 'mach_host', 'mach_port', 'mach_vm',
             'mach_voucher', 'memory_entry', 'netname', 'notify_ipc', 'notify',
             'processor_set', 'processor', 'protocol', 'task', 'thread_act', 'vm_map'),
    'cli_gui_common': ('heim_ipc_async', 'heim_ipc', 'iokitmig', 'kextmanager_mig',
                       'mach_notify', 'ocspd', 'powermanagement', 'self', 'tokend',
                       'ucspNotify', 'ucsp'),
    'system': ('memberd',),
    'cli': ('kextmanager',),
}
MIG_PATHS = {MIG_DIRECTORY + '/lib' + name + '_xtrace_mig.dylib': component
             for component, names in MIG_NAMES.items() for name in names}
POLICY_CALL = ('\t\t\tdarling_declare_guest_mig_output(TARGET "${bareName}_xtrace_mig"\n'
               '\t\t\t\tNAME "lib${bareName}_xtrace_mig.dylib" COMPONENT "${CMAKE_INSTALL_DEFAULT_COMPONENT_NAME}")\n')


class RecordedFixture(declarations.GuestMetadataDeclarations):
    def setUp(self):
        super().setUp()
        self.commands = []
        if os.environ.get('DARLING_RUNTIME_METADATA_EVIDENCE'):
            base = Path(os.environ['DARLING_RUNTIME_METADATA_EVIDENCE'])
            base.mkdir(parents=True, exist_ok=True)
            self.root = Path(tempfile.mkdtemp(prefix='fixture-', dir=base))

    def command(self, *arguments, env=None):
        # A small explicit environment is recorded verbatim, including the
        # exact DESTDIR. Unrelated credentials in the parent environment do
        # not enter fixture subprocesses or their evidence.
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
        index = len(self.commands)
        log = self.root / ('command-%03d.log' % index)
        log.write_text(result.stdout)
        self.commands.append({'argv': argv, 'cwd': str(self.root), 'environment': environment,
                              'returncode': result.returncode, 'output': str(log),
                              'output_sha256': hashlib.sha256(result.stdout.encode()).hexdigest()})
        (self.root / 'commands.json').write_text(json.dumps(self.commands, indent=2) + '\n')
        return result


class RuntimeSupportMetadata(unittest.TestCase):
    def setUp(self):
        self.fixture = RecordedFixture()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.assertTrue((TERMINFO / 'gen/usr/share/terminfo').is_dir(),
                        'materialize the pinned ncurses data or set DARLING_TERMINFO_SOURCE_ROOT')
        self.assertTrue((TERMINFO / 'CMakeLists.txt').is_file())
        generator = self.fixture.root / 'fixture-mig'
        generator.write_text('#!' + sys.executable + '\n'
                             'import pathlib,sys\n'
                             'for flag in ("-user","-header","-server","-sheader","-xtracemig"):\n'
                             ' p=pathlib.Path(sys.argv[sys.argv.index(flag)+1]);p.parent.mkdir(parents=True,exist_ok=True)\n'
                             ' p.write_text("int fixture_probe(void) { return 7; }\\n" if p.suffix in (".c",".cpp") else "/* fixture header */\\n")\n')
        generator.chmod(0o755)
        self.generator = generator

    def hooks(self):
        source = (POLICY_ROOT / 'src/CMakeLists.txt').read_text()
        start = source.index('include(PipeWire)\n') + len('include(PipeWire)\n')
        directory = source[start:source.index('add_definitions(', start)]
        # Current core producers use units; archived predecessors use direct
        # subdirectories. Keep the complete actual hook, including its import guard.
        producer = r'(?m)^(?:add_subdirectory\(|darling_add_unit\(core )external/{}\)\n'
        before = re.search(producer.format('libedit'), source)
        after = re.search(producer.format('ncurses'), source)
        self.assertIsNotNone(before)
        self.assertIsNotNone(after)
        self.assertLess(before.end(), after.start())
        terminfo = source[before.end():after.start()]
        return directory + '\n', terminfo + '\n'

    def test_imported_core_emits_no_terminfo_metadata(self):
        source = (POLICY_ROOT / 'src/CMakeLists.txt').read_text()
        if 'darling_add_unit(core external/ncurses)' not in source:
            self.skipTest('archived predecessor does not import core units')
        _, hook = self.hooks()
        body = ('set(DARLING_BUILD_MACHO TRUE)\nset(DARLING_PREBUILT_UNITS core)\n'
                'set(CMAKE_MODULE_PATH ' + literal(ROOT / 'cmake') + ')\n' + hook)
        project = self.fixture.configure(body, minimum='3.14')
        self.assertFalse(list((project.build / 'guest-metadata').glob('*.json')))

    def native_baseline_mig(self):
        source = (ROOT / 'cmake/mig.cmake').read_text()
        source = source.replace('include(darling_mig_metadata)\n', '').replace(POLICY_CALL, '')
        # This is the incoming producer verbatim after removing only the
        # metadata hook. PPC/NDR compiler selection does not author outputs.
        self.assertEqual(hashlib.sha256(source.encode()).hexdigest(),
                         'da2700569b1af2c55104a5ee5a8f2b93594c6da63f07ae98df5ad53da58f8833',
                         'native comparison must retain the exact selected upstream mig() producer')
        path = self.fixture.root / 'predecessor-mig.cmake'
        path.write_text(source)
        return path

    def body(self, *, terminfo=True, mig=True, all_mig=False, complete=False,
             policy=True, before_term='', late=''):
        directory_hook, terminfo_hook = self.hooks()
        body = ('set(CMAKE_C_COMPILER ' + literal(CLANG) + ')\nenable_language(C CXX)\n'
                'set(CMAKE_MODULE_PATH ' + literal(ROOT / 'cmake') + ')\n'
                'set(DARLING_BUILD_MACHO TRUE)\n'
                'function(add_darling_library target source)\n'
                'add_library(${target} SHARED "${source}")\n'
                'set_target_properties(${target} PROPERTIES PREFIX lib SUFFIX .dylib NO_SONAME TRUE)\n'
                'endfunction()\n')
        for name in PARENTS:
            body += ('install(DIRECTORY DESTINATION ' + literal('libexec/darling/' + name) + ' COMPONENT core)\n'
                     + declarations.call(declarations.record(name)))
        if mig:
            body += directory_hook if policy else ''
        if terminfo:
            # Include the unchanged complete pinned CMake producer. Only its
            # unrelated compilation/link/tool install graph is suppressed;
            # its actual terminfo DIRECTORY rule runs in its real directory.
            body += ('file(MAKE_DIRECTORY "${CMAKE_SOURCE_DIR}/src/external/ncurses/gen/usr/share")\n'
                     'file(COPY ' + literal(TERMINFO / 'CMakeLists.txt') + ' DESTINATION "${CMAKE_SOURCE_DIR}/src/external/ncurses")\n'
                     'file(COPY ' + literal(TERMINFO / 'gen/usr/share/terminfo') + ' DESTINATION "${CMAKE_SOURCE_DIR}/src/external/ncurses/gen/usr/share")\n'
                     'function(add_darling_executable)\nendfunction()\n'
                     'function(add_darling_object_library)\nendfunction()\n'
                     'function(target_link_libraries)\nendfunction()\n'
                     'function(InstallSymlink)\nendfunction()\n'
                     'function(add_subdirectory directory)\n'
                     'if(CMAKE_CURRENT_SOURCE_DIR STREQUAL "${CMAKE_SOURCE_DIR}/src/external/ncurses")\nreturn()\nendif()\n'
                     '_add_subdirectory("${directory}" ${ARGN})\nendfunction()\n'
                     'function(install)\n'
                     'if(CMAKE_CURRENT_SOURCE_DIR STREQUAL "${CMAKE_SOURCE_DIR}/src/external/ncurses" AND NOT ARGV0 STREQUAL "DIRECTORY")\nreturn()\nendif()\n'
                     '_install(${ARGV})\nendfunction()\n'
                     + before_term + (terminfo_hook if policy else '')
                     + 'add_subdirectory(src/external/ncurses selected-ncurses)\n')
        if mig:
            body += ('include(' + literal(POLICY_ROOT / 'cmake/mig.cmake' if policy else self.native_baseline_mig()) + ')\n'
                     'set(APPLE_ARCH_PRIMARY x86_64)\nset(APPLE_TARGET_TRIPLET_PRIMARY x86_64-apple-darwin)\n'
                     'add_custom_target(migexe)\nadd_custom_target(migcom)\n'
                     'configure_file(' + literal(self.generator) + ' "${CMAKE_BINARY_DIR}/build-mig" COPYONLY)\n')
            selected = MIG_NAMES if all_mig else {'core': ('job',), 'cli': ('kextmanager',), 'cli_gui_common': ('iokitmig',)}
            for component, names in selected.items():
                body += 'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME ' + component + ')\n'
                for name in names:
                    body += 'file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/' + name + '.defs" "int fixture_input;\\n")\n'
                    if name == 'iokitmig':
                        body += 'set(MIG_XTRACE_SUFFIX XtraceMig64.c)\n'
                    elif name == 'tokend':
                        body += 'set(MIG_XTRACE_SUFFIX XtraceMig.cpp)\n'
                    elif name == 'job':
                        body += 'set(MIG_MULTIARCH x86_64 i386)\n'
                    body += 'mig(' + name + '.defs)\nunset(MIG_XTRACE_SUFFIX)\nunset(MIG_MULTIARCH)\n'
            body += ('set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME cli)\n'
                     'file(MAKE_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/repeated")\n'
                     'file(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/repeated/job.defs" "int ignored_input;\\n")\n'
                     'mig(repeated/job.defs)\n'
                     'set(MIG_NO_XTRACE TRUE)\nfile(WRITE "${CMAKE_CURRENT_SOURCE_DIR}/disabled.defs" "int disabled_input;\\n")\n'
                     'mig(disabled.defs)\nunset(MIG_NO_XTRACE)\n')
        body += late
        if complete:
            components = ('core', 'cli', 'cli_gui_common', 'system') if all_mig else ('core',)
            # The old producer has no catalogs for its MIG-only components.
            # Let its real install reach the exact missing-record assertions,
            # instead of failing while setting up a complete-image plan.
            # A successful test still requires every expected path/catalog
            # and an independently completed envelope below.
            body += ('include(darling_complete_image)\ndarling_install_guest_metadata_declarations()\n'
                     'set(runtime_support_catalogs_complete TRUE)\n'
                     'foreach(component IN ITEMS ' + ' '.join(components) + ')\n'
                     'if(NOT EXISTS "${CMAKE_BINARY_DIR}/guest-metadata/${component}.json")\n'
                     'set(runtime_support_catalogs_complete FALSE)\nendif()\nendforeach()\n'
                     'if(runtime_support_catalogs_complete)\n'
                     'darling_generate_guest_image_declarations(ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755 COMPONENT core'
                     + (' COMPONENT cli COMPONENT cli_gui_common COMPONENT system' if all_mig else '')
                     + ')\ndarling_install_guest_metadata_payloads()\nendif()\n')
        return body

    def configure(self, **options):
        return self.fixture.configure(self.body(**options), minimum='3.14', finalize=not options.get('complete', False))

    def stage(self, destination, name):
        stage = self.fixture.root / name
        stage.mkdir(mode=0o700)
        shutil.copytree(destination / 'libexec/darling', stage / 'tree', symlinks=True)
        shutil.copytree(destination / 'share/darling/guest-metadata', stage / 'metadata', symlinks=True)
        (stage / 'tree').chmod(0o700)
        (stage / 'metadata').chmod(0o700)
        return stage

    def test_actual_all_selected_outputs_keep_native_policy_and_complete_exact_family(self):
        self.assertNotEqual(os.geteuid(), 0)
        baseline = self.configure(policy=False, all_mig=True)
        self.fixture.build(baseline)
        previous = self.fixture.install(baseline) / 'libexec/darling'
        regulars = set(MIG_PATHS) | {p for p, e in TERM_PATHS.items() if e['type'] == 'file'}
        native = {p: (hashlib.sha256((previous / p).read_bytes()).hexdigest(), stat.S_IMODE((previous / p).stat().st_mode)) for p in regulars}
        project = self.configure(all_mig=True, complete=True)
        self.fixture.build(project)
        # Source mode is not metadata policy or the DIRECTORY install default.
        (project.source / 'src/external/ncurses/gen/usr/share/terminfo/31/1178').chmod(0o600)
        for component in (None, 'core', 'cli', 'cli_gui_common', 'system', 'unrelated'):
            with self.subTest(component=component):
                destination = self.fixture.install(project, component)
                lower = destination / 'libexec/darling'
                selected = set(MIG_NAMES) if component is None else {component}
                observed = {}
                for name in selected & set(MIG_NAMES):
                    catalog = destination / 'share/darling/guest-metadata' / (name + '.json')
                    if catalog.is_file():
                        observed.update(self.fixture.catalog(destination, name, installed=True))
                expected = {p for p, c in MIG_PATHS.items() if c in selected}
                if 'core' in selected:
                    expected |= set(TERM_PATHS) | set(PARENTS) | {MIG_DIRECTORY}
                missing = expected - set(observed)
                unexpected = set(observed) - expected
                self.assertEqual(len(missing), 0, 'missing %d authored paths; examples: %r' % (len(missing), sorted(missing)[:8]))
                self.assertEqual(len(unexpected), 0, 'unexpected authored paths: %r' % sorted(unexpected))
                for path in expected:
                    entry = observed[path]
                    self.assertEqual((entry['uid'], entry['gid']), (0, 0))
                    self.assertEqual(entry['mode'], '0644' if path in TERM_PATHS and TERM_PATHS[path]['type'] == 'file' else '0755')
                    item = lower / path
                    self.assertEqual((item.lstat().st_uid, item.lstat().st_gid), (os.getuid(), os.getgid()))
                    if path in regulars:
                        self.assertTrue(stat.S_ISREG(item.lstat().st_mode))
                        self.assertEqual((hashlib.sha256(item.read_bytes()).hexdigest(), stat.S_IMODE(item.stat().st_mode)), native[path])
                self.assertFalse((lower / MIG_DIRECTORY / 'libdisabled_xtrace_mig.dylib').exists())
                if 'core' not in selected:
                    self.assertFalse((lower / 'usr/share/terminfo').exists())
                if component is None:
                    plan = project.build / 'guest-image/declarations.json'
                    receipt = envelope.complete(self.stage(destination, 'complete'), plan, 'a' * 32)
                    self.assertEqual((receipt['entry_count'], receipt['declared_regular_files']), (2777, 2729))
                    for flag in envelope.contract.FALSE_QUALIFICATIONS:
                        self.assertIs(receipt[flag], False)
                    extra = self.stage(destination, 'extra')
                    (extra / 'tree/usr/share/terminfo/unlisted').write_bytes(b'unknown')
                    with self.assertRaisesRegex(envelope.EnvelopeError, 'exactly covered'):
                        envelope.complete(extra, plan, 'b' * 32)
                    changed = self.stage(destination, 'changed')
                    (changed / 'tree/usr/share/terminfo/31/1178').write_bytes(b'changed')
                    with self.assertRaisesRegex(envelope.EnvelopeError, 'content binding'):
                        envelope.complete(changed, plan, 'c' * 32)
                    link = self.stage(destination, 'link')
                    item = link / 'tree/usr/share/terminfo/31/1178'
                    item.unlink(); item.symlink_to('1730-lm')
                    with self.assertRaises(envelope.EnvelopeError):
                        envelope.complete(link, plan, 'd' * 32)
                elif component != 'unrelated':
                    self.assertFalse((destination / 'share/darling/guest-metadata/generation.manifest').exists())

    def test_terminfo_source_refuses_unlisted_missing_changed_and_symlink_objects(self):
        root = '${CMAKE_SOURCE_DIR}/src/external/ncurses'
        data = root + '/gen/usr/share/terminfo'
        cases = [
            'file(WRITE "' + data + '/unlisted" "unknown")\n',
            'file(REMOVE "' + data + '/31/1178")\n',
            'file(APPEND "' + data + '/31/1178" "changed")\n',
            'file(REMOVE "' + data + '/31/1178")\nfile(CREATE_LINK "1730-lm" "' + data + '/31/1178" SYMBOLIC)\n',
            'file(APPEND "' + root + '/CMakeLists.txt" "# changed producer\\n")\n',
        ]
        for mutation in cases:
            with self.subTest(mutation=mutation):
                self.fixture.configure(self.body(mig=False, before_term=mutation), expect=False,
                                       error_prefix='Terminfo source inventory:', minimum='3.14')

    def test_terminfo_install_rechecks_selected_source_before_copy(self):
        project = self.configure(mig=False)
        source = project.source / 'src/external/ncurses/gen/usr/share/terminfo/31/1178'
        original = source.read_bytes()
        for kind in ('bytes', 'symlink', 'missing'):
            with self.subTest(kind=kind):
                if source.exists() or source.is_symlink():
                    source.unlink()
                if kind == 'bytes': source.write_bytes(original + b'changed after configure')
                if kind == 'symlink': source.symlink_to('1730-lm')
                stage = self.fixture.root / ('refused-source-' + kind)
                result = self.fixture.command(declarations.CMAKE, '-P', project.build / 'cmake_install.cmake',
                                              env={'DESTDIR': str(stage)})
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn('Terminfo source inventory:', result.stdout)
                self.assertFalse((stage / project.prefix.relative_to('/') / 'libexec/darling/usr/share/terminfo').exists())
            if source.is_symlink(): source.unlink()
            source.write_bytes(original)

    def test_renamed_or_versioned_mig_output_refuses_before_payload_publication(self):
        for setting in ('OUTPUT_NAME changed', 'VERSION 1'):
            with self.subTest(setting=setting):
                project = self.configure(terminfo=False, late='set_target_properties(job_xtrace_mig PROPERTIES ' + setting + ')\n')
                self.fixture.build(project)
                stage = self.fixture.root / ('renamed-' + setting.split()[0])
                result = self.fixture.command(declarations.CMAKE, '-P', project.build / 'cmake_install.cmake', env={'DESTDIR': str(stage)})
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn('Guest MIG metadata:', result.stdout)
                self.assertFalse((stage / project.prefix.relative_to('/') / 'share/darling/guest-metadata/payloads.manifest').exists())

    def test_duplicate_and_invalid_component_refusals_are_retained(self):
        duplicate = 'darling_declare_guest_mig_output(TARGET job_xtrace_mig NAME libjob_xtrace_mig.dylib COMPONENT core)\n'
        self.fixture.configure(self.body(terminfo=False, late=duplicate), expect=False, minimum='3.14')
        self.fixture.configure(self.body(mig=False, late='darling_declare_guest_terminfo_metadata()\n'), expect=False, minimum='3.14')
        body = ('enable_language(C)\nset(CMAKE_MODULE_PATH ' + literal(ROOT / 'cmake') + ')\ninclude(darling_mig_metadata)\n'
                'file(WRITE "${CMAKE_BINARY_DIR}/plain.c" "int plain;\\n")\n'
                'add_library(plain_xtrace_mig SHARED "${CMAKE_BINARY_DIR}/plain.c")\n'
                'set_target_properties(plain_xtrace_mig PROPERTIES PREFIX lib SUFFIX .dylib)\n'
                'darling_declare_guest_mig_output(TARGET plain_xtrace_mig NAME libplain_xtrace_mig.dylib COMPONENT OFF)\n')
        self.fixture.configure(body, expect=False)

    def test_no_macho_configuration_emits_no_family_records(self):
        body = ('set(CMAKE_MODULE_PATH ' + literal(ROOT / 'cmake') + ')\nset(DARLING_BUILD_MACHO FALSE)\n'
                'include(darling_mig_metadata)\ninclude(darling_terminfo_metadata)\n'
                'darling_install_guest_mig_directory()\ndarling_declare_guest_terminfo_metadata()\n')
        project = self.fixture.configure(body)
        self.assertFalse((project.build / 'guest-metadata/core.json').exists())

    def test_inventory_duplicate_unsupported_kind_and_tree_mismatch_refuse(self):
        for kind in ('duplicate', 'symlink', 'tree'):
            with self.subTest(kind=kind):
                value = json.loads(json.dumps(INVENTORY))
                if kind == 'duplicate': value['entries'].append(value['entries'][0])
                elif kind == 'symlink': value['entries'][1]['type'] = 'symlink'
                else: value['source_tree'] = '0' * 40
                path = self.fixture.root / ('invalid-' + kind + '.json')
                path.write_text(json.dumps(value))
                result = self.fixture.command(sys.executable, '-I', '-B', ROOT / 'cmake/verify-terminfo-source.py',
                                              '--inventory', path, '--source-root', TERMINFO)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('Terminfo source inventory:', result.stdout)


if __name__ == '__main__':
    # RecordedFixture reuses helpers from a separate test suite. That suite
    # keeps its own driver/environment and must not be rediscovered here.
    unittest.main(defaultTest='RuntimeSupportMetadata')
