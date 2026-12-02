#!/usr/bin/env python3
"""Run one fresh acceptance phase and bind its real outputs to this invocation.

Usage: run-phase.py --phase PHASE --work DIR --source-sha SHA --run-id RUN:ATTEMPT
                   -- COMMAND [ARG ...]

Statuses and JUnit are written only by COMMAND. Missing evidence stays missing.
Re-running a phase requires a new experiment directory; existing outputs, start
records and seals are never overwritten. This receipt is execution provenance,
not independent attestation or a substitute for the guest assertions.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys

import acceptance


def write_new(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write('\n')


def run(phase, work, source_sha, run_id, command):
    if not re.fullmatch(r'[0-9a-f]{40}', source_sha):
        raise ValueError('A full source commit SHA is required')
    if not re.fullmatch(r'[A-Za-z0-9_.:-]+', run_id):
        raise ValueError('A nonempty run/attempt ID is required')
    if not command:
        raise ValueError('A phase command is required')
    work = work.resolve()
    expected = acceptance.expected_outputs(phase)
    start_relative = acceptance.phase_record_path(phase, started=True)
    seal_relative = acceptance.phase_record_path(phase)
    for relative in [*expected, start_relative, seal_relative]:
        path = work / relative
        if os.path.lexists(path):
            raise ValueError('Refusing existing phase evidence: ' + relative)
        # Reject parent aliases even when the leaf does not yet exist.
        acceptance.output_digest(work, relative)
    before = None
    if phase != 'build':
        receipt = acceptance.source_receipt(work, source_sha)
        if receipt['status'] != 'passed':
            raise ValueError('Phase needs a valid matching runtime receipt: ' + receipt['reason'])
        before = receipt['sha256']
    identity = {'format': 1, 'phase': phase, 'source': source_sha, 'run_id': run_id,
                'invocation': secrets.token_hex(16), 'runtime_before': before,
                'command_sha256': hashlib.sha256(json.dumps(command).encode()).hexdigest()}
    write_new(work / start_relative, identity)
    problems = []
    status = None
    try:
        status = subprocess.run(command, check=False).returncode
        if not 0 <= status < 124:
            problems.append('Phase command ended abnormally with status ' + str(status))
    except OSError as error:
        problems.append('Phase command could not run: ' + str(error))
    receipt = acceptance.source_receipt(work, source_sha)
    after = receipt.get('sha256')
    if receipt['status'] != 'passed':
        problems.append('No valid final runtime receipt: ' + receipt['reason'])
    if phase != 'build' and after != before:
        problems.append('Runtime receipt changed during phase execution')
    outputs = {}
    for relative in expected:
        try:
            outputs[relative] = acceptance.output_digest(work, relative)
        except (OSError, ValueError) as error:
            outputs[relative] = None
            problems.append(str(error))
    seal = dict(identity, started_sha256=acceptance.digest(work / start_relative),
                completed=not problems, command_status=status, runtime_after=after,
                outputs=outputs, problems=problems)
    write_new(work / seal_relative, seal)
    print('Acceptance phase ' + phase + ': ' + ('completed' if not problems else 'incomplete') +
          ', command status=' + str(status), flush=True)
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        return 128 - status if status is not None and status < 0 else (status or 1)
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase', choices=sorted(acceptance.PHASE_EXTRA_OUTPUTS), required=True)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--source-sha', required=True)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    return run(args.phase, args.work, args.source_sha, args.run_id, command)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(str(error))
