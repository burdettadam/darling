#!/usr/bin/env python3
"""Same-job preprocessor cache for the two isolated native filesystem suites.

Only audited compiler-driver arguments are split. Unknown invocations run the
original compiler unchanged. Final executables are always linked anew.
"""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

COMPILERS = {'cc': '/usr/bin/cc', 'cxx': '/usr/bin/c++'}
SOURCE_SUFFIXES = {'.c', '.cc', '.cpp', '.cxx', '.C'}


def split_plan(args, scratch):
    """Return compile flags, source indices and output, or no safe split."""
    sources, flags, output = [], [], None
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == '-o' or arg == '-isystem':
            if i + 1 >= len(args) or not Path(args[i + 1]).is_absolute():
                return None
            if arg == '-o':
                if output is not None:
                    return None
                output = Path(args[i + 1])
            else:
                flags.extend(args[i:i + 2])
            i += 2
            continue
        if arg.startswith(('-Wl,', '-l')):
            # Preserve these in their original positions in the final link.
            if not re.fullmatch(r'-Wl,(?:--wrap=[A-Za-z0-9_]+,?)+|-lcrypto', arg):
                return None
        elif (arg in ('-g', '-pthread', '-fno-omit-frame-pointer', '-fno-sanitize-recover=undefined')
              or re.fullmatch(r'-O[0-3]|-std=(?:c\+\+17|gnu11)|-fsanitize=(?:address,undefined|undefined)', arg)
              or arg.startswith(('-I/', '-D')) or re.fullmatch(r'-Wall|-Wextra|-Werror|-Wno-[a-z0-9-]+', arg)):
            flags.append(arg)
        elif Path(arg).is_absolute() and Path(arg).suffix in SOURCE_SUFFIXES:
            sources.append(i)
        elif not (Path(arg).is_absolute() and Path(arg).suffix == '.o'):
            return None
        i += 1
    if not sources or output is None or not output.parent.resolve().is_relative_to(scratch.resolve()):
        return None
    return flags, sources, output


def split_compile(compiler, args, scratch, cache_prefix, *, environment=None):
    plan = split_plan(args, scratch)
    if plan is None:
        return subprocess.call([compiler, *args], env=environment)
    flags, sources, output = plan
    link = list(args)
    with tempfile.TemporaryDirectory(prefix='native-objects-', dir=output.parent) as directory:
        for ordinal, index in enumerate(sources):
            obj = str(Path(directory) / f'{ordinal}.o')
            result = subprocess.call([*cache_prefix, compiler, *flags, '-c', args[index], '-o', obj],
                                     env=environment)
            if result:
                return result
            link[index] = obj
        return subprocess.call([compiler, *link], env=environment)


def main(argv):
    mode, *args = argv
    compiler = COMPILERS[mode]
    scratch = Path(os.environ['TMPDIR']).resolve(strict=True)
    config = Path(os.environ['CI_NATIVE_CACHE_CONFIG']).resolve(strict=True)
    runner = Path(os.environ['RUNNER_TEMP']).resolve(strict=True)
    if not config.is_relative_to(runner) or not config.is_file():
        raise ValueError('native cache configuration must be private to this hosted job')
    # Do not inherit user/global cache overrides. The fresh config selects
    # content-checked compiler hashing and preprocessor mode, no sloppiness.
    env = {key: value for key, value in os.environ.items() if not key.startswith('CCACHE_')}
    env['CCACHE_CONFIGPATH'] = str(config)
    cache = ['/usr/bin/ccache']
    if '-c' in args:
        return subprocess.call([*cache, compiler, *args], env=env)
    return split_compile(compiler, args, scratch, cache, environment=env)


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
