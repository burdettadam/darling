#!/usr/bin/env python3
"""Prepare only verified public archive bytes while a fresh core compiles."""
import importlib.util
import json
import os
from pathlib import Path
import sys


def prefetch(work, shared, pins):
    work.mkdir(mode=0o700)
    commands = shared.Commands(work)
    try:
        shared.download_inputs(work, commands, pins)
        # Readiness is diagnostic only. The normal VM path independently
        # obtains signer/checksum data and verifies each reused archive again.
        (work / 'complete').write_text('verified public archive download\n')
    finally:
        (work / 'commands.json').write_text(json.dumps(commands.receipts, sort_keys=True))


def main():
    here = Path(__file__).resolve().parent
    assert os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted' and os.getuid() != 0
    root = Path(os.environ['RUNNER_TEMP']).resolve(strict=True)
    work = root / 'cli-vm-prefetch'
    spec = importlib.util.spec_from_file_location('prefetch_vm_transport', here / 'erofs-backing/vm-run.py')
    shared = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(shared)
    pins = json.loads((here / 'erofs-backing/vm-kernel.json').read_bytes())
    prefetch(work, shared, pins)


if __name__ == '__main__':
    main()
