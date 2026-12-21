#!/usr/bin/env python3
"""Build the actual native Server closure and emit a separately bound inventory.

This does not install a runtime, start Darling, or claim Darwin qualification.
The two existing native executables and an optional first-launch fixture are
built explicitly. The parent VM controller
owns execution and packages the library closure described by runtime.json.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
FORMAT = 1
MAX_FILE = 256 * 1024**2
MAX_BINARY = 32 * 1024**2
MAX_INVENTORY = 16 * 1024**2
SDK_INCLUDE = 'Developer/Platforms/MacOSX.platform/Developer/SDKs/MacOSX.sdk/usr/include/'
SOURCE_ROOTS = ('CMakeLists.txt', 'cmake', 'basic-headers', 'src/include', 'src/libsimple',
                'src/startup/rtsig.c', 'tools/upstream-sudo/server-startup') + tuple(
                    SDK_INCLUDE + name for name in ('mach', 'i386', 'machine', 'libkern',
                        'sys/_types', 'sys/_pthread', 'sys/_types.h', 'sys/appleapiopts.h'))
SOURCE_REPOSITORIES = ('', 'src/external/darlingserver', 'src/external/bootstrap_cmds',
                       'src/external/xnu', 'src/external/libpthread')
INITIAL_MACHO_SOURCE_ROOTS = ('src/startup/mldr', 'tools/upstream-sudo/initial-macho')
CMAKE_REPOSITORIES = ('', 'src/external/darlingserver', 'src/external/bootstrap_cmds')
ADAPTER_INCLUDE_LINK = 'readonly-adapter-include/darling/emulation'
ADAPTER_SOURCE_INCLUDE = 'src/external/xnu/darling/src/libsystem_kernel/emulation/include'
ENVIRONMENT = {'PATH': '/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin',
               'LC_ALL': 'C', 'LANG': 'C', 'TZ': 'UTC'}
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
NATIVE_FIXTURE_WRAP_FLAGS = ['-Wl,--wrap=free'] + [
    '-Wl,--wrap=' + symbol for symbol in SUBMISSION_SYMBOLS.values()]
NATIVE_SUBMISSION_SOURCES = tuple('src/external/darlingserver/src/' + name + '.cpp'
    for name in ('process', 'thread', 'call', 'message', 'server')) + tuple(
    'src/external/darlingserver/internal-include/darlingserver/' + name + '.hpp'
    for name in ('process', 'thread', 'blocking-work', 'call', 'message')) + (
    'src/external/darlingserver/tests/host/retained-image-memory-fixture.hpp',
    'tools/upstream-sudo/initial-macho/native-submission-observer.cpp',
    'tools/upstream-sudo/initial-macho/native-submission-observer.hpp')


def require(value, message):
    if not value:
        raise RuntimeError(message)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode('ascii')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def regular(path, maximum=MAX_FILE):
    info = path.stat()
    require(stat.S_ISREG(info.st_mode) and 0 <= info.st_size <= maximum, 'invalid bounded file: ' + str(path))
    raw = path.read_bytes()
    require(len(raw) == info.st_size and path.stat().st_mtime_ns == info.st_mtime_ns,
            'file changed during observation: ' + str(path))
    return {'bytes': len(raw), 'sha256': digest(raw)}


def run(arguments, cwd=None, timeout=60):
    result = subprocess.run([str(item) for item in arguments], cwd=cwd, env=ENVIRONMENT,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout, check=True)
    return result.stdout


def git(checkout, *arguments):
    return run(['git', '-C', checkout, *arguments]).decode('utf-8').strip()


def source_inventory(checkout, *, initial_macho=False):
    """Conservative closure: entire native component/header/build-tool trees."""
    files = {}
    repositories = {}
    for relative in SOURCE_REPOSITORIES:
        repository = checkout / relative
        require(repository.is_dir(), 'missing materialized source: ' + str(repository))
        if relative in CMAKE_REPOSITORIES:
            require((repository / 'CMakeLists.txt').is_file(), 'missing CMake source: ' + str(repository))
        require(Path(git(repository, 'rev-parse', '--show-toplevel')).resolve() == repository.resolve(),
                'component is not its own materialized repository: ' + str(repository))
        require(git(repository, 'status', '--porcelain', '--untracked-files=no') == '',
                'tracked source is dirty: ' + str(repository))
        commit = git(repository, 'rev-parse', 'HEAD')
        tree = git(repository, 'rev-parse', 'HEAD^{tree}')
        if relative:
            recorded = git(checkout, 'ls-tree', 'HEAD', '--', relative).split()
            require(len(recorded) == 4 and recorded[:2] == ['160000', 'commit'] and recorded[2] == commit,
                    'submodule does not equal its root gitlink: ' + relative)
        repositories[relative or '.'] = {'commit': commit, 'tree': tree}
        roots = SOURCE_ROOTS + (INITIAL_MACHO_SOURCE_ROOTS if initial_macho else ())
        arguments = ['ls-files', '-z', '--'] + (list(roots) if not relative else [])
        names = run(['git', '-C', repository, *arguments]).decode('utf-8').split('\0')
        for name in names:
            if not name:
                continue
            path = repository / name
            key = str(path.relative_to(checkout))
            if path.is_symlink():
                target = os.readlink(path)
                files[key] = {'kind': 'symlink', 'target': target, 'sha256': digest(target.encode('utf-8'))}
            else:
                files[key] = {'kind': 'file', **regular(path)}
    require(any(name.endswith('/server_startup_test.cpp') for name in files), 'fixture is not tracked')
    return {'repositories': repositories, 'files': files}


def tool_inventory():
    result = {}
    for name in ('cmake', 'clang', 'clang++', 'make', 'bison', 'flex', 'python3', 'strip', 'ldd', 'ar', 'ld', 'git'):
        found = shutil.which(name, path=ENVIRONMENT['PATH'])
        require(found is not None, 'missing native build dependency: ' + name)
        resolved = Path(found).resolve(strict=True)
        result[name] = {'path': found, 'resolved_path': str(resolved), **regular(resolved),
                        'version': run([found, '--version'], timeout=20).decode('utf-8').splitlines()[0]}
    return result


def compile_equivalence(checkout, build, *, initial_macho=False, shared_objects=False):
    """Require identical compiler inputs/options for every shared Server TU.

    Compare generated commands before compiling. Only object/dependency output
    destinations differ; definitions, include order, compiler, language mode and
    all other options must match exactly. No compiler or target is run here.
    """
    path = build / 'compile_commands.json'
    raw = path.read_bytes()
    require(0 < len(raw) <= MAX_INVENTORY, 'native compile command inventory is unbounded')
    entries = json.loads(raw)
    require(isinstance(entries, list), 'native compile commands are not a list')
    commands = {'darlingserver': {}, 'server-startup-test': {}}
    if initial_macho:
        commands['initial-macho-test'] = {}
    if shared_objects:
        commands['server_common'] = {}
    outputs = {}
    output_options = ('-o', '-MF', '-MT', '-MQ')
    for row in entries:
        require(isinstance(row, dict) and isinstance(row.get('directory'), str) and
                isinstance(row.get('file'), str), 'invalid native compile command entry')
        directory = Path(row['directory'])
        require(directory.is_absolute(), 'relative native compile working directory')
        arguments = row.get('arguments')
        if arguments is None:
            require(isinstance(row.get('command'), str), 'native compile command is absent')
            arguments = shlex.split(row['command'])
        require(isinstance(arguments, list) and arguments and
                all(isinstance(word, str) and word for word in arguments),
                'invalid native compiler arguments')
        require(arguments.count('-o') == 1 and arguments.index('-o') + 1 < len(arguments),
                'native object destination is absent or ambiguous')
        output = Path(arguments[arguments.index('-o') + 1])
        output = (directory / output).resolve()
        owners = [name for name in commands
                  if any(output.parts[index:index + 2] == ('CMakeFiles', name + '.dir')
                         for index in range(len(output.parts) - 1))]
        if not owners:
            continue
        require(len(owners) == 1 and output.is_relative_to(build), 'native target object escapes build')
        target = owners[0]
        source = (directory / row['file']).resolve()
        relative_source = str(source.relative_to(checkout)) if source.is_relative_to(checkout) else ''
        c_source = relative_source == 'src/external/darlingserver/rpc/rpc-ring-memory.c'
        require(source.is_relative_to(checkout) and (source.suffix == '.cpp' or c_source),
                'unexpected native Server translation unit')
        require(arguments.count('-c') == 1 and arguments.index('-c') + 1 < len(arguments) and
                Path(arguments[arguments.index('-c') + 1]).is_absolute() and
                Path(arguments[arguments.index('-c') + 1]).resolve() == source,
                'native Server compiler source differs from its entry')
        require(Path(arguments[0]).is_absolute() and not any(word.startswith('@') for word in arguments),
                'native Server compiler or response file cannot be compared directly')
        normalized = []
        index = 0
        while index < len(arguments):
            word = arguments[index]
            if word in output_options:
                require(index + 1 < len(arguments), 'native compiler output argument is missing')
                normalized.extend((word, '<output-destination>'))
                index += 2
                continue
            # Distinct target working directories must not make identical
            # relative include spellings resolve to different input trees.
            if word in ('-I', '-isystem', '-iquote', '-idirafter', '-include', '-imacros'):
                require(index + 1 < len(arguments) and Path(arguments[index + 1]).is_absolute(),
                        'relative native compiler include input cannot be compared')
            elif word.startswith('-I') and len(word) > 2:
                require(Path(word[2:]).is_absolute(), 'relative native compiler include input cannot be compared')
            normalized.append(word)
            index += 1
        key = str(source.relative_to(checkout))
        require(key not in commands[target], 'duplicate native Server compile command: ' + key)
        commands[target][key] = normalized
        outputs[target, key] = output
    production, fixture = commands['darlingserver'], commands['server-startup-test']
    server = 'src/external/darlingserver/'
    main, test = server + 'src/darlingserver.cpp', server + 'tests/host/server_startup_test.cpp'
    if shared_objects:
        # Verify the actual Makefile link inputs, both before and after building.
        # Each program owns one entry point and uses the same object set once.
        common = commands.pop('server_common')
        objects = {outputs['server_common', key] for key in common}
        require(common and len(objects) == len(common), 'shared Server object missing or duplicated')
        require(set(production) == {main}, 'unexpected production entry point')
        def options(args):
            index = args.index('-c') + 1
            return args[:index] + args[index + 1:]
        for key, args in common.items():
            if key == server + 'rpc/rpc-ring-memory.c':
                # C and C++ use distinct compilers and language standards, while
                # their definitions, include order and other options must agree.
                def common_options(words):
                    return [word for word in options(words)[1:] if not word.startswith('-std=')]
                require(common_options(args) == common_options(production[main]),
                        'shared Server options differ: ' + key)
            else:
                require(options(args) == options(production[main]), 'shared Server options differ: ' + key)
        for name, units in commands.items():
            require(len(units) == 1 and not set(units).intersection(common), 'unexpected private Server sources')
            cwd = build / server if name == 'darlingserver' else build
            link = cwd / 'CMakeFiles' / (name + '.dir') / 'link.txt'
            words = shlex.split(link.read_text())
            linked = [(cwd / word).resolve() for word in words if word.endswith('.o')]
            expected = objects | {outputs[name, next(iter(units))]}
            require(len(linked) == len(expected) and set(linked) == expected and
                    not any(word.startswith('@') for word in words),
                    'Server link object set differs: ' + name)
            units.update(common)
    require(set(production) - set(fixture) == {main} and set(fixture) - set(production) == {test},
            'native Server and fixture source membership differs beyond their entry points')
    shared = sorted(set(production) & set(fixture))
    require(shared, 'no shared native Server compile commands')
    for source in shared:
        require(production[source] == fixture[source],
                'native Server compiler options differ for ' + source + ': ' +
                json.dumps({'production': production[source], 'fixture': fixture[source]}, sort_keys=True))
    result = {'shared_sources': len(shared), 'production_sources': len(production),
              'fixture_sources': len(fixture), 'compile_commands': {'bytes': len(raw), 'sha256': digest(raw)}}
    if initial_macho:
        initial = commands['initial-macho-test']
        entry = 'tools/upstream-sudo/initial-macho/initial_macho_test.cpp'
        require(set(production) - set(initial) == {main} and set(initial) - set(production) == {entry},
                'initial Mach-O fixture source membership differs beyond its entry point')
        require(sorted(set(production) & set(initial)) == shared,
                'initial Mach-O fixture does not share the complete Server source set')
        for source in shared:
            require(production[source] == initial[source],
                    'initial Mach-O fixture compiler options differ for ' + source)
        result['initial_fixture_sources'] = len(initial)
    return result


# Only group ordinary path characters. Escapes and Make syntax still go
# through the same checks, including when embedded in a long filename.
_MAKE_PATH_RUN = re.compile(r'[A-Za-z0-9_./+-]+')


def make_dependencies(raw):
    """Read the literal Make rules emitted by native compilers and linkers.

    Targets (including empty -MP/linker rules) are not prerequisites. This is
    deliberately not a Make evaluator: variables, recipes, order-only rules and
    unsupported syntax are refused rather than dropped or executed.
    """
    raw = raw.replace('\r\n', '\n')
    require(not re.search(r'[\x00-\x08\x0b-\x1f\x7f]', raw), 'unsupported Make dependency control character')
    if not raw.endswith('\n'):
        raw += '\n'
    dependencies, words, word = [], [], []
    targets = None
    rules = 0

    def finish_word():
        if word:
            words.append(''.join(word))
            word.clear()

    index = 0
    while index < len(raw):
        character = raw[index]
        if character == '\\':
            end = index
            while end < len(raw) and raw[end] == '\\':
                end += 1
            count = end - index
            following = raw[end] if end < len(raw) else ''
            if following in (' ', '\t', '#', ':', '\n'):
                word.extend('\\' * (count // 2))
                if count % 2:
                    if following == '\n':
                        finish_word()
                    else:
                        word.append(following)
                    index = end + 1
                    continue
            else:
                # Backslashes before ordinary filename characters are literal
                # in Make; shell tokenization would incorrectly remove them.
                word.extend('\\' * count)
            index = end
            continue
        if character == '$':
            require(raw[index:index + 2] == '$$', 'Make dependency variables are unsupported')
            word.append('$')
            index += 2
            continue
        require(character not in (';', '|', '='), 'unsupported Make dependency recipe or rule operator')
        if character == '#':
            index = raw.index('\n', index)
            continue
        if character in (' ', '\t'):
            require(character != '\t' or targets is not None or words or word,
                    'Make dependency recipes are unsupported')
            finish_word()
        elif character == ':':
            finish_word()
            require(targets is None and words, 'invalid or unsupported Make dependency rule separator')
            targets, words = words, []
        elif character == '\n':
            finish_word()
            if targets is not None or words:
                require(targets, 'Make dependency rule has no target separator')
                dependencies.extend(words)
                rules += 1
            targets, words = None, []
        else:
            literal = _MAKE_PATH_RUN.match(raw, index)
            if literal:
                word.append(literal[0])
                index = literal.end()
                continue
            word.append(character)
        index += 1
    require(targets is None and not words and not word, 'unterminated Make dependency continuation')
    require(rules > 0, 'Make dependency file contains no rules')
    return dependencies


def native_deallocation_link(checkout, build, production, fixture):
    """Bind the test observer to the actual native teardown call sites.

    Inspect only our source-built Linux ELF glue, never guest or Apple binaries.
    GNU ld wraps undefined references, so a wrapper symbol or link option alone
    cannot prove the final Task/Thread deallocations actually reach it:
    https://sourceware.org/binutils/docs/ld/Options.html#index-_002d_002dwrap_003dsymbol
    The guest's exact-allocation controls separately establish runtime behavior.
    """
    found = shutil.which('objdump', path=ENVIRONMENT['PATH'])
    require(found is not None, 'native deallocation inspection requires binutils objdump')
    resolved = Path(found).resolve(strict=True)
    tool = {'path': found, 'resolved_path': str(resolved), **regular(resolved),
            'version': run([found, '--version'], timeout=20).decode('utf-8').splitlines()[0]}
    binaries = {'production': regular(production), 'fixture': regular(fixture)}
    inspections, calls, links, objects = {}, {}, {}, {}
    for label, path in (
            ('production', build / 'src/external/darlingserver/CMakeFiles/darlingserver.dir/link.txt'),
            ('fixture', build / 'CMakeFiles/initial-macho-test.dir/link.txt')):
        links[label] = regular(path, MAX_INVENTORY)
        arguments = shlex.split(path.read_text())
        wrappers = [word for word in arguments if '--wrap' in word]
        require(wrappers == (NATIVE_FIXTURE_WRAP_FLAGS if label == 'fixture' else []),
                'native deallocation wrapper escaped its exact fixture link')

    entries = json.loads((build / 'compile_commands.json').read_bytes())
    for name in ('task', 'thread'):
        source = checkout / ('src/external/darlingserver/duct-tape/src/' + name + '.c')
        rows = [row for row in entries if (Path(row['directory']) / row['file']).resolve() == source.resolve()]
        require(len(rows) == 1, 'native deallocation object is absent or ambiguous: ' + name)
        row = rows[0]
        arguments = row.get('arguments') or shlex.split(row['command'])
        require(arguments.count('-o') == 1 and arguments.index('-o') + 1 < len(arguments),
                'native deallocation object destination is absent: ' + name)
        path = (Path(row['directory']) / arguments[arguments.index('-o') + 1]).resolve()
        require(path.is_relative_to(build) and path.suffix == '.o',
                'native deallocation object escapes its build: ' + name)
        raw = run([found, '--reloc', '--wide', path])
        require(0 < len(raw) <= 1024 * 1024, 'native deallocation relocations exceed their bound')
        relocations = re.findall(r'^\s*[0-9a-fA-F]+\s+R_[A-Z0-9_]+\s+free(?:[+-]0x[0-9a-fA-F]+)?\s*$',
                                 raw.decode('ascii'), re.MULTILINE)
        require(relocations, 'native allocation teardown has no external free relocation: ' + name)
        objects[name] = {'path': str(path.relative_to(build)), **regular(path),
                         'free_relocations': len(relocations)}
        inspections[name + '-relocations'] = {'bytes': len(raw), 'sha256': digest(raw)}

    def targets(binary, symbol, label):
        raw = run([found, '--disassemble=' + symbol, '--no-show-raw-insn', '--dwarf=no-follow-links', binary])
        require(0 < len(raw) <= 128 * 1024, 'native teardown inspection exceeds its bound')
        text = raw.decode('ascii')
        require(len(re.findall(r'^[0-9a-fA-F]+ <' + re.escape(symbol) + r'>:$', text, re.MULTILINE)) == 1,
                'exact native teardown symbol is absent: ' + symbol)
        direct = sorted(set(re.findall(r'\b(?:callq?|jmpq?)\s+[0-9a-fA-F]+\s+<([^>]+)>', text)))
        # Branches within the same function are control flow, not another call.
        direct = [target for target in direct if not target.startswith(symbol + '+')]
        inspections[label] = {'bytes': len(raw), 'sha256': digest(raw)}
        return direct

    def is_free(symbol):
        return symbol.split('@', 1)[0] == 'free'

    for label, binary in (('production', production), ('fixture', fixture)):
        calls[label] = {}
        for symbol in ('dtape_task_destroy', 'dtape_thread_destroy'):
            direct = targets(binary, symbol, label + '-' + symbol)
            require(('__wrap_free' in direct and not any(is_free(target) for target in direct))
                    if label == 'fixture' else
                    (any(is_free(target) for target in direct) and '__wrap_free' not in direct),
                    'native teardown does not use its required allocator route: ' + label + '/' + symbol)
            calls[label][symbol] = direct
    forwarder = targets(fixture, '__wrap_free', 'fixture-forwarder')
    require(any(is_free(target) for target in forwarder) and '__wrap_free' not in forwarder,
            'native deallocation observer does not forward to the real allocator')
    calls['forwarder'] = forwarder
    require(binaries == {'production': regular(production), 'fixture': regular(fixture)},
            'native executable changed during deallocation-link inspection')
    return {'format': 1, 'mechanism': 'gnu-ld-wrap-free', 'tool': tool,
            'binaries': binaries, 'link_commands': links, 'objects': objects,
            'calls': calls, 'inspections': inspections}


def native_submission_link(checkout, build, production, fixture, *, shared_objects):
    """Bind fixture interposition to actual Process, RPC and transport objects.

    Only our source-built Linux ELF objects/executables are inspected. Each
    caller must have an undefined object relocation and its final direct call
    must reach the wrapper only in the fixture. Every wrapper must in turn
    call the real function. This proves the link route, not callback execution.
    """
    found = shutil.which('objdump', path=ENVIRONMENT['PATH'])
    require(found is not None, 'native submission inspection requires binutils objdump')
    resolved = Path(found).resolve(strict=True)
    tool = {'path': found, 'resolved_path': str(resolved), **regular(resolved),
            'version': run([found, '--version'], timeout=20).decode('utf-8').splitlines()[0]}
    binaries = {'production': regular(production), 'fixture': regular(fixture)}
    sources = {name: regular(checkout / name) for name in NATIVE_SUBMISSION_SOURCES}
    links, objects, calls, inspections = {}, {}, {}, {}
    object_definitions, reply_entry_routes = {}, {}
    for label, path in (
            ('production', build / 'src/external/darlingserver/CMakeFiles/darlingserver.dir/link.txt'),
            ('fixture', build / 'CMakeFiles/initial-macho-test.dir/link.txt')):
        links[label] = regular(path, MAX_INVENTORY)
        arguments = shlex.split(path.read_text())
        require([word for word in arguments if '--wrap' in word] ==
                (NATIVE_FIXTURE_WRAP_FLAGS if label == 'fixture' else []),
                'native submission wrapper escaped its exact fixture link')
        observer_inputs = [word for word in arguments if 'initial_macho_submission_observer' in word]
        require((len(observer_inputs) == 1) if label == 'fixture' else not observer_inputs,
                'native submission observer escaped its exact fixture target')
    entries = json.loads((build / 'compile_commands.json').read_bytes())

    def inspect(arguments, label, maximum):
        raw = run([found, *arguments])
        require(0 < len(raw) <= maximum, 'native submission inspection exceeds its bound: ' + label)
        inspections[label] = {'bytes': len(raw), 'sha256': digest(raw)}
        return raw.decode('ascii')

    def object_for(source, target, *, exclusive=False):
        candidates = []
        for row in entries:
            arguments = row.get('arguments') or shlex.split(row['command'])
            require(arguments.count('-o') == 1 and arguments.index('-o') + 1 < len(arguments),
                    'native submission object destination is absent')
            path = (Path(row['directory']) / arguments[arguments.index('-o') + 1]).resolve()
            if any(path.parts[index:index + 2] == ('CMakeFiles', target + '.dir')
                   for index in range(len(path.parts) - 1)):
                matches = (Path(row['directory']) / row['file']).resolve() == source.resolve()
                require(matches or not exclusive, 'unexpected native submission observer source')
                if matches:
                    candidates.append(path)
        require(len(candidates) == 1 and candidates[0].is_relative_to(build) and
                candidates[0].suffix == '.o', 'native submission object absent or ambiguous: ' + target + '/' + source.name)
        return candidates[0]

    def object_proof(path, label, required_relocations, required_definitions):
        before = regular(path)
        text = inspect(['--reloc', '--wide', path], label + '-relocations', 8 * 1024 * 1024)
        relocations = {}
        for symbol in required_relocations:
            matches = re.findall(r'^\s*[0-9a-fA-F]+\s+R_[A-Z0-9_]+\s+' + re.escape(symbol) +
                                 r'(?:[+-]0x[0-9a-fA-F]+)?\s*$', text, re.MULTILINE)
            require(matches, 'native submission external relocation absent: ' + label + '/' + symbol)
            relocations[symbol] = len(matches)
        symbols = inspect(['--syms', '--wide', path], label + '-symbols', 8 * 1024 * 1024)
        defined = [line.split()[-1] for line in symbols.splitlines()
                   if line.split() and '*UND*' not in line]
        object_definitions[label] = defined
        definitions = []
        for symbol in required_definitions:
            require(defined.count(symbol) == 1,
                    'native submission definition absent or ambiguous: ' + label + '/' + symbol)
            definitions.append(symbol)
        require(before == regular(path), 'native submission object changed during inspection')
        objects[label] = {'path': str(path.relative_to(build)), **before,
                          'relocations': relocations, 'definitions': definitions}

    begin = SUBMISSION_CALLERS['capture'][1]
    definitions = {'process': [begin],
                   'thread': [SUBMISSION_SYMBOLS['submission'], SUBMISSION_SYMBOLS['reply_entry']],
                   'call': [SUBMISSION_SYMBOLS['request'], EXEC_CHECKIN_SYMBOL, EXEC_STARTUP_SYMBOL],
                   'server': [SUBMISSION_CALLERS['request'][1]],
                   'message': [SUBMISSION_CALLERS['reply'][1]]}
    relocations = {'process': [SUBMISSION_SYMBOLS['submission']], 'thread': [],
                   'call': [begin, SUBMISSION_SYMBOLS['reply_entry']],
                   'server': [SUBMISSION_SYMBOLS['request']],
                   'message': [SUBMISSION_SYMBOLS['reply']]}
    for label, target in (('production', 'darlingserver'), ('fixture', 'initial-macho-test')):
        for name in ('process', 'thread', 'call', 'message', 'server'):
            source = checkout / ('src/external/darlingserver/src/' + name + '.cpp')
            owner = 'server_common' if shared_objects else target
            object_proof(object_for(source, owner), label + '-' + name,
                         relocations[name], definitions[name])
    observer_source = checkout / 'tools/upstream-sudo/initial-macho/native-submission-observer.cpp'
    object_proof(object_for(observer_source, 'initial_macho_submission_observer', exclusive=True), 'observer',
                 ['__real_' + value for value in SUBMISSION_SYMBOLS.values()],
                 ['__wrap_' + value for value in SUBMISSION_SYMBOLS.values()])

    def targets(binary, symbol, label):
        text = inspect(['--disassemble=' + symbol, '--no-show-raw-insn', '--dwarf=no-follow-links', binary],
                       label, 512 * 1024)
        require(len(re.findall(r'^[0-9a-fA-F]+ <' + re.escape(symbol) + r'>:$', text, re.MULTILINE)) == 1,
                'exact native submission symbol is absent: ' + symbol)
        direct = sorted(set(re.findall(r'\b(?:callq?|jmpq?)\s+[0-9a-fA-F]+\s+<([^>]+)>', text)))
        return [target for target in direct if not target.startswith(symbol + '+')]

    def reaches(targets, symbol):
        return any(value.split('@', 1)[0] == symbol for value in targets)

    for label, binary in (('production', production), ('fixture', fixture)):
        calls[label] = {}
        symbols = inspect(['--syms', '--wide', binary], label + '-symbols', 16 * 1024 * 1024)
        names = {line.split()[-1] for line in symbols.splitlines() if line.split() and '*UND*' not in line}
        for symbol in SUBMISSION_SYMBOLS.values():
            require(('__wrap_' + symbol in names) == (label == 'fixture'),
                    'native submission wrapper definition escaped its fixture executable')
        for name, (_, caller, called) in SUBMISSION_CALLERS.items():
            symbol = SUBMISSION_SYMBOLS[called]
            direct = targets(binary, caller, label + '-' + name)
            expected, excluded = ('__wrap_' + symbol, symbol) if label == 'fixture' else (symbol, '__wrap_' + symbol)
            require(reaches(direct, expected) and not reaches(direct, excluded),
                    'native submission caller does not use its required route: ' + label + '/' + name)
            calls[label][name] = {'symbol': caller, 'targets': direct}
        direct = targets(binary, EXEC_CHECKIN_SYMBOL, label + '-dispatch')
        require(reaches(direct, begin), 'native ExecCheckin does not dispatch actual replacement capture')
        calls[label]['dispatch'] = {'symbol': EXEC_CHECKIN_SYMBOL, 'targets': direct}
        # The generated ExecStartup reply may be inlined into processCall or
        # retain this one exact member body. Bind either real compiled route;
        # an arbitrary named bridge cannot stand in for the generated caller.
        symbol = SUBMISSION_SYMBOLS['reply_entry']
        expected, excluded = ('__wrap_' + symbol, symbol) if label == 'fixture' else (symbol, '__wrap_' + symbol)
        direct = targets(binary, EXEC_STARTUP_SYMBOL, label + '-reply-entry-dispatch')
        require(not reaches(direct, excluded), 'native reply entry dispatch uses the wrong destination: ' + label)
        route = {'dispatch': {'symbol': EXEC_STARTUP_SYMBOL, 'targets': direct}, 'outlined': None}
        if reaches(direct, EXEC_STARTUP_REPLY_SYMBOL):
            require(object_definitions[label + '-call'].count(EXEC_STARTUP_REPLY_SYMBOL) == 1,
                    'native generated reply body is not defined in the actual Call object: ' + label)
            objects[label + '-call']['definitions'].append(EXEC_STARTUP_REPLY_SYMBOL)
            outlined = targets(binary, EXEC_STARTUP_REPLY_SYMBOL, label + '-reply-entry-outlined')
            require(reaches(outlined, expected) and not reaches(outlined, excluded) and
                    not reaches(outlined, EXEC_STARTUP_REPLY_SYMBOL),
                    'native generated reply body does not use its required route: ' + label)
            route['outlined'] = {'symbol': EXEC_STARTUP_REPLY_SYMBOL, 'targets': outlined}
        require(reaches(direct, expected) or route['outlined'] is not None,
                'native reply entry dispatch has no exact generated route: ' + label)
        # Validate against every inspected edge above, then retain only the
        # three proof-relevant destinations. Complete disassembly hashes and
        # sizes remain bound by inspections; unrelated generated-code calls
        # cannot inflate the 64 KiB retained proof. Canonical bases preserve
        # the same @ suffix semantics used by reaches().
        relevant = {symbol, '__wrap_' + symbol, EXEC_STARTUP_REPLY_SYMBOL}
        for row in (route['dispatch'], route['outlined']):
            if row is not None:
                row['targets'] = sorted({target.split('@', 1)[0] for target in row['targets']
                                         if target.split('@', 1)[0] in relevant})
        reply_entry_routes[label] = route
    calls['forwarders'] = {}
    for name, symbol in SUBMISSION_SYMBOLS.items():
        direct = targets(fixture, '__wrap_' + symbol, 'forwarder-' + name)
        require(reaches(direct, symbol) and not reaches(direct, '__wrap_' + symbol),
                'native submission observer does not forward to its real function: ' + name)
        calls['forwarders'][name] = {'symbol': '__wrap_' + symbol, 'targets': direct}
    require(binaries == {'production': regular(production), 'fixture': regular(fixture)} and
            sources == {name: regular(checkout / name) for name in NATIVE_SUBMISSION_SOURCES},
            'native submission source or executable changed during inspection')
    return {'format': 3 if shared_objects else 2, 'mechanism': 'gnu-ld-wrap-submission-rpc', 'wrapped_symbols': SUBMISSION_SYMBOLS,
            'tool': tool, 'binaries': binaries, 'link_commands': links, 'sources': sources,
            'objects': objects, 'calls': calls, 'reply_entry_routes': reply_entry_routes, 'inspections': inspections}


def dependency_directory(depfile, build):
    """CMake invokes a target's compiler/linker from its binary directory."""
    parts = depfile.relative_to(build).parts
    owners = [index for index in range(len(parts) - 1)
              if parts[index] == 'CMakeFiles' and parts[index + 1].endswith('.dir')]
    require(len(owners) <= 1, 'ambiguous CMake dependency working directory')
    if owners:
        return build.joinpath(*parts[:owners[0]])
    require(depfile.parent == build, 'unknown dependency working directory')
    return build


def dependency_inventory(checkout, build, sources):
    dependencies, generated, system = {}, {}, {}
    depfiles = sorted(build.rglob('*.d'))
    require(depfiles, 'native compiler dependency files are absent')
    for depfile in depfiles:
        try:
            depfile_metadata = regular(depfile, MAX_INVENTORY)
            for name in make_dependencies(depfile.read_text(encoding='utf-8')):
                path = Path(name)
                if not path.is_absolute():
                    # Native MIG custom commands emit absolute prerequisites
                    # outside target .dir folders. They need no guessed cwd;
                    # resolve one only when a relative input actually needs it.
                    path = dependency_directory(depfile, build) / path
                require(path.exists(), 'missing compiler/linker dependency: ' + str(path))
                resolved = path.resolve(strict=True)
                if path.is_relative_to(checkout):
                    # The original SDK links must still resolve to pinned files.
                    require(resolved.is_relative_to(checkout), 'project compiler dependency escapes checkout')
                    key = str(resolved.relative_to(checkout))
                    require(key in sources['files'] and sources['files'][key]['kind'] == 'file',
                            'compiler input outside bound source closure: ' + key)
                    dependencies[key] = sources['files'][key]
                elif path.is_relative_to(build):
                    # Linker records also consume real objects/static archives.
                    if resolved.is_relative_to(build):
                        key = str(resolved.relative_to(build))
                        require(len(key) <= 4096 and re.fullmatch('[A-Za-z0-9_./+-]+', key),
                                'unsupported generated dependency path: ' + key)
                        generated[key] = regular(resolved)
                    else:
                        # The unchanged XNU source uses darling/emulation/...;
                        # CMake supplies exactly this include-name mapping. It
                        # consumes pinned project bytes, not generated headers.
                        link = build / ADAPTER_INCLUDE_LINK
                        target = checkout / ADAPTER_SOURCE_INCLUDE
                        require(path.is_relative_to(link) and link.is_symlink() and
                                link.resolve(strict=True) == target.resolve(strict=True) and
                                '..' not in path.relative_to(link).parts and
                                resolved == (target / path.relative_to(link)).resolve(strict=True) and
                                resolved.is_relative_to(checkout),
                                'generated compiler dependency escapes build or approved adapter mapping')
                        key = str(resolved.relative_to(checkout))
                        require(key in sources['files'] and sources['files'][key]['kind'] == 'file',
                                'adapter input outside bound source closure: ' + key)
                        dependencies[key] = sources['files'][key]
                else:
                    key = str(resolved)
                    require(len(key) <= 4096 and not re.search(r'\s|:|[\x00-\x1f]', key),
                            'unsupported system dependency path: ' + key)
                    system[key] = {'resolved_path': key, **regular(resolved)}
            key = str(depfile.relative_to(build))
            require(len(key) <= 4096 and re.fullmatch('[A-Za-z0-9_./+-]+', key),
                    'unsupported dependency record path: ' + key)
            require(depfile_metadata == regular(depfile, MAX_INVENTORY), 'dependency file changed during parsing')
            generated[key] = depfile_metadata
        except (OSError, RuntimeError, ValueError) as error:
            raise RuntimeError('dependency file ' + str(depfile) + ': ' + str(error)) from error
    for pattern in ('CMakeCache.txt', 'compile_commands.json', 'server-startup-targets.json',
                    'native-deallocation-link.json', 'native-submission-link.json',
                    '**/link.txt', '**/flags.make', '**/build.make', '**/DependInfo.cmake',
                    'build-mig', 'src/startup/rtsig.h', 'src/include/darling-config.h',
                    'src/external/darlingserver/src/rpc.c', 'src/external/darlingserver/include/darlingserver/rpc.h',
                    'src/external/darlingserver/internal-include/darlingserver/rpc.internal.h'):
        for path in sorted(build.glob(pattern)):
            generated[str(path.relative_to(build))] = regular(path)
    require(any(name.endswith('src/server.cpp') for name in dependencies), 'actual Server TU not compiled')
    require(any(name.endswith('src/process.cpp') for name in dependencies), 'actual Process TU not compiled')
    require(any(name.endswith('src/thread.cpp') for name in dependencies), 'actual Thread TU not compiled')
    require(any('/duct-tape/' in name for name in dependencies), 'actual duct-tape not compiled')
    return {'compiled_project_inputs': dependencies, 'generated_inputs': generated, 'system_inputs': system}


def runtime_inventory(executables):
    libraries, inventories = {}, {}
    for name, path in executables.items():
        raw = run(['ldd', path], timeout=20)
        inventories[name] = digest(raw)
        for line in raw.decode('ascii').splitlines():
            words = line.split()
            if not words or words[0].startswith('linux-vdso.'):
                continue
            spelling = words[2] if len(words) >= 3 and words[1] == '=>' else words[0]
            require(spelling.startswith('/') and 'not found' not in line, 'unresolved runtime dependency')
            path = Path(spelling).resolve(strict=True)
            info = path.stat()
            require(info.st_uid == 0 and not info.st_mode & 0o022, 'unprotected native runtime library')
            entry = {'source_path': str(path), **regular(path, MAX_BINARY)}
            key = Path(spelling).name
            require(re.fullmatch(r'[A-Za-z0-9_.+-]+', key), 'invalid runtime library name')
            require(key not in libraries or libraries[key] == entry, 'conflicting native runtime libraries')
            libraries[key] = entry
    require(len(libraries) <= 32 and sum(value['bytes'] for value in libraries.values()) <= 128 * 1024**2,
            'native runtime closure exceeds existing VM bound')
    return {'format': FORMAT, 'libraries': libraries, 'ldd_output_sha256': inventories}


def write(path, value, maximum=MAX_INVENTORY):
    raw = encoded(value)
    require(len(raw) <= maximum, 'receipt exceeds bound: ' + path.name)
    with path.open('xb') as output:
        output.write(raw)
    return {'bytes': len(raw), 'sha256': digest(raw)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkout', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--jobs', type=int, default=min(os.cpu_count() or 1, 4))
    parser.add_argument('--compiler-cache', type=Path)
    parser.add_argument('--initial-macho', action='store_true')
    parser.add_argument('--selected-fork', action='store_true')
    args = parser.parse_args()
    require(not args.selected_fork or args.initial_macho,
            'selected fork native fixture requires the initial Mach-O profile')
    checkout = args.checkout.resolve(strict=True)
    work, output = args.work.resolve(), args.output.resolve()
    require(0 < args.jobs <= 8, 'bounded parallelism is required')
    require(HERE == checkout / 'tools/upstream-sudo/server-startup', 'adapter must come from the bound checkout')
    require(all(not re.search(r'\s|:', str(path)) for path in (checkout, work, output)),
            'paths with whitespace or colons are unsupported')
    require(not work.exists() and not output.exists(), 'build and output directories must be fresh')
    sources = source_inventory(checkout, initial_macho=args.initial_macho)
    tools = tool_inventory()
    work.mkdir(parents=True, mode=0o700)
    output.mkdir(parents=True, mode=0o700)
    build = work / 'build'
    start = time.monotonic()
    configure = [tools['cmake']['path'], '-S', str(HERE), '-B', str(build), '-G', 'Unix Makefiles',
                 '-DDARLING_CHECKOUT=' + str(checkout), '-DCMAKE_C_COMPILER=' + tools['clang']['path'],
                 '-DCMAKE_CXX_COMPILER=' + tools['clang++']['path'], '-DCMAKE_BUILD_TYPE=Release',
                 '-DDSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION=OFF']
    commands = [configure, [tools['cmake']['path'], '--build', str(build), '--parallel', str(args.jobs),
                            '--target', 'server-startup-binaries']]
    if args.compiler_cache:
        cache = args.compiler_cache
        require(cache == work.parent.parent / 'ci-core-cache/ccache.conf' and
                cache.resolve(strict=True) == cache and cache.is_file() and cache.stat().st_uid == os.getuid() and
                not cache.stat().st_mode & 0o077, 'private same-job compiler cache required')
        configure.append('-DBURDETTIE_CI_CORE_CACHE=' + str(cache))
    if args.initial_macho:
        configure.append('-DDARLING_INITIAL_MACHO_FIXTURE=ON')
    if args.selected_fork:
        configure.append('-DDARLING_TEST_FORK_BIRTH=ON')
    with (work / 'configure.log').open('xb') as log:
        subprocess.run(configure, env=ENVIRONMENT, stdout=log, stderr=subprocess.STDOUT,
                       timeout=900, check=True)
    targets = json.loads((build / 'server-startup-targets.json').read_text())
    require(set(targets) == {'production', 'fixture', 'production_source_count'} |
            ({'initial_fixture'} if args.initial_macho else set()), 'native target summary differs')
    require(targets['production_source_count'] >= 30, 'production target source list is unexpectedly reduced')
    with (work / 'build.log').open('xb') as log:
        try:
            equivalence = compile_equivalence(checkout, build, initial_macho=args.initial_macho, shared_objects=True)
            require(equivalence['production_sources'] == targets['production_source_count'],
                    'native compile commands do not cover the complete production target')
        except (OSError, RuntimeError, ValueError) as error:
            log.write(('Native compiler command gate refused before build: ' + str(error) + '\n').encode('utf-8'))
            raise
        log.write(b'Shared native Server compiler commands verified: ' + encoded(equivalence))
        log.flush()
        subprocess.run(commands[1], env=ENVIRONMENT, stdout=log, stderr=subprocess.STDOUT,
                       timeout=900, check=True)
    require(equivalence == compile_equivalence(checkout, build, initial_macho=args.initial_macho, shared_objects=True),
            'native compiler commands changed during build')
    require(sources == source_inventory(checkout, initial_macho=args.initial_macho),
            'source changed during native build')
    binaries, packaged = {}, {}
    for key, name in (('production', 'darlingserver'), ('fixture', 'server-startup-test')):
        built = Path(targets[key])
        original = regular(built)
        destination = output / name
        shutil.copyfile(built, destination)
        destination.chmod(0o755)
        run([tools['strip']['path'], '--strip-debug', destination], timeout=60)
        require(destination.read_bytes()[:4] == b'\x7fELF', 'native output is not ELF')
        binaries[name] = {'built': original, 'packaged': regular(destination, MAX_BINARY)}
        packaged[name] = destination
    runtime = runtime_inventory(packaged)
    runtime_reference = write(output / 'runtime.json', runtime)
    initial = None
    if args.initial_macho:
        built = Path(targets['initial_fixture'])
        deallocation_link = native_deallocation_link(checkout, build, Path(targets['production']), built)
        submission_link = native_submission_link(checkout, build, Path(targets['production']), built,
                                                 shared_objects=True)
        original = regular(built)
        destination = output / 'initial-macho-test'
        shutil.copyfile(built, destination)
        destination.chmod(0o755)
        run([tools['strip']['path'], '--strip-debug', destination], timeout=60)
        require(destination.read_bytes()[:4] == b'\x7fELF', 'initial Mach-O fixture is not native ELF')
        initial_runtime = runtime_inventory({'initial-macho-test': destination})
        require(all(runtime['libraries'].get(name) == row
                    for name, row in initial_runtime['libraries'].items()),
                'initial Mach-O fixture requires libraries outside the bound native Server runtime')
        initial = {'fixture': {'built': original, 'packaged': regular(destination, MAX_BINARY)},
                   'runtime': initial_runtime, 'shared_sources': equivalence['shared_sources'],
                   'native_deallocation_link': deallocation_link, 'native_submission_link': submission_link}
        # A bounded, complete projection survives the log-only hosted lane.
        # Its bytes are also bound in generated_inputs in the full inventory.
        write(build / 'native-deallocation-link.json', deallocation_link, 16 * 1024)
        write(build / 'native-submission-link.json', submission_link, 64 * 1024)
    inventory = {'format': FORMAT, 'sources': sources, 'tools': tools,
                 'configuration': {'commands': commands, 'target_summary': targets},
                 **dependency_inventory(checkout, build, sources), 'binaries': binaries,
                 'runtime': runtime}
    if initial is not None:
        # Linker dependencies can name only the enclosing static archive. Keep
        # the two inspected member identities alongside its normal inventory.
        for row in initial['native_deallocation_link']['objects'].values():
            metadata = {key: row[key] for key in ('bytes', 'sha256')}
            existing = inventory['generated_inputs'].get(row['path'], metadata)
            require(existing == metadata, 'inspected native teardown object changed during inventory')
            inventory['generated_inputs'][row['path']] = metadata
        for row in initial['native_submission_link']['objects'].values():
            metadata = {key: row[key] for key in ('bytes', 'sha256')}
            existing = inventory['generated_inputs'].get(row['path'], metadata)
            require(existing == metadata, 'inspected native submission object changed during inventory')
            inventory['generated_inputs'][row['path']] = metadata
        for name, metadata in initial['native_submission_link']['sources'].items():
            require(inventory['compiled_project_inputs'].get(name) == {'kind': 'file', **metadata} and
                    sources['files'].get(name) == {'kind': 'file', **metadata},
                    'native submission proof is not an exact compiled project input: ' + name)
        inventory['initial_macho'] = initial
    inventory_reference = write(output / 'build-inventory.json', inventory)
    receipt = {'format': FORMAT, 'kind': 'actual-native-server-build',
               'root_commit': sources['repositories']['.']['commit'],
               'server_commit': sources['repositories']['src/external/darlingserver']['commit'],
               'bootstrap_commit': sources['repositories']['src/external/bootstrap_cmds']['commit'],
               'source_digest': digest(encoded(sources)),
               'build_inventory': inventory_reference, 'runtime_manifest': runtime_reference,
               'binaries': binaries, 'source_files': len(sources['files']),
               'compiled_project_inputs': len(inventory['compiled_project_inputs']),
               'generated_inputs': len(inventory['generated_inputs']),
               'system_inputs': len(inventory['system_inputs']),
               'elapsed_seconds': round(time.monotonic() - start, 3),
               'production_sources': targets['production_source_count'],
               'stubs': False, 'runtime_executed': False, 'darwin_guest_qualified': False,
               'launchd_qualified': False}
    receipt_reference = write(output / 'build-receipt.json', receipt, 16 * 1024)
    if initial is not None:
        write(output / 'initial-macho-receipt.json', {
            'format': FORMAT, 'kind': 'actual-native-initial-macho-build',
            'root_commit': receipt['root_commit'], 'server_commit': receipt['server_commit'],
            'xnu_commit': sources['repositories']['src/external/xnu']['commit'],
            'fixture': initial['fixture'], 'server_build_receipt': receipt_reference,
            'build_inventory': inventory_reference, 'shared_sources': initial['shared_sources'],
            'native_only': True, 'macho_guest_executed': False}, 16 * 1024)
    print(json.dumps(receipt, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, subprocess.SubprocessError, ValueError) as error:
        print('Native Server build failed: ' + str(error), file=sys.stderr)
        raise SystemExit(1)
