#!/usr/bin/env python3
"""Link the parser fixture for Darwin and compare symbols with the unstripped CLI."""
import os
from pathlib import Path
import subprocess
import tempfile


def symbols(path, flag):
    output = subprocess.check_output(['llvm-nm', '-j', flag, path], text=True, timeout=15)
    return set(output.splitlines())


def check_link(cli, probe, objects):
    # Check both sides explicitly. A missing symbol must not count as local.
    needed = set().union(*(symbols(obj, '-u') for obj in objects))
    required = {'_getopt_long', '_getprogname', '_getenv', '_process_hooks_getenv'}
    if not required <= needed:
        raise ValueError(f'unexpected parser inputs, missing {sorted(required - needed)}')
    imported = needed & symbols(cli, '-u')
    local = needed - imported
    if not {'_getenv', '_process_hooks_getenv'} <= local:
        raise ValueError('expected sudo environment hooks in the CLI')
    for path in (cli, probe):
        definitions = symbols(path, '--defined-only')
        missing = (local | {'_parse_args', '_main'}) - definitions
        if missing:
            raise ValueError(f'{path.name}: missing definitions {sorted(missing)}')
    changed = imported ^ (needed & symbols(probe, '-u'))
    if changed:
        raise ValueError(f'parser import differences {sorted(changed)}')
    print(f'Darwin parser and hooks: {len(needed)} references '
          f'({len(local)} local, {len(imported)} imported), link only')


def main():
    source = Path(os.environ['SUDO_SRC']).resolve(strict=True)
    build = Path(os.environ['BUILD_DIR']).resolve(strict=True)
    root = Path(os.environ['DARLING_PREFIX']).resolve(strict=True) / 'libexec/darling'
    compiler = Path(os.environ['DARLING_SRC']) / 'tools/upstream-sudo/darling-clang'
    includes = ['-I' + str(p) for p in (source / 'include', build, build / 'src', source / 'src')]
    # The CLI provides getenv itself. Omitting these hook objects can still
    # produce a successful link against the system implementation.
    objects = [build / 'src' / name for name in ('parse_args.o', 'env_hooks.o', 'hooks.o')]
    with tempfile.TemporaryDirectory() as tmp:
        probe = Path(tmp) / 'parse-only'
        subprocess.run([compiler, '-std=gnu11', '-Wall', '-Wextra', '-Werror', *includes,
                        '-DMLDR_TARGET_SUDO_ARGS', Path(__file__).with_name('sudo_args.c'),
                        *objects, build / 'lib/util/.libs/libsudo_util.0.dylib',
                        f'-Wl,-syslibroot,{root}', '-o', probe], check=True, timeout=30)
        check_link(build / 'src/.libs/sudo', probe, objects)


if __name__ == '__main__':
    main()
