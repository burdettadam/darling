#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Publish the fixed inert writable-store input into a fresh private work directory."""

import argparse
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys


CHECKOUT = Path(__file__).resolve().parents[3]
PROGRAMS = ('tools/install/complete-image-envelope.py',
            'tools/install/publish-image-generation.py',
            'cmake/guest-metadata-payloads.py')
CATALOG = 'writable.json'
METADATA_NAMES = (CATALOG, 'generation.manifest', 'payloads.manifest')
PAYLOADS = (('root/control', b'control\n'), ('root/object', b'before\n'))
MAX_RECEIPT = 16 * 1024
MAX_PROGRAM = 256 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True) + '\n').encode('ascii')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_new(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        os.fchmod(stream.fileno(), 0o600)
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def read_regular(path, maximum):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, 'rb') as stream:
        value = os.fstat(stream.fileno())
        require(stat.S_ISREG(value.st_mode) and value.st_size <= maximum, 'expected a bounded regular input')
        data = stream.read(maximum + 1)
        require(len(data) == value.st_size <= maximum, 'bounded input size changed')
        return data


def run_tool(program, arguments, *, json_receipt=False):
    result = subprocess.run([sys.executable, '-I', '-B', program, *arguments],
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'}, timeout=30)
    require(max(len(result.stdout), len(result.stderr)) <= MAX_RECEIPT, 'tool output exceeded its bound')
    if result.returncode != 0:
        reason = result.stderr.decode('utf-8', errors='replace').strip()
        try:
            failure = json.loads(result.stdout)
        except ValueError:
            failure = None
        if isinstance(failure, dict):
            reason = failure.get('reason') or failure.get('problem') or reason
        outcome = ' was blocked' if result.returncode == 2 else ' failed'
        raise ValueError(program.name + outcome + (': ' + str(reason)[:160] if reason else ''))
    if not json_receipt:
        return None
    value = json.loads(result.stdout)
    require(isinstance(value, dict), 'invalid tool receipt')
    return value


def author_stage(work, payload_producer, uid, gid):
    stage = work / 'stage'
    tree = stage / 'tree'
    metadata = stage / 'metadata'
    for directory in (stage, tree, metadata, tree / 'root'):
        directory.mkdir(mode=0o700)

    for name, data in PAYLOADS:
        write_new(tree / name, data)
    entries = [
        {'path': 'root', 'type': 'directory', 'uid': uid, 'gid': gid, 'mode': '0700'},
        {'path': 'root/control', 'type': 'file', 'uid': uid, 'gid': gid, 'mode': '0400'},
        {'path': 'root/object', 'type': 'file', 'uid': uid, 'gid': gid, 'mode': '0600'},
    ]
    catalog = encode({'format': 1, 'kind': 'darling-guest-metadata-declarations',
                      'component': 'writable', 'coverage': 'partial', 'runtime_admitted': False,
                      'entries': entries})
    write_new(metadata / CATALOG, catalog)
    generation = ('darling-guest-metadata-generation 1\n' + digest(catalog) + ' ' + CATALOG + '\n').encode('ascii')
    write_new(metadata / 'generation.manifest', generation)
    generation_sha256 = digest(generation)
    run_tool(payload_producer, ['--lower', tree, '--catalog-directory', metadata,
                                '--declarations', generation_sha256])
    payloads = read_regular(metadata / 'payloads.manifest', MAX_RECEIPT)
    require(json.loads(payloads) == {
        'format': 1, 'kind': 'darling-guest-payloads', 'declarations': generation_sha256,
        'files': [{'path': name, 'size': str(len(data)), 'sha256': digest(data)} for name, data in PAYLOADS],
    }, 'payload receipt differs from the fixed inert bytes')

    declarations = work / 'declarations.json'
    root = {'uid': uid, 'gid': gid, 'mode': '0700'}
    write_new(declarations, encode({
        'format': 1, 'kind': 'darling-complete-image-declarations', 'coverage': 'unverified',
        'installation_complete': False, 'runtime_admitted': False, 'root': root,
        'components': ['writable'], 'declarations_sha256': generation_sha256, 'regular_aliases': [],
    }))
    hashes = {CATALOG: digest(catalog), 'generation.manifest': generation_sha256,
              'payloads.manifest': digest(payloads)}
    return stage, declarations, root, entries, hashes


def load_publisher(program):
    spec = importlib.util.spec_from_file_location('writable_fixture_publisher', program)
    publisher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(publisher)
    return publisher


def publish_stage(program, stage, store, development):
    if not development:
        return run_tool(program, ['--staging', stage, '--store', store], json_receipt=True)

    # The production CLI has no ordinary-user mode. Reuse its separate,
    # explicitly untrusted development component only when requested.
    return load_publisher(program).publish_development_component(stage, store)


def verify_publication(publication, store, root, entries, hashes, development, staging_id):
    generation_id = publication.get('generation_id')
    trusted = not development
    require(isinstance(generation_id, str) and re.fullmatch(r'[0-9a-f]{32}', generation_id),
            'invalid publication generation ID')
    generation_path = store / ('generation-' + generation_id)
    require(publication.get('status') == 'published-unselected' and publication.get('published') is True and
            publication.get('selected') is False and publication.get('runtime_admitted') is False and
            publication.get('native_root_protection_observed') is trusted and
            publication.get('development_untrusted') is development and
            publication.get('generation_path') == str(generation_path) and
            publication.get('staging_id') == staging_id and publication.get('entries') == len(entries),
            'publication scope or trust differs from the requested fixture')

    raw = read_regular(generation_path / 'generation.json', MAX_RECEIPT)
    manifest = json.loads(raw)
    kind = 'darling-development-image-generation' if development else 'darling-installed-image-generation'
    require(isinstance(manifest, dict) and manifest.get('kind') == kind and
            manifest.get('root') == root and manifest.get('entries') == entries and
            manifest.get('regular_aliases') == [] and manifest.get('generation_id') == generation_id and
            manifest.get('staging_id') == staging_id and manifest.get('runtime_admitted') is False and
            manifest.get('native_root_protection_observed') is trusted and
            manifest.get('development_untrusted') is development and
            manifest.get('metadata_sha256') == hashes and publication.get('manifest_sha256') == digest(raw),
            'published manifest differs from the completed fixture')
    require({name: digest(read_regular(generation_path / 'metadata' / name, MAX_RECEIPT))
             for name in METADATA_NAMES} == hashes, 'published declaration or payload receipt changed')

    return {'format': 1, 'kind': 'darling-writable-fixture-publication', 'status': 'published-unselected',
            'published': True, 'selected': False, 'runtime_admitted': False,
            'native_root_protection_observed': trusted, 'development_untrusted': development,
            'generation_path': str(generation_path), 'generation_id': generation_id,
            'manifest_sha256': publication['manifest_sha256'], 'metadata_sha256': hashes}


def publish_fixture(work, uid, gid, *, development_untrusted=False):
    require(work.is_absolute() and work != work.parent and work.resolve(strict=True) == work and len(str(work)) < 4000,
            'work must be a fresh canonical absolute private directory')
    require(all(type(value) is int and 0 < value < 2**32 - 1 for value in (uid, gid)),
            'fixture UID and GID must be ordinary numeric IDs')
    uids, gids = os.getresuid(), os.getresgid()
    owner = os.geteuid(), os.getegid()
    require(uids == (owner[0],) * 3 and gids == (owner[1],) * 3 and
            (owner == (uid, gid) if development_untrusted else owner == (0, 0)),
            'publication requires native root, or exact ordinary IDs for explicit untrusted development')

    contract = load_publisher(CHECKOUT / 'tools/install/publish-image-generation.py')
    if not development_untrusted:
        contract.native_context()
    # Check native ancestry before authoring anything and retain the publisher's
    # exact physical directory chain through envelope, publication and readback.
    with contract.BoundDirectory(work, trusted=not development_untrusted, private=True) as scope:
        fcntl.flock(scope.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(not os.listdir(scope.fd), 'work must be empty')

        def revalidate():
            scope.revalidate()
            info = os.fstat(scope.fd)
            require((info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)) == (*owner, 0o700),
                    'private work directory changed during publication')

        revalidate()
        # The native publisher executes only its unchanged code copies under
        # the already-checked private working directory.
        code = work / 'code'
        for directory in (code, code / 'tools', code / 'tools/install', code / 'cmake'):
            directory.mkdir(mode=0o700)
        for name in PROGRAMS:
            write_new(code / name, read_regular(CHECKOUT / name, MAX_PROGRAM))
        envelope, publisher, producer = (code / name for name in PROGRAMS)
        revalidate()
        stage, declarations, root, entries, hashes = author_stage(work, producer, uid, gid)
        staging_id = secrets.token_hex(16)
        revalidate()
        completed = run_tool(envelope, ['--staging', stage, '--declarations', declarations,
                                        '--staging-id', staging_id], json_receipt=True)
        require(completed.get('status') == 'completed-unadmitted' and completed.get('completed') is True and
                completed.get('runtime_admitted') is False, 'fixture envelope did not complete unadmitted')
        revalidate()
        store = work / 'generations'
        store.mkdir(mode=0o700)
        publication = publish_stage(publisher, stage, store, development_untrusted)
        revalidate()
        receipt = verify_publication(publication, store, root, entries, hashes, development_untrusted, staging_id)
        revalidate()
        return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True, help='fresh empty private directory under protected ancestry')
    parser.add_argument('--uid', type=int, required=True)
    parser.add_argument('--gid', type=int, required=True)
    parser.add_argument('--development-untrusted', action='store_true',
                        help='use the ordinary, unselected publisher component for a local control')
    args = parser.parse_args()
    try:
        require(sys.flags.isolated and sys.dont_write_bytecode, 'invoke with python3 -I -B')
        receipt = publish_fixture(args.work, args.uid, args.gid, development_untrusted=args.development_untrusted)
        print(encode(receipt).decode('ascii'), end='')
        return 0
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        print(encode({'format': 1, 'kind': 'darling-writable-fixture-publication', 'status': 'failed',
                      'selected': False, 'runtime_admitted': False,
                      'error': str(error)[:256]}).decode('ascii'), end='')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
