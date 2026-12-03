#!/usr/bin/env python3
import json
import pathlib
import subprocess
import sys
evidence = pathlib.Path(__file__).resolve().parent
repo = pathlib.Path('/workspace/scratch/8c7f57c41726/darling/src/external/darlingserver')
prior_path = pathlib.Path('/workspace/scratch/b727ada4b839/process-tu-compile-final/receipt.json')
prior = json.loads(prior_path.read_text())
parent_path = pathlib.Path('/workspace/scratch/b727ada4b839/normal-cli-build-c91f648/configure-1.json')
environment = json.loads(parent_path.read_text())['environment']
compiler = pathlib.Path(prior['compiler']['path'])
environment.update({'CC':str(compiler.with_name('clang')), 'CXX':str(compiler)})
inputs = {str(pathlib.Path(value).resolve()) for unit in prior['units'] for value in unit['dependencies']}
inputs.update([str(pathlib.Path(__file__).resolve()), str(evidence / 'compile-production-units.py'), str(prior_path), str(parent_path)])
argv = [sys.executable, str(evidence / 'record-run.py'), '--cwd', str(repo)]
for key, value in environment.items():
    argv += ['--env', key + '=' + value]
for value in sorted(inputs):
    argv += ['--input', value]
argv += ['production-tu-compile', '--', sys.executable, str(evidence / 'compile-production-units.py')]
sys.exit(subprocess.run(argv).returncode)
