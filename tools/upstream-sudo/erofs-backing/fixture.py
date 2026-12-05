#!/usr/bin/env python3
"""Author and publish the bounded, unadmitted EROFS backing investigation.

The production publisher first creates its unchanged private native tree.  A
separate fixture projection makes backing bytes readable through retained root
descriptors; it never changes the authored guest policy or admits a generation.
EROFS image objects are new objects, not the publisher's observed native inodes.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import selectors
import signal
import stat
import subprocess
import time
import uuid


HERE = Path(__file__).resolve().parent
MAX_SOURCE = 1024 * 1024
MAX_IMAGE = 16 * 1024 * 1024
MAX_OUTPUT = 64 * 1024
PARTIAL_SIZE = 4 * 1024 * 1024
ROOT_POLICY = {'uid': 0, 'gid': 0, 'mode': '0755'}
ALIASES = [['bin/task', 'bin/task-alias']]
EXECUTABLES = frozenset(('bin/task', 'bin/task-alias', 'bin/task-independent'))
READ = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_module(name, path):
    loader = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(module)
    return module


def read_regular(path, limit):
    descriptor = os.open(path, READ)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= limit,
                'fixture input is not a bounded regular file: ' + str(path))
        chunks, count = [], 0
        while True:
            block = os.read(descriptor, min(65536, limit - count + 1))
            if not block:
                break
            chunks.append(block)
            count += len(block)
            require(count <= limit, 'fixture input grew beyond its bound')
        after = os.fstat(descriptor)
        fields = ('st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_gid',
                  'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
        require(count == before.st_size and all(getattr(before, name) == getattr(after, name)
                                               for name in fields), 'fixture input changed during read')
        named = path.lstat()
        require(all(getattr(before, name) == getattr(named, name) for name in fields),
                'fixture input name changed during read')
        return b''.join(chunks)
    finally:
        os.close(descriptor)


def tool(arguments, records, label, legacy, timeout=20):
    """Capture a fixed tool's bounded output and observe its terminal state."""
    parent = os.getpid()
    process = subprocess.Popen(arguments, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'LANG': 'C'},
                               close_fds=True, start_new_session=True,
                               preexec_fn=lambda: legacy.bind_parent_lifetime(parent))
    buffers = {'stdout': bytearray(), 'stderr': bytearray()}
    deadline = time.monotonic() + timeout
    selector = selectors.DefaultSelector()
    try:
        for name, stream in (('stdout', process.stdout), ('stderr', process.stderr)):
            os.set_blocking(stream.fileno(), False)
            selector.register(stream, selectors.EVENT_READ, name)
        while selector.get_map():
            remaining = deadline - time.monotonic()
            require(remaining > 0, label + ' exceeded its deadline')
            for key, unused in selector.select(remaining):
                block = os.read(key.fileobj.fileno(), 65536)
                if not block:
                    selector.unregister(key.fileobj)
                    continue
                buffers[key.data].extend(block)
                require(sum(map(len, buffers.values())) <= MAX_OUTPUT,
                        label + ' output exceeded its bound')
        process.wait(timeout=max(0.01, deadline - time.monotonic()))
    except BaseException:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait(timeout=5)
        raise
    finally:
        selector.close()
        process.stdout.close()
        process.stderr.close()
        record = {'label': label, 'argv': arguments, 'returncode': process.returncode,
                  'stdout': bytes(buffers['stdout'][:MAX_OUTPUT]).decode('utf-8', 'replace'),
                  'stderr': bytes(buffers['stderr'][:MAX_OUTPUT]).decode('utf-8', 'replace'),
                  'terminal_observed': process.returncode is not None}
        if label == 'erofs-formatter-help':
            record['output_scope'] = 'workers-option-lines-only'
            for name in ('stdout', 'stderr'):
                raw = bytes(buffers[name][:MAX_OUTPUT])
                record[name + '_bytes'] = len(raw)
                record[name + '_sha256'] = hashlib.sha256(raw).hexdigest()
                record[name] = '\n'.join(line for line in record[name].splitlines() if '--workers=' in line)
        records.append(record)
    require(process.returncode == 0, label + ' returned an unsuccessful status')
    return records[-1]


def samples(data):
    """Size is the requested pread length; EOF may return fewer bytes."""
    positions = sorted({0, 1, min(4093, len(data)), len(data) // 2,
                        max(0, len(data) - 47), len(data), len(data) + 1})
    return [{'offset': offset, 'size': 97, 'hex': data[offset:offset + 97].hex()}
            for offset in positions]


def authored_inputs(payload, spec, *, authority=False):
    require(isinstance(payload, bytes) and 0 < len(payload) <= MAX_SOURCE,
            'inert executable payload is outside the fixture bound')
    blocks = (hashlib.sha256(b'darling-erofs-partial-v1\0' + index.to_bytes(4, 'big')).digest() * 128
              for index in range(PARTIAL_SIZE // 4096))
    partial = b''.join(blocks)
    catalogs = spec.catalogs()
    catalogs['core'].extend((spec.entry('bin/task-independent'),
                             spec.entry('data', 'directory', 0, 0, '0755'),
                             spec.entry('data/partial', uid=124, gid=457, mode='0644')))
    if authority:
        # The authority fixture exercises relative, absolute and parent symlink
        # resolution. The original native comparison keeps its literal input.
        for entries in catalogs.values():
            for entry in entries:
                if entry['path'] == 'link':
                    entry['target'] = 'bin/task'
        catalogs['core'].extend((
            spec.entry('absolute-link', 'symlink', 0, 0, '0777', target='/bin/task'),
            spec.entry('bin/up-link', 'symlink', 0, 0, '0777', target='../bin/task'),
            spec.entry('config-link', 'symlink', 501, 502, '0777', target='private/config'),
            spec.entry('private-link', 'symlink', 501, 502, '0777', target='private')))
    for entries in catalogs.values():
        entries.sort(key=lambda item: item['path'])
    contents = {name: payload for name in EXECUTABLES}
    contents.update({'private/config': spec.CONFIG, 'data/partial': partial})
    expected = {'': {'type': 'directory', 'guest_uid': 0, 'guest_gid': 0,
                     'guest_mode': '0755', 'native_mode': '0555'}}
    for entries in catalogs.values():
        for entry in entries:
            path, kind = entry['path'], entry['type']
            row = {'type': kind, 'guest_uid': entry['uid'], 'guest_gid': entry['gid'],
                   'guest_mode': entry['mode'],
                   'native_mode': '0555' if kind == 'directory' or path in EXECUTABLES
                   else '0777' if kind == 'symlink' else '0444'}
            if kind == 'file':
                value = contents[path]
                row.update(size=len(value), sha256=spec.digest(value), sample_reads=samples(value))
            elif kind == 'symlink':
                row['target'] = entry['target']
            expected[path] = row
    require(len(spec.encoded(expected)) <= 16 * 1024, 'fixture expectation receipt exceeded its bound')
    return catalogs, contents, expected


def author_stage(root, catalogs, contents, legacy):
    spec = legacy.spec
    stage, metadata = root / 'stage', root / 'stage/metadata'
    stage.mkdir(mode=0o700)
    tree = stage / 'tree'
    tree.mkdir(mode=0o700)
    metadata.mkdir(mode=0o700)
    entries = sorted((item for group in catalogs.values() for item in group),
                     key=lambda item: (item['path'].count('/'), item['path']))
    for entry in entries:
        path, kind = entry['path'], entry['type']
        destination = tree / path
        if kind == 'directory':
            destination.mkdir(mode=0o700)
        elif kind == 'symlink':
            os.symlink(entry['target'], destination)
        elif path != ALIASES[0][1]:
            legacy.write_new(destination, contents[path], 0o600)
    os.link(tree / ALIASES[0][0], tree / ALIASES[0][1], follow_symlinks=False)
    names, payloads = [], []
    for component, component_entries in sorted(catalogs.items()):
        raw = spec.encoded({'format': 1, 'kind': 'darling-guest-metadata-declarations',
                            'component': component, 'coverage': 'partial', 'runtime_admitted': False,
                            'entries': component_entries})
        legacy.write_new(metadata / (component + '.json'), raw)
        names.append(spec.digest(raw) + ' ' + component + '.json\n')
        for entry in component_entries:
            if entry['type'] == 'file':
                value = contents[entry['path']]
                payloads.append({'path': entry['path'], 'size': str(len(value)), 'sha256': spec.digest(value)})
    generation = ('darling-guest-metadata-generation 1\n' + ''.join(names)).encode('ascii')
    legacy.write_new(metadata / 'generation.manifest', generation)
    legacy.write_new(metadata / 'payloads.manifest', spec.encoded({
        'format': 1, 'kind': 'darling-guest-payloads', 'declarations': spec.digest(generation),
        'files': sorted(payloads, key=lambda item: item['path'])}))
    declarations = root / 'declarations.json'
    legacy.write_new(declarations, spec.encoded({
        'format': 1, 'kind': 'darling-complete-image-declarations', 'coverage': 'unverified',
        'installation_complete': False, 'runtime_admitted': False, 'root': ROOT_POLICY,
        'components': sorted(catalogs), 'declarations_sha256': spec.digest(generation),
        'regular_aliases': ALIASES}))
    return stage, declarations


def observe_tree(path, expected, contract, projected):
    """Reuse the production descriptor inventory; expectations remain authored."""
    with contract.opened(path, contract.DIRECTORY) as descriptor:
        mount = contract.mount_id(descriptor)
        initial = contract.inventory(descriptor, (0, 0), mount, limit=32, depth_limit=4, path_limit=128)
        require(set(initial) == set(expected), 'fixture tree differs from authored membership')
        for name, wanted in expected.items():
            row = initial[name]
            native_mode = wanted['native_mode'] if projected else {
                'directory': '0700', 'file': '0600', 'symlink': '0777'}[wanted['type']]
            require(row['type'] == wanted['type'] and stat.S_IMODE(row['native'][2]) == int(native_mode, 8),
                    'fixture native projection differs: ' + name)
            if wanted['type'] == 'file':
                require(row['native'][6] == wanted['size'] <= PARTIAL_SIZE,
                        'fixture regular size differs: ' + name)
            elif wanted['type'] == 'symlink':
                require(row['target'] == wanted['target'], 'fixture literal link differs')
        rows = contract.inventory(descriptor, (0, 0), mount, contents=True,
                                  limit=32, depth_limit=4, path_limit=128)
    for name, wanted in expected.items():
        if wanted['type'] == 'file':
            require(rows[name]['sha256'] == wanted['sha256'], 'fixture payload differs: ' + name)
    primary, alias, independent = (rows[name]['native'] for name in
                                   ('bin/task', 'bin/task-alias', 'bin/task-independent'))
    require(primary[:2] == alias[:2] and primary[5] == alias[5] == 2 and
            independent[:2] != primary[:2] and independent[5] == 1,
            'fixture aliases or equal-independent identity differ')
    return rows


def project_tree(root, control, expected, legacy):
    projection = root / 'projection'
    projection.mkdir(mode=0o700)
    for path in sorted((name for name in expected if name), key=lambda name: (name.count('/'), name)):
        row, destination = expected[path], projection / path
        if row['type'] == 'directory':
            destination.mkdir(mode=0o700)
        elif row['type'] == 'symlink':
            os.symlink(row['target'], destination)
        elif path != ALIASES[0][1]:
            value = read_regular(control / path, row['size'])
            require(legacy.spec.digest(value) == row['sha256'], 'published payload changed before projection')
            legacy.write_new(destination, value, int(row['native_mode'], 8))
    os.link(projection / ALIASES[0][0], projection / ALIASES[0][1], follow_symlinks=False)
    for path, row in expected.items():
        if row['type'] == 'directory':
            os.chmod(projection / path, 0o555)
    return projection


def prepare(root: Path, checkout: Path, payload_bytes: bytes, commands: list, *, authority=False) -> dict:
    """Return bounded fixture paths and semantic expectations, never admission."""
    require(os.getresuid() == (0, 0, 0) and os.getresgid() == (0, 0, 0),
            'EROFS fixture requires native root IDs')
    require(root.is_absolute() and root.parent == Path('/root') and root.resolve(strict=True) == root,
            'EROFS fixture root must be a canonical private /root child')
    root_state = root.lstat()
    require(stat.S_ISDIR(root_state.st_mode) and root_state.st_uid == root_state.st_gid == 0 and
            stat.S_IMODE(root_state.st_mode) == 0o700, 'EROFS fixture root protection differs')
    require(checkout.is_absolute() and checkout.resolve(strict=True) == checkout,
            'EROFS fixture checkout must be canonical')
    legacy = load_module('erofs_existing_native_fixture',
                         checkout / 'tools/upstream-sudo/image-generation-native/native.py')
    spec = legacy.spec
    catalogs, contents, expected = authored_inputs(payload_bytes, spec, authority=authority)
    code = root / 'code'
    code.mkdir(mode=0o700)
    source_hashes = {}
    for name in spec.PROGRAMS:
        source = read_regular(checkout / name, MAX_SOURCE)
        source_hashes[name] = spec.digest(source)
        destination = code / name
        parent = code
        for part in Path(name).parts[:-1]:
            parent /= part
            parent.mkdir(mode=0o700, exist_ok=True)
        legacy.write_new(destination, source, 0o644)
        require(spec.digest(read_regular(destination, MAX_SOURCE)) == source_hashes[name],
                'protected production program copy differs')
    publisher, producer = (code / name for name in spec.PROGRAMS[:2])
    stage, declarations = author_stage(root, catalogs, contents, legacy)
    invocation = str(root) + ':' + str(root_state.st_dev) + ':' + str(root_state.st_ino)
    staging_id = spec.digest(('darling-erofs-stage:' + invocation).encode('ascii'))[:32]
    complete = legacy.cli(producer, ['--staging', str(stage), '--declarations', str(declarations),
                                    '--staging-id', staging_id], 0, commands, 'complete-erofs-fixture')
    require(complete.get('completed') is True and complete.get('status') == 'completed-unadmitted',
            'production complete-envelope producer did not complete the authored fixture')
    store = root / 'generations'
    store.mkdir(mode=0o700)
    publication = legacy.cli(publisher, ['--staging', str(stage), '--store', str(store)],
                             0, commands, 'publish-erofs-control')
    generation = Path(publication['generation_path'])
    require(generation.parent == store and generation.name == 'generation-' + publication['generation_id'],
            'production publisher returned a different namespace')
    manifest_bytes = read_regular(generation / 'generation.json', MAX_SOURCE)
    manifest = json.loads(manifest_bytes)
    authored = sorted((entry for group in catalogs.values() for entry in group), key=lambda entry: entry['path'])
    require(publication.get('published') is True and publication.get('selected') is False and
            publication.get('native_root_protection_observed') is True and
            publication.get('development_untrusted') is False and
            manifest.get('kind') == 'darling-installed-image-generation' and
            manifest.get('entries') == authored and manifest.get('root') == ROOT_POLICY and
            manifest.get('regular_aliases') == ALIASES and
            manifest.get('input_sha256') == complete['image_sha256'] and
            spec.digest(manifest_bytes) == publication['manifest_sha256'],
            'production publication differs from the explicit fixture contract')
    require(all(item.get(key) is False for item in (complete, publication, manifest) for key in spec.UNQUALIFIED),
            'fixture publication unexpectedly promoted runtime qualification')
    contract = load_module('erofs_protected_publisher', publisher)
    control = generation / 'tree'
    control_before = observe_tree(control, expected, contract, False)
    projection = project_tree(root, control, expected, legacy)
    projected = observe_tree(projection, expected, contract, True)
    require(not {tuple(row['native'][:2]) for row in control_before.values()} &
            {tuple(row['native'][:2]) for row in projected.values()},
            'native projection shares inodes with the private production control')
    formatter = '/usr/bin/mkfs.erofs'
    help_result = tool([formatter, '--help'], commands, 'erofs-formatter-help', legacy)
    tool([formatter, '--version'], commands, 'erofs-formatter-version', legacy)
    image_uuid = str(uuid.uuid5(uuid.NAMESPACE_URL, 'darling-erofs-backing:' + invocation))
    image, repeated = root / 'backing.erofs', root / 'backing-repeat.erofs'
    options = [formatter, '-b', '4096', '-T', '0', '-U', image_uuid, '-x', '-1',
               '--force-uid=0', '--force-gid=0']
    if '--workers=' in help_result['stdout'] + help_result['stderr']:
        options.append('--workers=1')
    image_command = options + [str(image), str(projection)]
    for destination, label in ((image, 'build-erofs-image'), (repeated, 'repeat-erofs-image')):
        tool(options + [str(destination), str(projection)], commands, label, legacy)
        value = destination.lstat()
        require(stat.S_ISREG(value.st_mode) and value.st_uid == value.st_gid == 0 and
                value.st_nlink == 1 and 0 < value.st_size <= MAX_IMAGE, 'EROFS output exceeds fixture bounds')
        os.chmod(destination, 0o600)
    image_bytes = read_regular(image, MAX_IMAGE)
    require(read_regular(repeated, MAX_IMAGE) == image_bytes,
            'same-input EROFS repeat build is not byte-identical')
    tool(['/usr/bin/fsck.erofs', '--extract', str(image)], commands, 'check-erofs-image', legacy)
    tool(['/usr/bin/dump.erofs', '-s', str(image)], commands, 'inspect-erofs-superblock', legacy)
    tool(['/usr/bin/dump.erofs', '-S', str(image)], commands, 'inspect-erofs-statistics', legacy)
    require(observe_tree(control, expected, contract, False) == control_before and
            read_regular(generation / 'generation.json', MAX_SOURCE) == manifest_bytes,
            'production private control changed during the backing investigation')
    require(observe_tree(projection, expected, contract, True) == projected,
            'projection changed during EROFS construction')
    for name, checksum in source_hashes.items():
        require(spec.digest(read_regular(code / name, MAX_SOURCE)) == checksum and
                spec.digest(read_regular(checkout / name, MAX_SOURCE)) == checksum,
                'production input changed during fixture preparation')
    policy_digest = spec.digest(spec.encoded({'root': ROOT_POLICY, 'entries': authored,
                                             'regular_aliases': ALIASES}))
    return {'control_tree': control, 'projection_tree': projection, 'image_path': image,
            'expected': expected, 'generation_id': publication['generation_id'],
            'generation_manifest_sha256': publication['manifest_sha256'],
            'image_sha256': spec.digest(image_bytes), 'image_uuid': image_uuid,
            'image_command': image_command, 'policy_digest': policy_digest}
