#!/usr/bin/env python3
"""Join selected Composefs images to the actual dormant Darling authority.

The trusted fixture owns upstream mounting and attached-mount lifetime. The C++
consumer validates policy/object association after capture and native drop; it
does not start Darling or supply a production selection/admission capability.
"""
import argparse
import ctypes
import json
import os
from pathlib import Path
import platform
import re
import resource
import signal
import stat
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent


def load(name, path):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


backing = load('composefs_authority_backing', HERE / 'run.py')
source_api = load('composefs_authority_sources', HERE.parent / 'erofs-backing/authority.py')
native, shared, erofs = backing.native, backing.shared, backing.erofs
require, encoded, sha256 = backing.require, backing.encoded, backing.sha256
read_regular = backing.read_regular
MAX_CONSUMER = source_api.MAX_CONSUMER
SOURCE_FILES = tuple(name for name in source_api.SOURCE_FILES if name not in (
    'tests/host/erofs_authority_test.cpp', 'tests/build-erofs-authority.sh')) + (
    'tests/host/composefs_authority_test.cpp', 'tests/build-composefs-authority.sh',
    'src/startup-composefs-generation.cpp', 'src/startup-composefs-coordinator.cpp',
    'src/startup-composefs-selection.cpp', 'src/startup-filesystem.cpp', 'src/process-startup-filesystem.cpp',
    'src/darlingserver.cpp', 'CMakeLists.txt', 'tests/run-startup-composefs-coordinator.sh',
    'tests/host/startup_composefs_coordinator_test.cpp', 'tests/host/startup_composefs_helper_test.c',
    'tests/run-startup-composefs-selection.sh', 'tests/host/startup_composefs_selection_test.cpp',
    'tests/run-startup-filesystem.sh', 'tests/host/startup_filesystem_test.cpp')
SOURCE_DIRECTORIES = source_api.SOURCE_DIRECTORIES
COLLIDING_GENERATION = 'c' * 32
GENERATIONS = (('a', 'a'), ('b', 'b'), ('policy-only', 'a'))


def source_names(checkout):
    return source_api.source_names(checkout, files=SOURCE_FILES)


def source_files(checkout):
    return source_api.source_files(checkout, files=SOURCE_FILES)


def source_identity(checkout):
    return source_api.source_identity(checkout, files=SOURCE_FILES)


def validate_contract(value):
    source_api.validate_contract(value)


def validate_observations(value, entry_counts, *, withdrawal=False):
    require(isinstance(value, dict) and value.get('runtime_admitted') is False and
            value.get('descriptors_retired') is True and type(value.get('checks')) is int and
            value['checks'] > 0, 'authority assertions or descriptor retirement are incomplete')
    if withdrawal:
        require(value.get('confinement_loss_refused') is True and value.get('sticky_withdrawal') is True,
                'authority did not remain withdrawn after confinement loss')
        return
    require(value.get('entry_counts') == entry_counts and value.get('idle_backing_descriptors') == 2 and
            all(value.get(key) is True for key in ('explicit_guest_policy_enforced',
                'shared_paths_and_descriptions', 'cross_generation_refused', 'policy_only_isolation',
                'old_description_lifetime')) and type(value.get('native_fid_collision_observed')) is bool,
            'authority did not demonstrate every required policy, identity and lifetime join')


def validate_transition_observations(value, entry_count):
    require(isinstance(value, dict) and value.get('runtime_admitted') is False and
            value.get('production_startup') is False and type(value.get('checks')) is int and
            value['checks'] > 0 and type(value.get('entry_count')) is int and
            value['entry_count'] == entry_count and type(value.get('idle_backing_descriptors')) is int and
            value['idle_backing_descriptors'] == 1 and all(value.get(key) is True for key in
                ('descriptors_retired', 'explicit_guest_policy_enforced', 'shared_paths_and_descriptions',
                 'native_transition_completed', 'signal_mask_restored')),
            'capture/drop component did not demonstrate every required transition and authority behavior')


def terminal_transition(command, environment, *, seconds=15):
    """Observe the fixed wrong-image transition's terminal failure and reap it."""
    require(0 < seconds <= 15, 'invalid terminal transition deadline')
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        env=environment, cwd='/', close_fds=True, bufsize=0)
    descriptor, reaped = None, False
    try:
        descriptor = os.pidfd_open(process.pid)
        output, error = process.communicate(timeout=seconds)
        reaped = True
        require(len(output) <= 65536 and len(error) <= 65536, 'terminal transition output exceeds bound')
        require(process.returncode == 71 and not output,
                'wrong-image transition did not terminate with EX_OSERR before readiness')
        return {'wrong_image_digest': True, 'returncode': process.returncode,
                'stdout': output.decode(), 'stderr': error.decode(), 'child_reaped': True,
                'runtime_admitted': False, 'production_startup': False}
    finally:
        try:
            if not reaped:
                if process.poll() is None:
                    try:
                        if descriptor is None:
                            process.kill()
                        else:
                            signal.pidfd_send_signal(descriptor, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                process.communicate(timeout=5)
        finally:
            if descriptor is not None:
                os.close(descriptor)
            for stream in (process.stdout, process.stderr):
                if stream is not None:
                    stream.close()


def selected_policy(generation, destination):
    """Make a test-only policy copy that deliberately reuses a generation ID.

    Production publisher output remains untouched. The selected digest binds
    these new fixture bytes; this copy is not a production publication result.
    Reuse of the explicit ID makes image/policy key-domain mistakes observable.
    """
    destination.mkdir(mode=0o700)
    (destination / 'metadata').mkdir(mode=0o700)
    original = read_regular(generation / 'generation.json')
    manifest = json.loads(original)
    original_id = manifest['generation_id']
    manifest['generation_id'] = COLLIDING_GENERATION
    selected = encoded(manifest)
    shared.write_new(destination / 'generation.json', selected, 0o600)
    shared.write_new(destination / 'input.json', read_regular(generation / 'input.json'), 0o600)
    for source in sorted((generation / 'metadata').iterdir()):
        shared.write_new(destination / 'metadata' / source.name, read_regular(source), 0o600)
    require(read_regular(generation / 'generation.json') == original,
            'test policy copy changed the production publication')
    return {'directory': destination, 'generation_id': COLLIDING_GENERATION,
            'manifest_sha256': sha256(selected), 'original_generation_id': original_id,
            'original_manifest_sha256': sha256(original), 'test_only_policy_copy': True}


def cleanup_object_limit(payload, *, regular_file_read=False, directory_enumeration=False, path_queries=False,
                         replacement_image=None, installed_library=None, installed_config=None,
                         installed_policy=None, visudo_parser=False, sudo_version=False, disk_image_parser=False,
                         pam_stat_manifest=None):
    """Budget outer cleanup from authored growth before any fixture is created."""
    limit = native.OBJECT_LIMIT
    baseline_contents, selected_contents = set(), set()
    for label, generation in GENERATIONS:
        baseline, original, _ = backing.fixture_module.authored(payload, generation, authority=True,
            regular_file_read=regular_file_read)
        selected, contents, _ = backing.fixture_module.authored(payload, generation, authority=True,
            regular_file_read=regular_file_read, directory_enumeration=directory_enumeration,
            path_queries=path_queries, replacement_image=replacement_image,
            installed_library=installed_library, installed_config=installed_config,
            installed_policy=installed_policy, visudo_parser=visudo_parser, sudo_version=sudo_version,
            disk_image_parser=disk_image_parser, pam_stat_manifest=pam_stat_manifest)
        growth = len(selected['entries']) - len(baseline['entries'])
        require(growth >= 0, 'negative authored fixture growth')
        # Every generation has a stage and publication; a/b also project a
        # native tree. Per-tree inventories retain the ordinary object bound.
        limit += growth * (2 if label == 'policy-only' else 3)
        if label != 'policy-only':
            baseline_contents.update(original.values())
            selected_contents.update(contents.values())
    # Both images share one ComposeFS repository. Each distinct new payload
    # can add one objects/xx/<digest suffix> file and at most one shard.
    # Inline data and shard collisions can only reduce that count.
    return limit + 2 * len(selected_contents - baseline_contents)


def cleanup_roots(root, pin, generations, generation_pin, limit):
    """Keep the shared object budget and inventory each pinned tree within 64 MiB."""
    if generations is not None:
        # Previously the three generation directories lived directly under root.
        # Charge every original path once, excluding only the new container itself.
        require(generation_pin is not None and shared.identity(root.lstat()) == shared.identity(os.fstat(pin)),
                'cleanup root pin unavailable or replaced')
        count = len(native.inventory(generations, object_limit=limit))
        limit -= count - 1
        native.inventory(root, object_limit=limit)
        native.cleanup(generations, generation_pin, object_limit=count)
        require(not generations.exists(), 'generation fixture survived cleanup')
    native.cleanup(root, pin, object_limit=limit)
    require(not root.exists(), 'authority fixture survived cleanup')


def prepare(root, checkout, payload, commands, *, generation_root=None,
            regular_file_read=False, directory_enumeration=False,
            path_queries=False, replacement_image=None, installed_library=None, installed_config=None,
            installed_policy=None, visudo_parser=False, sudo_version=False, disk_image_parser=False,
            pam_stat_manifest=None):
    code = root / 'code'
    code.mkdir(mode=0o700)
    for name in shared.spec.PROGRAMS:
        path = code / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        shared.write_new(path, read_regular(checkout / name), 0o644)
    publisher, producer = (code / name for name in shared.spec.PROGRAMS[:2])
    result = {'generations': {}, 'commands': commands}
    for label, source_generation in GENERATIONS:
        base = (generation_root if generation_root is not None else root) / label
        base.mkdir(mode=0o700)
        policy, contents, expected = backing.fixture_module.authored(payload, source_generation, authority=True,
            regular_file_read=regular_file_read, directory_enumeration=directory_enumeration,
            path_queries=path_queries, replacement_image=replacement_image,
            installed_library=installed_library, installed_config=installed_config,
            installed_policy=installed_policy, visudo_parser=visudo_parser, sudo_version=sudo_version,
            disk_image_parser=disk_image_parser, pam_stat_manifest=pam_stat_manifest)
        if label == 'policy-only':
            for entry in policy['entries']:
                if entry['path'] == 'private/config':
                    entry.update(uid=1000, gid=889)
            expected['private/config'].update(guest_uid=1000, guest_gid=889)
        # Component placement is fixture authorship; guest entries retain their
        # declared values, literal links and explicit regular alias group.
        catalogs = {'core': policy['entries']}
        stage, declarations = erofs.author_stage(base, catalogs, contents, shared)
        complete = shared.cli(producer, ['--staging', str(stage), '--declarations', str(declarations),
            '--staging-id', sha256(('composefs-authority:' + str(base)).encode('ascii'))[:32]],
            0, commands, 'complete-composefs-authority-' + label)
        require(complete.get('completed') is True and complete.get('status') == 'completed-unadmitted',
                'authored installation envelope did not complete')
        store = base / 'generations'
        store.mkdir(mode=0o700)
        publication = shared.cli(publisher, ['--staging', str(stage), '--store', str(store)],
                                 0, commands, 'publish-composefs-authority-' + label)
        published = Path(publication['generation_path'])
        require(published.parent == store and published.name == 'generation-' + publication['generation_id'] and
                publication.get('published') is True and publication.get('selected') is False and
                publication.get('native_root_protection_observed') is True and
                publication.get('development_untrusted') is False,
                'production publisher did not create the protected unselected fixture')
        manifest_raw = read_regular(published / 'generation.json')
        manifest = json.loads(manifest_raw)
        require(manifest['entries'] == sorted(policy['entries'], key=lambda value: value['path']) and
                manifest['root'] == backing.fixture_module.ROOT_POLICY and
                manifest['regular_aliases'] == backing.fixture_module.ALIASES and
                manifest['input_sha256'] == complete['image_sha256'] and
                sha256(manifest_raw) == publication['manifest_sha256'] and
                all(item.get(key) is False for item in (complete, publication, manifest)
                    for key in shared.spec.UNQUALIFIED), 'published policy differs from fixture authorship')
        selection = selected_policy(published, base / 'selected-policy')
        row = {'selection': selection, 'expected': expected, 'publication': publication,
               'published_manifest': manifest_raw, 'published_directory': published}
        if label != 'policy-only':
            row['tree'] = base / 'projection'
            row['projection'] = backing.fixture_module.project(row['tree'], contents, expected)
        result['generations'][label] = row
    return result


def observe_actor(initial, roots, uid, gid, *, native_transition=False):
    expected = 1 if native_transition else 2
    require(len(roots) == expected and (initial.get('native_transition') is True if native_transition
            else 'native_transition' not in initial), 'consumer readiness mode differs from selected component')
    retained = initial.get('root_fds')
    require(isinstance(retained, list) and len(retained) == expected and len(set(retained)) == expected and
            all(type(value) is int and value > 2 for value in retained) and
            initial.get('root_fd') == retained[0] and type(initial.get('retained_descriptors')) is int and
            initial['retained_descriptors'] == expected and initial.get('dumpable') == 0,
            'consumer did not retain the exact selected confined root capabilities')
    base = Path('/proc') / str(initial['host_pid']) / 'fd'
    observed = sorted(int(name) for name in os.listdir(base))
    require(observed == sorted([0, 1, 2] + retained), 'consumer retained unexpected descriptors before release')
    targets = [os.readlink(base / str(descriptor)) for descriptor in retained]
    require(targets == [str(root) for root in roots], 'retained root targets differ from selected mounts')
    siblings = []
    for root, descriptor in zip(roots, retained):
        siblings.append(native.sibling(uid, gid, root, {**initial, 'root_fd': descriptor}))
    return {'descriptors': observed, 'root_targets': targets, 'backing_roots': expected,
            'no_data_descriptor_before_release': True, 'siblings': siblings}


def bounded_namespace_result(result, startup):
    limit = 250 * 1024
    size = len(encoded(result))
    smallest_attempt = None
    if size > limit and 'startup' in result:
        # Preserve the exact component receipts and all join outcomes. Only
        # startup provenance already supported by the decoder can be regrouped.
        budget = len(encoded(result['startup'])) - (size - limit)
        if budget > 0:
            candidate = startup.fit_startup_details(result['startup'], budget)
            attempt = {**result, 'startup': candidate}
            smallest_attempt = len(encoded(attempt))
            if smallest_attempt <= limit:
                return attempt
    if size > limit:
        # A refused receipt cannot reach the parent. Keep only fixed fields
        # and standalone canonical sizes in the 1024-byte child failure frame.
        status = result.get('status')
        components = ('startup', 'source_fd_contract', 'server_startup', 'initial_macho')
        flags = ('initial_macho_joined', 'all_children_reaped', 'mounts_removed', 'private_proc_removed')
        context = {
            'prior_status': status if status in ('completed', 'blocked', 'failed') else None,
            'component_bytes': {key: len(encoded(result[key])) if key in result else None for key in components},
            **{key: result[key] if type(result.get(key)) is bool else None for key in flags}}
        if smallest_attempt is not None:
            context['smallest_attempt_bytes'] = smallest_attempt
        child_state = result.get('unexpected_child_state')
        if type(child_state) is str and child_state in ('no-status-ready', 'status-collected'):
            context['unexpected_child_state'] = child_state
        raise ValueError(f'authority namespace receipt exceeds transport bound: {size} > {limit} bytes; '
                         'diagnostics=' + encoded(context).decode('ascii').rstrip('\n'))
    return result


def namespace_run(root, fixture, uid, gid):
    result = {'status': 'failed', 'all_children_reaped': False, 'mounts_removed': False,
              'private_proc_verified': False, 'private_proc_removed': False,
              'authority_joined': False, 'capture_drop_joined': False, 'startup_owner_joined': False,
              'source_fd_contract_joined': False, 'startup_coordinator_joined': False,
              'installed_selector_joined': False,
              'commands': [], **backing.UNQUALIFIED}
    if 'server_startup' in fixture:
        result['server_startup_joined'] = False
    if 'initial_macho' in fixture:
        result.update(initial_macho_joined=False, macho_initial_execution_qualified=False)
    mounted, inherited, inherited_mount = [], None, None
    startup = None
    try:
        require('initial_macho' not in fixture or 'server_startup' in fixture,
                'initial Mach-O namespace requires the actual Server fixture')
        inherited, inherited_mount = backing.private_proc(result)
        probe = backing.Probe(fixture['probe'], fixture['runtime'], result['commands'])
        profile = probe.call('profile')
        backing.validate_profile(profile)
        repo = root / 'repository'
        generations = fixture['generations']
        built = probe.call('build', repo, generations['a']['tree'], generations['b']['tree'])
        result.update(profile=profile, build=built, mounts={}, image_native={})
        source_fd = load('composefs_source_fd_contract', HERE / 'source-fd.py')
        result['source_fd_contract'] = source_fd.run_cases(root, probe, repo, built['images']['a'], mounted,
            mount_helper=fixture['mount_helper'], helper_sha256=fixture['mount_helper_sha256'])
        source_fd.validate_result(result['source_fd_contract'])
        roots = [root / 'mounted-a', root / 'mounted-b']
        arguments = []
        for label, target in zip(('a', 'b'), roots):
            image = built['images'][label]
            require(re.fullmatch('[0-9a-f]{64}', image['digest']) and image['ref'] == label and
                    image['format'] == {'composefs_version': 1, 'erofs_block_size': 4096},
                    'upstream image selection or format differs')
            verity = image['verity']
            require(verity['digest'] == image['digest'] and verity['descriptor_version'] == 1 and
                    verity['hash_algorithm'] == 'sha256' and verity['block_size'] == 4096 and
                    verity['salt_size'] == 0 and verity['descriptor_digest_matches'] is True,
                    'upstream image fs-verity descriptor differs')
            mounted_result = backing.compose_mount(probe, repo, image['digest'], target, mounted,
                                                     root / ('mount-' + label + '.strace'))
            require(mounted_result['helper']['ok'] and mounted_result['helper']['digest'] == image['digest'] and
                    mounted_result['trace']['source_fd_observed'] and
                    not mounted_result['trace']['proc_path_fallback_observed'],
                    'required source-FD Composefs mount refused')
            result['mounts'][label] = mounted_result
            image_path = backing.object_path(repo, image['object_path'])
            observed = image_path.lstat()
            result['image_native'][label] = {'uid': observed.st_uid, 'gid': observed.st_gid,
                'mode': format(stat.S_IMODE(observed.st_mode), '04o'), 'links': observed.st_nlink,
                'size': observed.st_size, 'image_verity_digest': image['digest']}
            selected = generations[label]['selection']
            arguments.extend([str(selected['directory']), selected['generation_id'], selected['manifest_sha256'],
                              str(image_path), image['digest'], str(target)])
        third = generations['policy-only']['selection']
        command = [fixture['runtime']['loader'], '--library-path', fixture['runtime']['library_path'],
                   str(fixture['consumer'])] + arguments + [str(uid), str(gid), '--policy-only',
                   str(third['directory']), third['manifest_sha256']]
        environment = {'PATH': '/usr/bin:/bin', 'LC_ALL': 'C', 'LANG': 'C'}
        result['command'] = command
        observer = lambda actor: observe_actor(actor, roots, uid, gid)
        result['actor'] = native.child(lambda: os.execve(command[0], command, environment), uid, gid, observer)
        observations = result['actor']['observations']
        entry_counts = [len(json.loads(generations[label]['published_manifest'])['entries']) for label in ('a', 'b')]
        validate_observations(observations, entry_counts)
        withdrawal = command + ['--confinement-loss']
        result['confinement_loss_actor'] = native.child(
            lambda: os.execve(withdrawal[0], withdrawal, environment), uid, gid, observer)
        lost = result['confinement_loss_actor']['observations']
        validate_observations(lost, entry_counts, withdrawal=True)
        result['confinement_loss_continuous_confidentiality_claimed'] = False
        transition = [fixture['runtime']['loader'], '--library-path', fixture['runtime']['library_path'],
                      str(fixture['consumer']), '--native-transition'] + arguments[:6] + [str(uid), str(gid)]
        result['transition_command'] = transition
        transition_observer = lambda actor: observe_actor(actor, roots[:1], uid, gid, native_transition=True)
        result['capture_drop_actor'] = native.child(
            lambda: os.execve(transition[0], transition, environment), uid, gid, transition_observer)
        validate_transition_observations(result['capture_drop_actor']['observations'], entry_counts[0])
        wrong_image = transition + ['--wrong-image-digest']
        result['wrong_image_command'] = wrong_image
        result['wrong_image_actor'] = terminal_transition(wrong_image, environment)
        # The trusted supervisor retains attached mounts until all consumers
        # have retired; no detached-root-only GC guarantee is claimed.
        for target in reversed(roots):
            backing.unmount(target, mounted)
        startup = load('composefs_authority_startup', HERE / 'startup.py')
        result['startup'] = startup.run_cases(root, fixture, uid, gid)
        startup.validate_result(result['startup'])
        if 'server_startup' in fixture:
            server = load('composefs_authority_actual_server', HERE / 'server.py')
            result['server_startup'] = server.run_case(root, fixture, uid, gid,
                memory_proc_root=inherited if fixture['server_startup'].get('counted_read_fixture', False) else None)
            server.validate_result(result['server_startup'],
                counted_read=fixture['server_startup'].get('counted_read_fixture', False))
        if 'initial_macho' in fixture:
            initial = backing.vm.initial_macho_fixture()
            result['initial_macho'] = initial.run_cases(root, fixture, uid, gid,
                memory_proc_root=inherited if fixture['initial_macho'].get('regular_file_read', False) else None,
                ordinary_replacement=fixture['initial_macho'].get('ordinary_replacement', False),
                ordinary_replacement_closed_stderr=fixture['initial_macho'].get('ordinary_replacement_closed_stderr', False),
                ordinary_context_lifecycle=fixture['initial_macho'].get('ordinary_context_lifecycle', False),
                ordinary_inverse_lifetime=fixture['initial_macho'].get('ordinary_inverse_lifetime', False),
                ordinary_replacement_refusal=fixture['initial_macho'].get('ordinary_replacement_refusal', False),
                ordinary_returning_exec=fixture['initial_macho'].get('ordinary_returning_exec', False))
            initial.validate_result(result['initial_macho'], fixture['initial_macho'])
        result.update(authority_joined=True, status='completed')
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        result.update(status='blocked' if isinstance(error, native.Blocked) else 'failed',
                      error=type(error).__name__ + ': ' + str(error))
    finally:
        for target in list(reversed(mounted)):
            try:
                backing.unmount(target, mounted)
            except (OSError, ValueError) as error:
                result.update(status='failed', cleanup_error=str(error))
        result['mounts_removed'] = not mounted
        try:
            pid, _ = os.waitpid(-1, os.WNOHANG)
        except ChildProcessError:
            result['all_children_reaped'] = True
        if not result['all_children_reaped']:
            # Either return means retirement was incomplete before this check.
            # Keep the observation even if procfs teardown replaces cleanup_error.
            result['unexpected_child_state'] = 'no-status-ready' if pid == 0 else 'status-collected'
            result.update(status='failed', cleanup_error='namespace retained an unexpected child')
        if inherited is not None:
            try:
                native.checked(native.LIBC.umount2(ctypes.c_char_p(b'/proc'), 0), 'authority private procfs unmount')
                restored = os.open('/proc', native.DIRECTORY)
                try:
                    require(native.mount_id(restored) == inherited_mount, 'private procfs did not retire')
                finally:
                    os.close(restored)
                result['private_proc_removed'] = True
            except (OSError, ValueError) as error:
                result.update(status='failed', cleanup_error='private procfs: ' + str(error))
            os.close(inherited)
    result['capture_drop_joined'] = result['status'] == 'completed' and all(result[key] is True for key in
        ('authority_joined', 'mounts_removed', 'all_children_reaped', 'private_proc_verified', 'private_proc_removed'))
    result['startup_owner_joined'] = result['capture_drop_joined'] and \
        result.get('startup', {}).get('startup_owner_joined') is True
    result['source_fd_contract_joined'] = result['startup_owner_joined'] and \
        result.get('source_fd_contract', {}).get('source_fd_contract_joined') is True
    result['startup_coordinator_joined'] = result['source_fd_contract_joined'] and \
        result.get('startup', {}).get('startup_coordinator_joined') is True
    result['installed_selector_joined'] = result['startup_coordinator_joined'] and \
        result.get('startup', {}).get('installed_selector_joined') is True
    if 'server_startup' in fixture:
        result['server_startup_joined'] = result['installed_selector_joined'] and \
            result.get('server_startup', {}).get('server_startup_joined') is True
    if 'initial_macho' in fixture:
        result['initial_macho_joined'] = result.get('server_startup_joined') is True and \
            result.get('initial_macho', {}).get('initial_macho_joined') is True
        result['macho_initial_execution_qualified'] = result['initial_macho_joined'] and \
            result.get('initial_macho', {}).get('macho_initial_execution_qualified') is True
    backing.compact_command_duplicates(result)
    return bounded_namespace_result(result, startup)


def run(args):
    server_options = [getattr(args, name, None) for name in
        ('server_startup_test', 'server_startup_sha256', 'server_startup_receipt', 'server_startup_receipt_sha256')]
    server_enabled = any(value is not None for value in server_options)
    initial_options = [getattr(args, name, None) for name in
        ('initial_macho_binding', 'initial_macho_binding_sha256')]
    initial_enabled = any(value is not None for value in initial_options)
    retained_enabled = getattr(args, 'retained_memory_probe', False)
    source_options = {'committed': False, 'authority': True, 'server_startup': server_enabled,
                      'initial_macho': initial_enabled, 'retained_memory': retained_enabled}
    result = {'kind': 'darling-composefs-authority-native', 'status': 'blocked', 'nonce': args.nonce,
        'source_digest': args.source_digest, 'authority_source_digest': args.authority_source_digest,
        'server_commit': args.server_commit, 'consumer_sha256': args.consumer_sha256,
        'mount_helper_sha256': args.mount_helper_sha256,
        'probe_sha256': args.probe_sha256, 'probe_runtime_sha256': args.probe_runtime_sha256,
        'payload_sha256': args.payload_sha256, 'actor_uid': args.actor_uid, 'actor_gid': args.actor_gid,
        'root_fixture_removed': False, 'all_children_reaped': False, 'outer_mounts_unchanged': False,
        'private_proc_verified': False, 'private_proc_removed': False, 'authority_joined': False,
        'capture_drop_joined': False, 'startup_owner_joined': False, 'source_fd_contract_joined': False,
        'startup_coordinator_joined': False, 'installed_selector_joined': False,
        **backing.UNQUALIFIED}
    if server_enabled:
        result['server_startup_joined'] = False
    if initial_enabled:
        result.update(initial_macho_joined=False, macho_initial_execution_qualified=False,
                      initial_macho_binding_sha256=getattr(args, 'initial_macho_binding_sha256', None))
    root = pin = generations = generation_pin = None
    cleanup_limit = native.OBJECT_LIMIT
    try:
        require(sys.flags.isolated and sys.dont_write_bytecode and platform.machine() == 'x86_64',
                'authority requires isolated Python on x86_64')
        require(not server_enabled or all(value is not None for value in server_options),
                'actual Server startup requires the complete binary/receipt invocation')
        require(not initial_enabled or (server_enabled and all(value is not None for value in initial_options)),
                'initial Mach-O requires Server startup and a complete binding invocation')
        require(type(retained_enabled) is bool and (not retained_enabled or initial_enabled),
                'retained-memory source profile requires initial Mach-O')
        if server_enabled:
            require(all(isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) for value in
                (args.server_startup_sha256, args.server_startup_receipt_sha256)),
                'invalid actual Server binary or receipt digest')
        if initial_enabled:
            require(args.initial_macho_binding == Path(backing.vm.INITIAL_MACHO_DIRECTORY) / 'binding.json' and
                    isinstance(args.initial_macho_binding_sha256, str) and
                    re.fullmatch('[0-9a-f]{64}', args.initial_macho_binding_sha256),
                    'invalid initial Mach-O binding path or digest')
        require(shared.credentials('self')['uids'] == [0] * 4 and shared.credentials('self')['gids'] == [0] * 4,
                'authority requires actual native root identities')
        require(args.actor_uid == args.actor_gid == 1001 and re.fullmatch('[0-9a-f]{32}', args.nonce) and
                re.fullmatch('[0-9a-f]{40}', args.server_commit) and all(re.fullmatch('[0-9a-f]{64}', value) for value in
                    (args.source_digest, args.authority_source_digest, args.consumer_sha256, args.probe_sha256,
                     args.probe_runtime_sha256, args.mount_helper_sha256, args.payload_sha256)),
                'invalid fixed authority invocation')
        for kind in ('uid', 'gid'):
            require(Path('/proc/self/' + kind + '_map').read_text().split() == ['0', '0', '4294967295'],
                    'authority requires complete native identity maps')
        require(os.stat('/proc/self/ns/user').st_ino == os.stat('/proc/1/ns/user').st_ino,
                'authority user namespace differs from PID 1')
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        before = backing.vm.source_inventory(args.checkout, **source_options)
        authority_before = source_files(args.checkout)
        require(sha256(encoded(before)) == args.source_digest and
                sha256(encoded(authority_before)) == args.authority_source_digest, 'authority source binding differs')
        payload = read_regular(args.payload, 1024**2)
        consumer = read_regular(args.consumer, MAX_CONSUMER)
        helper = read_regular(args.mount_helper, backing.MAX_PROBE)
        require(sha256(helper) == args.mount_helper_sha256, 'dedicated mount helper differs')
        backing.vm.static_helper_elf(helper)
        probe_raw = read_regular(args.probe, backing.MAX_PROBE)
        runtime_raw = read_regular(args.probe_runtime)
        runtime = json.loads(runtime_raw)
        require(sha256(payload) == args.payload_sha256 and sha256(consumer) == args.consumer_sha256 and
                sha256(probe_raw) == args.probe_sha256 and sha256(runtime_raw) == args.probe_runtime_sha256 and
                runtime == backing.RUNTIME_MANIFEST, 'authority binary or runtime manifest differs')
        for path in (Path(runtime['loader']), Path(runtime['library_path']),
                     *Path(runtime['library_path']).iterdir()):
            observed = path.lstat()
            require(observed.st_uid == observed.st_gid == 0 and not stat.S_IMODE(observed.st_mode) & 0o022 and
                    not stat.S_ISLNK(observed.st_mode), 'unprotected authority runtime input')
        initial_binding = initial_manifest = None
        if initial_enabled:
            initial_raw = read_regular(args.initial_macho_binding, backing.vm.MAX_INPUT)
            require(sha256(initial_raw) == args.initial_macho_binding_sha256,
                    'initial Mach-O binding bytes differ')
            initial_binding = json.loads(initial_raw)
            backing.vm.initial_macho_api().validate_binding(initial_binding)
            require(initial_raw == encoded(initial_binding) and
                    initial_binding['server_commit'] == args.server_commit,
                    'initial Mach-O binding is noncanonical or selects another Server')
            initial_manifest = backing.vm.initial_macho_runtime_matches(initial_binding,
                Path(backing.vm.INITIAL_MACHO_DIRECTORY), reader=read_regular)
        outer = Path('/proc/self/mountinfo').read_bytes()
        dumpability_policy = Path('/proc/sys/fs/suid_dumpable').read_text()
        fixture_options = {
            'regular_file_read': initial_enabled and initial_binding.get('regular_file_read', False),
            'directory_enumeration': initial_enabled and initial_binding.get('directory_enumeration', False),
            'path_queries': initial_enabled and initial_binding.get('path_queries', False),
            'disk_image_parser': initial_enabled and 'disk_image_generation' in initial_binding}
        if initial_enabled and initial_binding.get('pam_stat_fixture', False):
            metadata = load('composefs_pam_stat_metadata', HERE.parent / 'pam_fixture_metadata.py')
            fixture_options['pam_stat_manifest'] = metadata.stat_probe_manifest()
        if initial_enabled and (initial_binding.get('ordinary_replacement', False) or
                                initial_binding.get('selected_child_exec', False)):
            initial_api = backing.vm.initial_macho_api()
            replacement = initial_api.read_regular(Path(backing.vm.INITIAL_MACHO_DIRECTORY) / 'images/replacement')
            require(initial_api.reference(replacement) == initial_binding['images']['replacement'],
                    'replacement bytes differ from the bound core build')
            fixture_options['replacement_image'] = replacement
            parser = initial_binding.get('visudo_parser', False)
            version = initial_binding.get('sudo_version', False)
            if initial_binding.get('ordinary_returning_exec', False) or parser or version:
                fixture_options['sudo_version'] = version
                fixture_options['visudo_parser'] = parser
                directory = Path(backing.vm.INITIAL_MACHO_DIRECTORY)
                receipt = initial_api.read_regular(directory / 'core-build-receipt.json', initial_api.MAX_RECEIPT)
                require(initial_api.reference(receipt) == initial_binding['core_receipt'],
                        'selected core receipt changed')
                fixture_options.update(initial_api.installed_inputs(
                    json.loads(receipt), initial_manifest, directory / 'runtime',
                    initial_api.HERE / initial_api.CONFIG_EXAMPLE, parser=parser, sudo_version=version))
                if parser or version:
                    policy = initial_api.read_regular(directory / initial_api.POLICY_COPY, 8192)
                    require(initial_api.reference(policy) == initial_binding['policy_distribution'],
                            'upstream distribution copy changed')
                    fixture_options['installed_policy'] = initial_api.installed_policy(policy)
        cleanup_limit = cleanup_object_limit(payload, **fixture_options)
        root = Path(tempfile.mkdtemp(prefix='darling-image-control-', dir='/root'))
        pin = os.open(root, native.DIRECTORY)
        commands = []
        if fixture_options.get('sudo_version') or fixture_options.get('visudo_parser'):
            # Installer staging, publication and projection hold eight complete
            # payload copies. Keep them separate from the binaries and repository.
            generations = Path(tempfile.mkdtemp(prefix='darling-image-control-', dir='/root'))
            generation_pin = os.open(generations, native.DIRECTORY)
        fixture = prepare(root, args.checkout, payload, commands, generation_root=generations, **fixture_options)
        fixture.update(runtime=runtime, probe=root / 'code/composefs-probe',
                       mount_helper=root / 'code/darling-composefs-mount',
                       mount_helper_sha256=args.mount_helper_sha256,
                       consumer=root / 'code/composefs-authority-consumer')
        shared.write_new(fixture['probe'], probe_raw, 0o555)
        shared.write_new(fixture['consumer'], consumer, 0o555)
        shared.write_new(fixture['mount_helper'], helper, 0o555)
        if server_enabled:
            fixture['server_startup'] = {'fixture': str(args.server_startup_test),
                'fixture_sha256': args.server_startup_sha256, 'receipt': str(args.server_startup_receipt),
                'receipt_sha256': args.server_startup_receipt_sha256}
            if retained_enabled:
                fixture['server_startup']['counted_read_fixture'] = True
        if initial_enabled:
            fixture['initial_macho'] = initial_binding
        result['publications'] = {label: row['publication'] for label, row in fixture['generations'].items()}
        result['selections'] = {label: {key: str(value) if isinstance(value, Path) else value
            for key, value in row['selection'].items()} for label, row in fixture['generations'].items()}
        result['commands'] = commands
        isolation = {}
        if initial_enabled:
            ordinary_replacement = initial_binding.get('ordinary_replacement', False)
            closed_stderr = initial_binding.get('ordinary_replacement_closed_stderr', False)
            replacement_refusal = initial_binding.get('ordinary_replacement_refusal', False)
            returning_exec = initial_binding.get('ordinary_returning_exec', False)
            isolation = {'observation_seconds': backing.vm.execution_timeouts(initial_macho=True,
                ordinary_replacement=ordinary_replacement,
                ordinary_replacement_closed_stderr=closed_stderr,
                ordinary_inverse_lifetime=initial_binding.get('ordinary_inverse_lifetime', False),
                ordinary_replacement_refusal=replacement_refusal,
                ordinary_returning_exec=returning_exec)['namespace'],
                'observation_limit_seconds': 1380 if closed_stderr or replacement_refusal or returning_exec else
                                             1140 if ordinary_replacement else 900}
        result['authority'] = native.isolated(root, fixture, args.actor_uid, args.actor_gid,
                                             operation=namespace_run, **isolation)
        for label, row in fixture['generations'].items():
            require(read_regular(row['published_directory'] / 'generation.json') == row['published_manifest'],
                    'original production publication changed: ' + label)
            require(sha256(read_regular(row['selection']['directory'] / 'generation.json')) ==
                    row['selection']['manifest_sha256'], 'selected policy changed: ' + label)
            if 'tree' in row:
                require(native.inventory(row['tree']) == row['projection'], 'native projection changed: ' + label)
        require(backing.vm.source_inventory(args.checkout, **source_options) == before and
                source_files(args.checkout) == authority_before and
                sha256(read_regular(args.consumer, MAX_CONSUMER)) == args.consumer_sha256 and
                sha256(read_regular(args.mount_helper, backing.MAX_PROBE)) == args.mount_helper_sha256 and
                sha256(read_regular(args.probe, backing.MAX_PROBE)) == args.probe_sha256,
                'authority sources or executables changed')
        if initial_enabled:
            require(sha256(read_regular(args.initial_macho_binding, backing.vm.MAX_INPUT)) ==
                    args.initial_macho_binding_sha256 and
                    backing.vm.initial_macho_runtime_matches(initial_binding,
                        Path(backing.vm.INITIAL_MACHO_DIRECTORY), reader=read_regular) == initial_manifest,
                    'initial Mach-O authority inputs changed')
        result['outer_mounts_unchanged'] = Path('/proc/self/mountinfo').read_bytes() == outer
        require(result['outer_mounts_unchanged'] and Path('/proc/sys/fs/suid_dumpable').read_text() == dumpability_policy,
                'authority changed outer mounts or dumpability policy')
        for key in ('private_proc_verified', 'private_proc_removed', 'authority_joined'):
            result[key] = result['authority'].get(key) is True
        result['all_children_reaped'] = result['authority'].get('all_children_reaped') is True and \
            result['authority'].get('namespace_reaped') is True
        result['status'] = result['authority']['status']
        require(result['authority'].get('mounts_removed') is True and result['all_children_reaped'] and
                result['private_proc_verified'] and result['private_proc_removed'], 'authority cleanup is incomplete')
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        result.update(status='blocked' if root is None or isinstance(error, native.Blocked) else 'failed',
                      error=type(error).__name__ + ': ' + str(error))
    finally:
        if root is not None and pin is not None:
            try:
                cleanup_roots(root, pin, generations, generation_pin, cleanup_limit)
                result['root_fixture_removed'] = True
            except (OSError, ValueError) as error:
                result.update(status='failed', cleanup_error=type(error).__name__ + ': ' + str(error))
            finally:
                if generation_pin is not None:
                    os.close(generation_pin)
                os.close(pin)
    result['capture_drop_joined'] = result['status'] == 'completed' and \
        result.get('authority', {}).get('capture_drop_joined') is True and all(result[key] is True for key in
            ('root_fixture_removed', 'all_children_reaped', 'outer_mounts_unchanged',
             'private_proc_verified', 'private_proc_removed'))
    result['startup_owner_joined'] = result['capture_drop_joined'] and \
        result.get('authority', {}).get('startup_owner_joined') is True
    result['source_fd_contract_joined'] = result['startup_owner_joined'] and \
        result.get('authority', {}).get('source_fd_contract_joined') is True
    result['startup_coordinator_joined'] = result['source_fd_contract_joined'] and \
        result.get('authority', {}).get('startup_coordinator_joined') is True
    result['installed_selector_joined'] = result['startup_coordinator_joined'] and \
        result.get('authority', {}).get('installed_selector_joined') is True
    if server_enabled:
        result['server_startup_joined'] = result['installed_selector_joined'] and \
            result.get('authority', {}).get('server_startup_joined') is True
    if initial_enabled:
        result['initial_macho_joined'] = result.get('server_startup_joined') is True and \
            result.get('authority', {}).get('initial_macho_joined') is True
        result['macho_initial_execution_qualified'] = result['initial_macho_joined'] and \
            result.get('authority', {}).get('macho_initial_execution_qualified') is True
    return result


def parse_arguments(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('checkout', 'payload', 'consumer', 'probe', 'probe-runtime', 'mount-helper'):
        parser.add_argument('--' + name, type=Path, required=True)
    for name in ('actor-uid', 'actor-gid'):
        parser.add_argument('--' + name, type=int, required=True)
    for name in ('nonce', 'source-digest', 'payload-sha256', 'authority-source-digest',
                 'consumer-sha256', 'server-commit', 'probe-sha256', 'probe-runtime-sha256', 'mount-helper-sha256'):
        parser.add_argument('--' + name, required=True)
    for name in ('server-startup-test', 'server-startup-receipt'):
        parser.add_argument('--' + name, type=Path)
    for name in ('server-startup-sha256', 'server-startup-receipt-sha256'):
        parser.add_argument('--' + name)
    parser.add_argument('--initial-macho-binding', type=Path)
    parser.add_argument('--initial-macho-binding-sha256')
    parser.add_argument('--retained-memory-probe', action='store_true',
                        help='include the optional VM probe sources in the bound source profile')
    return parser.parse_args(argv)


def main():
    result = run(parse_arguments())
    sys.stdout.buffer.write(encoded(result))
    return 0 if result['status'] == 'completed' else 2


if __name__ == '__main__':
    raise SystemExit(main())
