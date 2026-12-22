#!/usr/bin/env python3
"""Fetch immutable Cargo archives during the fresh core build; no compiled output."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess


HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prefetch(work, checkout, cargo, rustc, api, identity, *, archive_origin=None):
    work.mkdir(mode=0o700)
    commands = api.shared.Commands(work)
    manifest = checkout / api.MODULE / 'probe/Cargo.toml'
    lock = manifest.parent / 'Cargo.lock'
    before = api.file_digest(lock)
    try:
        if archive_origin is not None:
            count = api.seed_locked_crates(lock, archive_origin, work / 'cargo-home')
            api.require(count > 0, 'no locked public archives were restored')
            print(f'CI_CRATE_CACHE seeded={count}', flush=True)
        directory, _, _ = api.dependency.stage(checkout / api.MODULE, work, commands)
        config = api.dependency.cargo_config(directory, work)
        commands.run('prefetch locked crate archives only',
            ['/usr/bin/env', 'CARGO_HOME=' + str(work / 'cargo-home'), 'RUSTC=' + str(rustc),
             str(cargo), 'fetch', '--locked', '--target', 'x86_64-unknown-linux-gnu',
             '--manifest-path', str(manifest), '--config', str(config)], 120)
        api.require(api.file_digest(lock) == before, 'Cargo.lock changed during archive prefetch')
        # A later VM independently hashes each archive against its current lock.
        # Do not reuse the prefetched index, dependency tree, or config file.
        api.write_json(work / 'complete.json', {**identity, 'lock_sha256': before})
    finally:
        (work / 'commands.json').write_text(json.dumps(commands.receipts, sort_keys=True))


def main():
    assert os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted' and os.getuid() != 0
    checkout = Path(os.environ['GITHUB_WORKSPACE']).resolve(strict=True)
    assert HERE == checkout / 'tools/upstream-sudo'
    root = Path(os.environ['RUNNER_TEMP']).resolve(strict=True)
    api = load('prefetch_crate_vm', HERE / 'composefs-backing/vm-run.py')
    cargo, rustc = (Path(subprocess.check_output(
        [str(Path.home() / '.cargo/bin/rustup'), 'which', '--toolchain', api.RUST_VERSION, name], text=True).strip()).resolve(strict=True)
        for name in ('cargo', 'rustc'))
    prefetch(root / 'cli-crate-prefetch', checkout, cargo, rustc, api,
             {'root_commit': os.environ['GITHUB_SHA'], 'github_run_id': os.environ['GITHUB_RUN_ID'],
              'github_run_attempt': os.environ['GITHUB_RUN_ATTEMPT']})


if __name__ == '__main__':
    main()
