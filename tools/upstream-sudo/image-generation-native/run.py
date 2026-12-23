#!/usr/bin/env python3
"""Run the fixed native-root image publisher control on its approved public runner."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import secrets
import signal
import stat
import subprocess
import sys

HERE = Path(__file__).resolve().parent
loader = importlib.util.spec_from_file_location('native_image_spec', HERE / 'spec.py')
spec = importlib.util.module_from_spec(loader)
loader.loader.exec_module(spec)
MAX_LOG = 4 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def file_digest(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(65536), b''):
            value.update(block)
    return value.hexdigest()


def write_new(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write('\n')


def source_identity(root, commit, writable=False):
    require(root.is_absolute() and root.resolve(strict=True) == root and HERE == root / spec.MODULE,
            'control must run from its matching canonical checkout')
    require(re.fullmatch('[0-9a-f]{40}', commit), 'exact source commit is required')
    head = subprocess.check_output(['/usr/bin/git', '-C', str(root), 'rev-parse', 'HEAD'],
                                   text=True, timeout=10).strip()
    require(head == commit, 'checkout differs from requested candidate')
    files = {}
    for relative in spec.SOURCES + (spec.WRITABLE_SOURCES if writable else ()):
        path = root / relative
        require(stat.S_ISREG(path.lstat().st_mode), 'bound source is not a regular file: ' + relative)
        committed = subprocess.check_output(['/usr/bin/git', '-C', str(root), 'show', commit + ':' + relative], timeout=10)
        current = path.read_bytes()
        require(current == committed, 'bound source differs from committed bytes: ' + relative)
        files[relative] = spec.digest(current)
    result = {'commit': head, 'files': files}
    if writable:
        server = 'src/external/darlingserver'
        pin = subprocess.check_output(['/usr/bin/git', '-C', root, 'rev-parse', commit + ':' + server],
                                      text=True, timeout=10).strip()
        actual = subprocess.check_output(['/usr/bin/git', '-C', root / server, 'rev-parse', 'HEAD'],
                                         text=True, timeout=10).strip()
        dirty = subprocess.check_output(['/usr/bin/git', '-C', root / server, 'status', '--porcelain',
                                        '--untracked-files=no'], timeout=10)
        require(actual == pin and not dirty, 'writable consumer server source differs from the pinned revision')
        result['server'] = actual
    return result


def tool_identity():
    result = {'kernel': platform.uname()._asdict()}
    for name in ('python3', 'sudo', 'timeout', 'git'):
        path = Path('/usr/bin') / name
        target = path.resolve(strict=True)
        result[name] = {'path': str(path), 'target': str(target), 'sha256': file_digest(target)}
    return result


def build_writable_consumer(root, work):
    loader = importlib.util.spec_from_file_location('writable_consumer_build', root / spec.WRITABLE_DRIVER)
    driver = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(driver)
    consumer = work / 'writable-probe'
    driver.compile_probe(consumer, '/usr/bin/c++')
    aperture = work / 'aperture'
    aperture.mkdir(mode=0o700)
    for name in ('root', 'stage', 'store'):
        (aperture / name).mkdir(mode=0o700)
    for name, content in (('object', b'before\n'), ('control', b'control\n')):
        path = aperture / 'root' / name
        path.write_bytes(content)
        path.chmod(0o600)
    return consumer, aperture


def run(arguments):
    writable = arguments.writable_fixture
    report = {'format': 1, 'kind': 'darling-native-image-publication-run', 'status': 'blocked',
              'source_stable': False, 'tools_stable': False, 'native_launched': False,
              'native_fixture_cleanup_observed': False, 'native_publication_observed': False,
              'full_build_executed': False, **spec.UNQUALIFIED}
    work = None
    try:
        require(os.environ.get('GITHUB_ACTIONS') == 'true' and os.environ.get('GITHUB_REPOSITORY') == spec.REPOSITORY and
                os.environ.get('GITHUB_REF') == (spec.WRITABLE_REF if writable else spec.REF) and
                os.environ.get('GITHUB_WORKFLOW') == spec.WORKFLOW,
                'native control is restricted to its approved fork, branch and workflow')
        uids, gids = os.getresuid(), os.getresgid()
        require(min(uids) > 0 and min(gids) > 0 and len(set(uids)) == len(set(gids)) == 1,
                'controller requires actual ordinary native IDs')
        require(sys.flags.isolated and sys.dont_write_bytecode, 'controller requires python3 -I -B')
        root = Path(os.environ['GITHUB_WORKSPACE'])
        before = source_identity(root, os.environ['GITHUB_SHA'], writable)
        tools_before = tool_identity()
        parent = Path(os.environ['RUNNER_TEMP'])
        require(parent.is_absolute() and parent.resolve(strict=True) == parent, 'runner temporary parent is not canonical')
        expected_name = 'native-image-generation-' + os.environ['GITHUB_RUN_ID'] + '-' + os.environ['GITHUB_RUN_ATTEMPT']
        require(re.fullmatch('native-image-generation-[0-9]+-[0-9]+', expected_name), 'invalid run identity')
        require(arguments.work == parent / expected_name, 'work path is outside the fixed run namespace')
        arguments.work.mkdir(mode=0o700)
        work = arguments.work
        write_new(work / 'source-inventory.json', before)
        write_new(work / 'tool-inventory.json', tools_before)
        nonce = secrets.token_hex(16)
        report.update(nonce=nonce, source=before, actor_uid=uids[0], actor_gid=gids[0],
                      github_run_id=os.environ['GITHUB_RUN_ID'], github_run_attempt=os.environ['GITHUB_RUN_ATTEMPT'])
        command = ['/usr/bin/sudo', '-n', '/usr/bin/timeout', '-s', 'KILL', '110',
                   '/usr/bin/python3', '-I', '-B', str(HERE / 'native.py'), '--checkout', str(root),
                   '--actor-uid', str(uids[0]), '--actor-gid', str(gids[0]), '--nonce', nonce,
                   '--source-digest', spec.source_digest(before['files'])]
        if writable:
            consumer, aperture = build_writable_consumer(root, work)
            command.extend(['--writable-fixture', '--consumer', str(consumer),
                            '--consumer-sha256', file_digest(consumer), '--aperture', str(aperture)])
        report['command'] = command
        with (work / 'native.json').open('xb') as output, (work / 'native.stderr').open('xb') as error:
            process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=output, stderr=error,
                        env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'LANG': 'C'},
                        close_fds=True, start_new_session=True)
            report['native_launched'] = True
            try:
                status = process.wait(timeout=120)
            except BaseException:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except (PermissionError, ProcessLookupError):
                    pass  # Root-owned timeout independently bounds its privileged process group.
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
                raise
        report['native_exit_code'] = status
        report['native_stdout_sha256'] = file_digest(work / 'native.json')
        report['native_stderr_sha256'] = file_digest(work / 'native.stderr')
        require((work / 'native.json').stat().st_size <= MAX_LOG and (work / 'native.stderr').stat().st_size <= MAX_LOG,
                'native result exceeds its fixed output bound')
        native = json.loads((work / 'native.json').read_bytes())
        report['native_fixture_cleanup_observed'] = native.get('root_fixture_removed') is True
        after, tools_after = source_identity(root, os.environ['GITHUB_SHA'], writable), tool_identity()
        report['source_stable'], report['tools_stable'] = before == after, tools_before == tools_after
        write_new(work / 'source-inventory-after.json', after)
        write_new(work / 'tool-inventory-after.json', tools_after)
        require(status == 0, 'native fixture exited unsuccessfully')
        spec.validate_native(native, nonce, before['files'], uids[0], gids[0], writable=writable)
        require(report['source_stable'] and report['tools_stable'], 'bound source or tool changed during execution')
        report['native_publication_observed'] = True
        report['status'] = 'passed'
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        report['error'] = type(error).__name__ + ': ' + str(error)
        if report['native_launched']:
            report['status'] = 'failed'
    finally:
        if work is not None:
            write_new(work / 'report.json', report)
    print(json.dumps(report, sort_keys=True))
    return 0 if report['status'] == 'passed' else 2 if report['status'] == 'blocked' else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--writable-fixture', action='store_true')
    return run(parser.parse_args())


if __name__ == '__main__':
    raise SystemExit(main())
