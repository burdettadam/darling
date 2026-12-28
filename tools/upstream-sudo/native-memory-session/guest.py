#!/usr/bin/env python3
"""Actual ordinary guest benchmarks with one native supervisor/event owner.

The native enrollment exterior is validated separately. Shared guest, capture,
slot and exec-return joins retain their established strict validators. This
profile confers no production image authorization or privilege qualification.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import signal
import stat
import sys
import tempfile
import traceback

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'initial-macho'))
import fixture as f
spec = importlib.util.spec_from_file_location('native_guest_worker', HERE / 'guest-worker.py')
worker_api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker_api)


def require(value, message):
    f.require(value, message)


def role_channels(actor, ready, raw):
    require(ready.get('native_supervisor_session') is True and ready.get('native_standard_escrow') is True and
            ready.get('host_pid') == actor.pid and
            ready.get('launchd_pid') == actor.launchd_pid, 'native startup launch differs')
    descriptors = ready.get('native_memory_channel_fds')
    require(isinstance(descriptors, list) and len(descriptors) == len(set(descriptors)) == 2 and
            all(type(fd) is int and fd > 2 for fd in descriptors), 'native channel inventory differs')
    observed = {}
    for fd in descriptors:
        path = Path('/proc', str(actor.pid), 'fd', str(fd))
        info = path.stat()
        require(stat.S_ISSOCK(info.st_mode) and os.readlink(path) == f'socket:[{info.st_ino}]',
                'native enrollment endpoint is not an actual socket')
        observed[(info.st_dev, info.st_ino)] = fd
    require(len(raw['bootstrap']) == 2, 'native enrollment has no complete channel roles')
    roles = []
    for endpoint in raw['bootstrap']:
        key = endpoint['device'], endpoint['inode']
        require(key in observed, 'native channel differs from actually issued endpoint')
        roles.append((observed[key], key[1]))
    require(roles[0] != roles[1], 'native channel roles alias')
    return tuple(roles)


def validate_standard_escrow(raw, case):
    escrows = raw['escrows']
    require(isinstance(escrows, list) and len(escrows) == 1,
            'native session did not issue exactly one standard-plan escrow')
    observed = escrows[0]
    fields = {'format', 'child_pid', 'process_identity', 'image_sequence', 'attempt',
              'plan_kind', 'open_mask', 'generation', 'wait_status'}
    require(isinstance(observed, dict) and set(observed) == fields and
            all(type(observed[key]) is int for key in fields) and observed['format'] == 6,
            'native standard-plan escrow receipt is incomplete or malformed')
    admits = [sample for sample in raw['samples'] if sample['phase'] == 2]
    require(len(admits) == 1 and len(raw['captures']) == 2,
            'native standard-plan escrow lacks its unique Admit and replacement capture')
    admit, capture = admits[0], raw['captures'][1]
    require(all(observed[key] == admit[key] for key in
                ('child_pid', 'process_identity', 'image_sequence', 'attempt')) and
            all(observed[key] == capture[key] for key in ('child_pid', 'process_identity', 'image_sequence')) and
            observed['generation'] == admit['generation'] == capture['generation'] and observed['generation'] > 0,
            'native standard-plan escrow crossed its exact image or transaction')
    # Verified ABI value from darlingserver/exec-startup.h:
    # dserver_exec_standard_plan_preserve = 1. The mask comes from actual Admit rows.
    require(observed['plan_kind'] == 1 and
            observed['open_mask'] == sum(1 << slot for slot, row in enumerate(admit['slots']) if row['present']) and
            observed['open_mask'] == (3 if case == f.contract.CLOSED_STDERR_CASE else 7),
            'native standard-plan escrow differs from the preserved Admit descriptions')
    status = observed['wait_status']
    require(0 <= status <= 0xffffffff and os.WIFSTOPPED(status) and os.WSTOPSIG(status) == signal.SIGTRAP and
            status >> 16 == 128,
            'native standard-plan escrow was not issued at a held native generation')
    return observed


def request(capture):
    return {key: capture[key] for key in ('format', 'child_pid', 'process_identity', 'image_sequence')}


def channel_retired(pid, inode):
    try:
        descriptors = list(Path('/proc', str(pid), 'fd').iterdir())
    except FileNotFoundError:
        return True
    for entry in descriptors:
        try:
            if os.readlink(entry) == f'socket:[{inode}]':
                return False
        except FileNotFoundError:
            continue
    return True


def project(raw, actor, roles, outer, loader, readonly, completed, closed=False):
    require(raw['actor_pid'] == actor.pid and raw['child_pid'] == actor.launchd_pid and
            len(raw['captures']) in (1, 2), 'native captures lost the exact launch')
    common = dict(actor_pid=actor.pid, child_pid=actor.launchd_pid,
        outer_actor_pid=outer[0], outer_child_pid=outer[1], source_identity=raw['source_identity'],
        source_executable=raw['source_executable'])
    captured = 'initial' in completed
    first = raw['captures'][0]
    # Successful native operations are recorded only after their authenticated
    # response completed. Closure remains false until nmg_close actually frees
    # the retained context; process observations are read independently below.
    initial = dict(format=1, scope='initial-selected-image', supervisor_pid=raw['pid'],
        channel_fd=roles[0][0], channel_inode=roles[0][1], request=request(first),
        request_credentials={'pid': actor.pid, 'uid': 1001, 'gid': 1001}, child_native_ids=[1001] * 4,
        memory_identity=first['memory_identity'], memory_access='write-only',
        source_uid=loader.st_uid, source_gid=loader.st_gid, source_mode=stat.S_IMODE(loader.st_mode),
        source_retained_before_launch='pin_launch' in completed, post_exec_source_matched=captured,
        force_override_never=captured, original_child_pidfd_bound=captured, held_image_unchanged=captured,
        private_proc_readonly=readonly, one_response_sent=captured, supervisor_memory_retired=closed,
        supervisor_source_retired=closed, supervisor_channel_retired=closed,
        actor_channel_eof=False, actor_memory_retired=False, **common)
    last = None
    if len(raw['captures']) == 2:
        replacement = raw['captures'][1]
        done = 'replacement' in completed
        last = dict(**request(replacement), outer_actor_pid=outer[0], outer_child_pid=outer[1],
            memory_identity=replacement['memory_identity'], memory_access='write-only', child_native_ids=[1001] * 4,
            private_proc_readonly=readonly, original_child_pidfd_bound=done, post_exec_source_matched=done,
            force_override_never=done, one_response_sent=done)
    transport = {key: common[key] for key in ('actor_pid', 'child_pid', 'source_identity', 'source_executable')}
    transport.update(format=2, scope='replacement-selected-image', process_identity=first['process_identity'],
        channel_fd=roles[1][0], channel_inode=roles[1][1], capture_count=len(raw['captures']) - 1,
        last_capture=last, actor_channel_eof=False, supervisor_memory_retired=closed,
        supervisor_source_retired=closed, supervisor_channel_retired=closed, runtime_qualified=False)
    slots = {}
    for observed in raw['samples']:
        require(observed['phase'] in (2, 3), 'native standard sample has an unknown phase')
        name = 'admit' if observed['phase'] == 2 else 'confirm'
        require(name not in slots, 'native standard phase was repeated')
        row = {key: observed[key] for key in ('format', 'child_pid', 'process_identity', 'image_sequence', 'attempt', 'phase')}
        row.update(scope='replacement-' + name + '-standard-slots', slots=observed['slots'],
            outer_actor_pid=outer[0], outer_child_pid=outer[1], source_identity=raw['source_identity'],
            source_executable=raw['source_executable'], private_proc_readonly=readonly,
            original_child_pidfd_bound='replacement' in completed, post_exec_source_matched='replacement' in completed,
            one_response_sent='replacement' in completed, quiescence_qualified=False, restricted_startup_qualified=False)
        slots[name] = row
    execution = dict(format=1, scope='ordinary-fixture-native-exec', tracer_pid=raw['pid'], tracer_tid=raw['tid'],
        events=[{key: row[key] for key in ('generation', 'child_pid', 'former_tid', 'wait_status')}
                for row in raw['events']],
        captures=[{key: row[key] for key in ('format', 'child_pid', 'process_identity', 'image_sequence',
                                           'generation', 'memory_identity')} for row in raw['captures']],
        samples=[{key: row[key] for key in ('phase', 'child_pid', 'process_identity', 'image_sequence',
                                          'attempt', 'generation', 'wait_status')} for row in raw['samples']],
        detach=raw['detach'],
        signal_mask_restored=raw['signal_mask_restored'], restricted_startup_qualified=False,
        continuous_quiescence_qualified=False, mach_observer_retirement_qualified=False, **common)
    return initial, transport, slots, execution


def check_runtime(runtime, loader_sha, kernel_sha):
    """Check the selected build without creating a supervisor session."""
    loader = runtime / f.contract.MLDR
    loader_ref = f.reference(f.contract.read_regular(loader))
    require(loader_ref['sha256'] == loader_sha, 'native loader differs from selected build')
    require(f.reference(f.contract.read_regular(runtime / 'bin/mldr')) == loader_ref,
            'installed loader copies differ')
    kernel_ref = f.reference(f.contract.read_regular(runtime / f.contract.KERNEL_LIBRARY))
    require(kernel_ref['sha256'] == kernel_sha, 'libsystem_kernel differs from selected build')
    return loader, loader_ref


def check_application(runtime, replacement_ref, *, sudo_version, plugin_sha, policy_path):
    """Validate installed application inputs before allocating any session resources."""
    program = f.contract.SUDO_TARGET if sudo_version else f.contract.PARSER_TARGET
    directory = f.contract.SUDO_DIRECTORY if sudo_version else f.contract.PARSER_DIRECTORY
    sys.path.insert(0, str(HERE.parent))
    try:
        delivery = f.load('native_guest_delivery', HERE.parent / 'delivery.py')
    finally:
        sys.path.pop(0)
    problems = []
    roots = [program['guest_path']]
    if sudo_version:
        plugin = '/usr/libexec/sudo/sudoers.so'
        roots.append(plugin)
        roots.extend('/' + name for name, mode in f.contract.PAM_PATHS.items() if mode != '0755')
    dependencies = delivery.inspect_dependencies([('runtime', runtime)], roots, problems)
    require(not problems, 'upstream application runtime dependencies: ' + '; '.join(problems))
    require(dependencies[program['guest_path']]['sha256'] == replacement_ref['sha256'],
            'runtime application differs from independently selected replacement')
    # Bind the selected startup images and any required PAM inputs. This is not a
    # claim that the complete installed runtime cohort is qualified.
    manifest = {'entries': {name: f.reference(f.contract.read_regular(runtime / name))
                            for name in f.contract.STARTUP_IMAGES}}
    library = f.contract.installed_images(
        [dict(path=q, type='file' if q in f.contract.STARTUP_IMAGES else 'directory', uid=0, gid=0,
              mode='0755') for q in f.contract.STARTUP_PATHS], manifest, runtime, application=True)
    if sudo_version:
        require(dependencies[plugin]['sha256'] == plugin_sha, 'policy plugin differs')
        rows = [dict(path=name, type='directory' if mode == '0755' else 'file', uid=0, gid=0, mode=mode)
                for name, mode in sorted(f.contract.PAM_PATHS.items())]
        for row in rows:
            if row['type'] == 'file':
                name = row['path']
                raw = f.contract.read_regular(runtime / name)
                require(f.reference(raw)['sha256'] == dependencies['/' + name]['sha256'], 'PAM input changed')
                manifest['entries'][name] = dict(kind='file', mode=0o444, **f.reference(raw))
        service = f.contract.read_regular(runtime / f.contract.PAM_SERVICE, 8192).decode()
        rows, data = f.contract.pam_inputs(rows, service, manifest, runtime)
        library = (library[0] + rows, {**library[1], **data})
    library = (library[0] + [dict(directory)], library[1])
    policy = f.contract.installed_policy(f.contract.read_regular(policy_path))
    return library, policy, dependencies


def run(options):
    payload = f.contract.PAYLOAD
    runtime = payload / 'runtime'
    loader, loader_ref = check_runtime(runtime, options.loader_sha, options.kernel_sha)
    replacement = options.replacement.read_bytes()
    replacement_ref = f.reference(replacement)
    require(replacement_ref['sha256'] == options.replacement_sha, 'replacement differs from independently selected bytes')
    parser_case = options.case in f.contract.PARSER_CASES
    sudo_version = options.case == f.contract.SUDO_CASE
    application = parser_case or sudo_version
    returning = options.case == f.contract.RETURNING_EXEC_CASE
    closed_stderr = options.case == f.contract.CLOSED_STDERR_CASE
    result = dict(name=options.case, profile='native-supervisor-session', production_qualified=False)
    if application:
        library, policy, result['upstream_dependency_closure'] = check_application(
            runtime, replacement_ref, sudo_version=sudo_version, plugin_sha=options.plugin_sha,
            policy_path=options.policy)
    else:
        library = f.contract.installed_library(
            [dict(path=q, type='file' if q == f.contract.SYSTEM_LIBRARY else 'directory', uid=0, gid=0,
                  mode='0755') for q in f.contract.SYSTEM_PATHS],
            (payload / 'runtime' / f.contract.SYSTEM_LIBRARY).read_bytes(),
            f.reference((payload / 'runtime' / f.contract.SYSTEM_LIBRARY).read_bytes()))
        policy = None
    proc, unused_mount = f.backing.private_proc(result)
    prefix = Path(tempfile.mkdtemp(prefix='darling-server-prefix-', dir='/tmp'))
    prefix_pin = os.open(prefix, f.native.DIRECTORY)
    os.fchown(prefix_pin, 1001, 1001)
    (prefix / 'mount').mkdir(mode=0o700)
    lower = Path(tempfile.mkdtemp(dir='/root')) / 'legacy-lower'
    lower.mkdir(mode=0o700)
    base = Path(tempfile.mkdtemp(dir='/root'))
    authority = f.load('native_session_authority', HERE.parent / 'composefs-backing/authority.py')
    commands = []
    fixture = authority.prepare(base, options.source_root, options.fixture_caller.read_bytes(), commands,
        regular_file_read=True, directory_enumeration=True, path_queries=True, replacement_image=replacement,
        installed_library=library, installed_policy=policy, visudo_parser=parser_case, sudo_version=sudo_version,
        installed_config=f.contract.installed_config(
            [dict(path='etc', type='symlink', uid=0, gid=0, mode='0777', target='private/etc'),
             dict(path='private/etc', type='directory', uid=0, gid=0, mode='0755')], options.config.read_bytes()))
    fixture.update(mount_helper=str(options.mount_helper),
                   mount_helper_sha256=f.reference(options.mount_helper.read_bytes())['sha256'])
    probe = f.backing.Probe(str(options.probe),
        dict(loader='/lib64/ld-linux-x86-64.so.2', library_path='/usr/lib/x86_64-linux-gnu:/usr/lib:/lib/x86_64-linux-gnu'), commands)
    inputs = f.startup.installation_fixture(base, fixture, probe, 'normal', 1001, 1001)
    root, image, target = inputs['installed'], inputs['image_path'], inputs['target']
    signed = payload / 'images/signed'
    signed_ref = f.reference(signed.read_bytes())
    loader_stat = loader.stat()
    worker = worker_api.NativeWorker(options.library, signed, signed_ref['sha256'])
    actor = None
    operation_error = None
    try:
        command = [str(payload / 'initial-macho-test'), '--installed', str(root / 'generation'),
            inputs['selection']['generation_id'], inputs['selection']['manifest_sha256'], str(image),
            inputs['image']['digest'], str(target), '1001', '1001', str(root), str(lower), str(prefix / 'mount'),
            '--initial-macho', str(loader), str(payload / 'runtime'), str(signed), signed_ref['sha256'], options.case,
            '--startup-pipe-streams', '--regular-file-read', '--directory-descriptions', '--directory-enumeration',
            '--path-queries', '--ordinary-replacement-closed-stderr' if closed_stderr else '--ordinary-replacement']
        if parser_case:
            command.append('--visudo-parser')
        elif sudo_version:
            command.append('--sudo-version')
        elif returning:
            command.append('--ordinary-returning-exec')
        worker.pin_launch(command[0], inputs['selection']['manifest_sha256'], loader, loader_ref['sha256'])
        actor = f.InitialActor(command, native_snapshot_descriptor=worker.snapshot_fd())
        initial = actor.receive()
        require(initial['phase'] == 'instance' and initial['host_pid'] == actor.pid and
                not any(key in initial for key in ('memory_owner_channel_fds', 'replacement_memory_owner_channel_fds')),
                'native bootstrap was replaced with inherited memory channels')
        selected = os.fstat(worker.snapshot_fd())
        instance = f.startup.instance_observation(actor, initial, 1001, 1001, f.startup.namespace_identity('self'),
            native_snapshot=(worker.snapshot_fd(), selected.st_dev, selected.st_ino))
        worker.bind(actor.pid, actor.launchd_pid)
        actor.release(b'M')
        worker.call('enroll')
        ready = actor.receive(seconds=35)
        raw = worker.state()
        roles = role_channels(actor, ready, raw)
        owner = f.server.owner_observation(actor, ready, initial, dict(target=target, legacy_lower=lower),
            prefix, 1001, 1001, instance['namespace'], startup_streams=True, initial_image_memory=True,
            replacement_memory=True, startup_null=True, native_enrollment=roles)
        flags = dict(startup_streams=True, regular_file_read=True, replacement_memory=True,
                     startup_null=True, native_enrollment=roles)
        external = f.observation_summary(initial, instance, ready, owner, **flags)
        f.validate_external(external, **flags)
        result['external'] = external
        result['native_startup'] = dict(instance=initial, instance_observation=instance,
                                       ready=ready, bootstrap=raw['bootstrap'])
        result['replacement_image'] = replacement_ref
        parts, images = f.startup.collection_view('a', 'b', inputs['parts'], inputs['built']['images'])
        probe.call('remove-ref', inputs['repo'], 'a')
        f.startup.gc_observation(probe, inputs['repo'], inputs['image']['digest'], parts, images, retained=True)
        identity_probe = f.server.FixtureMemoryOwner.__new__(f.server.FixtureMemoryOwner)
        identity_probe.proc_root = proc
        outer = (identity_probe._pidfd_identity(actor.pidfd)[0], identity_probe._pidfd_identity(actor.launchd_pidfd)[0])
        readonly = bool(os.statvfs('/proc').f_flag & os.ST_RDONLY)
        actor.release_startup_for_observation()
        worker.call('prepare')
        actor._native_exec_observer = worker  # No Python event selector or tracer is installed.
        actor.release(b'H')
        worker.call('initial')
        first, unused_transport, unused_slots, unused_execution = project(worker.state(), actor, roles, outer,
            loader_stat, readonly, worker.completed)
        markers = []
        if returning:
            controls = result['returning_exec_controls'] = {}
            markers = result['replacement_output'] = []
            controls['bind'] = actor.receive_returning_exec_stage(marker=f.RETURNING_EXEC_OUTPUT[0], seconds=10)
            markers.append(f.RETURNING_EXEC_OUTPUT[0])
            f.validate_returning_exec_stage(controls['bind'], 'returning-exec-bind', first)
            worker.call('hold_failure')
            actor.release_returning_exec(b'B')
            controls['bind_sent'] = actor.receive_returning_exec_stage(seconds=5)
            f.validate_returning_exec_stage(controls['bind_sent'], 'returning-exec-bind-sent', first)
            worker.call('exec_failure')
            controls['cancelled'] = actor.receive_returning_exec_stage(marker=f.RETURNING_EXEC_OUTPUT[1], seconds=10)
            markers.append(f.RETURNING_EXEC_OUTPUT[1])
            f.validate_returning_exec_controls(controls, first)
            current = worker.state()
            failure = dict(current['failure'])
            failure.update(format=1, scope='owned-native-execve-error-return', actor_pid=actor.pid,
                child_pid=actor.launchd_pid, tracer_pid=current['pid'], tracer_tid=current['tid'],
                source_identity=current['source_identity'], source_executable=current['source_executable'],
                outer_actor_pid=outer[0], outer_child_pid=outer[1], syscall_info_metadata_only=True,
                guest_transaction_qualified=False)
            result['native_exec_return_observation'] = failure
            f.validate_native_exec_return(failure, controls, first)
            actor.release_returning_exec(b'R')
        worker.call('replacement')
        observed, markers = actor.receive_replacement(name=options.case, prefix_markers=markers)
        result['native'] = f.validate_native_replacement(observed, markers, name=options.case,
            ordinary_user_exec=application, visudo_parser=parser_case, sudo_version=sudo_version,
            ordinary_returning_exec=returning)
        result['replacement_output'] = markers
        raw = worker.state()
        result['issued_standard_escrow'] = validate_standard_escrow(raw, options.case)
        worker.close()  # Native ownership must end before Actor waits or cleanup.
        first, transport, slots, execution = project(raw, actor, roles, outer, loader_stat, readonly, worker.completed, closed=True)
        first['actor_channel_eof'] = channel_retired(actor.pid, roles[0][1])
        retirement = f.server.InitialImageMemoryOwner.__new__(f.server.InitialImageMemoryOwner)
        retirement.proof = first
        retirement.observe_retirement(actor)
        result.update(initial_image_memory_handoff=first, replacement_image_memory_transport=transport,
                      replacement_standard_slots=slots, native_exec_observation=execution)
        f.server.validate_initial_image_memory_handoff(first, external, result['native']['initial_image_memory'], {'mldr': loader_ref})
        f.validate_replacement_capture(result['native'], transport)
        f.validate_replacement_standard_slots(slots, result['native'], transport, external, name=options.case)
        f.validate_native_exec_observation(execution, result['native'], first, transport, slots)
        if returning:
            f.validate_returning_exec_row(result)
        actor.kill_parent()
        terminal = actor.finish(-signal.SIGKILL)
        transport['actor_channel_eof'] = channel_retired(actor.pid, roles[1][1])
        f.validate_replacement_memory_transport(transport, external, first)
        f.server.close_case_actor(result, actor)
        actor = None
        require(result['all_children_reaped'] and terminal['terminal_stdout_empty'] and
                'FAIL initial Mach-O' not in terminal['stderr'], 'native-session guest did not retire cleanly')
        f.validate_terminal_stderr(terminal['stderr'], result['native']['startup_streams'])
        result.update(terminal=terminal, native_worker=raw, completed_native_calls=worker.completed)
        return result
    except BaseException as error:
        operation_error = error
        traceback.print_exc()
        try:
            result['failure_native_worker'] = worker.diagnostics()
        except BaseException as error:
            result['failure_native_worker_error'] = repr(error)
        if actor is not None:
            try:
                result['failure_actor'] = actor.diagnostics(collect_stderr=True)
            except BaseException as error:
                result['failure_actor_error'] = repr(error)
        print(json.dumps(result, sort_keys=True, default=str), flush=True)
        raise
    finally:
        # Preserve the original failure and every cleanup failure separately.
        # Actor teardown is forbidden while native event ownership remains.
        cleanup_errors = []
        native_closed = False
        try:
            worker.close()
            native_closed = True
        except BaseException as error:
            cleanup_errors.append({'operation': 'native-close', 'error': repr(error)})
        if native_closed and actor is not None:
            try:
                f.server.close_case_actor(result, actor)
            except BaseException as error:
                cleanup_errors.append({'operation': 'actor-close', 'error': repr(error)})
        for name, fd in (('private-proc', proc), ('prefix-pin', prefix_pin)):
            try:
                os.close(fd)
            except BaseException as error:
                cleanup_errors.append({'operation': name, 'error': repr(error)})
        if cleanup_errors:
            result['cleanup_errors'] = cleanup_errors
            print(json.dumps(result, sort_keys=True, default=str), flush=True)
            if operation_error is None:
                raise RuntimeError('native guest cleanup failed: ' + repr(cleanup_errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('library', 'replacement', 'fixture-caller'):
        parser.add_argument('--' + key, type=Path, required=True)
    parser.add_argument('--loader-sha', required=True, help='SHA-256 of the selected mldr build')
    parser.add_argument('--kernel-sha', required=True, help='SHA-256 of the selected libsystem_kernel.dylib build')
    parser.add_argument('--replacement-sha', required=True)
    parser.add_argument('--plugin-sha', help='signed sudoers.so digest for ordinary sudo')
    parser.add_argument('--case', default=f.contract.RETURNING_EXEC_CASE)
    parser.add_argument('--policy', type=Path, help='unchanged upstream sudoers.dist for upstream application profiles')
    parser.add_argument('--source-root', type=Path, default=HERE.parents[2])
    parser.add_argument('--mount-helper', type=Path, default=f.contract.PAYLOAD / 'mount-helper')
    parser.add_argument('--probe', type=Path, default=f.contract.PAYLOAD / 'composefs-probe')
    parser.add_argument('--config', type=Path, default=f.contract.PAYLOAD / 'config-plist')
    options = parser.parse_args()
    require((options.plugin_sha is not None) is (options.case == f.contract.SUDO_CASE),
            'only the sudo version profile requires a policy plugin digest')
    require(options.case in (f.contract.RETURNING_EXEC_CASE, f.contract.CLOSED_STDERR_CASE,
                             f.contract.SUDO_CASE, *f.contract.PARSER_CASES),
            'native profile requires an existing ordinary acceptance case')
    require((options.policy is not None) is (options.case in (f.contract.SUDO_CASE, *f.contract.PARSER_CASES)),
            'upstream application profiles require their exact distribution policy input')
    result = f.native.isolated(Path('/root'), {}, 1001, 1001,
        operation=lambda *unused: run(options), observation_seconds=180)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
