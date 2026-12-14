#!/usr/bin/env python3
"""Compile actual loader bodies and stack builder with controlled native boundaries."""
from pathlib import Path
import argparse
import os
import re
import shlex
import subprocess
import tempfile


def function(source, name, optional=False):
    # Mask comments/literals without moving offsets; extract the complete
    # definition, never a prototype or a hand-written replacement body.
    token = r'/\*[\s\S]*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\''
    masked = re.sub(token, lambda match: re.sub(r'[^\n]', ' ', match[0]), source)
    match = re.search(r'(?m)^[^\n;{}]*\b' + re.escape(name) + r'\([^;{}]*\)\s*\{', masked)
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


def sudo_parser_controls(command, helper, fixture, work, cc, sanitize, paths):
    """Feed the ordinary 64-bit stack to a configured host sudo parser only."""
    source, build = (path.resolve(strict=True) for path in paths)
    includes = ['-I' + str(path) for path in (source / 'include', build, build / 'src', source / 'src')]
    objects = []
    for path in (source / 'src/parse_args.c', fixture.with_name('sudo_args.c')):
        obj = work / (path.stem + '.o')
        subprocess.run(shlex.split(cc) + ['-std=gnu11', '-g', '-O1'] + sanitize + includes +
                       ['-c', str(path), '-o', str(obj)], check=True, timeout=30)
        objects.append(str(obj))
    binary = work / 'sudo-parser-test'
    subprocess.run(command + helper + ['-DMLDR_TEST_SUDO_ARGS', str(fixture)] + objects +
                   [str(build / 'lib/util/.libs/libsudo_util.a'), '-o', str(binary)], check=True, timeout=30)

    def parse(*args):
        result = subprocess.run(['mldr!/guest/sudo', 'sudo', *args], executable=binary,
                                stdout=subprocess.PIPE, env={**os.environ, 'LC_ALL': 'C'},
                                timeout=10, check=True)
        return result.stdout

    for flag in ('-h', '--help'):
        output = parse(flag)
        if b'usage: sudo ' not in output or b'--version' not in output:
            raise ValueError('missing host parser help for ' + flag)
    tail = ('/guest/echo', '', 'two words', 'a\tb', 'café', '--version', 'A=literal')
    cases = [
        (('-V',), 'version', 2, '', ()),
        (('--version',), 'version', 2, '', ()),
        (tail, 'run', 1, '', ()),
        (('-n', '--', *tail), 'noninteractive', 3, '', ()),
        (('--', 'A=literal', '-h'), 'run', 2, '', ()),
        (('-D', '/guest/test dir', *tail), 'run', 3, '/guest/test dir', ()),
        (('--chdir=/guest/test dir', *tail), 'run', 2, '/guest/test dir', ()),
        (('A=first', '--non-interactive', 'B=two words', *tail), 'noninteractive', 4, '',
         ('A=first', 'B=two words')),
    ]
    for args, mode, offset, directory, extra in cases:
        expected = (mode, str(offset), directory, *args[offset - 1:], *extra)
        if parse(*args) != b''.join(os.fsencode(text) + b'\0' for text in expected):
            raise ValueError(f'host parser mode or vectors differ for {args!r}')
    print(f'loader sudo parser checks={len(cases) + 2} (host only)')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--cc', default=os.environ.get('CC_FOR_BUILD', 'cc'))
    parser.add_argument('--sanitize', action='store_true')
    parser.add_argument('--sudo-parser', nargs=2, type=Path, metavar=('SOURCE', 'HOST_BUILD'),
                        help='also check a host-configured upstream sudo parser, without running sudo')
    parser.add_argument('--baseline', help='read exact root commit files without moving the checkout')
    args = parser.parse_args()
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
        for relative in ['loader.h', 'stack.c', 'elfcalls/elfcalls.h', 'fat_slice.h', 'fat_slice.c',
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
        config = read('src/include/darling-config.h.in')
        system_root = re.search(r'(?m)^#define SYSTEM_ROOT .+$', config)
        if not system_root:
            raise ValueError('missing source-tree SYSTEM_ROOT declaration')
        (work / 'darling-config.h').write_text(system_root[0] + '\n')
        (work / 'environment.inc').write_text(function(source, 'process_special_env') + function(source, 'unset_special_env'))
        checkin = function(source, 'checkin_process', optional=True)
        startup_protocol = bool(function(source, 'admit_selected_startup', optional=True))
        startup_diagnostics = bool(function(source, 'selected_startup_failure', optional=True))
        standard_plan = bool(function(source, 'standard_descriptor_signal_mask', optional=True))
        image_protocol = bool(function(source, 'load_from_fd', optional=True))
        ptrauth_result = bool(re.search(r'static\s+bool\s+maybe_disable_ptrauth\(bool\s+arm64e\)', source))
        (work / 'registration.inc').write_text(checkin + function(source, 'setup_space'))
        retry = function(source, 'ensure_top_range_free') + function(source, 'reexec32', optional=True)
        if external_emulator:
            retry += function(source, 'host_runs_cputype') + function(source, 'env_get') + function(source, 'maybe_exec_external_emulator')
        (work / 'retry.inc').write_text(retry)
        (work / 'main.inc').write_text(function(source, 'main'))
        (work / 'termination.inc').write_text(function(threads, '__darling_thread_terminate'))
        (work / 'image-load.inc').write_text(function(source, 'load') +
            function(source, 'load_from_fd', optional=True) + function(source, 'load_fat'))
        (work / 'image-gate.inc').write_text(function(source, 'own_code_signing_state') +
            function(source, 'code_signing_problem') + function(source, 'code_signing_gate'))
        server = root / 'src/external/darlingserver'
        subprocess.run(['python3', '-B', str(server / 'scripts/generate-rpc-wrappers.py'),
                        str(work / 'darlingserver/rpc.h'), str(work / 'rpc-internal.h'),
                        str(work / 'rpc.c'), 'darlingserver/rpc.h'], check=True)
        command = shlex.split(args.cc) + ['-std=gnu11', '-g', '-O1', '-Wall', '-Wextra', '-Werror',
                   '-pthread', '-I' + str(work), '-I' + str(staged), '-I' + str(server / 'include'),
                   '-DMLDR_HAS_PROTOCOL=' + ('1' if checkin else '0'),
                   '-DMLDR_HAS_STARTUP_PROTOCOL=' + ('1' if startup_protocol else '0'),
                   '-DMLDR_HAS_STARTUP_DIAGNOSTICS=' + ('1' if startup_diagnostics else '0'),
                   '-DMLDR_HAS_STANDARD_PLAN=' + ('1' if standard_plan else '0'),
                   '-DMLDR_HAS_IMAGE_PROTOCOL=' + ('1' if image_protocol else '0'),
                   '-DMLDR_HAS_INITIAL_IMAGE=' + ('1' if initial_image else '0'),
                   '-DMLDR_HAS_EXTERNAL_EMULATOR=' + ('1' if external_emulator else '0'),
                   '-DMLDR_HAS_PTRAUTH_RESULT=' + ('1' if ptrauth_result else '0')]
        sanitize = (['-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-sanitize-recover=undefined']
                    if args.sanitize else [])
        command += sanitize
        helper = [str(staged / 'initial_image.c')] if initial_image else []
        if external_emulator:
            helper += [str(staged / 'emu/emu_external.c'), str(staged / 'exec_target.c')]
        subprocess.run(command + helper + [str(fixture), '-o', str(work / 'test')], check=True, timeout=30)
        result = subprocess.run([str(work / 'test')], timeout=20)
        if args.sudo_parser:
            sudo_parser_controls(command, helper, fixture, work, args.cc, sanitize, args.sudo_parser)
        subprocess.run(command + helper + [str(fixture.with_name('exec_image.c')),
                       str(staged / 'fat_slice.c'), str(staged / 'image_protection.c'),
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
