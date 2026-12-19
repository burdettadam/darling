#!/usr/bin/env python3
"""Run the fixed native managed-volume identity discriminator on its approved runner."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import signal
import stat
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
REPOSITORY = 'burdettadam/darling'
REF = 'refs/heads/test/sudo-managed-volume-backend'
WORKFLOW = 'Native managed volume identity'
WORKFLOW_PATH = '.github/workflows/managed-volume-backend.yaml'
MODULE_PATH = 'tools/upstream-sudo/managed-volume-backend'
SOURCE_FILES = tuple(MODULE_PATH + '/' + name for name in
                     ('run.py', 'probe.c', 'tests.py', 'README.md')) + (WORKFLOW_PATH, '.gitmodules')
MAX_LOG = 8 * 1024 ** 2
MAX_RECORDS = 512
LOWER = b'Darling managed-volume lower payload.\n'
CHANGED = b'Darling managed-volume changed payload.\n'
LEAF = b'Darling managed-volume directory leaf.\n'
CREATED = b'Darling managed-volume created file.\n'
ORPHAN = b'Darling managed-volume orphan before.\n'
ORPHAN_CHANGED = b'Darling managed-volume orphan changed.\n'
REUSED = b'Darling managed-volume reused name.\n'
SYMLINK = b'source'
OPTIONS = ',index=on,nfs_export=on,uuid=on,metacopy=off,redirect_dir=on,xino=on'
DEFAULT_PROFILE = 'indexed-export'
PROFILES = {
    DEFAULT_PROFILE: {'ref': REF, 'workflow': WORKFLOW, 'workflow_path': WORKFLOW_PATH,
                      'options': OPTIONS, 'handle_flags': 4096},
    'indexed-fid': {'ref': 'refs/heads/test/sudo-generation-fid',
                    'workflow': 'Native image generation and identity',
                    'workflow_path': '.github/workflows/native-generation-fid.yaml',
                    'options': ',index=on,nfs_export=off,uuid=on,metacopy=off,redirect_dir=on,xino=on',
                    'handle_flags': 4096 | 512},
}
INITIAL = tuple(('initial', name) for name in
                ('source', 'alias', 'directory', 'leaf', 'symlink', 'orphan', 'held-before-copy'))
FIRST = (
    ('copied', 'source'), ('copied', 'alias'), ('copied', 'held-before-copy'), ('copied', 'held-after-copy'),
    ('renamed', 'source'), ('renamed', 'renamed'), ('renamed', 'old-alias'),
    ('directory-copied', 'directory'), ('directory-copied', 'created'),
    ('directory-renamed', 'directory'), ('directory-renamed', 'leaf'), ('directory-renamed', 'created'),
    ('directory-renamed', 'old-directory'), ('symlink-renamed', 'symlink'), ('symlink-renamed', 'old-symlink'),
    ('orphan-copied', 'orphan'), ('orphan-copied', 'held'), ('orphan-unlinked', 'name'),
    ('orphan-unlinked', 'held'), ('name-reused', 'name'), ('name-reused', 'held-old'))
SECOND = tuple(('remounted', name) for name in
               ('source', 'renamed', 'old-alias', 'directory', 'leaf', 'created',
                'old-directory', 'symlink', 'old-symlink', 'orphan'))
OPTIONAL_HANDLES = {('orphan-unlinked', 'held'), ('name-reused', 'held-old')}
MISSING_NAMES = {('renamed', 'old-alias'), ('directory-renamed', 'old-directory'),
                 ('symlink-renamed', 'old-symlink'), ('orphan-unlinked', 'name'),
                 ('remounted', 'old-alias'), ('remounted', 'old-directory'), ('remounted', 'old-symlink')}
FEATURE_NAMES = (
    'initial_distinct_object_handles', 'all_created_objects_have_distinct_handles', 'initial_regular_alias_handles',
    'regular_handles_survive_copy_up', 'regular_alias_data_after_copy_up',
    'pre_copy_read_descriptor_data_coherent', 'renamed_regular_alias_handles',
    'renamed_regular_alias_data', 'directory_handle_survives_copy_up_and_rename',
    'lower_leaf_handle_survives_directory_rename', 'created_handle_survives_directory_rename',
    'directory_contents_preserved', 'symlink_handle_survives_rename', 'symlink_target_preserved',
    'orphan_handle_survives_copy_up', 'orphan_data_after_copy_up', 'held_unlinked_object_preserved',
    'replacement_name_has_distinct_handle', 'replacement_name_and_old_descriptor_data_distinct',
    'required_handles_preserved_across_remount', 'contents_preserved_across_remount',
    'native_modes_and_owners_preserved_across_remount', 'native_object_metadata_matches_fixed_operations',
    'no_regular_copy_up_during_initial_handle_capture', 'stopped_upper_regular_aliases_coherent',
    'stopped_upper_copy_up_objects_distinct_from_lower', 'stopped_upper_contents_preserved_across_remount')
UNQUALIFIED = {name: False for name in (
    'guest_execution_qualified', 'guest_root_authority_qualified',
    'ownership_projection_qualified', 'filesystem_replacement_qualified',
    'persistent_ownership_policy_qualified', 'package_lifecycle_qualified',
    'general_security_sandbox_qualified', 'installed_generation_qualified',
    'native_backing_authority_qualified')}


class Unavailable(ValueError):
    """A required execution prerequisite is unavailable, before measurement."""


def profile_spec(profile):
    if not isinstance(profile, str) or profile not in PROFILES:
        raise ValueError('Choose one of the two fixed native observation profiles')
    return PROFILES[profile]


def source_files(profile=DEFAULT_PROFILE):
    return SOURCE_FILES[:-2] + (profile_spec(profile)['workflow_path'], '.gitmodules')


def digest(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 ** 2), b''):
            value.update(block)
    return value.hexdigest()


def write_new(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write('\n')


def canonical(path):
    if not path.is_absolute() or path.resolve(strict=True) != path:
        raise ValueError('A canonical absolute path is required')
    return path


def identity(path):
    value = path.stat()
    return [value.st_dev, value.st_ino]


def ordinary_environment():
    return {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'LANG': 'C', 'HOME': str(Path.home())}


def command(argv, output, timeout, *, stderr=None):
    with ExitStack() as stack:
        stream = stack.enter_context(output.open('xb'))
        error_stream = stack.enter_context(stderr.open('xb')) if stderr is not None else subprocess.STDOUT
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stream, stderr=error_stream,
                                   env=ordinary_environment(), start_new_session=True, close_fds=True)
        try:
            status = process.wait(timeout=timeout)
        except BaseException:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass  # The fixed root-owned timeout independently bounds the privileged child.
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
            raise
    if output.stat().st_size > MAX_LOG or (stderr is not None and stderr.stat().st_size > MAX_LOG):
        raise ValueError('Fixed command output exceeds its bound')
    result = {'command': argv, 'status': status, 'timeout_seconds': timeout,
              'log': output.name, 'log_sha256': digest(output)}
    if stderr is not None:
        result.update(stderr=stderr.name, stderr_sha256=digest(stderr))
    return result


def source_identity(checkout, expected, profile=DEFAULT_PROFILE):
    bound_files = source_files(profile)
    canonical(checkout)
    if HERE != checkout / MODULE_PATH:
        raise ValueError('The probe must be in the matching candidate checkout')
    if not re.fullmatch('[0-9a-f]{40}', expected):
        raise ValueError('An exact source candidate is required')
    head = subprocess.check_output(['/usr/bin/git', '-C', str(checkout), 'rev-parse', 'HEAD'],
                                   text=True, timeout=10).strip()
    if head != expected:
        raise ValueError('The checkout is not the exact requested source candidate')
    files = {}
    for relative in bound_files:
        path = checkout / relative
        if not stat.S_ISREG(path.lstat().st_mode):
            raise ValueError('A bound source is not a regular file: ' + relative)
        committed = subprocess.check_output(['/usr/bin/git', '-C', str(checkout),
                                             'show', expected + ':' + relative], timeout=10)
        current = path.read_bytes()
        if current != committed:
            raise ValueError('A bound source differs from its committed bytes: ' + relative)
        files[relative] = hashlib.sha256(current).hexdigest()
    return {'commit': head, 'files': files, 'profile': profile,
            'recipe': 'The fixed configuration in this exact native probe; not the production launcher recipe'}


def unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError('Duplicate receipt key: ' + key)
        value[key] = item
    return value


def invalid_constant(value):
    raise ValueError('Non-JSON numeric constant: ' + value)


def context(environment, work, profile=DEFAULT_PROFILE):
    selected = profile_spec(profile)
    if (os.getuid() <= 0 or os.getgid() <= 0 or
            len(set(os.getresuid())) != 1 or len(set(os.getresgid())) != 1 or
            platform.machine() != 'x86_64' or environment.get('GITHUB_ACTIONS') != 'true' or
            environment.get('RUNNER_ENVIRONMENT') != 'github-hosted' or
            environment.get('GITHUB_REPOSITORY') != REPOSITORY or environment.get('GITHUB_REF') != selected['ref'] or
            environment.get('GITHUB_WORKFLOW') != selected['workflow']):
        raise Unavailable('Use the ordinary approved public hosted fork experiment')
    release = dict(line.split('=', 1) for line in Path('/etc/os-release').read_text().splitlines()
                   if '=' in line and not line.startswith('#'))
    if release.get('ID', '').strip('"') != 'ubuntu' or release.get('VERSION_ID', '').strip('"') != '26.04':
        raise Unavailable('This observation is scoped to the standard Ubuntu 26.04 runner')
    sha = environment.get('GITHUB_SHA', '')
    run_id, attempt = environment.get('GITHUB_RUN_ID', ''), environment.get('GITHUB_RUN_ATTEMPT', '')
    if (not re.fullmatch('[0-9a-f]{40}', sha) or not re.fullmatch('[1-9][0-9]*', run_id) or
            not re.fullmatch('[1-9][0-9]*', attempt)):
        raise ValueError('Exact source and run-attempt identities are required')
    if environment.get('GITHUB_WORKFLOW_REF') != REPOSITORY + '/' + selected['workflow_path'] + '@' + selected['ref']:
        raise ValueError('The fixed experimental workflow identity differs')
    if environment.get('GITHUB_EVENT_NAME') not in ('push', 'workflow_dispatch'):
        raise ValueError('Use the fixed public branch event')
    event_path = Path(environment['GITHUB_EVENT_PATH'])
    if not stat.S_ISREG(event_path.lstat().st_mode) or event_path.stat().st_size > MAX_LOG:
        raise ValueError('The workflow event must be a bounded regular file')
    event = json.loads(event_path.read_text(), object_pairs_hook=unique_object, parse_constant=invalid_constant)
    repository = event.get('repository', {}) if isinstance(event, dict) else None
    if not isinstance(repository, dict) or repository.get('full_name') != REPOSITORY or repository.get('private') is not False:
        raise ValueError('A public fork event is required')
    temporary = canonical(Path(environment['RUNNER_TEMP']))
    if (work != temporary / ('managed-volume-backend-' + run_id + '-' + attempt) or
            os.path.lexists(work)):
        raise ValueError('Use the fresh fixed run-attempt directory under canonical RUNNER_TEMP')
    if len(str(work)) >= 3800 or not str(work).isascii() or re.search(r'[\s,:\\\x00-\x1f\x7f]', str(work)):
        raise ValueError('The fixed work path cannot be represented by the native mount recipe')
    checkout = Path(environment['GITHUB_WORKSPACE'])
    return {'checkout': str(checkout), 'source_sha': sha, 'run_id': run_id + ':' + attempt,
            'repository': REPOSITORY, 'ref': selected['ref'], 'workflow': selected['workflow'], 'profile': profile,
            'event_name': environment['GITHUB_EVENT_NAME'], 'event_sha256': digest(event_path),
            'native_uid': os.getuid(), 'native_gid': os.getgid(), 'runner_os': 'ubuntu-26.04',
            'source_identity': source_identity(checkout, sha, profile)}


def tool(path, *, system=True):
    resolved = path.resolve(strict=True)
    value = resolved.lstat()
    if (not path.is_absolute() or not stat.S_ISREG(value.st_mode) or value.st_size > 128 * 1024 ** 2 or
            (system and (value.st_uid != 0 or stat.S_IMODE(value.st_mode) & 0o022 or
                         not str(resolved).startswith(('/usr/', '/lib/', '/lib64/', '/bin/'))))):
        raise ValueError('Unexpected native tool object: ' + str(path))
    return {'path': str(path), 'resolved': str(resolved), 'dev': value.st_dev, 'ino': value.st_ino,
            'uid': value.st_uid, 'gid': value.st_gid, 'mode': stat.S_IMODE(value.st_mode),
            'size': value.st_size, 'mtime_ns': value.st_mtime_ns, 'sha256': digest(resolved), 'system': system}


def libraries(text):
    result = []
    for line in text.splitlines():
        words = line.split()
        if not words:
            continue
        if words[0].startswith('linux-vdso'):
            continue
        if 'not found' in line:
            raise Unavailable('A native loader dependency is missing')
        path = words[2] if len(words) == 4 and words[1] == '=>' else words[0] if len(words) == 2 else ''
        if not path.startswith('/') or not re.fullmatch(r'\(0x[0-9a-fA-F]+\)', words[-1]) or path in result:
            raise ValueError('Unexpected or duplicate native loader dependency')
        result.append(path)
    if not result or len(result) > 32:
        raise Unavailable('The native loader closure is absent or too large')
    return [Path(path) for path in result]


def outer_snapshot(work, phase):
    mounts = Path('/proc/self/mountinfo').read_bytes()
    if len(mounts) > 4 * 1024 ** 2:
        raise ValueError('The outer mount inventory exceeds its bound')
    with (work / ('outer-mounts-' + phase + '.txt')).open('xb') as stream:
        stream.write(mounts)
    return {'mounts_sha256': hashlib.sha256(mounts).hexdigest(),
            'mount_namespace': identity(Path('/proc/self/ns/mnt')),
            'pid_namespace': identity(Path('/proc/self/ns/pid')),
            'user_namespace': identity(Path('/proc/self/ns/user')),
            'usr': identity(Path('/usr')), 'etc': identity(Path('/etc')),
            'package_database': identity(Path('/var/lib/dpkg')),
            'package_status_sha256': digest(Path('/var/lib/dpkg/status'))}


def native_records(path):
    if not stat.S_ISREG(path.lstat().st_mode) or path.stat().st_size > MAX_LOG:
        raise ValueError('Native log must be a bounded regular file')
    text = path.read_text()
    if not text.endswith('\n'):
        raise ValueError('The native log is incomplete')
    values = [json.loads(line, object_pairs_hook=unique_object, parse_constant=invalid_constant) for line in text.splitlines()]
    if not values or len(values) > MAX_RECORDS or any(not isinstance(value, dict) for value in values):
        raise ValueError('Unexpected native receipt count or type')
    return values


def integer(value, *, minimum=0, maximum=None):
    return type(value) is int and value >= minimum and (maximum is None or value <= maximum)


def pair(value):
    return isinstance(value, list) and len(value) == 2 and all(integer(item, minimum=1) for item in value)


def handle(value, profile=DEFAULT_PROFILE):
    flags = profile_spec(profile)['handle_flags']
    required = {'errno', 'flags', 'type', 'bytes', 'reported_bytes', 'hex', 'mount_id',
                'requested_bytes', 'abi_max_handle_bytes'}
    if (not isinstance(value, dict) or set(value) != required or
            not integer(value['errno'], maximum=4095) or value['flags'] != flags or
            type(value['flags']) is not int or type(value['type']) is not int or
            not -(2 ** 31) <= value['type'] < 2 ** 31 or
            not integer(value['bytes'], maximum=256) or
            not integer(value['reported_bytes'], maximum=2 ** 32 - 1) or
            not integer(value['requested_bytes'], minimum=1, maximum=256) or
            not integer(value['abi_max_handle_bytes'], minimum=1, maximum=2 ** 32 - 1) or
            not integer(value['mount_id']) or not isinstance(value['hex'], str) or
            not re.fullmatch(r'(?:[0-9a-f]{2}){0,256}', value['hex'])):
        raise ValueError('Malformed or unbounded opaque native handle')
    if value['requested_bytes'] != min(value['abi_max_handle_bytes'], 256):
        raise ValueError('The handle observer request differs from its bounded native ABI maximum')
    if value['errno']:
        if value['type'] != 0 or value['bytes'] != 0 or value['hex']:
            raise ValueError('Failed handle capture cannot carry a successful identity')
        return None
    if (not value['bytes'] or value['bytes'] > value['requested_bytes'] or value['bytes'] != value['reported_bytes'] or
            len(value['hex']) != 2 * value['bytes'] or not value['mount_id']):
        raise ValueError('Successful handle capture lacks complete opaque bytes')
    return (value['type'], value['bytes'], value['hex'])


def entry(value, *, require_handle=False, profile=DEFAULT_PROFILE):
    if not isinstance(value, dict):
        raise ValueError('A native entry must be an object')
    path = value.get('path')
    if (not isinstance(path, str) or len(path) >= 1024 or path.startswith('/') or
            (path and any(part in ('', '.', '..') for part in path.split('/'))) or
            not integer(value.get('errno'), maximum=4095)):
        raise ValueError('Malformed native path or errno')
    if value['errno']:
        if value['errno'] != 2 or set(value) != {'path', 'errno'}:
            raise ValueError('Only exact ENOENT describes an absent observed name')
        return value
    required = {'path', 'errno', 'dev', 'ino', 'uid', 'gid', 'mode', 'nlink', 'rdev',
                'size', 'mtime_ns', 'ctime_ns', 'kind', 'data_hex'}
    if require_handle:
        required.update(('handle', 'before_handle'))
    if set(value) != required:
        raise ValueError('Native entry fields are incomplete or unexpected')
    for field in ('dev', 'ino', 'uid', 'gid', 'mode', 'nlink', 'rdev', 'size', 'mtime_ns', 'ctime_ns'):
        if not integer(value[field]):
            raise ValueError('Malformed native metadata field: ' + field)
    if not value['ino'] or value['mode'] > 0o7777 or value['kind'] not in (
            'regular', 'directory', 'character', 'symlink', 'block', 'fifo', 'other'):
        raise ValueError('Malformed native inode, mode or kind')
    data = value['data_hex']
    if (not isinstance(data, str) or not re.fullmatch(r'(?:[0-9a-f]{2}){0,512}', data) or
            (value['kind'] not in ('regular', 'symlink') and data)):
        raise ValueError('Native bytes are missing or unbounded')
    # A held lower descriptor can read old bytes while metadata describes the
    # copied-up object. Preserve that observation; feature checks decide whether
    # its bytes and reported size are coherent, rather than discarding it here.
    if require_handle:
        handle(value['handle'], profile)
        before = value['before_handle']
        fields = {'kind', 'dev', 'ino', 'uid', 'gid', 'mode', 'nlink', 'rdev', 'size', 'mtime_ns', 'ctime_ns'}
        if (not isinstance(before, dict) or set(before) != fields or
                any(not integer(before[field]) for field in fields - {'kind'}) or
                not before['ino'] or before['mode'] > 0o7777 or before['kind'] not in (
                    'regular', 'directory', 'character', 'symlink', 'block', 'fifo', 'other')):
            raise ValueError('The metadata before handle encoding is missing or malformed')
    return value


def entries(record):
    items = record.get('entries')
    if not isinstance(items, list) or not 1 <= len(items) <= 128:
        raise ValueError('A bounded complete backing inventory is required')
    result = {}
    for item in items:
        item = entry(item)
        if item['path'] in result or item['errno']:
            raise ValueError('Backing inventory has duplicate or absent entries')
        result[item['path']] = item
    return result


def observed_overlay_options(super_options):
    """Keep omitted kernel options unknown, independently of the requested profile."""
    parts = super_options.split(',')
    observed = {}
    for name in ('index', 'nfs_export', 'uuid', 'metacopy', 'redirect_dir', 'xino'):
        values = [part.split('=', 1)[1] for part in parts if part.startswith(name + '=')]
        if len(values) > 1:
            raise ValueError('Duplicated observed mount option: ' + name)
        observed[name] = values[0] if values else None
    if observed['index'] not in (None, 'on', 'off'):
        raise ValueError('Invalid observed overlay index option')
    return observed


def mount_info(record):
    line = record.get('mountinfo')
    if not isinstance(line, str) or len(line) >= 65536 or not line.endswith('\n') or line.count('\n') != 1:
        raise ValueError('One complete actual mountinfo record is required')
    left, separator, right = line.rstrip('\n').partition(' - ')
    before, after = left.split(), right.split()
    if not separator or len(before) < 6 or len(after) != 3:
        raise ValueError('Malformed actual mountinfo record')
    if not integer(record.get('mount_id'), minimum=1) or before[0] != str(record['mount_id']):
        raise ValueError('The held descriptor mount ID differs from its mount record')
    def decode(value):
        if re.search(r'\\(?![0-7]{3})', value):
            raise ValueError('Malformed mountinfo escape')
        return re.sub(r'\\([0-7]{3})', lambda match: chr(int(match[1], 8)), value)
    fsid = record.get('filesystem_id')
    if (not integer(record.get('filesystem_magic')) or not pair(record.get('object')) or
            not isinstance(fsid, list) or len(fsid) != 2 or
            not all(type(part) is int and -(2 ** 31) <= part < 2 ** 31 for part in fsid)):
        raise ValueError('Mounted filesystem observations are incomplete')
    result = {'mount_id': record['mount_id'], 'parent_mount_id': before[1], 'device': before[2],
              'root': decode(before[3]), 'mount_point': decode(before[4]), 'mount_options': decode(before[5]),
              'optional_fields': before[6:], 'filesystem_type': decode(after[0]),
              'mount_source': decode(after[1]), 'super_options': decode(after[2]),
              'filesystem_magic': record['filesystem_magic'], 'filesystem_id': fsid,
              'object': record['object']}
    result['observed_options'] = observed_overlay_options(result['super_options'])
    return result


def object_identity(item):
    return [item['dev'], item['ino']]


def regular(item, data):
    return (item.get('errno') == 0 and item.get('kind') == 'regular' and
            item.get('data_hex') == data.hex() and item.get('size') == len(data))


def signature(record):
    event = record.get('event')
    if event == 'object-observation':
        return event, record.get('phase'), record.get('object')
    if event == 'mount-observation':
        return event, record.get('label')
    if event == 'backing-snapshot':
        return event, record.get('phase')
    if event in ('mount-attempt', 'unmount', 'actor'):
        return event, record.get('cycle')
    return (event,)


EXPECTED_ORDER = (
    [('mount-observation', name) for name in ('lower', 'upper', 'work', 'merged')] +
    [('backing-snapshot', 'lower-before'), ('backing-snapshot', 'upper-before'),
     ('lower-bind',), ('mount-observation', 'lower-readonly'),
     ('mount-attempt', 1), ('mount-observation', 'overlay-1')] +
    [('object-observation', *item) for item in INITIAL] +
    [('backing-snapshot', 'upper-after-handles'), ('actor', 1)] +
    [('object-observation', *item) for item in FIRST] +
    [('unmount', 1), ('backing-snapshot', 'lower-after-write'), ('backing-snapshot', 'upper-after-write'),
     ('mount-attempt', 2), ('mount-observation', 'overlay-2'), ('actor', 2)] +
    [('object-observation', *item) for item in SECOND] +
    [('unmount', 2), ('backing-snapshot', 'lower-after-remount'), ('backing-snapshot', 'upper-after-remount'),
     ('lower-unmount',), ('supervisor',)])


def native_command(root, recorded):
    profile = recorded.get('profile', DEFAULT_PROFILE)
    profile_spec(profile)
    command = ['/usr/bin/sudo', '-n', '--', '/usr/bin/timeout', '-s', 'KILL', '80',
            str(root.parent / 'managed-volume-probe'), str(root),
            str(recorded['native_uid']), str(recorded['native_gid'])]
    return command if profile == DEFAULT_PROFILE else command + ['--profile', profile]


def verify_native(records, event, recorded, pin, outer, root):
    profile = recorded.get('profile', DEFAULT_PROFILE)
    selected = profile_spec(profile)
    if [signature(record) for record in records] != EXPECTED_ORDER:
        raise ValueError('Missing, duplicate or out-of-order native observations')
    supervisor = records[-1]
    if (type(event.get('status')) is not int or event['status'] != 0 or
            event.get('command') != native_command(root, recorded) or event.get('timeout_seconds') != 90 or
            event.get('log') != 'native.jsonl' or event.get('stderr') != 'native.stderr' or
            supervisor.get('status') != 'completed' or supervisor.get('child_stage') != 11 or
            supervisor.get('child_errno') != 0 or supervisor.get('init_inner_pid') != 1 or
            not integer(supervisor.get('init_host_pid'), minimum=2) or supervisor.get('root') != pin):
        raise ValueError('The native supervisor did not complete the exact fixed protocol')
    for field in ('child_started', 'namespace_boundaries_observed', 'init_alive_before_teardown',
                  'init_terminal_observed', 'init_reaped', 'init_killed_by_sigkill', 'no_children',
                  'outer_mounts_unchanged', 'cleanup_observed'):
        if supervisor.get(field) is not True:
            raise ValueError('Missing native lifetime/cleanup evidence: ' + field)
    wait_status = supervisor.get('init_wait_status')
    if (supervisor.get('teardown_signal') != int(signal.SIGKILL) or
            not integer(supervisor.get('removed_objects'), minimum=1) or
            not integer(wait_status) or not os.WIFSIGNALED(wait_status) or os.WTERMSIG(wait_status) != signal.SIGKILL):
        raise ValueError('Required observed SIGKILL teardown and cleanup are absent')
    for field in ('mount_namespace', 'pid_namespace', 'user_namespace'):
        value = supervisor.get(field)
        if not pair(value) or (field == 'user_namespace') != (value == outer[field]):
            raise ValueError('Namespace identities differ from the fixed isolation scope')
    mounts = {record['label']: mount_info(record) for record in records if record['event'] == 'mount-observation'}
    if mounts['upper']['device'] != mounts['work']['device']:
        raise ValueError('Upper and work are on different backing devices')
    readonly = mounts['lower-readonly']
    if (readonly['object'] != mounts['lower']['object'] or
            readonly['mount_id'] == mounts['lower']['mount_id'] or
            readonly['mount_point'] != str(root / 'lower-ro') or
            'ro' not in readonly['mount_options'].split(',') or 'rw' in readonly['mount_options'].split(',') or
            readonly['filesystem_magic'] != mounts['lower']['filesystem_magic']):
        raise ValueError('The retained read-only lower clone was not independently observed')
    bind = next(record for record in records if record['event'] == 'lower-bind')
    procfd = r'/proc/self/fd/(?:[3-9]|[1-9][0-9]+)'
    if (not isinstance(bind.get('source'), str) or not re.fullmatch(procfd, bind['source']) or
            not isinstance(bind.get('target'), str) or not re.fullmatch(procfd, bind['target']) or
            bind.get('bind_flags') != 4096 or bind.get('remount_flags') != 4129 or
            type(bind.get('bind_errno')) is not int or bind['bind_errno'] != 0 or
            type(bind.get('remount_errno')) is not int or bind['remount_errno'] != 0 or
            bind.get('retained_lower_identity') != mounts['lower']['object']):
        raise ValueError('The exact retained lower bind/remount did not succeed')
    requests = []
    for cycle in (1, 2):
        mounting = next(record for record in records if record['event'] == 'mount-attempt' and record['cycle'] == cycle)
        attempts = mounting.get('attempts')
        if (mounting.get('profile', DEFAULT_PROFILE) != profile or
                mounting.get('source') != 'overlay' or mounting.get('type') != 'overlay' or
                type(mounting.get('flags')) is not int or mounting['flags'] != 0 or
                not isinstance(mounting.get('target'), str) or not re.fullmatch(procfd, mounting['target']) or
                not isinstance(attempts, list) or len(attempts) != 1):
            raise ValueError('The fixed single-attempt overlay request differs')
        attempt = attempts[0]
        pattern = 'lowerdir=' + procfd + ',upperdir=' + procfd + ',workdir=' + procfd
        if (not isinstance(attempt, dict) or set(attempt) != {'options', 'errno'} or not isinstance(attempt.get('options'), str) or
                not re.fullmatch(pattern + re.escape(selected['options']), attempt['options']) or
                type(attempt.get('errno')) is not int or attempt['errno'] != 0):
            raise ValueError('Required indexed overlay options were not accepted exactly')
        for field, label in (('lower_object', 'lower'), ('upper_object', 'upper'),
                             ('work_object', 'work'), ('target_object', 'merged')):
            if mounting.get(field) != mounts[label]['object']:
                raise ValueError('A mounted layer differs from its retained backing object: ' + field)
        requests.append((attempt['options'], mounting['target']))
        observed = mounts['overlay-' + str(cycle)]
        if (observed['filesystem_type'] != 'overlay' or observed['mount_source'] != 'overlay' or
                observed['mount_point'] != str(root / 'merged') or observed['filesystem_magic'] != 0x794c7630 or
                observed['mount_id'] == mounts['merged']['mount_id'] or
                any(field.startswith(('shared:', 'master:', 'propagate_from:')) for field in observed['optional_fields'])):
            raise ValueError('The private mounted overlay was not independently observed')
        for option in selected['options'].lstrip(',').split(','):
            key, expected = option.split('=', 1)
            if observed['observed_options'][key] not in (None, expected):
                raise ValueError('An observed mount option contradicts the required request: ' + key)
        unmount = next(record for record in records if record['event'] == 'unmount' and record['cycle'] == cycle)
        if type(unmount.get('errno')) is not int or unmount['errno'] != 0 or unmount.get('flags') != 8:
            raise ValueError('An intended non-lazy no-follow unmount failed')
        actor = next(record for record in records if record['event'] == 'actor' and record['cycle'] == cycle)
        if (actor.get('uids') != [recorded['native_uid']] * 4 or actor.get('gids') != [recorded['native_gid']] * 4 or
                type(actor.get('groups')) is not int or actor['groups'] != 0 or
                actor.get('no_new_privs') != 1 or actor.get('death_signal') != int(signal.SIGKILL) or
                type(actor.get('errno')) is not int or actor['errno'] != 0 or
                type(actor.get('protocol_errno')) is not int or actor['protocol_errno'] != 0 or
                type(actor.get('wait_status')) is not int or actor['wait_status'] != 0 or
                not integer(actor.get('inner_pid'), minimum=2) or not integer(actor.get('host_pid'), minimum=2) or
                actor.get('parent_host_pid') != supervisor['init_host_pid'] or
                actor.get('observation_count') != (28 if cycle == 1 else 10) or
                actor.get('raw_lower_errno') != 13 or actor.get('readonly_lower_errno') != 13):
            raise ValueError('The ordinary actor identity, denial controls or complete observations are absent')
        for field in ('drop_observed_before_open', 'terminal_observed', 'reaped', 'capabilities_zero'):
            if actor.get(field) is not True:
                raise ValueError('Actor lifetime/credential evidence is missing: ' + field)
        for field in ('write_completed', 'rename_completed', 'directory_completed', 'symlink_completed',
                      'unlink_reuse_completed', 'initial_handshake_observed', 'upper_observed_before_write'):
            if actor.get(field) is not (cycle == 1):
                raise ValueError('The intended first-cycle operation/handshake did not complete: ' + field)
        if actor.get('remount_observed') is not (cycle == 2):
            raise ValueError('The intended ordinary remount observation is absent')
    if requests[0] != requests[1]:
        raise ValueError('The remount changed the retained layer/target descriptor recipe')
    lower_unmount = records[-2]
    if lower_unmount.get('flags') != 8 or type(lower_unmount.get('errno')) is not int or lower_unmount['errno'] != 0:
        raise ValueError('The read-only lower clone was not normally unmounted')

    snapshots = {record['phase']: entries(record) for record in records if record['event'] == 'backing-snapshot'}
    lower = snapshots['lower-before']
    if set(lower) != {'', 'links', 'links/source', 'links/alias', 'links/directory',
                      'links/directory/leaf', 'links/symlink', 'links/orphan'}:
        raise ValueError('The initial lower inventory differs from the fixed fixture')
    for name, mode in (('', 0o700), ('links', 0o777), ('links/directory', 0o777)):
        item = lower[name]
        if (item['kind'], item['uid'], item['gid'], item['mode']) != ('directory', 0, 0, mode):
            raise ValueError('The protected lower directory arrangement differs')
    for name, data, mode, links in (('source', LOWER, 0o666, 2), ('alias', LOWER, 0o666, 2),
                                   ('directory/leaf', LEAF, 0o444, 1), ('orphan', ORPHAN, 0o666, 1)):
        item = lower['links/' + name]
        if not regular(item, data) or (item['uid'], item['gid'], item['mode'], item['nlink']) != (0, 0, mode, links):
            raise ValueError('The fixed inert lower payload differs: ' + name)
    symlink = lower['links/symlink']
    if (symlink['kind'], symlink['uid'], symlink['gid'], symlink['mode'], symlink['data_hex'], symlink['size']) != (
            'symlink', 0, 0, 0o777, SYMLINK.hex(), len(SYMLINK)):
        raise ValueError('The fixed lower symlink differs')
    if object_identity(lower['links/source']) != object_identity(lower['links/alias']):
        raise ValueError('The lower aliases were not constructed as hard links')
    if object_identity(lower['']) != mounts['lower']['object'] or lower != snapshots['lower-after-write'] or lower != snapshots['lower-after-remount']:
        raise ValueError('The retained lower identity, bytes, targets or non-atime metadata changed')
    upper = snapshots['upper-before']
    if (set(upper) != {''} or (upper['']['kind'], upper['']['uid'], upper['']['gid'], upper['']['mode']) !=
            ('directory', recorded['native_uid'], recorded['native_gid'], 0o700) or
            object_identity(upper['']) != mounts['upper']['object']):
        raise ValueError('The initial upper was not the empty, ordinary-owned retained directory')
    for record in records:
        if record['event'] == 'backing-snapshot':
            label = 'lower' if record['phase'].startswith('lower-') else 'upper'
            if record.get('mount_id') != mounts[label]['mount_id'] or object_identity(snapshots[record['phase']]['']) != mounts[label]['object']:
                raise ValueError('A backing snapshot is not on its retained native layer')

    observations = {}
    keys = {}
    unavailable = []
    for record in records:
        if record['event'] != 'object-observation':
            continue
        name = (record['phase'], record['object'])
        value = entry(record.get('entry'), require_handle=name not in MISSING_NAMES, profile=profile)
        if value['path'] != record['object'] or (value['errno'] == 2) != (name in MISSING_NAMES):
            raise ValueError('An expected present/absent object observation differs')
        observations[name] = value
        if value['errno']:
            continue
        key = handle(value['handle'], profile)
        keys[name] = key
        cycle = 2 if name[0] == 'remounted' else 1
        if key is not None and value['handle']['mount_id'] != mounts['overlay-' + str(cycle)]['mount_id']:
            raise ValueError('An opaque handle was captured from a different live mount')
        if key is None and name not in OPTIONAL_HANDLES:
            unavailable.append({'phase': name[0], 'object': name[1], 'handle': value['handle']})
    def obj(phase, name):
        return observations[(phase, name)]
    def equal(*names):
        values = [keys[name] for name in names]
        return None if any(value is None for value in values) else all(value == values[0] for value in values[1:])
    def different(*names):
        values = [keys[name] for name in names]
        return None if any(value is None for value in values) else len(set(values)) == len(values)
    def all_results(values):
        values = list(values)
        return False if any(value is False for value in values) else None if any(value is None for value in values) else True
    for name, data, kind in (('source', LOWER, 'regular'), ('alias', LOWER, 'regular'), ('leaf', LEAF, 'regular'),
                             ('orphan', ORPHAN, 'regular'), ('held-before-copy', LOWER, 'regular'),
                             ('symlink', SYMLINK, 'symlink')):
        value = obj('initial', name)
        if value['kind'] != kind or value['data_hex'] != data.hex() or value['size'] != len(data):
            raise ValueError('The initial observed object did not contain its fixed data: ' + name)
    if obj('initial', 'directory')['kind'] != 'directory':
        raise ValueError('The initial observed directory has the wrong type')
    features = {
        'initial_distinct_object_handles': different(*(('initial', name) for name in ('source', 'directory', 'leaf', 'symlink', 'orphan'))),
        'all_created_objects_have_distinct_handles': different(
            *(('initial', name) for name in ('source', 'directory', 'leaf', 'symlink', 'orphan')),
            ('directory-copied', 'created'), ('name-reused', 'name')),
        'initial_regular_alias_handles': equal(('initial', 'source'), ('initial', 'alias'), ('initial', 'held-before-copy')),
        'regular_handles_survive_copy_up': equal(('initial', 'source'), *(('copied', name) for name in ('source', 'alias', 'held-before-copy', 'held-after-copy'))),
        'regular_alias_data_after_copy_up': all(regular(obj('copied', name), CHANGED) for name in ('source', 'alias', 'held-after-copy')),
        'pre_copy_read_descriptor_data_coherent': regular(obj('copied', 'held-before-copy'), CHANGED),
        'renamed_regular_alias_handles': equal(('initial', 'source'), ('renamed', 'source'), ('renamed', 'renamed')),
        'renamed_regular_alias_data': all(regular(obj('renamed', name), CHANGED) for name in ('source', 'renamed')),
        'directory_handle_survives_copy_up_and_rename': equal(('initial', 'directory'), ('directory-copied', 'directory'), ('directory-renamed', 'directory')),
        'lower_leaf_handle_survives_directory_rename': equal(('initial', 'leaf'), ('directory-renamed', 'leaf')),
        'created_handle_survives_directory_rename': equal(('directory-copied', 'created'), ('directory-renamed', 'created')),
        'directory_contents_preserved': regular(obj('directory-renamed', 'leaf'), LEAF) and all(regular(obj(phase, 'created'), CREATED) for phase in ('directory-copied', 'directory-renamed')),
        'symlink_handle_survives_rename': equal(('initial', 'symlink'), ('symlink-renamed', 'symlink')),
        'symlink_target_preserved': obj('symlink-renamed', 'symlink')['kind'] == 'symlink' and obj('symlink-renamed', 'symlink')['data_hex'] == SYMLINK.hex() and obj('symlink-renamed', 'symlink')['size'] == len(SYMLINK),
        'orphan_handle_survives_copy_up': equal(('initial', 'orphan'), ('orphan-copied', 'orphan'), ('orphan-copied', 'held')),
        'orphan_data_after_copy_up': all(regular(obj('orphan-copied', name), ORPHAN_CHANGED) for name in ('orphan', 'held')),
        'held_unlinked_object_preserved': all(regular(obj(phase, name), ORPHAN_CHANGED) and object_identity(obj(phase, name)) == object_identity(obj('orphan-copied', 'held')) and obj(phase, name)['nlink'] == 0 for phase, name in OPTIONAL_HANDLES),
        'replacement_name_has_distinct_handle': different(('orphan-copied', 'held'), ('name-reused', 'name')),
        'replacement_name_and_old_descriptor_data_distinct': regular(obj('name-reused', 'name'), REUSED) and regular(obj('name-reused', 'held-old'), ORPHAN_CHANGED),
    }
    final_objects = {'source': ('renamed', 'source'), 'renamed': ('renamed', 'renamed'),
                     'directory': ('directory-renamed', 'directory'), 'leaf': ('directory-renamed', 'leaf'),
                     'created': ('directory-renamed', 'created'), 'symlink': ('symlink-renamed', 'symlink'),
                     'orphan': ('name-reused', 'name')}
    features['required_handles_preserved_across_remount'] = all_results(equal(previous, ('remounted', name)) for name, previous in final_objects.items())
    features['contents_preserved_across_remount'] = all(
        obj('remounted', name)['data_hex'] == observations[previous]['data_hex'] and
        obj('remounted', name)['size'] == observations[previous]['size'] and
        obj('remounted', name)['kind'] == observations[previous]['kind'] for name, previous in final_objects.items())
    features['native_modes_and_owners_preserved_across_remount'] = all(
        all(obj('remounted', name)[field] == observations[previous][field] for field in ('uid', 'gid', 'mode', 'nlink'))
        for name, previous in final_objects.items())
    expected_metadata = []
    for (phase, name), value in observations.items():
        if value['errno']:
            continue
        kind, uid, gid, mode, links = 'regular', 0, 0, 0o666, 2
        if name == 'directory':
            kind, mode, links = 'directory', 0o777, None
        elif name == 'leaf':
            mode, links = 0o444, 1
        elif name == 'symlink':
            kind, mode, links = 'symlink', 0o777, 1
        elif name == 'created' or (phase, name) in (('name-reused', 'name'), ('remounted', 'orphan')):
            uid, gid, mode, links = recorded['native_uid'], recorded['native_gid'], 0o600, 1
        elif name in ('orphan', 'held', 'held-old'):
            links = 0 if (phase, name) in OPTIONAL_HANDLES else 1
        expected_metadata.append((value['kind'], value['uid'], value['gid'], value['mode']) ==
                                 (kind, uid, gid, mode) and (links is None or value['nlink'] == links))
    features['native_object_metadata_matches_fixed_operations'] = all(expected_metadata)
    encoded = snapshots['upper-after-handles']
    features['no_regular_copy_up_during_initial_handle_capture'] = all(name not in encoded for name in ('links/source', 'links/alias', 'links/orphan'))
    stopped = snapshots['upper-after-write']
    source, renamed = stopped.get('links/source', {}), stopped.get('links/renamed', {})
    features['stopped_upper_regular_aliases_coherent'] = (
        regular(source, CHANGED) and regular(renamed, CHANGED) and object_identity(source) == object_identity(renamed) and
        source['nlink'] == renamed['nlink'] and source['nlink'] >= 2)
    native_names = (('links/source', 'links/source', 'regular', CHANGED),
                    ('links/renamed', 'links/alias', 'regular', CHANGED),
                    ('links/directory-renamed', 'links/directory', 'directory', b''),
                    ('links/symlink-renamed', 'links/symlink', 'symlink', SYMLINK),
                    ('links/orphan', 'links/orphan', 'regular', REUSED))
    features['stopped_upper_copy_up_objects_distinct_from_lower'] = all(
        new in stopped and stopped[new]['kind'] == kind and stopped[new]['data_hex'] == data.hex() and
        object_identity(stopped[new]) != object_identity(lower[old]) for new, old, kind, data in native_names)
    features['stopped_upper_copy_up_objects_distinct_from_lower'] = (
        features['stopped_upper_copy_up_objects_distinct_from_lower'] and
        regular(stopped.get('links/directory-renamed/created', {}), CREATED))
    features['stopped_upper_contents_preserved_across_remount'] = stopped == snapshots['upper-after-remount']
    if set(features) != set(FEATURE_NAMES):
        raise ValueError('Internal feature coverage differs from the fixed discriminator')
    reencoding = []
    old_key = keys[('orphan-copied', 'held')]
    for name in sorted(OPTIONAL_HANDLES):
        current = keys[name]
        reencoding.append({'phase': name[0], 'object': name[1], 'handle': observations[name]['handle'],
                           'matches_pre_unlink_key': None if current is None or old_key is None else current == old_key,
                           'required': False})
    encoding_changes = []
    for name, value in observations.items():
        if value['errno']:
            continue
        changed = {field: {'before': previous, 'after': value[field]}
                   for field, previous in value['before_handle'].items() if previous != value[field]}
        if changed:
            encoding_changes.append({'phase': name[0], 'object': name[1], 'changed': changed})
    hashes = {phase: hashlib.sha256(json.dumps(snapshots[phase], sort_keys=True, separators=(',', ':')).encode()).hexdigest()
              for phase in ('lower-before', 'lower-after-write', 'lower-after-remount')}
    failures = [name for name, value in features.items() if value is False]
    return {'features': features, 'mounts': mounts, 'lower_unchanged': True, 'lower_snapshot_sha256': hashes,
            'missing_required_handles': unavailable, 'failed_features': failures,
            'post_unlink_reencoding': reencoding, 'native_protocol_complete': True,
            'handle_encoding_metadata_changes': encoding_changes,
            'measurement_completed': not unavailable, 'support_observed': not unavailable and not failures,
            'status': 'failed' if failures else 'blocked' if unavailable else 'completed',
            'read_atime_excluded': 'Read-atime alone is excluded from the compared native object inventories.',
            'inode_number_reuse_tested': False,
            'name_reuse_scope': 'Replacement was created while the old object was held; native inode-number reuse is not claimed.'}


def remove_empty_root(root, pin):
    value = root.lstat()
    if not stat.S_ISDIR(value.st_mode) or [value.st_dev, value.st_ino] != pin:
        raise ValueError('The private cleanup root changed identity')
    # Only the verified native walker can remove the root-owned children.
    root.rmdir()


def cleanup_evidence(records, event, recorded, pin, outer, root):
    """Accept cleanup only from the fixed command's independently observed end."""
    if (not records or records[-1].get('event') != 'supervisor' or
            sum(record.get('event') == 'supervisor' for record in records) != 1 or
            event.get('command') != native_command(root, recorded) or
            event.get('timeout_seconds') != 90 or event.get('log') != 'native.jsonl' or
            event.get('stderr') != 'native.stderr' or type(event.get('status')) is not int):
        return False
    value = records[-1]
    if value.get('cleanup_observed') is not True:
        return False
    if value.get('child_started') is False:
        return (len(records) == 1 and value.get('status') == 'blocked' and event['status'] == 2 and
                value.get('stage') in ('privilege-or-arguments', 'observation-capability', 'namespaces'))
    if (value.get('child_started') is not True or value.get('root') != pin or
            {'completed': 0, 'failed': 1, 'blocked': 2}.get(value.get('status')) != event['status'] or
            value.get('stage') != 'native-measurement' or not integer(value.get('init_host_pid'), minimum=2) or
            value.get('init_inner_pid') != 1 or value.get('teardown_signal') != int(signal.SIGKILL)):
        return False
    for field in ('namespace_boundaries_observed', 'init_alive_before_teardown',
                  'init_terminal_observed', 'init_reaped', 'init_killed_by_sigkill',
                  'no_children', 'outer_mounts_unchanged'):
        if value.get(field) is not True:
            return False
    for field in ('mount_namespace', 'pid_namespace', 'user_namespace'):
        if not pair(value.get(field)) or (field == 'user_namespace') != (value[field] == outer[field]):
            return False
    status = value.get('init_wait_status')
    return (integer(status) and os.WIFSIGNALED(status) and os.WTERMSIG(status) == signal.SIGKILL and
            integer(value.get('removed_objects')))


def unavailable_native(records, event, recorded, pin, outer, root):
    if not cleanup_evidence(records, event, recorded, pin, outer, root):
        return False
    value = records[-1]
    if value.get('status') != 'blocked' or event['status'] != 2:
        return False
    if value['child_started'] is False:
        return True
    return (value.get('child_stage') in (2, 3, 4, 5, 8) and
            value.get('child_errno') in (1, 13, 19, 22, 38, 95))


def run(work, recorded):
    profile = recorded.get('profile', DEFAULT_PROFILE)
    selected = profile_spec(profile)
    work.mkdir(mode=0o700)
    work.chmod(0o700)
    report = {'format': 1, 'kind': 'native-managed-volume-identity-discriminator', 'status': 'failed',
              'measurement_completed': False, 'support_observed': False, 'native_protocol_complete': False,
              'context': recorded, 'profile': profile, 'requested_options': selected['options'],
              'handle_flags': selected['handle_flags'], 'commands': [], 'problems': [],
              'features': {name: None for name in FEATURE_NAMES}, 'private_root_removed': False,
              'scope': 'Fixed test-owned native objects; measured indexed OverlayFS identity and data behavior only',
              'kernel': dict(zip(platform.uname()._fields, platform.uname())), **UNQUALIFIED}
    root = work / 'fixture'
    pin, before, native_event, records = None, None, None, []
    tool_before, tool_after = [], []
    source_after = None
    native_invoked = False
    verified = None
    try:
        before = outer_snapshot(work, 'before')
        report['outer_before'] = before
        for path in ('/usr/bin/cc', '/usr/bin/git', '/usr/bin/ldd', '/usr/bin/sudo', '/usr/bin/timeout'):
            if not os.access(path, os.X_OK):
                raise Unavailable('Required fixed native tool is unavailable: ' + path)
            tool_before.append(tool(Path(path)))
        tool_before.append(tool(Path(sys.executable), system=False))
        root.mkdir(mode=0o700)
        root.chmod(0o700)
        pin = identity(root)
        report['fixture_root'] = {'path': str(root), 'identity': pin, 'uid': os.getuid(), 'gid': os.getgid(), 'mode': 0o700}
        binary = work / 'managed-volume-probe'
        event = command(['/usr/bin/cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-O2',
                         str(HERE / 'probe.c'), '-o', str(binary)], work / 'build.log', 30)
        report['commands'].append(event)
        if event['status'] != 0:
            raise ValueError('The exact managed-volume probe failed to build')
        binary.chmod(0o500)
        tool_before.append(tool(binary, system=False))
        report['probe_sha256'] = digest(binary)
        event = command(['/usr/bin/ldd', str(binary)], work / 'loader.log', 10)
        report['commands'].append(event)
        if event['status'] != 0:
            raise Unavailable('The exact probe loader closure is unavailable')
        tool_before.extend(tool(path) for path in libraries((work / 'loader.log').read_text()))
        native_invoked = True
        native_event = command(native_command(root, recorded), work / 'native.jsonl', 90,
                               stderr=work / 'native.stderr')
        report['commands'].append(native_event)
        records = native_records(work / 'native.jsonl')
        report['native_observations'] = records
        if unavailable_native(records, native_event, recorded, pin, before, root):
            raise Unavailable('Required native capability is unavailable: ' + str(records[-1].get('stage')) +
                              ', child stage ' + str(records[-1].get('child_stage')) +
                              ', errno ' + str(records[-1].get('child_errno', records[-1].get('errno'))))
        verified = verify_native(records, native_event, recorded, pin, before, root)
        report.update(verified)
    except Unavailable as error:
        report['status'] = 'blocked'
        report['problems'].append(str(error))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        report['status'] = 'failed'
        report['problems'].append(str(error))
    finally:
        report['outer_inputs_unchanged'] = True
        def integrity_failure(error):
            report['outer_inputs_unchanged'] = False
            report['status'] = 'failed'
            report['support_observed'] = False
            report['measurement_completed'] = False
            report['problems'].append(str(error))
        try:
            after = outer_snapshot(work, 'after')
            report['outer_after'] = after
            if before is None or after != before:
                raise ValueError('The outer mount/package inputs changed or lack their initial observation')
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
            integrity_failure(error)
        try:
            source_after = source_identity(Path(recorded['checkout']), recorded['source_sha'], profile)
            if source_after != recorded['source_identity']:
                raise ValueError('The exact candidate module/workflow source changed')
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
            integrity_failure(error)
        for item in tool_before:
            try:
                tool_after.append(tool(Path(item['path']), system=item['system']))
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
                integrity_failure(error)
        if tool_after != tool_before:
            integrity_failure(ValueError('A native execution tool or loader object changed'))
        safe = not native_invoked or (native_event is not None and before is not None and
                                     cleanup_evidence(records, native_event, recorded, pin, before, root))
        report['native_cleanup_verified'] = bool(native_invoked and safe)
        if os.path.lexists(root) and safe and report.get('outer_inputs_unchanged') is True:
            try:
                remove_empty_root(root, pin)
                report['private_root_removed'] = True
            except (OSError, ValueError) as error:
                report['problems'].append('Private fixture cleanup failed: ' + str(error))
        elif not os.path.lexists(root):
            report['private_root_removed'] = True
        if (report.get('outer_inputs_unchanged') is not True or not report['private_root_removed'] or
                (report['status'] == 'completed' and (verified is None or report['problems']))):
            report['status'] = 'failed'
            report['support_observed'] = False
            report['measurement_completed'] = False
        if not report['private_root_removed']:
            report['problems'].append('Private fixture retained: required native teardown or pinned empty-root evidence is absent')
        write_new(work / 'source-inventory.json', {'before': recorded['source_identity'], 'after': source_after,
                                                 'unchanged': source_after == recorded['source_identity']})
        write_new(work / 'tool-inventory.json', {'before': tool_before, 'after': tool_after,
                                               'unchanged': bool(tool_before) and tool_after == tool_before})
        write_new(work / 'report.json', report)
        print(json.dumps(report, sort_keys=True))
    return {'completed': 0, 'failed': 1, 'blocked': 2}[report['status']]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--profile', choices=tuple(PROFILES), default=DEFAULT_PROFILE)
    args = parser.parse_args()
    try:
        recorded = context(dict(os.environ), args.work, args.profile)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        print(json.dumps({'format': 1, 'kind': 'native-managed-volume-identity-discriminator', 'status': 'blocked',
                          'measurement_completed': False, 'support_observed': False, 'profile': args.profile,
                          'problems': [str(error)], **UNQUALIFIED}))
        return 2
    return run(args.work, recorded)


if __name__ == '__main__':
    raise SystemExit(main())
