#!/usr/bin/env python3
"""Recover format-4 native Server continuation evidence from an existing log.

Offline only. Preserve the seven transported guest outputs and full host build
receipts unchanged; read exact Git objects and use only their frozen validators.
No log fetch, compiler, native fixture, mount, Git mutation or publication runs.
"""
import argparse
import importlib.util
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys


HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location('server_recovery_selection', HERE / 'recover-selection.py')
selection = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(selection)
common = selection.common
require, sha, load, write_once = common.require, common.sha, common.load, selection.write_once
MODULE, SERVER = common.MODULE, common.SERVER
BOOTSTRAP = 'src/external/bootstrap_cmds'
BUILD_MODULE = 'tools/upstream-sudo/server-startup'
SDK_INCLUDE = 'Developer/Platforms/MacOSX.platform/Developer/SDKs/MacOSX.sdk/usr/include/'
BUILD_FILES = tuple('server-startup/' + name for name in
                    ('build-inventory.json', 'build-receipt.json', 'runtime.json'))
ORIGINAL_FILES = selection.ORIGINAL_FILES + BUILD_FILES
SOURCE_ROOTS = ('CMakeLists.txt', 'cmake', 'basic-headers', 'src/include', 'src/libsimple',
                'src/startup/rtsig.c', BUILD_MODULE) + tuple(SDK_INCLUDE + name for name in
                    ('mach', 'i386', 'machine', 'libkern', 'sys/_types', 'sys/_pthread',
                     'sys/_types.h', 'sys/appleapiopts.h'))
SOURCE_REPOSITORIES = ('', SERVER, BOOTSTRAP, 'src/external/xnu', 'src/external/libpthread')
INITIAL_MACHO_SOURCE_ROOTS = ('src/startup/mldr', 'tools/upstream-sudo/initial-macho')
BINARIES = ('darlingserver', 'server-startup-test')
TOOLS = ('cmake', 'clang', 'clang++', 'make', 'bison', 'flex', 'python3', 'strip', 'ldd', 'ar', 'ld', 'git')
MAX_INVENTORY = 16 * 1024**2
MAX_BLOB = 256 * 1024**2
MAX_BINARY = 32 * 1024**2
MAX_SOURCE_TOTAL = 512 * 1024**2
REQUIRED_COMPILED = tuple(SERVER + '/' + name for name in (
    'src/darlingserver.cpp', 'src/server.cpp', 'src/process.cpp', 'src/thread.cpp',
    'src/process-filesystem.cpp', 'src/process-startup-filesystem.cpp',
    'src/startup-filesystem.cpp', 'tests/host/server_startup_test.cpp',
    'tests/host/server_startup_rpc_hooks.h'))
REQUIRED_READONLY_COMPILED = tuple(SERVER + '/' + name for name in (
    'src/process-readonly-filesystem.cpp', 'src/call.cpp', 'src/message.cpp',
    'internal-include/darlingserver/message.hpp',
    'internal-include/darlingserver/inert-pipe.hpp',
    'internal-include/darlingserver/filesystem-descriptor-lease.hpp',
    'include/darlingserver/readonly-filesystem-protocol.h'))
REQUIRED_READONLY_ADAPTER_COMPILED = tuple(
    'src/external/xnu/darling/src/libsystem_kernel/emulation/' + name for name in (
        'src/xnu_syscall/bsd/helper/misc/readonly_descriptor.c',
        'include/xnu_syscall/bsd/helper/misc/readonly_descriptor.h'))
REQUIRED_READONLY_MEMORY_COMPILED = tuple(
    'src/external/xnu/darling/src/libsystem_kernel/emulation/' + name for name in (
        'src/common/user_memory.c', 'include/common/user_memory.h'))
REQUIRED_NATIVE_PIPE_COMPILED = (SERVER + '/internal-include/darlingserver/native-pipe.hpp',)
REQUIRED_INITIAL_MACHO_COMPILED = ('src/startup/mldr/initial_image.c',
    'src/startup/mldr/initial_image.h', 'tools/upstream-sudo/initial-macho/initial_macho_test.cpp')
REQUIRED_NATIVE_DEALLOCATION_COMPILED = tuple(
    'tools/upstream-sudo/initial-macho/native-deallocation-observer.' + extension for extension in ('cpp', 'hpp')) + tuple(
    SERVER + '/duct-tape/src/' + name + '.c' for name in ('task', 'thread'))
SUBMISSION_SYMBOLS = {
    'submission': '_ZN13DarlingServer6Thread14submitBlockingENS_19BlockingWorkOptionsESt8functionIFvRKNS_20BlockingCancellationEEE',
    'request': '_ZN13DarlingServer4Call15callFromMessageEONS_7MessageE',
    'reply': 'sendmmsg',
    'reply_entry': '_ZN13DarlingServer6Thread13pushCallReplyESt10shared_ptrINS_4CallEEONS_7MessageE',
}
SUBMISSION_CALLERS = {
    'capture': ('process', '_ZN13DarlingServer7Process20beginExecReplacementENS0_12ArchitectureEbmmi', 'submission'),
    'request': ('server', '_ZN13DarlingServer6Server5startEv', 'request'),
    'reply': ('message', '_ZN13DarlingServer12MessageQueue8sendManyEi', 'reply'),
}
EXEC_CHECKIN_SYMBOL = '_ZN13DarlingServer4Call11ExecCheckin11processCallEv'
EXEC_STARTUP_SYMBOL = '_ZN13DarlingServer4Call11ExecStartup11processCallEv'
EXEC_STARTUP_REPLY_SYMBOL = '_ZN13DarlingServer4Call11ExecStartup10_sendReplyEijjjPKhjjNS_2FDES4_S4_'
REQUIRED_NATIVE_SUBMISSION_COMPILED = tuple(SERVER + '/src/' + name + '.cpp'
    for name in ('process', 'thread', 'call', 'message', 'server')) + tuple(
    SERVER + '/internal-include/darlingserver/' + name + '.hpp'
    for name in ('process', 'thread', 'blocking-work', 'call', 'message')) + (
    SERVER + '/tests/host/retained-image-memory-fixture.hpp',
    'tools/upstream-sudo/initial-macho/native-submission-observer.cpp',
    'tools/upstream-sudo/initial-macho/native-submission-observer.hpp')
REQUIRED_GENERATED = (
    'CMakeCache.txt', 'compile_commands.json', 'server-startup-targets.json', 'build-mig',
    'src/startup/rtsig.h', 'src/include/darling-config.h',
    SERVER + '/src/rpc.c', SERVER + '/include/darlingserver/rpc.h',
    SERVER + '/internal-include/darlingserver/rpc.internal.h')


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode('ascii')


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'duplicate JSON member: ' + key)
        result[key] = value
    return result


def read_json(path, maximum=MAX_INVENTORY):
    raw = path.read_bytes()
    require(len(raw) <= maximum, 'preserved JSON exceeds bound: ' + path.name)
    return json.loads(raw, object_pairs_hook=unique_object)


def fields(value, names, label):
    require(isinstance(value, dict) and set(value) == set(names), label + ' schema differs')


def hexadecimal(value, length, label):
    require(isinstance(value, str) and re.fullmatch('[0-9a-f]{' + str(length) + '}', value),
            label + ' digest differs')


def relative_path(value, label, *, git_source=False):
    # The complete pinned XNU tree includes tracked @2x image names. Only Git
    # source enumeration needs this extension; generated and frozen paths keep
    # their existing grammar and all paths retain the same component checks.
    pattern = '[A-Za-z0-9_./+@-]+' if git_source else '[A-Za-z0-9_./+-]+'
    require(isinstance(value, str) and 0 < len(value) <= 4096 and
            re.fullmatch(pattern, value) and
            not value.startswith('/') and all(part not in ('', '.', '..') for part in value.split('/')),
            label + ' path is unsafe')
    return value


def absolute_path(value, label):
    require(isinstance(value, str) and value.startswith('/') and len(value) <= 4096 and
            not re.search(r'\s|:|[\x00-\x1f]', value) and
            all(part not in ('', '.', '..') for part in value.split('/')[1:]),
            label + ' absolute path differs')
    return value


def metadata(value, label, maximum=MAX_BLOB, minimum=0):
    fields(value, ('bytes', 'sha256'), label)
    require(type(value['bytes']) is int and minimum <= value['bytes'] <= maximum,
            label + ' byte bound differs')
    hexadecimal(value['sha256'], 64, label)


def raw_binding(raw, value, label, maximum=MAX_INVENTORY):
    metadata(value, label, maximum)
    require(len(raw) == value['bytes'] and sha(raw) == value['sha256'], label + ' bytes differ')


def binding_schema(value, root_commit=None, server_commit=None):
    fields(value, ('format', 'root_commit', 'server_commit', 'bootstrap_commit', 'source_digest',
                   'build_inventory', 'build_receipt', 'runtime_manifest', 'binaries'), 'native build binding')
    require(type(value['format']) is int and value['format'] == 1, 'native build binding version differs')
    for name in ('root_commit', 'server_commit', 'bootstrap_commit'):
        hexadecimal(value[name], 40, 'native build ' + name)
    hexadecimal(value['source_digest'], 64, 'native build source')
    if root_commit is not None:
        require(value['root_commit'] == root_commit and value['server_commit'] == server_commit,
                'native build source tuple differs')
    metadata(value['build_inventory'], 'native build inventory', MAX_INVENTORY, 1)
    metadata(value['build_receipt'], 'native build receipt', 16 * 1024, 1)
    metadata(value['runtime_manifest'], 'native runtime manifest', 1024**2, 1)
    fields(value['binaries'], BINARIES, 'native build binaries')
    for name, row in value['binaries'].items():
        metadata(row, name, MAX_BINARY, 1)


def freeze(args, contract, inventory):
    """Reconstruct only declared validator inputs from the executed Git tuple."""
    require(contract.get('format') == 4 and contract.get('mode') == 'authority',
            'native Server recovery requires authority input format 4')
    binding_schema(contract.get('server_startup'), args.root_commit, args.server_commit)
    require(contract['root_commit'] == args.root_commit and
            contract['authority']['server_commit'] == args.server_commit, 'executed source tuple differs')
    expected = dict(contract['source_files'])
    expected['authority'] = {key: contract['authority'][key]
                             for key in ('server_commit', 'source_digest', 'source_files')}
    require(inventory == expected, 'preserved source inventory differs from execution input')
    freezer = load('native_server_recovery_git', common.FREEZER)
    link = freezer.git(args.checkout, 'ls-tree', args.root_commit, '--', SERVER).decode().split()
    require(link == ['160000', 'commit', args.server_commit, SERVER], 'root/server gitlink differs')
    root, names, counts = args.work / 'frozen-source', set(), {}
    require(not root.is_symlink(), 'frozen source root is a symlink')
    for kind, mapping, checkout, commit, prefix in (
            ('root', contract['source_files'], args.checkout, args.root_commit, ''),
            ('server', contract['authority']['source_files'], args.checkout / SERVER, args.server_commit, SERVER + '/')):
        require(isinstance(mapping, dict) and len(mapping) <= 30000, 'validator source inventory is unbounded')
        counts[kind] = len(mapping)
        for name, digest in mapping.items():
            relative_path(name, 'frozen source')
            hexadecimal(digest, 64, 'frozen source')
            require((not prefix or name.startswith(prefix)) and name not in names,
                    'overlapping or foreign frozen source path')
            names.add(name)
            raw = freezer.git(checkout, 'show', commit + ':' + name[len(prefix):])
            require(sha(raw) == digest, 'Git validator content differs: ' + name)
            target = root / name
            require(all(not parent.is_symlink() for parent in target.parents if parent != root.parent),
                    'frozen source has a symlink ancestor')
            write_once(target, raw)
    require({path.relative_to(root).as_posix() for path in root.rglob('*') if path.is_file()} == names,
            'frozen validator source contains undeclared files')
    api = load('native_server_frozen_vm', root / MODULE / 'vm-run.py')
    lifecycle = load('native_server_frozen_startup', root / MODULE / 'startup.py')
    selection.profile(api, lifecycle)
    api.validate_contract(contract)
    authority = api.authority_controller()
    require(authority.source_files(root) == contract['authority']['source_files'] and
            api.source_inventory(root, committed=False, authority=True, server_startup=True) == contract['source_files'],
            'frozen validator source membership differs')
    server = load('native_server_frozen_proof', root / MODULE / 'server.py')
    builder = load('native_server_frozen_builder', root / BUILD_MODULE / 'build.py')
    require(callable(getattr(server, 'validate_result', None)), 'frozen native Server validator is absent')
    return root, counts, api, lifecycle, authority, server, builder


def git_bytes(checkout, *arguments, input_bytes=None):
    return subprocess.check_output(['/usr/bin/git', '--no-lazy-fetch', '--no-optional-locks',
        '--no-replace-objects', '-C', str(checkout), *arguments], input=input_bytes, timeout=120)


def tree_files(checkout, commit, roots=()):
    result = {}
    raw = git_bytes(checkout, 'ls-tree', '-rz', '--full-tree', commit, '--', *roots)
    for record in raw.split(b'\0'):
        if not record:
            continue
        header, name = record.split(b'\t', 1)
        mode, kind, object_id = header.decode('ascii').split()
        name = relative_path(name.decode('utf-8'), 'Git source', git_source=True)
        require(kind == 'blob' and mode in ('100644', '100755', '120000'),
                'undeclared nested Git dependency or source mode: ' + name)
        hexadecimal(object_id, 40, 'Git source object')
        require(name not in result, 'duplicate Git source entry')
        result[name] = (mode, object_id)
    require(0 < len(result) <= 30000, 'native Git source membership is unbounded')
    return result


def blob_observations(checkout, entries):
    """Hash bounded Git blobs in batches; never materialize or execute sources."""
    ids = sorted({row[1] for row in entries.values()})
    request = ''.join(object_id + '\n' for object_id in ids).encode('ascii')
    sizes = {}
    for row in git_bytes(checkout, 'cat-file', '--batch-check=%(objectname) %(objecttype) %(objectsize)',
                         input_bytes=request).decode('ascii').splitlines():
        object_id, kind, size = row.split()
        require(object_id in ids and object_id not in sizes and kind == 'blob' and size.isdecimal(),
                'Git source object metadata differs')
        sizes[object_id] = int(size)
    require(set(sizes) == set(ids) and all(size <= MAX_BLOB for size in sizes.values()) and
            sum(sizes.values()) <= MAX_SOURCE_TOTAL, 'native Git source bytes exceed bound')
    results, pending, used = {}, [], 0
    groups = []
    for object_id in ids:
        if pending and used + sizes[object_id] > 32 * 1024**2:
            groups.append(pending)
            pending, used = [], 0
        pending.append(object_id)
        used += sizes[object_id]
    if pending:
        groups.append(pending)
    links = {row[1] for row in entries.values() if row[0] == '120000'}
    for group in groups:
        raw = git_bytes(checkout, 'cat-file', '--batch',
                        input_bytes=''.join(object_id + '\n' for object_id in group).encode('ascii'))
        offset = 0
        for object_id in group:
            end = raw.index(b'\n', offset)
            require(raw[offset:end].decode('ascii') == object_id + ' blob ' + str(sizes[object_id]),
                    'Git source batch header differs')
            offset = end + 1
            value = raw[offset:offset + sizes[object_id]]
            offset += sizes[object_id]
            require(len(value) == sizes[object_id] and raw[offset:offset + 1] == b'\n',
                    'Git source batch is truncated')
            offset += 1
            results[object_id] = {'bytes': len(value), 'sha256': sha(value)}
            if object_id in links:
                require(len(value) <= 4096, 'Git source symlink exceeds bound')
                results[object_id]['target'] = value.decode('utf-8')
        require(offset == len(raw), 'Git source batch has trailing bytes')
    return results


def source_closure(args, sources, binding, builder, *, initial_macho=False):
    fields(sources, ('repositories', 'files'), 'native source inventory')
    require(tuple(builder.SOURCE_ROOTS) == SOURCE_ROOTS and
            tuple(builder.SOURCE_REPOSITORIES) == SOURCE_REPOSITORIES,
            'frozen builder source-closure contract differs')
    roots = SOURCE_ROOTS
    if initial_macho:
        require(tuple(getattr(builder, 'INITIAL_MACHO_SOURCE_ROOTS', ())) == INITIAL_MACHO_SOURCE_ROOTS,
                'frozen initial Mach-O builder source-closure contract differs')
        roots += INITIAL_MACHO_SOURCE_ROOTS
    fields(sources['repositories'], (name or '.' for name in SOURCE_REPOSITORIES), 'native source repositories')
    require(isinstance(sources['files'], dict) and 0 < len(sources['files']) <= 90000,
            'native source file inventory is unbounded')
    commits = {'.': args.root_commit}
    for relative in SOURCE_REPOSITORIES[1:]:
        link = git_bytes(args.checkout, 'ls-tree', args.root_commit, '--', relative).decode().split()
        require(len(link) == 4 and link[:2] == ['160000', 'commit'] and link[3] == relative,
                'native build gitlink differs: ' + relative)
        hexadecimal(link[2], 40, 'native dependency gitlink')
        commits[relative] = link[2]
    require(commits[SERVER] == args.server_commit and commits[BOOTSTRAP] == binding['bootstrap_commit'],
            'native build requested dependency gitlink differs')
    all_entries, counts = {}, {}
    for relative, commit in commits.items():
        row = sources['repositories'][relative]
        fields(row, ('commit', 'tree'), 'native source repository')
        hexadecimal(row['tree'], 40, 'native source tree')
        require(row['commit'] == commit, 'native source commit differs: ' + relative)
        checkout = args.checkout if relative == '.' else args.checkout / relative
        require(git_bytes(checkout, 'rev-parse', commit + '^{tree}').decode().strip() == row['tree'],
                'native source tree differs: ' + relative)
        entries = tree_files(checkout, commit, roots if relative == '.' else ())
        observed = blob_observations(checkout, entries)
        counts[relative] = len(entries)
        for name, (mode, object_id) in entries.items():
            key = name if relative == '.' else relative + '/' + name
            require(key not in all_entries, 'overlapping native source repositories')
            actual = observed[object_id]
            expected = {'kind': 'symlink', 'target': actual['target'], 'sha256': actual['sha256']} if mode == '120000' else \
                       {'kind': 'file', 'bytes': actual['bytes'], 'sha256': actual['sha256']}
            require(sources['files'].get(key) == expected, 'native Git source content or kind differs: ' + key)
            all_entries[key] = expected
    require(set(all_entries) == set(sources['files']), 'native Git source membership differs')
    require(sha(encoded(sources)) == binding['source_digest'], 'native source inventory digest differs')
    return counts


def native_deallocation_evidence(value, inventory, initial):
    """Validate hash-bound build observations, not native runtime destruction."""
    fields(value, ('format', 'mechanism', 'tool', 'binaries', 'link_commands', 'objects', 'calls', 'inspections'),
           'native deallocation link')
    require(type(value['format']) is int and value['format'] == 1 and value['mechanism'] == 'gnu-ld-wrap-free',
            'native deallocation link version or mechanism differs')
    require(set(REQUIRED_NATIVE_DEALLOCATION_COMPILED).issubset(inventory['compiled_project_inputs']),
            'native deallocation observer and native teardown compilation is absent')
    raw = encoded(value)
    require(len(raw) <= 16 * 1024 and inventory['generated_inputs'].get('native-deallocation-link.json') ==
            {'bytes': len(raw), 'sha256': sha(raw)},
            'native deallocation link projection is not a bound generated input')
    tool = value['tool']
    fields(tool, ('path', 'resolved_path', 'bytes', 'sha256', 'version'), 'native deallocation inspection tool')
    absolute_path(tool['path'], 'native deallocation inspection tool')
    absolute_path(tool['resolved_path'], 'resolved native deallocation inspection tool')
    require(PurePosixPath(tool['path']).name == 'objdump' and isinstance(tool['version'], str) and
            0 < len(tool['version']) <= 8192 and '\n' not in tool['version'],
            'native deallocation inspection tool identity differs')
    metadata({key: tool[key] for key in ('bytes', 'sha256')}, 'native deallocation inspection tool', MAX_BLOB, 1)
    fields(value['binaries'], ('production', 'fixture'), 'native deallocation binaries')
    expected_binaries = {'production': inventory['binaries']['darlingserver']['built'],
                         'fixture': initial['fixture']['built']}
    require(value['binaries'] == expected_binaries, 'native deallocation built binaries differ')
    links = value['link_commands']
    fields(links, ('production', 'fixture'), 'native deallocation link commands')
    for name, path in (('production', SERVER + '/CMakeFiles/darlingserver.dir/link.txt'),
                       ('fixture', 'CMakeFiles/initial-macho-test.dir/link.txt')):
        metadata(links[name], 'native deallocation link command', MAX_INVENTORY, 1)
        require(inventory['generated_inputs'].get(path) == links[name],
                'native deallocation link command is not a bound generated input: ' + name)
    fields(value['objects'], ('task', 'thread'), 'native deallocation objects')
    for name, row in value['objects'].items():
        fields(row, ('path', 'bytes', 'sha256', 'free_relocations'), 'native deallocation object')
        path = relative_path(row['path'], 'native deallocation object')
        expected = SERVER + '/duct-tape/CMakeFiles/darlingserver_duct_tape.dir/src/' + name + '.c.o'
        require(path == expected and type(row['free_relocations']) is int and 0 < row['free_relocations'] <= 65536,
                'native deallocation object or external allocator relocation differs')
        identity = {key: row[key] for key in ('bytes', 'sha256')}
        metadata(identity, 'native deallocation object', MAX_BLOB, 1)
        require(inventory['generated_inputs'].get(path) == identity,
                'native deallocation object is not a bound generated input: ' + name)
    calls = value['calls']
    fields(calls, ('production', 'fixture', 'forwarder'), 'native deallocation call routes')
    symbols = ('dtape_task_destroy', 'dtape_thread_destroy')

    def call_targets(targets):
        require(isinstance(targets, list) and 0 < len(targets) <= 1024 and
                all(isinstance(target, str) and 0 < len(target) <= 4096 and
                    not re.search(r'[\s\x00-\x1f\x7f]', target) for target in targets) and
                targets == sorted(set(targets)), 'native deallocation call targets differ')

    def allocator(target):
        return target.split('@', 1)[0] == 'free'

    for name in ('production', 'fixture'):
        fields(calls[name], symbols, 'native deallocation teardown routes')
        for targets in calls[name].values():
            call_targets(targets)
            require(('__wrap_free' in targets and not any(allocator(target) for target in targets))
                    if name == 'fixture' else
                    (any(allocator(target) for target in targets) and '__wrap_free' not in targets),
                    'native deallocation allocator route differs: ' + name)
    call_targets(calls['forwarder'])
    require(any(allocator(target) for target in calls['forwarder']) and '__wrap_free' not in calls['forwarder'],
            'native deallocation forwarder does not call the real allocator')
    inspections = value['inspections']
    fields(inspections, ('task-relocations', 'thread-relocations', 'fixture-forwarder') + tuple(
        name + '-' + symbol for name in ('production', 'fixture') for symbol in symbols),
        'native deallocation inspections')
    for name, row in inspections.items():
        metadata(row, 'native deallocation inspection', 1024**2 if name.endswith('-relocations') else 128 * 1024, 1)


def native_submission_evidence(value, inventory, initial):
    """Validate source-bound link observations, without claiming runtime refusal."""
    fields(value, ('format', 'mechanism', 'wrapped_symbols', 'tool', 'binaries', 'link_commands',
                   'sources', 'objects', 'calls', 'reply_entry_routes', 'inspections'), 'native submission link')
    require(type(value['format']) is int and value['format'] in (2, 3) and
            value['mechanism'] == 'gnu-ld-wrap-submission-rpc' and
            value['wrapped_symbols'] == SUBMISSION_SYMBOLS,
            'native submission link version, mechanism or symbols differ')
    raw = encoded(value)
    require(len(raw) <= 64 * 1024 and inventory['generated_inputs'].get('native-submission-link.json') ==
            {'bytes': len(raw), 'sha256': sha(raw)},
            'native submission link projection is not a bound generated input')
    fields(value['sources'], REQUIRED_NATIVE_SUBMISSION_COMPILED, 'native submission sources')
    for name, row in value['sources'].items():
        metadata(row, 'native submission source', MAX_BLOB, 1)
        expected = {'kind': 'file', **row}
        require(inventory['sources']['files'].get(name) == expected and
                inventory['compiled_project_inputs'].get(name) == expected,
                'native submission source is not an exact compiled Git input: ' + name)
    tool = value['tool']
    fields(tool, ('path', 'resolved_path', 'bytes', 'sha256', 'version'), 'native submission inspection tool')
    absolute_path(tool['path'], 'native submission inspection tool')
    absolute_path(tool['resolved_path'], 'resolved native submission inspection tool')
    require(PurePosixPath(tool['path']).name == 'objdump' and isinstance(tool['version'], str) and
            0 < len(tool['version']) <= 8192 and '\n' not in tool['version'],
            'native submission inspection tool identity differs')
    metadata({key: tool[key] for key in ('bytes', 'sha256')}, 'native submission inspection tool', MAX_BLOB, 1)
    fields(value['binaries'], ('production', 'fixture'), 'native submission binaries')
    require(value['binaries'] == {'production': inventory['binaries']['darlingserver']['built'],
                                  'fixture': initial['fixture']['built']},
            'native submission built binaries differ')
    fields(value['link_commands'], ('production', 'fixture'), 'native submission link commands')
    for name, path in (('production', SERVER + '/CMakeFiles/darlingserver.dir/link.txt'),
                       ('fixture', 'CMakeFiles/initial-macho-test.dir/link.txt')):
        row = value['link_commands'][name]
        metadata(row, 'native submission link command', MAX_INVENTORY, 1)
        require(inventory['generated_inputs'].get(path) == row,
                'native submission link command is not a bound generated input: ' + name)
    begin = SUBMISSION_CALLERS['capture'][1]
    fields(value['reply_entry_routes'], ('production', 'fixture'), 'native reply entry routes')
    for row in value['reply_entry_routes'].values():
        fields(row, ('dispatch', 'outlined'), 'native reply entry route')
    definitions = {'process': [begin], 'thread': [SUBMISSION_SYMBOLS['submission'], SUBMISSION_SYMBOLS['reply_entry']],
                   'call': [SUBMISSION_SYMBOLS['request'], EXEC_CHECKIN_SYMBOL, EXEC_STARTUP_SYMBOL],
                   'message': [SUBMISSION_CALLERS['reply'][1]], 'server': [SUBMISSION_CALLERS['request'][1]]}
    relocations = {'process': [SUBMISSION_SYMBOLS['submission']], 'thread': [],
                   'call': [begin, SUBMISSION_SYMBOLS['reply_entry']],
                   'message': [SUBMISSION_SYMBOLS['reply']], 'server': [SUBMISSION_SYMBOLS['request']]}
    object_names = tuple(label + '-' + name for label in ('production', 'fixture') for name in definitions) + ('observer',)
    fields(value['objects'], object_names, 'native submission objects')
    shared = value['format'] == 3
    if shared:
        for name in definitions:
            require(value['objects']['production-' + name] == value['objects']['fixture-' + name],
                    'shared Server object differs: ' + name)
    paths = set()
    for label, row in value['objects'].items():
        fields(row, ('path', 'bytes', 'sha256', 'relocations', 'definitions'), 'native submission object')
        path = relative_path(row['path'], 'native submission object')
        parts = PurePosixPath(path).parts
        if label == 'observer':
            target = 'initial_macho_submission_observer'
            source_object = 'native-submission-observer.cpp.o'
            expected_definitions = ['__wrap_' + symbol for symbol in SUBMISSION_SYMBOLS.values()]
            expected_relocations = ['__real_' + symbol for symbol in SUBMISSION_SYMBOLS.values()]
        else:
            kind, name = label.split('-', 1)
            target = 'darlingserver' if kind == 'production' else 'initial-macho-test'
            if shared:
                target = 'server_common'
            source_object = name + '.cpp.o'
            expected_definitions, expected_relocations = list(definitions[name]), relocations[name]
            if name == 'call' and value['reply_entry_routes'][kind]['outlined'] is not None:
                expected_definitions.append(EXEC_STARTUP_REPLY_SYMBOL)
        # CMake can encode an out-of-directory source using either absolute
        # components or __ components. Bind the exact target and source name;
        # the source-bound live inspector resolves compile_commands.json.
        # Only the matching production/fixture pair can reuse a path in v3.
        owner = (path, label.split('-', 1)[0]) if shared else path
        require(owner not in paths and parts[-1] == source_object and
                sum(parts[index:index + 2] == ('CMakeFiles', target + '.dir')
                    for index in range(len(parts) - 1)) == 1 and row['definitions'] == expected_definitions,
                'native submission object target, source or definitions differ: ' + label)
        paths.add(owner)
        fields(row['relocations'], expected_relocations, 'native submission external relocations')
        require(all(type(count) is int and 0 < count <= 65536 for count in row['relocations'].values()),
                'native submission external relocation count differs')
        identity = {key: row[key] for key in ('bytes', 'sha256')}
        metadata(identity, 'native submission object', MAX_BLOB, 1)
        require(inventory['generated_inputs'].get(path) == identity,
                'native submission object is not a bound generated input: ' + label)

    def targets(row, expected_symbol):
        fields(row, ('symbol', 'targets'), 'native submission call route')
        result = row['targets']
        require(row['symbol'] == expected_symbol and isinstance(result, list) and 0 < len(result) <= 1024 and
                all(isinstance(target, str) and 0 < len(target) <= 4096 and
                    not re.search(r'[\s\x00-\x1f\x7f]', target) for target in result) and
                result == sorted(set(result)), 'native submission call targets differ')
        return result

    def reaches(result, symbol):
        return any(target.split('@', 1)[0] == symbol for target in result)

    # The generated reply helper may be inlined or remain one exact hop from
    # ExecStartup. Neither arbitrary bridges nor a wrapped production route
    # can supply this fixture-only entry-boundary proof.
    entry_inspections = []
    entry_symbols = {SUBMISSION_SYMBOLS['reply_entry'], '__wrap_' + SUBMISSION_SYMBOLS['reply_entry'],
                     EXEC_STARTUP_REPLY_SYMBOL}
    for label, row in value['reply_entry_routes'].items():
        direct = targets(row['dispatch'], EXEC_STARTUP_SYMBOL)
        require(set(direct) <= entry_symbols, 'native reply entry targets are not the bounded canonical projection')
        symbol = SUBMISSION_SYMBOLS['reply_entry']
        expected, excluded = ('__wrap_' + symbol, symbol) if label == 'fixture' else (symbol, '__wrap_' + symbol)
        require(not reaches(direct, excluded), 'native reply entry bypasses its selected route')
        entry_inspections.append(label + '-reply-entry-dispatch')
        outlined = reaches(direct, EXEC_STARTUP_REPLY_SYMBOL)
        if outlined:
            forwarded = targets(row['outlined'], EXEC_STARTUP_REPLY_SYMBOL)
            require(set(forwarded) <= entry_symbols,
                    'native outlined reply entry targets are not the bounded canonical projection')
            require(reaches(forwarded, expected) and not reaches(forwarded, excluded) and
                    not reaches(forwarded, EXEC_STARTUP_REPLY_SYMBOL),
                    'native outlined reply entry does not reach its selected route')
            entry_inspections.append(label + '-reply-entry-outlined')
        else:
            require(row['outlined'] is None, 'native reply entry has an unused outlined route')
        require(reaches(direct, expected) or outlined, 'native reply entry dispatch is unbound')

    calls = value['calls']
    fields(calls, ('production', 'fixture', 'forwarders'), 'native submission call routes')
    for label in ('production', 'fixture'):
        fields(calls[label], (*SUBMISSION_CALLERS, 'dispatch'), 'native submission caller routes')
        for name, (_, caller, called) in SUBMISSION_CALLERS.items():
            direct = targets(calls[label][name], caller)
            symbol = SUBMISSION_SYMBOLS[called]
            expected, excluded = ('__wrap_' + symbol, symbol) if label == 'fixture' else (symbol, '__wrap_' + symbol)
            require(reaches(direct, expected) and not reaches(direct, excluded),
                    'native submission caller route differs: ' + label + '/' + name)
        require(reaches(targets(calls[label]['dispatch'], EXEC_CHECKIN_SYMBOL), begin),
                'native ExecCheckin route does not dispatch actual replacement capture')
    fields(calls['forwarders'], SUBMISSION_SYMBOLS, 'native submission forwarders')
    for name, symbol in SUBMISSION_SYMBOLS.items():
        direct = targets(calls['forwarders'][name], '__wrap_' + symbol)
        require(reaches(direct, symbol) and not reaches(direct, '__wrap_' + symbol),
                'native submission forwarder does not call its real function: ' + name)
    inspections = value['inspections']
    expected_inspections = tuple(label + suffix for label in object_names for suffix in ('-relocations', '-symbols')) + \
        ('production-symbols', 'fixture-symbols') + tuple(label + '-' + name
            for label in ('production', 'fixture') for name in (*SUBMISSION_CALLERS, 'dispatch')) + \
        tuple('forwarder-' + name for name in SUBMISSION_SYMBOLS) + tuple(entry_inspections)
    fields(inspections, expected_inspections, 'native submission inspections')
    for name, row in inspections.items():
        maximum = 16 * 1024**2 if name in ('production-symbols', 'fixture-symbols') else \
            8 * 1024**2 if name.endswith(('-relocations', '-symbols')) else 512 * 1024
        metadata(row, 'native submission inspection', maximum, 1)


def build_evidence(args, contract, builder, *, readonly_transport=False, readonly_adapter=False,
                   readonly_memory=False, native_pipes=False):
    """Bind observed build inputs/outputs; never claim a reproduced binary."""
    binding = contract['server_startup']
    initial_macho = contract.get('initial_macho') is not None
    binding_schema(binding, args.root_commit, args.server_commit)
    raw = {}
    for name in BUILD_FILES:
        raw[name] = (args.evidence / name).read_bytes()
        require(raw[name] == (args.work / name).read_bytes(), 'preserved native build bytes differ: ' + name)
    for name, key, bound in (('build-inventory.json', 'build_inventory', MAX_INVENTORY),
                             ('build-receipt.json', 'build_receipt', 16 * 1024),
                             ('runtime.json', 'runtime_manifest', 1024**2)):
        raw_binding(raw['server-startup/' + name], binding[key], key, bound)
    inventory, receipt, runtime = (read_json(args.evidence / name) for name in BUILD_FILES)
    fields(inventory, ('format', 'sources', 'tools', 'configuration', 'compiled_project_inputs',
                       'generated_inputs', 'system_inputs', 'binaries', 'runtime') +
           (('initial_macho',) if initial_macho else ()), 'native build inventory')
    fields(receipt, ('format', 'kind', 'root_commit', 'server_commit', 'bootstrap_commit', 'source_digest',
                     'build_inventory', 'runtime_manifest', 'binaries', 'source_files',
                     'compiled_project_inputs', 'generated_inputs', 'system_inputs', 'elapsed_seconds',
                     'production_sources', 'stubs', 'runtime_executed', 'darwin_guest_qualified',
                     'launchd_qualified'), 'native build receipt')
    require(type(inventory['format']) is int and inventory['format'] == 1 and
            type(receipt['format']) is int and receipt['format'] == 1 and
            receipt['kind'] == 'actual-native-server-build', 'native build receipt version differs')
    for name in ('root_commit', 'server_commit', 'bootstrap_commit', 'source_digest', 'build_inventory', 'runtime_manifest'):
        require(receipt[name] == binding[name], 'native build receipt binding differs: ' + name)
    require(all(receipt[name] is False for name in
                ('stubs', 'runtime_executed', 'darwin_guest_qualified', 'launchd_qualified')),
            'native build receipt promotes execution or uses stubs')
    require(type(receipt['elapsed_seconds']) in (int, float) and
            0 <= receipt['elapsed_seconds'] <= 3600, 'native build duration differs')
    fields(inventory['binaries'], BINARIES, 'native build outputs')
    require(receipt['binaries'] == inventory['binaries'], 'native binary receipts differ')
    for name, row in inventory['binaries'].items():
        fields(row, ('built', 'packaged'), 'native binary')
        metadata(row['built'], name + ' built', MAX_BLOB, 1)
        metadata(row['packaged'], name + ' packaged', MAX_BINARY, 1)
        require(row['packaged'] == binding['binaries'][name], 'packaged native binary identity differs: ' + name)
    sources = inventory['sources']
    source_counts = source_closure(args, sources, binding, builder, initial_macho=initial_macho)
    compiled = inventory['compiled_project_inputs']
    require(isinstance(compiled, dict) and set(REQUIRED_COMPILED).issubset(compiled) and
            any(name.startswith(SERVER + '/duct-tape/') for name in compiled) and
            any(name.startswith(BOOTSTRAP + '/') for name in compiled),
            'actual Server, Process, Thread, fixture, RPC or native bootstrap compilation is absent')
    if readonly_transport:
        require(set(REQUIRED_READONLY_COMPILED).issubset(compiled),
                'actual read-only descriptor transport compilation is absent')
    if readonly_adapter:
        require(readonly_transport and set(REQUIRED_READONLY_ADAPTER_COMPILED).issubset(compiled),
                'actual dormant read-only adapter compilation is absent')
    if readonly_memory:
        require(readonly_adapter and set(REQUIRED_READONLY_MEMORY_COMPILED).issubset(compiled),
                'actual counted guest-memory compilation is absent')
    if native_pipes:
        require(readonly_transport and set(REQUIRED_NATIVE_PIPE_COMPILED).issubset(compiled),
                'actual owned native-pipe compilation is absent')
    if initial_macho:
        require(set(REQUIRED_INITIAL_MACHO_COMPILED).issubset(compiled),
                'actual initial Mach-O fixture and source validator compilation is absent')
    require(all(name in sources['files'] and row == sources['files'][name] and row.get('kind') == 'file'
                for name, row in compiled.items()), 'compiled input escapes its Git source closure')
    generated = inventory['generated_inputs']
    require(isinstance(generated, dict) and set(REQUIRED_GENERATED).issubset(generated) and
            any(name.endswith('/link.txt') for name in generated) and
            any(name.endswith('/flags.make') for name in generated), 'native generated build inventory is incomplete')
    for name, row in generated.items():
        relative_path(name, 'generated native input')
        metadata(row, 'generated native input')
    system = inventory['system_inputs']
    require(isinstance(system, dict) and 0 < len(system) <= 30000, 'native system input inventory is unbounded')
    for name, row in system.items():
        absolute_path(name, 'system input')
        fields(row, ('resolved_path', 'bytes', 'sha256'), 'native system input')
        absolute_path(row['resolved_path'], 'resolved system input')
        metadata({key: row[key] for key in ('bytes', 'sha256')}, 'native system input')
    tools = inventory['tools']
    fields(tools, TOOLS, 'native build tools')
    for name, row in tools.items():
        fields(row, ('path', 'resolved_path', 'bytes', 'sha256', 'version'), 'native build tool')
        absolute_path(row['path'], name)
        absolute_path(row['resolved_path'], name + ' resolved')
        metadata({key: row[key] for key in ('bytes', 'sha256')}, name, MAX_BLOB, 1)
        require(isinstance(row['version'], str) and 0 < len(row['version']) <= 8192 and
                '\n' not in row['version'], 'native build tool version differs')
    configuration = inventory['configuration']
    fields(configuration, ('commands', 'target_summary'), 'native build configuration')
    targets = configuration['target_summary']
    fields(targets, ('production', 'fixture', 'production_source_count') +
           (('initial_fixture',) if initial_macho else ()), 'native target summary')
    require(type(targets['production_source_count']) is int and 30 <= targets['production_source_count'] <= 1000 and
            targets['production_source_count'] == receipt['production_sources'], 'native production source count differs')
    for key, name in (('production', 'darlingserver'), ('fixture', 'server-startup-test')):
        absolute_path(targets[key], 'native target')
        require(PurePosixPath(targets[key]).name == name, 'native target binary name differs')
    commands = configuration['commands']
    require(isinstance(commands, list) and len(commands) == 2 and
            all(isinstance(row, list) and all(isinstance(word, str) for word in row) for row in commands),
            'native build command inventory differs')
    configure, build = commands
    require(len(configure) == 12 + int(initial_macho) and
            (not initial_macho or configure[-1] == '-DDARLING_INITIAL_MACHO_FIXTURE=ON') and
            configure[0] == tools['cmake']['path'] and configure[1] == '-S' and
            configure[3] == '-B' and configure[5:7] == ['-G', 'Unix Makefiles'] and
            configure[7].startswith('-DDARLING_CHECKOUT=') and
            configure[8:12] == ['-DCMAKE_C_COMPILER=' + tools['clang']['path'],
                '-DCMAKE_CXX_COMPILER=' + tools['clang++']['path'], '-DCMAKE_BUILD_TYPE=Release',
                '-DDSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION=OFF'], 'native configure command differs')
    checkout_path = absolute_path(configure[7].split('=', 1)[1], 'native build checkout')
    build_path = absolute_path(configure[4], 'native build directory')
    require(configure[2] == checkout_path + '/' + BUILD_MODULE and
            targets['production'] == build_path + '/' + SERVER + '/darlingserver' and
            targets['fixture'] == build_path + '/server-startup-test', 'native target or adapter root differs')
    require(len(build) == 8 + int(initial_macho) and build[:4] == [tools['cmake']['path'], '--build', build_path, '--parallel'] and
            build[4].isdigit() and 1 <= int(build[4]) <= 8 and
            build[5:] == ['--target', 'darlingserver', 'server-startup-test'] +
                (['initial-macho-test'] if initial_macho else []), 'native target build command differs')
    for field, value in (('source_files', sources['files']), ('compiled_project_inputs', compiled),
                         ('generated_inputs', generated), ('system_inputs', system)):
        require(type(receipt[field]) is int and receipt[field] == len(value), 'native build input count differs: ' + field)
    fields(runtime, ('format', 'libraries', 'ldd_output_sha256'), 'native runtime manifest')
    require(type(runtime['format']) is int and runtime['format'] == 1 and runtime == inventory['runtime'] and
            encoded(runtime) == raw['server-startup/runtime.json'], 'native runtime manifest differs')
    fields(runtime['ldd_output_sha256'], BINARIES, 'native runtime binary inspection')
    for name, value in runtime['ldd_output_sha256'].items():
        hexadecimal(value, 64, name + ' runtime inspection')
    libraries = runtime['libraries']
    require(isinstance(libraries, dict) and 1 <= len(libraries) <= 32 and
            'ld-linux-x86-64.so.2' in libraries, 'native runtime closure membership differs')
    total = 0
    for name, row in libraries.items():
        require(isinstance(name, str) and re.fullmatch('[A-Za-z0-9_.+-]+', name) and name not in ('.', '..'),
                'native runtime name differs')
        fields(row, ('source_path', 'bytes', 'sha256'), 'native runtime library')
        absolute_path(row['source_path'], 'native runtime library')
        metadata({key: row[key] for key in ('bytes', 'sha256')}, name, MAX_BINARY, 1)
        require(contract['runtime_files'].get(name) == row, 'native runtime is absent from the actual VM payload: ' + name)
        total += row['bytes']
    require(total <= 128 * 1024**2, 'native runtime closure exceeds VM bound')
    initial_summary = None
    if initial_macho:
        require(targets['initial_fixture'] == build_path + '/initial-macho-test',
                'initial Mach-O native fixture path differs')
        initial = inventory['initial_macho']
        has_deallocation = isinstance(initial, dict) and 'native_deallocation_link' in initial
        has_submission = isinstance(initial, dict) and 'native_submission_link' in initial
        fields(initial, ('fixture', 'runtime', 'shared_sources') +
               (('native_deallocation_link',) if has_deallocation else ()) +
               (('native_submission_link',) if has_submission else ()), 'initial Mach-O native build inventory')
        fields(initial['fixture'], ('built', 'packaged'), 'initial Mach-O native fixture stages')
        for stage, row in initial['fixture'].items():
            metadata(row, 'initial Mach-O fixture ' + stage, MAX_BLOB if stage == 'built' else MAX_BINARY, 1)
        require(type(initial['shared_sources']) is int and
                initial['shared_sources'] == receipt['production_sources'] - 1,
                'initial Mach-O shared source count differs')
        observed_runtime = initial['runtime']
        fields(observed_runtime, ('format', 'libraries', 'ldd_output_sha256'), 'initial Mach-O native runtime')
        require(type(observed_runtime['format']) is int and observed_runtime['format'] == 1 and
                isinstance(observed_runtime['libraries'], dict) and observed_runtime['libraries'] and
                all(libraries.get(name) == row for name, row in observed_runtime['libraries'].items()),
                'initial Mach-O native runtime escapes the Server payload')
        fields(observed_runtime['ldd_output_sha256'], ('initial-macho-test',), 'initial native runtime inspection')
        hexadecimal(observed_runtime['ldd_output_sha256']['initial-macho-test'], 64, 'initial native runtime inspection')
        destruction = contract['initial_macho'].get('predecessor_native_destruction', False)
        inverse = contract['initial_macho'].get('ordinary_inverse_lifetime', False)
        require(type(destruction) is bool and type(inverse) is bool and not (destruction and inverse) and
                (not (destruction or inverse) or has_deallocation),
                'selected native lifetime lacks its bound native allocator link proof')
        if has_deallocation:
            native_deallocation_evidence(initial['native_deallocation_link'], inventory, initial)
        refusal = contract['initial_macho'].get('ordinary_replacement_refusal', False)
        require(type(refusal) is bool and (not refusal or (has_submission and not destruction and not inverse and
                contract['initial_macho'].get('ordinary_replacement_closed_stderr', False) is False and
                contract['initial_macho'].get('ordinary_context_lifecycle', False) is False)),
                'selected replacement refusal lacks its bound native submission link proof or mixes profiles')
        returning = contract['initial_macho'].get('ordinary_returning_exec', False)
        require(type(returning) is bool and (not returning or (has_submission and not destruction and not inverse and
                not refusal and contract['initial_macho'].get('ordinary_replacement') is True and
                contract['initial_macho'].get('ordinary_replacement_closed_stderr', False) is False and
                contract['initial_macho'].get('ordinary_context_lifecycle', False) is False)),
                'selected returning exec lacks its bound native submission link proof or mixes profiles')
        if has_submission:
            native_submission_evidence(initial['native_submission_link'], inventory, initial)
        initial_summary = initial
    return {'validated': True, 'source_counts': source_counts, 'source_files': len(sources['files']),
            'readonly_transport_sources_checked': readonly_transport,
            'readonly_adapter_sources_checked': readonly_adapter,
            'readonly_memory_sources_checked': readonly_memory,
            'native_pipe_sources_checked': native_pipes,
            'initial_macho_native_build': initial_summary,
            'repositories': sources['repositories'], 'source_digest': binding['source_digest'],
            'compiled_project_inputs': len(compiled), 'generated_inputs': len(generated),
            'system_inputs': len(system), 'production_sources': receipt['production_sources'],
            'binaries': inventory['binaries'], 'build_inventory': binding['build_inventory'],
            'build_receipt': binding['build_receipt'], 'runtime_manifest': binding['runtime_manifest'],
            'runtime_libraries': libraries, 'runtime_inspections': runtime['ldd_output_sha256'],
            'binary_reproduced': False, 'generated_bytes_preserved': False,
            'proof_scope': 'Exact Git source closure and hash-bound observed compiler/generated/system/tool/binary/runtime inventories; no rebuild or binary bytes preserved.'}


LOG_PREFIX = re.compile(r'^(?:\ufeff)?\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z ')


def transport_log(raw):
    """Decode one anchored Actions prefix; never strip payload BOMs or padding."""
    require(isinstance(raw, bytes) and len(raw) <= 128 * 1024**2,
            'decoded job log exceeds recovery bound')
    return ''.join(LOG_PREFIX.sub('', line, count=1)
                   for line in raw.decode('utf-8').splitlines(keepends=True))


def build_log_groups(raw):
    """Recover the same original host group bytes without trusting a work copy."""
    common.safe_log_groups(raw)
    current, parts, result = None, [], {}
    for line in transport_log(raw).splitlines(keepends=True):
        found = re.fullmatch(r'(?:##\[group\]|::group::)composefs-authority-linux73/([^\r\n]+)\r?\n?', line)
        if found:
            name = found.group(1)
            require(len(name) <= 256 and re.fullmatch('[A-Za-z0-9_./-]+', name) and
                    not name.startswith('/') and all(part not in ('', '.', '..') for part in name.split('/')),
                    'unsafe evidence group path in decoded log')
            require(current is None, 'nested native build evidence group')
            current, parts = name, []
            require(current not in result, 'duplicate native build evidence group')
        elif current is not None and re.fullmatch(r'(?:##\[endgroup\]|::endgroup::)\r?\n?', line):
            if current in BUILD_FILES:
                require(parts and parts[-1] == '\n', 'native build group separator is absent or malformed')
                result[current] = ''.join(parts[:-1]).encode('ascii')
            current, parts = None, []
        elif current in BUILD_FILES:
            require(line.isascii() and not LOG_PREFIX.match(line),
                    'native build payload has a BOM, non-ASCII bytes or repeated transport prefix')
            parts.append(line)
    require(current is None and set(result) == set(BUILD_FILES), 'native build log groups are absent or truncated')
    return result


def extract(args):
    groups = build_log_groups(args.raw_log.read_bytes())
    # Keep the historical extractor on the original log. Its seven transported
    # guest files and recorded full-log identity are never rewritten.
    selection.extract(args)
    contract = read_json(args.evidence / 'guest-input.json')
    require(contract.get('format') == 4, 'native Server recovery requires input format 4')
    binding_schema(contract.get('server_startup'), args.root_commit, args.server_commit)
    binding = contract['server_startup']
    for name, key, bound in (('build-inventory.json', 'build_inventory', MAX_INVENTORY),
                             ('build-receipt.json', 'build_receipt', 16 * 1024),
                             ('runtime.json', 'runtime_manifest', 1024**2)):
        raw_binding(groups['server-startup/' + name], binding[key], key, bound)
    corrected = {}
    # All three groups must match independently recorded hashes before any is
    # promoted. A differing fresh historical work copy remains diagnostic data.
    for name, raw in groups.items():
        work_copy = args.work / name
        historical = work_copy.read_bytes()
        if historical != raw:
            diagnostic = args.work / 'historical-build-groups' / name
            write_once(diagnostic, historical)
            corrected[name] = {'historical_bytes': len(historical), 'historical_sha256': sha(historical),
                               'bytes': len(raw), 'sha256': sha(raw)}
            work_copy.unlink()
            write_once(work_copy, raw)
        write_once(args.evidence / name, raw)
    print(json.dumps({'stage': 'native-build-extracted', 'host_build_groups': list(BUILD_FILES),
                      'corrected_host_groups': corrected, 'guest_outputs_unchanged': 7}), flush=True)


def server_summary(value, validator, binding, independent_policy, helper_hash):
    if value is None:
        return {'present': False, 'validated': False}
    require(isinstance(value, dict), 'native Server continuation proof differs')
    complete = value.get('status') == 'completed'
    if complete:
        validator.validate_result(value, binding)
        if 'probe_records' in value:
            value = validator.expand_probe_records(value)
        selection.policy_binding(value['selector']['expected'], independent_policy)
        require(value.get('installed_helper_sha256') == helper_hash and
                value['selector']['expected']['helper_sha256'] == helper_hash,
                'actual Server helper differs from independent invocation')
        digest = value['independently_selected_digest']
        require(digest == value['build_images']['images']['a']['digest'] ==
                value['selector']['expected']['image_fsverity_sha256'],
                'actual Server selected image differs from its authored binding')
        for name in ('live_gc', 'retired_gc'):
            proof = value[name]
            require(proof['image_lock']['digest'] == digest and
                    all(row['digest'] == digest for row in proof['lock_observations']),
                    'actual Server GC observation differs from selected image')
    else:
        require(value.get('server_startup_joined') is False, 'failed native Server proof retains its join')
    require(all(value.get(key) is False for key in validator.QUALIFICATIONS),
            'native Server proof promotes unsupported runtime scope')
    return {'present': True, 'validated': complete, 'proof': value}


def authority_actors(namespace, authority):
    # freeze() loaded this author and all its dependencies from the executed Git
    # tuple. Payload bytes affect file contents, not the authored membership;
    # an inert nonempty payload avoids claiming that an executable was recovered.
    entry_counts = []
    for generation in ('a', 'b'):
        policy, _, _ = authority.backing.fixture_module.authored(
            b'offline membership only', generation, authority=True)
        entries = policy['entries']
        require(isinstance(entries, list) and 0 < len(entries) <= 256,
                'frozen authority fixture membership is unbounded')
        entry_counts.append(len(entries))
    actors = {}
    for name in ('actor', 'confinement_loss_actor', 'capture_drop_actor'):
        if name in namespace:
            actors[name] = namespace[name]
            if name == 'capture_drop_actor':
                authority.validate_transition_observations(actors[name]['observations'], entry_counts[0])
            else:
                authority.validate_observations(actors[name]['observations'], entry_counts,
                                                withdrawal=name == 'confinement_loss_actor')
    return actors


def ci_checks(raw, args, *, counted_controls=False):
    """Verify the added suites while reusing the original four-suite check."""
    log = transport_log(raw)
    counted = None
    begin, end = 'BEGIN counted memory and owned pipe controls\n', 'END counted memory and owned pipe controls\n'
    if counted_controls:
        require(log.count(begin) == log.count(end) == 1, 'counted memory and native pipe CI phase is incomplete')
        first, last = log.index(begin), log.index(end)
        require(first < last, 'counted memory and native pipe CI phase order differs')
        phase = log[first + len(begin):last]
        counted = {}
        patterns = (
            ('user_memory', r'^counted user memory: (\d+) checks, 0 failures$', 'expected_user_memory_checks'),
            ('readonly_adapter', r'^dormant readonly adapter: (\d+) checks, 0 failures$', 'expected_readonly_adapter_checks'),
            ('native_pipe', r'^native pipe controls: (\d+) checks passed$', 'expected_native_pipe_checks'))
        for name, pattern, argument in patterns:
            matches = list(re.finditer(pattern, phase, re.MULTILINE))
            expected = getattr(args, argument, None)
            require(type(expected) is int and expected > 0 and len(matches) == 1 and
                    int(matches[0].group(1)) == expected, 'counted native CI assertion count differs: ' + name)
            counted[name] = {'checks': expected, 'failures': 0}
        require(not re.search(r'^(?:FAIL|BLOCKED):', phase, re.MULTILINE), 'counted native CI phase contains a refusal')
        require(len(re.findall(r'^PASS: [^\n]+$', phase, re.MULTILINE)) == counted['native_pipe']['checks'],
                'native pipe component CI PASS count differs')
        log = log[:first] + log[last + len(end):]
    else:
        require(begin not in log and end not in log, 'unreviewed counted native CI phase')
    suites = list(re.finditer(r'^Ran (\d+) tests in ([0-9.]+)s\n\s*\n(OK[^\n]*)\n', log, re.MULTILINE))
    require(len(suites) == 6, 'native Server CI must report exactly six Python contract suites')
    server, build_suite = suites[2:4]
    require(int(server.group(1)) == args.expected_server_tests and server.group(3) == 'OK',
            'actual Server contract CI count or completion differs')
    require(int(build_suite.group(1)) == args.expected_build_tests and build_suite.group(3) == 'OK',
            'actual Server build CI count or completion differs')
    coordinator = list(re.finditer(r'^([1-9][0-9]*) coordinator checks passed\s*$', log, re.MULTILINE))
    owner = list(re.finditer(r'^([1-9][0-9]*) startup filesystem checks passed\s*$', log, re.MULTILINE))
    require(len(coordinator) == len(owner) == 1 and build_suite.end() < coordinator[0].start() and
            owner[0].start() > coordinator[0].end(),
            'startup filesystem CI assertion phase differs')
    segment = log[coordinator[0].end():owner[0].end()]
    observed = re.findall(r'^PASS: [^\n]+$', segment, re.MULTILINE)
    require(int(owner[0].group(1)) == args.expected_startup_filesystem_checks == len(observed) and
            not re.search(r'^(?:FAIL|BLOCKED):', segment, re.MULTILINE),
            'startup filesystem CI assertion count or completion differs')
    # Exclude only the independently validated new summaries and owner phase. The
    # unmodified helper still checks original suite order, skips and every
    # remaining coordinator PASS line. No evidence bytes are rewritten.
    trimmed = log[:coordinator[0].end()] + log[owner[0].end():]
    trimmed = trimmed[:build_suite.start()] + trimmed[build_suite.end():]
    trimmed = trimmed[:server.start()] + trimmed[server.end():]
    result = common.ci_checks(trimmed.encode(), (args.expected_vm_tests, args.expected_startup_tests,
        args.expected_dependency_tests, args.expected_source_fd_tests))
    require(result['coordinator']['assertions'] == args.expected_coordinator_checks, 'coordinator CI count differs')
    result['server'] = {'tests': int(server.group(1)), 'elapsed_seconds': float(server.group(2)),
                        'result': 'OK', 'skipped': 0,
                        'command': 'python3 -I -B ' + MODULE + '/test-server-contract.py'}
    result['build'] = {'tests': int(build_suite.group(1)), 'elapsed_seconds': float(build_suite.group(2)),
                       'result': 'OK', 'skipped': 0,
                       'command': 'python3 -I -B ' + BUILD_MODULE + '/test-build.py'}
    result['startup-filesystem'] = {'assertions': len(observed), 'passed': len(observed), 'failed': 0,
        'command': 'timeout -s KILL 60 sh ' + SERVER + '/tests/run-startup-filesystem.sh',
        'scope': 'Ordinary owner/legacy/refusal controls; no successful protected capture is fabricated.'}
    if counted is not None:
        result['counted-native-controls'] = counted
    return result


def verify(args):
    require(all(type(value) is int and value > 0 for value in (args.expected_vm_tests,
            args.expected_startup_tests, args.expected_server_tests, args.expected_build_tests, args.expected_coordinator_checks,
            args.expected_startup_filesystem_checks)), 'explicit reviewed CI counts are required')
    read = lambda name: read_json(args.evidence / name)
    host, guest, native, contract = (read(name) for name in
        ('report.json', 'guest/guest-report.json', 'guest/native.json', 'guest-input.json'))
    workflow, extraction = read('workflow.json'), read_json(args.work / 'extraction.json')
    require((args.evidence / 'workflow.json').read_bytes() == args.workflow.read_bytes(), 'workflow metadata changed')
    raw_log = args.raw_log.read_bytes()
    require(len(raw_log) == extraction['full_job_log_bytes'] and sha(raw_log) == extraction['full_job_log_sha256'],
            'decoded log changed after extraction')
    selection.transport(args, host, extraction)
    require(set(BUILD_FILES).issubset(extraction['group_names']), 'native build log groups were not extracted')
    for name, raw in build_log_groups(raw_log).items():
        require(raw == (args.evidence / name).read_bytes() == (args.work / name).read_bytes(),
                'native build bytes differ from their original log group: ' + name)
    source, counts, api, lifecycle, authority, server, builder = freeze(args, contract, read('sources-before.json'))
    job = common.workflow_checks(workflow, args, host, native)
    ci = ci_checks(raw_log, args, counted_controls=bool(getattr(server, 'READONLY_MEMORY_OBSERVATIONS', ())))
    require(read('build-report.json') == contract['build'] == host['build'] == guest['build'], 'helper build binding differs')
    require(sha((args.evidence / 'probe-runtime.json').read_bytes()) == contract['probe_runtime_sha256'],
            'probe runtime manifest hash differs')
    readonly_transport = callable(getattr(server, 'validate_readonly_transport', None))
    readonly_adapter = bool(getattr(server, 'READONLY_ADAPTER_OBSERVATIONS', ()))
    readonly_memory = bool(getattr(server, 'READONLY_MEMORY_OBSERVATIONS', ()))
    native_pipes = bool(getattr(server, 'NATIVE_PIPE_OBSERVATIONS', ()))
    readonly_open_policy = bool(getattr(server, 'READONLY_OPEN_POLICY_OBSERVATIONS', ()))
    build = build_evidence(args, contract, builder, readonly_transport=readonly_transport,
                          readonly_adapter=readonly_adapter, readonly_memory=readonly_memory,
                          native_pipes=native_pipes)
    helper_hash = contract['mount_helper_sha256']
    for report in (host, guest):
        for key in ('nonce', 'root_commit', 'source_digest', 'probe_sha256', 'probe_runtime_sha256',
                    'payload_sha256', 'authority', 'runtime_files', 'actor_uid', 'actor_gid', 'server_startup'):
            require(report[key] == contract[key], 'outer report contract differs: ' + key)
        require(report['input_sha256'] == sha((args.evidence / 'guest-input.json').read_bytes()), 'invocation hash differs')
    require(all(report.get('mount_helper_sha256') == helper_hash for report in (host, guest, native)), 'helper digest differs')
    native_error = guest_error = None
    try:
        api.verify_native(native, contract)
    except ValueError as error:
        require(native['status'] == 'failed', 'completed native result failed its frozen validator')
        native_error = type(error).__name__ + ': ' + str(error)
    try:
        verified_guest, verified_native = api.verify_guest(args.work, contract, host['transport'], {})
        require(verified_guest == guest and verified_native == native, 'frozen guest validator returned different reports')
    except ValueError as error:
        guest_error = type(error).__name__ + ': ' + str(error)
        require(native_error is not None and guest_error == native_error, 'unaccounted guest validator refusal: ' + guest_error)
    outcomes = (*selection.OUTCOMES, 'server_startup_joined')
    for report in (host, guest):
        require(all(type(report.get(key)) is bool for key in outcomes), 'outer report join is not boolean')
        if native_error is None:
            require(all(report[key] is native[key] for key in outcomes), 'outer report joins differ')
        else:
            require(report['status'] == 'failed' and report.get('error') == native_error and
                    all(report[key] is False for key in outcomes), 'native refusal was not preserved by outer reports')
    namespace = native.get('authority', {})
    startup, lifecycle_summary = selection.startup_summary(namespace.get('startup'), lifecycle, contract,
                                                            native.get('selections', {}).get('a'))
    continuation = server_summary(namespace.get('server_startup'), server, contract['server_startup'],
                                  native.get('selections', {}).get('a'), helper_hash)
    faults = load('native_server_frozen_source_fd', source / MODULE / 'source-fd.py')
    fault_summary = common.source_fd_summary(namespace.get('source_fd_contract'), faults, helper_hash)
    layers = {'host': host, 'guest': guest, 'native': native, 'namespace': namespace}
    flags = common.qualification_checks(api, layers, startup, namespace.get('source_fd_contract'))
    actors = authority_actors(namespace, authority)
    completed = native['status'] == 'completed'
    actors, denials = common.actor_checks({'actors': actors}, startup, completed)
    cleanup = {label: {key: row.get(key) for key in fields} for label, row, fields in (
        ('host', host, common.HOST_CLEANUP), ('native', native, common.NATIVE_CLEANUP), ('namespace', namespace, common.NAMESPACE_CLEANUP))}
    stable = {'host': {key: host.get(key) for key in common.HOST_STABLE},
              'guest': {key: guest.get(key) for key in common.GUEST_STABLE}}
    stable['host'].update({key: host.get(key) for key in ('server_startup_build_stable', 'server_startup_stable')})
    stable['guest']['server_startup_stable'] = guest.get('server_startup_stable')
    if completed:
        require(guest_error is None and lifecycle_summary['validated'] and fault_summary['validated'] and
                continuation['validated'] and all(row.get(key) is True for row in layers.values() for key in outcomes),
                'completed run lacks the six components or actual native Server continuation')
        require(all(item is True for row in (*cleanup.values(), *stable.values()) for item in row.values()) and
                extraction['unobserved_inventories'] == [], 'completed cleanup or stability is incomplete')
        wrong = namespace.get('wrong_image_actor', {})
        require(wrong.get('returncode') == 71 and wrong.get('child_reaped') is True and
                wrong.get('wrong_image_digest') is True and wrong.get('stdout') == '' and
                wrong.get('production_startup') is False and wrong.get('runtime_admitted') is False,
                'original terminal wrong-image control is incomplete')
    api.dependency.validate_receipt(contract['build']['dependency_patch'], source / MODULE, contract['source_files'], MODULE)
    require({path.relative_to(args.evidence).as_posix() for path in args.evidence.rglob('*') if path.is_file()} -
            {'verification.json'} == set(ORIGINAL_FILES), 'original evidence membership differs')
    files = [{'path': name, 'bytes': (args.evidence / name).stat().st_size,
              'sha256': sha((args.evidence / name).read_bytes())} for name in ORIGINAL_FILES]
    result = {'format': 1, 'kind': 'darling-composefs-native-server-recovery-verification',
        'recovery_verification': 'passed', 'runtime_outcome': native['status'], 'all_component_gates_passed': completed,
        'workflow_run': workflow['run_id'], 'workflow_attempt': workflow['run_attempt'], 'workflow_job': job['id'],
        'root_commit': args.root_commit, 'root_tree': workflow['head_tree'], 'server_commit': args.server_commit,
        'server_tree': workflow['server_tree'], 'root_server_gitlink_matches': True, 'source_hashes_match_commits': True,
        'validator_source_counts': counts, 'frozen_validators_only': True, 'ci_contract_checks': ci,
        'native_validator_error': native_error, 'guest_validator_error': guest_error,
        'source_digest': contract['source_digest'], 'authority_source_digest': contract['authority']['source_digest'],
        'consumer_sha256': contract['authority']['consumer_sha256'], 'helper_build': contract['build']['mount_helper'],
        'mount_helper_sha256': helper_hash, 'dependency_patch': contract['build']['dependency_patch'],
        'native_build': build, 'server_startup': continuation,
        'statuses': {name: row.get('status') for name, row in layers.items()},
        'outcomes_by_layer': {name: {key: row.get(key) for key in outcomes} for name, row in layers.items()},
        'cleanup': cleanup, 'stable_inputs': stable, 'source_fd_contract': fault_summary, 'startup': lifecycle_summary,
        'actors': actors, 'same_uid_sibling_denials': denials, 'wrong_image_actor': namespace.get('wrong_image_actor'),
        'qualification_flags': flags, 'sudo_qualification': 'NOT_QUALIFIED',
        'scope': {'native_server_continuation_validated': continuation['validated'],
                  'native_readonly_descriptor_transport_validated': readonly_transport and continuation['validated'],
                  'native_dormant_readonly_adapter_validated': readonly_adapter and continuation['validated'],
                  'native_counted_positional_delivery_validated': readonly_memory and continuation['validated'],
                  'native_owned_pipe_provenance_validated': native_pipes and continuation['validated'],
                  'native_final_symlink_policy_validated': readonly_open_policy and continuation['validated'],
                  'production_selection_enabled': False, 'launchd_executed': False, 'macho_guest_executed': False,
                  'actual_launchd_descendants_qualified': False, 'public_guest_syscalls_qualified': False,
                  'authenticated_guest_routing_qualified': False},
        **{key: extraction[key] for key in ('guest_transport_reconciliation', 'inventory_deduplication',
            'inventory_comparison', 'unobserved_inventories', 'full_job_log_bytes', 'full_job_log_sha256')},
        'recovery_tools_sha256': {path.name: sha(path.read_bytes()) for path in (
            Path(__file__), HERE / 'recover-selection.py', selection.LEGACY / 'verify-composefs-coordinator.py',
            common.EXTRACTOR, common.FREEZER)},
        'preserved_files': files, 'full_job_log_preserved_in_evidence': False, 'binaries_preserved': False}
    raw = (json.dumps(result, indent=2, sort_keys=True) + '\n').encode()
    write_once(args.evidence / 'verification.json', raw)
    print(json.dumps({'stage': 'verified', 'verification_sha256': sha(raw), 'runtime_outcome': native['status'],
        'component_gates_passed': completed, 'native_server_validated': continuation['validated'],
        'native_build_source_counts': build['source_counts'], 'startup_case_count': lifecycle_summary.get('case_count', 0),
        'outcomes': result['outcomes_by_layer']['native']}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', choices=('all', 'extract', 'verify'), default='all')
    for name in ('raw-log', 'workflow', 'checkout', 'work', 'evidence'):
        parser.add_argument('--' + name, type=Path, required=True)
    for name in ('root-commit', 'server-commit'):
        parser.add_argument('--' + name, required=True)
    for name in ('vm-tests', 'startup-tests', 'server-tests', 'build-tests',
                 'coordinator-checks', 'startup-filesystem-checks'):
        parser.add_argument('--expected-' + name, type=int)
    parser.add_argument('--expected-dependency-tests', type=int, default=11)
    parser.add_argument('--expected-source-fd-tests', type=int, default=19)
    for name in ('user-memory-checks', 'readonly-adapter-checks', 'native-pipe-checks'):
        parser.add_argument('--expected-' + name, type=int)
    args = parser.parse_args()
    require(sys.flags.isolated and sys.dont_write_bytecode, 'use python3 -I -B')
    for name in ('root_commit', 'server_commit'):
        hexadecimal(getattr(args, name), 40, name)
    if args.stage in ('all', 'extract'):
        extract(args)
    if args.stage in ('all', 'verify'):
        verify(args)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as error:
        print(json.dumps({'recovery_verification': 'refused', 'error': type(error).__name__ + ': ' + str(error)}), file=sys.stderr)
        raise SystemExit(2)
