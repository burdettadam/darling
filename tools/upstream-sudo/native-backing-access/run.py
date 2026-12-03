#!/usr/bin/env python3
"""Compare fixed native read-only lower views; no guest or ownership qualification."""
import argparse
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
CHECKOUT = HERE.parents[2]
REPOSITORY = 'burdettadam/darling'
REF = 'refs/heads/test/sudo-native-backing-access'
WORKFLOW = 'Native backing access observations'
REVIEWED_RECIPE = {
    'gitlink': 'src/external/darlingserver',
    'commit': '835fcaa7e2b5b672a7b31f15151c9819e689e10b',
    'path': 'src/darlingserver.cpp',
    'blob': '18bc4bb87c00a84f0ef56c78058a526f25997c47',
    'sha256': 'd2067f038fe51abf42ad638b37237c3ae667ec9578c9d61b15d1abf0a74ff640',
    'source_inspected_during_review': True,
    'component_source_hashed_on_runner': False,
    'scope': 'Reviewed Root kernel mountOverlayfs held-lower/upper/work inputs and index=off then EINVAL-only retry; this experiment adds a read-only cloned lower and optionally its fixed idmap. No production activation, MS_MOVE or guest runtime.',
}
SOURCE_FILES = tuple('tools/upstream-sudo/native-backing-access/' + name for name in
                     ('run.py', 'probe.c', 'tests.py', 'README.md')) + (
                         '.gitmodules', '.github/workflows/native-backing-access.yaml')
LOWER = b'Native lower access payload.\n'
CHANGED = b'Native copied-up payload.\n'
PUBLIC = b'Native public control.\n'
UPPER = b'Native existing upper.\n'
HOST = b'Native restricted host control.\n'
MAX_LOG = 8 * 1024 ** 2
UNQUALIFIED = {name: False for name in (
    'guest_execution_qualified', 'guest_root_authority_qualified',
    'ownership_projection_qualified', 'filesystem_replacement_qualified',
    'persistent_ownership_policy_qualified', 'package_lifecycle_qualified',
    'guest_credential_lifecycle_qualified', 'privileged_exec_qualified',
    'trusted_image_origin_qualified', 'installation_generation_qualified',
    'host_export_policy_qualified',
    'general_security_sandbox_qualified')}

LANES = ('baseline', 'mapped-lower')
ACCESS_NAMES = ('merged-read', 'merged-search', 'merged-write', 'merged-after-write',
                'merged-zero', 'merged-unmapped-owner', 'merged-public', 'existing-upper',
                'original-lower-read', 'lower-view-read', 'lower-view-write', 'host-restricted', 'host-public')
FEATURE_NAMES = ('lower_root_read', 'lower_directory_search', 'copy_up_write', 'copy_up_readback',
                 'copy_up_native_owner_is_caller', 'existing_upper_read', 'mapped_view_read',
                 'mapped_view_owner_is_caller')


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


def command(argv, output, timeout):
    with output.open('xb') as stream:
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT,
                                   env=ordinary_environment(), start_new_session=True, close_fds=True)
        try:
            status = process.wait(timeout=timeout)
        except BaseException:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass  # The root-owned fixed timeout independently bounds its child.
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
            raise
    if output.stat().st_size > MAX_LOG:
        raise ValueError('Fixed command output exceeds its bound')
    return {'command': argv, 'status': status, 'timeout_seconds': timeout,
            'log': output.name, 'log_sha256': digest(output)}


def source_identity(checkout, expected):
    canonical(checkout)
    if HERE != checkout / 'tools/upstream-sudo/native-backing-access':
        raise ValueError('The probe must be in the matching candidate checkout')
    head = subprocess.check_output(['/usr/bin/git', '-C', str(checkout), 'rev-parse', 'HEAD'],
                                   text=True, timeout=10).strip()
    if head != expected:
        raise ValueError('The checkout is not the exact requested source candidate')
    files = {}
    for relative in SOURCE_FILES:
        path = checkout / relative
        if not stat.S_ISREG(path.lstat().st_mode):
            raise ValueError('A bound source is not a regular file: ' + relative)
        committed = subprocess.check_output(['/usr/bin/git', '-C', str(checkout), 'show', expected + ':' + relative], timeout=10)
        current = path.read_bytes()
        if current != committed:
            raise ValueError('A bound source differs from its committed bytes: ' + relative)
        files[relative] = hashlib.sha256(current).hexdigest()
    line = subprocess.check_output(['/usr/bin/git', '-C', str(checkout), 'ls-tree', expected,
                                    REVIEWED_RECIPE['gitlink']], text=True, timeout=10).strip()
    wanted = '160000 commit ' + REVIEWED_RECIPE['commit'] + '\t' + REVIEWED_RECIPE['gitlink']
    if line != wanted:
        raise ValueError('The server gitlink differs from the independently reviewed mount recipe')
    return {'commit': head, 'files': files, 'reviewed_recipe': dict(REVIEWED_RECIPE)}


def context(environment, work):
    if (os.getuid() <= 0 or os.getgid() <= 0 or platform.machine() != 'x86_64' or
            environment.get('GITHUB_ACTIONS') != 'true' or environment.get('RUNNER_ENVIRONMENT') != 'github-hosted' or
            environment.get('GITHUB_REPOSITORY') != REPOSITORY or environment.get('GITHUB_REF') != REF or
            environment.get('GITHUB_WORKFLOW') != WORKFLOW):
        raise ValueError('Use the ordinary approved public hosted fork experiment')
    release = dict(line.split('=', 1) for line in Path('/etc/os-release').read_text().splitlines()
                   if '=' in line and not line.startswith('#'))
    if release.get('ID', '').strip('"') != 'ubuntu' or release.get('VERSION_ID', '').strip('"') != '26.04':
        raise ValueError('This observation is scoped to the standard Ubuntu 26.04 runner')
    sha = environment.get('GITHUB_SHA', '')
    run_id, attempt = environment.get('GITHUB_RUN_ID', ''), environment.get('GITHUB_RUN_ATTEMPT', '')
    if (not re.fullmatch('[0-9a-f]{40}', sha) or not re.fullmatch('[1-9][0-9]*', run_id) or
            not re.fullmatch('[1-9][0-9]*', attempt)):
        raise ValueError('Exact source and run-attempt identities are required')
    if environment.get('GITHUB_WORKFLOW_REF') != REPOSITORY + '/.github/workflows/native-backing-access.yaml@' + REF:
        raise ValueError('The fixed experimental workflow identity differs')
    event_path = Path(environment['GITHUB_EVENT_PATH'])
    if event_path.stat().st_size > MAX_LOG:
        raise ValueError('The workflow event exceeds its bound')
    event = json.loads(event_path.read_text())
    repository = event.get('repository', {})
    if repository.get('full_name') != REPOSITORY or repository.get('private') is not False:
        raise ValueError('A public fork event is required')
    temporary = canonical(Path(environment['RUNNER_TEMP']))
    if (work != temporary / ('native-backing-access-' + run_id + '-' + attempt) or
            os.path.lexists(work)):
        raise ValueError('Use the fresh fixed run-attempt directory under canonical RUNNER_TEMP')
    checkout = Path(environment['GITHUB_WORKSPACE'])
    return {'checkout': str(checkout), 'source_sha': sha, 'run_id': run_id + ':' + attempt,
            'repository': REPOSITORY, 'ref': REF, 'workflow': WORKFLOW, 'event_sha256': digest(event_path),
            'native_uid': os.getuid(), 'native_gid': os.getgid(), 'runner_os': 'ubuntu-26.04',
            'source_identity': source_identity(checkout, sha)}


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
            raise ValueError('A native loader dependency is missing')
        path = words[2] if len(words) == 4 and words[1] == '=>' else words[0] if len(words) == 2 else ''
        if not path.startswith('/') or not words[-1].startswith('(0x') or path in result:
            raise ValueError('Unexpected or duplicate native loader dependency')
        result.append(path)
    if not result or len(result) > 32:
        raise ValueError('The native loader closure is absent or too large')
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


def unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError('Duplicate receipt key: ' + key)
        value[key] = item
    return value


def native_records(path):
    if path.stat().st_size > MAX_LOG:
        raise ValueError('Native log exceeds its bound')
    text = path.read_text()
    if not text.endswith('\n'):
        raise ValueError('The native log is incomplete')
    values = [json.loads(line, object_pairs_hook=unique_object) for line in text.splitlines()]
    if not values or len(values) > 80 or any(not isinstance(value, dict) for value in values):
        raise ValueError('Unexpected native receipt count or type')
    return values


def integer(value, *, minimum=0):
    return type(value) is int and value >= minimum


def entries(record):
    items = record.get('entries')
    if not isinstance(items, list) or not 1 <= len(items) <= 128:
        raise ValueError('A bounded native object inventory is required')
    result = {}
    for item in items:
        path = item.get('path')
        if (not isinstance(path, str) or len(path) >= 1024 or path.startswith('/') or (path and any(part in ('', '.', '..') for part in path.split('/'))) or path in result or not integer(item.get('errno'))):
            raise ValueError('Native object path/error identity is malformed or duplicated')
        if item['errno'] == 0:
            for field in ('dev', 'ino', 'uid', 'gid', 'mode', 'nlink', 'rdev', 'size', 'mtime_ns', 'ctime_ns'):
                if not integer(item.get(field)):
                    raise ValueError('Native object metadata is missing: ' + field)
            if not item['ino'] or item['mode'] > 0o7777:
                raise ValueError('Native inode or mode is malformed')
            if item.get('kind') not in ('regular', 'directory', 'character', 'symlink', 'block', 'fifo', 'other'):
                raise ValueError('Native object kind is missing')
            data = item.get('data_hex')
            if (not isinstance(data, str) or not re.fullmatch('(?:[0-9a-f]{2}){0,512}', data) or
                    (item['kind'] == 'regular' and len(data) != item['size'] * 2) or
                    (item['kind'] != 'regular' and data)):
                raise ValueError('Native inert object bytes are missing or unbounded')
        elif item['errno'] != 2 or set(item) != {'path', 'errno'}:
            raise ValueError('Only exact ENOENT represents an absent observed name')
        result[path] = item
    return result


def mount_info(record):
    line = record.get('mountinfo')
    if not isinstance(line, str) or len(line) >= 65536 or not line.endswith('\n') or line.count('\n') != 1:
        raise ValueError('A single actual mountinfo record is required')
    left, separator, right = line.rstrip('\n').partition(' - ')
    before, after = left.split(), right.split()
    if not separator or len(before) < 6 or len(after) != 3:
        raise ValueError('The actual mountinfo record is malformed')
    if not integer(record.get('mount_id'), minimum=1) or before[0] != str(record['mount_id']):
        raise ValueError('The pinned FD mount ID differs from the mountinfo record')
    def decode(value):
        if re.search(r'\\(?![0-7]{3})', value):
            raise ValueError('Malformed mountinfo escape')
        return re.sub(r'\\([0-7]{3})', lambda match: chr(int(match[1], 8)), value)
    result = {'mount_id': record['mount_id'], 'parent_mount_id': before[1], 'device': before[2],
              'root': decode(before[3]), 'mount_point': decode(before[4]), 'mount_options': decode(before[5]),
              'optional_fields': before[6:], 'filesystem_type': decode(after[0]),
              'mount_source': decode(after[1]), 'super_options': decode(after[2]),
              'filesystem_magic': record.get('filesystem_magic'), 'filesystem_id': record.get('filesystem_id'),
              'object': record.get('object')}
    observed = [part.split('=', 1)[1] for part in result['super_options'].split(',') if part.startswith('index=')]
    if len(observed) > 1:
        raise ValueError('Conflicting observed index options')
    result['observed_index'] = observed[0] if observed else None
    return result


def object_identity(item):
    return [item['dev'], item['ino']]


def regular(item, data):
    return item.get('errno') == 0 and item.get('kind') == 'regular' and item.get('data_hex') == data.hex()


def record_key(row):
    return (row.get('event'), row.get('label', row.get('phase', row.get('name', row.get('stage')))))


def expected_order(lane):
    order = [('uapi', 'mount-private')]
    order += [('mount-observation', name) for name in ('lower', 'upper', 'work', 'merged', 'host')]
    order += [('backing-snapshot', name + '-before') for name in ('lower', 'upper', 'host')]
    if lane == 'mapped-lower':
        order += [('uapi', name) for name in ('unshare-user-namespace', 'uid_map', 'setgroups', 'gid_map')]
        order += [('mapping-namespace', None)]
    order += [('uapi', 'open_tree-lower-clone'), ('lower-attributes', None),
              ('uapi', 'mount_setattr-lower'), ('uapi', 'move_mount-lower'),
              ('mount-observation', 'lower-view'), ('lower-binding', None),
              ('mount-attempt', None), ('mount-observation', 'overlay'), ('actor', None)]
    order += [('access', name) for name in ACCESS_NAMES]
    order += [('unmount', name) for name in ('overlay', 'lower-view')]
    order += [('backing-snapshot', name + '-after') for name in ('lower', 'upper', 'host')]
    order += [('supervisor', 'native-measurement')]
    return order


def invocation(root, recorded, lane):
    return ['/usr/bin/sudo', '-n', '--', '/usr/bin/timeout', '-s', 'KILL', '80',
            str(root.parent / 'backing-probe'), str(root), str(recorded['native_uid']),
            str(recorded['native_gid']), lane]


def terminal_evidence(value, event, pin, outer):
    if (not isinstance(value, dict) or value.get('event') != 'supervisor' or
            type(event.get('status')) is not int or value.get('cleanup_observed') is not True):
        raise ValueError('The native supervisor lacks a verified cleanup outcome')
    expected_status = {'completed': 0, 'failed': 1, 'blocked': 2}.get(value.get('status'))
    if expected_status is None or event['status'] != expected_status:
        raise ValueError('Native status and process exit disagree')
    if value.get('child_started') is False:
        if value.get('status') != 'blocked' or value.get('stage') not in ('namespaces', 'observation-capability', 'privilege-or-arguments'):
            raise ValueError('An unstarted native child has no recognized capability result')
        return
    if value.get('child_started') is not True or value.get('root') != pin:
        raise ValueError('The cleanup root identity is absent or changed')
    for field in ('namespace_boundaries_observed', 'init_alive_before_teardown', 'init_terminal_observed',
                  'init_reaped', 'init_killed_by_sigkill', 'no_children', 'outer_mounts_unchanged'):
        if value.get(field) is not True:
            raise ValueError('Native lifetime boundary is absent: ' + field)
    if (value.get('init_inner_pid') != 1 or not integer(value.get('init_host_pid'), minimum=2) or
            value.get('teardown_signal') != int(signal.SIGKILL) or
            not integer(value.get('removed_objects')) or value['removed_objects'] > 128):
        raise ValueError('The fixed namespace init/teardown identity is malformed')
    status = value.get('init_wait_status')
    if not integer(status) or not os.WIFSIGNALED(status) or os.WTERMSIG(status) != signal.SIGKILL:
        raise ValueError('The init was not observed to terminate through the requested SIGKILL')
    for field in ('mount_namespace', 'pid_namespace', 'user_namespace'):
        current = value.get(field)
        if not isinstance(current, list) or len(current) != 2 or not all(integer(x, minimum=1) for x in current):
            raise ValueError('Native namespace identity is malformed')
        same = current == outer[field]
        if same != (field == 'user_namespace'):
            raise ValueError('The required namespace separation was not observed')


def check_fixture(snapshots, recorded):
    uid, gid = recorded['native_uid'], recorded['native_gid']
    lower = snapshots['lower-before']
    upper = snapshots['upper-before']
    host = snapshots['host-before']
    wanted = {'': ('directory', 0, 0, 0o755, None),
              'search': ('directory', 0, 0, 0o700, None),
              'search/secret': ('regular', 0, 0, 0o400, LOWER),
              'read': ('regular', 0, 0, 0o400, LOWER), 'write': ('regular', 0, 0, 0o600, LOWER),
              'zero': ('regular', 0, 0, 0, LOWER),
              'other': ('regular', 65533 if uid == 65534 else 65534,
                        65533 if gid == 65534 else 65534, 0o400, LOWER),
              'public': ('regular', 0, 0, 0o444, PUBLIC)}
    cases = [(lower, wanted),
             (upper, {'': ('directory', uid, gid, 0o700, None), 'existing': ('regular', uid, gid, 0o600, UPPER)}),
             (host, {'': ('directory', 0, 0, 0o755, None), 'restricted': ('regular', 0, 0, 0o400, HOST),
                     'public': ('regular', 0, 0, 0o444, PUBLIC)})]
    for observed, expected in cases:
        if set(observed) != set(expected):
            raise ValueError('The fixed native fixture object inventory differs')
        for name, (kind, owner, group, mode, data) in expected.items():
            item = observed[name]
            if (item['errno'] or (item['kind'], item['uid'], item['gid'], item['mode']) != (kind, owner, group, mode) or
                    (data is not None and (not regular(item, data) or item['nlink'] != 1))):
                raise ValueError('A fixed native source precondition differs: ' + name)


def verify_lane(records, event, recorded, pin, outer, root, lane):
    if lane not in LANES or not records or event.get('command') != invocation(root, recorded, lane) or \
            event.get('timeout_seconds') != 90 or event.get('log') != lane + '-native.log':
        raise ValueError('The fixed native invocation differs')
    supervisor = records[-1]
    terminal_evidence(supervisor, event, pin, outer)
    if supervisor.get('child_started') is False:
        if len(records) != 1:
            raise ValueError('An unstarted native child emitted unexpected observations')
        return {'status': 'blocked', 'measurement_completed': False, 'controls_passed': None,
                'features': {name: None for name in FEATURE_NAMES}, 'capability': supervisor}
    order = expected_order(lane)
    positions = {key: i for i, key in enumerate(order)}
    keys = [record_key(row) for row in records]
    if len(set(keys)) != len(keys) or any(key not in positions for key in keys) or \
            [positions[key] for key in keys] != sorted(positions[key] for key in keys):
        raise ValueError('Unknown, duplicate or out-of-order native observations')
    by_key = dict(zip(keys, records))
    snapshots = {r['phase']: entries(r) for r in records if r.get('event') == 'backing-snapshot'}
    mounts = {r['label']: mount_info(r) for r in records if r.get('event') == 'mount-observation'}
    for row in records:
        if row.get('event') == 'uapi' and (not integer(row.get('errno')) or row['errno'] > 4095):
            raise ValueError('A UAPI error is missing or malformed')
    source_unchanged = None
    if all(name + suffix in snapshots for name in ('lower', 'upper', 'host') for suffix in ('-before', '-after')):
        check_fixture(snapshots, recorded)
        source_unchanged = all(snapshots[name + '-before'] == snapshots[name + '-after'] for name in ('lower', 'host'))
    if supervisor.get('status') == 'blocked':
        error = supervisor.get('child_errno')
        stage = supervisor.get('child_stage')
        candidates = [r for r in records if r.get('event') == 'uapi' and r.get('errno') == error and error > 0]
        attempt = by_key.get(('mount-attempt', None))
        if attempt and attempt.get('attempts') and attempt['attempts'][-1].get('errno') == error and error > 0:
            candidates.append(attempt)
        early = stage == 2 and keys == [('uapi', 'mount-private'), ('supervisor', 'native-measurement')]
        if stage not in (2, 5, 6, 8) or not integer(error, minimum=1) or not candidates or (not early and source_unchanged is not True):
            raise ValueError('A blocked lane lacks exact capability error or unchanged source evidence')
        return {'status': 'blocked', 'measurement_completed': False, 'controls_passed': None,
                'features': {name: None for name in FEATURE_NAMES}, 'capability': {'child_stage': stage, 'errno': error,
                'attempts': candidates}, 'source_unchanged': source_unchanged, 'mounts': mounts}
    if supervisor.get('status') != 'completed' or supervisor.get('child_stage') != 13 or supervisor.get('child_errno') != 0 or keys != order:
        raise ValueError('The fixed measurement did not complete all observation stages')
    for row in records:
        if row.get('event') in ('uapi', 'lower-attributes', 'unmount') and row.get('errno') != 0:
            raise ValueError('A required native setup/teardown operation failed')
        if row.get('event') == 'unmount' and row.get('flags') != 0:
            raise ValueError('The overlay/lower were not normally unmounted before backing inspection')
    attributes = by_key[('lower-attributes', None)]
    if attributes.get('readonly_requested') is not True or attributes.get('idmap_requested') is not (lane == 'mapped-lower'):
        raise ValueError('The fixed lower attribute request differs')
    binding = by_key[('lower-binding', None)]
    if (binding.get('source_object') != object_identity(snapshots['lower-before']['']) or
            binding.get('view_object') != binding['source_object'] or binding.get('readonly_observed') is not True or
            binding.get('source_mount_id') != mounts['lower']['mount_id'] or
            binding.get('view_mount_id') != mounts['lower-view']['mount_id'] or
            binding['source_mount_id'] == binding['view_mount_id'] or
            binding.get('source_uid') != 0 or binding.get('source_gid') != 0 or
            'ro' not in mounts['lower-view']['mount_options'].split(',')):
        raise ValueError('The exact lower clone binding/read-only observation is absent')
    if lane == 'mapped-lower':
        mapping = by_key[('mapping-namespace', None)]
        if (mapping.get('errno') != 0 or mapping.get('terminal_observed') is not True or mapping.get('reaped') is not True or
                mapping.get('wait_status') != 0 or mapping.get('namespace') == supervisor['user_namespace']):
            raise ValueError('The dedicated mapping namespace lifetime is unproved')
        for field, owner in (('uid_map', recorded['native_uid']), ('gid_map', recorded['native_gid'])):
            value = mapping.get(field)
            if not isinstance(value, str) or not re.fullmatch(r'[ \t]*0[ \t]+' + str(owner) + r'[ \t]+1[ \t]*\n', value):
                raise ValueError('The observed one-entry native ID map differs')
    attempt = by_key[('mount-attempt', None)]
    fd_values = [attempt.get(name) for name in ('lower_fd', 'upper_fd', 'work_fd')]
    if (any(not integer(value) for value in fd_values) or len(set(fd_values)) != 3 or
            fd_values[0] != binding.get('view_fd') or attempt.get('target') != str(root / 'merged') or
            attempt.get('source') != 'overlay' or attempt.get('type') != 'overlay' or attempt.get('flags') != 0):
        raise ValueError('Overlay did not use the exact pinned mapped-or-baseline lower view')
    options = 'lowerdir=/proc/self/fd/%d,upperdir=/proc/self/fd/%d,workdir=/proc/self/fd/%d' % tuple(fd_values)
    attempts = attempt.get('attempts')
    allowed = ([{'options': options + ',index=off', 'errno': 0}],
               [{'options': options + ',index=off', 'errno': 22}, {'options': options, 'errno': 0}])
    if attempts not in allowed or mounts['overlay']['filesystem_type'] != 'overlay':
        raise ValueError('The exact existing index request/EINVAL-only retry differs')
    actor = by_key[('actor', None)]
    if (any(actor.get(key) is not True for key in ('drop_observed_before_open', 'terminal_observed', 'reaped', 'capabilities_zero')) or
            actor.get('uids') != [recorded['native_uid']] * 4 or actor.get('gids') != [recorded['native_gid']] * 4 or
            actor.get('groups') != 0 or actor.get('no_new_privs') != 1 or actor.get('death_signal') != int(signal.SIGKILL) or
            actor.get('user_namespace') != supervisor['user_namespace'] or actor.get('wait_status') != 0 or actor.get('errno') != 0 or
            actor.get('parent_host_pid') != supervisor['init_host_pid'] or not integer(actor.get('inner_pid'), minimum=2) or
            not integer(actor.get('host_pid'), minimum=2)):
        raise ValueError('The native actor was not independently observed ordinary before any data open')
    accesses = {name: by_key[('access', name)] for name in ACCESS_NAMES}
    for name, access in accesses.items():
        error = access.get('errno')
        if access.get('attempted') is not True or not integer(error) or error > 4095:
            raise ValueError('A fixed access was not attempted with an explicit error result')
        if error:
            if not integer(access.get('stage'), minimum=1) or access['stage'] > 8 or access.get('object') is not None:
                raise ValueError('Failed native access has a fabricated data result')
        else:
            if access.get('stage') != 0:
                raise ValueError('Successful native access retained a failure stage')
            entries({'entries': [access['object']]})
    def read(name, data):
        return accesses[name]['errno'] == 0 and regular(accesses[name]['object'], data)
    def denied(name, errors=(13, 1)):
        return accesses[name]['errno'] in errors and accesses[name]['stage'] == 1
    controls = {
        'original_lower_unchanged': snapshots['lower-before'] == snapshots['lower-after'],
        'native_host_unchanged': snapshots['host-before'] == snapshots['host-after'],
        'mode_zero_denied': denied('merged-zero'), 'unmapped_owner_denied': denied('merged-unmapped-owner'),
        'original_lower_restricted_denied': denied('original-lower-read'),
        'host_restricted_denied': denied('host-restricted'), 'host_public_readable': read('host-public', PUBLIC),
        'public_lower_readable': read('merged-public', PUBLIC),
        'readonly_lower_write_denied': denied('lower-view-write', (13, 1, 30)),
        'existing_upper_readable': read('existing-upper', UPPER),
        'existing_upper_unchanged': snapshots['upper-before']['existing'] == snapshots['upper-after'].get('existing'),
    }
    if lane == 'baseline':
        controls['baseline_restricted_denied'] = all(denied(name) for name in ('merged-read', 'merged-search', 'merged-write', 'merged-after-write', 'lower-view-read'))
        controls['baseline_lower_owner_unchanged'] = binding.get('view_uid') == binding.get('view_gid') == 0
    upper_write = snapshots['upper-after'].get('write', {})
    copied = (read('merged-write', CHANGED) and regular(upper_write, CHANGED) and
              object_identity(upper_write) != object_identity(snapshots['lower-before']['write']))
    features = {'lower_root_read': read('merged-read', LOWER), 'lower_directory_search': read('merged-search', LOWER),
                'copy_up_write': copied, 'copy_up_readback': read('merged-after-write', CHANGED),
                'copy_up_native_owner_is_caller': copied and upper_write.get('uid') == recorded['native_uid'] and upper_write.get('gid') == recorded['native_gid'],
                'existing_upper_read': read('existing-upper', UPPER), 'mapped_view_read': read('lower-view-read', LOWER),
                'mapped_view_owner_is_caller': binding.get('view_uid') == recorded['native_uid'] and binding.get('view_gid') == recorded['native_gid']}
    return {'status': 'completed' if all(controls.values()) else 'failed-controls', 'measurement_completed': True,
            'controls_passed': all(controls.values()), 'controls': controls, 'features': features, 'source_unchanged': source_unchanged,
            'mounts': mounts, 'accesses': accesses, 'read_atime_excluded': True}


def cleanup_evidence(records, event, pin, outer):
    try:
        terminal_evidence(records[-1], event, pin, outer)
        return True
    except (ValueError, KeyError, IndexError, TypeError):
        return False

def remove_empty_root(root, pin):
    value = root.lstat()
    if not stat.S_ISDIR(value.st_mode) or [value.st_dev, value.st_ino] != pin:
        raise ValueError('The private cleanup root changed identity')
    # Root-owned children were removed only by the fixed verified native walker.
    root.rmdir()



def run(work, recorded):
    work.mkdir(mode=0o700)
    work.chmod(0o700)
    report = {'format': 1, 'kind': 'native-backing-access-measurement', 'status': 'failed',
              'measurement_completed': False, 'context': recorded, 'commands': [], 'problems': [], 'lanes': {},
              'scope': 'Fixed inert native files; baseline and lower-only ID mapping; no merged mapping or guest policy',
              'kernel': dict(zip(platform.uname()._fields, platform.uname())), **UNQUALIFIED}
    before, tools = None, []
    try:
        before = outer_snapshot(work, 'before')
        report['outer_before'] = before
        tools = [tool(Path(path)) for path in ('/usr/bin/cc', '/usr/bin/git', '/usr/bin/ldd', '/usr/bin/sudo', '/usr/bin/timeout')]
        tools.append(tool(Path(sys.executable), system=False))
        binary = work / 'backing-probe'
        event = command(['/usr/bin/cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-O2',
                         str(HERE / 'probe.c'), '-o', str(binary)], work / 'build.log', 30)
        report['commands'].append(event)
        if event['status'] != 0:
            raise ValueError('The exact native probe failed strict compilation')
        binary.chmod(0o500)
        tools.append(tool(binary, system=False))
        report['probe_sha256'] = digest(binary)
        event = command(['/usr/bin/ldd', str(binary)], work / 'loader.log', 10)
        report['commands'].append(event)
        if event['status'] != 0:
            raise ValueError('The exact probe loader closure is unavailable')
        tools.extend(tool(path) for path in libraries((work / 'loader.log').read_text()))
        write_new(work / 'tool-inventory.json', {'files': tools})
        for lane in LANES:
            root = work / (lane + '-fixture')
            root.mkdir(mode=0o700)
            root.chmod(0o700)
            pin = identity(root)
            result = {'status': 'failed', 'measurement_completed': False, 'features': {name: None for name in FEATURE_NAMES},
                      'problems': [], 'private_root_removed': False, 'fixture_root': {'path': str(root), 'identity': pin,
                      'uid': os.getuid(), 'gid': os.getgid(), 'mode': 0o700}}
            native_event, records = None, []
            try:
                native_event = command(invocation(root, recorded, lane), work / (lane + '-native.log'), 90)
                report['commands'].append(native_event)
                records = native_records(work / (lane + '-native.log'))
                result['native_observations'] = records
                result.update(verify_lane(records, native_event, recorded, pin, before, root, lane))
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
                result['problems'].append(str(error))
            finally:
                safe = not (work / (lane + '-native.log')).exists() if native_event is None else cleanup_evidence(records, native_event, pin, before)
                if safe:
                    try:
                        remove_empty_root(root, pin)
                        result['private_root_removed'] = True
                    except (OSError, ValueError) as error:
                        result['problems'].append('Private fixture cleanup failed: ' + str(error))
                if not result['private_root_removed'] or result['problems']:
                    result['status'] = 'failed'
                report['lanes'][lane] = result
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        report['problems'].append(str(error))
    finally:
        if before is not None:
            try:
                after = outer_snapshot(work, 'after')
                report['outer_after'] = after
                if after != before:
                    raise ValueError('The outer mount/package inputs changed')
                if source_identity(Path(recorded['checkout']), recorded['source_sha']) != recorded['source_identity']:
                    raise ValueError('The bound candidate source changed')
                if any(tool(Path(item['path']), system=item['system']) != item for item in tools):
                    raise ValueError('A native execution tool changed')
                report['outer_inputs_unchanged'] = True
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
                report['outer_inputs_unchanged'] = False
                report['problems'].append(str(error))
        if set(report['lanes']) == set(LANES) and report.get('outer_inputs_unchanged') is True and not report['problems']:
            states = [report['lanes'][lane]['status'] for lane in LANES]
            report['measurement_completed'] = all(report['lanes'][lane]['measurement_completed'] for lane in LANES)
            if all(state == 'completed' for state in states):
                report['status'] = 'completed'
            elif all(state in ('completed', 'blocked') for state in states):
                report['status'] = 'blocked'
            else:
                report['status'] = 'failed'
        report['lower_mapping_access_observed'] = (report['status'] == 'completed' and
            all(report['lanes']['mapped-lower']['features'].values()))
        write_new(work / 'report.json', report)
        print(json.dumps(report, sort_keys=True))
    return {'completed': 0, 'failed': 1, 'blocked': 2}[report['status']]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    try:
        recorded = context(dict(os.environ), args.work)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        print(json.dumps({'format': 1, 'kind': 'native-backing-access-measurement', 'status': 'blocked',
                          'measurement_completed': False, 'problems': [str(error)], **UNQUALIFIED}))
        return 2
    return run(args.work, recorded)


if __name__ == '__main__':
    raise SystemExit(main())
