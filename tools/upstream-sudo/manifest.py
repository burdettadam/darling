#!/usr/bin/env python3
"""Record/verify a source and installed-runtime receipt for an upstream sudo build.

Run check-sources before configuring a build to validate both pinned checkouts
and all nested gitlinks. Create the receipt after building and installing.
Hashes detect changes between those steps; they do not attest who built a file.
"""
import argparse
import hashlib
from itertools import chain
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys


# Guest load commands reachable from sudo, libsudo_util and sudoers.so.
# check-sudo-parser-link.py --sudoers checks this list against the build.
# Keep receipt verification independent of LLVM and of the files being verified.
GUEST_DYLIBS = (
    '/usr/lib/libSystem.B.dylib',
    '/usr/lib/libc++.1.dylib',
    '/usr/lib/libc++abi.dylib',
    '/usr/lib/libcrypto.46.dylib',
    '/usr/lib/libobjc.A.dylib',
    '/usr/lib/libpam.2.dylib',
    '/usr/lib/libresolv.9.dylib',
    '/usr/lib/libssl.48.dylib',
    '/usr/lib/libutil1.0.dylib',
    '/usr/lib/libz.1.dylib',
    '/usr/lib/system/libcache.dylib',
    '/usr/lib/system/libcommonCrypto.dylib',
    '/usr/lib/system/libcompiler_rt.dylib',
    '/usr/lib/system/libcopyfile.dylib',
    '/usr/lib/system/libcorecrypto.dylib',
    '/usr/lib/system/libdispatch.dylib',
    '/usr/lib/system/libdyld.dylib',
    '/usr/lib/system/libkeymgr.dylib',
    '/usr/lib/system/liblaunch.dylib',
    '/usr/lib/system/libmacho.dylib',
    '/usr/lib/system/libquarantine.dylib',
    '/usr/lib/system/libremovefile.dylib',
    '/usr/lib/system/libsystem_asl.dylib',
    '/usr/lib/system/libsystem_blocks.dylib',
    '/usr/lib/system/libsystem_c.dylib',
    '/usr/lib/system/libsystem_configuration.dylib',
    '/usr/lib/system/libsystem_containermanager.dylib',
    '/usr/lib/system/libsystem_coreservices.dylib',
    '/usr/lib/system/libsystem_coretls.dylib',
    '/usr/lib/system/libsystem_darwin.dylib',
    '/usr/lib/system/libsystem_dnssd.dylib',
    '/usr/lib/system/libsystem_duct.dylib',
    '/usr/lib/system/libsystem_eligibility.dylib',
    '/usr/lib/system/libsystem_featureflags.dylib',
    '/usr/lib/system/libsystem_info.dylib',
    '/usr/lib/system/libsystem_kernel.dylib',
    '/usr/lib/system/libsystem_m.dylib',
    '/usr/lib/system/libsystem_malloc.dylib',
    '/usr/lib/system/libsystem_networkextension.dylib',
    '/usr/lib/system/libsystem_notify.dylib',
    '/usr/lib/system/libsystem_platform.dylib',
    '/usr/lib/system/libsystem_pthread.dylib',
    '/usr/lib/system/libsystem_sandbox.dylib',
    '/usr/lib/system/libsystem_trace.dylib',
    '/usr/lib/system/libunwind.dylib',
    '/usr/lib/system/libxpc.dylib',
)

# Both shells load libSystem and this terminal library.
SHELL_CURSES = '/usr/lib/libncurses.5.4.dylib'

# DarlingServer starts launchd through vchroot. The launcher waits for shellspawn before
# the runner can reach the shell. STATE_READ uses cat and stat to record the
# prefix state that must survive the upgrade and rollback.
STARTUP_LIBRARIES = {
    '/usr/libexec/darling/vchroot': ('/usr/lib/libSystem.B.dylib',),
    '/sbin/launchd': ('/usr/lib/libSystem.B.dylib', '/usr/lib/libbsm.0.dylib'),
    '/bin/launchctl': ('/usr/lib/system/libxpc.dylib',
                       '/System/Library/Frameworks/CoreFoundation.framework/Versions/A/CoreFoundation',
                       '/usr/lib/libedit.3.dylib', '/usr/lib/libSystem.B.dylib'),
    '/usr/libexec/shellspawn': ('/usr/lib/libSystem.B.dylib',),
    # run-contract.sh uses darling shell, so shellspawn starts the guest
    # user's login shell before the explicit /bin/sh command.
    '/bin/zsh': ('/usr/lib/libSystem.B.dylib', SHELL_CURSES, '/usr/lib/libiconv.2.dylib'),
    '/bin/sh': ('/usr/lib/libSystem.B.dylib', SHELL_CURSES),
    '/usr/bin/id': ('/usr/lib/libSystem.B.dylib',),
    '/bin/cat': ('/usr/lib/libSystem.B.dylib',),
    '/usr/bin/stat': ('/usr/lib/libSystem.B.dylib',),
}

# CoreFoundation loads ICU and libiconv loads libcharset. Neither is a
# direct load of its startup command or part of the sudo-only link check.
GUEST_LIBRARIES = tuple(dict.fromkeys(chain(GUEST_DYLIBS, *STARTUP_LIBRARIES.values(),
                                          ('/usr/lib/libicucore.A.dylib', '/usr/lib/libcharset.1.dylib'))))

# src/shellspawn installs this job verbatim alongside the executable.
SHELLSPAWN_SOURCE = Path(__file__).resolve().parents[2] / 'src/shellspawn/org.darlinghq.shellspawn.plist'
SHELLSPAWN_PLIST = '/System/Library/LaunchDaemons/' + SHELLSPAWN_SOURCE.name

LOADER_PATHS = ('libexec/darling/usr/libexec/darling/mldr', 'libexec/darling/bin/mldr')

RUNTIME_FILES = (
    'bin/darling',
    'bin/darlingserver',
    'libexec/darling' + SHELLSPAWN_PLIST,
    *('libexec/darling' + name for name in STARTUP_LIBRARIES),
    *LOADER_PATHS,
    'libexec/darling/usr/lib/dyld',
    *('libexec/darling' + name for name in GUEST_LIBRARIES),
    'libexec/darling/Library/Developer/DarlingCLT/usr/bin/ld',
)


def check_shellspawn_plist(sha256, *other_hashes):
    expected = hashlib.sha256(SHELLSPAWN_SOURCE.read_bytes()).hexdigest()
    if any(value != expected for value in (sha256, *other_hashes)):
        raise ValueError('Guest service differs from the source definition: ' + SHELLSPAWN_PLIST)


def git(directory, *args):
    return subprocess.check_output(['git', '-C', str(directory), *args], text=True).strip()


def checkout(directory, expected):
    if not isinstance(expected, str) or not re.fullmatch(r'[0-9a-f]{40}', expected):
        raise ValueError('Expected a full 40-character commit SHA')
    if Path(git(directory, 'rev-parse', '--show-toplevel')).resolve() != directory:
        raise ValueError(f'Not an initialized checkout: {directory}')
    if git(directory, 'rev-parse', 'HEAD') != expected:
        raise ValueError(f'Checkout revision does not match {expected}: {directory}')
    if git(directory, 'status', '--porcelain', '--untracked-files=normal'):
        raise ValueError(f'Checkout is not clean: {directory}')


def submodules(directory, prefix=''):
    result = {}
    # NUL records preserve spaces in names; gitlinks are checked recursively.
    entries = subprocess.check_output(
        ['git', '-C', str(directory), 'ls-tree', '-rz', 'HEAD']).decode().split('\0')
    for entry in filter(None, entries):
        metadata, name = entry.split('\t', 1)
        mode, kind, revision = metadata.split()
        if mode != '160000':
            continue
        child = directory / name
        checkout(child, revision)
        path = prefix + name
        result[path] = revision
        result.update(submodules(child, path + '/'))
    return result


def check_loaders(files):
    primary, mirror = LOADER_PATHS
    if not files.get(primary) or files[primary] != files.get(mirror):
        raise ValueError(f'Installed loader copies differ or are missing: {primary}, {mirror}')


def runtime_files(prefix, paths):
    result = {}
    for name in sorted(paths):
        relative = PurePosixPath(name)
        if relative.is_absolute() or '..' in relative.parts or str(relative) != name:
            raise ValueError(f'Runtime path must be relative to the install prefix: {name}')
        path = prefix / name
        if not path.is_file() or prefix not in path.resolve().parents:
            raise ValueError(f'Missing runtime file or path outside install prefix: {path}')
        digest = hashlib.sha256()
        with path.open('rb') as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(block)
        result[name] = digest.hexdigest()
    check_loaders(result)
    return result


def source_inputs(args, darling_commit, sudo_commit):
    checkout(args.darling_source, darling_commit)
    checkout(args.sudo_source, sudo_commit)
    return {
        'darling': {'commit': darling_commit, 'submodules': submodules(args.darling_source)},
        'sudo': {'commit': sudo_commit},
    }


def record(args, darling_commit, sudo_commit, files=RUNTIME_FILES):
    return {
        'format': 1,
        **source_inputs(args, darling_commit, sudo_commit),
        'runtime': {'files': runtime_files(args.prefix, files)},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('check-sources', 'create', 'verify'))
    parser.add_argument('--darling-source', type=Path, required=True)
    parser.add_argument('--sudo-source', type=Path, required=True)
    parser.add_argument('--prefix', type=Path)
    parser.add_argument('--darling-commit')
    parser.add_argument('--sudo-commit')
    parser.add_argument('--manifest', type=Path)
    args = parser.parse_args()
    args.darling_source = args.darling_source.resolve()
    args.sudo_source = args.sudo_source.resolve()
    if args.command in ('check-sources', 'create'):
        if not args.darling_commit or not args.sudo_commit or args.manifest:
            parser.error(f'{args.command} requires both source commits and excludes --manifest')
    if args.command == 'check-sources':
        if args.prefix is not None:
            parser.error('check-sources does not use --prefix')
        print(json.dumps(source_inputs(args, args.darling_commit, args.sudo_commit),
                         indent=2, sort_keys=True))
        return
    if args.prefix is None:
        parser.error(f'{args.command} requires --prefix')
    args.prefix = args.prefix.resolve()
    if args.command == 'create':
        print(json.dumps(record(args, args.darling_commit, args.sudo_commit), indent=2, sort_keys=True))
    else:
        if not args.manifest or args.darling_commit or args.sudo_commit:
            parser.error('verify needs --manifest; its source commits are authoritative')
        with args.manifest.open() as stream:
            expected = json.load(stream)
        if expected.get('format') != 1:
            raise ValueError('Unsupported receipt format')
        files = expected['runtime']['files']
        if not isinstance(files, dict) or not set(RUNTIME_FILES).issubset(files):
            raise ValueError('Receipt omits required runtime files')
        actual = record(args, expected['darling']['commit'], expected['sudo']['commit'], files)
        if actual != expected:
            changed = [name for name in sorted(RUNTIME_FILES)
                       if actual['runtime']['files'][name] != files[name]]
            if changed:
                raise ValueError('Runtime hash mismatch for ' + ', '.join(changed))
            raise ValueError('Source or installed runtime differs from the build receipt')
        print('Verified source revisions, recursive gitlinks, and installed runtime hashes')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
