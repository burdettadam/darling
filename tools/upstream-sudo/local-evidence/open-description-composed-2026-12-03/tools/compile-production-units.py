#!/usr/bin/env python3
"""Compile actual production TUs with the preserved normal Clang19 flags."""
import hashlib
import json
import pathlib
import shlex
import subprocess
import sys
import time

evidence = pathlib.Path(__file__).resolve().parent
repo = pathlib.Path('/workspace/scratch/8c7f57c41726/darling/src/external/darlingserver')
prior_path = pathlib.Path('/workspace/scratch/b727ada4b839/process-tu-compile-final/receipt.json')
prior = json.loads(prior_path.read_text())
output = evidence / 'production-objects'
output.mkdir(exist_ok=True)
prefix = prior['units'][0]['argv']
prefix = prefix[:prefix.index('-c')]
units = []
for name in ['filesystem-open-description.cpp', 'filesystem-authority.cpp', 'filesystem-process-state.cpp', 'process-filesystem.cpp', 'process.cpp', 'thread.cpp', 'image-generation.cpp']:
    source = repo / 'src' / name
    obj = output / (source.stem + '.o')
    dep = output / (source.stem + '.d')
    argv = prefix + ['-MMD', '-MF', str(dep), '-c', str(source), '-o', str(obj)]
    units.append({'source':str(source), 'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(), 'argv':argv, 'object':str(obj), 'dependency_file':str(dep)})
receipt = {'kind':'actual-production-translation-unit-compile', 'prior_normal_flags_receipt':str(prior_path), 'prior_receipt_sha256':hashlib.sha256(prior_path.read_bytes()).hexdigest(), 'units':units, 'link_or_guest_execution':False}
receipt_path = evidence / 'production-tu-commands.json'
receipt_path.write_text(json.dumps(receipt, indent=2) + '\n')
for unit in units:
    started = time.monotonic()
    log = output / (pathlib.Path(unit['source']).stem + '.log')
    with log.open('wb') as handle:
        result = subprocess.run(unit['argv'], cwd=repo, stdout=handle, stderr=subprocess.STDOUT)
    unit.update({'returncode':result.returncode, 'seconds':round(time.monotonic()-started, 6), 'log':str(log)})
    if result.returncode == 0:
        unit['object_sha256'] = hashlib.sha256(pathlib.Path(unit['object']).read_bytes()).hexdigest()
        text = pathlib.Path(unit['dependency_file']).read_text().replace('\\\n', ' ')
        unit['dependencies'] = shlex.split(text.split(':', 1)[1])
    receipt_path.write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({'source':unit['source'], 'returncode':result.returncode, 'seconds':unit['seconds']}), flush=True)
    if result.returncode:
        print(log.read_text())
        sys.exit(result.returncode)
