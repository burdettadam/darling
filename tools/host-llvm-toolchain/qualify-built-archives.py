#!/usr/bin/env python3
"""Compare real complete archive targets from an untouched CLI build.

Read CMake's generated Unix Makefiles link command as data. Never execute it
or substitute the candidate into the installed runtime. The output is a host
archive observation, not a guest or package acceptance result.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile


TARGETS = (
    ('src/libdarlingdbus', 'darling_dbus_loader'),
    ('src/libtexturecodec', 'darling_texturecodec'),
)
LIMIT = 8 * 1024 * 1024


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def bounded_text(path):
    with path.open('rb') as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError(f'Generated command or response file is too large: {path}')
    return raw.decode('utf-8')


def confined(directory, name):
    if not name or '\n' in name or '\r' in name:
        raise ValueError('Unexpected empty or multiline pathname')
    raw = Path(name)
    path = (directory / raw).resolve(strict=True)
    if not path.is_relative_to(directory) or not path.is_file():
        raise ValueError(f'Expected a regular file within the target build directory: {name}')
    return path


def link_objects(directory, target, ar, ranlib):
    """Accept only a retained ar create/append sequence and final ranlib.

    One level of CMake-generated object response files is accepted. Unknown
    commands, options, target archives and nested response files fail closed.
    The regular object list order, including duplicate basenames, matters.
    """
    directory = directory.resolve(strict=True)
    archive = confined(directory, f'lib{target}.a')
    link = confined(directory, f'CMakeFiles/{target}.dir/link.txt')
    paths = []
    finished = False
    for line in bounded_text(link).splitlines():
        argv = shlex.split(line)
        if not argv:
            continue
        executable = Path(argv[0])
        if not executable.is_absolute() or finished:
            raise ValueError('Unexpected command in generated archive rule')
        command = executable.resolve(strict=True)
        if command == ranlib.resolve(strict=True):
            if len(argv) != 2 or confined(directory, argv[1]) != archive or not paths:
                raise ValueError('Unexpected retained ranlib command')
            finished = True
            continue
        if (command != ar.resolve(strict=True) or len(argv) < 4 or
                argv[1].lstrip('-') not in ('qc', 'cq', 'q', 'rc', 'cr', 'rcs') or
                confined(directory, argv[2]) != archive):
            raise ValueError('Unexpected retained ar command')
        for operand in argv[3:]:
            names = (shlex.split(bounded_text(confined(directory, operand[1:])))
                     if operand.startswith('@') else [operand])
            if not names:
                raise ValueError('Empty archive response file')
            for name in names:
                if name.startswith(('-', '@')) or not name.endswith('.o'):
                    raise ValueError(f'Unexpected archive object operand: {name}')
                obj = confined(directory, name)
                if not obj.is_relative_to(directory / f'CMakeFiles/{target}.dir'):
                    raise ValueError('Object is outside the selected target object directory')
                paths.append(obj)
    if not paths or not finished:
        raise ValueError('Incomplete retained archive command sequence')
    return archive, paths


def invoke(executable, *args, cwd):
    cmd = [str(executable), *map(str, args)]
    result = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=120)
    if result.returncode:
        raise ValueError(f'{executable.name} exited {result.returncode}: '
                         f'{result.stderr[-3000:].decode(errors="replace")}')
    return result.stdout


def archive_observation(ar, nm, directory, archive_name):
    members = invoke(ar, 't', archive_name, cwd=directory).decode().splitlines()
    # Both inputs have the same basename in separate directories, so archive
    # paths in tool output do not obscure a changed symbol table or index.
    symbols = invoke(nm, '--print-armap', '--defined-only', '--format=posix',
                     archive_name, cwd=directory)
    if not members or b'Archive map' not in symbols:
        raise ValueError('Empty archive member or symbol observation')
    return members, symbols


def qualify(build, relative, target, retained_ar, retained_ranlib, libtool, ar, nm):
    archive, objects = link_objects(build / relative, target, retained_ar, retained_ranlib)
    source_before = digest(archive)
    object_before = [(path, digest(path)) for path in objects]
    if len({path.name for path in objects}) != len(objects):
        raise ValueError('Real target has duplicate member names; byte comparison needs an occurrence-aware reader')
    with tempfile.TemporaryDirectory(prefix=f'darling-{target}-') as temp:
        work = Path(temp)
        legacy, candidate, repeat = [work / name for name in ('legacy', 'candidate', 'repeat')]
        for directory in (legacy, candidate, repeat):
            directory.mkdir()
        shutil.copyfile(archive, legacy / archive.name)
        inputs = work / 'objects.txt'
        inputs.write_text('\n'.join(str(path) for path in objects) + '\n')
        for directory in (candidate, repeat):
            invoke(libtool, '-static', '-D', '-filelist', inputs, '-o',
                   directory / archive.name, cwd=directory)
        retained_members, retained_symbols = archive_observation(ar, nm, legacy, archive.name)
        candidate_members, candidate_symbols = archive_observation(ar, nm, candidate, archive.name)
        if retained_members != [p.name for p in objects]:
            raise ValueError('Retained archive member order differs from generated object list')
        if candidate_members != retained_members:
            raise ValueError('Candidate archive member order differs from retained archive')
        if candidate_symbols != retained_symbols:
            raise ValueError('Candidate archive symbol/index observation differs from retained archive')
        for path, expected in object_before:
            for directory in (legacy, candidate):
                contents = invoke(ar, 'p', archive.name, path.name, cwd=directory)
                if hashlib.sha256(contents).hexdigest() != expected:
                    raise ValueError(f'{directory.name} member bytes differ from object: {path.name}')
        candidate_hash = digest(candidate / archive.name)
        if candidate_hash != digest(repeat / archive.name):
            raise ValueError('Candidate archive is not deterministic across identical complete rebuilds')
        if digest(archive) != source_before or any(digest(p) != h for p, h in object_before):
            raise ValueError('A retained archive or original object changed during qualification')
        return {'target': target, 'qualified': True, 'members': len(objects),
                'retained_sha256': source_before, 'candidate_sha256': candidate_hash,
                'symbol_observation_sha256': hashlib.sha256(candidate_symbols).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('build', 'libtool', 'ar', 'nm', 'retained-ar', 'retained-ranlib', 'report'):
        parser.add_argument('--' + arg, required=True, type=Path)
    args = parser.parse_args()
    # Preserve the basename of LLVM multicall executables.
    for key in ('build', 'libtool', 'ar', 'nm', 'retained_ar', 'retained_ranlib', 'report'):
        setattr(args, key, getattr(args, key).absolute())
    cache = bounded_text(args.build / 'CMakeCache.txt')
    archs = [line.split('=', 1)[1] for line in cache.splitlines()
             if line.startswith('DARLING_ARCHS:') and '=' in line]
    if archs != ['x86_64']:
        parser.error('This real-object lane requires the normal x86_64 CLI build')
    results = []
    for relative, target in TARGETS:
        try:
            results.append(qualify(args.build, relative, target, args.retained_ar,
                                   args.retained_ranlib, args.libtool, args.ar, args.nm))
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            results.append({'target': target, 'qualified': False, 'diagnostic': str(error)})
    report = {'scope': 'complete CLI build archives; no installed or guest selection',
              'qualified': all(r['qualified'] for r in results), 'targets': results}
    output = json.dumps(report, indent=2) + '\n'
    args.report.write_text(output)
    print(output, end='')
    return 0 if report['qualified'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
