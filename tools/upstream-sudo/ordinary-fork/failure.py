#!/usr/bin/env python3
"""Emit the full failed CLI build transcript, with searchable errors first."""
import hashlib
from pathlib import Path
import runpy
import secrets
import sys

diagnostics = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'build-diagnostics.py'))
LIMIT = 32 * 1024 * 1024


def report(path, output, limit=LIMIT):
    token = secrets.token_hex(16)
    output.write(f'::group::Ordinary CLI build failure\n::stop-commands::{token}\n'.encode())
    try:
        output.write(diagnostics['render_build_diagnostics'](path).encode())
        with path.open('rb') as source:
            raw = source.read(limit + 1)
        if len(raw) > limit:
            output.write(f'FORK_BUILD_TRUNCATED bytes={path.stat().st_size} limit={limit}\n'.encode())
            output.write(raw[:limit])
            return 1
        digest = hashlib.sha256(raw).hexdigest()
        output.write(f'FORK_BUILD_BEGIN bytes={len(raw)} sha256={digest}\n'.encode())
        output.write(raw)
        output.write(b'\nFORK_BUILD_END\n')
        return 0
    finally:
        output.write(f'\n::{token}::\n::endgroup::\n'.encode())


if __name__ == '__main__':
    sys.exit(report(Path(sys.argv[1]), sys.stdout.buffer))
