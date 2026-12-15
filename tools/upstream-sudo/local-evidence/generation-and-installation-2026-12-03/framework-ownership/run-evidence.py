#!/usr/bin/env python3
"""Record bounded ownership checks; never invoke the normal Darling build."""
from pathlib import Path
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
import unittest

sys.dont_write_bytecode = True
REPO = Path('/workspace/scratch/8c7f57c41726/darling')
EVIDENCE = Path(__file__).resolve().parent
BASE = '8abd51e0f474023d78476c03df3f203709f35a96'
os.environ['CMAKE'] = '/workspace/scratch/8c7f57c41726/build-deps/cmake/data/bin/cmake'
spec = importlib.util.spec_from_file_location('ownership_checks', REPO / 'tests/framework-install-ownership.py')
checks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checks)


def snapshot():
    names = list(json.loads((EVIDENCE / 'first-source.json').read_text())['files'])
    names += ['cmake/guest-metadata-payloads.py']
    return {name: {'sha256': hashlib.sha256((REPO / name).read_bytes()).hexdigest(),
                   'bytes': (REPO / name).stat().st_size} for name in sorted(names)}


before = snapshot()
(EVIDENCE / 'final-source-before.json').write_text(json.dumps(before, indent=2, sort_keys=True) + '\n')
active = {'run': '', 'test': ''}
original_setup = checks.FrameworkInstallOwnership.setUp
original_command = checks.declarations.GuestMetadataDeclarations.command
original_install = checks.declarations.GuestMetadataDeclarations.install
original_stage = checks.FrameworkInstallOwnership.stage
original_complete = checks.envelope.complete


def setup(test):
    active['test'] = test._testMethodName
    original_setup(test)


def command(fixture, *arguments, **kwargs):
    result = original_command(fixture, *arguments, **kwargs)
    with (EVIDENCE / (active['run'] + '-commands.jsonl')).open('a') as output:
        output.write(json.dumps({'test': active['test'], 'cwd': str(fixture.root),
                                 'argv': [str(arg) for arg in arguments],
                                 'destdir': (kwargs.get('env') or {}).get('DESTDIR'),
                                 'returncode': result.returncode, 'output': result.stdout}) + '\n')
    return result


def install(fixture, project, component=None, **kwargs):
    destination = original_install(fixture, project, component, **kwargs)
    if active['run'] == 'final':
        output = EVIDENCE / 'installs' / active['test'] / (str(fixture.installs) + '-' + (component or 'all'))
        output.mkdir(parents=True)
        source = destination / 'share/darling/guest-metadata'
        if source.is_dir():
            shutil.copytree(source, output / 'metadata')
        plan = project.build / 'guest-image/declarations.json'
        if plan.is_file():
            shutil.copyfile(plan, output / 'declarations.json')
        aliases = [{'script': str(path.relative_to(project.build)),
                    'count': path.read_text().count('create_symlink "Versions/Current/Frameworks"')}
                   for path in project.build.rglob('cmake_install.cmake')]
        (output / 'parent-alias-actions.json').write_text(json.dumps(aliases, indent=2) + '\n')
    return destination


def stage(test, project):
    result = original_stage(test, project)
    if active['run'] == 'final':
        output = EVIDENCE / 'bounded-fixtures' / active['test']
        output.mkdir(parents=True)
        for source in project.source.rglob('CMakeLists.txt'):
            target = output / 'generated-source' / source.relative_to(project.source)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    return result


def complete(*args, **kwargs):
    try:
        receipt = original_complete(*args, **kwargs)
    except checks.envelope.EnvelopeError as error:
        if active['run'] == 'final':
            output = EVIDENCE / 'bounded-fixtures' / active['test']
            output.mkdir(parents=True, exist_ok=True)
            (output / 'envelope-refusal.json').write_text(json.dumps(
                {'error': str(error), 'receipt': error.receipt}, indent=2, sort_keys=True) + '\n')
        raise
    if active['run'] == 'final':
        output = EVIDENCE / 'bounded-fixtures' / active['test']
        output.mkdir(parents=True, exist_ok=True)
        (output / 'envelope-receipt.json').write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
        shutil.copyfile(Path(args[0]) / 'image.json', output / 'image.json')
    return receipt


checks.FrameworkInstallOwnership.setUp = setup
checks.declarations.GuestMetadataDeclarations.command = command
checks.declarations.GuestMetadataDeclarations.install = install
checks.FrameworkInstallOwnership.stage = stage
checks.envelope.complete = complete


def run(name, methods=None):
    active['run'] = name
    if methods is None:
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(checks.FrameworkInstallOwnership)
    else:
        suite = unittest.TestSuite(checks.FrameworkInstallOwnership(method) for method in methods)
    start = time.monotonic()
    with (EVIDENCE / (name + '.log')).open('w') as stream:
        result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    return {'tests': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
            'success': result.wasSuccessful(), 'seconds': round(time.monotonic() - start, 3)}


results = {'final': run('final')}
baseline = EVIDENCE / 'baseline-source'
for name in ('cmake/darling_framework.cmake', 'src/frameworks/CMakeLists.txt',
             'src/frameworks/System/CMakeLists.txt', 'src/frameworks/System/Info.plist'):
    target = baseline / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(subprocess.check_output(['git', 'show', BASE + ':' + name], cwd=REPO))
checks.FRAMEWORK_MODULE = baseline / 'cmake/darling_framework.cmake'
results['exact_old_helper_expected_failures'] = run('baseline-helper', [
    'test_owner_version_root_name_and_component_must_match',
    'test_managed_child_requires_explicit_parent',
    'test_component_selected_children_do_not_install_or_declare_parent_objects',
])
checks.FRAMEWORK_MODULE = REPO / 'cmake/darling_framework.cmake'
checks.SOURCE_ROOT = baseline
results['exact_old_system_expected_failure'] = run('baseline-system', [
    'test_actual_system_framework_and_roots_install_only_core',
])
checks.SOURCE_ROOT = REPO
after = snapshot()
(EVIDENCE / 'final-source-after.json').write_text(json.dumps(after, indent=2, sort_keys=True) + '\n')
results['sources_stable'] = before == after
results['bound_inputs'] = len(before)
results['baseline_commit'] = BASE
results['baseline_files'] = {str(path.relative_to(baseline)): {'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
    'bytes': path.stat().st_size} for path in baseline.rglob('*') if path.is_file()}
results['tool_versions'] = {}
for tool in (os.environ['CMAKE'], 'cc', 'python3'):
    results['tool_versions'][tool] = subprocess.check_output([tool, '--version'], text=True).splitlines()[0]
(EVIDENCE / 'test-results.json').write_text(json.dumps(results, indent=2, sort_keys=True) + '\n')
print(json.dumps(results, indent=2, sort_keys=True))
if not results['final']['success'] or not results['sources_stable']:
    sys.exit(1)
if results['exact_old_helper_expected_failures']['success'] or results['exact_old_system_expected_failure']['success']:
    sys.exit(2)
