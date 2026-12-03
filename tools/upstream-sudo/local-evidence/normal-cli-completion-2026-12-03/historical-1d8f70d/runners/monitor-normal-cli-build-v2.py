#!/usr/bin/env python3
"""Run one explicitly requested normal CLI build, with bounded local resources."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import time


def sha256(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(block)
    return value.hexdigest()


def utc():
    return datetime.now(timezone.utc).isoformat()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expected-root', required=True)
    parser.add_argument('--expected-server', required=True)
    parser.add_argument('--configure-receipt', type=Path, required=True)
    parser.add_argument('--label', required=True)
    parser.add_argument('--max-seconds', type=int, default=1200)
    parser.add_argument('--reserve-bytes', type=int, default=3 * 1024 ** 3)
    parser.add_argument('--execute', action='store_true',
                        help='Required to actually start a build; omitted prints its checked plan.')
    args = parser.parse_args()
    for pin in [args.expected_root, args.expected_server]:
        if not re.fullmatch('[0-9a-f]{40}', pin):
            parser.error('Expected commits must be complete lowercase SHA-1 IDs')
    if not re.fullmatch('[a-zA-Z0-9_.-]+', args.label):
        parser.error('Label must be a plain filename component')
    if args.max_seconds < 1 or args.max_seconds > 3600:
        parser.error('One monitored attempt must be bounded to 1..3600 seconds')
    if args.reserve_bytes < 3 * 1024 ** 3:
        parser.error('Disk reserve must be at least 3 GiB')

    base = Path('/workspace/scratch/77906fa79d60')
    source = base / 'normal-cli-source'
    server = source / 'src/external/darlingserver'
    build = base / 'normal-cli-build'
    evidence = Path('/workspace/scratch/b727ada4b839/normal-cli-build-continuation')
    configuration = json.loads(args.configure_receipt.read_text())
    if configuration['exit_code'] or configuration['source_head'] != args.expected_root:
        parser.error('Configure receipt must be successful and bind the expected root')
    configure_argv = configuration['argv']
    if configure_argv[configure_argv.index('-S') + 1] != str(source):
        parser.error('Configure source differs from this isolated worktree')
    if configure_argv[configure_argv.index('-B') + 1] != str(build):
        parser.error('Configure build directory differs from this isolated build')

    environment = dict(os.environ, **configuration['environment'])
    # This is a fresh make invocation. Do not inherit an unrelated make jobserver
    # or keep-going setting; GNU Make's ordinary first-failure behavior is retained.
    environment['MAKEFLAGS'] = ''
    environment['MFLAGS'] = ''
    command = [configure_argv[0], '--build', str(build), '--parallel', '2']

    def state():
        def git(path, *argv):
            return subprocess.check_output(['git', '-C', str(path), *argv], text=True).strip()
        return dict(root_head=git(source, 'rev-parse', 'HEAD'),
                    server_head=git(server, 'rev-parse', 'HEAD'),
                    root_status=git(source, 'status', '--porcelain=v1'),
                    server_status=git(server, 'status', '--porcelain=v1'))

    def sample():
        fs = os.statvfs(base)
        available_memory = None
        for line in Path('/proc/meminfo').read_text().splitlines():
            if line.startswith('MemAvailable:'):
                available_memory = int(line.split()[1]) * 1024
        return dict(time_utc=utc(), elapsed_seconds=round(time.monotonic() - started, 3),
                    available_disk_bytes=fs.f_bavail * fs.f_frsize,
                    available_memory_bytes=available_memory)

    before = state()
    if before['root_head'] != args.expected_root or before['server_head'] != args.expected_server:
        parser.error('The isolated source tuple differs from the expected commits')
    if before['root_status'] or before['server_status']:
        parser.error('Refusing to build a source tree with uncommitted changes')
    plan = dict(argv=command, expected_root=args.expected_root, expected_server=args.expected_server,
                configure_receipt=str(args.configure_receipt),
                configure_receipt_sha256=sha256(args.configure_receipt),
                max_seconds=args.max_seconds, reserve_bytes=args.reserve_bytes,
                jobs=2, source_before=before, system_installation=False, guest_execution=False)
    if not args.execute:
        print(json.dumps(dict(plan, executed=False), indent=2))
        return 0

    receipt_path = evidence / (args.label + '.json')
    log_path = evidence / (args.label + '.log')
    progress_path = evidence / (args.label + '-progress.jsonl')
    error_path = evidence / (args.label + '-error-context.txt')
    for path in [receipt_path, log_path, progress_path, error_path]:
        if path.exists():
            parser.error('Refusing to overwrite existing evidence: ' + str(path))
    started = time.monotonic()
    first_sample = sample()
    if first_sample['available_disk_bytes'] < args.reserve_bytes:
        receipt = dict(plan, executed=False, status='refused_disk_reserve', initial_capacity=first_sample)
        receipt_path.write_text(json.dumps(receipt, indent=2) + '\n')
        print(json.dumps(receipt, indent=2))
        return 2

    tool_paths = [Path(command[0])]
    for argument in configure_argv:
        if argument.startswith('-DCMAKE_C_COMPILER=') or argument.startswith('-DCMAKE_CXX_COMPILER='):
            tool_paths.append(Path(argument.split('=', 1)[1]))
    tools = [dict(path=str(path), resolved=str(path.resolve()), sha256=sha256(path))
             for path in tool_paths]
    process = None
    stop_reason = None
    monitor_error = None
    samples = [first_sample]
    next_report = started
    try:
        with log_path.open('xb') as output, progress_path.open('x') as progress:
            progress.write(json.dumps(first_sample) + '\n')
            progress.flush()
            process = subprocess.Popen(command, env=environment, cwd=base,
                                       stdout=output, stderr=subprocess.STDOUT,
                                       start_new_session=True)
            while process.poll() is None:
                observation = sample()
                if observation['available_disk_bytes'] < args.reserve_bytes:
                    stop_reason = 'disk_reserve'
                    break
                if time.monotonic() - started >= args.max_seconds:
                    stop_reason = 'time_bound'
                    break
                if time.monotonic() >= next_report:
                    samples.append(observation)
                    progress.write(json.dumps(observation) + '\n')
                    progress.flush()
                    print(json.dumps(dict(observation, status='running')), flush=True)
                    next_report = time.monotonic() + 30
                time.sleep(2)
            if stop_reason is not None and process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=15)
    except BaseException as error:
        monitor_error = repr(error)
        stop_reason = 'monitor_exception'
    finally:
        if process is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=15)

    last_sample = sample()
    samples.append(last_sample)
    with progress_path.open('a') as progress:
        progress.write(json.dumps(last_sample) + '\n')
    after = state()
    raw_log = log_path.read_bytes()
    lines = raw_log.decode('utf-8', errors='replace').splitlines()
    error_expression = re.compile(r'^error:|: (fatal error:|error:)|undefined reference|\*\*\* .*Error|No rule to make target')
    first_error = next((position for position, line in enumerate(lines) if error_expression.search(line)), None)
    context = lines[max(0, first_error - 8):first_error + 28] if first_error is not None else lines[-60:]
    error_path.write_text('\n'.join(context) + '\n')
    returncode = process.returncode if process is not None else None
    status = stop_reason or ('passed' if returncode == 0 else 'build_failed')
    if after != before:
        status = 'source_changed_during_attempt'
    receipt = dict(plan, executed=process is not None, status=status, exit_code=returncode,
                   seconds=round(time.monotonic() - started, 3), source_after=after,
                   source_unchanged=after == before, tools=tools, samples=samples,
                   log=log_path.name, log_sha256=sha256(log_path), log_bytes=len(raw_log),
                   progress=progress_path.name, first_error_line=(first_error + 1) if first_error is not None else None,
                   error_context=error_path.name, monitor_error=monitor_error,
                   automatic_retry=False)
    receipt_path.write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({key: receipt[key] for key in ['status', 'exit_code', 'seconds', 'source_unchanged',
                                                   'log', 'log_sha256', 'first_error_line', 'error_context']}), flush=True)
    print('\n'.join(context), flush=True)
    return 0 if status == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
