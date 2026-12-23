#!/usr/bin/env python3
"""Build the production core graph and package a bounded initial guest runtime.

No installed host runtime, cached build, replacement syscalls, downloaded Apple
images or prebuilt Darling libraries are accepted. This builder never executes
a guest; the existing VM controller owns that separately bound experiment.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import importlib.util
import itertools
import json
import multiprocessing
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import struct
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


contract = load('initial_macho_build_contract', HERE / 'contract.py')
native = load('initial_macho_native_builder', HERE.parent / 'server-startup/build.py')
require, encoded, reference = contract.require, contract.encoded, contract.reference
ENVIRONMENT = dict(native.ENVIRONMENT)
MAX_SOURCE_FILE = 256 * 1024**2
SOURCE_BATCH_SIZE = 512
CONFIGURATION = ('-G', 'Unix Makefiles', '-DCMAKE_INSTALL_PREFIX=/usr', '-DCOMPONENTS=core',
    '-DDARLING_BUILD_MACHO=ON', '-DDARLING_ARCHS=x86_64', '-DCMAKE_BUILD_TYPE=Release',
    '-DSWIFT_TOOLCHAIN=OFF', '-DENABLE_METAL=OFF', '-DDARLING_NO_CCACHE=ON',
    '-DADHOC_CODESIGN=ON', '-DDSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION=OFF',
    '-DDARLING_TEST_READONLY_STAT_PROBE=ON',
    '-DDARLING_TEST_PATH_STAT_DISPATCH=ON',
    '-DDARLING_TEST_CWD_DISPATCH=ON',
    '-DCMAKE_C_COMPILER=/usr/bin/clang', '-DCMAKE_CXX_COMPILER=/usr/bin/clang++',
    # Avoid a separate CMake progress command for every Make rule.
    '-DCMAKE_RULE_MESSAGES=OFF', '-DCMAKE_EXPORT_COMPILE_COMMANDS=ON')
RUNTIME_COMPONENTS = ('usr/lib', contract.MLDR)
INTERPRETER = '/opt/composefs-runtime/ld-linux-x86-64.so.2'
LIBRARY_PATH = '/opt/composefs-runtime'
POLICY_CALLER_MODE = 'caller-memory'
POLICY_CALLER_DEFINES = ('-DDARLING_POLICY_MACH_VM=1', '-DDARLING_POLICY_READONLY_STAT=1')


def build_profile(startup_pipe_streams=False, *, regular_file_read=False, directory_descriptions=False,
                  directory_enumeration=False, path_queries=False, ordinary_replacement=False,
                  ordinary_replacement_closed_stderr=False, ordinary_context_lifecycle=False,
                  ordinary_inverse_lifetime=False, ordinary_replacement_refusal=False,
                  ordinary_returning_exec=False, ordinary_user_exec=False, visudo_parser=False, sudo_version=False,
                  selected_fork=False, selected_child_exec=False, disk_image_generation=None,
                  pam_stat_fixture=False):
    require(type(startup_pipe_streams) is bool and type(regular_file_read) is bool and
            type(directory_descriptions) is bool and type(directory_enumeration) is bool and type(path_queries) is bool and
            (not regular_file_read or startup_pipe_streams) and
            (not directory_descriptions or regular_file_read) and
            (not directory_enumeration or directory_descriptions) and
            (not path_queries or directory_enumeration) and type(ordinary_replacement) is bool and
            (not ordinary_replacement or path_queries) and type(ordinary_replacement_closed_stderr) is bool and
            (not ordinary_replacement_closed_stderr or ordinary_replacement) and
            type(ordinary_context_lifecycle) is bool and
            (not ordinary_context_lifecycle or ordinary_replacement_closed_stderr) and
            type(ordinary_inverse_lifetime) is bool and
            (not ordinary_inverse_lifetime or (ordinary_replacement and not ordinary_replacement_closed_stderr and
                                               not ordinary_context_lifecycle)) and
            type(ordinary_replacement_refusal) is bool and
            (not ordinary_replacement_refusal or (ordinary_replacement and not ordinary_replacement_closed_stderr and
                                                  not ordinary_context_lifecycle and not ordinary_inverse_lifetime)) and
            type(ordinary_returning_exec) is bool and
            (not ordinary_returning_exec or (ordinary_replacement and not ordinary_replacement_closed_stderr and
                not ordinary_context_lifecycle and not ordinary_inverse_lifetime and not ordinary_replacement_refusal)) and
            type(selected_child_exec) is bool and (not selected_child_exec or selected_fork) and
            type(selected_fork) is bool and (not selected_fork or (path_queries and not ordinary_replacement and
                not ordinary_returning_exec and not ordinary_user_exec and not ordinary_context_lifecycle and
                not ordinary_inverse_lifetime and not ordinary_replacement_refusal and not visudo_parser and
                not sudo_version)) and
            type(visudo_parser) is bool and type(sudo_version) is bool and not (visudo_parser and sudo_version) and
            (not (visudo_parser or sudo_version) or ordinary_user_exec) and type(ordinary_user_exec) is bool and
            (not ordinary_user_exec or (ordinary_replacement and not ordinary_replacement_closed_stderr and
                not ordinary_context_lifecycle and not ordinary_inverse_lifetime and
                not ordinary_replacement_refusal and not ordinary_returning_exec)),
            'invalid initial path/directory/file/stream selection')
    require(disk_image_generation is None or (disk_image_generation in ('a', 'b') and path_queries and
            not ordinary_replacement and not selected_fork and not selected_child_exec),
            'disk parser requires its separate path-query profile')
    require(type(pam_stat_fixture) is bool and (not pam_stat_fixture or
            (directory_descriptions and directory_enumeration and not path_queries and
             not ordinary_replacement and disk_image_generation is None)),
            'PAM stat fixture requires the standalone directory enumeration profile')
    if ordinary_replacement:
        configuration, mode, defines = build_profile(startup_pipe_streams, regular_file_read=regular_file_read,
            directory_descriptions=directory_descriptions, directory_enumeration=directory_enumeration,
            path_queries=path_queries)
        if ordinary_returning_exec or ordinary_user_exec:
            configuration += ('-DDSERVER_HOST_TESTS_IN_ALL=OFF', '-DDARLING_BUILD_MESSAGE_QUEUE_TESTS=ON')
        if visudo_parser or sudo_version:
            configuration = tuple('-DCOMPONENTS=cli' if item == '-DCOMPONENTS=core' else item
                                  for item in configuration) + ('-DDARLING_GENERATE_CLI_IMAGE_DECLARATIONS=ON',)
            defines += (contract.SUDO_DEFINE if sudo_version else contract.PARSER_DEFINE,)
        return configuration, mode, defines + ('-DDARLING_POLICY_ORDINARY_REPLACEMENT=1',) + (
            ('-DDARLING_POLICY_SELECTED_FORK=1',) if selected_fork else ()) + (
            (contract.USER_EXEC_DEFINE,) if ordinary_user_exec else ()) + (
            ('-DDARLING_POLICY_REPLACEMENT_CLOSED_STDERR=1',) if ordinary_replacement_closed_stderr else ()) + (
            ('-DDARLING_POLICY_RETURNING_EXEC=1',) if ordinary_returning_exec else ())
    if path_queries:
        configuration, _, defines = build_profile(startup_pipe_streams, regular_file_read=regular_file_read,
            directory_descriptions=directory_descriptions, directory_enumeration=directory_enumeration)
        selected_configuration = ('-DDARLING_TEST_ORDINARY_FORK_OPERATIONS=ON', '-DDARLING_TEST_FORK_BIRTH=ON', '-DDARLING_TEST_SELECTED_FORK_CHANNELS=ON',
                                  '-DDARLING_SELECTED_FORK_BINDING_READY=ON') if selected_fork else ()
        selected_define = (('-DDARLING_POLICY_SELECTED_FORK=1',) if selected_fork else ()) + (
            ('-DDARLING_POLICY_SELECTED_CHILD_EXEC=1',) if selected_child_exec else ())
        if disk_image_generation is not None:
            configuration = tuple('-DCOMPONENTS=cli' if item == '-DCOMPONENTS=core' else item
                                  for item in configuration) + ('-DWITH_GUEST_BLKID_SNAPSHOT=ON', '-DMACFORK_BUILD_REZ=ON',
                                                            '-DDARLING_BUILD_MESSAGE_QUEUE_TESTS=ON')
            configuration += ('-DDARLING_SELECTED_DISK_GENERATION=' + disk_image_generation,)
            selected_define += (contract.DISK_DEFINE,)
            if disk_image_generation == 'b':
                selected_define += (contract.DISK_B_DEFINE,)
        return (configuration + ('-DDARLING_TEST_PUBLIC_PATH_QUERIES=ON',) + selected_configuration,
                'caller-path-queries', defines + ('-DDARLING_POLICY_PUBLIC_PATH_QUERIES=1',) + selected_define)
    if directory_enumeration:
        configuration, _, defines = build_profile(startup_pipe_streams, regular_file_read=regular_file_read,
                                                  directory_descriptions=directory_descriptions)
        return (configuration + ('-DDARLING_TEST_PUBLIC_ENUMERATION=ON',), 'caller-enumeration',
                defines + ('-DDARLING_POLICY_PUBLIC_ENUMERATION=1',) +
                ((contract.PAM_STAT_DEFINE,) if pam_stat_fixture else ()))
    if directory_descriptions:
        configuration, _, defines = build_profile(startup_pipe_streams, regular_file_read=regular_file_read)
        return (configuration + ('-DDARLING_TEST_PUBLIC_DIRECTORY=ON',), 'caller-directories',
                defines + ('-DDARLING_POLICY_PUBLIC_DIRECTORY=1',))
    if regular_file_read:
        return (CONFIGURATION + ('-DDARLING_TEST_STARTUP_PIPE_STREAMS=ON',
                '-DDARLING_TEST_PUBLIC_FILE_OPEN=ON', '-DDARLING_TEST_PUBLIC_FILE_READ=ON'),
                'caller-files', POLICY_CALLER_DEFINES + ('-DDARLING_POLICY_STARTUP_PIPE_STREAMS=1',
                '-DDARLING_POLICY_PUBLIC_FILE_READ=1'))
    if startup_pipe_streams:
        return (CONFIGURATION + ('-DDARLING_TEST_STARTUP_PIPE_STREAMS=ON',),
                'caller-streams', POLICY_CALLER_DEFINES + ('-DDARLING_POLICY_STARTUP_PIPE_STREAMS=1',))
    return CONFIGURATION, POLICY_CALLER_MODE, POLICY_CALLER_DEFINES


def tool_inventory(generator='make'):
    result = native.tool_inventory()
    for name in ('patchelf', 'ninja') if generator == 'ninja' else ('patchelf',):
        path = shutil.which(name, path=ENVIRONMENT['PATH'])
        require(path is not None, 'missing explicit build/packaging tool: ' + name)
        resolved = Path(path).resolve(strict=True)
        result[name] = {'path': path, 'resolved_path': str(resolved), **native.regular(resolved),
            'version': native.run([path, '--version'], timeout=20).decode('utf-8').splitlines()[0]}
    return result


def git(directory, *arguments):
    return subprocess.run(['git', '-C', str(directory), *arguments], env=ENVIRONMENT,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=90).stdout


def source_batch(directory, relative, entries):
    files, links, total = {}, [], 0
    for raw in entries:
        metadata, spelling = raw.split(b'\t', 1)
        mode, blob, stage = metadata.decode().split()
        name = spelling.decode('utf-8')
        contract.relative_name(name)
        require(stage == '0', 'unmerged core source input')
        key = name if relative == '.' else relative + '/' + name
        path = directory / name
        if mode == '160000':
            links.append((key, blob))
            continue
        require(key not in files and mode in ('100644', '100755', '120000'), 'unexpected tracked core source mode')
        if mode == '120000':
            require(path.is_symlink(), 'tracked core source link was replaced')
            target = os.readlink(path)
            row = {'kind': 'symlink', 'target': target, **reference(os.fsencode(target))}
        else:
            raw = contract.read_regular(path, MAX_SOURCE_FILE)
            row = {'kind': 'file', **reference(raw)}
            total += len(raw)
            require(total <= 8 * 1024**3, 'materialized core source exceeds bound')
        files[key] = {'repository': relative, 'path': name, 'mode': mode, 'blob': blob, **row}
    return files, links, total


def source_inventory(checkout, *, jobs=1, wide=False):
    """Retain both Git blob IDs and materialized hashes, including LFS.

    Each pass reads the complete tracked tree afresh, including gitlinks.
    """
    if jobs == 1:
        return collect_sources(checkout, None, wide=wide)
    with ProcessPoolExecutor(max_workers=min(jobs, 6), mp_context=multiprocessing.get_context('fork')) as pool:
        return collect_sources(checkout, pool, wide=wide)


def source_task(task):
    return source_batch(*task)


def source_batches(pool, inputs):
    # Schedule small sibling repositories alongside chunks of larger ones;
    # previously a small repository was hashed serially while workers idled.
    # Keep the same bounded window, materialized bytes and deterministic order.
    def tasks():
        for relative, directory, index in inputs:
            entries = index.split(b'\0')
            if entries and not entries[-1]:
                entries.pop()
            for offset in range(0, len(entries), SOURCE_BATCH_SIZE):
                yield directory, relative, entries[offset:offset + SOURCE_BATCH_SIZE]
    pending = iter(tasks())
    while window := list(itertools.islice(pending, 8)):
        yield from (pool.map(source_task, window) if pool is not None else map(source_task, window))


def repository_inputs(checkout, link):
    relative, expected = link
    directory = checkout if relative == '.' else checkout / relative
    # Split from the right so a newline in the checkout path stays in the path.
    identity = git(directory, 'rev-parse', '--show-toplevel', 'HEAD', 'HEAD^{tree}')
    top, commit, tree = identity.decode().rstrip('\n').rsplit('\n', 2)
    require(Path(top).resolve() == directory.resolve(), 'unmaterialized core source repository: ' + relative)
    require(not git(directory, 'status', '--porcelain', '--untracked-files=no').strip(),
            'dirty core source repository: ' + relative)
    require(expected is None or commit == expected, 'core repository differs from selected gitlink: ' + relative)
    return relative, directory, {'commit': commit, 'tree': tree}, git(directory, 'ls-files', '--stage', '-z')


def collect_sources(checkout, pool, *, wide=False):
    # Inspect sibling repositories in bounded groups on the same workers as
    # file hashing. Only the parent expands gitlinks and merges in index order.
    repositories, files, queue = {}, {}, [('.', None)]
    inspect = partial(repository_inputs, checkout)
    total = 0
    while queue:
        batch, queue = queue[:4], queue[4:]
        inputs = pool.map(inspect, batch) if pool and len(batch) > 1 else map(inspect, batch)
        selected = []
        for relative, directory, identity, index in inputs:
            repositories[relative] = identity
            selected.append((relative, directory, index))
        def batches():
            if wide:
                yield from source_batches(pool, selected)
            else:
                for relative, directory, index in selected:
                    entries = index.split(b'\0')
                    if entries and not entries[-1]:
                        entries.pop()
                    read = partial(source_batch, directory, relative)
                    if pool is None or len(entries) <= SOURCE_BATCH_SIZE:
                        yield read(entries)
                        continue
                    window = 8 * SOURCE_BATCH_SIZE
                    for offset in range(0, len(entries), window):
                        stop = min(offset + window, len(entries))
                        yield from pool.map(read, (entries[i:i + SOURCE_BATCH_SIZE]
                                                   for i in range(offset, stop, SOURCE_BATCH_SIZE)))
        for rows, links, size in batches():
            total += size
            require(total <= 8 * 1024**3, 'materialized core source exceeds bound')
            require(files.keys().isdisjoint(rows), 'duplicate tracked core source')
            files.update(rows)
            queue.extend(links)
    require(len(repositories) >= 5 and len(files) >= 1000 and
            'src/startup/mldr/initial_image.c' in files and 'tools/upstream-sudo/policy/command.c' in files,
            'core source closure is incomplete')
    return {'repositories': repositories, 'files': files, 'bytes': total}


class Commands:
    def __init__(self, work):
        self.work, self.rows = work, []

    def run(self, label, arguments, *, environment=None, timeout=7200):
        require(re.fullmatch('[a-z0-9-]+', label), 'invalid build stage')
        path = self.work / (label + '.log')
        row = {'stage': label, 'arguments': [str(item) for item in arguments], 'status': 'started'}
        self.rows.append(row)
        started = time.monotonic()
        try:
            with path.open('xb') as output:
                result = subprocess.run(row['arguments'], env=environment or ENVIRONMENT,
                    stdout=output, stderr=subprocess.STDOUT, timeout=timeout, check=False)
            row.update(status='completed' if result.returncode == 0 else 'failed', returncode=result.returncode)
            require(result.returncode == 0, label + ' failed; original output: ' + str(path))
        except subprocess.TimeoutExpired:
            row.update(status='timed-out')
            raise
        finally:
            row['elapsed_seconds'] = round(time.monotonic() - started, 3)
            print(f"Core {label} took {row['elapsed_seconds']:.2f}s", flush=True)
            if path.is_file():
                row['log'] = reference(contract.read_regular(path, MAX_SOURCE_FILE))
            (self.work / 'commands.json').write_bytes(encoded(self.rows))


def ninja_dependency_directories(build):
    """Bind actual compiler outputs to their recorded invocation directory.

    CMake Ninja normally runs the compiler from the top-level build tree,
    unlike Unix Makefiles. Do not infer relative dependency paths from target
    directories. Reject missing evidence for built C/C++ translation units.
    """
    rows = json.loads(contract.read_regular(build / 'compile_commands.json', MAX_SOURCE_FILE))
    require(isinstance(rows, list) and rows, 'missing Ninja compiler command inventory')
    directories = {}
    for row in rows:
        cwd = Path(row['directory']).resolve(strict=True)
        require(cwd.is_relative_to(build), 'Ninja compiler working directory outside build')
        tokens = row.get('arguments') or shlex.split(row['command'])
        output = row.get('output')
        if output is None:
            require('-o' in tokens and tokens.index('-o') + 1 < len(tokens),
                    'Ninja compiler command lacks explicit output')
            output = tokens[tokens.index('-o') + 1]
        target = (cwd / output).resolve()
        require(target.is_relative_to(build), 'Ninja compiler output outside build')
        if not target.is_file():  # EXCLUDE_FROM_ALL and other unbuilt targets
            continue
        if '-MF' in tokens:
            index = tokens.index('-MF') + 1
            require(index < len(tokens), 'missing Ninja compiler depfile argument')
            depfile = (cwd / tokens[index]).resolve()
        else:
            depfile = Path(str(target) + '.d')
        if not depfile.is_file():
            require(Path(row['file']).suffix.lower() not in
                    ('.c', '.cc', '.cpp', '.cxx', '.c++', '.m', '.mm'),
                    'missing retained Ninja compiler depfile: ' + str(target))
            continue
        require(depfile.is_relative_to(build), 'Ninja depfile outside build')
        require(directories.setdefault(depfile, cwd) == cwd, 'ambiguous Ninja dependency directory')
    require(directories, 'no retained Ninja compiler dependency files')
    return directories


def scan_dependencies(checkout, build, sources, depfiles, depfile_directories=None):
    project, generated, system, mappings = {}, {}, {}, {}

    # Each depfile is parsed and recorded. Resolve a repeated prerequisite
    # once per worker and scan, keeping distinct SDK aliases and working
    # directories separate. Never carry observations into a later build.
    seen = set()

    def record_dependencies(depfile):
        raw = contract.read_regular(depfile, contract.MAX_INVENTORY)
        directory = None
        for spelling in native.make_dependencies(raw.decode('utf-8')):
            if spelling.startswith('/'):
                absolute = spelling
            else:
                if directory is None:
                    if depfile_directories is None:
                        directory = native.dependency_directory(depfile, build)
                    else:
                        require(depfile in depfile_directories,
                                'unknown Ninja relative dependency working directory')
                        directory = depfile_directories[depfile]
                absolute = str(directory / spelling)
            if absolute in seen:
                continue
            seen.add(absolute)
            path = Path(absolute)
            resolved = path.resolve(strict=True)
            if resolved.is_relative_to(checkout):
                key = str(resolved.relative_to(checkout))
                require(key in sources['files'] and sources['files'][key]['kind'] == 'file',
                        'core compiler input is outside frozen tracked source: ' + key)
                project[key] = {field: sources['files'][key][field] for field in ('bytes', 'sha256')}
                if path.is_relative_to(build):
                    # Production CMake creates SDK/include aliases. Record each
                    # compiler-consumed spelling and its exact tracked target.
                    mappings[str(path.relative_to(build))] = key
            elif resolved.is_relative_to(build):
                generated[str(resolved.relative_to(build))] = native.regular(resolved, MAX_SOURCE_FILE)
            else:
                require(any(resolved.is_relative_to(Path(base)) for base in ('/usr', '/lib', '/lib64')),
                        'core compiler consumes an undeclared external input: ' + str(resolved))
                state = resolved.stat()
                require(state.st_uid == 0 and not state.st_mode & 0o022, 'unprotected core system input')
                system[str(resolved)] = native.regular(resolved, MAX_SOURCE_FILE)
        generated[str(depfile.relative_to(build))] = reference(raw)

    for depfile in depfiles:
        try:
            record_dependencies(depfile)
        except (OSError, RuntimeError, ValueError) as error:
            # Keep the failing CMake target visible in build-result.json.
            name = depfile.relative_to(build).as_posix()
            raise RuntimeError(f'core dependency file {name!r}: {error}') from error

    return project, generated, system, mappings


def initialize_scan(checkout, build, sources, depfile_directories=None):
    # Called only in forked workers. Inherit the large, read-only source
    # inventory without serializing it again for every batch.
    global scan_inputs
    scan_inputs = checkout, build, sources, depfile_directories


def scan_batch(paths):
    checkout, build, sources, directories = scan_inputs
    return scan_dependencies(checkout, build, sources, paths, directories)


def compiled_inventory(checkout, build, sources, *, jobs=1, generator='make', local_batches=False):
    directories = ninja_dependency_directories(build) if generator == 'ninja' else None
    depfiles = sorted(build.rglob('*.d'))
    require(depfiles, 'core compiler dependency files are absent')
    workers = min(jobs, len(depfiles), 6)
    if workers == 1:
        project, generated, system, mappings = scan_dependencies(checkout, build, sources, depfiles, directories)
    else:
        project, generated, system, mappings = combined = ({}, {}, {}, {})
        # The Linux builder is single threaded here. Check every dependency
        # and retain the original depfile path in exceptions from workers.
        # Target-local partitions may reduce repeated SDK path resolution.
        # Both lanes read every depfile and merge with exact equality.
        if local_batches:
            batches = [depfiles[len(depfiles)*i//workers:len(depfiles)*(i+1)//workers]
                       for i in range(workers)]
        else:
            batches = [depfiles[i::workers] for i in range(workers)]
        with ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context('fork'),
                                 initializer=initialize_scan, initargs=(checkout, build, sources, directories)) as executor:
            for partial in executor.map(scan_batch, batches):
                for destination, entries in zip(combined, partial):
                    for key, value in entries.items():
                        require(destination.setdefault(key, value) == value,
                                'inconsistent compiler input across workers: ' + key)
    require(all(str(path.relative_to(build)) in generated for path in depfiles),
            'incomplete core dependency inventory')
    for pattern in ('CMakeCache.txt', 'compile_commands.json', '**/link.txt', '**/flags.make',
                    '**/build.make', '**/DependInfo.cmake', 'build-mig'):
        for path in sorted(build.glob(pattern)):
            generated[str(path.relative_to(build))] = native.regular(path, MAX_SOURCE_FILE)
    if generator == 'ninja':
        for name in ('build.ninja', 'CMakeFiles/rules.ninja', '.ninja_deps', '.ninja_log'):
            generated[name] = native.regular(build / name, MAX_SOURCE_FILE)
    required = ('src/startup/mldr/mldr.c', 'src/startup/mldr/initial_image.c',
                'src/startup/mldr/loader.c')
    require(all(name in project for name in required) and
            any('/dyld/' in name for name in project) and
            any('/libsystem_kernel/' in name for name in project), 'required loader/dyld/kernel compiled inputs absent')
    return {'compiled_project_inputs': project, 'generated_inputs': generated,
            'system_inputs': system, 'generated_include_mappings': mappings}


def macho_commands(raw, expected_kind):
    require(len(raw) >= 32, 'short owned Mach-O output')
    magic, cpu, subtype, kind, count, size, flags, reserved = struct.unpack_from('<8I', raw)
    require(magic == 0xfeedfacf and cpu == 0x01000007 and kind == expected_kind and count <= 4096 and
            32 + size <= len(raw), 'expected bounded thin x86_64 Mach-O of the requested type')
    cursor, commands = 32, []
    for unused in range(count):
        require(cursor + 8 <= 32 + size, 'truncated owned image load command')
        command, length = struct.unpack_from('<2I', raw, cursor)
        require(length >= 8 and length % 8 == 0 and cursor + length <= 32 + size,
                'invalid owned image load command')
        commands.append((command, cursor, length))
        cursor += length
    require(cursor == 32 + size, 'Mach-O command table size differs')
    return size, commands


def macho_sections(raw):
    size, commands = macho_commands(raw, 2)
    signature, text = None, None
    for command, cursor, length in commands:
        if command == 0x1d:
            require(length == 16 and signature is None, 'invalid owned code signature command')
            offset, length_bytes = struct.unpack_from('<2I', raw, cursor + 8)
            require(offset >= 32 + size and length_bytes > 0 and offset + length_bytes <= len(raw),
                    'invalid owned code signature range')
            signature = (offset, length_bytes)
        if command == 0x19:
            require(length >= 72, 'truncated owned segment')
            section_count = struct.unpack_from('<I', raw, cursor + 64)[0]
            require(72 + section_count * 80 <= length, 'truncated owned sections')
            for index in range(section_count):
                section = cursor + 72 + index * 80
                if raw[section:section + 16].rstrip(b'\0') == b'__text' and raw[section + 16:section + 32].rstrip(b'\0') == b'__TEXT':
                    length_bytes, offset = struct.unpack_from('<QI', raw, section + 40)
                    require(text is None and length_bytes > 0 and offset >= 32 + size and offset + length_bytes <= len(raw),
                            'invalid owned text section')
                    text = (offset, length_bytes)
    require(text is not None, 'owned probe lacks text')
    return signature, text


def check_cli_inventory(publisher, rows, bundle, owner):
    """Report only bounded relative install names on a failed staging check."""
    try:
        publisher.check_inventory(rows, bundle, owner)
    except ValueError:
        expected = set(bundle['entries']) | {''}
        actual = set(rows)
        for label, paths in (('undeclared', actual - expected), ('absent', expected - actual)):
            if paths:
                sample = [name[:240] for name in sorted(paths)[:48]]
                print(f'CLI install {label} ({len(paths)}): {json.dumps(sample)}', file=sys.stderr)
        raise


def verify_cli_install(prefix, build, evidence, manifest, *, sudo_version=False):
    """Join the inspected application to the whole installed CLI before VM loader packaging."""
    envelope = load('initial_cli_envelope', HERE.parents[1] / 'install/complete-image-envelope.py')
    publisher = envelope.contract
    parser = publisher.producer()
    owner = os.geteuid(), os.getegid()
    declarations = contract.read_regular(build / 'guest-image/declarations.json', publisher.MAX_METADATA)
    plan = envelope.authored(declarations, parser)
    require({'core', *contract.APPLICATION_LIBRARIES} <= set(plan['components']),
            'missing authored application components')
    with publisher.opened(prefix / 'share/darling/guest-metadata', publisher.DIRECTORY) as metadata:
        bundle = envelope.metadata_bundle(metadata, owner, publisher.mount_id(metadata), plan, parser)
    with publisher.opened(prefix / 'libexec/darling', publisher.DIRECTORY) as tree:
        rows = publisher.inventory(tree, owner, publisher.mount_id(tree), contents=True)
        check_cli_inventory(publisher, rows, bundle, owner)

    # Resolve aliases using the inspector's physical path. System-stage objects
    # are checked separately and must not be attributed to the installed shim.
    payloads = bundle['payloads']
    for group in ('dependencies', 'startup_dependencies'):
        for item in evidence[group].values():
            if item['source'] == 'runtime':
                path = item['path']
                require(path.startswith('/') and path[1:] in payloads and
                        item['sha256'] == payloads[path[1:]]['sha256'],
                        'inspected runtime differs from installed CLI: ' + path)
    for name, entry in manifest['entries'].items():
        if entry['kind'] != 'file':
            continue
        if name == contract.MLDR:
            installed = payloads[name]
        else:
            item = evidence['dependencies']['/' + name]
            if item['source'] == 'stage':
                require(item['sha256'] == entry['sha256'], 'staged runtime differs: ' + name)
                continue
            installed = payloads[item['path'][1:]]
        require(entry['sha256'] == installed['sha256'] and str(entry['bytes']) == installed['size'],
                'packaged runtime differs from installed CLI: ' + name)
    components = ('core', *contract.APPLICATION_LIBRARIES)
    if sudo_version:
        components += ('cli_gui_common',)
    files = bundle['metadata']
    print(f"Verified CLI installation: {len(bundle['entries'])} entries, {len(payloads)} files, "
          f"generation {plan['declarations_sha256']}, payloads {reference(files['payloads.manifest'])['sha256']}",
          flush=True)
    return {'declarations': reference(declarations), 'generation': reference(files['generation.manifest']),
            'payloads': reference(files['payloads.manifest']),
            **{name: reference(files[name + '.json']) for name in components}}


def installed_records(prefix, manifest, sample, *, parser=False, sudo_version=False, installation=None):
    """Check the installed component records and the exact inert configuration bytes."""
    application = parser or sudo_version

    def installed_entries(component):
        raw = contract.read_regular(prefix / 'share/darling/guest-metadata' / (component + '.json'))
        if application:
            require(installation and reference(raw) == installation.get(component),
                    'unverified installed CLI catalog: ' + component)
        catalog = json.loads(raw)
        require(isinstance(catalog, dict) and catalog.get('component') == component and
                catalog.get('runtime_admitted') is False and
                catalog.get('kind') == 'darling-guest-metadata-declarations' and
                isinstance(catalog.get('entries'), list) and
                all(isinstance(row, dict) and isinstance(row.get('path'), str) for row in catalog['entries']),
                'expected installed ' + component + ' declarations')
        return catalog['entries']

    core = installed_entries('core')
    paths = contract.CORE_PATHS if application else contract.SYSTEM_PATHS
    rows = [e for e in core if e['path'] in paths]
    if application:
        for component, path in contract.APPLICATION_LIBRARIES.items():
            rows.extend(e for e in installed_entries(component) if e['path'] == path)
    rows.sort(key=lambda e: e['path'])
    contract.installed_images(rows, manifest, prefix / 'libexec/darling', application=application)
    parents = sorted((e for e in core if e['path'] in contract.CONFIG_PARENTS),
                     key=lambda e: e['path'])
    contract.installed_config(parents, sample)
    result = {'installed_library': rows, 'config_parents': parents, 'config_example': reference(sample)}
    if sudo_version:
        result['pam_rows'] = sorted((row for row in installed_entries('cli_gui_common')
                                     if row['path'] in contract.PAM_PATHS), key=lambda row: row['path'])
    if application:
        expected = contract.SUDO_DIRECTORY if sudo_version else contract.PARSER_DIRECTORY
        directories = [e for e in core if e['path'] == expected['path']]
        require(encoded(directories) == encoded([expected]), 'installed program parent differs')
        result['sudo_directory' if sudo_version else 'parser_directory'] = directories[0]
    return result


def stage_program(checkout, source, stage, build, work, output, commands, commit, jobs, *, sudo_version, shared_program=None):
    """Take only the selected signed program, its runtime and the verified public defaults from one fresh stage."""
    recipe = checkout / 'tools/upstream-sudo'
    prefix, resources, upstream = stage / 'usr', work / 'system-stage', work / 'system-build'
    bundle = work / 'system-runtime'
    profile = 'sudo' if sudo_version else 'parser'
    commands.run(profile + '-inputs', [sys.executable, '-I', '-B', recipe / 'manifest.py', 'create',
        '--darling-source', checkout, '--sudo-source', source, '--prefix', prefix,
        '--darling-commit', commit, '--sudo-commit', contract.SUDO_COMMIT], timeout=300)
    env = dict(ENVIRONMENT, DARLING_SRC=str(checkout), DARLING_PREFIX=str(prefix), SUDO_SRC=str(source),
        SUDO_LAYOUT='system', INPUT_MANIFEST=str(work / (profile + '-inputs.log')), STAGE_DIR=str(resources),
        BUILD_DIR=str(upstream), SIGNER=str(build / 'src/buildtools/adhoc-sign'), JOBS=str(jobs))
    if shared_program is None:
        commands.run(profile + '-build', [recipe / 'build-and-stage.sh'], environment=env, timeout=900)
    else:
        require(not sudo_version, 'the version profile must create the fresh upstream stage')
        prior_work = shared_program['work']
        resources, upstream = prior_work / 'system-stage', prior_work / 'system-build'
        delivery = shared_program['delivery']
        actual_inputs = native.regular(upstream / 'input-manifest.json')
        require(actual_inputs == delivery['inputs'] == native.regular(work / 'parser-inputs.log') and
                native.regular(upstream / 'signing-manifest.json') == delivery['signatures'],
                'shared upstream inputs or signatures changed')
        row = shared_program['build_command']
        log = prior_work / 'sudo-build.log'
        require(row['stage'] == 'sudo-build' and row['status'] == 'completed' and
                row['returncode'] == 0 and row['log'] == native.regular(log, MAX_SOURCE_FILE),
                'shared upstream build command or log changed')
        shutil.copyfile(log, work / log.name)
        commands.rows.append(dict(row))
        commands.run('parser-verify-shared-build', [sys.executable, '-I', '-B', recipe / 'manifest.py', 'verify',
            '--darling-source', checkout, '--sudo-source', source, '--prefix', prefix,
            '--manifest', upstream / 'input-manifest.json'], timeout=300)
    commands.run(profile + '-delivery', [sys.executable, '-I', '-B', recipe / 'delivery.py', 'inspect',
        '--stage', resources, '--build', upstream, '--runtime-root', prefix / 'libexec/darling',
        '--package-runtime', bundle, *(['--include-policy-plugin'] if sudo_version else [])], timeout=300)
    receipt = contract.read_regular(work / (profile + '-delivery.log'), contract.MAX_INVENTORY)
    evidence = json.loads(receipt)
    cohort = evidence['source_cohort']
    # Copy only the signed bytes. A stage mode is never an execution grant.
    name = 'usr/bin/sudo' if sudo_version else 'usr/sbin/visudo'
    program = contract.read_regular(resources / name)
    record = {'program': reference(program), 'inspection': reference(receipt),
              'inputs': native.regular(upstream / 'input-manifest.json'),
              'signatures': native.regular(upstream / 'signing-manifest.json')}
    require(evidence['blockers'] == [] and evidence['replacement_qualified'] is False and
            cohort['darling']['commit'] == commit and cohort['sudo']['commit'] == contract.SUDO_COMMIT and
            evidence['files'][name] == {'kind': 'file', 'mode': 0o4755 if sudo_version else 0o755,
                                        'sha256': record['program']['sha256']} and
            evidence['build_configuration']['inputs_sha256'] == record['inputs']['sha256'] and
            evidence['build_configuration']['signing_sha256'] == record['signatures']['sha256'] and
            macho_sections(program)[0] is not None, 'expected signed upstream program from this CLI build')
    policy = contract.read_regular(resources / 'etc' / contract.POLICY_COPY, 8192)
    contract.installed_policy(policy)
    require(evidence['build_configuration']['sudoers'] ==
            {'path': '/etc/sudoers', 'mode': 0o440, 'sha256': reference(policy)['sha256']},
            'distribution copy differs from the inspected policy')
    record['policy'] = write_raw(output / contract.POLICY_COPY, policy, 8192)
    (output / contract.POLICY_COPY).chmod(0o444)
    tree = bundle / 'runtime'
    manifest = contract.tree_manifest(tree)
    require(manifest == json.loads(contract.read_regular(bundle / 'runtime-manifest.json')) and
            contract.read_regular(bundle / contract.CONFIG_EXAMPLE, 8192) ==
            contract.read_regular(HERE / contract.CONFIG_EXAMPLE, 8192), 'inspected runtime or example changed')
    record['installation'] = verify_cli_install(prefix, build, evidence, manifest, sudo_version=sudo_version)
    if sudo_version:
        service = contract.read_regular(resources / 'etc/pam.d/sudo', 8192)
        require(reference(service) == contract.PAM_SERVICE_REFERENCE and
                evidence['pam_services']['/etc/pam.d/sudo'] == {
                    'source': 'stage', 'path': '/etc/pam.d/sudo', 'sha256': reference(service)['sha256']},
                'staged PAM service differs from inspected service')
        # Reuse the inspected stage before discarding the hosted build. The
        # rehearsal operates only on temporary copies, never the VM runtime.
        commands.run('sudo-rehearsal', [sys.executable, '-I', '-B', recipe / 'delivery.py',
            'rehearse-files', '--stage', resources], timeout=120)
        rehearsal = contract.read_regular(work / 'sudo-rehearsal.log', 4096)
        print('Host file rehearsal: ' + json.dumps(json.loads(rehearsal), sort_keys=True), flush=True)
    write_raw(output / 'images' / contract.REPLACEMENT_IMAGE, program, contract.MAX_FILE)
    tree.rename(output / 'runtime')
    (output / 'runtime' / contract.MLDR).chmod(0o755)
    return program, record


def check_returning_libraries(runtime, manifest, caller, replacement, *, select_slice=None):
    """Check the dynamic linker and all required absolute imports in the runtime manifest."""
    entries = contract.validate_manifest(manifest)['entries']
    pending, seen = [], set()
    loader = 'usr/lib/dyld'
    linker_name = ('/' + loader).encode('ascii') + b'\0'

    def packaged(name):
        raw = contract.read_regular(runtime / name)
        require(reference(raw)['sha256'] == entries[name]['sha256'], 'packaged library changed: ' + name)
        return raw

    def collect(consumer, raw, kind):
        # Delivery may carry universal binaries. Check the full manifest bytes
        # before selecting the target slice. Core fixtures remain thin-only.
        if select_slice is not None:
            raw = select_slice(raw, consumer)
        _, commands = macho_commands(raw, kind)
        # Both executables must request the packaged dyld. Only dyld
        # identifies itself, and libraries carry neither linker command.
        expected = {2: 0xe, 7: 0xf}.get(kind)  # LC_LOAD_DYLINKER, LC_ID_DYLINKER
        for command, cursor, length in commands:
            if command in (0xe, 0xf):
                require(command == expected and length >= 12, consumer + ': unexpected dynamic linker command')
                offset = struct.unpack_from('<I', raw, cursor + 8)[0]
                require(12 <= offset < length and raw.startswith(linker_name, cursor + offset, cursor + length),
                        consumer + ': invalid dynamic linker name')
                expected = None
                continue
            # LC_LOAD_DYLIB, LC_REEXPORT_DYLIB and LC_LOAD_UPWARD_DYLIB.
            # Weak imports may legitimately be absent.
            if command not in (0xc, 0x8000001f, 0x80000023):
                continue
            require(length >= 24, 'short dylib command in ' + consumer)
            offset = struct.unpack_from('<I', raw, cursor + 8)[0]
            require(24 <= offset < length, 'invalid dylib name offset in ' + consumer)
            end = raw.find(b'\0', cursor + offset, cursor + length)
            require(end > cursor + offset, 'invalid dylib name in ' + consumer)
            path = raw[cursor + offset:end].decode('utf-8')
            if not path.startswith('/'):
                continue  # Contextual install names require the dynamic loader.
            # Resolve only through the already validated, bounded manifest.
            name = path[1:]
            while entries.get(name, {}).get('kind') == 'symlink':
                name = contract.link_target(name, entries[name]['target'])
            require(entries.get(name, {}).get('kind') == 'file',
                    f'{consumer} requires missing packaged library {path}')
            if name not in seen:
                seen.add(name)
                pending.append(name)
        require(expected is None, consumer + ': missing dynamic linker command')

    collect('returning caller', caller, 2)
    collect('replacement', replacement, 2)
    collect(loader, packaged(loader), 7)
    while pending:
        name = pending.pop()
        collect(name, packaged(name), 6)


def package_loader(build, stage, runtime_path, output, patchelf, commands):
    """Inspect the native build and patch only its runtime copy."""
    built_mldr = build / 'src/startup/mldr/mldr'
    installed_mldr = stage / 'usr/libexec/darling' / contract.MLDR
    packaged_mldr = runtime_path / contract.MLDR
    runtime = native.runtime_inventory({'mldr': built_mldr})
    needed = native.run([patchelf, '--print-needed', built_mldr]).decode('ascii').splitlines()
    require(needed and len(needed) <= 32 and all(re.fullmatch('[A-Za-z0-9_.+-]+', name) for name in needed),
            'unexpected native loader dependency names')
    # The guest needs both the interpreter and every direct dependency under
    # their load names. The native inventory can also include transitive inputs.
    for name in (Path(INTERPRETER).name, *needed):
        require(name in runtime['libraries'], 'native loader runtime missing: ' + name)

    packaging_command = [patchelf, '--set-interpreter', INTERPRETER,
                         '--force-rpath', '--set-rpath', LIBRARY_PATH, str(packaged_mldr)]
    commands.run('package-mldr', packaging_command, timeout=60)
    require(native.run([patchelf, '--print-interpreter', packaged_mldr]).decode('ascii').strip() == INTERPRETER and
            native.run([patchelf, '--print-rpath', packaged_mldr]).decode('ascii').strip() == LIBRARY_PATH and
            native.run([patchelf, '--print-needed', packaged_mldr]).decode('ascii').splitlines() == needed,
            'packaged native loader interpreter, RPATH or dependencies differ')
    mldr_stages = {'built': native.regular(built_mldr), 'installed': native.regular(installed_mldr),
                   'packaged': native.regular(packaged_mldr)}
    shutil.copyfile(built_mldr, output / 'mldr-native-build')
    (output / 'mldr-native-build').chmod(0o555)
    require(native.regular(output / 'mldr-native-build') == mldr_stages['built'], 'host runtime-inspection ELF differs')
    require(mldr_stages['built'] == mldr_stages['installed'] and mldr_stages['packaged'] != mldr_stages['built'],
            'native loader packaging stage is not explicit')
    packaging = {'arguments': packaging_command, 'interpreter': INTERPRETER, 'rpath': LIBRARY_PATH,
                 'needed': needed, 'runtime_inspection_stage': 'built'}
    return runtime, mldr_stages, packaging


def package_disk_runtime(stage, output, build, signed):
    # The actual selected caller has a full CLI dependency closure, not the
    # unrestricted CLI tree or a second host filesystem lookup path.
    helpers = load('selected_disk_runtime_helpers', HERE.parent.parent / 'disk-image-consolidation/prepare-selected-runtime.py')
    inspector = helpers.inspector
    root = stage / 'usr/libexec/darling'
    guest = inspector.inspect_guest(root, signed)
    runtime = output / 'runtime'
    inspector.stage_guest(root, signed, guest, runtime)
    # The caller is admitted through images/signed, not the runtime inventory.
    parser_copy = runtime / inspector.PARSER[1:]
    require(inspector.record(parser_copy) == inspector.record(signed), 'runtime caller differs')
    parser_copy.unlink()
    parser_copy.parent.rmdir()
    parser_copy.parent.parent.rmdir()
    runtime.chmod(0o755)
    loader = root / contract.MLDR
    inspector.checked_copy(loader, runtime / contract.MLDR, inspector.record(loader), 0o755)
    built_bridge = build / 'src/disk-image-probe/libdarling-dmg-probe.so'
    host = inspector.inspect_host(root, built_bridge, native)
    bridge = output / contract.DISK_BRIDGE
    inspector.checked_copy(built_bridge, bridge, host['bridge'], 0o555)
    return runtime, host, helpers


def package_runtime(stage, output):
    installed = stage / 'usr/libexec/darling'
    runtime = output / 'runtime'
    runtime.mkdir(mode=0o755)
    # This is an explicit bootstrap profile, not a whole guest installation.
    # It contains the built library tree and mldr, and cannot carry the normal
    # /Volumes/SystemRoot aliases, mutable temp directories or an SDK/toolchain.
    for name in RUNTIME_COMPONENTS:
        source, destination = installed / name, runtime / name
        require(source.exists() and not source.is_symlink(), 'required installed runtime component absent: ' + name)
        destination.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, destination, symlinks=True)
        else:
            shutil.copyfile(source, destination)
            destination.chmod(0o755)
    # Archives and libtool descriptions are link-time inputs, not loader inputs.
    # The exact omission profile is part of the build receipt and manifest.
    omitted = []
    for path in sorted((runtime / 'usr/lib').rglob('*')):
        if path.suffix in ('.a', '.la') and (path.is_file() or path.is_symlink()):
            omitted.append(str(path.relative_to(runtime))); path.unlink()
    return runtime, omitted


def write_raw(path, raw, maximum=contract.MAX_INVENTORY):
    require(len(raw) <= maximum,
            f'initial build receipt exceeds bound: {path.name}: {len(raw)} > {maximum}')
    with path.open('xb') as stream:
        stream.write(raw)
    return reference(raw)


def write(path, value, maximum=contract.MAX_INVENTORY):
    return write_raw(path, encoded(value), maximum)


def profile_options(log):
    launcher = f'/bin/bash;{HERE / "time-compile.sh"};{log};$<TARGET_PROPERTY:NAME>'
    return tuple(f'-DCMAKE_{lang}_COMPILER_LAUNCHER={launcher}' for lang in ('C', 'CXX', 'OBJC', 'OBJCXX'))


def report_compile_times(log):
    totals = {}
    # Diagnostics are optional. Only compiler exits determine build success.
    try:
        records = contract.read_regular(log, 8 * 1024**2).decode('ascii', errors='replace').splitlines()
    except (OSError, ValueError) as error:
        print(f'Warning: compiler timing log unavailable ({type(error).__name__})', flush=True)
        return
    skipped = 0
    for line in records:
        line = line.strip()
        if not re.fullmatch(r'[a-zA-Z0-9_.+-]{1,240}(?:[ \t]+[0-9]{1,8}(?:\.[0-9]{1,9})?){3}', line):
            skipped += 1
            continue
        target, wall, user, system = line.split()
        row = totals.setdefault(target, [0, 0.0, 0.0])
        row[0] += 1
        row[1] += float(user) + float(system)
        row[2] += float(wall)
    if skipped or not totals:
        print(f'Warning: incomplete compiler profile, {skipped} ignored lines out of {len(records)}', flush=True)
    print(f'Compiler profile: {sum(row[0] for row in totals.values())} invocations across {len(totals)} targets')
    for target, (count, cpu, wall) in sorted(totals.items(), key=lambda item: -item[1][1])[:15]:
        print(f'Compile target {target}: {count} calls, {cpu:.2f} CPU s, {wall:.2f} summed elapsed s', flush=True)


def related_profiles(args):
    """Exact caller variants that use an identical core CMake configuration."""
    require(not args.profile_compiles and args.sudo_version_source is None and args.visudo_source is None
            and args.paired_parser_root is None and not args.share_upstream_program,
            'related profiles require an ordinary or selected core without upstream staging')
    if args.ordinary_context_lifecycle:
        return [('inverse', {'ordinary_replacement_closed_stderr': False, 'ordinary_context_lifecycle': False,
                             'ordinary_inverse_lifetime': True}),
                ('refusal', {'ordinary_replacement_closed_stderr': False, 'ordinary_context_lifecycle': False,
                             'ordinary_replacement_refusal': True})]
    if args.ordinary_returning_exec:
        return [('user', {'ordinary_returning_exec': False, 'ordinary_user_exec': True})]
    if args.selected_fork and not args.selected_child_exec:
        return [('childexec', {'selected_child_exec': True})]
    raise ValueError('unsupported primary for related profiles')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkout', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--jobs', type=int, default=4)
    parser.add_argument('--generator', choices=('make', 'ninja'), default='make')
    parser.add_argument('--link-jobs', type=int, choices=(0, 1, 2), default=0,
                        help='experimental bounded Ninja link pool')
    parser.add_argument('--local-dependency-batches', action='store_true',
                        help='experimental target-local dependency inventory partitions')
    parser.add_argument('--wide-source-batches', action='store_true', help='experiment with interleaved sibling source hashing')
    parser.add_argument('--ci-core-optimization', choices=('icu-pipe', 'cmake-cache', 'server-cache', 'icu-pch', 'libcxx-cache', 'server-objects', 'expanded-native-cache', 'server-all-cache'))
    parser.add_argument('--inventory-workers', type=int, choices=(6,))
    parser.add_argument('--ci-core-cache', type=Path)
    parser.add_argument('--profile-compiles', action='store_true', help='report aggregate compiler CPU by target')
    parser.add_argument('--startup-pipe-streams', action='store_true',
                        help='build the separately bound initial owned-pipe guest profile')
    parser.add_argument('--regular-file-read', action='store_true',
                        help='compose initial selected regular-file reads with the owned-pipe profile')
    parser.add_argument('--directory-descriptions', action='store_true',
                        help='compose retained directory operations with the regular-file profile')
    parser.add_argument('--directory-enumeration', action='store_true',
                        help='compose libc enumeration and volume metadata with the directory profile')
    parser.add_argument('--pam-stat-fixture', action='store_true',
                        help='check the inert PAM metadata inventory in the selected directory profile')
    parser.add_argument('--path-queries', action='store_true',
                        help='compose literal-link and access queries with the enumeration profile')
    parser.add_argument('--disk-image-generation', choices=('a', 'b'),
                        help='qualify the selected read-only disk parser against this authored generation')
    parser.add_argument('--ordinary-replacement', action='store_true',
                        help='add one source-bound ordinary replacement case to the composed path-query profile')
    parser.add_argument('--ordinary-replacement-closed-stderr', action='store_true',
                        help='also preserve an explicitly closed stderr in a fifth ordinary replacement case')
    parser.add_argument('--ordinary-context-lifecycle', action='store_true',
                        help='observe retained reference release and exact predecessor Task/Thread destruction')
    parser.add_argument('--ordinary-inverse-lifetime', action='store_true',
                        help='select the separate four-case current-first, predecessor-last native lifetime profile')
    parser.add_argument('--ordinary-replacement-refusal', action='store_true',
                        help='select a matched normal replacement and a terminal capture-submission refusal')
    parser.add_argument('--ordinary-returning-exec', action='store_true',
                        help='select a matched normal replacement and a returning native-exec cancellation/retry')
    parser.add_argument('--selected-fork', action='store_true',
                        help='select the isolated managed selected child resource case')
    parser.add_argument('--selected-child-exec', action='store_true',
                        help='extend selected fork with a separately bound child replacement image')
    parser.add_argument('--ordinary-user-exec', action='store_true',
                        help='check a separate ordinary replacement after a guest identity drop')
    programs = parser.add_mutually_exclusive_group()
    programs.add_argument('--sudo-version-source', type=Path,
                          help='unchanged upstream source for the ordinary sudo -V refusal check')
    programs.add_argument('--visudo-source', type=Path,
                        help='checked-out upstream source for the separate ordinary stdin parser profile')
    parser.add_argument('--share-upstream-program', action='store_true',
                        help='reuse only the fresh signed upstream stage within the paired invocation')
    parser.add_argument('--paired-parser-root', type=Path,
                        help='package a separate parser profile from this fresh version build')
    parser.add_argument('--related-profiles-root', type=Path,
                        help='package compatible independent callers from this fresh core build')
    args = parser.parse_args()
    related = args.related_profiles_root
    variants = related_profiles(args) if related is not None else []
    if related is not None:
        related = related.resolve()
        require(not related.exists() and all(not related.is_relative_to(path.resolve()) and
                not path.resolve().is_relative_to(related) for path in (args.checkout, args.work, args.output)),
                'related profiles require a fresh separate root')
    pair = args.paired_parser_root
    require(not args.share_upstream_program or pair is not None, 'shared upstream build requires paired parser')
    if pair is not None:
        require(args.sudo_version_source is not None and not args.profile_compiles,
                'paired parser requires the version profile without compiler profiling')
        pair = pair.resolve()
        checkout, work, output = (path.resolve() for path in (args.checkout, args.work, args.output))
        require(not pair.exists() and all(not pair.is_relative_to(path) and
                not path.is_relative_to(pair) for path in (checkout, work, output)),
                'paired parser requires a fresh separate root')
    shared = build(args)
    if pair is not None:
        parser_args = argparse.Namespace(**vars(args))
        parser_args.visudo_source, parser_args.sudo_version_source = args.sudo_version_source, None
        parser_args.work = pair / 'initial-macho-core-build'
        parser_args.output = pair / 'initial-macho-core'
        build(parser_args, shared=shared)
    for profile, overrides in variants:
        variant = argparse.Namespace(**{**vars(args), **overrides})
        variant.work = related / profile / 'initial-macho-core-build'
        variant.output = related / profile / 'initial-macho-core'
        build(variant, shared=shared)


def build(args, *, shared=None):
    source = args.visudo_source or args.sudo_version_source
    version = args.sudo_version_source is not None
    pam_stat_fixture = getattr(args, 'pam_stat_fixture', False)
    configuration, caller_mode, caller_defines = build_profile(args.startup_pipe_streams,
        regular_file_read=args.regular_file_read, directory_descriptions=args.directory_descriptions,
        directory_enumeration=args.directory_enumeration, path_queries=args.path_queries,
        ordinary_replacement=args.ordinary_replacement,
        ordinary_replacement_closed_stderr=args.ordinary_replacement_closed_stderr,
        ordinary_context_lifecycle=args.ordinary_context_lifecycle,
        ordinary_inverse_lifetime=args.ordinary_inverse_lifetime,
        ordinary_replacement_refusal=args.ordinary_replacement_refusal,
        ordinary_returning_exec=args.ordinary_returning_exec, ordinary_user_exec=args.ordinary_user_exec,
        visudo_parser=args.visudo_source is not None, sudo_version=version,
        selected_fork=args.selected_fork, selected_child_exec=args.selected_child_exec,
        disk_image_generation=getattr(args, 'disk_image_generation', None), pam_stat_fixture=pam_stat_fixture)
    disk_generation = getattr(args, 'disk_image_generation', None)
    if args.generator == 'ninja':
        configuration = tuple('Ninja' if value == 'Unix Makefiles' else value for value in configuration)
    link_jobs = getattr(args, 'link_jobs', 0)
    require(link_jobs in (0, 1, 2) and (link_jobs == 0 or args.generator == 'ninja'),
            'bounded link pool requires Ninja')
    if link_jobs:
        configuration += ('-DCMAKE_PROJECT_TOP_LEVEL_INCLUDES=' + str(HERE.parent / 'ci-link-pool.cmake'),
                          '-DBURDETTIE_CI_LINK_JOBS=' + str(link_jobs), '-DCMAKE_JOB_POOL_LINK=ci_link')
    checkout, work, output = (value.resolve() for value in (args.checkout, args.work, args.output))
    require(os.geteuid() != 0 and 1 <= args.jobs <= 8 and not work.exists() and not output.exists() and
            not work.is_relative_to(checkout) and not output.is_relative_to(checkout) and work != output and
            not work.is_relative_to(output) and not output.is_relative_to(work), 'fresh ordinary out-of-source core build required')
    optimization = getattr(args, 'ci_core_optimization', None)
    cache = getattr(args, 'ci_core_cache', None)
    require(bool(cache) == (optimization in ('cmake-cache', 'server-cache', 'icu-pch', 'libcxx-cache', 'server-objects', 'expanded-native-cache', 'server-all-cache')), 'invalid experimental cache selection')
    if optimization:
        require(os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted' and args.selected_fork,
                'experimental optimization requires selected hosted qualification')
        configuration += ('-DBURDETTIE_CI_CORE_OPT=' + optimization,)
        if cache:
            require(cache == Path(os.environ['RUNNER_TEMP']) / 'ci-core-cache/ccache.conf' and
                    cache.resolve(strict=True) == cache and cache.is_file() and cache.stat().st_uid == os.getuid() and
                    not cache.stat().st_mode & 0o077, 'private fresh compiler cache required')
            configuration += ('-DBURDETTIE_CI_CORE_CACHE=' + str(cache),)
    inventory_workers = getattr(args, 'inventory_workers', None)
    require(inventory_workers is None or (inventory_workers == 6 and args.selected_fork and
            os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted'), 'inventory experiment requires selected hosted qualification')
    inventory_jobs = inventory_workers or min(args.jobs, 4)
    print(f'Inventory workers: {inventory_jobs}', flush=True)
    work.mkdir(parents=True, mode=0o755); output.mkdir(parents=True, mode=0o755)
    commands = Commands(work)
    report = {'format': 1, 'kind': 'darling-initial-macho-core-build', 'status': 'failed',
              'stubs': False, 'macho_guest_executed': False}
    if args.startup_pipe_streams:
        report['startup_pipe_streams'] = True
    if args.regular_file_read:
        report['regular_file_read'] = True
    if args.directory_descriptions:
        report['directory_descriptions'] = True
    if args.directory_enumeration:
        report['directory_enumeration'] = True
    if pam_stat_fixture:
        report['pam_stat_fixture'] = True
    if args.path_queries:
        report['path_queries'] = True
    if disk_generation is not None:
        report['disk_image_generation'] = disk_generation
    if args.ordinary_replacement:
        report['ordinary_replacement'] = True
    if args.ordinary_replacement_closed_stderr:
        report['ordinary_replacement_closed_stderr'] = True
    if args.ordinary_context_lifecycle:
        report['ordinary_context_lifecycle'] = True
        report['predecessor_native_destruction'] = True
    if args.ordinary_inverse_lifetime:
        report['ordinary_inverse_lifetime'] = True
    if args.ordinary_user_exec:
        report['ordinary_user_exec'] = True
    if args.ordinary_replacement_refusal:
        report['ordinary_replacement_refusal'] = True
    if args.ordinary_returning_exec:
        report['ordinary_returning_exec'] = True
    if args.selected_fork:
        report['selected_fork'] = True
    if args.selected_child_exec:
        report['selected_child_exec'] = True
    started = time.monotonic()
    try:
        sources = source_inventory(checkout, jobs=inventory_jobs, wide=getattr(args, 'wide_source_batches', False))
        print(f'Core initial source inventory took {time.monotonic() - started:.2f}s', flush=True)
        repositories = sources['repositories']
        report.update(root_commit=repositories['.']['commit'],
            server_commit=repositories['src/external/darlingserver']['commit'],
            xnu_commit=repositories['src/external/xnu']['commit'],
            source_files=len(sources['files']), source_repositories=len(repositories), source_bytes=sources['bytes'])
        tools = tool_inventory(args.generator)
        require(tools['clang']['path'] == '/usr/bin/clang' and tools['clang++']['path'] == '/usr/bin/clang++',
                'core build requires the explicit system Clang toolchain')
        build, stage = work / 'build', work / 'stage'
        if shared is not None:
            related = getattr(args, 'related_profiles_root', None) is not None and source is None
            require((args.visudo_source is not None or related) and not args.profile_compiles and
                    shared['configuration'] == configuration and shared['sources'] == sources and
                    shared['tools'] == tools and shared['checkout'] == checkout,
                    'shared caller requires identical fresh core inputs')
            build, stage = shared['build'], shared['stage']
            # The shared objects exist only inside this invocation. Copy the
            # actual common command logs, never a previous run's receipt.
            require([row['stage'] for row in shared['commands']] == ['configure', 'build', 'install'] and
                    all(row['status'] == 'completed' and row['returncode'] == 0 for row in shared['commands']),
                    'shared core commands did not complete')
            print('Reusing this invocation\'s freshly built CLI for separate caller packaging', flush=True)
            for row in shared['commands']:
                label = row['stage']
                log = shared['work'] / (label + '.log')
                require(reference(contract.read_regular(log, MAX_SOURCE_FILE)) == row['log'],
                        'shared core command log changed: ' + label)
                shutil.copyfile(log, work / log.name)
                commands.rows.append(dict(row))
            (work / 'commands.json').write_bytes(encoded(commands.rows))
        if args.profile_compiles:
            compile_log = work / 'compile-times.log'
            configuration += profile_options(compile_log)
        if shared is None:
            commands.run('configure', ['cmake', '-S', checkout, '-B', build, *configuration], timeout=900)
        if source is not None:
            cache = (build / 'CMakeCache.txt').read_text().splitlines()
            require('DARLING_SUDO_PROVIDER:STRING=shim' in cache and
                    'DSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION:BOOL=OFF' in cache,
                    'upstream program requires the unmodified CLI provider and disabled activation')
        if args.profile_compiles:
            compile_log.write_bytes(b'')  # Exclude configuration probes.
        # Retain Ninja's actual compiler depfiles for the source-bound scan.
        build_options = ['--', '-d', 'keepdepfile'] if args.generator == 'ninja' else []
        if shared is None:
            commands.run('build', ['cmake', '--build', build, '--parallel', args.jobs, *build_options], timeout=7200)
            if args.profile_compiles:
                report_compile_times(compile_log)
            install_environment = {**ENVIRONMENT, 'DESTDIR': str(stage)}
            commands.run('install', ['cmake', '--install', build], environment=install_environment, timeout=900)
        common_commands = [dict(row) for row in commands.rows]
        # Prove staging retained the exact built loader/kernel/dyld, instead of
        # accidentally collecting a pre-existing host installation.
        for built, installed in (
            ('src/startup/mldr/mldr', contract.MLDR),
            ('src/external/dyld/dyld', contract.DYLD),
            ('src/external/xnu/darling/src/libsystem_kernel/libsystem_kernel.dylib', contract.KERNEL_LIBRARY)):
            require(native.regular(build / built) == native.regular(stage / 'usr/libexec/darling' / installed),
                    'installed runtime does not equal source-built image: ' + installed)
        probe = work / 'probe'; (probe / 'toolchain').mkdir(parents=True)
        linker = stage / 'usr/libexec/darling/Library/Developer/DarlingCLT/usr/bin/ld'
        require(linker.exists(), 'production staged Mach-O linker is absent')
        (probe / 'toolchain/ld').symlink_to(linker)
        (output / 'images').mkdir(mode=0o755)
        probe_environment = {**ENVIRONMENT, 'DARLING_SRC': str(checkout), 'DARLING_PREFIX': str(stage / 'usr'),
                             'BUILD_DIR': str(probe), 'HOST_CLANG': '/usr/bin/clang'}
        unsigned = output / 'images/unsigned'
        caller_includes = []
        if pam_stat_fixture:
            generated = probe / 'pam-stat-include'
            generated.mkdir(mode=0o700)
            header = generated / 'pam-stat-inventory.inc'
            pam_metadata = load('initial_macho_pam_metadata', checkout / contract.PAM_STAT_SOURCE)
            pam_metadata.write_stat_probe_header(header)
            raw_header = contract.read_regular(header, contract.MAX_PAM_STAT_HEADER)
            require(raw_header, 'empty generated PAM stat inventory')
            report['pam_stat_header'] = reference(raw_header)
            caller_includes = ['-I', generated]
        if disk_generation is not None:
            commands.run('policy-caller', ['cmake', '--build', build, '--target', 'guest-dmg-selected-caller',
                         '--parallel', args.jobs, *build_options], timeout=900)
            shutil.copyfile(build / 'src/guest-dmg-selected-caller', unsigned)
        else:
            commands.run('policy-caller', [checkout / 'tools/upstream-sudo/darling-clang', '-Wall', '-Wextra', '-Werror',
                *caller_defines, *caller_includes,
                checkout / 'tools/upstream-sudo/policy/command.c', '-Wl,-syslibroot,' + str(stage / 'usr/libexec/darling'),
                *([checkout / 'tools/upstream-sudo/policy/legacy-stat.c'] if version or pam_stat_fixture else []),
                *(['-lpam'] if version else []), '-o', unsigned], environment=probe_environment, timeout=120)
        if pam_stat_fixture:
            require(reference(contract.read_regular(header, contract.MAX_PAM_STAT_HEADER)) == report['pam_stat_header'],
                    'generated PAM stat inventory changed during caller compilation')
        raw = contract.read_regular(unsigned)
        require(macho_sections(raw)[0] is None, 'unsigned control unexpectedly carries a code signature')
        signed = output / 'images/signed'; shutil.copyfile(unsigned, signed)
        commands.run('sign-policy-caller', [build / 'src/buildtools/adhoc-sign', signed], timeout=120)
        signed_raw = contract.read_regular(signed)
        signature, text = macho_sections(signed_raw)
        require(signature is not None, 'source-built signing did not add a code signature')
        tampered = bytearray(signed_raw); tampered[text[0]] ^= 1
        (output / 'images/tampered').write_bytes(tampered)
        require(macho_sections(tampered)[0] == signature, 'tampered control changed signature structure')
        if source is not None:
            report['sudo_version' if version else 'visudo_parser'] = True
            target_profile = contract.SUDO_TARGET if version else contract.PARSER_TARGET
            target_raw, delivery = stage_program(checkout, source.resolve(strict=True), stage, build,
                work, output, commands, report['root_commit'], args.jobs, sudo_version=version,
                shared_program=shared['program'] if shared is not None and args.share_upstream_program else None)
            runtime_path, omitted = output / 'runtime', []
        elif args.ordinary_replacement or args.selected_child_exec:
            target = output / 'images' / contract.REPLACEMENT_IMAGE
            target_profile = contract.replacement_target_profile(closed_stderr=args.ordinary_replacement_closed_stderr,
                                                                 user_exec=args.ordinary_user_exec,
                                                                 selected_child_exec=args.selected_child_exec)
            commands.run('replacement-target', [checkout / 'tools/upstream-sudo/darling-clang',
                '-Wall', '-Wextra', '-Werror', *target_profile['defines'],
                checkout / target_profile['source'], '-Wl,-syslibroot,' + str(stage / 'usr/libexec/darling'),
                '-o', target], environment=probe_environment, timeout=120)
            require(macho_sections(contract.read_regular(target))[0] is None,
                    'ordinary replacement target unexpectedly carries a signature before signing')
            commands.run('sign-replacement-target', [build / 'src/buildtools/adhoc-sign', target], timeout=120)
            target_raw = contract.read_regular(target)
            require(macho_sections(target_raw)[0] is not None and reference(target_raw) != reference(signed_raw),
                    'ordinary replacement target is unsigned or duplicates the initial caller')
        for name in contract.image_names(report):
            (output / 'images' / name).chmod(0o444)
        if disk_generation is not None:
            runtime_path, disk_host, disk_helpers = package_disk_runtime(stage, output, build, signed)
            omitted = []
        elif source is None:
            runtime_path, omitted = package_runtime(stage, output)
        runtime, mldr_stages, packaging = package_loader(
            build, stage, runtime_path, output, tools['patchelf']['path'], commands)
        if disk_generation is not None:
            bridge = output / contract.DISK_BRIDGE
            report['disk_bridge'] = disk_host['bridge']
            runtime = disk_helpers.join_native_closures(runtime, disk_host['closure'], report['disk_bridge']['bytes'])
            runtime['libraries'][contract.DISK_BRIDGE] = {'source_path': str(bridge), **report['disk_bridge']}
        runtime_manifest = contract.tree_manifest(runtime_path)
        if args.ordinary_returning_exec or source is not None:
            check_returning_libraries(runtime_path, runtime_manifest, signed_raw, target_raw)
            sample = contract.read_regular(HERE / contract.CONFIG_EXAMPLE, 8192)
            report.update(installed_records(stage / 'usr', runtime_manifest, sample,
                                            parser=args.visudo_source is not None, sudo_version=version,
                                            installation=delivery['installation'] if source is not None else None))
        if version:
            report['pam_service'] = contract.read_regular(work / 'system-stage/etc/pam.d/sudo', 8192).decode()
            contract.pam_inputs(report['pam_rows'], report['pam_service'], runtime_manifest, runtime_path)
        recheck_start = time.monotonic()
        require(sources == source_inventory(checkout, jobs=inventory_jobs, wide=getattr(args, 'wide_source_batches', False)), 'core source changed during compilation or signing')
        print(f'Core source recheck took {time.monotonic() - recheck_start:.2f}s', flush=True)
        scan_start = time.monotonic()
        compiled = compiled_inventory(checkout, build, sources, jobs=inventory_jobs, generator=args.generator,
                                      local_batches=getattr(args, 'local_dependency_batches', False))
        print(f'Core dependency inventory took {time.monotonic() - scan_start:.2f}s', flush=True)
        require(tools == tool_inventory(args.generator), 'native build tools changed during core build')
        if shared is not None:
            require(compiled == shared['compiled'], 'shared core compiled inputs changed between profiles')
        inventory = {'format': 1, 'kind': 'darling-initial-macho-core-inputs', 'sources': sources,
            'tools': tools, 'configuration': list(configuration), 'commands': commands.rows,
            'runtime_components': list(RUNTIME_COMPONENTS) if source is None else ['inspected-cli-dependencies'],
            'omitted_link_inputs': omitted,
            'mldr_stages': mldr_stages, 'elf_packaging': packaging,
            'policy_caller': {'source': 'tools/upstream-sudo/policy/command.c',
                'source_file': {key: sources['files']['tools/upstream-sudo/policy/command.c'][key] for key in ('bytes', 'sha256')},
                'mode': caller_mode, 'defines': list(caller_defines),
                'signed_text_offset': text[0], 'tampered_byte_xor': 1}, **compiled}
        if args.startup_pipe_streams:
            inventory['startup_pipe_streams'] = True
        if args.regular_file_read:
            inventory['regular_file_read'] = True
        if args.directory_descriptions:
            inventory['directory_descriptions'] = True
        if args.directory_enumeration:
            inventory['directory_enumeration'] = True
        if pam_stat_fixture:
            inventory['pam_stat_fixture'] = True
            inventory['policy_caller']['pam_stat_header'] = report['pam_stat_header']
        if args.path_queries:
            inventory['path_queries'] = True
        if disk_generation is not None:
            inventory.update(disk_image_generation=disk_generation, disk_bridge=report['disk_bridge'],
                             runtime_components=['inspected-disk-caller-dependencies'])
            inventory['policy_caller']['linked_parser'] = 'tools/disk-image-consolidation/test-integrated-partitions.cpp'

        if args.ordinary_replacement:
            inventory.update(ordinary_replacement=True, replacement_target=target_profile)
        if args.selected_child_exec:
            inventory.update(selected_child_exec=True, replacement_target=target_profile)
        if args.ordinary_replacement_closed_stderr:
            inventory['ordinary_replacement_closed_stderr'] = True
        if args.ordinary_context_lifecycle:
            inventory['ordinary_context_lifecycle'] = True
            inventory['predecessor_native_destruction'] = True
        if args.ordinary_inverse_lifetime:
            inventory['ordinary_inverse_lifetime'] = True
        if source is not None:
            inventory['sudo_delivery' if version else 'parser_delivery'] = delivery
            if shared is not None and args.share_upstream_program:
                inventory['parser_shared_sudo_build'] = {
                    'inputs': delivery['inputs'], 'signatures': delivery['signatures'],
                    'build_log': shared['program']['build_command']['log']}
        if args.ordinary_user_exec:
            inventory['ordinary_user_exec'] = True
        if args.ordinary_replacement_refusal:
            inventory['ordinary_replacement_refusal'] = True
        if args.ordinary_returning_exec:
            inventory['ordinary_returning_exec'] = True
        if args.selected_fork:
            inventory['selected_fork'] = True
        # This stays in build-result.json even if packing or writing refuses a
        # bound. Counts and exact sizes diagnose the limit without dumping inputs.
        sizing = {'section_counts': {'source_repositories': len(repositories), 'source_files': len(sources['files']),
                  **{name: len(rows) for name, rows in compiled.items()}}}
        report['core_inventory_sizing'] = sizing
        inventory_raw = contract.pack_core_inventory(inventory, sizing)
        report.update(core_inventory=write_raw(output / 'core-build-inventory.json', inventory_raw),
            runtime_manifest=write(output / 'runtime-manifest.json', runtime_manifest),
            native_runtime=write(output / 'native-runtime.json', runtime),
            mldr=native.regular(output / 'runtime' / contract.MLDR),
            mldr_stages=mldr_stages,
            images={name: native.regular(output / 'images' / name) for name in contract.image_names(report)},
            source_files=len(sources['files']), compiled_project_inputs=len(compiled['compiled_project_inputs']),
            status='completed', elapsed_seconds=round(time.monotonic() - started, 3))
        write(output / 'core-build-receipt.json', report, contract.MAX_RECEIPT)
        print(json.dumps(report, sort_keys=True))
        return {'configuration': configuration, 'sources': sources, 'tools': tools,
                'checkout': checkout, 'build': build, 'stage': stage, 'work': work,
                'commands': common_commands, 'compiled': compiled,
                'program': {'work': work, 'delivery': delivery,
                    'build_command': next(row for row in commands.rows if row['stage'] == 'sudo-build')}
                    if version else None}
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        report.update(error=type(error).__name__ + ': ' + str(error), elapsed_seconds=round(time.monotonic() - started, 3))
        raise
    finally:
        (work / 'build-result.json').write_bytes(encoded(report))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print('Initial Mach-O core build failed: ' + str(error), file=sys.stderr)
        raise SystemExit(1)
