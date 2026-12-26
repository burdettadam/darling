#!/usr/bin/env python3
"""Exercise the installer catalog and Server on independent private backing."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

here = Path(__file__).resolve().parent
server = here.parents[2] / 'src/external/darlingserver'
spec = importlib.util.spec_from_file_location('ownership_backing', here / 'backing.py')
backing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backing)


def populate(tree):
    root = tree / backing.FIXTURE
    links = root / 'links'
    links.mkdir(parents=True)
    root.chmod(0o755)
    links.chmod(0o777)
    for path in (root / 'lower', links / 'source'):
        path.write_bytes(backing.LOWER)
        path.chmod(0o666)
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


def build_check(work):
    sources = ('guest-metadata', 'protected-installation', 'startup-directories', 'filesystem-authority',
               'filesystem-path-context', 'filesystem-path-resolver', 'filesystem-records', 'filesystem-object', 'readable-object', 'utility')
    subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++17', '-Wall', '-Wextra', '-Werror', '-pthread',
                    '-I', server / 'include', '-I', server / 'internal-include', '-I', server / 'tests/host',
                    here / 'development-declarations.cpp', *(server / 'src' / (s + '.cpp') for s in sources),
                    *stat_objects(work, server, server.parent / 'xnu'),
                    '-lcrypto', '-lmount', '-o', work / 'check'], cwd=work, check=True)
    return work / 'check'


def check_installed_home(check):
    # Reuse the private, ordinary installer fixture. This directory has never
    # been started as a guest and requires no live runner or host privileges.
    controls = runpy.run_path(str(here.parent / 'pam-contracts/test-install.py'))
    fixture = controls['PrefixInstallation']()
    try:
        fixture.setUp()
        installer = controls['installer']
        plan = fixture.plan()
        state = installer.apply_transaction(plan, fixture.journal)
        scope = installer.verify_installed(plan, state, fixture.prefix, fixture.journal, home_scope=True)
        installer.seal_home_scope(fixture.journal, scope)
        installer.prepare_home_catalog(plan, state, fixture.prefix, fixture.journal, lambda: None)
        bundle = fixture.journal / 'home-catalog-input'
        seal = (fixture.journal / 'stopped-home-scope').read_bytes()
        expected = installer.catalog_receipt(bundle / 'metadata')
        receipt = json.loads((bundle / 'receipt.json').read_bytes())
        if seal != installer.home_scope_seal(scope) or set(os.listdir(bundle)) != {'metadata', 'receipt.json'} or receipt != {
            'format': 1, 'kind': 'darling-detached-home-catalog-input', 'runtime_admitted': False,
            'stopped_scope_sha256': hashlib.sha256(seal).hexdigest(), 'metadata_sha256': expected,
        }:
            raise ValueError('Detached input differs from the verified stopped scope')
        private = fixture.work / 'private'
        private.mkdir(mode=0o700)
        for name in ('stage', 'store', 'Users'):
            (private / name).mkdir(mode=0o700)
        subprocess.run([check, '--installed-home', expected['generation.manifest'], expected['payloads.manifest']],
                       cwd=fixture.work, check=True)
        if installer.verify_installed(plan, state, fixture.prefix, fixture.journal, home_scope=True) != scope:
            raise ValueError('Detached authority changed the installed home scope')
        installer.restore_transaction(plan, fixture.journal)
        fixture.originals_equal()
        print('PASS: detached authority preserved the installed home and account originals')
    finally:
        fixture.doCleanups()


if not os.getuid() or not os.getgid():
    raise SystemExit('Requires an ordinary native user')
if sys.argv[1:] not in ([], ['--installed-home']):
    raise SystemExit('Usage: development-declarations.py [--installed-home]')
with tempfile.TemporaryDirectory(prefix='ownership-declarations-') as tmp:
    work = Path(tmp)
    check = build_check(work)
    if sys.argv[1:]:
        check_installed_home(check)
        raise SystemExit(0)
    for name in ('store', 'stage', 'metadata'):
        (work / name).mkdir(mode=0o700)
    populate(work / 'producer')
    receipt, _ = backing.lower_declarations(work / 'producer', expected_owner=(os.getuid(), os.getgid()))
    for key, name in (('catalog', 'ownership.json'), ('generation', 'generation.manifest'),
                      ('payloads', 'payloads.manifest')):
        (work / 'metadata' / name).write_bytes(receipt[key].encode('ascii'))
    (work / 'private/opt').mkdir(parents=True, mode=0o700)
    expected = [hashlib.sha256(receipt[key].encode('ascii')).hexdigest()
                for key in ('generation', 'payloads')]
    subprocess.run([check, *expected], cwd=work, check=True)
