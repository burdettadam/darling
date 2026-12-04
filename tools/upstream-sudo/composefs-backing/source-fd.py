#!/usr/bin/env python3
"""Exercise the fixed helper's required EROFS source-FD refusal boundary.

These are native Linux component controls, composed into authority.py before
its successful mounts. Test-only strace injection replaces the source-FD
syscall with a selected error. The trace must identify that exact operation;
an ordinal alone is never evidence. No production fault switch is added.

Fault semantics and tracer retirement follow the public strace manual:
https://man7.org/linux/man-pages/man1/strace.1.html (inject, kill-on-exit).
"""
import errno
import importlib.util
import os
from pathlib import Path
import re
import subprocess


HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


backing = load('composefs_source_fd_backing', HERE / 'run.py')
require, encoded = backing.require, backing.encoded
CASES = {'EINVAL': errno.EINVAL, 'EOPNOTSUPP': errno.EOPNOTSUPP, 'EIO': errno.EIO}
TRACE_SYSCALLS = 'fsopen,fsconfig,fsmount,move_mount,open_tree,mount,mount_setattr,flock,close'
MAX_RESULT = 48 * 1024
MAX_TRACE_DIAGNOSTIC = 8 * 1024


def validate_profile(value):
    require(isinstance(value, dict) and value.get('erofs_source_fd_required') is True and
            value.get('proc_source_fallback') is False and value.get('production_activation') is False and
            value.get('pre_6_15') is False and value.get('rhel9') is False and
            value.get('composefs_optional_features') == [],
            'helper does not require the fixed EROFS source-FD profile')


def refusal_trace(raw, name):
    """Bind an injected refusal to a live EROFS context and its locked image."""
    require(name in CASES and 0 < len(raw) <= backing.MAX_TRACE, 'invalid source-FD trace input')
    events, contexts, configurations, locks, injections = [], {}, [], [], []
    source, context, selected_pid = None, None, None
    source_closed = context_closed = False
    directory_closes = set()
    for line in raw.decode('utf-8').splitlines():
        match = re.fullmatch(r'(?:(?:\[pid\s+)?(\d+)\]?\s+)?([a-z_0-9]+)\((.*)\)\s+=\s+(.*)', line)
        require(match is not None, 'source-FD trace contains an incomplete or unrecognized event')
        pid, operation, arguments, returned = match.groups()
        require(pid is not None and int(pid) > 0, 'source-FD trace lacks its tracee identity')
        event = {'pid': pid, 'operation': operation, 'arguments': arguments, 'returned': returned}
        events.append(event)
        if '(INJECTED)' in line:
            injections.append(len(events) - 1)
        if operation == 'fsopen':
            require(arguments == '"erofs", FSOPEN_CLOEXEC' and returned.isdigit() and not contexts and
                    context is None, 'refusal opened an unexpected or repeated filesystem context')
            context, selected_pid = int(returned), pid
            require(context > 4, 'EROFS context unexpectedly occupies a standard or fixed directory descriptor')
            contexts[(pid, context)] = 'erofs'
        elif operation == 'fsconfig':
            option = re.fullmatch(r'(\d+), (FSCONFIG_[A-Z_]+), (.*)', arguments)
            require(option is not None and contexts.get((pid, int(option[1]))) == 'erofs',
                    'injected configuration is not associated with the live EROFS context')
            configurations.append(event)
            if len(configurations) == 1:
                require((option[2], option[3]) == ('FSCONFIG_SET_FLAG', '"ro", NULL, 0') and returned == '0',
                        'EROFS configuration did not begin with a successful readonly flag')
            else:
                selected = re.fullmatch(r'"source", NULL, (\d+)', option[3])
                require(len(configurations) == 2 and option[2] == 'FSCONFIG_SET_FD' and selected is not None and
                        re.fullmatch(r'-1 ' + name + r' \([^\n]*\) \(INJECTED\)', returned) is not None,
                        'refusal was not the selected source-FD error or attempted a later configuration')
                source = int(selected[1])
                require(source > 4 and source != context and (pid, source) in locks,
                        'rejected source-FD did not hold the observed shared image lock')
        elif operation == 'flock':
            lock = re.fullmatch(r'(\d+), LOCK_SH', arguments)
            if lock and returned == '0':
                locks.append((pid, int(lock[1])))
        elif operation == 'close':
            require(arguments.isdigit() and returned == '0', 'refusal descriptor retirement failed')
            descriptor = int(arguments)
            contexts.pop((pid, descriptor), None)
            locks = [locked for locked in locks if locked != (pid, descriptor)]
            if source is not None and pid == selected_pid:
                source_closed |= descriptor == source
                context_closed |= descriptor == context
                if descriptor in (3, 4):
                    directory_closes.add(descriptor)
        else:
            require(False, 'refusal attempted mount creation, attachment, or a mount operation: ' + operation)
    require(context is not None and source is not None and len(configurations) == 2 and
            len(injections) == 1 and events[injections[0]] == configurations[1] and
            source_closed and context_closed and directory_closes == {3, 4} and
            not contexts and all(event['pid'] == selected_pid for event in events),
            'injected source-FD refusal or descriptor retirement is incomplete')
    return {'sha256': backing.sha256(raw), 'bytes': len(raw), 'events': events,
            'injected_errno': CASES[name], 'injected_name': name,
            'source_fd_rejection_observed': True, 'source_fd': source, 'filesystem_context_fd': context,
            'proc_path_fallback_observed': False, 'mount_creation_or_attachment_observed': False,
            'image_descriptor_closed': True, 'filesystem_context_closed': True,
            'inherited_directories_closed': True}


def _invoke(probe, repo, digest, target, trace, name, mount_helper):
    command = ['/usr/bin/strace', '--kill-on-exit', '-qq', '-f', '-s', '256', '-e',
        'trace=' + TRACE_SYSCALLS, '-e', 'inject=fsconfig:error=' + name + ':when=2',
        '-o', str(trace), '/usr/bin/python3', '-I', '-B', str(HERE / 'mount-helper-fd-exec.py'),
        str(mount_helper), str(repo), str(target), digest]
    probe.serial += 1
    before = len(probe.commands)
    try:
        record = backing.erofs.tool(command, probe.commands,
            'composefs-' + str(probe.serial) + '-source-fd-' + name, backing.shared, timeout=20)
    except ValueError:
        require(len(probe.commands) == before + 1, 'injected helper lacks a terminal command record')
        record = probe.commands[-1]
        require(record.get('terminal_observed') is True and record.get('returncode') == 2,
                'injected helper did not return its fixed refusal status')
    return record


def _target_identity(path):
    descriptor = os.open(path, backing.native.DIRECTORY)
    try:
        state = os.fstat(descriptor)
        return {'identity': list(backing.shared.identity(state)),
                'mount_id': backing.native.mount_id(descriptor)}
    finally:
        os.close(descriptor)


def _trace_diagnostic(raw):
    text = raw.decode('utf-8', 'backslashreplace')
    low, high = 0, min(len(text), MAX_TRACE_DIAGNOSTIC)
    while low < high:
        middle = (low + high + 1) // 2
        if len(encoded(text[:middle])) <= MAX_TRACE_DIAGNOSTIC:
            low = middle
        else:
            high = middle - 1
    return {'sha256': backing.sha256(raw), 'bytes': len(raw),
            'text': text[:low], 'text_truncated': low != len(text)}


def _case(root, probe, repo, digest, name, mounted, result, mount_helper):
    target, trace = root / ('source-fd-' + name), root / ('source-fd-' + name + '.strace')
    target.mkdir(mode=0o700)
    before = _target_identity(target)
    outer = Path('/proc/self/mountinfo').read_bytes()
    result.update(target=str(target), target_before=before)
    result['before_lock'] = probe.call('object-lock', repo, digest)
    require(result['before_lock'].get('locked') is False, 'refusal began with a held image lock')
    try:
        record = _invoke(probe, repo, digest, target, trace, name, mount_helper)
    finally:
        # Own an unexpected successful attachment even when command/JSON/trace
        # validation fails. authority.py retires this shared ownership list.
        after = _target_identity(target)
        result['target_after'] = after
        if after['mount_id'] != before['mount_id']:
            mounted.append(target)
        result['after_lock'] = probe.call('object-lock', repo, digest)
    result['terminal'] = {'returncode': record['returncode'],
                          'terminal_observed': record['terminal_observed']}
    require(record['stdout'] == 'DSCM1 ERR ' + str(CASES[name]) + '\n',
            'dedicated helper did not return the exact fixed refusal record')
    result['helper'] = {'protocol': 'DSCM1', 'record': record['stdout'], 'ok': False, 'errno': CASES[name]}
    raw_trace = backing.read_regular(trace, backing.MAX_TRACE)
    # Keep bounded failure diagnostics before the strict parser can refuse an
    # unexpected event; the enclosing cleanup later removes the raw trace file.
    result['trace_diagnostic'] = _trace_diagnostic(raw_trace)
    result['trace'] = refusal_trace(raw_trace, name)
    del result['trace_diagnostic']['text']
    result['mounts_unchanged'] = Path('/proc/self/mountinfo').read_bytes() == outer
    result['target_unchanged'] = before == after
    result['target_empty'] = target not in mounted and not list(target.iterdir())
    result['image_lock_released'] = result['after_lock'].get('locked') is False
    result['status'] = 'completed'
    validate_case(result, name, digest)


def validate_case(value, name, digest):
    require(isinstance(value, dict) and value.get('status') == 'completed' and value.get('name') == name and
            value.get('injected_errno') == CASES[name] and type(value.get('injected_errno')) is int and
            all(value.get(key) is True for key in
                ('mounts_unchanged', 'target_unchanged', 'target_empty', 'image_lock_released')),
            'source-FD refusal did not preserve the target, mounts and image-lock lifetime')
    require(value.get('terminal') == {'returncode': 2, 'terminal_observed': True} and
            type(value['terminal']['returncode']) is int and value['terminal']['terminal_observed'] is True,
            'source-FD helper terminal refusal was not observed')
    helper = value.get('helper')
    require(isinstance(helper, dict) and set(helper) == {'protocol', 'record', 'ok', 'errno'} and
            helper.get('protocol') == 'DSCM1' and helper.get('record') == 'DSCM1 ERR ' + str(CASES[name]) + '\n' and
            helper.get('ok') is False and type(helper.get('errno')) is int and helper['errno'] == CASES[name],
            'source-FD helper did not preserve the selected native error')
    for phase in ('before_lock', 'after_lock'):
        lock = value.get(phase)
        require(isinstance(lock, dict) and lock.get('ok') is True and lock.get('command') == 'object-lock' and
                lock.get('digest') == digest and lock.get('locked') is False,
                'source-FD refusal retained or substituted the selected image lock')
    observation = value.get('trace')
    require(isinstance(observation, dict) and isinstance(observation.get('events'), list) and
            isinstance(observation.get('sha256'), str) and re.fullmatch('[0-9a-f]{64}', observation['sha256']) and
            type(observation.get('bytes')) is int and 0 < observation['bytes'] <= backing.MAX_TRACE and
            observation.get('injected_name') == name and type(observation.get('injected_errno')) is int and
            observation['injected_errno'] == CASES[name] and
            all(observation.get(key) is True for key in
                ('source_fd_rejection_observed', 'image_descriptor_closed', 'filesystem_context_closed',
                 'inherited_directories_closed')) and
            all(observation.get(key) is False for key in
                ('proc_path_fallback_observed', 'mount_creation_or_attachment_observed')),
            'source-FD refusal trace is incomplete')
    # Re-evaluate the actual structured syscall evidence at every receipt check.
    # Its exact original bytes are separately bound by the trace digest.
    lines = []
    for event in observation['events']:
        require(isinstance(event, dict) and set(event) == {'pid', 'operation', 'arguments', 'returned'} and
                (event['pid'] is None or isinstance(event['pid'], str) and event['pid'].isdigit()) and
                all(isinstance(event[key], str) and '\n' not in event[key] for key in
                    ('operation', 'arguments', 'returned')), 'source-FD trace event has an invalid shape')
        lines.append(('' if event['pid'] is None else event['pid'] + ' ') + event['operation'] + '(' +
                     event['arguments'] + ') = ' + event['returned'])
    replay = refusal_trace(('\n'.join(lines) + '\n').encode('utf-8'), name)
    require(all(observation.get(key) == replay[key] for key in replay if key not in ('sha256', 'bytes')),
            'source-FD trace conclusions disagree with the observed operations')
    require(isinstance(value.get('target_before'), dict) and value['target_before'] == value.get('target_after') and
            type(value['target_before'].get('mount_id')) is int and value['target_before']['mount_id'] > 0 and
            isinstance(value['target_before'].get('identity'), list) and len(value['target_before']['identity']) == 2 and
            all(type(part) is int for part in value['target_before']['identity']) and
            value['target_before']['identity'][0] >= 0 and value['target_before']['identity'][1] > 0,
            'source-FD target identity evidence differs')


def validate_result(value):
    require(isinstance(value, dict) and value.get('kind') == 'darling-composefs-source-fd-refusals' and
            value.get('status') == 'completed' and value.get('source_fd_contract_joined') is True and
            value.get('production_startup') is False and value.get('installed_helper_qualified') is False and
            isinstance(value.get('mount_helper_sha256'), str) and
            re.fullmatch('[0-9a-f]{64}', value['mount_helper_sha256']) and
            value.get('helper_binary_checked_before_after') is True and
            all(value.get(key) is False for key in backing.UNQUALIFIED) and
            isinstance(value.get('digest'), str) and re.fullmatch('[0-9a-f]{64}', value['digest']) and
            isinstance(value.get('cases'), dict) and set(value['cases']) == set(CASES),
            'source-FD refusal contract is incomplete or overclaims qualification')
    validate_profile(value.get('profile'))
    for name in CASES:
        validate_case(value['cases'][name], name, value['digest'])


def run_cases(root, probe, repo, image, mounted, *, mount_helper, helper_sha256):
    result = {'kind': 'darling-composefs-source-fd-refusals', 'status': 'failed',
        'source_fd_contract_joined': False, 'production_startup': False, 'installed_helper_qualified': False,
        'cases': {}, **backing.UNQUALIFIED}
    try:
        require(isinstance(mount_helper, Path) and mount_helper.is_absolute() and
                isinstance(helper_sha256, str) and re.fullmatch('[0-9a-f]{64}', helper_sha256),
                'invalid dedicated mount helper binding')
        require(backing.sha256(backing.read_regular(mount_helper, backing.MAX_PROBE)) == helper_sha256,
                'dedicated mount helper changed before native refusals')
        result['mount_helper_sha256'] = helper_sha256
        result['profile'] = probe.call('profile')
        validate_profile(result['profile'])
        digest = result['digest'] = image['digest']
        require(isinstance(digest, str) and re.fullmatch('[0-9a-f]{64}', digest), 'invalid refusal image digest')
        for name, number in CASES.items():
            row = result['cases'][name] = {'name': name, 'status': 'failed', 'injected_errno': number}
            _case(root, probe, repo, digest, name, mounted, row, mount_helper)
        require(backing.sha256(backing.read_regular(mount_helper, backing.MAX_PROBE)) == helper_sha256,
                'dedicated mount helper changed after native refusals')
        result['helper_binary_checked_before_after'] = True
        result.update(status='completed', source_fd_contract_joined=True)
        validate_result(result)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        result.update(status='failed', source_fd_contract_joined=False,
                      error=type(error).__name__ + ': ' + str(error))
    require(len(encoded(result)) <= MAX_RESULT, 'source-FD refusal receipt exceeds its transport bound')
    return result
