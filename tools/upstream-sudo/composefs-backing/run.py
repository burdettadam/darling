#!/usr/bin/env python3
"""Bounded upstream Composefs investigation; never joins a Darling authority.

The ordinary actor retains only a mounted root descriptor. A supervisor runs
upstream GC after the mount helper exits and before the actor opens A-only data.
Identity-only FID refusal blocks the candidate without discarding independent
integrity, retention, confinement, or storage observations.
"""
import argparse
import ctypes
import errno
import fcntl
import hashlib
import importlib.util
import json
import mmap
import os
from pathlib import Path
import platform
import re
import resource
import stat
import sys
import tempfile
import time


HERE = Path(__file__).resolve().parent
MAX_PROBE = 32 * 1024**2
MAX_TRACE = 128 * 1024
OVERLAY_MAGIC = 0x794c7630
EROFS_MAGIC = 0xe0f5e1e2
RUNTIME_DIRECTORY = '/opt/composefs-runtime'
RUNTIME_MANIFEST = {'loader': RUNTIME_DIRECTORY + '/ld-linux-x86-64.so.2',
                    'library_path': RUNTIME_DIRECTORY}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fixture_module = load('composefs_native_fixture', HERE / 'fixture.py')
native, shared, erofs = fixture_module.native, fixture_module.shared, fixture_module.erofs
require, encoded = native.require, native.encoded
vm = load('composefs_native_vm_contract', HERE / 'vm-run.py')
UNQUALIFIED = native.controller.UNQUALIFIED


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def read_regular(path, limit=2 * 1024**2):
    descriptor = os.open(path, native.READ)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= limit,
                'input is not a bounded regular file: ' + str(path))
        raw = os.pread(descriptor, limit + 1, 0)
        require(len(raw) == before.st_size and native.stable_fields(before) ==
                native.stable_fields(os.fstat(descriptor)) == native.stable_fields(path.lstat()),
                'input changed while being read: ' + str(path))
        return raw
    finally:
        os.close(descriptor)


class Probe:
    """Only command adaptation and evidence capture; storage and GC are upstream."""
    def __init__(self, path, runtime, commands):
        self.prefix = [runtime['loader'], '--library-path', runtime['library_path'], str(path)]
        self.commands = commands
        self.serial = 0

    def call(self, command, *arguments, allow_failure=False, trace=None):
        argv = self.prefix + [command] + [str(value) for value in arguments]
        if trace is not None:
            argv = ['/usr/bin/strace', '-qq', '-f', '-s', '256', '-e',
                    'trace=fsopen,fsconfig,fsmount,move_mount,open_tree,mount_setattr,flock,close',
                    '-o', str(trace)] + argv
        self.serial += 1
        label = 'composefs-' + str(self.serial) + '-' + command
        start, previous = time.monotonic(), len(self.commands)
        try:
            record = erofs.tool(argv, self.commands, label, shared, timeout=20)
        except ValueError:
            require(len(self.commands) == previous + 1, 'helper failed without a terminal command record')
            record = self.commands[-1]
            if not allow_failure or not record.get('terminal_observed') or record.get('returncode') != 2:
                raise
        record['elapsed_ms'] = round((time.monotonic() - start) * 1000, 3)
        value = json.loads(record['stdout'])
        require(isinstance(value, dict) and value.get('schema') == 1 and value.get('command') == command and
                type(value.get('ok')) is bool and record['returncode'] == (0 if value['ok'] else 2),
                'helper JSON, exit status, or command differs')
        require(allow_failure or value['ok'], 'required upstream command refused: ' + command)
        return value


def validate_profile(value):
    require(isinstance(value, dict) and value.get('production_activation') is False,
            'upstream helper selected production activation')
    require(value.get('erofs_source_fd_required') is True and value.get('proc_source_fallback') is False and
            value.get('composefs_commit') == vm.UPSTREAM_REV and value.get('composefs_optional_features') == [] and
            value.get('pre_6_15') is False and value.get('rhel9') is False,
            'upstream helper lacks the bound source-FD-only profile')


def trace_observation(path):
    raw = read_regular(path, MAX_TRACE)
    lines = raw.decode('utf-8').splitlines()
    events = [line for line in lines if any(word in line for word in
              ('fsopen(', 'fsconfig(', 'fsmount(', 'move_mount(', 'mount_setattr(', 'flock('))]
    # OverlayFS intentionally has its own composefs:<digest> source string.
    # Associate source options with the actual fsopen context, retiring close
    # eras so reuse of an EROFS descriptor number cannot misclassify it.
    contexts, source, selected, fallback, unknown = {}, [], [], [], []
    for line in lines:
        match = re.fullmatch(r'(?:(?:\[pid )?(\d+)(?:\])?\s+)?([a-z_]+)\((.*)\)\s+=\s+(.*)', line)
        if not match:
            continue
        pid, operation, arguments, returned = match.groups()
        if operation == 'fsopen':
            kind = re.match(r'"([^"]+)",', arguments)
            if kind and returned.isdigit():
                contexts[(pid, int(returned))] = kind[1]
        elif operation == 'close' and arguments.isdigit() and returned == '0':
            contexts.pop((pid, int(arguments)), None)
        elif operation == 'fsconfig':
            option = re.match(r'(\d+), (FSCONFIG_[A-Z_]+), "source",', arguments)
            if not option:
                continue
            kind = contexts.get((pid, int(option[1])))
            source.append({'filesystem': kind, 'event': line})
            if kind == 'erofs':
                if option[2] == 'FSCONFIG_SET_FD' and returned == '0':
                    selected.append(line)
                elif option[2] == 'FSCONFIG_SET_STRING':
                    fallback.append(line)
            elif kind != 'overlay':
                unknown.append(line)
    return {'sha256': sha256(raw), 'bytes': len(raw), 'events': events,
            'source_options': source, 'unknown_source_contexts': unknown,
            'source_fd_observed': len(selected) == 1 and not fallback and not unknown,
            'proc_path_fallback_observed': bool(fallback)}


def mount_observation(path, magic):
    descriptor = os.open(path, native.DIRECTORY)
    try:
        buffer = ctypes.create_string_buffer(512)
        native.checked(native.LIBC.fstatfs(descriptor, ctypes.byref(buffer)), 'observe mounted filesystem')
        observed_magic = ctypes.c_long.from_buffer(buffer).value
        mount_id = native.mount_id(descriptor)
        flags = os.fstatvfs(descriptor).f_flag
        records = [line for line in Path('/proc/self/mountinfo').read_text().splitlines()
                   if int(line.split()[0]) == mount_id]
        required = os.ST_RDONLY | os.ST_NOSUID | os.ST_NODEV
        require(observed_magic == magic and flags & required == required and len(records) == 1,
                'mounted filesystem type, attributes, or record differs')
        return {'filesystem_magic': observed_magic, 'mount_id': mount_id, 'mount_flags': flags,
                'readonly': True, 'nosuid': True, 'nodev': True, 'record': records[0]}
    finally:
        os.close(descriptor)


def object_path(repo, value):
    require(isinstance(value, str), 'upstream object path is not a string')
    path = Path(value)
    require(path.is_absolute() and path.resolve(strict=True) == path and
            path.is_relative_to(repo / 'objects'), 'upstream object escaped its repository')
    observed = path.lstat()
    require(stat.S_ISREG(observed.st_mode) and observed.st_uid == observed.st_gid == 0 and
            0 < observed.st_size <= 16 * 1024**2, 'upstream object is not bounded root-owned storage')
    return path


def partition(repo, build, fixture):
    images = build['images']
    objects = {}
    for generation in ('a', 'b'):
        image = images[generation]
        require(re.fullmatch('[0-9a-f]{64}', image['digest']) and image['ref'] == generation and
                image['format'] == {'composefs_version': 1, 'erofs_block_size': 4096},
                'upstream image selection or format differs')
        object_path(repo, image['object_path'])
        verity = image['verity']
        require(verity['digest'] == image['digest'] and verity['descriptor_version'] == 1 and
                verity['hash_algorithm'] == 'sha256' and verity['block_size'] == 4096 and
                verity['salt_size'] == 0 and verity['descriptor_digest_matches'] is True,
                'upstream image fs-verity descriptor differs')
        require(0 < len(image['objects']) <= 32, 'external object count exceeds fixture bound')
        objects[generation] = {}
        for row in image['objects']:
            require(re.fullmatch('[0-9a-f]{64}', row['digest']) and row['digest'] not in objects[generation],
                    'external object digest is invalid or repeated')
            path = object_path(repo, row['path'])
            require(path.lstat().st_size == row['size'], 'external object size differs')
            objects[generation][row['digest']] = row
    a_only = set(objects['a']) - set(objects['b'])
    b_only = set(objects['b']) - set(objects['a'])
    common = set(objects['a']) & set(objects['b'])
    # Only the explicitly authored selected disk corpus adds generation-
    # unique objects. Keep the original one-witness contract for all other
    # profiles. Use source declarations and metadata, not reads of live CAS
    # objects, so the actor still performs the first selected payload open.
    expected = {label: fixture['generations'][label]['expected'] for label in ('a', 'b')}
    disk_paths = {label: {name for name in rows if name.startswith('data/selected-disk-')}
                  for label, rows in expected.items()}
    additional_sizes = {'a': [], 'b': []}
    if any(disk_paths.values()):
        corpus = load('selected_disk_partition_inventory',
                      HERE.parents[1] / 'disk-image-consolidation/selected-corpus.py')
        for label in ('a', 'b'):
            authored = corpus.declarations(label)
            require(disk_paths[label] == set(authored), 'selected disk object declaration differs')
            for path, entry in authored.items():
                row = expected[label][path]
                require(row.get('type') == 'file' and row.get('size') == entry['bytes'] and
                        row.get('sha256') == entry['sha256'], 'selected disk object declaration differs')
                additional_sizes[label].append(entry['bytes'])
        require(all(corpus.declarations('a')[path]['sha256'] !=
                    corpus.declarations('b')[path]['sha256'] for path in disk_paths['a']),
                'selected disk object generation identity differs')
    require(common and len(a_only) == 1 + len(additional_sizes['a']) and
            len(b_only) == 1 + len(additional_sizes['b']), 'external object sharing partition differs')
    unique, additional = {}, {}
    for label, digests, witness in (('a', a_only, fixture_module.A_ONLY),
                                    ('b', b_only, fixture_module.B_ONLY)):
        rows = [objects[label][digest] for digest in sorted(digests)]
        witness_size = expected[label][witness]['size']
        candidates = [row for row in rows if row['size'] == witness_size]
        require(len(candidates) == 1, 'external fixture object sizes differ')
        unique[label] = candidates[0]
        additional[label] = [row for row in rows if row is not unique[label]]
        require(sorted(row['size'] for row in additional[label]) == sorted(additional_sizes[label]),
                'selected disk external object sizes differ')
    shared_rows = [objects['a'][digest] for digest in sorted(common)]
    shared_a = expected['a'][fixture_module.SHARED]['size']
    shared_b = expected['b'][fixture_module.SHARED]['size']
    require(type(shared_a) is int and type(shared_b) is int and shared_a > 0 and shared_a == shared_b,
            'authored shared fixture sizes differ')
    require(any(row['size'] == shared_a for row in shared_rows), 'external fixture object sizes differ')
    result = {'a_only': unique['a'], 'b_only': unique['b'], 'shared': shared_rows,
              'distinct_external_objects': len(set(objects['a']) | set(objects['b'])),
              'per_generation_external_objects': {key: len(value) for key, value in objects.items()}}
    if any(additional.values()):
        result.update(a_additional=additional['a'], b_additional=additional['b'])
    return result


def unique_rows(parts, label):
    return [parts[label + '_only'], *parts.get(label + '_additional', [])]


def fd_observer(initial, tree):
    require(initial.get('retained_descriptors') == 1 and initial.get('dumpable') == 0,
            'actor did not retain exactly one root capability in nondumpable state')
    base = Path('/proc') / str(initial['host_pid']) / 'fd'
    descriptors = sorted(int(name) for name in os.listdir(base))
    require(descriptors == sorted([0, 1, 2, initial['root_fd']]),
            'observer found extra actor descriptors before first data open')
    target = os.readlink(base / str(initial['root_fd']))
    require(target == str(tree), 'actor retained a descriptor other than the selected mounted root')
    return {'descriptors': descriptors, 'root_target': target,
            'exact_root_only_before_release': True, 'a_only_payload_preopened': False}


def fid_key(value):
    return value['type'], value['bytes']


def actor(tree, expected, uid, gid, *, identity_only=False, refusal_path=None):
    baseline = native.descriptor_set()
    require(baseline == {0, 1, 2}, 'actor inherited unexpected descriptors')
    mask = native.prepare_ids(uid, gid)
    root_fd = os.open(tree, native.DIRECTORY)
    require(native.descriptor_set() == baseline | {root_fd} and
            fcntl.fcntl(root_fd, fcntl.F_GETFD) & fcntl.FD_CLOEXEC,
            'actor capture retained unexpected descriptors')
    native.finish_ids(uid, gid, mask)
    native.ready({'root_fd': root_fd, 'retained_descriptors': 1, 'dumpable': native.prctl(3)})
    result = {'identity': native.observe_identity(uid, gid), 'retained_descriptors': 1,
              'per_read_full_file_hashes': 0, 'guest_policy_authority_joined': False,
              'root_mount_id': native.mount_id(root_fd), 'runtime_admitted': False}
    if refusal_path is not None:
        phase, descriptor = 'open', None
        try:
            descriptor = os.open(refusal_path, native.READ, dir_fd=root_fd)
            phase = 'first-read'
            raw = os.pread(descriptor, 64, 0)
            result['refusal'] = {'refused': False, 'phase': phase, 'bytes_returned': len(raw), 'errno': 0}
        except OSError as error:
            result['refusal'] = {'refused': True, 'phase': phase, 'errno': error.errno,
                                 'errno_name': errno.errorcode.get(error.errno, 'UNKNOWN')}
        finally:
            if descriptor is not None:
                os.close(descriptor)
    else:
        rows = {}
        # The first payload open after the GC observer releases G is A-only.
        paths = sorted(expected, key=lambda path: (path != fixture_module.A_ONLY, path))
        for path in paths:
            wanted = expected[path]
            flags = os.O_PATH | os.O_NOFOLLOW | os.O_CLOEXEC if wanted['type'] == 'symlink' else native.READ
            if wanted['type'] == 'directory':
                flags |= os.O_DIRECTORY
            descriptor = os.open(path or '.', flags, dir_fd=root_fd)
            try:
                value = os.fstat(descriptor)
                kind = ('directory' if stat.S_ISDIR(value.st_mode) else 'file' if stat.S_ISREG(value.st_mode)
                        else 'symlink' if stat.S_ISLNK(value.st_mode) else 'unsupported')
                require(kind == wanted['type'] and value.st_uid == value.st_gid == 0 and
                        stat.S_IMODE(value.st_mode) == int(wanted['native_mode'], 8),
                        'native projection differs: ' + path)
                row = {'kind': kind, 'uid': value.st_uid, 'gid': value.st_gid,
                       'mode': format(stat.S_IMODE(value.st_mode), '04o'), 'links': value.st_nlink,
                       'fid': native.fid(descriptor), 'opened_mount_id': native.mount_id(descriptor),
                       'authored_guest_policy': {key: wanted['guest_' + key] for key in ('uid', 'gid', 'mode')}}
                if kind == 'file':
                    require(value.st_size == wanted['size'], 'native payload size differs: ' + path)
                    row['partial_reads'] = []
                    for sample in (() if identity_only else wanted['sample_reads']):
                        raw = os.pread(descriptor, sample['size'], sample['offset'])
                        require(raw.hex() == sample['hex'], 'lazy partial read differs: ' + path)
                        row['partial_reads'].append({'offset': sample['offset'], 'requested': sample['size'],
                                                     'returned': len(raw)})
                    if not identity_only and path in (fixture_module.SHARED, 'bin/task'):
                        protection = mmap.PROT_READ | (mmap.PROT_EXEC if path == 'bin/task' else 0)
                        with mmap.mmap(descriptor, min(value.st_size, 65536), flags=mmap.MAP_PRIVATE,
                                       prot=protection) as mapping:
                            require(mapping[:16] == os.pread(descriptor, 16, 0), 'mapped payload differs')
                        row['mapping'] = 'read-execute' if path == 'bin/task' else 'read-only'
                elif kind == 'symlink':
                    row['target'] = os.readlink(path, dir_fd=root_fd)
                    require(row['target'] == wanted['target'], 'literal symlink changed')
                elif kind == 'directory':
                    prefix = path + '/' if path else ''
                    wanted_names = sorted(name[len(prefix):] for name in expected
                                          if name.startswith(prefix) and name != path and
                                          '/' not in name[len(prefix):])
                    row['names'] = sorted(os.listdir(descriptor))
                    require(row['names'] == wanted_names, 'mounted directory membership differs: ' + path)
                rows[path] = row
            finally:
                os.close(descriptor)
            reopened = os.open(path or '.', flags, dir_fd=root_fd)
            try:
                rows[path]['fid_after_reopen'] = native.fid(reopened)
                rows[path]['reopened_mount_id'] = native.mount_id(reopened)
            finally:
                os.close(reopened)
            require(native.descriptor_set() == baseline | {root_fd}, 'operation retained a data descriptor')
        complete = all(row[name]['errno'] == 0 for row in rows.values() for name in ('fid', 'fid_after_reopen'))
        stable = complete and all(fid_key(row['fid']) == fid_key(row['fid_after_reopen']) for row in rows.values())
        same_mount = complete and all(row['fid']['mount_id'] == row['fid_after_reopen']['mount_id'] ==
            row['opened_mount_id'] == row['reopened_mount_id'] == result['root_mount_id'] for row in rows.values())
        groups = {}
        if complete:
            for path, row in rows.items():
                groups.setdefault(fid_key(row['fid']), []).append(path)
        expected_groups = fixture_module.ALIASES + [[path] for path in sorted(expected)
                                                    if path not in fixture_module.ALIASES[0]]
        actual_groups = sorted(sorted(group) for group in groups.values())
        alias_partition = complete and actual_groups == sorted(expected_groups)
        link_counts = (rows['bin/task']['links'] == rows['bin/task-alias']['links'] == 2 and
                       rows['bin/task-independent']['links'] == 1)
        result.update(objects=rows, identity_only_fids_complete=complete, close_reopen_fids_stable=stable,
                      exact_alias_partition=alias_partition, actual_fid_alias_groups=actual_groups,
                      native_link_counts_match=link_counts, same_mount_fids=bool(same_mount),
                      identity_gate=bool(stable and alias_partition and link_counts and same_mount),
                      lazy_reads=not identity_only, only_retained_directory_between_operations=True,
                      a_only_first_payload_open_after_release=fixture_module.A_ONLY in expected)
        try:
            unexpected = os.open('immutable-write-probe', os.O_CREAT | os.O_WRONLY | os.O_EXCL | os.O_CLOEXEC,
                                 0o600, dir_fd=root_fd)
        except OSError as error:
            require(error.errno in (errno.EACCES, errno.EROFS, errno.EPERM), 'mutation failed for an unrelated reason')
            result['mutation_refusal_errno'] = error.errno
        else:
            os.close(unexpected)
            raise ValueError('ordinary actor mutated the readonly projection')
    os.close(root_fd)
    require(native.descriptor_set() == baseline, 'actor root descriptor did not retire')
    result.update(descriptors_retired=True, final_identity=native.observe_identity(uid, gid))
    return result


def run_actor(tree, expected, uid, gid, *, observer=None, identity_only=False, refusal_path=None):
    def observe(initial):
        descriptors = fd_observer(initial, tree)
        sibling = native.sibling(uid, gid, tree, initial)
        require(sibling['reaped'], 'same-UID sibling was not reaped before release')
        extra = observer(initial) if observer else {}
        return {'actor_descriptors': descriptors, 'same_uid_sibling': sibling, **extra}
    return native.child(lambda: actor(tree, expected, uid, gid, identity_only=identity_only,
                                      refusal_path=refusal_path), uid, gid, observe)


def object_presence(parts):
    rows = [*unique_rows(parts, 'a'), *unique_rows(parts, 'b'), *parts['shared']]
    # Metadata only: this must not open A-only data before the live-GC actor.
    return {row['digest']: Path(row['path']).is_file() for row in rows}


def unmount(path, mounted):
    native.checked(native.LIBC.umount2(ctypes.c_char_p(os.fsencode(path)), 0), 'normal investigation unmount')
    mounted.remove(path)


def compose_mount(probe, repo, digest, target, mounted, trace):
    target.mkdir(mode=0o700)
    def identity():
        descriptor = os.open(target, native.DIRECTORY)
        try:
            return native.mount_id(descriptor)
        finally:
            os.close(descriptor)
    before = identity()
    try:
        answer = probe.call('mount', repo, digest, target, allow_failure=True, trace=trace)
    finally:
        # A helper can attach successfully before its response or observation
        # fails. Own that attachment before parsing diagnostics, so every
        # subsequent refusal follows the same normal unmount cleanup path.
        if identity() != before:
            mounted.append(target)
    observation = {'helper': answer, 'trace': trace_observation(trace)}
    if answer['ok']:
        require(target in mounted, 'mount helper reported success without attaching the selected view')
        require(answer.get('userspace_handles_closed') is True, 'mount helper did not close its userspace handles')
        require(answer.get('erofs_source_fd_required') is True and answer.get('proc_source_fallback') is False,
                'mount helper did not require the EROFS source descriptor')
        observation['actual'] = mount_observation(target, OVERLAY_MAGIC)
    return observation


def image_selection_refused(value, name, selected, replacement=None):
    if value['ok']:
        return False
    message = value.get('error', '')
    if name == 'different-valid-verity-image':
        return ('Verifying fs-verity digest of image ' + selected in message and
                'Expected digest ' + selected + ' but found ' + replacement in message)
    return ('Verifying fs-verity digest of image ' + selected in message and
            'fs-verity is not enabled on file' in message)


def object_verity_absent(value):
    # Pinned upstream exposes VerityMissing as a typed unit error, not a native
    # errno. Keep its exact observed reason instead of inventing ENODATA.
    return (value['ok'] is False and value.get('error') ==
            'measuring fs-verity: FS_IOC_MEASURE_VERITY: fs-verity is not enabled on file')


def fresh_integrity_case(root, fixture, probe, name, uid, gid, mounted):
    """Use upstream-built disposable storage and a fresh mount for every negative."""
    temporary = Path(tempfile.mkdtemp(prefix='darling-image-control-', dir='/root'))
    pin, target = os.open(temporary, native.DIRECTORY), temporary / 'mounted'
    result = {'name': name, 'fresh_repository': True, 'fresh_mount': True, 'fixture_removed': False}
    try:
        repo = temporary / 'repository'
        built = probe.call('build', repo, fixture['generations']['a']['tree'], fixture['generations']['b']['tree'])
        parts = partition(repo, built, fixture)
        images, source = built['images'], fixture['generations']['a']['tree'] / fixture_module.A_ONLY
        chosen, other = Path(parts['a_only']['path']), Path(parts['b_only']['path'])
        if name == 'missing-payload':
            chosen.unlink()
        elif name == 'unverified-same-byte-payload':
            chosen.unlink()
            shared.write_new(chosen, read_regular(source, 8 * 1024**2), 0o444)
            inspected = probe.call('inspect-object', chosen, allow_failure=True)
            require(object_verity_absent(inspected),
                    'same-byte replacement did not report absent fs-verity')
            result['replacement_observation'] = inspected
        elif name == 'different-valid-verity-payload':
            chosen.unlink()
            os.link(other, chosen, follow_symlinks=False)
            inspected = probe.call('inspect-object', chosen)
            require(inspected['digest'] == parts['b_only']['digest'] != parts['a_only']['digest'],
                    'valid-verity substitution did not install the different selected object')
            result['replacement_observation'] = inspected
        elif name == 'different-valid-verity-image':
            chosen = Path(images['a']['object_path'])
            chosen.unlink()
            os.link(images['b']['object_path'], chosen, follow_symlinks=False)
            inspected = probe.call('inspect-object', chosen)
            require(inspected['digest'] == images['b']['digest'] != images['a']['digest'],
                    'image substitution did not install an existing different verified image')
            result['replacement_observation'] = inspected
            result['verify'] = probe.call('verify', repo, images['a']['digest'], allow_failure=True)
        elif name == 'unverified-policy-and-image':
            result['explicit_downgrade'] = probe.call('policy-downgrade', repo, images['a']['digest'])
            require(result['explicit_downgrade']['downgrade_refused'] is True, 'explicit secure policy was downgraded')
            for path in (repo / 'meta.json', Path(images['a']['object_path'])):
                contents = read_regular(path, 8 * 1024**2)
                path.unlink()
                shared.write_new(path, contents, 0o444)
            inspected = probe.call('inspect-object', Path(images['a']['object_path']), allow_failure=True)
            require(object_verity_absent(inspected),
                    'replacement image did not report absent fs-verity')
            result['replacement_observation'] = inspected
            result['verify'] = probe.call('verify', repo, images['a']['digest'], allow_failure=True)
        else:
            raise ValueError('unknown fixed integrity negative')
        result['mount'] = compose_mount(probe, repo, images['a']['digest'], target, mounted, temporary / 'mount.strace')
        image_case = name in ('different-valid-verity-image', 'unverified-policy-and-image')
        allowed = {errno.ENOENT, errno.EIO} if name == 'missing-payload' else {errno.EIO}
        if image_case:
            # B has no A-only path. ENOENT from opening that path must never
            # conceal an incorrectly accepted selected image.
            selected, replacement = images['a']['digest'], images['b']['digest']
            result.update(refused=all(image_selection_refused(value, name, selected, replacement)
                for value in (result['verify'], result['mount']['helper'])), refusal_phase='verify-and-mount')
        elif not result['mount']['helper']['ok']:
            result.update(refused=result['mount']['helper'].get('errno') in allowed, refusal_phase='mount',
                          accepted_refusal_errnos=sorted(allowed))
        else:
            result['actor'] = run_actor(target, fixture['generations']['a']['expected'], uid, gid,
                                        refusal_path=fixture_module.A_ONLY)
            observed = result['actor']['observations']['refusal']
            result.update(refused=observed['refused'] and observed['errno'] in allowed,
                          refusal_phase=observed['phase'], accepted_refusal_errnos=sorted(allowed))
    finally:
        if target in mounted:
            unmount(target, mounted)
        try:
            native.cleanup(temporary, pin)
            result['fixture_removed'] = not temporary.exists()
        finally:
            os.close(pin)
    return result


def private_proc(result):
    native.checked(native.LIBC.unshare(native.NEWNS), 'private Composefs mount namespace')
    native.checked(native.LIBC.mount(ctypes.c_void_p(), ctypes.c_char_p(b'/'), ctypes.c_void_p(),
                   ctypes.c_ulong(0x40000 | 16384), ctypes.c_void_p()), 'private mount propagation')
    require(os.getpid() == 1, 'Composefs namespace supervisor is not PID 1')
    inherited = os.open('/proc', native.DIRECTORY)
    try:
        inherited_mount = native.mount_id(inherited)
        native.checked(native.LIBC.mount(ctypes.c_char_p(b'proc'), ctypes.c_char_p(b'/proc'),
                       ctypes.c_char_p(b'proc'), ctypes.c_ulong(1 | 2 | 4 | 8), ctypes.c_void_p()),
                       'private readonly,nosuid,nodev,noexec procfs mount')
        current = os.open('/proc', native.DIRECTORY)
        try:
            actual_mount, flags = native.mount_id(current), os.fstatvfs(current).f_flag
            required = os.ST_RDONLY | os.ST_NOSUID | os.ST_NODEV | os.ST_NOEXEC
            require(actual_mount != inherited_mount and flags & required == required,
                    'private procfs mount attributes differ')
        finally:
            os.close(current)
        status = native.host_status()
        require(int(status['Pid']) == int(status['Tgid']) == os.getpid() == 1 and
                status['NSpid'].split() == ['1'] and os.readlink('/proc/self') == '1' and
                os.readlink('/proc/thread-self') == '1/task/1', 'private procfs PID view differs')
        result.update(private_proc_verified=True, proc={'inherited_mount_id': inherited_mount,
                      'mount_id': actual_mount, 'mount_flags': flags, 'observer_pid': 1})
        return inherited, inherited_mount
    except BaseException:
        os.close(inherited)
        raise


def compact_command_duplicates(result):
    """Keep exact stdout hashes and one structured copy of repeated probe JSON."""
    known = {}
    def visit(value, path):
        if isinstance(value, dict):
            known.setdefault(sha256(encoded(value)), path)
            for name, child in value.items():
                if name != 'commands':
                    visit(child, path + [name])
        elif isinstance(value, list):
            for index, child in enumerate(value):
                visit(child, path + [index])
    visit(result, [])
    for command in result['commands']:
        raw = command.get('stdout', '').encode('utf-8')
        try:
            parsed = json.loads(raw)
        except ValueError:
            continue
        location = known.get(sha256(encoded(parsed)))
        if location:
            command.update(stdout_bytes=len(raw), stdout_sha256=sha256(raw), stdout_json_at=location)
            del command['stdout']


def namespace_run(root, fixture, uid, gid):
    result = {'status': 'failed', 'identity_gate': False, 'adoption_eligible': False, 'candidate_status': 'blocked',
              'all_children_reaped': False, 'mounts_removed': False, 'private_proc_verified': False,
              'private_proc_removed': False, 'observer_pid_scope': 'observer proc-visible PID',
              'commands': [], **UNQUALIFIED}
    mounted, inherited, inherited_mount = [], None, None
    try:
        inherited, inherited_mount = private_proc(result)
        probe = Probe(fixture['probe'], fixture['runtime'], result['commands'])
        result['profile'] = probe.call('profile')
        validate_profile(result['profile'])
        repo = root / 'repository'
        built = probe.call('build', repo, fixture['generations']['a']['tree'], fixture['generations']['b']['tree'])
        result['build'] = built
        parts = partition(repo, built, fixture)
        result['external_objects'] = parts
        selected = built['images']['a']['digest']
        before_lock = probe.call('object-lock', repo, selected)
        require(before_lock['locked'] is False, 'fresh unmounted image already has a conflicting lock')
        result['before_mount_lock'] = before_lock
        first = root / 'mounted-a'
        result['mount_a'] = compose_mount(probe, repo, selected, first, mounted, root / 'mount-a.strace')
        require(result['mount_a']['helper']['ok'], 'upstream required secure composed mount was refused')

        def live_gc(initial):
            observed = {'mount_helper_exited': True, 'sibling_reaped_before_gc': True,
                        'only_mutable_ref_removed': 'a', 'upstream_gc_in_separate_process': True}
            observed['image_lock'] = probe.call('object-lock', repo, selected)
            observed['remove_ref'] = probe.call('remove-ref', repo, 'a')
            observed['gc'] = probe.call('gc', repo)
            observed['presence_after_gc_before_first_open'] = object_presence(parts)
            observed['a_only_retained'] = all(observed['presence_after_gc_before_first_open'][row['digest']]
                                                      for row in unique_rows(parts, 'a'))
            require(observed['a_only_retained'], 'upstream GC collected the live mount A-only object before first open')
            return observed

        result['actor_a'] = run_actor(first, fixture['generations']['a']['expected'], uid, gid, observer=live_gc)
        unmount(first, mounted)
        remount = root / 'remounted-a'
        result['remount_a'] = compose_mount(probe, repo, selected, remount, mounted, root / 'remount-a.strace')
        require(result['remount_a']['helper']['ok'], 'retained image could not remount after ordinary root retirement')
        result['remount_actor_a'] = run_actor(remount, fixture['generations']['a']['expected'], uid, gid,
                                             identity_only=True)
        first_observed, second_observed = (result[key]['observations'] for key in ('actor_a', 'remount_actor_a'))
        identity_gate = first_observed['identity_gate'] and second_observed['identity_gate']
        stable_remount = identity_gate and all(fid_key(row['fid']) ==
            fid_key(second_observed['objects'][path]['fid']) for path, row in first_observed['objects'].items())
        result['remount_fids_stable'] = bool(stable_remount)
        result['remount_live_mount_ids'] = [first_observed['root_mount_id'], second_observed['root_mount_id']]
        result['identity_gate'] = bool(identity_gate and stable_remount)
        unmount(remount, mounted)
        result['after_unmount_lock'] = probe.call('object-lock', repo, selected)
        require(result['after_unmount_lock']['locked'] is False, 'image lock survived normal mount retirement')
        result['retired_gc'] = probe.call('gc', repo)
        presence = object_presence(parts)
        result['presence_after_retired_gc'] = presence
        result['live_gc_gate'] = (result['actor_a']['sibling']['image_lock']['locked'] is True and
            all(not presence[row['digest']] for row in unique_rows(parts, 'a')) and
            all(presence[row['digest']] for row in unique_rows(parts, 'b')) and
            all(presence[row['digest']] for row in parts['shared']))
        result['verify_b'] = probe.call('verify', repo, built['images']['b']['digest'])
        second = root / 'mounted-b'
        result['mount_b'] = compose_mount(probe, repo, built['images']['b']['digest'], second, mounted,
                                          root / 'mount-b.strace')
        require(result['mount_b']['helper']['ok'], 'remaining selected generation B was not mountable')
        result['actor_b'] = run_actor(second, fixture['generations']['b']['expected'], uid, gid)
        result['identity_gate'] = result['identity_gate'] and result['actor_b']['observations']['identity_gate']
        unmount(second, mounted)
        result['plain_erofs'] = {}
        for generation in ('a', 'b'):
            item = fixture['generations'][generation]
            target = root / ('plain-mounted-' + generation)
            target.mkdir(mode=0o700)
            image = os.open(item['plain_image'], native.READ)
            start = time.monotonic()
            try:
                native.mount_image(image, target, item['plain_image_sha256'])
                mounted.append(target)
            finally:
                os.close(image)
            elapsed = round((time.monotonic() - start) * 1000, 3)
            result['plain_erofs'][generation] = {'mount': mount_observation(target, EROFS_MAGIC),
                'mount_elapsed_ms': elapsed, 'build_elapsed_ms': item['plain_build_elapsed_ms'],
                'source': 'FSCONFIG_SET_FD',
                'actor': run_actor(target, item['expected'], uid, gid)}
            unmount(target, mounted)
        result['plain_control_gate'] = all(item['actor']['observations']['identity_gate']
                                          for item in result['plain_erofs'].values())
        result['integrity_negatives'] = [fresh_integrity_case(root, fixture, probe, name, uid, gid, mounted)
            for name in ('missing-payload', 'unverified-same-byte-payload', 'different-valid-verity-payload',
                         'different-valid-verity-image', 'unverified-policy-and-image')]
        result['integrity_gate'] = all(item['refused'] and item['fixture_removed']
                                       for item in result['integrity_negatives'])
        result['source_fd_gate'] = all(result[key]['trace']['source_fd_observed']
                                       for key in ('mount_a', 'remount_a', 'mount_b'))
        compose_a, compose_b = built['storage_after_a'], built['storage_after_b']
        plain_a, plain_b = fixture['plain_storage_after_a'], fixture['plain_storage_after_b']
        result['storage'] = {'composefs_after_a': compose_a, 'composefs_after_b': compose_b,
            'plain_erofs_after_a': plain_a, 'plain_erofs_after_b': plain_b,
            'composefs_incremental_b': {key: compose_b[key] - compose_a[key]
                                       for key in ('logical_bytes', 'allocated_bytes')},
            'plain_erofs_incremental_b': {key: plain_b[key] - plain_a[key]
                                         for key in ('logical_bytes', 'allocated_bytes')},
            'measurement': 'regular-file bytes; directory allocation excluded; allocated counts unique native inodes',
            'timing_scope': {'comparison_is_benchmark': False,
                'plain_build': 'mkfs.erofs subprocess wall time; separate fsck excluded',
                'plain_mount': 'Python raw-image SHA-256 gate plus FD-based mount',
                'composefs_build': 'upstream import, fs-verity, image commit and observation',
                'composefs_mount': 'Rust verify and upstream mount under strace; different instrumentation'}}
        result['adoption_eligible'] = bool(result['identity_gate'] and result['live_gc_gate'] and
            result['integrity_gate'] and result['source_fd_gate'] and result['plain_control_gate'])
        result['candidate_status'] = 'supported' if result['adoption_eligible'] else 'blocked'
        result['blocked_gates'] = [key for key in ('identity_gate', 'live_gc_gate', 'integrity_gate',
                                                  'source_fd_gate', 'plain_control_gate')
                                   if not result[key]]
        result['status'] = 'completed'
    except (OSError, ValueError, KeyError, TypeError) as error:
        result.update(error=type(error).__name__ + ': ' + str(error),
                      status='blocked' if isinstance(error, native.Blocked) else 'failed')
    finally:
        for target in list(reversed(mounted)):
            try:
                unmount(target, mounted)
            except (OSError, ValueError) as error:
                result['status'] = 'failed'
                result.setdefault('cleanup_errors', []).append(str(error))
        result['mounts_removed'] = not mounted
        try:
            os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            result['all_children_reaped'] = True
        if not result['all_children_reaped']:
            result.update(status='failed', cleanup_error='namespace retained an unexpected child')
        if inherited is not None:
            try:
                native.checked(native.LIBC.umount2(ctypes.c_char_p(b'/proc'), 0), 'normal private procfs unmount')
                restored = os.open('/proc', native.DIRECTORY)
                try:
                    require(native.mount_id(restored) == inherited_mount, 'inherited procfs mount was not restored')
                finally:
                    os.close(restored)
                result['private_proc_removed'] = True
            except (OSError, ValueError) as error:
                result['status'] = 'failed'
                result.setdefault('cleanup_errors', []).append('private procfs: ' + str(error))
            os.close(inherited)
    compact_command_duplicates(result)
    result['receipt_bytes_before_size_field'] = len(encoded(result))
    require(len(encoded(result)) <= 250 * 1024, 'Composefs namespace receipt exceeds frozen transport bound')
    return result


def run(args):
    result = {'kind': 'darling-composefs-native', 'status': 'blocked', 'nonce': args.nonce,
              'source_digest': args.source_digest, 'probe_sha256': args.probe_sha256,
              'probe_runtime_sha256': args.probe_runtime_sha256, 'payload_sha256': args.payload_sha256,
              'actor_uid': args.actor_uid, 'actor_gid': args.actor_gid,
              'identity_gate': False, 'adoption_eligible': False, 'candidate_status': 'blocked',
              'root_fixture_removed': False, 'all_children_reaped': False, 'outer_mounts_unchanged': False,
              'private_proc_verified': False, 'private_proc_removed': False, 'commands': [], **UNQUALIFIED}
    root, pin = None, None
    try:
        require(sys.flags.isolated and sys.dont_write_bytecode and platform.machine() == 'x86_64',
                'Composefs investigation requires isolated Python on x86_64')
        identities = shared.credentials('self')
        require(identities['uids'] == identities['gids'] == [0] * 4, 'Composefs native experiment needs actual root')
        require(args.actor_uid == args.actor_gid == 1001 and re.fullmatch('[0-9a-f]{32}', args.nonce) and
                all(re.fullmatch('[0-9a-f]{64}', value) for value in (args.source_digest, args.probe_sha256,
                    args.payload_sha256, args.probe_runtime_sha256)), 'invalid fixed Composefs invocation')
        for kind in ('uid', 'gid'):
            require(Path('/proc/self/' + kind + '_map').read_text().split() == ['0', '0', '4294967295'],
                    'native identity map is not complete')
        require(os.stat('/proc/self/ns/user').st_ino == os.stat('/proc/1/ns/user').st_ino,
                'native user namespace differs from PID 1')
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        before = vm.source_inventory(args.checkout, committed=False)
        require(sha256(encoded(before)) == args.source_digest, 'bound Composefs source differs')
        payload, probe_bytes = read_regular(args.payload, 1024**2), read_regular(args.probe, MAX_PROBE)
        runtime_bytes = read_regular(args.probe_runtime, 4096)
        require(sha256(payload) == args.payload_sha256 and sha256(probe_bytes) == args.probe_sha256 and
                sha256(runtime_bytes) == args.probe_runtime_sha256, 'bound invocation binary or runtime differs')
        runtime = json.loads(runtime_bytes)
        require(runtime == RUNTIME_MANIFEST, 'runtime loader manifest differs from the fixed path profile')
        for path in (Path(runtime['loader']), Path(runtime['library_path'])):
            value = path.lstat()
            require(path.resolve(strict=True) == path and value.st_uid == value.st_gid == 0 and
                    not stat.S_IMODE(value.st_mode) & 0o022, 'probe runtime path lacks native root protection')
        outer = Path('/proc/self/mountinfo').read_bytes()
        dumpability_policy = Path('/proc/sys/fs/suid_dumpable').read_text()
        root = Path(tempfile.mkdtemp(prefix='darling-image-control-', dir='/root'))
        pin = os.open(root, native.DIRECTORY)
        fixture = fixture_module.prepare(root, payload, result['commands'])
        (root / 'code').mkdir(mode=0o700)
        protected_probe = root / 'code' / 'composefs-probe'
        shared.write_new(protected_probe, probe_bytes, 0o700)
        fixture.update(probe=protected_probe, runtime=runtime)
        result['guest_policy'] = {key: {'sha256': item['policy_sha256'],
            'mode_zero': item['expected']['private/config'], 'authority_joined': False}
            for key, item in fixture['generations'].items()}
        result['investigation'] = native.isolated(root, fixture, args.actor_uid, args.actor_gid,
                                                 operation=namespace_run)
        outcome = result['investigation']
        for name in ('private_proc_verified', 'private_proc_removed', 'identity_gate', 'adoption_eligible',
                     'candidate_status'):
            result[name] = outcome[name]
        for item in fixture['generations'].values():
            require(native.inventory(item['tree']) == item['projection'] and
                    sha256(read_regular(item['policy_path'])) == item['policy_sha256'] and
                    sha256(read_regular(item['plain_image'], 16 * 1024**2)) == item['plain_image_sha256'],
                    'authored projection, guest policy, or plain image changed')
        result['outer_mounts_unchanged'] = Path('/proc/self/mountinfo').read_bytes() == outer
        require(result['outer_mounts_unchanged'] and Path('/proc/sys/fs/suid_dumpable').read_text() == dumpability_policy,
                'outer mount state or dumpability policy changed')
        require(vm.source_inventory(args.checkout, committed=False) == before and
                sha256(read_regular(args.probe, MAX_PROBE)) == args.probe_sha256 and
                sha256(read_regular(protected_probe, MAX_PROBE)) == args.probe_sha256 and
                sha256(read_regular(args.probe_runtime, 4096)) == args.probe_runtime_sha256,
                'bound source, probe, or runtime manifest changed')
        result['all_children_reaped'] = outcome['all_children_reaped'] and outcome.get('namespace_reaped') is True
        result['status'] = outcome['status']
        require(outcome['mounts_removed'] and result['private_proc_verified'] and result['private_proc_removed'],
                'native private mount observation or cleanup is incomplete')
    except (OSError, ValueError, KeyError, TypeError) as error:
        result.update(status='blocked' if root is None or isinstance(error, native.Blocked) else 'failed',
                      error=type(error).__name__ + ': ' + str(error))
    finally:
        if root is not None and pin is not None:
            try:
                native.cleanup(root, pin)
                result['root_fixture_removed'] = not root.exists()
            except (OSError, ValueError) as error:
                result.update(status='failed', cleanup_error=type(error).__name__ + ': ' + str(error))
            os.close(pin)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('checkout', 'probe', 'payload', 'probe-runtime'):
        parser.add_argument('--' + name, type=Path, required=True)
    for name in ('actor-uid', 'actor-gid'):
        parser.add_argument('--' + name, type=int, required=True)
    for name in ('nonce', 'source-digest', 'probe-sha256', 'payload-sha256', 'probe-runtime-sha256'):
        parser.add_argument('--' + name, required=True)
    result = run(parser.parse_args())
    sys.stdout.buffer.write(encoded(result))
    return 0 if result['status'] == 'completed' else 2


if __name__ == '__main__':
    raise SystemExit(main())
