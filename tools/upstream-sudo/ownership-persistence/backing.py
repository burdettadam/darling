#!/usr/bin/env python3
"""Stopped-prefix backing-file controls; these do not assert guest ownership."""
import argparse
import functools
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True


INDEXED = 'indexed-overlayfs'
OVERLAY_MODES = ('overlayfs', 'fuse-overlayfs', INDEXED)
LOWER = b'Darling copy-up lower payload.\n'
CHANGED = b'Darling copy-up modified payload.\n'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def contained_path(root, guest):
    name = PurePosixPath(guest)
    if not name.is_absolute() or '..' in name.parts or str(name) != guest:
        raise ValueError('An absolute normalized guest path is required')
    root = Path(root).absolute()
    if root.resolve(strict=True) != root:
        raise ValueError('Backing root must be canonical')
    for part in (root, *root.parents):
        if part.is_symlink():
            raise ValueError('Backing root has a symlink component')
    path = root.joinpath(*name.parts[1:])
    for part in (path, *path.parents):
        if part == root:
            break
        if part.is_symlink():
            raise ValueError('Backing path has a symlink component')
    return path


def named_file(root, guest):
    path = contained_path(root, guest)
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError('Backing object is not a regular file')
    return path


@functools.lru_cache(maxsize=1)
def publisher_module():
    spec = importlib.util.spec_from_file_location('ownership_publisher', PUBLISHER)
    publisher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(publisher)
    return publisher


def metadata(path):
    """Record metadata and payload from one bounded, held regular file."""
    publisher = publisher_module()
    fields = ('st_dev', 'st_ino', 'st_uid', 'st_gid', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns')
    limit = max(len(LOWER), len(CHANGED))
    with publisher.opened(path.parent, publisher.DIRECTORY) as parent:
        with publisher.opened(path.name, publisher.READ, parent) as fd:
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= limit:
                raise ValueError('Backing fixture is not a bounded regular file')
            size, sha256 = publisher.hash_descriptor(fd, limit)
            # Reuse the installer's descriptor/name consistency contract.
            # Include ctime in the within-read comparisons without changing
            # the persisted receipt schema or treating it as guest metadata.
            publisher.same_named(parent, path.name, fd, before)
            if size != before.st_size or publisher.observation(path.lstat()) != publisher.observation(before):
                raise ValueError('Backing object changed during inspection')
            return {**{key: getattr(before, key) for key in fields}, 'sha256': sha256}


def snapshot(runtime, guest, *, expected_owner=(0, 0)):
    # The CLI always requires 0:0. Native host controls can supply their own
    # native ownership expectation through this Python interface only.
    path = named_file(runtime, guest)
    info = metadata(path)
    if info['st_nlink'] != 1:
        raise ValueError('The single lower fixture must have exactly one name')
    if info['sha256'] != hashlib.sha256(LOWER).hexdigest() or (info['st_uid'], info['st_gid'],
            stat.S_IMODE(info['st_mode'])) != (*expected_owner, 0o666):
        raise ValueError('Lower fixture must contain the recorded payload at native 0:0:0666')
    return {'format': 1, 'runtime': str(Path(runtime).absolute()),
            'guest': guest, 'lower': info, 'guest_ownership_qualified': False}


def check_indexed_lower(runtime, prefix, guest, mode):
    if mode != INDEXED:
        return
    # A recorded request alone proves neither the lower mount nor the
    # mounted overlay's index setting. Check the latter in mounted_observation.
    if named_file(prefix, '/.darling-fsmode').read_bytes() not in (INDEXED.encode(), (INDEXED + '\n').encode()):
        raise ValueError('Expected an exact indexed overlay record')
    if contained_path(prefix, '/.darling-image-mirror').exists():
        raise ValueError('An eager mirror cannot qualify as an indexed prefix')
    require_read_only_lower(runtime, guest)


def require_read_only_lower(runtime, guest):
    # The mounted observer reads only the installed lower. Prefix records
    # are checked at the stopped boundaries in check_indexed_lower.
    # Bind the mount flags to the installed lower and the exact fixture, not
    # to two separately resolved pathnames. A nested mount or replaced leaf
    # is not evidence of a read-only view of the installation.
    publisher = publisher_module()
    target = contained_path(runtime, guest)
    with publisher.BoundDirectory(Path(runtime).absolute()) as root, \
            publisher.BoundDirectory(target.parent) as parent:
        with publisher.opened(target.name, publisher.READ, parent.fd) as fd:
            before = os.fstat(fd)
            if not (stat.S_ISREG(before.st_mode) or stat.S_ISDIR(before.st_mode)):
                raise ValueError('Indexed copy-up requires a regular file or directory fixture')
            mount = publisher.mount_id(root.fd)
            def check(*descriptors):
                for descriptor in descriptors:
                    if publisher.mount_id(descriptor) != mount:
                        raise ValueError('Indexed copy-up fixture is on a different lower mount')
                    if not os.fstatvfs(descriptor).f_flag & os.ST_RDONLY:
                        raise ValueError('Indexed copy-up requires a read-only installed lower')
            check(root.fd, parent.fd, fd)
            root.revalidate()
            parent.revalidate()
            publisher.same_named(parent.fd, target.name, fd, before)
            with publisher.BoundDirectory(Path(runtime).absolute()) as reopened_root, \
                    publisher.BoundDirectory(target.parent) as reopened_parent:
                with publisher.opened(target.name, publisher.READ, reopened_parent.fd) as reopened:
                    check(reopened_root.fd, reopened_parent.fd, reopened)
                    if any(publisher.identity(os.fstat(original)) != publisher.identity(os.fstat(replacement))
                           for original, replacement in ((root.fd, reopened_root.fd),
                                                         (parent.fd, reopened_parent.fd))):
                        raise ValueError('Indexed copy-up lower directory changed during observation')
                    if publisher.observation(os.fstat(reopened)) != publisher.observation(before):
                        raise ValueError('Indexed copy-up fixture changed during lower observation')
            root.revalidate()
            parent.revalidate()
            check(root.fd, parent.fd, fd)
            publisher.same_named(parent.fd, target.name, fd, before)



def select_mode(runtime, prefix, guest, recorded, *, expected_owner=(0, 0)):
    """Select the existing prefix mode only at the runner's stopped boundary."""
    if snapshot(runtime, guest, expected_owner=expected_owner) != recorded:
        raise ValueError('The lower runtime object changed before preparation')
    upper = contained_path(prefix, guest)
    if upper.exists():
        raise ValueError('Copy-up requires an absent upper object before guest preparation')
    mode_file = contained_path(prefix, '/.darling-fsmode')
    if mode_file.exists():
        mode = named_file(prefix, '/.darling-fsmode').read_text().strip()
        if mode not in OVERLAY_MODES:
            raise ValueError('An existing non-overlay prefix mode cannot qualify copy-up')
    else:
        mode = 'overlayfs'
        with mode_file.open('x') as stream:
            stream.write(mode + '\n')
        mode_file.chmod(0o600)
    check_indexed_lower(runtime, prefix, guest, mode)
    return {'format': 1, 'guest': guest, 'prefix': str(Path(prefix).absolute()), 'selected_mode': mode,
            'upper_absent_before_preparation': True,
            'lower_snapshot_sha256': hashlib.sha256(json.dumps(recorded, sort_keys=True).encode()).hexdigest(),
            'guest_ownership_qualified': False}


def verify(runtime, prefix, guest, recorded, selection, *, expected_owner=(0, 0)):
    if (recorded.get('format') != 1 or recorded.get('runtime') != str(Path(runtime).absolute()) or
            recorded.get('guest') != guest or recorded.get('guest_ownership_qualified') is not False):
        raise ValueError('Backing receipt belongs to another fixture')
    if snapshot(runtime, guest, expected_owner=expected_owner) != recorded:
        raise ValueError('The lower runtime object changed during guest execution')
    expected_selection = {'format': 1, 'guest': guest, 'prefix': str(Path(prefix).absolute()),
        'selected_mode': selection.get('selected_mode'),
        'upper_absent_before_preparation': True,
        'lower_snapshot_sha256': hashlib.sha256(json.dumps(recorded, sort_keys=True).encode()).hexdigest(),
        'guest_ownership_qualified': False}
    if selection != expected_selection or selection.get('selected_mode') not in OVERLAY_MODES:
        raise ValueError('Missing matching explicit overlay selection and initial upper absence')
    mode_file = named_file(prefix, '/.darling-fsmode')
    mode = mode_file.read_text().strip()
    if mode != selection['selected_mode']:
        raise ValueError('The prefix filesystem selection changed during execution')
    check_indexed_lower(runtime, prefix, guest, mode)
    upper = named_file(prefix, guest)
    info = metadata(upper)
    if (info['st_dev'], info['st_ino']) == (recorded['lower']['st_dev'], recorded['lower']['st_ino']):
        raise ValueError('Upper fixture aliases the lower object')
    if info['sha256'] != hashlib.sha256(CHANGED).hexdigest():
        raise ValueError('No independently changed upper fixture is present')
    return {'format': 1, 'filesystem_mode': mode, 'guest': guest,
            'selection_sha256': hashlib.sha256(json.dumps(selection, sort_keys=True).encode()).hexdigest(),
            'lower_unchanged': True, 'distinct_upper_present': True,
            'upper_identity': {key: info[key] for key in ('st_dev', 'st_ino')},
            'upper_sha256': info['sha256'], 'guest_ownership_qualified': False}


def link_pair(root, guest, second, payload, *, expected_owner=None, exact_links=True):
    first = metadata(named_file(root, guest + '/source'))
    other = metadata(named_file(root, guest + '/' + second))
    if (first != other or first['st_nlink'] < 2 or (exact_links and first['st_nlink'] != 2) or
            first['sha256'] != hashlib.sha256(payload).hexdigest()):
        raise ValueError('Both fixture names must remain two hard links to one exact payload')
    if expected_owner is not None and (first['st_uid'], first['st_gid'],
            stat.S_IMODE(first['st_mode'])) != (*expected_owner, 0o666):
        raise ValueError('Lower hard links require the trusted native owner and mode 0666')
    return {'source': first, second: other}


FIXTURE = 'opt/darling-ownership-contracts'
PUBLISHER = Path(__file__).resolve().parents[3] / 'tools/install/publish-image-generation.py'
ALIASES = ('links/alias', 'links/source')
PAYLOAD_TOOL = Path(__file__).resolve().parents[3] / 'cmake/guest-metadata-payloads.py'


def check_declarations(evidence):
    """Require the installer contract independently of the backing owner's IDs."""
    if not isinstance(evidence, dict) or set(evidence) != {
            'catalog', 'generation', 'payloads', 'regular_aliases'} or not all(
            isinstance(evidence[key], str) and evidence[key].isascii() for key in ('catalog', 'generation', 'payloads')):
        raise ValueError('Missing copy-up declarations or payloads')
    if evidence['regular_aliases'] != [list(ALIASES)]:
        raise ValueError('Unexpected copy-up alias declaration')
    spec = importlib.util.spec_from_file_location('ownership_payloads', PAYLOAD_TOOL)
    producer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(producer)
    catalog = evidence['catalog'].encode('ascii')
    generation = evidence['generation'].encode('ascii')
    if producer.manifest_entries(generation) != {'ownership.json': hashlib.sha256(catalog).hexdigest()}:
        raise ValueError('Ownership catalog differs from its generation')
    entries = producer.parse_declarations([('ownership.json', catalog)])
    paths = {FIXTURE + '/' + name for name in ('lower', 'links/source', 'links/alias')}
    directory = FIXTURE + '/links'
    if set(entries) != paths | {FIXTURE, directory}:
        raise ValueError('Unexpected copy-up declaration set')
    for path, entry in entries.items():
        kind, mode = ('file', '0666') if path in paths else ('directory', '0755' if path == FIXTURE else '0777')
        if (entry['type'], entry['uid'], entry['gid'], entry['mode']) != (kind, 0, 0, mode):
            raise ValueError('Wrong guest copy-up declaration: ' + path)
    payloads = json.loads(evidence['payloads'], object_pairs_hook=producer.unique_pairs)
    files = [{'path': path, 'size': str(len(LOWER)), 'sha256': hashlib.sha256(LOWER).hexdigest()}
             for path in sorted(paths, key=lambda p: hashlib.sha256(p.encode('ascii')).hexdigest())]
    expected = {'format': 1, 'kind': 'darling-guest-payloads',
                'declarations': hashlib.sha256(generation).hexdigest(), 'files': files}
    if payloads != expected or type(payloads['format']) is not int:
        raise ValueError('Wrong copy-up payload inventory')

    # The publisher treats the root separately and uses subtree-relative paths.
    return {'root': entries[FIXTURE],
            'entries': {p[len(FIXTURE) + 1:]: v for p, v in entries.items() if p != FIXTURE},
            'payloads': {v['path'][len(FIXTURE) + 1:]: v for v in files},
            'aliases': {name: ALIASES for name in ALIASES}}


def verify_lower_tree(runtime, declarations, owner):
    publisher = publisher_module()
    root = contained_path(runtime, '/' + FIXTURE)
    with publisher.opened(root, publisher.DIRECTORY) as fd:
        rows = publisher.inventory(fd, owner, publisher.mount_id(fd), contents=True,
                                   limit=len(declarations['entries']))
        publisher.check_inventory(rows, declarations, owner)
        state = os.fstat(fd)
        if publisher.observation(state) != rows['']['native'] or publisher.observation(root.lstat()) != rows['']['native']:
            raise ValueError('Copy-up fixture root changed during inventory')
        # The publisher checks topology, ownership and payloads. This legacy
        # fixture also requires its native modes to match the declarations.
        for name, entry in {'': declarations['root'], **declarations['entries']}.items():
            if stat.S_IMODE(rows[name]['native'][2]) != int(entry['mode'], 8):
                raise ValueError('Wrong copy-up fixture ' + (name or 'root') + ' mode')
        # Two names to one inode must yield the same native observation, not
        # merely the same inode number and payload digest at different times.
        if rows[ALIASES[0]] != rows[ALIASES[1]]:
            raise ValueError('Lower hard-link observations differ within inventory')
        return rows


def lower_declarations(runtime, *, expected_owner, cmake='cmake'):
    here = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix='ownership-catalog-') as build:
        subprocess.run([cmake, '-S', str(here / 'lower'), '-B', build],
                       check=True, stdout=subprocess.DEVNULL, timeout=30)
        catalog = Path(build) / 'guest-metadata'
        generation = catalog / 'generation.manifest'
        subprocess.run([sys.executable, '-I', '-B', str(PAYLOAD_TOOL),
                        '--lower', str(runtime), '--catalog-directory', str(catalog),
                        '--declarations', digest(generation)], check=True, stdout=subprocess.DEVNULL, timeout=30)
        result = {key: (catalog / name).read_bytes().decode('ascii') for key, name in (
            ('catalog', 'ownership.json'), ('generation', 'generation.manifest'), ('payloads', 'payloads.manifest'))}
        result['regular_aliases'] = [list(ALIASES)]
        declarations = check_declarations(result)
        return result, verify_lower_tree(runtime, declarations, expected_owner)


def snapshot_links(runtime, guest, *, expected_owner=(0, 0)):
    if guest != '/' + FIXTURE + '/links':
        raise ValueError('Hard-link snapshot requires the declared fixture directory')
    declarations, rows = lower_declarations(runtime, expected_owner=expected_owner)
    # The complete, descriptor-checked inventory already includes the parent,
    # both alias observations, and absence of undeclared names. Derive the
    # receipt from that cohort instead of rereading the names separately.
    def observed(name):
        return dict(zip(('st_dev', 'st_ino', 'st_mode', 'st_uid', 'st_gid',
                         'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns'),
                        rows[name]['native']))

    fields = ('st_dev', 'st_ino', 'st_uid', 'st_gid', 'st_mode')
    lower = {}
    for name in ('source', 'alias'):
        row = 'links/' + name
        values = observed(row)
        del values['st_ctime_ns']  # Keep the existing persisted receipt format.
        lower[name] = {**values, 'sha256': rows[row]['sha256']}
    return {'format': 1, 'runtime': str(Path(runtime).absolute()), 'guest': guest,
        'root': {key: observed('')[key] for key in fields},
        'directory': {key: observed('links')[key] for key in fields},
        'lower': lower,
        'declarations': declarations,
        'guest_ownership_qualified': False}


def links_selection(prefix, guest, recorded, mode_selection):
    mode = mode_selection.get('selected_mode')
    if (mode not in OVERLAY_MODES or
            mode_selection.get('prefix') != str(Path(prefix).absolute()) or
            mode_selection.get('guest_ownership_qualified') is not False or
            named_file(prefix, '/.darling-fsmode').read_text().strip() != mode):
        raise ValueError('Hard-link experiment requires the same existing overlay selection')
    return {'format': 1, 'guest': guest, 'prefix': str(Path(prefix).absolute()),
        'selected_mode': mode, 'upper_names_absent_before_preparation': True,
        'lower_snapshot_sha256': hashlib.sha256(json.dumps(recorded, sort_keys=True).encode()).hexdigest(),
        'mode_selection_sha256': hashlib.sha256(json.dumps(mode_selection, sort_keys=True).encode()).hexdigest(),
        'guest_ownership_qualified': False}


def observe_link_parent(runtime, prefix, guest):
    """Read native parent state without creating the prefix or authorizing it."""
    if guest != '/' + FIXTURE + '/links':
        raise ValueError('Parent observation requires the declared fixture directory')
    publisher = publisher_module()

    def directory(path):
        with publisher.BoundDirectory(path) as held:
            before = os.fstat(held.fd)
            read_only = bool(os.fstatvfs(held.fd).f_flag & os.ST_RDONLY)
            held.revalidate()
            if publisher.observation(os.fstat(held.fd)) != publisher.observation(before):
                raise ValueError('Parent changed during native observation')
            return {'st_dev': before.st_dev, 'st_ino': before.st_ino,
                    'st_uid': before.st_uid, 'st_gid': before.st_gid,
                    'st_mode': before.st_mode, 'native_mount_read_only': read_only}

    lower = directory(contained_path(runtime, guest))
    prefix = Path(prefix).absolute()
    if prefix == prefix.parent:
        raise ValueError('An independent prefix directory is required')
    # Check the physical parent even if startup has not created the prefix.
    prefix = contained_path(prefix.parent, '/' + prefix.name)
    try:
        prefix_state = prefix.lstat()
    except FileNotFoundError:
        present, upper = False, None
    else:
        if not stat.S_ISDIR(prefix_state.st_mode):
            raise ValueError('Prefix is not a directory')
        present = True
        try:
            upper = directory(contained_path(prefix, guest))
        except FileNotFoundError:
            upper = None
    return {'format': 1, 'guest': guest, 'prefix_present': present,
            'lower_parent': lower, 'upper_parent': upper,
            'guest_ownership_qualified': False}


def select_links(runtime, prefix, guest, recorded, mode_selection, *, expected_owner=(0, 0)):
    if snapshot_links(runtime, guest, expected_owner=expected_owner) != recorded:
        raise ValueError('The lower hard links changed before preparation')
    for name in ('source', 'alias', 'renamed'):
        if contained_path(prefix, guest + '/' + name).exists():
            raise ValueError('Hard-link copy-up requires absent upper names before preparation')
    selection = links_selection(prefix, guest, recorded, mode_selection)
    check_indexed_lower(runtime, prefix, guest, selection['selected_mode'])
    # Prefix setup can mirror the directory without copying either file.
    # Record the lower mount's actual read-only flag too: OverlayFS treating
    # a lower layer as immutable is not equivalent to ST_RDONLY on that
    # underlying directory. Keep these observations out of the receipt.
    lower_parent = contained_path(runtime, guest)
    try:
        read_only = bool(os.statvfs(lower_parent).f_flag & os.ST_RDONLY)
        print(f'COPY_UP_LOWER_PARENT native_mount_read_only={int(read_only)}',
              file=sys.stderr)
    except OSError as error:
        print(f'COPY_UP_LOWER_PARENT native_mount_read_only=unknown errno={error.errno}',
              file=sys.stderr)
    # Report native evidence separately from the guest ownership assertion.
    try:
        parent = contained_path(prefix, guest).lstat()
    except FileNotFoundError:
        print('COPY_UP_PARENT upper=absent', file=sys.stderr)
    else:
        if not stat.S_ISDIR(parent.st_mode):
            raise ValueError('The upper hard-link parent must be a directory')
        print(f'COPY_UP_PARENT upper=present uid={parent.st_uid} gid={parent.st_gid} '
              f'mode={stat.S_IMODE(parent.st_mode):04o}', file=sys.stderr)
    return selection


def verify_links(runtime, prefix, guest, recorded, selection, mode_selection, *, expected_owner=(0, 0)):
    if snapshot_links(runtime, guest, expected_owner=expected_owner) != recorded:
        raise ValueError('The lower hard-link pair changed during guest execution')
    if selection != links_selection(prefix, guest, recorded, mode_selection):
        raise ValueError('Hard-link copy-up lacks its exact initial selection and upper absence')
    check_indexed_lower(runtime, prefix, guest, selection['selected_mode'])
    # An overlay backend may hold additional internal index links. The two
    # public guest names still require st_nlink == 2 in the independent fixture.
    pair = link_pair(prefix, guest, 'renamed', CHANGED, exact_links=False)
    lower, upper = recorded['lower']['source'], pair['source']
    if (lower['st_dev'], lower['st_ino']) == (upper['st_dev'], upper['st_ino']):
        raise ValueError('The upper hard-link pair aliases the trusted lower object')
    # The removed lower name may have a backend-specific whiteout in the upper
    # tree. Public guest lookup, rather than a guessed whiteout representation,
    # proves that this name is absent in the merged view.
    return {'format': 1, 'guest': guest, 'filesystem_mode': selection['selected_mode'],
        'selection_sha256': hashlib.sha256(json.dumps(selection, sort_keys=True).encode()).hexdigest(),
        'lower_unchanged': True, 'distinct_upper_pair_present': True, 'upper': pair,
        'guest_ownership_qualified': False}


def mounted_observation(output, prefix, uid, gid, mode):
    spec = importlib.util.spec_from_file_location('ownership_lifecycle',
        Path(__file__).resolve().parent.parent / 'lifecycle/run.py')
    lifecycle = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lifecycle)
    value = lifecycle.mode_observation(output, uid, gid)
    mounted = value.get('mount_info', {})
    if (type(mounted.get('mount_id')) is not int or mounted['mount_id'] <= 0 or
            mounted.get('mount_point') != str(prefix)):
        raise ValueError('Mounted prefix lacks its independently matched mountinfo ID/path')
    for name, maximum in (('filesystem_type', 127), ('mount_source', 4095),
                          ('mount_options', 16383), ('super_options', 16383)):
        entry = mounted.get(name)
        if not isinstance(entry, str) or not 0 < len(entry) <= maximum or '\0' in entry:
            raise ValueError('Mounted prefix lacks bounded actual ' + name)
    if mode in ('overlayfs', INDEXED):
        if value['filesystem_magic'] != 0x794c7630 or mounted['filesystem_type'] != 'overlay':
            raise ValueError('The selected kernel overlay is not the observed mounted filesystem')
        if mode == INDEXED and overlay_options(value)['index'] != 'on':
            raise ValueError('Indexed copy-up requires observed index=on')
    elif mode == 'fuse-overlayfs':
        if value['filesystem_magic'] != 0x65735546 or not (
                mounted['filesystem_type'] == 'fuse' or mounted['filesystem_type'].startswith('fuse.')):
            raise ValueError('The selected FUSE storage is not an observed FUSE mount')
    else:
        raise ValueError('Only the existing overlay selections belong to this experiment')
    # Preserve the actual option text. An omitted index option remains unknown;
    # FUSE mount type does not identify a particular daemon implementation.
    return value


def overlay_options(observation):
    mounted = observation['mount_info']
    if mounted['filesystem_type'] != 'overlay':
        return None
    path = Path(__file__).resolve().parent.parent / 'managed-volume-backend/run.py'
    spec = importlib.util.spec_from_file_location('ownership_volume_backend', path)
    backend = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(backend)
    return backend.observed_overlay_options(mounted['super_options'])


def observe_mounted(args):
    work, prefix = args.experiment, args.prefix
    if (work is None or prefix != work / 'privilege-contracts/prefix' or
            args.runtime_root != Path('/usr/libexec/darling') or args.mode_selection is None or
            args.stage not in ('startup', 'restarted') or os.getuid() <= 0 or os.getgid() <= 0 or
            os.environ.get('GITHUB_ACTIONS') != 'true' or
            not re.fullmatch(r'[0-9a-f]{40}', args.source_sha or '') or
            not re.fullmatch(r'[0-9]+:[0-9]+', args.run_id or '')):
        raise ValueError('Mounted observation requires the ordinary matching public-runner experiment')
    if work.resolve() != work:
        raise ValueError('Mounted observation requires a canonical experiment path')
    inputs = work / 'runtime-inputs.json'
    manifest = json.loads(inputs.read_text())
    receipt_hash = digest(inputs)
    if manifest['darling']['commit'] != args.source_sha:
        raise ValueError('Mounted observation belongs to another source candidate')
    for name in ('darling', 'darlingserver'):
        if digest(Path('/usr/bin') / name) != manifest['runtime']['files']['bin/' + name]:
            raise ValueError('Installed runtime differs from the exact receipt')
    started = json.loads((work / 'results/phases/primitives.started.json').read_text())
    if (started.get('phase') != 'primitives' or started.get('source') != args.source_sha or
            started.get('run_id') != args.run_id or started.get('verified_runtime_before') != receipt_hash or
            (work / 'results/phases/primitives.json').exists()):
        raise ValueError('Mounted observation must precede the matching primitives seal')
    observer = work / 'privilege-contracts/bin/lifecycle-mode'
    native = observer.lstat()
    if (not stat.S_ISREG(native.st_mode) or native.st_uid != os.getuid() or
            stat.S_IMODE(native.st_mode) != 0o755 or observer.read_bytes()[:4] != b'\x7fELF'):
        raise ValueError('The compiled ordinary native observer is unavailable')
    selection = json.loads(args.mode_selection.read_text())
    if selection.get('prefix') != str(prefix):
        raise ValueError('Mounted observation identifies another prefix selection')
    command = ['timeout', '-s', 'KILL', '30', 'sudo', '-n', str(observer), str(prefix),
               '/usr/bin/darlingserver', str(os.getuid()), str(os.getgid()), '--mount-info']
    relative = 'privilege-contracts/logs/ownership-mount-' + args.stage + '.log'
    with (work / relative).open('xb') as output, open(os.devnull, 'rb') as null:
        result = subprocess.run(command, stdin=null, stdout=output, stderr=subprocess.STDOUT, check=False)
    if result.returncode != 0:
        raise ValueError('Actual mounted-prefix observation failed; see ' + relative)
    observed = mounted_observation((work / relative).read_text(), prefix, os.getuid(), os.getgid(),
                                   selection.get('selected_mode'))
    # statvfs samples the runner view. The server independently checks its
    # own lower, and the observer reports the assembled prefix mount.
    indexed = {}
    if selection.get('selected_mode') == INDEXED:
        for name in ('lower', 'links'):
            require_read_only_lower(args.runtime_root, '/' + FIXTURE + '/' + name)
        indexed['native_lower_read_only'] = True
    return {**indexed, 'format': 1, 'stage': args.stage, 'source_sha': args.source_sha, 'run_id': args.run_id,
        'input_manifest_sha256': receipt_hash, 'prefix': str(prefix),
        'native_expected': {'uid': os.getuid(), 'gid': os.getgid()},
        'selection_sha256': hashlib.sha256(json.dumps(selection, sort_keys=True).encode()).hexdigest(),
        'observer_sha256': digest(observer), 'command': command, 'status': 0,
        'log': relative, 'log_sha256': digest(work / relative), 'observation': observed,
        'observed_overlay_options': overlay_options(observed),
        'guest_ownership_qualified': False}


def verify_mounted(work, source_sha, run_id, receipt_hash, selection):
    evidence = {}
    native_expected = None
    initial_options = None
    probes = (work / 'privilege-contracts/results/probes.sha256').read_text().splitlines()
    observer = str(work / 'privilege-contracts/bin/lifecycle-mode')
    inventory = [line.split('  ', 1)[0] for line in probes if line.endswith('  ' + observer)]
    if len(inventory) != 1 or not re.fullmatch(r'[0-9a-f]{64}', inventory[0]):
        raise ValueError('Mounted observations lack the exact compiled observer hash')
    for stage in ('startup', 'restarted'):
        relative = 'privilege-contracts/results/ownership-mount-' + stage + '.json'
        report = json.loads((work / relative).read_text())
        prefix = work / 'privilege-contracts/prefix'
        if not isinstance(report, dict):
            raise ValueError('Mounted observation must be a complete receipt record')
        if (report.get('format') != 1 or report.get('stage') != stage or report.get('source_sha') != source_sha or
                report.get('run_id') != run_id or report.get('input_manifest_sha256') != receipt_hash or
                report.get('prefix') != str(prefix) or report.get('status') != 0 or
                report.get('guest_ownership_qualified') is not False or report.get('observer_sha256') != inventory[0] or
                report.get('selection_sha256') != hashlib.sha256(json.dumps(selection, sort_keys=True).encode()).hexdigest()):
            raise ValueError('Mounted observations differ from this exact runtime invocation')
        if selection.get('selected_mode') == INDEXED and report.get('native_lower_read_only') is not True:
            raise ValueError('Indexed mount lacks read-only lower observation')
        uid, gid = report['native_expected']['uid'], report['native_expected']['gid']
        if any(type(value) is not int or not 0 < value < 0xffffffff for value in (uid, gid)):
            raise ValueError('Mounted observations require ordinary native IDs')
        if native_expected is not None and native_expected != (uid, gid):
            raise ValueError('The native boundary changed across ownership starts')
        native_expected = (uid, gid)
        expected = ['timeout', '-s', 'KILL', '30', 'sudo', '-n', observer, str(prefix),
                    '/usr/bin/darlingserver', str(uid), str(gid), '--mount-info']
        log = 'privilege-contracts/logs/ownership-mount-' + stage + '.log'
        if (report.get('command') != expected or report.get('log') != log or
                report.get('log_sha256') != digest(work / log) or
                mounted_observation((work / log).read_text(), prefix, uid, gid, selection.get('selected_mode')) !=
                report.get('observation')):
            raise ValueError('Mounted observations do not match their exact command and log')
        # Recompute from the log-matched raw observation even for older
        # receipts which predate the derived options field.
        options = overlay_options(report['observation'])
        if report.get('observed_overlay_options', options) != options:
            raise ValueError('Reported overlay options differ from actual mountinfo')
        if stage == 'startup':
            initial_options = options
        elif initial_options != options:
            changed = [key for key in options if options[key] != initial_options[key]]
            raise ValueError('Observed overlay options changed across restart: ' + ', '.join(changed))
        evidence[relative] = digest(work / relative)
        evidence[log] = digest(work / log)
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('snapshot', 'select-mode', 'verify',
        'snapshot-links', 'select-links', 'verify-links', 'observe-mount', 'observe-parent'))
    parser.add_argument('--runtime-root', type=Path, required=True)
    parser.add_argument('--guest-file', required=True)
    parser.add_argument('--prefix', type=Path)
    parser.add_argument('--receipt', type=Path)
    parser.add_argument('--selection', type=Path)
    parser.add_argument('--mode-selection', type=Path)
    parser.add_argument('--experiment', type=Path)
    parser.add_argument('--source-sha')
    parser.add_argument('--run-id')
    parser.add_argument('--stage', choices=('startup', 'restarted'))
    args = parser.parse_args()
    if args.operation == 'observe-mount':
        result = observe_mounted(args)
    elif args.operation == 'observe-parent':
        if args.prefix is None:
            parser.error('observe-parent requires --prefix')
        result = observe_link_parent(args.runtime_root, args.prefix, args.guest_file)
    elif args.operation == 'snapshot':
        result = snapshot(args.runtime_root, args.guest_file)
    elif args.operation == 'snapshot-links':
        result = snapshot_links(args.runtime_root, args.guest_file)
    else:
        if args.prefix is None or args.receipt is None:
            parser.error('select-mode/verify require --prefix and --receipt')
        recorded = json.loads(args.receipt.read_text())
        if args.operation in ('select-links', 'verify-links'):
            if args.mode_selection is None:
                parser.error('select-links/verify-links require --mode-selection')
            mode = json.loads(args.mode_selection.read_text())
            if args.operation == 'select-links':
                result = select_links(args.runtime_root, args.prefix, args.guest_file, recorded, mode)
            else:
                if args.selection is None:
                    parser.error('verify-links requires --selection')
                result = verify_links(args.runtime_root, args.prefix, args.guest_file, recorded,
                    json.loads(args.selection.read_text()), mode)
        elif args.operation == 'select-mode':
            result = select_mode(args.runtime_root, args.prefix, args.guest_file, recorded)
        else:
            if args.selection is None:
                parser.error('verify requires --selection')
            result = verify(args.runtime_root, args.prefix, args.guest_file, recorded,
                            json.loads(args.selection.read_text()))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(str(error))
