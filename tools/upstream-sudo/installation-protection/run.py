#!/usr/bin/env python3
"""Build and run one fixed, bounded native installation-input control."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SERVER = ROOT / 'src/external/darlingserver'
REPOSITORY = 'burdettadam/darling'
REF = 'refs/heads/test/sudo-installation-protection'
WORKFLOW = 'Native installation protection'
WORKFLOW_PATH = '.github/workflows/installation-protection.yaml'
ROOT_INPUTS = (
    '.gitmodules', WORKFLOW_PATH, 'cmake/darling_guest_metadata.cmake',
    'cmake/guest-metadata-payloads.py',
    'tools/upstream-sudo/installation-protection/probe.cpp',
    'tools/upstream-sudo/installation-protection/run.py',
    'tools/upstream-sudo/installation-protection/README.md',
)
SERVER_INPUTS = (
    'src/guest-metadata.cpp', 'src/protected-installation.cpp',
    'src/startup-directories.cpp', 'src/filesystem-object.cpp', 'src/readable-object.cpp', 'src/utility.cpp',
    'src/prefix-setup.cpp', 'src/darlingserver.cpp',
    'internal-include/darlingserver/guest-metadata.hpp',
    'internal-include/darlingserver/protected-installation.hpp',
    'internal-include/darlingserver/startup-directories.hpp',
    'internal-include/darlingserver/filesystem-object.hpp',
    'internal-include/darlingserver/readable-object.hpp',
    'internal-include/darlingserver/utility.hpp',
    'internal-include/darlingserver/prefix-setup.hpp', 'internal-include/darlingserver/kernel-overlay.hpp',
    'internal-include/darlingserver/run-mode.hpp',
    'tests/host/extract-static.sh',
)
QUALIFICATION = {key: False for key in (
    'guest_execution_qualified', 'guest_ownership_activation_qualified',
    'set_id_exec_qualified', 'prefix_migration_qualified',
    'fork_boundary_qualified', 'credential_transition_qualified',
    'native_payload_immutable', 'installation_freshness_qualified',
)}
ENV = {'PATH': '/usr/bin:/bin', 'LANG': 'C', 'LC_ALL': 'C'}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    with Path(path).open('x') as output:
        json.dump(value, output, indent=2, sort_keys=True)
        output.write('\n')


def git(repository, *arguments):
    return subprocess.check_output(['/usr/bin/git', '-C', str(repository), *arguments],
                                   env=ENV, timeout=10).decode().strip()


def source_inventory():
    head = git(ROOT, 'rev-parse', 'HEAD')
    component = git(SERVER, 'rev-parse', 'HEAD')
    if head != os.environ.get('GITHUB_SHA'):
        raise ValueError('Root source does not equal the hosted candidate SHA')
    expected = '160000 commit ' + component + '\tsrc/external/darlingserver'
    if git(ROOT, 'ls-tree', head, 'src/external/darlingserver') != expected:
        raise ValueError('The populated server does not equal the root gitlink')
    files = {}
    for repository, revision, names in ((ROOT, head, ROOT_INPUTS), (SERVER, component, SERVER_INPUTS)):
        for name in names:
            path = repository / name
            if path.is_symlink() or not path.is_file():
                raise ValueError('Source must be an ordinary file: ' + str(path))
            committed = subprocess.check_output(['/usr/bin/git', '-C', str(repository), 'show', revision + ':' + name],
                                                env=ENV, timeout=10)
            actual = path.read_bytes()
            if committed != actual:
                raise ValueError('Source differs from exact committed bytes: ' + str(path))
            files[str(path.relative_to(ROOT))] = hashlib.sha256(actual).hexdigest()
    return {'root_commit': head, 'server_commit': component, 'files': files}


def hosted_context(work):
    environment = os.environ
    if (os.getuid() == 0 or os.getgid() == 0 or platform.machine() != 'x86_64' or
            environment.get('GITHUB_ACTIONS') != 'true' or environment.get('RUNNER_ENVIRONMENT') != 'github-hosted' or
            environment.get('GITHUB_REPOSITORY') != REPOSITORY or environment.get('GITHUB_REF') != REF or
            environment.get('GITHUB_WORKFLOW') != WORKFLOW or
            environment.get('GITHUB_WORKFLOW_REF') != REPOSITORY + '/' + WORKFLOW_PATH + '@' + REF):
        raise ValueError('Use the fixed ordinary public hosted workflow')
    release = dict(line.split('=', 1) for line in Path('/etc/os-release').read_text().splitlines()
                   if '=' in line and not line.startswith('#'))
    if release.get('ID', '').strip('"') != 'ubuntu' or release.get('VERSION_ID', '').strip('"') != '26.04':
        raise ValueError('The fixed native target is Ubuntu 26.04')
    run_id, attempt = environment.get('GITHUB_RUN_ID', ''), environment.get('GITHUB_RUN_ATTEMPT', '')
    if not re.fullmatch(r'[1-9][0-9]*', run_id) or not re.fullmatch(r'[1-9][0-9]*', attempt):
        raise ValueError('Missing exact run/attempt identity')
    temporary = Path(environment['RUNNER_TEMP']).resolve(strict=True)
    expected = temporary / ('installation-protection-' + run_id + '-' + attempt)
    if not work.is_absolute() or work != expected or os.path.lexists(work):
        raise ValueError('Use the fresh fixed direct child of canonical RUNNER_TEMP')
    if Path(environment['GITHUB_WORKSPACE']).resolve(strict=True) != ROOT:
        raise ValueError('Controller must run from the bound checkout')
    event_path = Path(environment['GITHUB_EVENT_PATH'])
    if event_path.stat().st_size > 1024 * 1024:
        raise ValueError('Unexpected event size')
    repository = json.loads(event_path.read_text()).get('repository', {})
    if repository.get('full_name') != REPOSITORY or repository.get('private') is not False:
        raise ValueError('A public-fork event is required')
    return {'repository': REPOSITORY, 'ref': REF, 'run_id': run_id, 'attempt': attempt,
            'event_sha256': digest(event_path), 'native_uid': os.getuid(), 'native_gid': os.getgid(),
            'kernel': platform.release(), 'runner': 'ubuntu-26.04'}


def discover_cmake(original_path):
    found = shutil.which('cmake', path=original_path)
    if not found or not Path(found).is_absolute():
        raise ValueError('The hosted PATH must provide an absolute CMake executable')
    candidate = Path(found).resolve(strict=True)
    if not candidate.is_file() or not os.access(candidate, os.X_OK):
        raise ValueError('The hosted CMake must resolve to a regular executable')
    # The caller inventories this exact resolved path before any build. Do not
    # search again using the deliberately minimal subprocess environment.
    return str(candidate)


def tool_inventory(cmake):
    tools = {}
    for path in ('/usr/bin/c++', cmake, '/usr/bin/sudo', '/usr/bin/timeout', '/usr/bin/git', '/usr/bin/ldd', sys.executable):
        tools[path] = native_file(path)
        if not os.access(path, os.X_OK):
            raise ValueError('Native tool is not executable: ' + path)
        argument = '-V' if path == '/usr/bin/sudo' else '--version'
        output = subprocess.check_output([path, argument], env=ENV, stderr=subprocess.STDOUT, timeout=5)
        if len(output) > 65536:
            raise ValueError('Unexpected native version output size')
        tools[path]['version'] = output.decode(errors='replace')[:4096]
    tools['/bin/sh'] = native_file('/bin/sh')
    return tools


def native_file(path):
    candidate = Path(path).resolve(strict=True)
    observation = candidate.stat()
    if observation.st_uid != 0 or observation.st_mode & 0o022 or not candidate.is_file():
        raise ValueError('Native dependency is not a protected file: ' + str(candidate))
    return {'path': str(candidate), 'sha256': digest(candidate), 'size': observation.st_size}


def native_libraries(binary):
    output = subprocess.check_output(['/usr/bin/ldd', str(binary)], env=ENV,
                                     stderr=subprocess.STDOUT, timeout=5)
    if len(output) > 65536:
        raise ValueError('Unexpected native dependency output size')
    libraries = {}
    for line in output.decode().splitlines():
        if 'not found' in line:
            raise ValueError('A native runtime dependency is unavailable')
        match = re.search(r'(?:=>\s+)?(/[^\s]+)\s+\(', line)
        if match:
            libraries[match[1]] = native_file(match[1])
        elif not re.fullmatch(r'\s*linux-vdso\.so\.[0-9]+\s+\(0x[0-9a-f]+\)', line):
            raise ValueError('Unexpected native dependency record')
    if not libraries:
        raise ValueError('No native runtime dependencies observed')
    return libraries


def build(work, cmake='/usr/bin/cmake'):
    """Ordinary-only build entry, also used by local compile/refusal validation."""
    work = Path(work)
    work.mkdir(mode=0o700)
    producer = work / 'producer'
    producer.mkdir()
    module = str(ROOT / 'cmake/darling_guest_metadata.cmake')
    if ']====]' in module:
        raise ValueError('Unexpected source path')
    (producer / 'CMakeLists.txt').write_text('''cmake_minimum_required(VERSION 3.14)
project(fixed_installation_protection NONE)
include([====[''' + module + ''']====])
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/fixture-bytes" "fixed native installation control\\n")
install(FILES "${CMAKE_CURRENT_BINARY_DIR}/fixture-bytes" DESTINATION libexec/darling/private RENAME file)
install(FILES "${CMAKE_CURRENT_BINARY_DIR}/fixture-bytes" DESTINATION libexec/darling RENAME alias)
install(FILES "${CMAKE_CURRENT_BINARY_DIR}/fixture-bytes" DESTINATION libexec/darling/private/tmp RENAME child)
darling_declare_guest_metadata(PATH private TYPE directory UID 0 GID 0 MODE 0755 COMPONENT core)
darling_declare_guest_metadata(PATH private/file TYPE file UID 123 GID 456 MODE 0600 COMPONENT core)
set(alias_uid 123)
if(FIXTURE_CASE STREQUAL "conflict")
    set(alias_uid 124)
endif()
darling_declare_guest_metadata(PATH alias TYPE file UID ${alias_uid} GID 456 MODE 0600 COMPONENT core)
darling_declare_guest_metadata(PATH link TYPE symlink UID 0 GID 0 MODE 0777 COMPONENT core TARGET private/file)
darling_declare_guest_metadata(PATH private/tmp TYPE directory UID 0 GID 0 MODE 1777 COMPONENT core)
if(FIXTURE_CASE STREQUAL "descendant")
    darling_declare_guest_metadata(PATH private/tmp/child TYPE file UID 0 GID 0 MODE 0644 COMPONENT core)
endif()
darling_install_guest_metadata_declarations()
darling_install_guest_metadata_payloads()
''')
    arrays = []
    installed_files = {}
    with (work / 'producer.log').open('xb') as log:
        for case in ('fixture', 'descendant', 'conflict'):
            destination = work / ('producer-' + case)
            prefix = destination / 'installed'
            subprocess.run([cmake, '-S', str(producer), '-B', str(destination), '-DFIXTURE_CASE=' + case,
                            '-DCMAKE_INSTALL_PREFIX=' + str(prefix), '-DPython3_EXECUTABLE=' + sys.executable],
                           env=ENV, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                           timeout=15, check=True)
            subprocess.run([cmake, '--install', str(destination)],
                           env=ENV, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                           timeout=15, check=True)
            catalogs = prefix / 'share/darling/guest-metadata'
            for suffix, filename in (('catalog', 'core.json'), ('manifest', 'generation.manifest'),
                                     ('payloads', 'payloads.manifest')):
                data = (catalogs / filename).read_bytes()
                if case != 'conflict' or suffix != 'payloads':
                    arrays.append('static const unsigned char ' + case + '_' + suffix + '[] = {' +
                                  ','.join(str(byte) for byte in data) + '};\n')
                installed_files[case + '/' + filename] = hashlib.sha256(data).hexdigest()
            data = (prefix / 'libexec/darling/private/file').read_bytes()
            if data != b'fixed native installation control\n':
                raise ValueError('The fixed installed payload bytes differ')
            if case == 'fixture':
                arrays.append('static const unsigned char fixed_payload_bytes[] = {' +
                              ','.join(str(byte) for byte in data) + '};\n')
            installed_files[case + '/private/file'] = hashlib.sha256(data).hexdigest()
    (work / 'fixture.inc').write_text(''.join(arrays))
    with (work / 'startup.inc').open('xb') as output:
        subprocess.run(['/bin/sh', str(SERVER / 'tests/host/extract-static.sh'), str(SERVER / 'src/darlingserver.cpp'),
                        'procFdPath', 'makeSetupDir', 'optionPathsArePlain', 'moveOntoPrefix', 'checkImageSource', 'mountOverlayfs'],
                       env=ENV, stdout=output, stderr=subprocess.PIPE, timeout=10, check=True)
    command = ['/usr/bin/c++', '-std=c++17', '-O1', '-g', '-D_FORTIFY_SOURCE=3', '-Wall', '-Wextra', '-Werror',
               '-I' + str(SERVER / 'internal-include'),
               '-DINSTALLATION_FIXTURE_INC="' + str(work / 'fixture.inc') + '"',
               '-DSTARTUP_HELPERS_INC="' + str(work / 'startup.inc') + '"', str(HERE / 'probe.cpp')]
    command += [str(SERVER / 'src' / name) for name in
                ('guest-metadata.cpp', 'protected-installation.cpp', 'startup-directories.cpp',
                 'filesystem-object.cpp', 'readable-object.cpp', 'utility.cpp', 'prefix-setup.cpp')]
    command += ['-lcrypto', '-o', str(work / 'probe')]
    with (work / 'build.log').open('xb') as log:
        subprocess.run(command, env=ENV, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                       timeout=45, check=True)
    return {'command': command, 'binary_sha256': digest(work / 'probe'),
            'fixture_bytes_sha256': digest(work / 'fixture.inc'), 'startup_helpers_sha256': digest(work / 'startup.inc'),
            'ordinary_installed_fixture_sha256': installed_files}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    arguments = parser.parse_args()
    work = arguments.work
    context = hosted_context(work)
    before = source_inventory()
    cmake = discover_cmake(os.environ.get('PATH', ''))
    tools = tool_inventory(cmake)
    context['cmake_executable'] = cmake
    context['kernel_observation'] = {key: getattr(platform.uname(), key)
                                     for key in ('system', 'release', 'version', 'machine')}
    command = ['/usr/bin/sudo', '-n', '--', '/usr/bin/timeout', '-s', 'KILL', '70',
               str(work / 'probe'), str(os.getuid()), str(os.getgid())]
    stage, failed_stage = 'build', None
    build_result, libraries, after = None, None, None
    errors, observations = [], []
    status, native_started = None, False
    try:
        build_result = build(work, cmake=cmake)
        stage = 'native-dependencies'
        libraries = native_libraries(work / 'probe')
        stage = 'native-execution'
        with (work / 'native.jsonl').open('xb') as output, (work / 'native.stderr').open('xb') as stderr:
            try:
                status = subprocess.run(command, env=ENV, stdin=subprocess.DEVNULL, stdout=output,
                                        stderr=stderr, timeout=80, check=False).returncode
                native_started = True
            except subprocess.TimeoutExpired:
                native_started = True
                raise
        stage = 'post-execution-inventory'
        after = source_inventory()
        if (tools != tool_inventory(cmake) or before != after or
                libraries != {path: native_file(path) for path in libraries} or
                digest(work / 'probe') != build_result['binary_sha256']):
            raise ValueError('Execution inputs changed')
        stage = 'receipts'
    except (OSError, ValueError, subprocess.SubprocessError) as failure:
        failed_stage = stage
        errors.append(str(failure)[:2048])
    # Preserve partial observations even if compilation or the post-execution
    # inventory failed. No evidence file from another work directory is used.
    if not work.is_dir() or work.is_symlink():
        raise ValueError('No private work directory available for a failure report')
    try:
        if (work / 'native.jsonl').exists():
            if ((work / 'native.jsonl').stat().st_size > 65536 or
                    (work / 'native.stderr').stat().st_size > 65536):
                raise ValueError('Fixed native output bound exceeded')
            lines = (work / 'native.jsonl').read_text().splitlines()
            if len(lines) > 64 or any(len(line) > 4096 for line in lines):
                raise ValueError('Fixed native receipt bound exceeded')
            observations = [json.loads(line) for line in lines]
            if any(not isinstance(item, dict) or not isinstance(item.get('event'), str) or
                   item.get('result') not in (None, 'PASS', 'FAIL', 'NOT_RUN') for item in observations):
                raise ValueError('Invalid fixed native receipt type')
    except (OSError, ValueError, UnicodeError) as failure:
        failed_stage = failed_stage or 'receipts'
        errors.append(str(failure)[:2048])
        observations = []
    successful = {item.get('event') for item in observations if item.get('result') == 'PASS'}
    required = {'kernel-overlay-capture', 'protected-root-snapshot-and-final-directory', 'ordinary-owned-catalog',
                'ordinary-owned-payload-node', 'writable-intermediate-parent', 'writable-lower-root',
                'writable-catalog-directory', 'declared-child-through-writable-directory',
                'conflicting-held-hardlink-declarations', 'all-native-children-reaped', 'cleanup',
                'protected-payload-sealed-copy', 'ordinary-owned-payload-record', 'writable-payload-record',
                'malformed-payload-record', 'mismatched-payload-generation', 'native-payload-byte-change',
                'changed-native-payload-refused', 'restored-protected-payload-sealed-copy',
                'native-installation-protection'}
    for name, value in (
            ('source-inventory.json', {'before': before, 'after': after}),
            ('tool-inventory.json', {'tools': tools, 'runtime_libraries': libraries})):
        try:
            write_json(work / name, value)
        except (OSError, ValueError) as failure:
            failed_stage = failed_stage or 'inventory-output'
            errors.append(str(failure)[:2048])
    passed = status == 0 and not errors and required <= successful and not any(item.get('result') == 'FAIL' for item in observations)
    if not passed and not failed_stage:
        failed_stage = 'native-execution' if status else 'receipts'
    log_hashes = {}
    try:
        for name in ('native.jsonl', 'native.stderr', 'build.log', 'producer.log'):
            if (work / name).is_file():
                log_hashes[name] = digest(work / name)
    except OSError as failure:
        failed_stage = failed_stage or 'log-inventory'
        errors.append(str(failure)[:2048])
        passed = False
    report = {'context': context, 'build': build_result, 'command': command, 'status': status, 'errors': errors,
              'stage': 'complete' if passed else failed_stage,
              'native_execution': 'STARTED' if native_started else 'NOT_RUN',
              'cleanup_established': {'cleanup', 'all-native-children-reaped'} <= successful,
              'result': 'PASS' if passed else 'FAIL', 'observations': observations,
              'production_protected_snapshot_observed': passed,
              'production_protected_payload_capture_observed': passed,
              'qualification': QUALIFICATION, 'missing_required_receipts': sorted(required - successful),
              'log_sha256': log_hashes}
    write_json(work / 'report.json', report)
    print(json.dumps({'result': report['result'], 'work': str(work), 'qualification': QUALIFICATION}, sort_keys=True))
    return 0 if passed else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, subprocess.SubprocessError) as failure:
        print('installation protection control refused or failed: ' + str(failure), file=sys.stderr)
        raise SystemExit(1)
