#!/usr/bin/env python3
"""Exercise the installer catalog and Server on independent private backing."""
import hashlib
import importlib.util
import os
from pathlib import Path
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
                    '-lcrypto', '-o', work / 'check'], cwd=work, check=True)
    expected = [hashlib.sha256(receipt[key].encode('ascii')).hexdigest()
                for key in ('generation', 'payloads')]
    subprocess.run([work / 'check', *expected], cwd=work, check=True)
