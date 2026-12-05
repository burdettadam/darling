#!/usr/bin/env python3
"""Read-only source inventory/Git closure observation, with no build evidence."""
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback
from types import SimpleNamespace


ROOT = Path('/workspace/scratch/4008a53b65c5/darling')
OUT = Path(__file__).resolve().parent
EXPECTED_ROOT = '5cb64d81630a136e3b977768013c412c3e43cc2a'
EXPECTED_SERVER = '6cea720693d667e5ec55ab7be7a8c2b06beb0db1'
EXPECTED_BOOTSTRAP = '85ad4719da80171d0850e983430a214f073fb523'
CODE = (
    'tools/upstream-sudo/server-startup/build.py',
    'tools/upstream-sudo/composefs-backing/recover-server.py',
    'tools/upstream-sudo/composefs-backing/recover-selection.py',
    'tools/upstream-sudo/local-evidence/composefs-coordinator-2026-12-04/recovery-tools/verify-composefs-coordinator.py',
)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode('ascii')


def reference(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def code_inventory():
    result = {name: reference((ROOT / name).read_bytes()) for name in CODE}
    result[str(Path(__file__).resolve())] = reference(Path(__file__).read_bytes())
    return result


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def git(repository, *arguments):
    return subprocess.check_output(['/usr/bin/git', '--no-optional-locks', '--no-replace-objects',
                                   '-C', str(repository), *arguments], text=True, timeout=30).strip()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    started = time.monotonic()
    report = {
        'kind': 'actual-source-only-git-closure-observation',
        'status': 'failed',
        'started_at_utc': datetime.now(timezone.utc).isoformat(),
        'command': [sys.executable, '-I', '-B', str(Path(__file__).resolve())],
        'checkout': str(ROOT),
        'root_commit': EXPECTED_ROOT,
        'server_commit': EXPECTED_SERVER,
        'bootstrap_commit': EXPECTED_BOOTSTRAP,
        'python_version': sys.version.splitlines()[0],
        'scope': 'source files and symlink targets compared with exact Git objects only',
        'native_build_executed': False,
        'native_fixture_executed': False,
        'production_receipt_created': False,
        'repository_mutated': False,
    }
    before = code_inventory()
    report['code_before'] = before
    log_path = OUT / 'source-closure.log'
    with log_path.open('x', encoding='utf-8') as log:
        try:
            require(git(ROOT, 'rev-parse', 'HEAD') == EXPECTED_ROOT, 'root commit differs')
            require(git(ROOT, 'status', '--porcelain', '--untracked-files=no') == '', 'root tracked sources are dirty')
            builder = load('ci4_actual_source_builder', ROOT / CODE[0])
            recovery = load('ci4_actual_source_recovery', ROOT / CODE[1])
            log.write('Calling actual builder.source_inventory(checkout).\n')
            sources = builder.source_inventory(ROOT)
            require(sources['repositories']['.']['commit'] == EXPECTED_ROOT and
                    sources['repositories'][recovery.SERVER]['commit'] == EXPECTED_SERVER and
                    sources['repositories'][recovery.BOOTSTRAP]['commit'] == EXPECTED_BOOTSTRAP,
                    'observed source repository tuple differs')
            raw = builder.encoded(sources)
            with (OUT / 'source-inventory.json').open('xb') as stream:
                stream.write(raw)
            binding = {'root_commit': EXPECTED_ROOT, 'server_commit': EXPECTED_SERVER,
                       'bootstrap_commit': EXPECTED_BOOTSTRAP, 'source_digest': builder.digest(raw)}
            args = SimpleNamespace(checkout=ROOT, root_commit=EXPECTED_ROOT, server_commit=EXPECTED_SERVER)
            report['source_only_binding'] = binding
            report['source_inventory'] = {'path': str(OUT / 'source-inventory.json'), **reference(raw)}
            log.write('Calling actual recovery.source_closure with the observed source-only binding.\n')
            counts = recovery.source_closure(args, sources, binding, builder)
            report['source_counts'] = counts
            report['source_files'] = len(sources['files'])
            report['source_kinds'] = {kind: sum(row['kind'] == kind for row in sources['files'].values())
                                      for kind in ('file', 'symlink')}
            report['repositories'] = sources['repositories']
            require(sum(counts.values()) == len(sources['files']), 'source count reconciliation differs')
            log.write('Re-reading the actual source inventory after exact Git blob verification.\n')
            after_sources = builder.source_inventory(ROOT)
            after_raw = builder.encoded(after_sources)
            report['source_inventory_after'] = reference(after_raw)
            report['sources_stable'] = after_sources == sources
            require(after_sources == sources, 'source inventory changed during verification')
            require(git(ROOT, 'rev-parse', 'HEAD') == EXPECTED_ROOT, 'root commit changed')
            require(git(ROOT, 'status', '--porcelain', '--untracked-files=no') == '', 'root tracked sources changed')
            report['status'] = 'completed'
            log.write('PASS: all %d actual source files/symlink targets match the five exact Git trees.\n' %
                      len(sources['files']))
        except Exception as error:
            report['error'] = str(error)
            traceback.print_exc(file=log)
        finally:
            after = code_inventory()
            report['code_after'] = after
            report['code_stable'] = before == after
            report['code_digest'] = reference(encoded(before))['sha256']
            if before != after:
                report['status'] = 'failed'
                report['error'] = 'consumed code changed during source closure observation'
            report['elapsed_seconds'] = round(time.monotonic() - started, 3)
    report['log'] = {'path': str(log_path), **reference(log_path.read_bytes())}
    receipt = OUT / 'receipt.json'
    with receipt.open('xb') as stream:
        stream.write(encoded(report))
    print(json.dumps({'receipt': str(receipt), **reference(receipt.read_bytes()),
                      'status': report['status'], 'source_files': report.get('source_files'),
                      'source_inventory': report.get('source_inventory'),
                      'source_counts': report.get('source_counts'),
                      'elapsed_seconds': report['elapsed_seconds'],
                      'code_stable': report['code_stable'], 'error': report.get('error')}, sort_keys=True))
    return 0 if report['status'] == 'completed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
