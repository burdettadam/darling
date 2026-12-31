#!/usr/bin/env python3
"""Compile actual loader bodies and stack builder with controlled native boundaries."""
from pathlib import Path
import argparse
import os
import re
import shlex
import stat
import subprocess
import tempfile


def function(source, name, optional=False):
    # Mask comments/literals without moving offsets; extract the complete
    # definition, never a prototype or a hand-written replacement body.
    token = r'/\*[\s\S]*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\''
    masked = re.sub(token, lambda match: re.sub(r'[^\n]', ' ', match[0]), source)
    # Exclude calls inside conditions such as if (pass_nofile_on_reexec() ...).
    match = re.search(r'(?m)^[^\n;{}(]*\b' + re.escape(name) + r'\([^;{}]*\)\s*\{', masked)
    if not match:
        if optional:
            return ''
        raise ValueError('missing actual source function: ' + name)
    opening = masked.index('{', match.start())
    depth = 0
    for end in range(opening, len(masked)):
        depth += (masked[end] == '{') - (masked[end] == '}')
        if not depth:
            return source[match.start():end + 1] + '\n'
    raise ValueError('unterminated actual source function: ' + name)


def sudo_stream_controls(compiler, fixture, binary, source, library):
    """Compare regular file and pipe reads with the upstream regression data."""
    subprocess.run(compiler + [str(fixture), str(library), '-o', str(binary)],
                   check=True, timeout=30)
    cases = source / 'lib/util/regress/sudo_parseln'
    for number in range(1, 7):
        path = cases / f'test{number}.in'
        expected = path.with_suffix('.out.ok').read_bytes()
        with path.open('rb') as stream:
            for kind, kwargs in [('file', {'stdin': stream}), ('pipe', {'input': path.read_bytes()})]:
                result = subprocess.run([binary], env={'LC_ALL': 'C'}, stdout=subprocess.PIPE,
                                        timeout=10, check=True, **kwargs)
                if result.stdout != expected:
                    raise ValueError(f'{path.name}: unexpected {kind} line reader output')
    # Force a continuation beyond the first stdio buffer and EOF without a newline.
    long_line = b'x' * 16385
    result = subprocess.run([binary], env={'LC_ALL': 'C'}, input=long_line + b'\\\r\n  tail',
                            stdout=subprocess.PIPE, timeout=10, check=True)
    if result.stdout != b'     2\t' + long_line + b'tail\n':
        raise ValueError('unexpected continued line across buffer boundaries')
    # Keep the writer open so an empty nonblocking read fails instead of reaching EOF.
    reader, writer = os.pipe()
    try:
        os.set_blocking(reader, False)
        result = subprocess.run([binary], env={'LC_ALL': 'C'}, stdin=reader,
                                stdout=subprocess.PIPE, timeout=10)
        if result.returncode != 5 or result.stdout:
            raise ValueError('expected a stream read error on an empty nonblocking pipe')
    finally:
        os.close(reader)
        os.close(writer)
    print('sudo line reader: six file/pipe pairs, long continuation and read error (host only)')


def sudo_parser_controls(command, helper, fixture, work, args, sanitize, root):
    """Feed the ordinary 64-bit stack to a configured host sudo parser only."""
    source, build = (path.resolve(strict=True) for path in args.sudo_parser)
    includes = ['-I' + str(path) for path in (source / 'include', build, build / 'src', source / 'src')]
    compiler = shlex.split(args.cc) + ['-std=gnu11', '-g', '-O1'] + sanitize

    def compile_object(path, flags):
        obj = work / (path.stem + '.o')
        subprocess.run(compiler + flags +
                       ['-c', str(path), '-o', str(obj)], check=True, timeout=30)
        return str(obj)

    driver_flags = ['-DMLDR_DARLING_PROGNAME'] if args.darling_getopt else []
    objects = [compile_object(fixture.with_name('sudo_args.c'), includes + driver_flags)]
    progname_flags = ['-D__progname=mldr_test_progname']
    rename = []
    if args.darling_getopt:
        # Bind the parser to these objects even when the host exports the same API.
        config = (build / 'config.h').read_text().splitlines()
        if '#define HAVE_GETOPT_LONG 1' not in config:
            raise ValueError('the sudo host build must use system getopt_long')
        names = ('getopt', 'getopt_long', 'getopt_long_only', 'optarg', 'opterr', 'optind', 'optopt', 'optreset')
        rename = [f'-D{name}=mldr_test_{name}' for name in names]
        shim = work / 'getopt-include'
        shim.mkdir()
        for name in ('namespace.h', 'un-namespace.h', 'libc_private.h', 'vis.h'):
            (shim / name).touch()
        # Use Darling's warnx for both the relocated program name and the
        # visible rendering of control characters in invalid option names.
        flags = rename + ['-Dwarnx=mldr_test_warnx', '-D__APPLE__', '-DDARLING', '-I' + str(shim),
                          '-include', str(fixture.with_name('getopt_host.h'))]
        directory = root / 'src/external/libc/stdlib/FreeBSD'
        for name in ('getopt.c', 'getopt_long.c'):
            objects.append(compile_object(directory / name, flags))
        # Build sudo's target get/set path against the pinned libc units.
        # Keep their symbols private to the host sudo utility interface.
        header = str(fixture.with_name('progname_host.h'))
        progname_flags = ['-DHAVE_GETPROGNAME=1', '-DHAVE_SETPROGNAME=1',
                          '-Dgetprogname=sudo_getprogname', '-Dsetprogname=sudo_setprogname',
                          '-include', header]
        (shim / 'crt_externs.h').touch()
        (shim / 'mach-o').mkdir()
        (shim / 'mach-o/dyld.h').touch()
        crt_flags = ['-D__APPLE__', '-DDARLING', '-D__DYNAMIC__',
                     '-D__unused=__attribute__((unused))', '-I' + str(shim),
                     '-iquote', str(root / 'src/external/libc/sys')]
        objects.append(compile_object(fixture.with_name('program_vars_host.c'), crt_flags))
        (shim / 'sys').mkdir()
        (shim / 'sys/sysctl.h').touch()
        name_flags = ['-D__APPLE__', '-DDARLING', '-D__weak_reference(a,b)=',
                      '-Dsetprogname=sudo_setprogname', '-Dsysctl=mldr_test_name_sysctl',
                      '-I' + str(shim), '-include', str(fixture.with_name('getopt_host.h')),
                      '-include', header]
        if '#define HAVE_STRLCPY 1' not in config:
            name_flags.append('-Dstrlcpy=sudo_strlcpy')
        directory = root / 'src/external/libc/gen/FreeBSD'
        reporters = ('_err', 'verr', 'errc', 'verrc', 'errx', 'verrx', '_warn', 'vwarn', 'warnc', 'vwarnc',
                     'vwarnx', 'err_set_file', 'err_set_exit')
        error_flags = [f'-D{name}=mldr_test_{name}' for name in reporters]
        error_flags += ['-D_GNU_SOURCE', '-D__private_extern__=', '-D__weak_reference(a,b)=']
        objects.append(compile_object(directory / 'err.c', flags + error_flags))
        for name in ('getprogname.c', 'setprogname.c'):
            objects.append(compile_object(directory / name, name_flags))
    objects.append(compile_object(source / 'lib/util/progname.c', includes + progname_flags))
    # Keep the loader on host libc. Only the parser looks up names through
    # sudo's own empty hook dispatcher and the environment on the guest stack.
    getter = ['-Dgetenv=mldr_test_getenv']
    env_flags = getter + ['-Denviron=mldr_test_guest_env', '-Dsetenv=mldr_test_setenv',
                          '-Dputenv=mldr_test_putenv', '-Dunsetenv=mldr_test_unsetenv']
    objects.append(compile_object(source / 'src/env_hooks.c', includes + env_flags))
    objects.append(compile_object(source / 'src/hooks.c', includes))
    objects.append(compile_object(source / 'src/parse_args.c', includes + rename + getter))
    binary = work / 'sudo-parser-test'
    library = build / 'lib/util/.libs/libsudo_util.a'
    subprocess.run(command + helper + ['-DMLDR_TEST_SUDO_ARGS', str(fixture)] + objects +
                   [str(library), '-o', str(binary)], check=True, timeout=30)
    sudo_stream_controls(compiler + includes, fixture.with_name('sudo_stream.c'),
                         work / 'sudo-stream-test', source, library)

    def parse(*args, invocation='sudo'):
        result = subprocess.run(['mldr!/guest/sudo', invocation, *args], executable=binary,
                                stdout=subprocess.PIPE, env={'LC_ALL': 'C'},
                                timeout=10, check=True)
        return result.stdout

    def fields(*values):
        return b''.join(os.fsencode(value) + b'\0' for value in values)

    invocations = {prefix + name: name for name in ('sudo', 'sudoedit')
                   for prefix in ('', '/opt/sudo-upstream/bin/', '/usr/bin/')}
    invocations.update({'/usr/bin/lt-sudoedit': 'sudoedit', '/usr/bin/unknown': 'sudo'})
    invalid_options = {
        '-Z': 'invalid option -- Z',
        '--chdir': "option `--chdir' requires an argument",
        '--version=yes': "option `--version' doesn't allow an argument",
        '--test\rname': r"unrecognized option `--test\rname'",
        '--test\x01name': r"unrecognized option `--test\001name'",
    } if args.darling_getopt else {}
    for invocation, program in invocations.items():
        for flag in ('-h', '--help'):
            output = parse(flag, invocation=invocation)
            if f'usage: {program} '.encode() not in output or b'--version' not in output:
                raise ValueError(f'wrong help for {invocation} {flag}')
        for flag in ('-V', '--version'):
            output = parse(flag, invocation=invocation)
            if output != fields(program, 'version', '2', ''):
                raise ValueError(f'wrong version mode for {invocation} {flag}')
        for flag, message in invalid_options.items():
            # libc's option diagnostic and sudo's own usage must agree after
            # the loader moves argv and sudo normalizes its program name.
            invalid = subprocess.run(['mldr!/guest/sudo', invocation, flag], executable=binary,
                                     capture_output=True, env={'LC_ALL': 'C'}, timeout=10)
            lines = invalid.stderr.splitlines()
            if (invalid.returncode != 1 or invalid.stdout or len(lines) < 2 or
                    lines[0] != f'{program}: {message}'.encode() or
                    not lines[1].startswith(f'usage: {program} '.encode())):
                raise ValueError(f'wrong invalid-option diagnostic for {invocation}: {lines[:2]!r}')
    tail = ('/guest/echo', '', 'two words', 'a\tb', 'café', '--version', 'A=literal')
    cases = [
        (tail, 'run', 1, '', ()),
        (('-n', '--', *tail), 'noninteractive', 3, '', ()),
        (('--', 'A=literal', '-h'), 'run', 2, '', ()),
        (('-D', '/guest/test dir', *tail), 'run', 3, '/guest/test dir', ()),
        (('--chdir=/guest/test dir', *tail), 'run', 2, '/guest/test dir', ()),
        (('-nD/guest/test dir', *tail), 'noninteractive', 2, '/guest/test dir', ()),
        (('A=first', '-nD', '/guest/test dir', 'A=second', '--', '--help'),
         'noninteractive', 6, '/guest/test dir', ('A=first', 'A=second')),
        (('--chdir', '/guest/test dir', 'EMPTY=', '--', '-n', '-V'), 'run', 5,
         '/guest/test dir', ('EMPTY=',)),
        (('A=1', '--', 'B=2', 'arg'), 'run', 3, '', ('A=1',)),
        (('A=first', '--non-interactive', 'B=two words', *tail), 'noninteractive', 4, '',
         ('A=first', 'B=two words')),
        (('--preserve-env=LABEL,EMPTY', *tail), 'run', 2, '', ('LABEL=two words=three', 'EMPTY=')),
        (('--preserve-env=NATIVE_ONLY,MISSING', *tail), 'run', 2, '', ()),
        (('-n', '--preserve-env=KEEP_TWO,LABEL,KEEP_ONE', '--', *tail), 'noninteractive', 4, '',
         ('KEEP_TWO=second', 'LABEL=two words=three', 'KEEP_ONE=first')),
        (('LABEL=manual', '--preserve-env=LABEL', 'A=after', *tail), 'run', 4, '',
         ('LABEL=manual', 'LABEL=two words=three', 'A=after')),
    ]
    for vector, mode, offset, directory, extra in cases:
        expected = fields('sudo', mode, str(offset), directory, *vector[offset - 1:], *extra)
        if parse(*vector) != expected:
            raise ValueError(f'host parser mode or vectors differ for {vector!r}')
    provider = 'Darling' if args.darling_getopt else 'host'
    checks = len(cases) + (4 + len(invalid_options)) * len(invocations)
    print(f'loader sudo parser checks={checks} (host only, {provider} getopt_long)')


def sudo_cli_controls(command, helper, fixture, work, build):
    """Pass loader vectors to unmodified, uninstalled Linux executables."""
    build = build.resolve(strict=True)
    for path in (build / 'src/sudo', build / 'plugins/sudoers/visudo'):
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or
                info.st_mode & (stat.S_ISUID | stat.S_ISGID)):
            raise ValueError(f'expected a user-owned, non-set-ID build output at {path}')
        with path.open('rb') as stream:
            if stream.read(4) != b'\x7fELF':
                raise ValueError(f'expected a native Linux executable at {path}')
    version = re.findall(rb'^#define PACKAGE_VERSION "([^"]+)"$', (build / 'config.h').read_bytes(), re.M)
    if len(version) != 1:
        raise ValueError('expected one package version in the host configuration')
    binary = work / 'sudo-cli-test'
    subprocess.run(command + helper + ['-DMLDR_TEST_SUDO_CLI', str(fixture), '-o', str(binary)],
                   check=True, timeout=30)

    def run(name, invocation, option):
        result = subprocess.run(['mldr!/guest/' + name, invocation, option], executable=binary,
                                cwd=build, env={'LC_ALL': 'C'}, stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=10)
        if name == 'sudo':
            if (result.returncode != 1 or result.stdout or
                    not result.stderr.startswith(b'sudo: The "no new privileges" flag is set')):
                raise ValueError(f'expected unprivileged refusal for {invocation} {option}')
        elif result.returncode or result.stderr:
            raise ValueError(f'unexpected visudo startup result for {invocation} {option}')
        return result.stdout, result.stderr

    cases = [('sudo', 'bin', '-V', '--version'),
             ('visudo', 'sbin', '-V', '--version'),
             ('visudo', 'sbin', '-h', '--help')]
    for name, directory, short, long in cases:
        expected = run(name, name, short)
        if name == 'visudo' and short == '-V':
            if not re.fullmatch(rb'visudo version ' + re.escape(version[0]) +
                                rb'\nvisudo grammar version [0-9]+\n', expected[0]):
                raise ValueError('unexpected visudo version')
        if short == '-h' and (b'usage: visudo ' not in expected[0] or b'--version' not in expected[0]):
            raise ValueError('unexpected visudo help')
        for prefix in ('/usr', '/opt/sudo-upstream'):
            invocation = f'{prefix}/{directory}/{name}'
            for flag in (short, long):
                if run(name, invocation, flag) != expected:
                    raise ValueError(f'changed CLI output for {invocation} {flag}')
    print('loader native CLI: sudo refused, visudo help and version matched both path spellings (Linux only)')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--cc', default=os.environ.get('CC_FOR_BUILD', 'cc'))
    parser.add_argument('--sanitize', action='store_true')
    parser.add_argument('--sudo-parser', nargs=2, type=Path, metavar=('SOURCE', 'HOST_BUILD'),
                        help='also check a host-configured upstream sudo parser, without running sudo')
    parser.add_argument('--sudo-host-cli', type=Path, metavar='HOST_BUILD',
                        help='check uninstalled Linux sudo refusal and visudo help/version under no-new-privileges')
    parser.add_argument('--darling-getopt', action='store_true',
                        help='use Darling libc option and program name routines for --sudo-parser')
    parser.add_argument('--baseline', help='read exact root commit files without moving the checkout')
    args = parser.parse_args()
    if args.darling_getopt and not args.sudo_parser:
        parser.error('--darling-getopt requires --sudo-parser')
    root = args.source_root.resolve()
    fixture = Path(__file__).with_name('exec_transition.c')

    def read(relative):
        if args.baseline:
            return subprocess.check_output(['git', '-C', str(root), 'show', args.baseline + ':' + relative], text=True)
        return (root / relative).read_text()

    source = read('src/startup/mldr/mldr.c')
    threads = read('src/startup/mldr/elfcalls/threads.c')
    initial_image = 'mldr_initial_image_from_env' in source
    external_emulator = bool(function(source, 'maybe_exec_external_emulator', optional=True))
    with tempfile.TemporaryDirectory(prefix='darling-loader-exec-') as temporary:
        work = Path(temporary)
        staged = work / 'loader'
        (staged / 'elfcalls').mkdir(parents=True)
        for relative in ['loader.h', 'stack.c', 'interpreter_path.h', 'interpreter_path.c',
                         'elfcalls/elfcalls.h', 'fat_slice.h', 'fat_slice.c',
                         'image_protection.h', 'image_protection.c']:
            (staged / relative).write_text(read('src/startup/mldr/' + relative))
        if external_emulator:
            (staged / 'emu').mkdir()
            for relative in ('emu/emu_external.h', 'emu/emu_external.c', 'exec_target.h', 'exec_target.c',
                             'emu/emu_bridge.h', 'emu/emu_elfcalls32.h', 'emu/arm64/emu_arm64.h'):
                (staged / relative).parent.mkdir(parents=True, exist_ok=True)
                (staged / relative).write_text(read('src/startup/mldr/' + relative))
        if initial_image:
            for relative in ('initial_image.h', 'initial_image.c'):
                (staged / relative).write_text(read('src/startup/mldr/' + relative))
        descriptor_limits = function(source, 'reserve_descriptor_space', optional=True)
        dylinker_root = 'mldr_inherited_dylinker_root(' in source
        if dylinker_root:
            for relative in ('dylinker_path.h', 'dylinker_path.c'):
                (staged / relative).write_text(read('src/startup/mldr/' + relative))
        config = read('src/include/darling-config.h.in')
        system_root = re.search(r'(?m)^#define SYSTEM_ROOT .+$', config)
        if not system_root:
            raise ValueError('missing source-tree SYSTEM_ROOT declaration')
        (work / 'darling-config.h').write_text(system_root[0] + '\n')
        environment = ''
        if descriptor_limits:
            bitmap = read('src/startup/mldr/socket_bitmap.h')
            environment += '#include <limits.h>\n' + re.search(r'(?m)^#define SOCKET_BITMAP_MAX_LIMIT .+$', bitmap)[0] + '\n'
            environment += descriptor_limits + function(source, 'pass_nofile_on_reexec')
        if dylinker_root:
            environment += '#include "dylinker_path.h"\n'
        (work / 'environment.inc').write_text(environment +
            function(source, 'process_special_env') + function(source, 'unset_special_env'))
        checkin = function(source, 'checkin_process', optional=True)
        startup_protocol = bool(function(source, 'admit_selected_startup', optional=True))
        startup_diagnostics = bool(function(source, 'selected_startup_failure', optional=True))
        exec_guard = '#include "exec_guard.h"' in source
        if exec_guard:
            (staged / 'exec_guard.h').write_text(read('src/startup/mldr/exec_guard.h'))
        standard_plan = exec_guard or bool(function(source, 'standard_descriptor_signal_mask', optional=True))
        image_protocol = bool(function(source, 'load_from_fd', optional=True))
        ptrauth_result = bool(re.search(r'static\s+bool\s+maybe_disable_ptrauth\(bool\s+arm64e\)', source))
        (work / 'registration.inc').write_text(checkin + function(source, 'setup_space'))
        retry = function(source, 'is_range_free', optional=True)
        if function(source, 'is_shared_region_free', optional=True):
            retry += '#if defined(__x86_64__)\n' + re.search(r'(?m)^#define SHARED_REGION_START .+$', source)[0] + '\n'
            retry += function(source, 'is_shared_region_free') + '#endif\n'
        retry += function(source, 'ensure_top_range_free') + function(source, 'reexec32', optional=True)
        if external_emulator:
            retry += function(source, 'host_runs_cputype') + function(source, 'env_get') + function(source, 'maybe_exec_external_emulator')
        (work / 'retry.inc').write_text(retry)
        (work / 'main.inc').write_text(function(source, 'main'))
        (work / 'termination.inc').write_text(function(threads, '__darling_thread_terminate'))
        choice = function(source, 'require_runnable_slice', optional=True)
        choice_sources = []
        if choice:
            for relative in ('slice_choice.h', 'slice_choice.c'):
                (staged / relative).write_text(read('src/startup/mldr/' + relative))
            choice_sources = [str(staged / 'slice_choice.c'), '-ldl']
            choice = ('#include <limits.h>\n#include "slice_choice.h"\nstatic uint32_t external_guest_cputype;\n' +
                      function(source, 'missing_backend') +
                      re.search(r'(?ms)^struct slice_check\s*\{.*?^\};', source)[0] + '\n' +
                      function(source, 'slice_may_run') + function(source, 'slice_seen_to_run') + choice)
        (work / 'image-load.inc').write_text(choice + function(source, 'load') +
            function(source, 'load_from_fd', optional=True) + function(source, 'load_fat'))
        (work / 'image-gate.inc').write_text(function(source, 'own_code_signing_state') +
            function(source, 'format_executable_hash', optional=True) +
            function(source, 'code_signing_problem') + function(source, 'code_signing_gate'))
        server = root / 'src/external/darlingserver'
        subprocess.run(['python3', '-B', str(server / 'scripts/generate-rpc-wrappers.py'),
                        str(work / 'darlingserver/rpc.h'), str(work / 'rpc-internal.h'),
                        str(work / 'rpc.c'), 'darlingserver/rpc.h'], check=True)
        command = shlex.split(args.cc) + ['-std=gnu11', '-g', '-O1', '-Wall', '-Wextra', '-Werror',
                   '-pthread', '-I' + str(work), '-I' + str(staged), '-I' + str(server / 'include'),
                   '-DMLDR_EXPLICIT_SLICE=' + ('1' if 'load64(int fd, off_t' in source else '0'),
                   '-DMLDR_HAS_PROTOCOL=' + ('1' if checkin else '0'),
                   '-DMLDR_HOST_CONTEXT=' + ('1' if 't_host_context' in threads else '0'),
                   '-DMLDR_HAS_STARTUP_PROTOCOL=' + ('1' if startup_protocol else '0'),
                   '-DMLDR_HAS_STARTUP_DIAGNOSTICS=' + ('1' if startup_diagnostics else '0'),
                   '-DMLDR_HAS_EXEC_GUARD=' + ('1' if exec_guard else '0'),
                   '-DMLDR_HAS_STANDARD_PLAN=' + ('1' if standard_plan else '0'),
                   '-DMLDR_HAS_IMAGE_PROTOCOL=' + ('1' if image_protocol else '0'),
                   '-DMLDR_HAS_INITIAL_IMAGE=' + ('1' if initial_image else '0'),
                   '-DMLDR_HAS_EXTERNAL_EMULATOR=' + ('1' if external_emulator else '0'),
                   '-DMLDR_HAS_PTRAUTH_RESULT=' + ('1' if ptrauth_result else '0')]
        sanitize = (['-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-sanitize-recover=undefined']
                    if args.sanitize else [])
        command += sanitize
        helper = [str(staged / 'interpreter_path.c'), str(staged / 'fat_slice.c')]
        if dylinker_root:
            helper.append(str(staged / 'dylinker_path.c'))
        if initial_image:
            helper.append(str(staged / 'initial_image.c'))
        if external_emulator:
            helper += [str(staged / 'emu/emu_external.c'), str(staged / 'exec_target.c')]
        subprocess.run(command + helper + [str(fixture), '-o', str(work / 'test')], check=True, timeout=30)
        # Keep the retry source beside the fixture in the private temporary directory.
        result = subprocess.run([str(work / 'test')], cwd=work, timeout=20)
        if args.sudo_parser:
            sudo_parser_controls(command, helper, fixture, work, args, sanitize, root)
        if args.sudo_host_cli:
            sudo_cli_controls(command, helper, fixture, work, args.sudo_host_cli)
        subprocess.run(command + helper + [str(fixture.with_name('exec_image.c')),
                       str(staged / 'image_protection.c'), *choice_sources,
                       '-o', str(work / 'image-test')], check=True, timeout=30)
        image_result = subprocess.run([str(work / 'image-test'), str(work)], timeout=20)
        descriptor_result = 0
        if function(source, 'capture_standard_descriptors', optional=True):
            (work / 'startup-descriptors.inc').write_text(function(source, 'capture_standard_descriptors') +
                function(source, 'standard_descriptor_signal_mask', optional=True) +
                function(source, 'validate_standard_plan_descriptor', optional=True) +
                function(source, 'selected_startup_failure', optional=True) +
                function(source, 'admit_selected_startup'))
            emulation = root / 'src/external/xnu/darling/src/libsystem_kernel/emulation'
            (work / 'darling').mkdir()
            (work / 'darling/emulation').symlink_to(emulation / 'include', target_is_directory=True)
            caller = (emulation / 'src/xnu_syscall/bsd/impl/process/execve.c').read_text()
            # Compile the normal caller without path-query test definitions.
            body = function(caller, 'execve_impl', optional=True) or function(caller, 'sys_execve_with_spawn_options')
            begin = body.index('size_t selected_root_length = 0;') + len('size_t selected_root_length = 0;')
            end = body.index('ret = dserver_rpc_mldr_path(', begin)
            (work / 'xnu-exec-route.inc').write_text(body[begin:end])
            subprocess.run(command + [str(fixture.with_name('exec_route.c')), '-o', str(work / 'route-test')],
                           check=True, timeout=30)
            subprocess.run([str(work / 'route-test')], check=True, timeout=10)
            (work / 'xnu-standard-descriptors.inc').write_text(function(caller, 'capture_standard_descriptors'))
            subprocess.run(command + ['-I' + str(emulation / 'include'),
                str(fixture.with_name('exec_startup_descriptors.c')), '-o', str(work / 'startup-test')],
                check=True, timeout=30)
            descriptor_result = subprocess.run([str(work / 'startup-test')], timeout=20).returncode
        metadata_result = 0
        if external_emulator:
            for bits in (64, 32):
                executable = work / ('metadata-' + str(bits))
                subprocess.run(command + ['-DMLDR_METADATA_32=' + str(int(bits == 32)),
                    str(fixture.with_name('stack_metadata.c')), '-o', str(executable)], check=True, timeout=30)
                metadata_result |= subprocess.run([str(executable)], timeout=15).returncode
        return result.returncode or image_result.returncode or descriptor_result or metadata_result


if __name__ == '__main__':
    raise SystemExit(main())
