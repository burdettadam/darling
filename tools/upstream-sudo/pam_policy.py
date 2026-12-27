#!/usr/bin/env python3
"""Stage and bind the production PAM policy selected by generated sudo config.

This supplies configuration only. It never provisions an account, loads a PAM
module, installs into a runtime, or asserts successful guest authentication.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys


POLICY = Path(__file__).resolve().parent / 'pam.d/sudo'
POLICY_SOURCE = 'tools/upstream-sudo/pam.d/sudo'
STACK = (
    ('auth', 'required', '/usr/lib/pam/pam_opendirectory.so.2'),
    ('account', 'required', '/usr/lib/pam/pam_opendirectory.so.2'),
    ('password', 'required', '/usr/lib/pam/pam_deny.so.2'),
    ('session', 'required', '/usr/lib/pam/pam_uwtmp.so.2'),
)


def required_modules():
    """Ordered unique module inventory of the reviewed service stack."""
    return tuple(dict.fromkeys(row[2] for row in STACK))


def checksum(data):
    return hashlib.sha256(data).hexdigest()


def configured_services(config):
    defines = {}
    for line in config.read_text().splitlines():
        match = re.fullmatch(r'\s*#\s*define\s+(HAVE_PAM|HAVE_PAM_LOGIN|NO_PAM_SESSION)\b\s*(.*?)\s*', line)
        if match:
            name, value = match.groups()
            if name in defines:
                raise ValueError('Duplicate PAM build definition: ' + name)
            defines[name] = value
    if defines.get('HAVE_PAM') != '1' or 'NO_PAM_SESSION' in defines:
        raise ValueError('Production sudo requires real PAM authentication and sessions')
    services = ['sudo']
    if 'HAVE_PAM_LOGIN' in defines:
        if defines['HAVE_PAM_LOGIN'] != '1':
            raise ValueError('Unsupported PAM login build definition')
        services.append('sudo-i')
    return services


def policy_bytes():
    data = POLICY.read_bytes()
    stack = tuple(tuple(line.split('#', 1)[0].split()) for line in data.decode().splitlines()
                  if line.split('#', 1)[0].strip())
    if stack != STACK:
        raise ValueError('Production sudo PAM policy differs from the reviewed real-module stack')
    return data


def plain_path(root, name):
    """Resolve a normalized relative PAM staging/input path under its root.

    Retain both the production stage root check and the fixture receipt's
    relative-path check. A missing final path is valid during preparation.
    """
    relative = PurePosixPath(name)
    if (not name or relative.is_absolute() or '..' in relative.parts or
            str(relative) != name or not relative.parts):
        raise ValueError('PAM paths must be normalized relative paths')
    if root.is_symlink() or not root.is_dir():
        raise ValueError('Expected an existing regular PAM directory')
    path = root
    for part in relative.parts:
        path = path / part
        if path.is_symlink():
            raise ValueError('PAM paths must not traverse symbolic links')
    return path


def expected_receipt(config):
    services = configured_services(config)
    data = policy_bytes()
    return {
        'format': 1, 'kind': 'sudo-production-pam', 'guest_execution': False,
        'authentication_qualified': False,
        'config_sha256': checksum(config.read_bytes()),
        'source': {'path': POLICY_SOURCE, 'sha256': checksum(data)},
        'configured_services': services,
        'services': {'etc/pam.d/' + name: {'sha256': checksum(data), 'mode': 0o644}
                     for name in services},
        'modules': sorted(required_modules()),
        'session_scope': 'utmpx accounting when PAM_TTY is supplied; no nonterminal accounting',
    }


def create_parents(root, path):
    """Create shared package directories below a private stage, preserving existing modes."""
    current = root
    for part in path.relative_to(root).parts:
        current /= part
        if not current.exists():
            current.mkdir(mode=0o755)
            current.chmod(0o755)


def stage_policy(stage, config, output):
    receipt = expected_receipt(config)
    targets = [plain_path(stage, name) for name in receipt['services']]
    if any(os.path.lexists(path) for path in (*targets, output)):
        raise ValueError('Refusing an occupied production PAM stage or receipt path')
    data = policy_bytes()
    for path in targets:
        create_parents(stage, path.parent)
        with path.open('xb') as stream:
            stream.write(data)
        path.chmod(0o644)
    with output.open('x') as stream:
        json.dump(receipt, stream, sort_keys=True, indent=2)
        stream.write('\n')
    return receipt


def verify_policy(stage, config, receipt_path):
    expected = expected_receipt(config)
    if json.loads(receipt_path.read_text()) != expected:
        raise ValueError('Production PAM receipt differs from the configured source policy')
    for name, record in expected['services'].items():
        path = plain_path(stage, name)
        metadata = path.lstat()
        if (not stat.S_ISREG(metadata.st_mode) or stat.S_IMODE(metadata.st_mode) != record['mode'] or
                checksum(path.read_bytes()) != record['sha256']):
            raise ValueError('Staged production PAM policy differs: /' + name)
    return expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('stage', 'verify'))
    parser.add_argument('--stage', type=Path, required=True)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    args = parser.parse_args()
    function = stage_policy if args.command == 'stage' else verify_policy
    print(json.dumps(function(args.stage, args.config, args.receipt), sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError) as error:
        sys.exit(str(error))
