#!/usr/bin/env python3
"""Run one source-bound native EROFS investigation on the approved public runner."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import secrets
import shutil
import signal
import stat
import subprocess
import sys

HERE = Path(__file__).resolve().parent
MODULE = 'tools/upstream-sudo/erofs-backing'
REPOSITORY = 'burdettadam/darling'
REF = 'refs/heads/test/sudo-erofs-backing'
WORKFLOW = 'Native EROFS backing investigation'
WORKFLOW_PATH = '.github/workflows/erofs-backing.yaml'
SOURCE_NAMES = tuple(MODULE + '/' + name for name in
                     ('run.py', 'native.py', 'fixture.py', 'payload.c', 'README.md')) + (
    WORKFLOW_PATH,
    'tools/install/publish-image-generation.py',
    'tools/install/complete-image-envelope.py',
    'cmake/guest-metadata-payloads.py',
    'tools/upstream-sudo/image-generation-native/native.py',
    'tools/upstream-sudo/image-generation-native/spec.py',
)
ENVIRONMENT = {'PATH': '/usr/sbin:/usr/bin:/sbin:/bin', 'LC_ALL': 'C', 'LANG': 'C'}
MAX_LOG = 2 * 1024 * 1024
UNQUALIFIED = {name: False for name in (
    'runtime_admitted', 'guest_execution_qualified', 'guest_root_authority_qualified',
    'production_backing_qualified', 'trusted_selection_qualified',
    'overlay_copy_up_qualified', 'package_lifecycle_qualified',
    'migration_qualified', 'power_loss_recovery_qualified', 'continuous_integrity_qualified',
)}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode('ascii')


def file_digest(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def source_files(checkout, *, committed=False):
    """Read bounded inputs; only the ordinary controller consults the Git tree."""
    checkout = Path(checkout)
    require(checkout.is_absolute() and checkout.resolve(strict=True) == checkout and
            HERE == checkout / MODULE, 'source must use the canonical investigation checkout')
    result = {}
    for name in SOURCE_NAMES:
        path = checkout / name
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            before = os.fstat(descriptor)
            require(stat.S_ISREG(before.st_mode) and before.st_size <= MAX_LOG,
                    'source must be a bounded regular file: ' + name)
            with os.fdopen(descriptor, 'rb', closefd=False) as stream:
                raw = stream.read(MAX_LOG + 1)
            after = os.fstat(descriptor)
            fields = ('st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_gid',
                      'st_size', 'st_mtime_ns', 'st_ctime_ns')
            require(len(raw) == before.st_size and
                    all(getattr(before, field) == getattr(after, field) for field in fields),
                    'source changed while reading: ' + name)
        finally:
            os.close(descriptor)
        if committed:
            expected = subprocess.check_output(
                ['/usr/bin/git', '-C', str(checkout), 'show', 'HEAD:' + name], timeout=15)
            require(raw == expected, 'source differs from committed bytes: ' + name)
        result[name] = hashlib.sha256(raw).hexdigest()
    return result


def tool_inventory():
    result = {'kernel': platform.uname()._asdict()}
    config = Path('/boot') / ('config-' + result['kernel']['release'])
    result['kernel_config'] = {'path': str(config), 'status': 'unavailable'}
    try:
        descriptor = os.open(config, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        with os.fdopen(descriptor, 'rb') as stream:
            raw = stream.read(MAX_LOG + 1)
        require(len(raw) <= MAX_LOG, 'kernel configuration exceeds the inventory bound')
        result['kernel_config'].update(status='observed', sha256=hashlib.sha256(raw).hexdigest(),
            erofs_options=[line for line in raw.decode('ascii').splitlines()
                           if line.startswith(('CONFIG_EROFS_', '# CONFIG_EROFS_'))])
    except OSError as error:
        result['kernel_config']['errno'] = error.errno
    for name in ('python3', 'sudo', 'timeout', 'git', 'gcc',
                 'mkfs.erofs', 'fsck.erofs', 'dump.erofs'):
        invocation = shutil.which(name, path=ENVIRONMENT['PATH'])
        require(invocation is not None, 'required native tool is unavailable: ' + name)
        target = Path(invocation).resolve(strict=True)
        result[name] = {'path': invocation, 'resolved_path': str(target),
                        'sha256': file_digest(target)}
    package = subprocess.run(
        ['/usr/bin/dpkg-query', '-W', '-f=${Version}\n', 'erofs-utils'],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        env=ENVIRONMENT, timeout=10, check=True)
    result['erofs_utils_package'] = package.stdout.decode().strip()
    return result


def write_result(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write('\n')


def launch(command, output, error, seconds):
    with output.open('xb') as stdout, error.open('xb') as stderr:
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout,
                                   stderr=stderr, env=ENVIRONMENT, close_fds=True,
                                   start_new_session=True)
        try:
            status = process.wait(timeout=seconds)
        except BaseException:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass  # A root-owned timeout independently bounds the privileged child.
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
            raise
    require(output.stat().st_size <= MAX_LOG and error.stat().st_size <= MAX_LOG,
            'bounded native output exceeded its limit')
    return status


def run(args):
    report = {'format': 1, 'kind': 'darling-erofs-backing-run', 'status': 'blocked',
              'native_launched': False, 'source_stable': False, 'tools_stable': False,
              **UNQUALIFIED}
    work = None
    try:
        require(os.environ.get('GITHUB_ACTIONS') == 'true' and
                os.environ.get('GITHUB_REPOSITORY') == REPOSITORY and
                os.environ.get('GITHUB_REF') == REF and
                os.environ.get('GITHUB_WORKFLOW') == WORKFLOW,
                'investigation requires its approved public fork, branch and workflow')
        require(sys.flags.isolated and sys.dont_write_bytecode,
                'controller requires python3 -I -B')
        uids, gids = os.getresuid(), os.getresgid()
        require(min(uids) > 0 and min(gids) > 0 and len(set(uids)) == len(set(gids)) == 1,
                'controller requires ordinary native IDs')
        checkout = Path(os.environ['GITHUB_WORKSPACE'])
        commit = os.environ['GITHUB_SHA']
        require(re.fullmatch('[0-9a-f]{40}', commit) is not None and
                subprocess.check_output(['/usr/bin/git', '-C', str(checkout), 'rev-parse', 'HEAD'],
                                        text=True, timeout=10).strip() == commit,
                'checkout does not match the exact requested source')
        before = source_files(checkout, committed=True)
        tools_before = tool_inventory()
        parent = Path(os.environ['RUNNER_TEMP'])
        require(parent.is_absolute() and parent.resolve(strict=True) == parent,
                'runner temporary directory must be canonical')
        name = 'erofs-backing-' + os.environ['GITHUB_RUN_ID'] + '-' + os.environ['GITHUB_RUN_ATTEMPT']
        require(re.fullmatch('erofs-backing-[0-9]+-[0-9]+', name) is not None and
                args.work == parent / name, 'work path must belong to this fixed invocation')
        args.work.mkdir(mode=0o700)
        work = args.work
        nonce = secrets.token_hex(16)
        source_digest = hashlib.sha256(encoded(before)).hexdigest()
        report.update(root_commit=commit, source_files=before, source_digest=source_digest,
                      nonce=nonce, actor_uid=uids[0], actor_gid=gids[0],
                      github_run_id=os.environ['GITHUB_RUN_ID'],
                      github_run_attempt=os.environ['GITHUB_RUN_ATTEMPT'])
        write_result(work / 'sources-before.json', before)
        write_result(work / 'tools-before.json', tools_before)
        payload = work / 'native-payload'
        compiler = tools_before['gcc']['path']
        build = [compiler, '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                 str(HERE / 'payload.c'), '-o', str(payload)]
        report['build_command'] = build
        require(launch(build, work / 'build.stdout', work / 'build.stderr', 30) == 0,
                'inert native executable did not build')
        payload_hash = file_digest(payload)
        report['payload_sha256'] = payload_hash
        command = ['/usr/bin/sudo', '-n', '/usr/bin/timeout', '-s', 'KILL', '180',
                   '/usr/bin/python3', '-I', '-B', str(HERE / 'native.py'),
                   '--checkout', str(checkout), '--actor-uid', str(uids[0]),
                   '--actor-gid', str(gids[0]), '--nonce', nonce,
                   '--source-digest', source_digest, '--payload', str(payload),
                   '--payload-sha256', payload_hash]
        report['command'] = command
        report['native_launched'] = True
        status = launch(command, work / 'native.json', work / 'native.stderr', 190)
        report['native_exit_code'] = status
        report['native_stdout_sha256'] = file_digest(work / 'native.json')
        report['native_stderr_sha256'] = file_digest(work / 'native.stderr')
        after, tools_after = source_files(checkout, committed=True), tool_inventory()
        write_result(work / 'sources-after.json', after)
        write_result(work / 'tools-after.json', tools_after)
        report['source_stable'] = before == after
        report['tools_stable'] = tools_before == tools_after
        native = json.loads((work / 'native.json').read_bytes())
        report['native_status'] = native.get('status')
        require(native.get('nonce') == nonce and native.get('source_digest') == source_digest and
                native.get('actor_uid') == uids[0] and native.get('actor_gid') == gids[0],
                'native observation is not bound to this invocation')
        require(status == 0 and native.get('status') == 'passed',
                'native comparison did not pass; preserve the exact observations')
        require(report['source_stable'] and report['tools_stable'],
                'source or tools changed during the comparison')
        require(native.get('root_fixture_removed') is True and
                native.get('all_children_reaped') is True and
                native.get('outer_mounts_unchanged') is True,
                'native resource cleanup was not independently observed')
        require(all(native.get(key) is False for key in UNQUALIFIED),
                'native comparison changed a wider qualification')
        report['status'] = 'passed'
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        report['error'] = type(error).__name__ + ': ' + str(error)
        if report['native_launched']:
            report['status'] = 'failed'
    finally:
        if work is not None:
            write_result(work / 'report.json', report)
    print(json.dumps(report, sort_keys=True))
    return 0 if report['status'] == 'passed' else 2 if report['status'] == 'blocked' else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    return run(parser.parse_args())


if __name__ == '__main__':
    raise SystemExit(main())
