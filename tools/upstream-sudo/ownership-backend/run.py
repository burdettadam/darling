#!/usr/bin/env python3
"""Measure one fixed native OverlayFS recipe; no guest or replacement gate."""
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
REF = 'refs/heads/test/sudo-ownership-backend'
WORKFLOW = 'Native ownership backend observations'
REVIEWED_RECIPE = {
    'gitlink': 'src/external/darlingserver',
    'commit': '4c6c93b349caae7735fd8b05c3daeb99193137f8',
    'path': 'src/darlingserver.cpp',
    'blob': 'bcb6e2d392129891f0c32b7e116bea2ad9f969d5',
    'sha256': 'd8df0899e0cbe3960e506923d09d5901498604bf53e47b8cb3dcfe8b66ab0eb8',
    'source_inspected_during_review': True,
    'component_source_hashed_on_runner': False,
    'scope': 'mountOverlayfs index=off request and EINVAL-only retry; no MS_MOVE or guest runtime',
}
SOURCE_FILES = tuple('tools/upstream-sudo/ownership-backend/' + name for name in
                     ('run.py', 'probe.c', 'tests.py', 'README.md')) + (
                         '.gitmodules', '.github/workflows/ownership-backend.yaml')
LOWER = b'Darling copy-up lower payload.\n'
CHANGED = b'Darling copy-up modified payload.\n'
MAX_LOG = 8 * 1024 ** 2
UNQUALIFIED = {name: False for name in (
    'guest_execution_qualified', 'guest_root_authority_qualified',
    'ownership_projection_qualified', 'filesystem_replacement_qualified',
    'persistent_ownership_policy_qualified', 'package_lifecycle_qualified',
    'general_security_sandbox_qualified')}
FEATURE_NAMES = ('alias_content_after_write', 'alias_dev_ino_equal_after_write',
                 'alias_link_count_after_write', 'renamed_alias_content',
                 'renamed_alias_dev_ino_equal', 'renamed_alias_link_count',
                 'merged_content_preserved_across_remount',
                 'merged_dev_ino_equal_across_remount',
                 'merged_link_counts_preserved_across_remount',
                 'stopped_upper_renamed_bytes_equal_merged_after_rename',
                 'stopped_upper_renamed_bytes_equal_merged_after_remount',
                 'stopped_upper_source_bytes_equal_merged_after_remount',
                 'stopped_upper_observations_preserved_across_remount')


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
    if HERE != checkout / 'tools/upstream-sudo/ownership-backend':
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
    if environment.get('GITHUB_WORKFLOW_REF') != REPOSITORY + '/.github/workflows/ownership-backend.yaml@' + REF:
        raise ValueError('The fixed experimental workflow identity differs')
    event_path = Path(environment['GITHUB_EVENT_PATH'])
    if event_path.stat().st_size > MAX_LOG:
        raise ValueError('The workflow event exceeds its bound')
    event = json.loads(event_path.read_text())
    repository = event.get('repository', {})
    if repository.get('full_name') != REPOSITORY or repository.get('private') is not False:
        raise ValueError('A public fork event is required')
    temporary = canonical(Path(environment['RUNNER_TEMP']))
    if (work != temporary / ('ownership-backend-' + run_id + '-' + attempt) or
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
    if not values or len(values) > 40 or any(not isinstance(value, dict) for value in values):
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
        if (not isinstance(path, str) or len(path) >= 1024 or path.startswith('/') or
                '..' in path.split('/') or path in result or not integer(item.get('errno'))):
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


def verify_native(records, event, recorded, pin, outer, root):
    expected_order = [
        ('mount-observation', 'lower'), ('mount-observation', 'upper'),
        ('mount-observation', 'work'), ('mount-observation', 'merged'),
        ('backing-snapshot', 'lower-before'), ('backing-snapshot', 'upper-before'),
        ('mount-attempt', 1), ('mount-observation', 'overlay-1'), ('actor', 1),
        ('merged-snapshot', 'before-write'), ('merged-snapshot', 'after-write'),
        ('merged-snapshot', 'after-rename'), ('unmount', 1),
        ('backing-snapshot', 'lower-after-write'), ('backing-snapshot', 'upper-after-write'),
        ('mount-attempt', 2), ('mount-observation', 'overlay-2'), ('actor', 2),
        ('merged-snapshot', 'after-remount'), ('unmount', 2),
        ('backing-snapshot', 'lower-after-remount'), ('backing-snapshot', 'upper-after-remount'),
        ('supervisor', None)]
    actual = [(r.get('event'), r.get('label', r.get('phase', r.get('cycle')))) for r in records]
    if actual != expected_order:
        raise ValueError('Missing, duplicate or out-of-order native observations')
    supervisor = records[-1]
    expected_command = ['/usr/bin/sudo', '-n', '--', '/usr/bin/timeout', '-s', 'KILL', '80',
                        str(root.parent / 'overlay-probe'), str(root),
                        str(recorded['native_uid']), str(recorded['native_gid'])]
    if (type(event.get('status')) is not int or event['status'] != 0 or
            event.get('command') != expected_command or event.get('timeout_seconds') != 90 or event.get('log') != 'native.log' or
            supervisor.get('status') != 'completed' or supervisor.get('child_stage') != 11 or
            supervisor.get('child_errno') != 0 or supervisor.get('init_inner_pid') != 1 or
            not integer(supervisor.get('init_host_pid'), minimum=2) or supervisor.get('root') != pin):
        raise ValueError('The native supervisor did not complete the fixed measurement')
    for field in ('child_started', 'namespace_boundaries_observed', 'init_alive_before_teardown',
                  'init_terminal_observed', 'init_reaped', 'init_killed_by_sigkill', 'no_children', 'outer_mounts_unchanged', 'cleanup_observed'):
        if supervisor.get(field) is not True:
            raise ValueError('Native lifetime/cleanup evidence is absent: ' + field)
    if supervisor.get('teardown_signal') != int(signal.SIGKILL) or not integer(supervisor.get('removed_objects'), minimum=1):
        raise ValueError('Required forced teardown and bounded cleanup were not observed')
    wait_status = supervisor.get('init_wait_status')
    if not integer(wait_status) or not os.WIFSIGNALED(wait_status) or os.WTERMSIG(wait_status) != signal.SIGKILL:
        raise ValueError('The namespace init was not observed to exit through SIGKILL')
    for field in ('mount_namespace', 'pid_namespace', 'user_namespace'):
        value = supervisor.get(field)
        if not isinstance(value, list) or len(value) != 2 or not all(integer(part, minimum=1) for part in value):
            raise ValueError('Native namespace identity is missing')
        if (field == 'user_namespace') != (value == outer[field]):
            raise ValueError('Native namespace separation differs from the fixed scope')
    native_mounts = {}
    for record in records:
        if record['event'] == 'mount-observation':
            native_mounts[record['label']] = mount_info(record)
    for label in ('lower', 'upper', 'work', 'merged'):
        value = native_mounts[label]
        if not isinstance(value['object'], list) or len(value['object']) != 2:
            raise ValueError('A backing filesystem object identity is missing')
    if native_mounts['upper']['device'] != native_mounts['work']['device']:
        raise ValueError('Upper and work directories are on different backing devices')
    for cycle in (1, 2):
        mount = next(r for r in records if r['event'] == 'mount-attempt' and r['cycle'] == cycle)
        attempts = mount.get('attempts')
        if (mount.get('source') != 'overlay' or mount.get('type') != 'overlay' or mount.get('flags') != 0 or
                mount.get('target') != str(root / 'merged') or not isinstance(attempts, list) or len(attempts) not in (1, 2)):
            raise ValueError('The exact overlay mount attempt is missing')
        pattern = re.escape('lowerdir=' + str(root / 'lower')) + r',upperdir=/proc/self/fd/[0-9]+,workdir=/proc/self/fd/[0-9]+'
        first = attempts[0]
        if (not isinstance(first.get('options'), str) or not re.fullmatch(pattern + ',index=off', first['options']) or
                not integer(first.get('errno'))):
            raise ValueError('The existing initial index=off request differs')
        if len(attempts) == 1:
            if first['errno'] != 0:
                raise ValueError('The first mount request did not succeed')
        elif (first['errno'] != 22 or attempts[1].get('options') != first['options'][:-10] or
              type(attempts[1].get('errno')) is not int or attempts[1]['errno'] != 0):
            raise ValueError('Only the existing EINVAL retry without index is permitted')
        observed = native_mounts['overlay-' + str(cycle)]
        if (observed['filesystem_type'] != 'overlay' or observed['mount_source'] != 'overlay' or
                observed['mount_point'] != str(root / 'merged') or observed['filesystem_magic'] != 0x794c7630 or
                observed['mount_id'] == native_mounts['merged']['mount_id'] or
                any(field.startswith(('shared:', 'master:', 'propagate_from:')) for field in observed['optional_fields'])):
            raise ValueError('The mounted private overlay was not independently observed')
        unmount = next(r for r in records if r['event'] == 'unmount' and r['cycle'] == cycle)
        if type(unmount.get('errno')) is not int or unmount['errno'] != 0 or unmount.get('flags') != 0:
            raise ValueError('An intended non-lazy unmount failed')
        actor = next(r for r in records if r['event'] == 'actor' and r['cycle'] == cycle)
        if (actor.get('uids') != [recorded['native_uid']] * 4 or actor.get('gids') != [recorded['native_gid']] * 4 or
                actor.get('groups') != 0 or actor.get('no_new_privs') != 1 or actor.get('death_signal') != int(signal.SIGKILL) or
                actor.get('wait_status') != 0 or actor.get('errno') != 0 or
                not integer(actor.get('inner_pid'), minimum=2) or not integer(actor.get('host_pid'), minimum=2) or
                actor.get('parent_host_pid') != supervisor['init_host_pid'] or
                any(actor.get(field) is not True for field in
                    ('drop_observed_before_open', 'terminal_observed', 'reaped', 'capabilities_zero'))):
            raise ValueError('The fully dropped native actor and its lifetime were not observed')
        if cycle == 1 and (actor.get('write_completed') is not True or actor.get('rename_completed') is not True):
            raise ValueError('The intended ordinary write and rename did not complete')
        if cycle == 2 and actor.get('remount_observed') is not True:
            raise ValueError('The ordinary remount observation did not complete')
    snapshots = {r['phase']: entries(r) for r in records if r['event'] in ('backing-snapshot', 'merged-snapshot')}
    lower = snapshots['lower-before']
    if set(lower) != {'', 'links', 'links/source', 'links/alias'}:
        raise ValueError('Unexpected lower fixture inventory')
    for name in ('links/source', 'links/alias'):
        item = lower[name]
        if not regular(item, LOWER) or (item['uid'], item['gid'], item['mode'], item['nlink']) != (0, 0, 0o666, 2):
            raise ValueError('The root-owned inert lower hardlinks differ')
    if object_identity(lower['links/source']) != object_identity(lower['links/alias']):
        raise ValueError('The fixed lower pair was not constructed as hardlinks')
    if object_identity(lower['']) != native_mounts['lower']['object']:
        raise ValueError('The lower snapshot differs from its backing mount observation')
    if (lower['links']['kind'], lower['links']['uid'], lower['links']['gid'], lower['links']['mode']) != ('directory', 0, 0, 0o777):
        raise ValueError('The fixed writable links directory differs')
    if lower != snapshots['lower-after-write'] or lower != snapshots['lower-after-remount']:
        raise ValueError('Stopped lower identity, bytes or metadata changed')
    upper = snapshots['upper-before']
    if set(upper) != {''} or (upper['']['uid'], upper['']['gid'], upper['']['mode']) != (recorded['native_uid'], recorded['native_gid'], 0o700):
        raise ValueError('The initial upper was not empty and owned by the ordinary actor')
    if object_identity(upper['']) != native_mounts['upper']['object']:
        raise ValueError('The upper snapshot differs from its backing mount observation')
    for phase in ('before-write', 'after-write', 'after-rename', 'after-remount'):
        if set(snapshots[phase]) != {'links', 'source', 'alias', 'renamed'}:
            raise ValueError('Incomplete merged-name observations')
    before, written, renamed, restarted = (snapshots[name] for name in
                                           ('before-write', 'after-write', 'after-rename', 'after-remount'))
    if (not regular(before['source'], LOWER) or not regular(before['alias'], LOWER) or
            object_identity(before['source']) != object_identity(before['alias']) or before['renamed']['errno'] != 2):
        raise ValueError('The ordinary pre-write fixture did not match')
    if not regular(written['source'], CHANGED) or not regular(renamed['source'], CHANGED):
        raise ValueError('The intended written bytes were not independently observed')
    if renamed['alias']['errno'] != 2 or renamed['renamed']['errno'] != 0 or renamed['renamed'].get('kind') != 'regular':
        raise ValueError('The intended rename did not have its observed pathname effect')
    for name in ('source', 'renamed'):
        if restarted[name]['errno'] or restarted[name].get('kind') != 'regular':
            raise ValueError('Required names were not observable after remount')
    if restarted['alias']['errno'] != 2:
        raise ValueError('The renamed-away path reappeared after remount')
    lower_object = object_identity(lower['links/source'])
    for phase, merged in (('upper-after-write', renamed), ('upper-after-remount', restarted)):
        stopped = snapshots[phase]
        for name in ('source', 'renamed'):
            native = stopped.get('links/' + name, {})
            if (native.get('errno') != 0 or native.get('kind') != 'regular' or
                    object_identity(native) == lower_object):
                raise ValueError('Stopped upper does not independently contain the observed ' + name + ': ' + phase)
    if not regular(snapshots['upper-after-write']['links/source'], CHANGED):
        raise ValueError('The intended changed source was not present in stopped upper')
    features = {
        'alias_content_after_write': regular(written['alias'], CHANGED),
        'alias_dev_ino_equal_after_write': written['alias']['errno'] == 0 and object_identity(written['source']) == object_identity(written['alias']),
        'alias_link_count_after_write': written['alias']['errno'] == 0 and written['source']['nlink'] == written['alias']['nlink'] == 2,
        'renamed_alias_content': regular(renamed['renamed'], CHANGED),
        'renamed_alias_dev_ino_equal': object_identity(renamed['source']) == object_identity(renamed['renamed']),
        'renamed_alias_link_count': renamed['source']['nlink'] == renamed['renamed']['nlink'] == 2,
        'merged_content_preserved_across_remount': all(restarted[name]['data_hex'] == renamed[name]['data_hex'] for name in ('source', 'renamed')),
        'merged_dev_ino_equal_across_remount': all(object_identity(restarted[name]) == object_identity(renamed[name]) for name in ('source', 'renamed')),
        'merged_link_counts_preserved_across_remount': all(restarted[name]['nlink'] == renamed[name]['nlink'] for name in ('source', 'renamed')),
        'stopped_upper_renamed_bytes_equal_merged_after_rename': snapshots['upper-after-write']['links/renamed']['data_hex'] == renamed['renamed']['data_hex'],
        'stopped_upper_renamed_bytes_equal_merged_after_remount': snapshots['upper-after-remount']['links/renamed']['data_hex'] == restarted['renamed']['data_hex'],
        'stopped_upper_source_bytes_equal_merged_after_remount': snapshots['upper-after-remount']['links/source']['data_hex'] == restarted['source']['data_hex'],
        'stopped_upper_observations_preserved_across_remount': snapshots['upper-after-write'] == snapshots['upper-after-remount'],
    }
    return {'features': features, 'mounts': native_mounts, 'lower_unchanged': True,
            'read_atime_excluded': 'The read-only observations can update access times; all other recorded fields are compared.'}


def cleanup_evidence(records, event, pin):
    if not records or records[-1].get('event') != 'supervisor' or type(event.get('status')) is not int:
        return False
    value = records[-1]
    if value.get('cleanup_observed') is not True:
        return False
    if value.get('child_started') is False:
        return value.get('status') == 'blocked' and event['status'] == 2
    return (value.get('child_started') is True and value.get('root') == pin and
            {'completed': 0, 'failed': 1}.get(value.get('status')) == event['status'] and
            all(value.get(key) is True for key in ('init_terminal_observed', 'init_reaped', 'init_killed_by_sigkill', 'no_children', 'outer_mounts_unchanged')))


def remove_empty_root(root, pin):
    value = root.lstat()
    if not stat.S_ISDIR(value.st_mode) or [value.st_dev, value.st_ino] != pin:
        raise ValueError('The private cleanup root changed identity')
    # Root-owned children were removed only by the fixed verified native walker.
    root.rmdir()


def run(work, recorded):
    work.mkdir(mode=0o700)
    work.chmod(0o700)
    report = {'format': 1, 'kind': 'native-overlayfs-alias-measurement', 'status': 'failed',
              'measurement_completed': False, 'context': recorded, 'commands': [], 'problems': [],
              'features': {name: None for name in FEATURE_NAMES}, 'private_root_removed': False,
              'scope': 'Fixed inert native files and ordinary native credentials; diagnostic observations only',
              'kernel': dict(zip(platform.uname()._fields, platform.uname())), **UNQUALIFIED}
    root = work / 'fixture'
    pin, before, native_event, records, tools, validated = None, None, None, [], [], None
    try:
        before = outer_snapshot(work, 'before')
        report['outer_before'] = before
        tools = [tool(Path(path)) for path in ('/usr/bin/cc', '/usr/bin/git', '/usr/bin/ldd', '/usr/bin/sudo', '/usr/bin/timeout')]
        tools.append(tool(Path(sys.executable), system=False))
        root.mkdir(mode=0o700)
        root.chmod(0o700)
        pin = identity(root)
        report['fixture_root'] = {'path': str(root), 'identity': pin, 'uid': os.getuid(), 'gid': os.getgid(), 'mode': 0o700}
        binary = work / 'overlay-probe'
        event = command(['/usr/bin/cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-O2',
                         str(HERE / 'probe.c'), '-o', str(binary)], work / 'build.log', 30)
        report['commands'].append(event)
        if event['status'] != 0:
            raise ValueError('The exact native probe failed to build')
        binary.chmod(0o500)
        tools.append(tool(binary, system=False))
        report['probe_sha256'] = digest(binary)
        event = command(['/usr/bin/ldd', str(binary)], work / 'loader.log', 10)
        report['commands'].append(event)
        if event['status'] != 0:
            raise ValueError('The exact probe loader closure is unavailable')
        tools.extend(tool(path) for path in libraries((work / 'loader.log').read_text()))
        write_new(work / 'tool-inventory.json', {'files': tools})
        native_event = command(['/usr/bin/sudo', '-n', '--', '/usr/bin/timeout', '-s', 'KILL', '80',
                                str(binary), str(root), str(recorded['native_uid']), str(recorded['native_gid'])],
                               work / 'native.log', 90)
        report['commands'].append(native_event)
        records = native_records(work / 'native.log')
        report['native_observations'] = records
        if records[-1].get('status') == 'blocked' and native_event['status'] == 2:
            report['status'] = 'blocked'
            raise ValueError('Required native capability is unavailable: ' + str(records[-1].get('stage')))
        validated = verify_native(records, native_event, recorded, pin, before, root)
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
                report['status'] = 'failed'
                report['problems'].append(str(error))
        safe = not (work / 'native.log').exists() if native_event is None else cleanup_evidence(records, native_event, pin)
        if os.path.lexists(root) and safe and report.get('outer_inputs_unchanged') is True:
            try:
                remove_empty_root(root, pin)
                report['private_root_removed'] = True
            except (OSError, ValueError) as error:
                report['problems'].append('Private fixture cleanup failed: ' + str(error))
        elif not os.path.lexists(root):
            report['private_root_removed'] = True
        if validated and report.get('outer_inputs_unchanged') is True and report['private_root_removed'] and not report['problems']:
            report.update(validated)
            report['measurement_completed'] = True
            report['status'] = 'completed'
        elif report['status'] != 'blocked' or not report['private_root_removed']:
            report['status'] = 'failed'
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
        print(json.dumps({'format': 1, 'kind': 'native-overlayfs-alias-measurement', 'status': 'blocked',
                          'measurement_completed': False, 'problems': [str(error)], **UNQUALIFIED}))
        return 2
    return run(args.work, recorded)


if __name__ == '__main__':
    raise SystemExit(main())
