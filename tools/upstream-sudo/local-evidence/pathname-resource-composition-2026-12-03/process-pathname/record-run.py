#!/usr/bin/env python3
"""Record exact execution inputs and preserve source bytes before each run."""
import argparse
import datetime
import hashlib
import json
import os
import pathlib
import shutil
import stat
import subprocess
import sys
import time

parser = argparse.ArgumentParser()
parser.add_argument('label')
parser.add_argument('--cwd', required=True)
parser.add_argument('--env', action='append', default=[])
parser.add_argument('--input', action='append', default=[])
parser.add_argument('--timeout', type=int, default=240)
parser.add_argument('command', nargs=argparse.REMAINDER)
args = parser.parse_args()
command = args.command[1:] if args.command[:1] == ['--'] else args.command
if not command:
    parser.error('a command is required')
evidence = pathlib.Path(__file__).resolve().parent
run = evidence / args.label
run.mkdir(exist_ok=False)
objects = evidence / 'source-objects'
objects.mkdir(exist_ok=True)
repository = pathlib.Path('/workspace/scratch/8c7f57c41726/darling/src/external/darlingserver')
publisher = repository.parents[2]

def digest(content):
    return hashlib.sha256(content).hexdigest()

def capture():
    names = subprocess.check_output(['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard'], cwd=repository).split(b'\0')
    prefixes = ('filesystem', 'process', 'thread', 'image-generation', 'guest-metadata', 'protected-installation', 'startup-directories', 'readable-object', 'utility', 'rpc', 'task-credentials')
    paths = []
    for name in names:
        if not name:
            continue
        rel = pathlib.Path(os.fsdecode(name))
        if (rel.name.startswith(prefixes) or rel.name.startswith(tuple('run-' + prefix for prefix in prefixes)) or
                'process-filesystem-stubs' in rel.parts or 'credentials-stubs' in rel.parts or
                rel.as_posix() in ('scripts/generate-rpc-wrappers.py', 'CMakeLists.txt', 'tests/CMakeLists.txt', 'duct-tape/include/darlingserver/duct-tape/task.h')):
            paths.append(repository / rel)
    paths += [publisher / name for name in ['AGENTS.md', 'tests/image-generation.py', 'tools/install/publish-image-generation.py', 'cmake/guest-metadata-payloads.py']]
    paths += [pathlib.Path(name).resolve() for name in args.input]
    paths += [pathlib.Path(__file__).resolve()]
    entries = []
    for path in sorted(set(paths)):
        if not path.exists() and not path.is_symlink():
            entries.append({'path': str(path), 'missing': True})
            continue
        mode = path.lstat().st_mode
        if stat.S_ISDIR(mode):
            entries.append({'path': str(path), 'directory_or_gitlink': True})
            continue
        content = os.readlink(path).encode() if stat.S_ISLNK(mode) else path.read_bytes()
        sha = digest(content)
        target = objects / sha
        if not target.exists():
            target.write_bytes(content)
        entries.append({'path': str(path), 'mode': oct(stat.S_IMODE(mode)), 'symlink': stat.S_ISLNK(mode), 'bytes': len(content), 'sha256': sha})
    return entries

environment = os.environ.copy()
overrides = {}
for value in args.env:
    key, separator, content = value.partition('=')
    if not separator:
        parser.error('--env requires NAME=value')
    environment[key] = content
    overrides[key] = content
selected_environment = ['PATH', 'LD_LIBRARY_PATH', 'CC', 'CXX', 'ASAN_OPTIONS', 'UBSAN_OPTIONS', 'PROCESS_FILESYSTEM_SANITIZE', 'OPEN_DESCRIPTION_SANITIZE', 'DSERVER_IMAGE_PUBLISHER_ROOT', 'LANG', 'LC_ALL', 'TZ', 'TMPDIR', 'PKG_CONFIG_PATH', 'PKG_CONFIG_SYSROOT_DIR']
tools = {}
for name in ['cc', 'c++', 'ld', 'python3']:
    executable = shutil.which(environment.get({'cc': 'CC', 'c++': 'CXX'}.get(name, ''), name), path=environment.get('PATH'))
    if executable:
        actual = pathlib.Path(executable).resolve()
        result = subprocess.run([executable, '--version'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=environment)
        tools[name] = {'path': executable, 'resolved_path': str(actual), 'sha256': digest(actual.read_bytes()), 'version_output': result.stdout, 'version_returncode': result.returncode}
if pathlib.Path(command[0]).name in ['cmake', 'ctest']:
    actual = pathlib.Path(command[0]).resolve()
    result = subprocess.run([command[0], '--version'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=environment)
    tools[actual.name] = {'path': command[0], 'resolved_path': str(actual), 'sha256': digest(actual.read_bytes()), 'version_output': result.stdout, 'version_returncode': result.returncode}
before = capture()
(run / 'sources-before.json').write_text(json.dumps(before, indent=2) + '\n')
metadata = {
    'kind': 'execution-recorded-before-run',
    'started_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'argv': command,
    'cwd': str(pathlib.Path(args.cwd).resolve()),
    'environment_overrides': overrides,
    'relevant_environment': {key: environment.get(key) for key in selected_environment},
    'environment_scope': 'Explicit overrides and build/test-affecting variables; unrelated environment secrets are neither read into this receipt nor exposed.',
    'timeout_seconds': args.timeout,
    'repository_head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=repository, text=True).strip(),
    'repository_status': subprocess.check_output(['git', 'status', '--short'], cwd=repository, text=True),
    'recorder_sha256': digest(pathlib.Path(__file__).read_bytes()),
    'toolchain': tools,
    'source_files_before': len(before),
    'source_objects': '../source-objects/<sha256>',
    'source_snapshot_before_execution': True,
    'additional_inputs': args.input,
}
(run / 'execution.json').write_text(json.dumps(metadata, indent=2) + '\n')
start = time.monotonic()
with (run / 'output.log').open('wb') as output:
    try:
        result = subprocess.run(command, cwd=args.cwd, env=environment, stdout=output, stderr=subprocess.STDOUT, timeout=args.timeout)
        code = result.returncode
    except subprocess.TimeoutExpired:
        code = 124
        metadata['timed_out'] = True
    except OSError as error:
        code = 126
        metadata['command_executed'] = False
        metadata['launch_error'] = {'type': type(error).__name__, 'errno': error.errno, 'message': str(error)}
        output.write((str(error) + '\n').encode())
metadata['elapsed_seconds'] = round(time.monotonic() - start, 6)
metadata['returncode'] = code
metadata['finished_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
after = capture()
(run / 'sources-after.json').write_text(json.dumps(after, indent=2) + '\n')
metadata['source_stable'] = before == after
metadata['output_sha256'] = digest((run / 'output.log').read_bytes())
(run / 'execution.json').write_text(json.dumps(metadata, indent=2) + '\n')
print(json.dumps({'run': str(run), 'returncode': code, 'source_stable': metadata['source_stable'], 'elapsed_seconds': metadata['elapsed_seconds']}))
print('\n'.join((run / 'output.log').read_text(errors='replace').splitlines()[-14:]))
sys.exit(code)
