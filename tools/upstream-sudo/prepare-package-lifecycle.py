#!/usr/bin/env python3
"""Prepare bound lifecycle inputs on the ordinary approved public fork runner.

No install, upgrade, removal, rollback, guest, privileged helper or lifecycle
success output is executed. A ready-input plan remains NOT_EXECUTED.
"""
import argparse
import os
from pathlib import Path
import platform
import signal
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import package_lifecycle as lifecycle

COMMAND_TIMEOUT = 600


def context(environment):
    if (os.getuid() <= 0 or os.getgid() <= 0 or platform.machine() != 'x86_64' or
            environment.get('GITHUB_ACTIONS') != 'true' or
            environment.get('RUNNER_ENVIRONMENT') != 'github-hosted' or
            environment.get('GITHUB_REPOSITORY') != 'burdettadam/darling' or
            environment.get('DARLING_PREFIX') != '/usr' or
            environment.get('DARLING_ROOT') != '/usr/libexec/darling'):
        raise ValueError('Preparation requires the ordinary public hosted fork runner')
    names = ('RUNNER_TEMP', 'SUDO_DARLING_EXPERIMENT', 'DARLING_SRC',
             'GITHUB_SHA', 'GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT')
    if any(not environment.get(name) for name in names):
        raise ValueError('The complete explicit source and run environment is required')
    temporary, work, checkout = [lifecycle.producer.canonical(Path(environment[name]))
                                for name in names[:3]]
    if temporary not in work.parents or checkout / 'tools/upstream-sudo' != lifecycle.RECIPE:
        raise ValueError('Preparation must use the exact checkout and canonical experiment')
    return work, checkout, environment['GITHUB_SHA'], (
        environment['GITHUB_RUN_ID'] + ':' + environment['GITHUB_RUN_ATTEMPT'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline-archive', type=Path, required=True,
                        help='already downloaded fixed official ZIP; no alternate specification')
    args = parser.parse_args()
    work, checkout, source, run_id = context(os.environ)
    # Preparation can report blocked prerequisites without opening the archive.
    # The actual inspector requires a canonical existing regular input.
    if not args.baseline_archive.is_absolute():
        parser.error('The baseline archive path must be absolute')
    os.umask(0o077)

    def expired(unused_signal, unused_frame):
        raise TimeoutError('Package lifecycle preparation exceeded its time bound')

    previous = signal.signal(signal.SIGALRM, expired)
    signal.alarm(COMMAND_TIMEOUT)
    try:
        report = lifecycle.prepare(work, checkout, source, run_id, args.baseline_archive)
        print('Package lifecycle inputs: ' + report['status'] + '; execution: NOT_EXECUTED')
        for problem in report['problems']:
            print(problem, file=sys.stderr)
        return {'prepared': 0, 'blocked': 2, 'failed': 1}[report['status']]
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(str(error))
