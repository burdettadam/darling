#!/usr/bin/env python3
"""Link Darwin sudo probes and compare symbols with the unstripped CLI."""
import argparse
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile


PREFIXES = {'isolated': '/opt/sudo-upstream', 'system': '/usr'}
ENV_HOOKS = {'_getenv', '_putenv', '_setenv', '_unsetenv'}
MONITOR_CHANNEL = {'_send', '_recv', '_socketpair', '_fcntl', '_waitpid', '_sudo_ev_dispatch_v1'}
EVENT_PROBES = {
    'event-timers': {'_alarm', '_getitimer', '_setitimer', '_sigaction',
                     '_sudo_ev_loop_v1', '_sudo_ev_pending_v2'},
    'event-children': {'_waitpid', '_fork', '_raise'},
    'event-monitor': MONITOR_CHANNEL | {'_fork', '_execve', '__NSGetExecutablePath',
                                      '_setpgid', '_getpgid', '_killpg', '_sigwait', '_alarm'},
}
LIBC_EVENT_IMPORTS = {'___wait4', '_setitimer', '___sendto', '___recvfrom', '___kill'}
LIBC_PTY_IMPORTS = {'_open$NOCANCEL', '_close$NOCANCEL', '_stat$INODE64', '_ioctl'}
VISUDO_LIBC = {'_execlp', '_getchar', '_getprogname', '_puts', '_sigaction', '_strsignal'}
VISUDO_KERNEL = {'_chmod', '_rename', '_writev', '__exit'}
# Additional install-binaries targets in plugins/sudoers and logsrvd.
# Each unstripped program has its own entry points and provider set.
STAGE_PROGRAMS = {
    'cvtsudoers': ('bin', '_convert_sudoers_json', set()),
    'sudoreplay': ('bin', '_replay_session', {'libz'}),
    'sudo_logsrvd': ('sbin', '_logsrvd_conf_read', {'libz', 'libssl.48', 'libcrypto.46'}),
    'sudo_sendlog': ('sbin', '_client_message_completion', {'libz', 'libssl.48', 'libcrypto.46'}),
}
PTY_TERMIOS = {'_tcgetattr', '_tcsetattr', '_cfgetispeed', '_cfgetospeed', '_cfsetispeed', '_cfsetospeed'}


def symbols(path, flag):
    output = subprocess.check_output(['llvm-nm', '-j', flag, path], text=True, timeout=15)
    return set(output.splitlines())


def inspect(path, flag):
    output = subprocess.check_output(['llvm-objdump', '--macho', flag, path],
                                     text=True, timeout=15)
    return [line.strip() for line in output.splitlines()[1:]]


def direct_exports(rows):
    return {row.split()[1] for row in rows if re.fullmatch(r'0x[0-9a-fA-F]+\s+\S+', row)}


def dependencies(path):
    return {row.partition(' (')[0] for row in inspect(path, '--dylibs-used')}


def check_image(path, kind, namespace, description):
    headers = [set(row.split()) for row in inspect(path, '--private-header') if row.startswith('MH_MAGIC_64')]
    if (len(headers) != 1 or not {'X86_64', kind} <= headers[0] or
            headers[0] & {'FORCE_FLAT', 'TWOLEVEL'} != {namespace}):
        raise ValueError(f'expected {description} in {path}')


def provider_name(library):
    # llvm-objdump shortens libSystem.B and libncurses.5.4 to libSystem
    # and libncurses, but retains multi-digit versions such as libcrypto.46.
    return re.sub(r'(?:\.[A-Z0-9])+$', '', Path(library).stem)


def check_guest_libraries(root, direct, *, guest_shell=False, guest_startup=False):
    """Follow the staged guest load commands, including cycles and reexports."""
    manifest = Path(__file__).resolve().parents[2] / 'tools/upstream-sudo/manifest.py'
    runtime = runpy.run_path(str(manifest))
    expected = set(runtime['GUEST_LIBRARIES' if guest_startup else 'GUEST_DYLIBS'])
    pending = set(direct)
    programs = {}
    for name, libraries in runtime['STARTUP_LIBRARIES'].items():
        if not guest_startup and not (guest_shell and name == '/bin/sh'):
            continue
        program = root / name.lstrip('/')
        label = 'guest shell' if name == '/bin/sh' else f'guest {program.name}'
        if not program.is_file() or root.resolve() not in program.resolve().parents:
            raise ValueError(f'expected {name} inside the guest runtime')
        check_image(program, 'EXECUTE', 'TWOLEVEL', f'a two-level x86-64 {label}')
        if dependencies(program) != set(libraries):
            raise ValueError(f'unexpected {label} dependencies')
        expected.update(libraries)
        pending.update(libraries)
        programs[program] = (label, libraries)
    images = {}
    while pending:
        name = pending.pop()
        if name not in expected:
            raise ValueError(f'guest dependency missing from runtime manifest: {name}')
        path = root / name.lstrip('/')
        if not path.is_file() or inspect(path, '--dylib-id') != [name]:
            raise ValueError(f'missing or mismatched guest library: {name}')
        images[name] = inspect(path, '--dylibs-used')
        pending.update({row.partition(' (')[0] for row in images[name]} - images.keys())
    if expected != images.keys():
        raise ValueError(f'unreachable runtime libraries: {sorted(expected - images.keys())}')
    print(f'Darwin runtime manifest covers {len(images)} guest dylibs, link only')
    visible = check_guest_bindings(root, images)
    for program, (label, libraries) in programs.items():
        imports = symbols(program, '-u')
        providers = {provider_name(lib): visible[lib] for lib in libraries}
        check_bindings(program, imports, providers, require_all=True)
        print(f'Darwin {label}: {len(imports)} imports covered, link only')


def check_guest_bindings(root, images):
    """Check classic bindings in the pinned guest dylibs without loading them."""
    paths = {name: root / name.lstrip('/') for name in sorted(images)}
    names = {name: provider_name(path) for name, path in paths.items()}
    if len(set(names.values())) != len(paths):
        raise ValueError('ambiguous guest provider names')
    local, loads, whole, aliases = {}, {}, {}, {}
    for name, path in paths.items():
        rows = inspect(path, '--exports-trie')
        # libutil binds C++ operators exported as weak definitions by libc++abi.
        local[name] = direct_exports(rows) | {
            row.split()[1] for row in rows if re.fullmatch(r'0x[0-9a-fA-F]+\s+\S+ \[weak_def\]', row)}
        deps = images[name]
        loads[name] = {names[dep]: dep for row in deps if (dep := row.partition(' (')[0]) != name}
        whole[name] = {row.partition(' (')[0] for row in deps if row.endswith(', reexport)')}
        aliases[name] = {}
        for row in rows:
            if not row.startswith('[re-export]'):
                continue
            match = re.fullmatch(r'\[re-export\]\s+(\S+) \((?:(\S+) )?from (\S+)\)', row)
            if not match or match[3] not in loads[name]:
                raise ValueError(f'{name}: unexpected reexport {row}')
            aliases[name][match[1]] = (loads[name][match[3]], match[2] or match[1])

    # libc forwards renamed platform symbols and libxpc forwards liblaunch
    # by name. Require a definition before crediting either kind of alias.
    exports = {}
    for name in paths:
        for provider, target in aliases[name].values():
            if target not in local[provider]:
                raise ValueError(f'{name}: missing reexport target {target} in {provider}')
        exports[name] = local[name] | set(aliases[name])
    visible = {name: exports[name].union(*(exports[dep] for dep in whole[name])) for name in paths}
    count = 0
    for name, path in paths.items():
        headers = [row.split() for row in inspect(path, '--private-header') if row.startswith('MH_MAGIC_64')]
        if len(headers) != 1 or not {'X86_64', 'DYLIB'} <= set(headers[0]):
            raise ValueError(f'{name}: expected an x86-64 guest dylib')
        if 'TWOLEVEL' in headers[0]:
            providers = {key: visible[dep] for key, dep in loads[name].items()}
            providers['this-image'] = visible[name]
        else:
            # Check only for a candidate in this image's dependency graph.
            # This cannot predict which definition the loader will select.
            reachable, pending = set(), {name}
            while pending:
                dep = pending.pop()
                reachable.add(dep)
                pending.update(set(loads[dep].values()) - reachable)
            providers = {'flat-namespace': set.union(*(exports[dep] for dep in reachable))}
        imports = symbols(path, '-u')
        forwarded = {target for _, target in aliases[name].values()}
        check_bindings(path, imports, providers, forwarded=forwarded, local=local[name])
        count += len(imports)
    print(f'Darwin guest libraries: {count} undefined symbols checked, link only')
    return visible


def bindings(path):
    for flag, width in (('--bind', 7), ('--lazy-bind', 5)):
        for row in inspect(path, flag):
            if not row or row in ('Bind table:', 'Lazy bind table:') or row.startswith('segment '):
                continue
            # Require even weak imports in this pinned build to have a provider.
            fields = row.removesuffix(' (weak_import)').split()
            if len(fields) != width or not re.fullmatch(r'0x[0-9a-fA-F]+', fields[2]):
                raise ValueError(f'{path.name}: unexpected {flag} record {row}')
            yield fields[-2], fields[-1]


def check_bindings(path, imports, providers, *, require_all=False, forwarded=(), local=()):
    """Compare classic Mach-O bind records with nm and the named export sets."""
    bound = set()
    self_bound = set()
    used = set()
    for library, symbol in bindings(path):
        if library not in providers or symbol not in providers[library]:
            raise ValueError(f'{path.name}: no staged export for {symbol} in {library}')
        bound.add(symbol)
        if library in ('this-image', 'flat-namespace') and symbol in local:
            self_bound.add(symbol)
        used.add(library)
    differences = (imports - bound).difference(forwarded) | (bound - imports - self_bound)
    if differences:
        raise ValueError(f'{path.name}: bind/import differences {sorted(differences)}')
    if require_all and used != providers.keys():
        raise ValueError(f'{path.name}: missing bindings to {sorted(providers.keys() - used)}')


def check_binary_imports(root, cli, utility, inputs, libraries, system_exports, utility_exports,
                         *, sudoers=None, visudo=None, programs=()):
    def staged(name, *consumers):
        path = root / name.lstrip('/')
        if inspect(path, '--dylib-id') != [name]:
            raise ValueError(f'expected install name {name}')
        for consumer in consumers:
            if name not in libraries[consumer]:
                raise ValueError(f'{consumer.name}: missing reference to {name}')
        return direct_exports(inspect(path, '--exports-trie'))

    crypto_name = '/usr/lib/libcrypto.46.dylib'
    util_name = '/usr/lib/libutil1.0.dylib'
    crypto = staged(crypto_name, cli, utility)
    util = staged(util_name, cli)

    # A load command can require a library even without a bind record.
    # Pin the direct inputs covered by this diagnostic. --dylibs-used
    # includes the utility's own ID, checked by check_utility for each layout.
    utility_name, = inspect(utility, '--dylib-id')
    common = {utility_name, crypto_name, '/usr/lib/libSystem.B.dylib'}
    for path, expected in ((cli, common | {util_name}), (utility, common)):
        changes = libraries[path] ^ expected
        if changes:
            raise ValueError(f'{path.name}: direct dylib differences {sorted(changes)}')

    # Plain -flat_namespace can produce the same CLI imports. Both pinned
    # builds selected -force_flat_namespace for the environment hooks.
    check_image(cli, 'EXECUTE', 'FORCE_FLAT', 'an x86-64 sudo executable with FORCE_FLAT')
    check_image(utility, 'DYLIB', 'TWOLEVEL', 'a two-level x86-64 sudo utility dylib')
    missing = ENV_HOOKS - direct_exports(inspect(cli, '--exports-trie'))
    if missing:
        raise ValueError(f'expected CLI export of {", ".join(sorted(missing))}')
    check_bindings(utility, inputs[utility], {'libSystem': system_exports, 'libcrypto.46': crypto})
    check_bindings(cli, inputs[cli], {
        'flat-namespace': system_exports | utility_exports | crypto | util})
    print(f'Darwin bind tables cover {len(inputs[cli])} CLI and '
          f'{len(inputs[utility])} utility imports, link only')
    if visudo is not None:
        check_image(visudo, 'EXECUTE', 'TWOLEVEL', 'a two-level x86-64 visudo executable')
        if libraries[visudo] != common:
            raise ValueError(f'visudo: direct dylib differences {sorted(libraries[visudo] ^ common)}')
        # The executable loads libcrypto but binds only to these two providers.
        providers = {'libSystem': system_exports, 'libsudo_util': utility_exports}
        check_bindings(visudo, inputs[visudo], providers, require_all=True)
        print(f'Darwin visudo: {len(inputs[visudo])} imports covered, link only')
    if sudoers is None:
        return

    # The CLI discovers these entry points by name at run time. Inspect
    # the bundle without asking a loader to run plugin code.
    check_image(sudoers, 'BUNDLE', 'TWOLEVEL', 'a two-level x86-64 sudoers bundle')
    entry_points = {'_sudoers_policy', '_sudoers_io', '_sudoers_audit'}
    missing = entry_points - direct_exports(inspect(sudoers, '--exports-trie'))
    if missing:
        raise ValueError(f'{sudoers.name}: missing plugin exports {sorted(missing)}')
    extra = {'libssl.48': '/usr/lib/libssl.48.dylib', 'libpam': '/usr/lib/libpam.2.dylib',
             'libz': '/usr/lib/libz.1.dylib'}
    changes = libraries[sudoers] ^ (common | {util_name} | set(extra.values()))
    if changes:
        raise ValueError(f'{sudoers.name}: direct dylib differences {sorted(changes)}')
    providers = {key: staged(name, sudoers) for key, name in extra.items()}
    providers.update({'libcrypto.46': crypto, 'libSystem': system_exports,
                      'libsudo_util': utility_exports})
    # libutil is a load command only. All six other dependencies supply
    # two-level imports in the configured upstream bundle.
    check_bindings(sudoers, inputs[sudoers], providers, require_all=True)
    print(f'Darwin sudoers bundle: {len(inputs[sudoers])} imports covered, link only')
    for path in programs:
        _, entry, additional = STAGE_PROGRAMS[path.name]
        check_image(path, 'EXECUTE', 'TWOLEVEL', f'a two-level x86-64 {path.name} executable')
        if not {'_main', entry} <= symbols(path, '--defined-only'):
            raise ValueError(f'expected unstripped {path.name} entry points')
        # All four load libcrypto. Only the two logsrvd programs bind to it.
        expected = common | {extra[key] for key in additional - {'libcrypto.46'}}
        if libraries[path] != expected:
            raise ValueError(f'{path.name}: direct dylib differences {sorted(libraries[path] ^ expected)}')
        required = {'libSystem', 'libsudo_util'} | additional
        check_bindings(path, inputs[path], {key: providers[key] for key in required}, require_all=True)
        print(f'Darwin {path.name}: {len(inputs[path])} imports covered, link only')


def check_startup(root, cli, probe, utility, imports, *, stream=None, regression=None, events=(),
                  pty=None, sudoers=None, visudo=None, programs=(), build=None, guest_shell=False,
                  guest_startup=False):
    """Check the staged export chain without assuming flat namespace resolution."""
    system = '/usr/lib/libSystem.B.dylib'
    libc = '/usr/lib/system/libsystem_c.dylib'
    kernel = '/usr/lib/system/libsystem_kernel.dylib'
    providers = {
        '/usr/lib/system/libdyld.dylib': {'_NXArgc', '_NXArgv', '_environ', '___progname'},
        '/usr/lib/system/libsystem_malloc.dylib': set(),
        '/usr/lib/system/libsystem_info.dylib': set(),
        kernel: {
            '___sysctl', '_getrlimit', '_stat$INODE64', '_fstat$INODE64'},
        libc: {
            '__NSGetArgc', '__NSGetArgv', '__NSGetEnviron', '__NSGetProgname',
            '_getprogname', '_setprogname', '_getopt_long',
            '_getcwd', '_gethostname', '_sysconf', '_sysctl'},
    }
    paths = [cli, probe, utility, *programs]
    if visudo is not None:
        paths.append(visudo)
        providers[libc].update(VISUDO_LIBC)
        providers[kernel].update(VISUDO_KERNEL)
    if sudoers is not None:
        paths.append(sudoers)
        providers['/usr/lib/system/libsystem_asl.dylib'] = {'_openlog', '_syslog$DARWIN_EXTSN'}
    stream_io = {'_read$NOCANCEL', '_close$NOCANCEL', '_fcntl$NOCANCEL'}
    providers[kernel].update(stream_io)
    stream_imports = set()
    if stream is not None:
        paths.append(stream)
        stream_imports = symbols(stream, '-u')
    if regression is not None:
        paths.append(regression)
        providers[kernel].update(
            {'_pipe', '_fcntl', '_proc_pidinfo', '_getpid', '_dup', '_dup2', '_close'})
    event_imports = {path: symbols(path, '-u') for path in events}
    if events:
        paths.extend(events)
        providers['/usr/lib/system/libdyld.dylib'].add('__NSGetExecutablePath')
        pthread = '/usr/lib/system/libsystem_pthread.dylib'
        providers[pthread] = {'_sigwait'}
        providers[libc].update({'_waitpid', '_alarm', '_send', '_recv', '_fork', '_killpg'})
        providers[kernel].update(LIBC_EVENT_IMPORTS, {'_getitimer', '_pselect$DARWIN_EXTSN',
                                                     '_socketpair', '_fcntl', '_execve',
                                                     '_setpgid', '_getpgid', '___sigwait'})
    pty_imports = set()
    if pty is not None:
        paths.append(pty)
        pty_imports = symbols(pty, '-u')
        providers[libc].update(PTY_TERMIOS, {'_openpty', '_posix_openpt', '_grantpt', '_unlockpt',
                                             '_ptsname_r', '_devname', '_fork', '_signal', '_waitpid'})
        providers[kernel].update(LIBC_PTY_IMPORTS, {'_setsid', '_getpid'})
    libraries = {path: dependencies(path) for path in paths}
    for path in paths:
        if system not in libraries[path]:
            raise ValueError(f'{path.name}: missing reference to {system}')
    umbrella = root / system.lstrip('/')
    if inspect(umbrella, '--dylib-id') != [system]:
        raise ValueError(f'expected umbrella install name {system}')
    reexports = {row.partition(' (')[0] for row in inspect(umbrella, '--dylibs-used')
                 if row.endswith(', reexport)')}
    utility_exports = direct_exports(inspect(utility, '--exports-trie'))
    system_exports = set()
    inputs = {path: symbols(path, '-u') for path in programs}
    if visudo is not None:
        inputs[visudo] = symbols(visudo, '-u')
        missing = (VISUDO_LIBC | VISUDO_KERNEL | {'_initprogname'}) - inputs[visudo]
        if missing:
            raise ValueError(f'missing visudo imports {sorted(missing)}')
        if '_initprogname' not in utility_exports:
            raise ValueError('missing utility initprogname export')
        if not {'_main', '_check_syntax', '_setup_signals', '_quit'} <= symbols(visudo, '--defined-only'):
            raise ValueError('expected unstripped visudo entry points')
    if sudoers is not None:
        inputs[sudoers] = symbols(sudoers, '-u')
    # The parser probe does not collect user information. Check these
    # imports on the actual binaries before merging the provider sets.
    hostname = '_sudo_gethostname_v1'
    if hostname not in utility_exports:
        raise ValueError(f'{utility.name}: missing export {hostname}')
    common = {'_sysconf', '_stat$INODE64', '_fstat$INODE64'}
    for path, required in (
            (cli, common | {hostname, '_getcwd', '_getrlimit', '_sysctl'}),
            (utility, common | {'_gethostname', '_fdopen$DARWIN_EXTSN', '_getdelim', '_fclose'}),
            (root / libc.lstrip('/'), stream_io | {'___sysctl'})):
        inputs[path] = symbols(path, '-u')
        missing = required - inputs[path]
        if missing:
            raise ValueError(f'{path.name}: missing startup imports {sorted(missing)}')
    for name, required in providers.items():
        path = root / name.lstrip('/')
        if name not in reexports or inspect(path, '--dylib-id') != [name]:
            raise ValueError(f'expected libSystem reexport of {name} with matching ID')
        rows = inspect(path, '--exports-trie')
        exports = direct_exports(rows)
        missing = required - exports
        if missing:
            raise ValueError(f'{name}: missing startup exports {sorted(missing)}')
        system_exports.update(exports)
        if name == libc:
            needed = imports.union(inputs[cli], inputs[utility], inputs.get(sudoers, set()),
                                   inputs.get(visudo, set()), stream_imports, pty_imports,
                                   *event_imports.values(), *(inputs[path] for path in programs))
            system_exports.update(platform_aliases(root, path, rows, needed))
    check_binary_imports(root, cli, utility, inputs, libraries, system_exports, utility_exports,
                         sudoers=sudoers, visudo=visudo, programs=programs)
    linked = {'libSystem': system_exports, 'libsudo_util': utility_exports}
    if regression is not None:
        check_bindings(regression, symbols(regression, '-u'), linked, require_all=True)
    libc_path = root / libc.lstrip('/')
    if pty is not None:
        check_kernel_bindings(libc_path, kernel, inputs[libc_path], LIBC_PTY_IMPORTS, 'PTY')
        common_pty = {'_openpty', '_sudo_term_copy_v1', '_sudo_ttyname_dev_v1', '_sysctl', '_getpid'}
        if not common_pty <= inputs[cli] or not (PTY_TERMIOS | {'_devname'}) <= inputs[utility]:
            raise ValueError('expected CLI and utility terminal imports')
        child = {'_ioctl', '_close', '_fstat$INODE64', '_fork', '_setsid', '_waitpid'}
        if not (PTY_TERMIOS | common_pty | child) <= pty_imports:
            raise ValueError('missing Darwin PTY probe imports')
        check_bindings(pty, pty_imports, linked)
        print(f'Darwin PTY copy: {len(pty_imports)} imports covered, link only')
    if events:
        check_kernel_bindings(libc_path, kernel, inputs[libc_path], LIBC_EVENT_IMPORTS, 'wait/timer/socket')
        pthread_path = root / pthread.lstrip('/')
        check_kernel_bindings(pthread_path, kernel, symbols(pthread_path, '-u'), {'___sigwait'}, 'sigwait')
        check_events(inputs, cli, utility, event_imports, linked, build=build)
    if stream is not None:
        if not {'_sudo_parseln_v2', '_fdopen$DARWIN_EXTSN', '_fclose'} <= stream_imports:
            raise ValueError('expected sudo line reader and Darwin stream imports')
        check_bindings(stream, stream_imports, linked)
        print(f'Darwin sudo line reader: {len(stream_imports)} imports covered, link only')
    available = system_exports | utility_exports
    label = 'probe' if regression is not None else 'parser'
    if imports - available:
        raise ValueError(f'missing staged {label} exports {sorted(imports - available)}')
    if sudoers is not None:
        utility_name, = inspect(utility, '--dylib-id')
        direct = libraries[cli] | libraries[utility] | libraries[sudoers]
        for path in programs:
            direct.update(libraries[path])
        if visudo is not None:
            direct |= libraries[visudo]
        check_guest_libraries(root, direct - {utility_name}, guest_shell=guest_shell,
                              guest_startup=guest_startup)
    print(f'Darling startup, user information and {len(imports)} {label} imports covered, link only')


def platform_aliases(root, libc, rows, imports):
    # In this libc the public string symbols forward to renamed platform
    # exports. A forwarding record alone cannot satisfy the import.
    aliases = {}
    for row in rows:
        match = re.fullmatch(r'\[re-export\]\s+(\S+) \((\S+) from libsystem_platform\)', row)
        if match and match[1] in imports:
            aliases[match[1]] = match[2]
    if not aliases:
        return set()
    name = '/usr/lib/system/libsystem_platform.dylib'
    path = root / name.lstrip('/')
    if name not in dependencies(libc) or inspect(path, '--dylib-id') != [name]:
        raise ValueError(f'expected libc dependency on {name} with matching ID')
    exports = direct_exports(inspect(path, '--exports-trie'))
    return {symbol for symbol, target in aliases.items() if target in exports}


def check_kernel_bindings(consumer, kernel, imports, required, label):
    source = 'libc' if consumer.name == 'libsystem_c.dylib' else consumer.name
    if kernel not in dependencies(consumer) or not required <= imports:
        raise ValueError(f'expected {source} {label} imports from libsystem_kernel')
    actual = {(library, symbol) for library, symbol in bindings(consumer) if symbol in required}
    if actual != {('libsystem_kernel', symbol) for symbol in required}:
        raise ValueError(f'unexpected {source} {label} binding')


def check_events(inputs, cli, utility, event_imports, providers, *, build=None):
    # The event backend uses pselect directly. The pinned libc wraps
    # wait4, setitimer, sendto and recvfrom for the CLI and probes.
    if '_pselect$DARWIN_EXTSN' not in inputs[utility]:
        raise ValueError('expected Darwin pselect event backend')
    common = {'_sudo_ev_alloc_v2', '_sudo_ev_add_v2'}
    if not (common | {'_waitpid', '_alarm'}) <= inputs[cli]:
        raise ValueError('expected CLI event, child and alarm imports')
    # The standalone probe forks directly. Both CLI objects use the
    # utility's debug wrapper and must still use the same status channel.
    if '_fork' not in inputs[utility]:
        raise ValueError('expected utility fork import')
    objects = build / 'src' if build is not None else cli.parent.parent
    for name in ('exec_monitor.o', 'exec_pty.o'):
        obj = objects / name
        required = MONITOR_CHANNEL | {'_sudo_debug_fork_v1'}
        if name == 'exec_pty.o':
            required.add('_alarm')
        missing = required - (symbols(obj, '-u') & inputs[cli])
        if missing:
            raise ValueError(f'{name} and CLI: missing monitor imports {sorted(missing)}')
    for path, symbols_used in event_imports.items():
        missing = (common | EVENT_PROBES[path.name]) - symbols_used
        if missing:
            raise ValueError(f'{path.name}: missing event imports {sorted(missing)}')
        check_bindings(path, symbols_used, providers)
        print(f'Darwin {path.name}: {len(symbols_used)} imports covered, link only')


def check_monitor(probe):
    definitions = symbols(probe, '--defined-only')
    callbacks = {'_mon_errsock_cb', '_mon_signal_cb', '_backchannel_cb',
                 '_fwdchannel_cb', '_mon_backchannel_cb', '_signal_cb_pty'}
    if not callbacks <= definitions:
        raise ValueError(f'missing monitor callbacks {sorted(callbacks - definitions)}')
    if definitions & {'_exec_monitor', '_exec_cmnd_pty', '_exec_pty'}:
        raise ValueError('monitor probe retained command execution paths')


def libtool_identity(archive):
    # Read libtool's metadata as data.
    metadata = archive.read_text()

    def field(key):
        values = re.findall(rf"^{key}=(.*)$", metadata, re.MULTILINE)
        if len(values) != 1 or not re.fullmatch(r"'[^']+'", values[0]):
            raise ValueError(f'expected one quoted {key} in {archive}')
        return values[0][1:-1]

    return field('libdir'), field('dlname')


def staged_images(stage, layout, *, all_programs=False):
    """Inspect the requested delivery paths without falling back to build products."""
    if layout not in PREFIXES:
        raise ValueError('--stage requires SUDO_LAYOUT=isolated or system')
    stage = stage.resolve(strict=True)
    prefix = stage / PREFIXES[layout].lstrip('/')
    plugins = prefix / 'libexec/sudo'
    images = (prefix / 'bin/sudo', plugins / 'libsudo_util.0.dylib',
              plugins / 'sudoers.so', prefix / 'sbin/visudo')
    if all_programs:
        images += tuple(prefix / directory / name for name, (directory, _, _) in STAGE_PROGRAMS.items())
    for path in images:
        if path.resolve() != path or not path.is_file():
            raise ValueError(f'expected a regular staged file at {path}')
    if all_programs:
        alias = prefix / 'bin/sudoedit'
        if not alias.is_symlink() or os.readlink(alias) != 'sudo':
            raise ValueError(f'expected the staged relative link {alias} -> sudo')
    return images


def check_utility(cli, probe, utility, layout=None, *, stream=None, regression=None, events=(),
                  pty=None, sudoers=None, visudo=None, programs=(), build=None):
    # Keep using the build's archives even when the binaries came from DESTDIR.
    util_dir = build / 'lib/util' if build is not None else utility.parent.parent
    archive = util_dir / 'libsudo_util.la'
    directory, name = libtool_identity(archive)
    directories = {key: prefix + '/libexec/sudo' for key, prefix in PREFIXES.items()}
    if directory not in directories.values():
        raise ValueError(f'unexpected sudo utility directory in {archive}')
    if layout is not None:
        if layout not in directories:
            raise ValueError('SUDO_LAYOUT must be isolated or system')
        if directory != directories[layout]:
            raise ValueError(f'SUDO_LAYOUT={layout} expects {directories[layout]}, found {directory}')
    if name != utility.name:
        raise ValueError(f'unexpected sudo utility name in {archive}')
    if sudoers is not None:
        plugin_dir = build / 'plugins/sudoers' if build is not None else sudoers.parent.parent
        plugin = plugin_dir / 'sudoers.la'
        if libtool_identity(plugin) != (directory, sudoers.name):
            raise ValueError(f'unexpected plugin directory or name in {plugin}')
    expected = directory + '/' + utility.name

    def utility_row(path):
        rows = [row for row in inspect(path, '--dylibs-used')
                if Path(row.partition(' (')[0]).name.startswith('libsudo_util.')]
        if len(rows) != 1 or not rows[0].startswith(expected + ' (compatibility version '):
            raise ValueError(f'{path.name}: expected one reference to {expected}')
        return rows[0]

    if inspect(utility, '--dylib-id') != [expected]:
        raise ValueError(f'expected utility install name {expected}')
    # --dylibs-used includes the dylib's own ID and version pair.
    reference = utility_row(utility)
    for path in (cli, probe, stream, regression, pty, sudoers, visudo, *events, *programs):
        if path is None:
            continue
        if utility_row(path) != reference:
            raise ValueError(f'{path.name}: utility version differs from {reference}')
    label = 'probes' if stream is not None or regression is not None else 'parser'
    print(f'Darwin CLI and {label} reference {reference}')


def check_link(cli, probe, objects):
    # Check both sides explicitly. A missing symbol must not count as local.
    needed = set().union(*(symbols(obj, '-u') for obj in objects))
    dispatchers = {'_process_hooks' + name for name in ENV_HOOKS}
    required = {'_getopt_long', '_getprogname', '_getenv'} | dispatchers
    if not required <= needed:
        raise ValueError(f'unexpected parser inputs, missing {sorted(required - needed)}')
    imported = needed & symbols(cli, '-u')
    if not {'_environ', '_getprogname', '_getopt_long'} <= imported:
        raise ValueError('expected environment, program name and option imports in the CLI')
    local = needed - imported
    if not ({'_getenv'} | dispatchers) <= local:
        raise ValueError('expected sudo environment hooks in the CLI')
    for path in (cli, probe):
        definitions = symbols(path, '--defined-only')
        missing = (local | ENV_HOOKS | {'_parse_args', '_main'}) - definitions
        if missing:
            raise ValueError(f'{path.name}: missing definitions {sorted(missing)}')
    changed = imported ^ (needed & symbols(probe, '-u'))
    if changed:
        raise ValueError(f'parser import differences {sorted(changed)}')
    print(f'Darwin parser and hooks: {len(needed)} references '
          f'({len(local)} local, {len(imported)} imported), link only')
    return imported


def check_closefrom(build, cli, utility, regression):
    # A linked utility alone cannot distinguish the proc_pidinfo path from
    # the directory scan or the sequential fallback in sudo_closefrom.
    test_imports = symbols(regression, '-u')
    preserve = build / 'src/preserve_fds.o'
    cleanup = build / 'lib/util/.libs/closefrom.o'
    if '_closefrom_except' not in (symbols(preserve, '--defined-only') & symbols(cli, '--defined-only')):
        raise ValueError('expected closefrom_except definition in preservation object and CLI')
    for obj, binary, required in (
            (preserve, cli, {'_sudo_closefrom', '_dup', '_dup2', '_fcntl', '_close'}),
            (cleanup, utility, {'_proc_pidinfo', '_getpid', '_fcntl'})):
        missing = required - (symbols(obj, '-u') & symbols(binary, '-u'))
        if missing:
            raise ValueError(f'{obj.name} and {binary.name}: missing imports {sorted(missing)}')
    if not {'_sudo_closefrom', '_pipe', '_fcntl'} <= test_imports:
        raise ValueError('expected upstream closefrom test with Darwin pipe and flag checks')
    if '_sudo_closefrom' not in direct_exports(inspect(utility, '--exports-trie')):
        raise ValueError('expected sudo_closefrom export in utility dylib')
    print('Darwin closefrom regression, CLI preservation and proc_pidinfo imports covered, link only')
    return test_imports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', type=Path, metavar='DESTDIR',
                        help='inspect staged sudo, libsudo_util, sudoers and visudo for SUDO_LAYOUT')
    parser.add_argument('--all-programs', action='store_true',
                        help='with --stage also check the four companion executables and sudoedit link')
    parser.add_argument('--guest-shell', action='store_true',
                        help='with --sudoers or --stage also check the guest /bin/sh and its libraries')
    parser.add_argument('--guest-startup', action='store_true',
                        help='with --sudoers or --stage check all guest startup commands')
    parser.add_argument('--closefrom', action='store_true',
                        help='also link the upstream closefrom regression and check descriptor imports')
    parser.add_argument('--events', action='store_true',
                        help='also link timer, child and monitor probes and check Darwin event dependencies')
    parser.add_argument('--pty', action='store_true',
                        help='also link the PTY copy and lookup probe and check Darwin terminal dependencies')
    parser.add_argument('--sudoers', action='store_true',
                        help='also inspect the sudoers bundle and its direct bindings')
    parser.add_argument('--visudo', action='store_true',
                        help='also inspect the visudo executable and its direct bindings')
    args = parser.parse_args()
    if args.all_programs and args.stage is None:
        parser.error('--all-programs requires --stage')
    if args.guest_shell and not (args.sudoers or args.stage is not None):
        parser.error('--guest-shell requires --sudoers or --stage')
    if args.guest_startup and not (args.sudoers or args.stage is not None):
        parser.error('--guest-startup requires --sudoers or --stage')
    source = Path(os.environ['SUDO_SRC']).resolve(strict=True)
    build = Path(os.environ['BUILD_DIR']).resolve(strict=True)
    root = Path(os.environ['DARLING_PREFIX']).resolve(strict=True) / 'libexec/darling'
    compiler = Path(os.environ['DARLING_SRC']) / 'tools/upstream-sudo/darling-clang'
    includes = ['-I' + str(p) for p in (source / 'include', build, build / 'src', source / 'src')]
    # The CLI provides getenv itself. Omitting these hook objects can still
    # produce a successful link against the system implementation.
    objects = [build / 'src' / name for name in ('parse_args.o', 'env_hooks.o', 'hooks.o')]
    layout = os.environ.get('SUDO_LAYOUT')
    if args.stage is not None:
        cli, utility, sudoers, visudo, *programs = staged_images(
            args.stage, layout, all_programs=args.all_programs)
    else:
        programs = ()
        utility = build / 'lib/util/.libs/libsudo_util.0.dylib'
        cli = build / 'src/.libs/sudo'
        sudoers = build / 'plugins/sudoers/.libs/sudoers.so' if args.sudoers else None
        visudo = build / 'plugins/sudoers/.libs/visudo' if args.visudo else None

    def link(output, *inputs):
        subprocess.run([compiler, '-std=gnu11', '-Wall', '-Wextra', '-Werror', *includes,
                        *inputs, utility, f'-Wl,-syslibroot,{root}', '-o', output],
                       check=True, timeout=30)

    with tempfile.TemporaryDirectory() as tmp:
        probe = Path(tmp) / 'parse-only'
        link(probe, '-DMLDR_TARGET_SUDO_ARGS', Path(__file__).with_name('sudo_args.c'), *objects)
        imports = check_link(cli, probe, objects)
        stream = Path(tmp) / 'read-lines'
        link(stream, Path(__file__).with_name('sudo_stream.c'))
        regression = None
        if args.closefrom:
            regression = Path(tmp) / 'closefrom_test'
            link(regression, source / 'lib/util/regress/closefrom/closefrom_test.c')
            imports.update(check_closefrom(build, cli, utility, regression))
        events = []
        if args.events:
            directory = Path(__file__).resolve().parents[2] / 'tools/upstream-sudo'
            for name in EVENT_PROBES:
                output = Path(tmp) / name
                fixture = directory / (name + '.c')
                if name == 'event-monitor':
                    # Compile the private callbacks from unmodified sudo.
                    # Drop unused command paths and their external references.
                    link(output, '-I' + str(source / 'lib/util'), '-O1', '-Wno-unused-parameter',
                         '-fvisibility=hidden', '-Wl,-dead_strip', fixture)
                    check_monitor(output)
                else:
                    link(output, fixture)
                events.append(output)
        pty = None
        if args.pty:
            if '_openpty' not in symbols(build / 'src/get_pty.o', '-u'):
                raise ValueError('expected sudo get_pty.o to import openpty')
            lookup = build / 'src/ttyname.o'
            if '_get_process_ttyname' not in (symbols(lookup, '--defined-only') & symbols(cli, '--defined-only')):
                raise ValueError('expected get_process_ttyname in ttyname.o and CLI')
            if not {'_sysctl', '_getpid', '_sudo_ttyname_dev_v1'} <= symbols(lookup, '-u'):
                raise ValueError('expected Darwin process lookup in ttyname.o')
            if '_devname' not in symbols(build / 'lib/util/.libs/ttyname_dev.o', '-u'):
                raise ValueError('expected ttyname_dev.o to import devname')
            pty = Path(tmp) / 'pty-copy'
            link(pty, '-DMLDR_TARGET_SUDO_TTY', Path(__file__).with_name('sudo_pty.c'), lookup)
        options = dict(stream=stream, regression=regression, events=events, pty=pty, sudoers=sudoers,
                       visudo=visudo, programs=programs)
        check_utility(cli, probe, utility, layout, build=build, **options)
        check_startup(root, cli, probe, utility, imports, build=build, guest_shell=args.guest_shell,
                      guest_startup=args.guest_startup, **options)
        if args.stage is not None:
            scope = 'eight images and sudoedit link' if args.all_programs else 'four delivery images'
            print(f'Darwin {layout} stage: {scope} checked, link only')


if __name__ == '__main__':
    main()
