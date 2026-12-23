#!/usr/bin/env python3
"""Fixed root-owned publication fixture; no mounts, activation, or host installation."""
import argparse
import ctypes
import errno
import importlib.util
import json
import os
from pathlib import Path
import re
import select
import signal
import stat
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
loader = importlib.util.spec_from_file_location('native_image_spec', HERE / 'spec.py')
spec = importlib.util.module_from_spec(loader)
loader.loader.exec_module(spec)
DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
READ = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
MAX_BYTES = 1024 * 1024
MAX_OBJECTS = 256
LIBC = ctypes.CDLL(None, use_errno=True)
LIBC.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
LIBC.prctl.restype = ctypes.c_int


def bind_parent_lifetime(parent_pid):
    """Fixed Linux child setup, called before normal exec or after dropping IDs."""
    # PR_SET_PDEATHSIG survives an ordinary Python exec but is cleared by an ID
    # change. Check the creating parent as well: it may already have exited.
    if LIBC.prctl(1, signal.SIGKILL, 0, 0, 0) != 0 or os.getppid() != parent_pid:
        os._exit(125)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(value):
    return value.st_dev, value.st_ino


def read_bounded(fd):
    data = bytearray()
    while True:
        part = os.read(fd, min(65536, MAX_BYTES + 1 - len(data)))
        if not part:
            return bytes(data)
        data.extend(part)
        require(len(data) <= MAX_BYTES, 'fixed native fixture input exceeds bound')


def source_files(root, writable=False):
    result = {}
    for name in spec.SOURCES + (spec.WRITABLE_SOURCES if writable else ()):
        fd = os.open(root / name, READ)
        try:
            require(stat.S_ISREG(os.fstat(fd).st_mode), 'source is not regular: ' + name)
            result[name] = spec.digest(read_bounded(fd))
        finally:
            os.close(fd)
    return result


def inventory(path):
    """No-follow bounded observation of our small, private native fixture."""
    rows = {}

    def walk(fd, prefix):
        require(len(rows) < MAX_OBJECTS, 'fixed native fixture object bound exceeded')
        value = os.fstat(fd)
        rows[prefix] = {'identity': list(identity(value)), 'mode': stat.S_IMODE(value.st_mode),
                        'uid': value.st_uid, 'gid': value.st_gid, 'links': value.st_nlink,
                        'kind': 'directory'}
        for name in sorted(os.listdir(fd)):
            require(name not in ('.', '..') and '/' not in name, 'invalid fixture entry')
            require(len(rows) < MAX_OBJECTS, 'fixed native fixture object bound exceeded')
            child = prefix + '/' + name if prefix else name
            value = os.stat(name, dir_fd=fd, follow_symlinks=False)
            row = {'identity': list(identity(value)), 'mode': stat.S_IMODE(value.st_mode),
                   'uid': value.st_uid, 'gid': value.st_gid, 'links': value.st_nlink}
            if stat.S_ISDIR(value.st_mode):
                nested = os.open(name, DIRECTORY, dir_fd=fd)
                try:
                    require(identity(os.fstat(nested)) == identity(value), 'fixture directory changed')
                    walk(nested, child)
                finally:
                    os.close(nested)
            elif stat.S_ISLNK(value.st_mode):
                row.update(kind='symlink', target=os.readlink(name, dir_fd=fd))
                rows[child] = row
            else:
                require(stat.S_ISREG(value.st_mode), 'unexpected native fixture object kind')
                opened = os.open(name, READ, dir_fd=fd)
                try:
                    require(identity(os.fstat(opened)) == identity(value), 'fixture file changed')
                    data = read_bounded(opened)
                finally:
                    os.close(opened)
                row.update(kind='file', bytes=len(data), sha256=spec.digest(data))
                rows[child] = row

    fd = os.open(path, DIRECTORY)
    try:
        walk(fd, '')
    finally:
        os.close(fd)
    return rows


def write_new(path, value, mode=0o600):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, mode)
    try:
        os.fchmod(fd, mode)
        pending = memoryview(value)
        while pending:
            count = os.write(fd, pending)
            require(count > 0, 'native fixture write made no progress')
            pending = pending[count:]
        os.fsync(fd)
    finally:
        os.close(fd)


def stage_fixture(base, label, payload):
    stage = base / label
    stage.mkdir(mode=0o700)
    tree, metadata = stage / 'tree', stage / 'metadata'
    for path in (tree, metadata, tree / 'bin', tree / 'private'):
        path.mkdir(mode=0o700)
    write_new(tree / 'bin/task', payload, 0o750)
    os.link(tree / 'bin/task', tree / 'bin/task-alias')
    write_new(tree / 'private/config', spec.CONFIG, 0o640)
    os.symlink(spec.LINK, tree / 'link')
    names, payloads = [], []
    for component, entries in sorted(spec.catalogs().items()):
        raw = spec.encoded({'format': 1, 'kind': 'darling-guest-metadata-declarations',
                            'component': component, 'coverage': 'partial', 'runtime_admitted': False,
                            'entries': entries})
        write_new(metadata / (component + '.json'), raw)
        names.append(spec.digest(raw) + ' ' + component + '.json\n')
        for item in entries:
            if item['type'] == 'file':
                content = payload if item['path'].startswith('bin/') else spec.CONFIG
                payloads.append({'path': item['path'], 'size': str(len(content)), 'sha256': spec.digest(content)})
    manifest = ('darling-guest-metadata-generation 1\n' + ''.join(names)).encode('ascii')
    write_new(metadata / 'generation.manifest', manifest)
    write_new(metadata / 'payloads.manifest', spec.encoded({'format': 1, 'kind': 'darling-guest-payloads',
              'declarations': spec.digest(manifest), 'files': sorted(payloads, key=lambda value: value['path'])}))
    policy = base / (label + '-declarations.json')
    write_new(policy, spec.encoded({'format': 1, 'kind': 'darling-complete-image-declarations',
              'coverage': 'unverified', 'installation_complete': False, 'runtime_admitted': False,
              'root': {'uid': 0, 'gid': 0, 'mode': '0755'}, 'components': ['cli', 'core'],
              'declarations_sha256': spec.digest(manifest), 'regular_aliases': [['bin/task', 'bin/task-alias']]}))
    return stage, policy


def cli(program, arguments, expected, records, label):
    parent_pid = os.getpid()
    process = subprocess.Popen(['/usr/bin/python3', '-I', '-B', str(program), *arguments],
                               stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'LANG': 'C'},
                               close_fds=True, start_new_session=True,
                               preexec_fn=lambda: bind_parent_lifetime(parent_pid))
    try:
        output, error = process.communicate(timeout=20)
    except BaseException:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.communicate(timeout=5)
        raise
    require(len(output) <= MAX_BYTES and len(error) <= MAX_BYTES, 'production CLI output exceeds bound')
    record = {'label': label, 'returncode': process.returncode, 'stdout': output.decode('utf-8'),
              'stderr': error.decode('utf-8'), 'terminal_observed': True}
    records.append(record)
    require(process.returncode == expected, label + ' returned unexpected status')
    return json.loads(output)


def credentials(pid):
    data = Path('/proc/' + str(pid) + '/status').read_text()
    require(len(data) <= 65536, 'actor status exceeds bound')
    fields = {line.split(':', 1)[0]: line.split(':', 1)[1].strip() for line in data.splitlines() if ':' in line}
    return {'uids': [int(x) for x in fields['Uid'].split()], 'gids': [int(x) for x in fields['Gid'].split()],
            'groups': [int(x) for x in fields['Groups'].split()],
            'capabilities': {name: int(fields[name], 16) for name in ('CapInh', 'CapPrm', 'CapEff', 'CapAmb')},
            'no_new_privileges': int(fields['NoNewPrivs'])}


def receive(fd, limit=65536):
    data = bytearray()
    while not data.endswith(b'\n'):
        require(select.select([fd], [], [], 10)[0], 'ordinary actor protocol deadline expired')
        part = os.read(fd, min(4096, limit + 1 - len(data)))
        require(part, 'ordinary actor closed its protocol early')
        data.extend(part)
        require(len(data) <= limit, 'ordinary actor protocol exceeds bound')
    require(data.count(b'\n') == 1, 'ordinary actor protocol has unexpected records')
    return json.loads(data)


def ordinary_actor(uid, gid, stage, generation, ordinary_program, nonce):
    """Observe actual credentials before releasing a fixed, fully ordinary child."""
    command_read, command_write = os.pipe()
    result_read, result_write = os.pipe()
    parent_pid = os.getpid()
    child = os.fork()
    if child == 0:
        try:
            os.dup2(command_read, 0)
            os.dup2(result_write, 1)
            for name in os.listdir('/proc/self/fd'):
                fd = int(name)
                if fd > 2:
                    try:
                        os.close(fd)
                    except OSError:
                        pass  # The transient directory enumeration FD is already closed.
            require(LIBC.prctl(38, 1, 0, 0, 0) == 0, 'cannot establish no-new-privileges')
            os.setgroups([])
            os.setresgid(gid, gid, gid)
            os.setresuid(uid, uid, uid)
            bind_parent_lifetime(parent_pid)
            os.write(1, spec.encoded({'ready': True, 'nonce': nonce}))
            require(os.read(0, 1) == b'G', 'ordinary actor was not released')
            failures = {}
            for label, path in [('source-read', stage / 'tree/bin/task'),
                                ('source-write', stage / 'tree/bin/task'),
                                ('generation-read', generation / 'tree/bin/task'),
                                ('generation-write', generation / 'tree/bin/task')]:
                try:
                    fd = os.open(path, os.O_WRONLY if label.endswith('write') else os.O_RDONLY)
                except OSError as error:
                    failures[label] = error.errno
                else:
                    os.close(fd)
                    failures[label] = 0
            actor_pid = os.getpid()
            result = subprocess.run(['/usr/bin/python3', '-I', '-B', str(ordinary_program),
                    '--staging', str(stage), '--store', str(generation.parent)],
                    stdin=subprocess.DEVNULL, capture_output=True, timeout=10,
                    env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'LANG': 'C'}, close_fds=True,
                    preexec_fn=lambda: bind_parent_lifetime(actor_pid))
            require(len(result.stdout) <= 65536 and len(result.stderr) <= 65536, 'ordinary CLI output exceeds bound')
            os.write(1, spec.encoded({'nonce': nonce, 'errors': failures,
                    'production_cli_returncode': result.returncode,
                    'production_cli_stdout': result.stdout.decode(), 'production_cli_stderr': result.stderr.decode()}))
            os._exit(0)
        except BaseException as error:
            try:
                os.write(1, spec.encoded({'error': str(error), 'nonce': nonce}))
            finally:
                os._exit(1)
    os.close(command_read)
    os.close(result_write)
    reaped = False
    pidfd = None
    try:
        pidfd = os.pidfd_open(child)
        ready = receive(result_read)
        require(ready == {'ready': True, 'nonce': nonce}, 'ordinary actor did not become ready')
        observed = credentials(child)
        require(observed['uids'] == [uid] * 4 and observed['gids'] == [gid] * 4 and not observed['groups'] and
                not any(observed['capabilities'].values()) and observed['no_new_privileges'] == 1,
                'ordinary actor still has unexpected credentials or capabilities')
        # The fixed child code closes every inherited non-standard FD before
        # changing IDs. Only its credentials are independently observed here.
        os.write(command_write, b'G')
        result = receive(result_read)
        require(select.select([pidfd], [], [], 10)[0], 'ordinary actor did not terminate within its deadline')
        waited, status = os.waitpid(child, 0)
        reaped = True
        require(waited == child and os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0,
                'ordinary actor failed before terminal observation')
        require(result.get('nonce') == nonce and 'error' not in result, 'ordinary actor returned an error')
        result.update(parent_observed_credentials=observed, wait_status=status, child_reaped=True)
        return result
    finally:
        os.close(command_write)
        os.close(result_read)
        try:
            if not reaped:
                try:
                    os.kill(child, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                if pidfd is not None:
                    require(select.select([pidfd], [], [], 5)[0], 'ordinary actor could not be retired')
                    os.waitpid(child, 0)
                else:
                    # A missing Linux pidfd cannot become a successful lifetime
                    # observation. Never block indefinitely in this error path.
                    require(os.waitpid(child, os.WNOHANG)[0] == child, 'ordinary actor retirement unobserved')
        finally:
            if pidfd is not None:
                os.close(pidfd)


def cleanup_owned(root, pin):
    """Remove only the bounded private root whose held identity we created."""
    require(root.parent == Path('/root') and re.fullmatch(r'darling-image-control-[a-z0-9_]+', root.name),
            'unexpected native cleanup root')
    value = os.fstat(pin)
    require(identity(root.lstat()) == identity(value) and stat.S_ISDIR(value.st_mode) and
            value.st_uid == value.st_gid == 0 and stat.S_IMODE(value.st_mode) == 0o700,
            'native cleanup root identity/protection changed')
    rows = inventory(root)
    require(all(row['uid'] == row['gid'] == 0 for row in rows.values()), 'foreign owner in native cleanup tree')

    def remove(fd, prefix):
        names = sorted(os.listdir(fd))
        expected = sorted(name[len(prefix) + 1:] if prefix else name for name in rows
                          if name and (name.rsplit('/', 1)[0] if '/' in name else '') == prefix)
        require(names == expected, 'native cleanup membership changed')
        for name in names:
            relative = prefix + '/' + name if prefix else name
            before = os.stat(name, dir_fd=fd, follow_symlinks=False)
            require(list(identity(before)) == rows[relative]['identity'], 'native cleanup object was replaced')
            if rows[relative]['kind'] == 'directory':
                child = os.open(name, DIRECTORY, dir_fd=fd)
                try:
                    require(identity(os.fstat(child)) == identity(before), 'native cleanup directory changed')
                    remove(child, relative)
                finally:
                    os.close(child)
                os.rmdir(name, dir_fd=fd)
            else:
                os.unlink(name, dir_fd=fd)

    opened = os.open(root, DIRECTORY)
    try:
        require(identity(os.fstat(opened)) == identity(value), 'native cleanup root changed before traversal')
        remove(opened, '')
    finally:
        os.close(opened)
    require(identity(root.lstat()) == identity(value), 'native cleanup root changed before retirement')
    root.rmdir()
    require(not root.exists(), 'native fixture remains after cleanup')


def project_writable_catalog(program, generation, publication, projection):
    loader = importlib.util.spec_from_file_location('protected_writable_projection', program)
    publisher = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(publisher)
    projection.mkdir(mode=0o700)
    digests = publication['metadata_sha256']
    with publisher.BoundDirectory(generation, trusted=True, private=True) as source:
        mount = publisher.mount_id(source.fd)
        manifest = publisher.read_regular(source.fd, 'generation.json', MAX_BYTES, mount, (0, 0))
        require(spec.digest(manifest) == publication['manifest_sha256'], 'selected generation changed before projection')
        selected = json.loads(manifest)
        require(selected['generation_id'] == publication['generation_id'] and selected['metadata_sha256'] == digests and
                set(digests) == set(spec.WRITABLE_METADATA), 'selected writable catalog scope differs')
        with publisher.opened('metadata', DIRECTORY, source.fd) as metadata:
            require(set(os.listdir(metadata)) == set(spec.WRITABLE_METADATA), 'unexpected protected catalog membership')
            for name in spec.WRITABLE_METADATA:
                content = publisher.read_regular(metadata, name, MAX_BYTES, mount, (0, 0))
                require(spec.digest(content) == digests[name], 'selected writable metadata changed before projection')
                write_new(projection / name, content, 0o444)
        source.revalidate()
    projection.chmod(0o555)


def observe_writable_projection(fd, digests):
    folder = os.fstat(fd)
    require(folder.st_uid == folder.st_gid == 0 and folder.st_mode == (stat.S_IFDIR | 0o555) and
            set(os.listdir(fd)) == set(spec.WRITABLE_METADATA), 'ordinary catalog projection shape differs')
    for name in spec.WRITABLE_METADATA:
        item = os.open(name, READ, dir_fd=fd)
        try:
            value = os.fstat(item)
            require(value.st_uid == value.st_gid == 0 and value.st_mode == (stat.S_IFREG | 0o444) and
                    value.st_nlink == 1 and spec.digest(read_bounded(item)) == digests[name],
                    'ordinary catalog projection metadata differs')
        finally:
            os.close(item)


def run_writable_actor(arguments, projection, digests, features):
    binary, aperture = arguments.consumer, arguments.aperture
    require(binary is not None and aperture is not None and binary.is_absolute() and aperture.is_absolute() and
            binary.resolve(strict=True) == binary and aperture.resolve(strict=True) == aperture and
            binary.parent == aperture.parent and binary.name == 'writable-probe' and aperture.name == 'aperture',
            'ordinary writable consumer is outside its selected test scope')
    def binary_matches():
        fd = os.open(binary, READ)
        try:
            value = os.fstat(fd)
            return (stat.S_ISREG(value.st_mode) and value.st_uid == arguments.actor_uid and
                    value.st_gid == arguments.actor_gid and not value.st_mode & 0o7022 and
                    spec.digest(read_bounded(fd)) == arguments.consumer_sha256)
        finally:
            os.close(fd)
    require(binary_matches(), 'ordinary consumer changed before execution')
    parent = os.getpid()
    def child_setup():
        bind_parent_lifetime(parent)
        if LIBC.prctl(38, 1, 0, 0, 0) != 0:
            os._exit(125)
    def invoke(command, descriptors, expected=0):
        result = subprocess.run([str(binary), *command], user=arguments.actor_uid, group=arguments.actor_gid,
                                extra_groups=[], close_fds=True, pass_fds=descriptors, preexec_fn=child_setup,
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'}, timeout=15)
        require(result.returncode == int(bool(expected)) and result.stdout == f'{-expected}\n'.encode('ascii') and
                not result.stderr,
                command[0] + ' did not complete in the ordinary actor (exit ' +
                str(result.returncode) + ', result ' + repr(result.stdout[:24]) + ')')

    scope = os.open(aperture, DIRECTORY)
    try:
        base = os.fstat(scope)
        require(base.st_uid == arguments.actor_uid and base.st_gid == arguments.actor_gid and
                base.st_mode == (stat.S_IFDIR | 0o700), 'ordinary aperture is outside its selected owner or mode')
        catalog = os.open(projection, DIRECTORY)
        try:
            observe_writable_projection(catalog, digests)
            catalog_arguments = ['seed-fd', str(scope), str(catalog), digests['generation.manifest']]
            payloads = digests['payloads.manifest']
            wrong = ('0' if payloads[0] != '0' else '1') + payloads[1:]
            invoke([*catalog_arguments, wrong], (scope, catalog), errno.ESTALE)
            invoke([*catalog_arguments, payloads], (scope, catalog))
            features['ordinary_projection_seed'] = True
            observe_writable_projection(catalog, digests)
        finally:
            os.close(catalog)
        invoke(['resume-fd', str(scope)], (scope,))
        features['ordinary_store_resume'] = True
        catalog = os.open(projection, DIRECTORY)
        try:
            observe_writable_projection(catalog, digests)
        finally:
            os.close(catalog)
        features['projection_unchanged'] = True
    finally:
        os.close(scope)
    require(binary_matches(), 'ordinary consumer changed during execution')


def run(arguments):
    writable = arguments.writable_fixture
    features = spec.WRITABLE_FEATURES if writable else spec.FEATURES
    result = {'kind': 'darling-native-image-publication-control', 'nonce': arguments.nonce,
              'status': 'failed', 'actor_uid': arguments.actor_uid, 'actor_gid': arguments.actor_gid,
              'features': {name: None for name in features}, 'commands': [],
              'root_fixture_removed': False, 'all_children_reaped': False, **spec.UNQUALIFIED}
    root, pin = None, None
    try:
        require(os.getresuid() == (0, 0, 0) and os.getresgid() == (0, 0, 0), 'native fixture requires actual root IDs')
        require(sys.flags.isolated and sys.dont_write_bytecode, 'native fixture requires python3 -I -B')
        require(0 < arguments.actor_uid < 4294967295 and 0 < arguments.actor_gid < 4294967295,
                'native fixture requires an ordinary actor')
        require(re.fullmatch('[0-9a-f]{32}', arguments.nonce), 'invalid invocation identity')
        checkout = arguments.checkout
        require(checkout.is_absolute() and checkout.resolve(strict=True) == checkout and
                HERE == checkout / spec.MODULE, 'native fixture is outside its exact checkout')
        sources = source_files(checkout, writable)
        require(spec.source_digest(sources) == arguments.source_digest, 'source changed before native execution')
        result['source_files'] = sources
        root = Path(tempfile.mkdtemp(prefix='darling-image-control-', dir='/root'))
        os.chmod(root, 0o700)
        pin = os.open(root, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        result['fixture_root'] = str(root)
        code = root / 'code'
        code.mkdir(mode=0o700)
        programs = spec.PROGRAMS + ((spec.WRITABLE_AUTHOR,) if writable else ())
        for name in programs:
            path = code / name
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            fd = os.open(checkout / name, READ)
            try:
                raw = read_bounded(fd)
            finally:
                os.close(fd)
            require(spec.digest(raw) == sources[name], 'program changed while copying')
            write_new(path, raw, 0o644)
            require(spec.digest(path.read_bytes()) == sources[name], 'protected program copy differs')
        result['features']['protected_program_copies_match_source'] = True
        if writable:
            fixture = root / 'writable-fixture'
            fixture.mkdir(mode=0o700)
            publication = cli(code / spec.WRITABLE_AUTHOR,
                              ['--work', str(fixture), '--uid', str(arguments.actor_uid),
                               '--gid', str(arguments.actor_gid)], 0, result['commands'], 'protected-writable-publication')
            generation = Path(publication['generation_path'])
            require(generation.parent == fixture / 'generations' and
                    re.fullmatch('generation-[0-9a-f]{32}', generation.name) and
                    publication.get('status') == 'published-unselected' and publication.get('published') is True and
                    publication.get('selected') is False and publication.get('native_root_protection_observed') is True and
                    publication.get('development_untrusted') is False and publication.get('runtime_admitted') is False,
                    'writable fixture lacks an unselected protected publication')
            result['features']['writable_protected_publication'] = True
            projection = root / 'catalog-projection'
            project_writable_catalog(code / spec.PROGRAMS[0], generation, publication, projection)
            run_writable_actor(arguments, projection, publication['metadata_sha256'], result['features'])
            require(source_files(checkout, writable) == sources and
                    all(spec.digest((code / name).read_bytes()) == sources[name] for name in programs),
                    'writable fixture source changed during execution')
            result.update(writable_metadata_sha256=publication['metadata_sha256'],
                          all_children_reaped=True, status='passed')
            return result
        publisher = code / spec.PROGRAMS[0]
        producer = code / spec.PROGRAMS[1]
        stage, policy = stage_fixture(root, 'stage-one', spec.FIRST)
        store = root / 'generations'
        store.mkdir(mode=0o700)
        completed = cli(producer, ['--staging', str(stage), '--declarations', str(policy),
                        '--staging-id', 'a' * 32], 0, result['commands'], 'complete-first')
        require(completed.get('completed') is True and completed.get('status') == 'completed-unadmitted',
                'explicit envelope was not completed')
        before = inventory(stage)
        publisher.chmod(0o664)
        refused = cli(publisher, ['--staging', str(stage), '--store', str(store)], 1,
                      result['commands'], 'refuse-writable-program')
        require(refused.get('published') is False and list(store.iterdir()) == [], 'writable program was not refused')
        publisher.chmod(0o644)
        result['features']['writable_program_refused_before_publication'] = True
        stage.chmod(0o770)
        refused = cli(publisher, ['--staging', str(stage), '--store', str(store)], 1,
                      result['commands'], 'refuse-writable-staging')
        require(refused.get('published') is False and list(store.iterdir()) == [], 'writable staging was not refused')
        stage.chmod(0o700)
        result['features']['writable_staging_ancestor_refused'] = True
        first = cli(publisher, ['--staging', str(stage), '--store', str(store)], 0,
                    result['commands'], 'publish-first')
        generation = Path(first['generation_path'])
        require(generation.parent == store and re.fullmatch('generation-[0-9a-f]{32}', generation.name),
                'publisher returned a different output namespace')
        manifest = json.loads((generation / 'generation.json').read_bytes())
        result['publications'] = [first]
        result['features']['actual_native_root_context'] = first.get('native_context', {}).get('kind') == 'native-root-identity-mapped'
        result['features']['authored_envelope_consumed_by_production_cli'] = completed['image_sha256'] == manifest['input_sha256']
        result['features']['first_generation_published_unselected'] = (first.get('published') is True and
                    first.get('selected') is False and first.get('native_root_protection_observed') is True and
                    first.get('development_untrusted') is False and manifest.get('kind') == 'darling-installed-image-generation')
        expected_entries = sorted((item for group in spec.catalogs().values() for item in group), key=lambda item: item['path'])
        result['features']['explicit_guest_metadata_preserved'] = (manifest['entries'] == expected_entries and
                    manifest['root'] == {'uid': 0, 'gid': 0, 'mode': '0755'})
        observed = inventory(generation)
        result['features']['private_native_projection_without_set_id'] = all(
            row['uid'] == row['gid'] == 0 and row['mode'] == {'directory': 0o700, 'file': 0o600, 'symlink': 0o777}[row['kind']]
            for row in observed.values())
        first_object = observed['tree/bin/task']
        result['features']['fresh_payload_inodes_and_declared_aliases'] = (
            first_object['identity'] == observed['tree/bin/task-alias']['identity'] and first_object['links'] == 2 and
            not {tuple(row['identity']) for row in before.values()} & {tuple(row['identity']) for row in observed.values()})
        result['features']['literal_symlink_preserved'] = observed['tree/link'].get('target') == spec.LINK
        result['features']['input_unchanged_by_publication'] = inventory(stage) == before
        actor = ordinary_actor(arguments.actor_uid, arguments.actor_gid, stage, generation,
                               checkout / spec.PROGRAMS[0], arguments.nonce)
        result['ordinary_actor'] = actor
        result['features']['ordinary_actor_identity_independently_observed'] = actor['child_reaped'] is True
        result['features']['ordinary_actor_denied_source_and_generation'] = (
            set(actor['errors']) == {'source-read', 'source-write', 'generation-read', 'generation-write'} and
            all(value == errno.EACCES for value in actor['errors'].values()))
        ordinary_result = json.loads(actor['production_cli_stdout'])
        result['features']['ordinary_production_cli_refused'] = (actor['production_cli_returncode'] == 2 and
            ordinary_result.get('status') == 'blocked' and ordinary_result.get('published') is False and
            'native UID and GID zero' in ordinary_result.get('reason', ''))
        with (stage / 'tree/bin/task').open('wb') as stream:
            stream.write(b'changed mutable installation source\n')
            stream.flush()
            os.fsync(stream.fileno())
        result['features']['source_mutation_does_not_change_published_generation'] = inventory(generation) == observed
        second_stage, second_policy = stage_fixture(root, 'stage-two', spec.SECOND)
        cli(producer, ['--staging', str(second_stage), '--declarations', str(second_policy),
                      '--staging-id', 'b' * 32], 0, result['commands'], 'complete-second')
        second = cli(publisher, ['--staging', str(second_stage), '--store', str(store)], 0,
                     result['commands'], 'publish-second')
        result['publications'].append(second)
        second_generation = Path(second['generation_path'])
        require(second_generation.parent == store and re.fullmatch('generation-[0-9a-f]{32}', second_generation.name),
                'second output is outside fixed store')
        second_observed = inventory(second_generation)
        result['features']['second_generation_distinct_and_first_retained'] = (
            generation != second_generation and inventory(generation) == observed and
            sorted(path.name for path in store.iterdir()) == sorted([generation.name, second_generation.name]) and
            second_observed['tree/bin/task']['sha256'] == spec.digest(spec.SECOND) and
            not {tuple(row['identity']) for row in observed.values()} & {tuple(row['identity']) for row in second_observed.values()})
        result['features']['published_input_bytes_match'] = all(
            (output / 'input.json').read_bytes() == (source / 'image.json').read_bytes() and
            all((output / 'metadata' / item.name).read_bytes() == item.read_bytes() for item in (source / 'metadata').iterdir())
            for source, output in [(stage, generation), (second_stage, second_generation)])
        second_manifest = json.loads((second_generation / 'generation.json').read_bytes())
        result['features']['all_runtime_qualification_fields_remain_false'] = all(
            value.get(key) is False for value in (completed, first, manifest, second, second_manifest, ordinary_result)
            for key in spec.UNQUALIFIED)
        require(all(spec.digest((code / name).read_bytes()) == sources[name] for name in spec.PROGRAMS),
                'protected program copy changed during native execution')
        require(source_files(checkout) == sources, 'source changed during native execution')
        result['all_children_reaped'] = True
        result['status'] = 'passed' if all(value is True for value in result['features'].values()) else 'failed'
    except BaseException as error:
        result['error'] = type(error).__name__ + ': ' + str(error)
    finally:
        if root is not None and pin is not None:
            try:
                cleanup_owned(root, pin)
                result['root_fixture_removed'] = True
            except BaseException as error:
                result['cleanup_error'] = type(error).__name__ + ': ' + str(error)
                result['status'] = 'failed'
            os.close(pin)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkout', type=Path, required=True)
    parser.add_argument('--actor-uid', type=int, required=True)
    parser.add_argument('--actor-gid', type=int, required=True)
    parser.add_argument('--nonce', required=True)
    parser.add_argument('--source-digest', required=True)
    parser.add_argument('--writable-fixture', action='store_true')
    parser.add_argument('--consumer', type=Path)
    parser.add_argument('--consumer-sha256')
    parser.add_argument('--aperture', type=Path)
    result = run(parser.parse_args())
    print(json.dumps(result, sort_keys=True))
    return 0 if result['status'] == 'passed' and result['root_fixture_removed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
