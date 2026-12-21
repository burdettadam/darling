#!/usr/bin/env python3
"""Exercise generated startup RPC through the production native loader hooks."""
from pathlib import Path
import argparse
import os
import shlex
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--cc', default=os.environ.get('CC_FOR_BUILD', 'cc'))
    parser.add_argument('--baseline', help='read the production hook header from an exact root commit')
    args = parser.parse_args()
    root = args.source_root.resolve()
    server = root / 'src/external/darlingserver'
    compiler = shlex.split(args.cc)
    with tempfile.TemporaryDirectory(prefix='darling-startup-transport-') as temporary:
        work = Path(temporary)
        subprocess.run(['python3', '-B', str(server / 'scripts/generate-rpc-wrappers.py'),
                        str(work / 'darlingserver/rpc.h'), str(work / 'rpc-internal.h'),
                        str(work / 'rpc.c'), '"darlingserver/rpc.h"'], check=True, timeout=30)
        subprocess.run(compiler + [str(root / 'src/startup/rtsig.c'),
                                   '-o', str(work / 'rtsig')], check=True, timeout=30)
        subprocess.run([str(work / 'rtsig'), str(work / 'rtsig.h')], check=True, timeout=5)
        hooks = root / 'src/startup/mldr/resources/dserver-rpc-defs.h'
        if args.baseline:
            hooks = work / 'baseline-dserver-rpc-defs.h'
            hooks.write_bytes(subprocess.check_output(['git', '-C', str(root), 'show',
                args.baseline + ':src/startup/mldr/resources/dserver-rpc-defs.h']))
        includes = ['-I' + str(work), '-I' + str(server / 'include'),
                    '-I' + str(root / 'src/startup/mldr')]
        architecture_selector = 'mldr_rpc_architecture' in hooks.read_text()
        # Match mldr_dserver_rpc: compile the complete generated translation
        # unit with the real production header force-included, not a test hook.
        subprocess.run(compiler + ['-std=gnu11', '-O1', '-pthread'] + includes +
            ['-include', str(hooks), '-c', str(work / 'rpc.c'), '-o', str(work / 'rpc.o')],
            check=True, timeout=30)
        subprocess.run(compiler + ['-std=gnu11', '-g', '-O1', '-Wall', '-Wextra', '-Werror',
            '-Wno-unused-parameter', '-Wno-unused-function', '-Wno-sign-compare',
            '-Wno-attributes', '-pthread'] + includes +
            ['-DMLDR_RPC_HOOKS_HEADER="' + str(hooks) + '"',
            '-DMLDR_RPC_ARCHITECTURE_SELECTOR=' + str(int(architecture_selector)),
            str(Path(__file__).with_name('startup_transport.c')), str(work / 'rpc.o'),
            '-o', str(work / 'test')],
            check=True, timeout=30)
        return subprocess.run([str(work / 'test')], timeout=15).returncode


if __name__ == '__main__':
    raise SystemExit(main())
