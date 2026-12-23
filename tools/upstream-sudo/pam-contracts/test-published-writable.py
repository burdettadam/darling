#!/usr/bin/env python3
"""Ordinary native integration of the untrusted publisher and detached store."""
import errno
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
SERVER = HERE.parents[2] / 'src/external/darlingserver'


def compile_probe(target, compiler=None):
    sources = ('filesystem-authority', 'filesystem-records', 'filesystem-object', 'readable-object',
               'filesystem-path-context', 'filesystem-path-resolver', 'utility', 'guest-metadata',
               'protected-installation', 'startup-directories')
    subprocess.run([compiler or os.environ.get('CXX', 'c++'), '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror',
                    '-pthread', '-I', SERVER / 'include', '-I', SERVER / 'internal-include',
                    HERE / 'check-writable-store.cpp', HERE / 'test-published-writable.cpp',
                    *(SERVER / 'src' / (name + '.cpp') for name in sources), '-lcrypto', '-o', target],
                   check=True, timeout=120)


def publish(directory, uid):
    directory.mkdir(mode=0o700)
    result = subprocess.run([sys.executable, '-I', '-B', HERE / 'publish-writable-fixture.py',
                             '--work', directory, '--uid', str(uid), '--gid', str(os.getgid()),
                             '--development-untrusted'], check=True, stdout=subprocess.PIPE, timeout=30)
    receipt = json.loads(result.stdout)
    if (receipt['kind'] != 'darling-writable-fixture-publication' or
            receipt['status'] != 'published-unselected' or
            receipt['runtime_admitted'] is not False or receipt['selected'] is not False or
            receipt['development_untrusted'] is not True or receipt['native_root_protection_observed'] is not False):
        raise ValueError('Published receipt exceeds the ordinary development scope')
    metadata = Path(receipt['generation_path']) / 'metadata'
    digests = receipt['metadata_sha256']
    return metadata, digests['generation.manifest'], digests['payloads.manifest']


def expect(probe, arguments, error=0):
    result = subprocess.run([probe, *arguments], stdout=subprocess.PIPE, text=True, timeout=15, check=False)
    if (result.returncode, result.stdout) != (int(error != 0), f'{-error}\n'):
        raise ValueError(f'Detached {arguments[0]} returned unexpected status {result.returncode}: {result.stdout!r}')


def alternate(digest):
    return ('0' if digest[0] != '0' else '1') + digest[1:]


def main():
    uid = os.getuid()
    if not uid or not os.getgid() or os.getgroups():
        raise SystemExit('Run with ordinary native IDs, cleared groups and no-new-privileges')
    os.umask(0o077)
    with tempfile.TemporaryDirectory(prefix='published-writable-') as temporary:
        work = Path(temporary)
        aperture = work / 'aperture'
        for name in ('root', 'stage', 'store'):
            (aperture / name).mkdir(parents=True, mode=0o700)
        writable, control = aperture / 'root/object', aperture / 'root/control'
        writable.write_bytes(b'before\n')
        control.write_bytes(b'control\n')
        selected = publish(work / 'selected', uid)
        incomplete = work / 'incomplete'
        incomplete.mkdir()
        for name in ('generation.manifest', 'payloads.manifest'):
            shutil.copyfile(selected[0] / name, incomplete / name)
        probe = work / 'probe'
        compile_probe(probe)
        metadata, declarations, payloads = selected
        for selection, error in (
            ((metadata, alternate(declarations), payloads), errno.ESTALE),
            ((metadata, declarations, alternate(payloads)), errno.ESTALE),
            ((incomplete, declarations, payloads), errno.ENOENT),
        ):
            expect(probe, ('seed', aperture, *selection), error)
            if (any((aperture / 'store').iterdir()) or any((aperture / 'stage').iterdir()) or
                    writable.read_bytes() != b'before\n' or control.read_bytes() != b'control\n'):
                raise ValueError('A rejected publication changed the writable fixture')
        expect(probe, ('seed', aperture, *selected))
        expect(probe, ('resume', aperture))
        if writable.read_bytes() != b'after!\n' or control.read_bytes() != b'control\n':
            raise ValueError('The ordinary detached store has unexpected fixture bytes')
    print('Untrusted publication, independent digest and scope checks, write/close and reload passed.')


if __name__ == '__main__':
    main()
