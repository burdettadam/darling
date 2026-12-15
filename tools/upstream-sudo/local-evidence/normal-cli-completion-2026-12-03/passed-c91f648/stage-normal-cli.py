#!/usr/bin/env python3
"""Stage one successful isolated normal CLI build without host activation."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import time


BASE = Path('/workspace/scratch/77906fa79d60')
EVIDENCE = Path(__file__).resolve().parent
RESERVE = 3 * 1024 ** 3


def file_digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def source_state():
    root = BASE / 'normal-cli-source'
    def git(path, *args):
        return subprocess.check_output(['git', '-C', str(path), *args], text=True).strip()
    server = root / 'src/external/darlingserver'
    return dict(root_head=git(root, 'rev-parse', 'HEAD'),
                server_head=git(server, 'rev-parse', 'HEAD'),
                root_status=git(root, 'status', '--porcelain=v1'),
                server_status=git(server, 'status', '--porcelain=v1'))


def free_bytes():
    stat = os.statvfs(EVIDENCE)
    return stat.f_bavail * stat.f_frsize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-receipt', type=Path, required=True)
    parser.add_argument('--label', required=True)
    args = parser.parse_args()
    if not args.label.replace('-', '').replace('_', '').isalnum():
        parser.error('Label must be a simple filename component')
    built = json.loads(args.build_receipt.read_text())
    before = source_state()
    if built.get('status') != 'passed' or not built.get('source_unchanged'):
        parser.error('A successful, source-stable full build is required')
    if before != built['source_after']:
        parser.error('Source differs from the successful build receipt')
    configuration = json.loads(Path(built['configure_receipt']).read_text())
    stage = EVIDENCE / args.label
    log = EVIDENCE / (args.label + '.log')
    output = EVIDENCE / (args.label + '.json')
    if any(path.exists() for path in [stage, log, output]):
        parser.error('Refusing to replace an existing installation or receipt')
    capacity_before = free_bytes()
    if capacity_before < RESERVE + 1024 ** 3:
        parser.error('Less than one GiB of staging headroom above the three-GiB reserve')
    environment = dict(os.environ, **configuration['environment'])
    environment['DESTDIR'] = str(stage)
    environment.pop('CMAKE_INSTALL_MODE', None)
    environment.pop('CMAKE_INSTALL_ALWAYS', None)
    environment['MAKEFLAGS'] = ''
    environment['MFLAGS'] = ''
    command = [configuration['argv'][0], '--install', str(BASE / 'normal-cli-build')]
    stage.mkdir(mode=0o700)
    started = time.monotonic()
    samples = []
    stop = None
    process = None
    try:
        with log.open('xb') as stream:
            process = subprocess.Popen(command, env=environment, cwd=BASE,
                                       stdout=stream, stderr=subprocess.STDOUT,
                                       start_new_session=True)
            while process.poll() is None:
                samples.append(dict(elapsed_seconds=round(time.monotonic() - started, 3),
                                    available_disk_bytes=free_bytes()))
                if samples[-1]['available_disk_bytes'] < RESERVE:
                    stop = 'disk_reserve'
                    break
                if time.monotonic() - started > 1200:
                    stop = 'time_bound'
                    break
                time.sleep(1)
    except BaseException as error:
        stop = 'monitor_exception: ' + repr(error)
    finally:
        if process is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=10)
    after = source_state()
    rc = process.returncode if process is not None else None
    status = stop or ('passed' if rc == 0 else 'install_failed')
    if before != after:
        status = 'source_changed_during_installation'
    receipt = dict(kind='private-normal-cli-installation',
                   time_utc=datetime.now(timezone.utc).isoformat(),
                   status=status, exit_code=rc,
                   seconds=round(time.monotonic() - started, 3),
                   argv=command, stage=str(stage), source_before=before,
                   source_after=after, source_unchanged=before == after,
                   build_receipt=str(args.build_receipt.resolve()),
                   build_receipt_sha256=file_digest(args.build_receipt),
                   capacity_before=capacity_before, capacity_after=free_bytes(),
                   reserve_bytes=RESERVE, samples=samples, log=log.name,
                   log_sha256=file_digest(log), system_installation=False,
                   installed_program_execution=False, guest_execution=False,
                   runtime_qualified=False, explicit_prefix_override=False,
                   component_filter=None, strip=False)
    output.write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({k: receipt[k] for k in ['status', 'exit_code', 'seconds', 'stage',
                                            'source_unchanged', 'capacity_after', 'log']}))
    print('\n'.join(log.read_text(errors='replace').splitlines()[-30:]))
    return 0 if status == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
