#!/usr/bin/env python3
"""Optional development-only seed of pinned Git object packs, never Git metadata."""
import argparse
import os
from pathlib import Path, PurePosixPath
import re
import resource
import shutil
import subprocess
import tempfile

MAX_PACK = 64 * 1024**2
MAX_TOTAL = 256 * 1024**2
MAX_MODULES = 8


def git(root, *args, deadline=90, **kwargs):
    return subprocess.run(['git', '-C', str(root), *map(str, args)],
                          check=True, timeout=deadline, **kwargs)


def output(root, *args):
    return git(root, *args, stdout=subprocess.PIPE).stdout


def safe_relative(value):
    relative = PurePosixPath(value)
    if relative.is_absolute() or not relative.parts or '..' in relative.parts or str(relative) != value:
        raise ValueError('invalid relative submodule name')
    return Path(value)


def modules(root):
    pins = {}
    for row in output(root, 'ls-files', '--stage', '-z').split(b'\0'):
        if row.startswith(b'160000 '):
            metadata, name = row.split(b'\t', 1)
            pin = metadata.split()[1].decode()
            if not re.fullmatch('[a-f0-9]{40}', pin):
                raise ValueError('invalid SHA-1 gitlink')
            pins[os.fsdecode(name)] = pin
    entries = output(root, 'config', '-z', '--file', '.gitmodules', '--get-regexp', r'^submodule\..*\.path$')
    for row in entries.split(b'\0'):
        if not row:
            continue
        key, path = os.fsdecode(row).split('\n', 1)
        name = key[len('submodule.'):-len('.path')]
        if path in pins:
            yield safe_relative(name), safe_relative(path), pins[path]


def valid_cache(cache):
    if not cache.is_dir() or cache.is_symlink() or cache.resolve() != cache:
        raise ValueError('Git seed directory is not canonical')
    total = 0
    for path in cache.iterdir():
        if (not re.fullmatch('[a-f0-9]{40}\\.pack', path.name) or not path.is_file()
                or path.is_symlink() or path.stat().st_nlink != 1):
            raise ValueError('only single-link pinned object packs may be cached')
        size = path.stat().st_size
        if not 0 < size <= MAX_PACK:
            raise ValueError('Git seed pack exceeded bound')
        total += size
    if total > MAX_TOTAL or len(list(cache.iterdir())) > MAX_MODULES:
        raise ValueError('Git seed exceeded total bound')
    return total


def restore(root, cache):
    if not cache.exists():
        return 0
    try:
        valid_cache(cache)
    except ValueError:
        print('Invalid bounded Git seed; falling back to ordinary checkout', flush=True)
        return 0
    git(root, 'submodule', 'init')
    git_root = Path(os.fsdecode(output(root, 'rev-parse', '--absolute-git-dir').strip()))
    count = 0
    for name, path, pin in modules(root):
        pack = cache / (pin + '.pack')
        if not pack.is_file():
            continue
        tree = root / path
        gitdir = git_root / 'modules' / name
        # Never overwrite checkout state. The normal recursive checkout owns
        # all non-cached modules, nested modules, remotes and worktree checks.
        if (tree.resolve() != tree or gitdir.resolve() != gitdir or gitdir.exists()
                or (tree.exists() and (not tree.is_dir() or any(tree.iterdir())))):
            continue
        with tempfile.TemporaryDirectory(prefix='git-seed-verify-') as directory:
            scratch = Path(directory)
            try:
                git(scratch, 'init', '--bare', '-q')
                (scratch / 'shallow').write_text(pin + '\n')
                with pack.open('rb') as data:
                    git(scratch, 'index-pack', '--stdin', '--strict', stdin=data, stdout=subprocess.DEVNULL)
                if output(scratch, 'cat-file', '-t', pin).strip() != b'commit':
                    raise ValueError('Git seed did not contain pinned commit')
                git(scratch, 'fsck', '--strict', '--no-reflogs', pin, stdout=subprocess.DEVNULL)
            except (subprocess.SubprocessError, OSError, ValueError):
                print('Rejected seed; using ordinary checkout for ' + str(path), flush=True)
                continue
            remote = os.fsdecode(output(root, 'config', '--get', 'submodule.' + str(name) + '.url').strip())
            gitdir.parent.mkdir(parents=True, exist_ok=True)
            git(root, 'init', '-q', '--separate-git-dir', gitdir, tree)
            (gitdir / 'shallow').write_text(pin + '\n')
            for entry in (scratch / 'objects/pack').iterdir():
                if entry.suffix not in ('.pack', '.idx') or not entry.is_file():
                    continue
                shutil.copyfile(entry, gitdir / 'objects/pack' / entry.name)
            git(tree, 'remote', 'add', 'origin', remote)
            git(tree, 'checkout', '--detach', pin, stdout=subprocess.DEVNULL)
            if output(tree, 'rev-parse', 'HEAD').strip().decode() != pin:
                raise ValueError('seed checkout differs from the root gitlink')
            count += 1
    print(f'Git seed restored {count} pinned top-level modules', flush=True)
    return count


def save(root, cache):
    cache.mkdir(parents=True, exist_ok=True)
    if any(cache.iterdir()):
        raise ValueError('new Git seed directory must be empty')
    candidates = []
    for _, path, pin in modules(root):
        tree = root / path
        counts = output(tree, 'count-objects', '-v').decode()
        size = int(re.search(r'^size-pack: (\d+)$', counts, re.MULTILINE)[1]) * 1024
        if 0 < size <= MAX_PACK:
            candidates.append((size, path, pin))
    total = 0
    for size, path, pin in sorted(candidates, reverse=True):
        if len(list(cache.iterdir())) >= MAX_MODULES or total + size > MAX_TOTAL:
            continue
        if (cache / (pin + '.pack')).exists():
            continue
        tree = root / path
        if output(tree, 'rev-parse', 'HEAD').strip().decode() != pin:
            raise ValueError('cannot seed an unpinned worktree')
        with tempfile.TemporaryDirectory(prefix='git-seed-pack-') as directory:
            candidate = Path(directory) / 'candidate.pack'
            try:
                with candidate.open('wb') as data:
                    git(tree, 'pack-objects', '--stdout', '--revs', input=(pin + '\n').encode(), stdout=data,
                        deadline=45, preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_PACK, MAX_PACK)))
                actual = candidate.stat().st_size
                if not 0 < actual <= MAX_PACK or total + actual > MAX_TOTAL:
                    continue
                shutil.copyfile(candidate, cache / (pin + '.pack'))
                total += actual
            except (subprocess.SubprocessError, OSError):
                print('Skipping failed seed pack for ' + str(path), flush=True)
    valid_cache(cache)
    print(f'Git seed saved {len(list(cache.iterdir()))} packs, {total} bytes', flush=True)
    return total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('restore', 'save'))
    parser.add_argument('cache', type=Path)
    args = parser.parse_args()
    if os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted' or os.getuid() == 0:
        raise ValueError('development seed requires an ordinary hosted runner')
    if os.environ.get('GIT_LFS_SKIP_SMUDGE') != '1' and args.mode == 'restore':
        raise ValueError('restore must defer LFS materialization')
    (restore if args.mode == 'restore' else save)(Path.cwd().resolve(), args.cache.absolute())


if __name__ == '__main__':
    main()
