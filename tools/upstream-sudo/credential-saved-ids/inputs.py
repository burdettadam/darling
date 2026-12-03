#!/usr/bin/env python3
"""Observe exact saved-ID probe inputs; this is not guest execution evidence."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

IMAGE_LIMIT = 32 * 1024 * 1024
RECEIPT_LIMIT = 64 * 1024 * 1024
GUEST_IMAGE = '/opt/darling-privilege-contracts/credential-saved-ids'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(value):
    return {name: getattr(value, 'st_' + name) for name in
            ('dev', 'ino', 'mode', 'uid', 'gid', 'size', 'mtime_ns', 'ctime_ns')}


def read_regular(path, limit):
    require(path.is_absolute() and str(path) == os.path.normpath(str(path)),
            'Input path must be canonical and absolute')
    parent = os.open('/', os.O_PATH | os.O_DIRECTORY | os.O_CLOEXEC)
    descriptor = None
    try:
        for part in path.parts[1:-1]:
            replacement = os.open(part, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC,
                                  dir_fd=parent)
            os.close(parent)
            parent = replacement
        descriptor = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC,
                             dir_fd=parent)
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= limit,
                'Input must be a bounded nonempty regular file')
        pieces = []
        size = 0
        while True:
            block = os.read(descriptor, min(65536, limit - size + 1))
            if not block:
                break
            pieces.append(block)
            size += len(block)
            require(size <= limit, 'Input exceeds its size limit')
        require(size == before.st_size and identity(before) == identity(os.fstat(descriptor)) and
                identity(before) == identity(os.stat(path.name, dir_fd=parent, follow_symlinks=False)),
                'Input changed while being observed')
        return b''.join(pieces), identity(before)
    finally:
        if descriptor is not None:
            os.close(descriptor)
        os.close(parent)


def observe(built, installed, runtime_receipt, decision_receipt, source_sha):
    require(re.fullmatch('[a-f0-9]{40}', source_sha), 'Expected the exact source commit')
    decision_data, unused = read_regular(decision_receipt, RECEIPT_LIMIT)
    decision = json.loads(decision_data)
    require(isinstance(decision, dict) and decision.get('format') == 1 and
            decision.get('kind') == 'paired-id-development-decision' and
            decision.get('source_sha') == source_sha and
            decision.get('review_status') == 'approved-development' and
            decision.get('development_rule_approved') is True and
            decision.get('runtime_qualified') is False and decision.get('native_target_qualified') is False,
            'Probe input requires its matching development decision receipt')
    runtime_data, unused = read_regular(runtime_receipt, RECEIPT_LIMIT)
    runtime = json.loads(runtime_data)
    require(isinstance(runtime, dict) and isinstance(runtime.get('darling'), dict) and
            runtime['darling'].get('commit') == source_sha, 'Runtime receipt belongs to another candidate')
    built_data, built_identity = read_regular(built, IMAGE_LIMIT)
    installed_data, installed_identity = read_regular(installed, IMAGE_LIMIT)
    require(built_data[:4] == b'\xcf\xfa\xed\xfe' and installed_data == built_data,
            'Installed probe differs from the signed Mach-O build output')
    require((installed_identity['uid'], installed_identity['gid'],
             stat.S_IMODE(installed_identity['mode'])) == (0, 0, 0o6755),
            'Installed probe lacks the root:root mode-6755 backing precondition')
    require((built_identity['dev'], built_identity['ino']) !=
            (installed_identity['dev'], installed_identity['ino']),
            'The installed probe must be a distinct copied object')
    return {
        'format': 1, 'kind': 'saved-id-probe-inputs', 'source_sha': source_sha,
        'runtime_inputs_sha256': hashlib.sha256(runtime_data).hexdigest(),
        'decision_receipt_sha256': hashlib.sha256(decision_data).hexdigest(),
        'guest_image': GUEST_IMAGE, 'built_path': str(built), 'installed_path': str(installed),
        'built_identity': built_identity, 'installed_identity': installed_identity,
        'image_sha256': hashlib.sha256(built_data).hexdigest(),
        'guest_executed': False, 'runtime_qualified': False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('built', 'installed', 'runtime-receipt', 'decision-receipt'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--source-sha', required=True)
    args = parser.parse_args()
    print(json.dumps(observe(args.built, args.installed, args.runtime_receipt,
                             args.decision_receipt, args.source_sha), indent=2, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError) as error:
        sys.exit(str(error))
