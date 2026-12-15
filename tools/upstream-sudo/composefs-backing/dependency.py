#!/usr/bin/env python3
"""Stage and bind the small Composefs source-FD policy patch before Cargo runs.

This is an ordinary-user build operation. It never changes Cargo's downloaded
Git cache and never treats a path dependency as an unmodified Git dependency.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess


UPSTREAM_URL = 'https://github.com/composefs/composefs-rs'
UPSTREAM_REVISION = '9e20e108876790b34500e24607a76ff2e5377fc5'
CONTRACT = 'patches/composefs-source-fd.json'
PATCH = 'patches/composefs-source-fd.patch'
PACKAGES = ('composefs', 'composefs-ioctls')
MAX_FILE = 8 * 1024**2
MAX_TREE = 32 * 1024**2
MAX_FILES = 4096


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def regular(path, limit=MAX_FILE):
    descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
                0 <= before.st_size <= limit, 'dependency input is not a bounded regular file: ' + str(path))
        with os.fdopen(descriptor, 'rb', closefd=False) as stream:
            raw = stream.read(limit + 1)
        after, named = os.fstat(descriptor), path.lstat()
        require(len(raw) == before.st_size and all(getattr(before, field) == getattr(after, field) ==
                getattr(named, field) for field in
                ('st_dev', 'st_ino', 'st_size', 'st_mode', 'st_nlink', 'st_mtime_ns', 'st_ctime_ns')),
                'dependency input changed while reading: ' + str(path))
        return raw
    finally:
        os.close(descriptor)


def hex_value(value, size):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{' + str(size) + '}', value) is not None


def safe_name(name):
    return isinstance(name, str) and name and not name.startswith('/') and all(
        part not in ('', '.', '..', '.git') for part in name.split('/')) and '\\' not in name and '\x00' not in name


def validate_contract(value):
    fields = {'format', 'upstream_url', 'upstream_revision', 'upstream_tree', 'patched_tree',
              'patch_sha256', 'changed_paths', 'original_files', 'patched_files',
              'erofs_source_fd_required', 'optional_features', 'source_digest', 'tracked_files', 'source_bytes'}
    require(isinstance(value, dict) and set(value) == fields and type(value['format']) is int and
            value['format'] == 1 and value['upstream_url'] == UPSTREAM_URL and
            value['upstream_revision'] == UPSTREAM_REVISION and
            all(hex_value(value[key], 40) for key in ('upstream_tree', 'patched_tree')) and
            hex_value(value['patch_sha256'], 64) and value['erofs_source_fd_required'] is True and
            value['optional_features'] == [] and hex_value(value['source_digest'], 64) and
            type(value['tracked_files']) is int and 1 <= value['tracked_files'] <= MAX_FILES and
            type(value['source_bytes']) is int and 1 <= value['source_bytes'] <= MAX_TREE,
            'Composefs dependency patch contract differs')
    paths = value['changed_paths']
    require(isinstance(paths, list) and 1 <= len(paths) <= 8 and
            all(safe_name(name) for name in paths) and paths == sorted(set(paths)),
            'Composefs patch path membership differs')
    for field in ('original_files', 'patched_files'):
        require(isinstance(value[field], dict) and set(value[field]) == set(paths) and
                all(hex_value(item, 64) for item in value[field].values()),
                'Composefs patch file binding differs: ' + field)
    require(value['upstream_tree'] != value['patched_tree'] and
            value['original_files'] != value['patched_files'], 'Composefs patch does not change its bound source')


def contract(here):
    raw = regular(here / CONTRACT, 65536)
    value = json.loads(raw)
    validate_contract(value)
    require(digest(regular(here / PATCH, 128 * 1024)) == value['patch_sha256'],
            'Composefs patch bytes differ from their contract')
    return value, digest(raw)


def git(directory, *arguments):
    return subprocess.check_output(['/usr/bin/git', '-C', str(directory), *arguments],
                                   stdin=subprocess.DEVNULL, timeout=30)


def inspect(directory, value, *, patched):
    """Verify every tracked input, including files outside the changed path set."""
    require(directory.is_absolute() and directory.resolve(strict=True) == directory,
            'Composefs dependency checkout is not canonical')
    require(git(directory, 'rev-parse', 'HEAD').decode().strip() == value['upstream_revision'] and
            git(directory, 'rev-parse', 'HEAD^{tree}').decode().strip() == value['upstream_tree'],
            'Composefs dependency base commit or tree differs')
    selected_tree = value['patched_tree'] if patched else value['upstream_tree']
    require(git(directory, 'write-tree').decode().strip() == selected_tree,
            'Composefs dependency index tree differs')
    require(not git(directory, 'diff', '--no-ext-diff', '--no-textconv', '--name-only') and
            not git(directory, 'ls-files', '--others', '-z'),
            'Composefs dependency contains unstaged or untracked inputs')
    changed = git(directory, 'diff', '--cached', '--name-only', 'HEAD').decode().splitlines()
    require(changed == (value['changed_paths'] if patched else []), 'Composefs dependency changed unexpected paths')
    entries = git(directory, 'ls-files', '--stage', '-z').split(b'\0')
    require(entries[-1:] == [b''] and 1 <= len(entries) - 1 <= MAX_FILES,
            'Composefs dependency inventory exceeds its bound')
    files, total = {}, 0
    for entry in entries[:-1]:
        header, raw_name = entry.split(b'\t', 1)
        mode, blob, stage = header.decode('ascii').split()
        name = raw_name.decode('utf-8')
        require(safe_name(name) and mode in ('100644', '100755', '120000') and stage == '0' and hex_value(blob, 40),
                'Composefs dependency contains an unsupported or conflicted input')
        path = directory / name
        require(path.parent.resolve(strict=True) == path.parent, 'Composefs dependency source traverses a symlink')
        if mode == '120000':
            # Upstream has example/configuration symlinks. Bind their literal
            # bytes without opening their targets, which can be outside this tree.
            before = path.lstat()
            require(stat.S_ISLNK(before.st_mode), 'Composefs dependency symlink was substituted')
            raw = os.fsencode(os.readlink(path))
            after = path.lstat()
            require(all(getattr(before, field) == getattr(after, field) for field in
                        ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')),
                    'Composefs dependency symlink changed while reading')
        else:
            raw = regular(path)
        total += len(raw)
        require(total <= MAX_TREE, 'Composefs dependency total bytes exceed their bound')
        actual_blob = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        require(actual_blob == blob and (mode == '120000' or
                bool(path.stat().st_mode & 0o111) == (mode == '100755')),
                'Composefs dependency working file differs from its index: ' + name)
        files[name] = digest(raw)
    expected = value['patched_files'] if patched else value['original_files']
    require(all(files.get(name) == item for name, item in expected.items()),
            'Composefs dependency changed-file hashes differ')
    return {'source_digest': digest(encoded(files)), 'tracked_files': len(files), 'source_bytes': total}


def stage(here, work, commands):
    value, contract_sha = contract(here)
    directory = work / 'composefs-source'
    directory.mkdir(mode=0o700)
    commands.run('initialize isolated Composefs dependency checkout',
                 ['/usr/bin/git', 'init', '--quiet', str(directory)], 15)
    commands.run('fetch exact Composefs dependency revision',
                 ['/usr/bin/git', '-C', str(directory), 'fetch', '--no-tags', '--depth=1',
                  UPSTREAM_URL, UPSTREAM_REVISION], 120)
    commands.run('check out exact Composefs dependency revision',
                 ['/usr/bin/git', '-C', str(directory), '-c', 'core.autocrlf=false',
                  'checkout', '--quiet', '--detach', 'FETCH_HEAD'], 30)
    inspect(directory, value, patched=False)
    commands.run('check source-FD policy patch against exact upstream',
                 ['/usr/bin/git', '-C', str(directory), 'apply', '--check', '--index',
                  '--whitespace=error-all', str(here / PATCH)], 15)
    commands.run('apply source-FD policy patch to isolated dependency',
                 ['/usr/bin/git', '-C', str(directory), 'apply', '--index',
                  '--whitespace=error-all', str(here / PATCH)], 15)
    observed = inspect(directory, value, patched=True)
    require(observed == {key: value[key] for key in ('source_digest', 'tracked_files', 'source_bytes')},
            'Composefs patched source inventory differs from its contract')
    report = {'contract_sha256': contract_sha, 'patch_sha256': value['patch_sha256'],
              'upstream_tree': value['upstream_tree'], 'patched_tree': value['patched_tree'], **observed}
    return directory, value, report


def cargo_config(directory, work):
    path = work / 'composefs-patch.toml'
    text = '[patch.' + json.dumps(UPSTREAM_URL) + ']\n'
    for name in PACKAGES:
        target = directory / 'crates' / name
        require(target.resolve(strict=True) == target, 'patched dependency path is not canonical')
        text += name + ' = { path = ' + json.dumps(str(target)) + ' }\n'
    with path.open('x', encoding='utf-8') as output:
        output.write(text)
    return path


def resolved_packages(metadata, directory):
    result = {}
    for name in PACKAGES:
        packages = [item for item in metadata['packages'] if item['name'] == name]
        expected_path = directory / 'crates' / name / 'Cargo.toml'
        require(len(packages) == 1 and 'source' in packages[0] and packages[0]['source'] is None and
                packages[0].get('version') == '0.10.1' and
                packages[0].get('manifest_path') == str(expected_path) and
                expected_path.resolve(strict=True) == expected_path,
                'Cargo did not select the bound patched dependency: ' + name)
        nodes = [item for item in metadata['resolve']['nodes'] if item['id'] == packages[0]['id']]
        require(len(nodes) == 1 and nodes[0]['features'] == [], 'unexpected Composefs dependency features: ' + name)
        result[name] = {'source': None, 'version': packages[0]['version'], 'features': [],
                        'manifest': 'crates/' + name + '/Cargo.toml'}
    return result


def validate_receipt(value, here, source_files, module):
    expected, contract_sha = contract(here)
    require(isinstance(value, dict) and set(value) == {'contract_sha256', 'patch_sha256', 'upstream_tree',
                'patched_tree', 'source_digest', 'tracked_files', 'source_bytes'} and
            value['contract_sha256'] == contract_sha == source_files[module + '/' + CONTRACT] and
            value['patch_sha256'] == expected['patch_sha256'] == source_files[module + '/' + PATCH] and
            all(type(value[key]) is type(expected[key]) and value[key] == expected[key] for key in
                ('upstream_tree', 'patched_tree', 'source_digest', 'tracked_files', 'source_bytes')),
            'Composefs patched dependency receipt differs')
