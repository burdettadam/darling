#!/usr/bin/env python3
"""Exercise the installer catalog and Server on independent private backing."""
import hashlib
import importlib.util
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

here = Path(__file__).resolve().parent
server = here.parents[2] / 'src/external/darlingserver'
spec = importlib.util.spec_from_file_location('ownership_backing', here / 'backing.py')
backing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backing)


def populate(tree, private):
    root = tree / backing.FIXTURE
    links = root / 'links'
    links.mkdir(parents=True)
    root.chmod(0o700 if private else 0o755)
    links.chmod(0o700 if private else 0o777)
    for path in (root / 'lower', links / 'source'):
        path.write_bytes(backing.LOWER)
        path.chmod(0o600 if private else 0o666)
    os.link(links / 'source', links / 'alias')


def stat_objects(work, server, xnu):
    # Use XNU's layout fixture and real converters. Never include these
    # declarations when compiling the Linux filesystem implementation.
    layout = runpy.run_path(str(xnu / 'darling/tests/recorded-stat/layout.py'))
    declarations, mode = layout['fixture_stat_declarations'](xnu)
    emulation = xnu / 'darling/src/libsystem_kernel/emulation'
    include = work / 'include'
    (include / 'darling').mkdir(parents=True)
    (include / 'darling/emulation').symlink_to(emulation / 'include')
    (include / 'sys').mkdir()
    (include / 'sys/stat.h').write_text(
        '#pragma once\n#include <stdint.h>\n#include <time.h>\n#define _DARWIN_C_SOURCE 1\n'
        + mode + '\n' + declarations + '\n')
    objects = []
    for source in (emulation / 'src/conversion/stat/recorded.c', here / 'development-stat.c'):
        obj = work / (source.stem + '.o')
        subprocess.run([os.environ.get('CC', 'cc'), '-std=gnu11', '-Wall', '-Wextra', '-Werror',
                        '-I', include, '-I', server / 'include', '-c', source, '-o', obj], check=True)
        objects.append(obj)
    return objects


if not os.getuid() or not os.getgid():
    raise SystemExit('Requires an ordinary native user')
with tempfile.TemporaryDirectory(prefix='ownership-declarations-') as tmp:
    work = Path(tmp)
    for name in ('store', 'stage', 'metadata'):
        (work / name).mkdir(mode=0o700)
    populate(work / 'producer', False)
    receipt, _ = backing.lower_declarations(work / 'producer', expected_owner=(os.getuid(), os.getgid()))
    for key, name in (('catalog', 'ownership.json'), ('generation', 'generation.manifest'),
                      ('payloads', 'payloads.manifest')):
        (work / 'metadata' / name).write_bytes(receipt[key].encode('ascii'))
    populate(work / 'private', True)
    sources = ('guest-metadata', 'protected-installation', 'startup-directories', 'filesystem-authority',
               'filesystem-path-context', 'filesystem-path-resolver', 'filesystem-records', 'filesystem-object', 'readable-object', 'utility')
    subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-pthread',
                    '-I', server / 'include', '-I', server / 'internal-include', '-I', server / 'tests/host',
                    here / 'development-declarations.cpp', *(server / 'src' / (s + '.cpp') for s in sources),
                    *stat_objects(work, server, server.parent / 'xnu'),
                    '-lcrypto', '-o', work / 'check'], cwd=work, check=True)
    expected = [hashlib.sha256(receipt[key].encode('ascii')).hexdigest()
                for key in ('generation', 'payloads')]
    subprocess.run([work / 'check', *expected], cwd=work, check=True)
