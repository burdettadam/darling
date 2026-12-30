#!/usr/bin/env python3
"""Run the bounded Composefs investigation using the frozen EROFS VM transport."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache, partial
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import secrets
import shutil
import stat
import struct
import subprocess
import sys
import tomllib


HERE = Path(__file__).resolve().parent
MODULE = 'tools/upstream-sudo/composefs-backing'
EROFS = HERE.parent / 'erofs-backing'
REPOSITORY = 'burdettadam/darling'
REF = 'refs/heads/test/sudo-composefs-linux73'
WORKFLOW = 'Composefs investigation on Linux 7.3'
AUTHORITY_REF = 'refs/heads/test/sudo-composefs-authority-linux73'
AUTHORITY_WORKFLOW = 'Composefs authority on Linux 7.3'
INITIAL_MACHO_REF = 'refs/heads/test/sudo-directory-enumeration-linux73'
PAM_STAT_REF = 'refs/heads/test/sudo-pam-immutable-stat-linux73'
INITIAL_MACHO_WORKFLOW = 'Initial directory enumeration on Linux 7.3'
MANAGED_EXEC_REF = 'refs/heads/work/sudo-managed-exec'
XAR_INTEGRATION_REF = 'refs/heads/work/sudo-xar-integration'
DISK_IMAGE_REF = 'refs/heads/work/disk-image-consolidation'
MANAGED_EXEC_WORKFLOW = 'Managed exec validation on Linux 7.3'
SELECTED_FORK_REF = 'refs/heads/work/selected-ci-profile-20261217'
SELECTED_MERGE_REF = 'refs/heads/work/selected-upstream-merge-20261217'
SELECTED_CHILD_EXEC_REF = 'refs/heads/work/selected-child-exec-integration-20261217'
MANAGED_EXEC_WORKFLOW_SOURCE = '.github/workflows/managed-exec-validation.yaml'
SELECTED_HANDOFF_REF = 'refs/heads/work/ci-parallel-selected-vm'
SELECTED_HANDOFF_WORKFLOW = 'Parallel selected VM artifact qualification'
SELECTED_HANDOFF_SOURCE = '.github/workflows/ci-parallel-selected-vm.yaml'
SELECTED_HANDOFF_TOOL = 'tools/upstream-sudo/ci-core-handoff.py'
COMBINED_HANDOFF_REF = 'refs/heads/work/ci-combined-selected-vm'
COMBINED_HANDOFF_WORKFLOW = 'Combined selected core and Server VM artifact qualification'
COMBINED_HANDOFF_SOURCE = '.github/workflows/ci-combined-selected-vm.yaml'
SERVER_HANDOFF_TOOL = 'tools/upstream-sudo/ci-server-handoff.py'
SELECTED_ROUTE_TOOL = 'tools/upstream-sudo/ci-selected-route.py'
SELECTED_ROUTE_TEST = 'tools/upstream-sudo/tests/selected-route.py'
PRODUCER_JOIN_TOOL = 'tools/upstream-sudo/ci-wait-producers.py'
PRODUCER_JOIN_TEST = 'tools/upstream-sudo/tests/wait-producers.py'
SELECTED_PREPARE_TOOL = 'tools/upstream-sudo/ci-selected-prepare.sh'
SELECTED_PREPARE_TEST = 'tools/upstream-sudo/tests/selected-prepare.sh'
KVM_READY_HELPER = 'tools/upstream-sudo/ci-kvm-ready.sh'
SERVER = 'src/external/darlingserver'
RUST_VERSION = '1.100.1'
UPSTREAM_REV = '9e20e108876790b34500e24607a76ff2e5377fc5'
RELEASE = '7.3.7-070307-generic'
MAX_PROBE = 32 * 1024**2
MAX_RUNTIME = 128 * 1024**2
MAX_SOURCE = 2 * 1024**2
MAX_INPUT = 256 * 1024
MAX_SERVER_INVENTORY = 16 * 1024**2
MAX_SERVER_RECEIPT = 16 * 1024
MAX_FAILURE_STDERR_TEXT = 2048
SERVER_STARTUP = 'tools/upstream-sudo/server-startup'
SERVER_PAYLOAD = 'server-startup'
SERVER_BINARIES = ('darlingserver', 'server-startup-test')
INITIAL_MACHO_PAYLOAD = 'initial-macho'
INITIAL_MACHO_DIRECTORY = '/opt/initial-macho'
RUNTIME_DIRECTORY = '/opt/composefs-runtime'
RUNTIME_MANIFEST = {'loader': RUNTIME_DIRECTORY + '/ld-linux-x86-64.so.2',
                    'library_path': RUNTIME_DIRECTORY}
MOUNT_HELPER = 'darling-composefs-mount'
HELPER_BUILD = {'target': 'x86_64-unknown-linux-gnu',
               'rustflags': '-C target-feature=+crt-static', 'openssl_static': '1',
               'abi': 'DSCM1', 'repository_fd': 3, 'target_fd': 4}
OPENSSL_LINK_COMMAND = ['/usr/bin/pkg-config', '--static', '--libs', 'openssl']
OPENSSL_LINK_LIBRARIES = frozenset(('ssl', 'crypto', 'jitterentropy', 'z', 'zstd', 'dl', 'pthread'))
OPENSSL_LINK_DIRECTORIES = ('/usr/lib/x86_64-linux-gnu', '/usr/lib')
GUEST_OUTPUT = '/var/lib/composefs-results'
RETAINED_MEMORY_MODULE = 'tools/upstream-sudo/retained-memory'
RETAINED_MEMORY_BINARY = 'retained-memory-probe'
RETAINED_MEMORY_PARAMETER = 'proc_mem.force_override=never'
RETAINED_MEMORY_SOURCES = tuple(RETAINED_MEMORY_MODULE + '/' + name for name in
                                ('probe.c', 'run.py', 'README.md'))


def load(name, path):
    description = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(description)
    description.loader.exec_module(module)
    return module


# Reuse command deadlines, signed downloads, file reads and disk transport. This
# import does not start the old experiment, change its constants, or run a probe.
shared = load('composefs_shared_vm_host', EROFS / 'vm-run.py')
dependency = load('composefs_patched_dependency', HERE / 'dependency.py')
require, encoded, sha256 = shared.require, shared.encoded, shared.sha256
read_file, file_digest, write_json = shared.read_file, shared.file_digest, shared.write_json
UNQUALIFIED = shared.controller.UNQUALIFIED
SOURCE_NAMES = tuple(sorted(set(shared.controller.SOURCE_NAMES + shared.VM_SOURCE_NAMES + tuple(
    MODULE + '/' + name for name in (
        'run.py', 'fixture.py', 'README.md', 'vm-run.py', 'vm-prepare.py',
        'vm-guest.py', 'vm-init.sh', 'probe/Cargo.toml', 'probe/Cargo.lock', 'probe/src/main.rs',
        'probe/src/kernel.rs', 'probe/src/lib.rs', 'probe/src/preflight.rs', 'probe/src/bin/darling-composefs-mount.rs',
        'probe/CLI.md', 'probe/MOUNT-HELPER.md', 'dependency.py', 'test-dependency-contract.py',
        'patches/composefs-source-fd.json', 'patches/composefs-source-fd.patch', 'patches/LICENSE-MIT.composefs',
    )) + ('.github/workflows/composefs-backing-vm.yaml', 'THIRD-PARTY-NOTICES.md'))))
AUTHORITY_SOURCE_NAMES = tuple(sorted(set(SOURCE_NAMES + (
    MODULE + '/authority.py', '.github/workflows/composefs-authority-vm.yaml',
    MODULE + '/test-vm-contract.py', MODULE + '/startup.py', MODULE + '/test-startup-contract.py',
    MODULE + '/source-fd.py', MODULE + '/test-source-fd-contract.py',
    MODULE + '/mount-helper-fd-exec.py',
    MODULE + '/server.py', MODULE + '/test-server-contract.py',
    MODULE + '/native-exec-observer.py', MODULE + '/test-native-exec-observer.py',
    'tools/install/select-composefs-installation.py',
    'tools/disk-image-consolidation/selected-corpus.py',
    'tools/disk-image-consolidation/qualify-partitions.py',
))))
SERVER_STARTUP_SOURCE_NAMES = tuple(sorted(set(AUTHORITY_SOURCE_NAMES + (
    SERVER_STARTUP + '/build.py', SERVER_STARTUP + '/CMakeLists.txt',
    SERVER_STARTUP + '/NativeTarget.cmake',
    SERVER_STARTUP + '/test-build.py', SERVER_STARTUP + '/README.md',
))))
AUTHORITY_OUTCOMES = ('authority_joined', 'capture_drop_joined', 'startup_owner_joined',
                      'source_fd_contract_joined', 'startup_coordinator_joined',
                      'installed_selector_joined')


def authority_controller():
    return load('composefs_vm_authority', HERE / 'authority.py')


@lru_cache(maxsize=1)
def initial_macho_api():
    return load('composefs_initial_macho_contract', HERE.parent / 'initial-macho/contract.py')


def initial_macho_fixture():
    return load('composefs_initial_macho_fixture', HERE.parent / 'initial-macho/fixture.py')


def workflow_profile(*, authority=False, server_startup=False, initial_macho=False):
    require(not server_startup or authority, '--server-startup requires --authority')
    require(not initial_macho or (authority and server_startup),
            '--initial-macho-build requires --authority and --server-startup')
    if initial_macho:
        return INITIAL_MACHO_REF, INITIAL_MACHO_WORKFLOW
    return (AUTHORITY_REF, AUTHORITY_WORKFLOW) if authority else (REF, WORKFLOW)


def workflow_allowed(ref, workflow, *, authority=False, server_startup=False, initial_macho=False):
    expected = workflow_profile(authority=authority, server_startup=server_startup,
                                initial_macho=initial_macho)
    # Each approved cohort is one exact pair. Never combine a branch from one
    # cohort with the workflow of another, or extend the ordinary profiles.
    return (ref, workflow) == expected or (initial_macho and
        (ref, workflow) in ((PAM_STAT_REF, INITIAL_MACHO_WORKFLOW),
                            (MANAGED_EXEC_REF, MANAGED_EXEC_WORKFLOW),
                            (XAR_INTEGRATION_REF, MANAGED_EXEC_WORKFLOW),
                            (DISK_IMAGE_REF, MANAGED_EXEC_WORKFLOW),
                            (SELECTED_FORK_REF, MANAGED_EXEC_WORKFLOW),
                            (SELECTED_MERGE_REF, MANAGED_EXEC_WORKFLOW),
                            (SELECTED_CHILD_EXEC_REF, MANAGED_EXEC_WORKFLOW),
                            (SELECTED_HANDOFF_REF, SELECTED_HANDOFF_WORKFLOW),
                            (COMBINED_HANDOFF_REF, COMBINED_HANDOFF_WORKFLOW)))


def execution_timeouts(*, initial_macho=False, retained_memory=False, ordinary_replacement=False,
                       ordinary_replacement_closed_stderr=False, ordinary_inverse_lifetime=False,
                       ordinary_replacement_refusal=False, ordinary_returning_exec=False):
    """Fixed investigation ceilings; ordinary/default profiles keep their limits.

    Each initial case reserves actor phases 20+35+45+15,
    six bounded probe commands at 20 seconds, and the 5-second retirement
    retry window: 240 seconds. Add that to the existing namespace/native/VM
    budgets, retaining their cleanup and boot/shutdown headroom. These are
    failure-path ceilings, not a change to production runtime timing.
    """
    require(type(initial_macho) is bool, 'invalid initial Mach-O timeout profile')
    require(type(retained_memory) is bool and (not retained_memory or initial_macho),
            'invalid retained-memory timeout profile')
    require(type(ordinary_replacement) is bool and (not ordinary_replacement or initial_macho),
            'invalid ordinary-replacement timeout profile')
    require(type(ordinary_replacement_closed_stderr) is bool and
            (not ordinary_replacement_closed_stderr or ordinary_replacement),
            'invalid closed-stderr replacement timeout profile')
    require(type(ordinary_inverse_lifetime) is bool and
            (not ordinary_inverse_lifetime or (ordinary_replacement and
                                              not ordinary_replacement_closed_stderr)),
            'invalid inverse lifetime timeout profile')
    require(type(ordinary_replacement_refusal) is bool and
            (not ordinary_replacement_refusal or (ordinary_replacement and
                not ordinary_replacement_closed_stderr and not ordinary_inverse_lifetime)),
            'invalid replacement refusal timeout profile')
    require(type(ordinary_returning_exec) is bool and
            (not ordinary_returning_exec or (ordinary_replacement and not ordinary_replacement_closed_stderr and
                not ordinary_inverse_lifetime and not ordinary_replacement_refusal)),
            'invalid returning exec timeout profile')
    additional = (3 + int(ordinary_replacement) + int(ordinary_replacement_closed_stderr) +
                  int(ordinary_replacement_refusal) + int(ordinary_returning_exec)) * (
        20 + 35 + 45 + 15 + 6 * 20 + 5) if initial_macho else 0
    return {name: seconds + additional + (30 if retained_memory and name in ('qemu', 'watch') else 0)
            for name, seconds in
            (('namespace', 95), ('native', 180), ('controller', 190), ('qemu', 360), ('watch', 370))}


def source_names(authority=False, *, server_startup=False, initial_macho=False, retained_memory=False):
    require(not server_startup or authority, 'Server startup requires authority mode')
    require(not initial_macho or (authority and server_startup),
            'Initial Mach-O requires authority and Server startup')
    require(not retained_memory or initial_macho, 'Retained memory profile requires initial Mach-O')
    if initial_macho:
        return tuple(sorted(set(SERVER_STARTUP_SOURCE_NAMES + initial_macho_api().source_names() +
                                (MANAGED_EXEC_WORKFLOW_SOURCE, KVM_READY_HELPER,
                                 SELECTED_HANDOFF_SOURCE, SELECTED_HANDOFF_TOOL,
                                 COMBINED_HANDOFF_SOURCE, SERVER_HANDOFF_TOOL,
                                 SELECTED_ROUTE_TOOL, SELECTED_ROUTE_TEST, PRODUCER_JOIN_TOOL, PRODUCER_JOIN_TEST,
                                 SELECTED_PREPARE_TOOL, SELECTED_PREPARE_TEST,
                                 'tools/upstream-sudo/ci-prefetch-vm.py', 'tools/upstream-sudo/ci-prefetch-crates.py',
                                 'tools/upstream-sudo/ci-rust-helper-handoff.py') +
                                (RETAINED_MEMORY_SOURCES if retained_memory else ()))))
    if server_startup:
        return SERVER_STARTUP_SOURCE_NAMES
    return AUTHORITY_SOURCE_NAMES if authority else SOURCE_NAMES


def source_inventory(checkout, *, committed=True, authority=False, server_startup=False,
                     initial_macho=False, retained_memory=False):
    require(checkout.is_absolute() and checkout.resolve(strict=True) == checkout and
            HERE == checkout / MODULE, 'Composefs source checkout is not canonical')
    result = {}
    for name in source_names(authority, server_startup=server_startup, initial_macho=initial_macho,
                            retained_memory=retained_memory):
        raw = read_file(checkout / name, MAX_SOURCE)
        if committed:
            expected = subprocess.check_output(['/usr/bin/git', '-C', str(checkout),
                                                'show', 'HEAD:' + name], timeout=15)
            require(raw == expected, 'source differs from committed bytes: ' + name)
        result[name] = sha256(raw)
    return result


def source_receipt(files, authority=None):
    result = dict(files)
    if authority is not None:
        result['authority'] = {key: authority[key] for key in ('server_commit', 'source_files', 'source_digest')}
    return result


def validate_contract(value):
    authority = isinstance(value, dict) and value.get('mode') == 'authority'
    server_startup = isinstance(value, dict) and 'server_startup' in value
    initial_macho = isinstance(value, dict) and 'initial_macho' in value
    retained_memory = isinstance(value, dict) and 'retained_memory' in value
    fields = {'format', 'kind', 'nonce', 'root_commit', 'actor_uid', 'actor_gid', 'source_files',
              'source_digest', 'probe_sha256', 'probe_runtime_sha256', 'payload_sha256',
              'kernel', 'runtime_files', 'build'}
    require(isinstance(value, dict) and set(value) == fields |
            ({'mode', 'authority', 'mount_helper_sha256'} if authority else set()) |
            ({'server_startup'} if server_startup else set()) |
            ({'initial_macho'} if initial_macho else set()) |
            ({'retained_memory'} if retained_memory else set()) and
            (not server_startup or authority) and
            (not initial_macho or (authority and server_startup)) and
            (not retained_memory or initial_macho) and
            (not initial_macho or type(value['format']) is int) and
            value['format'] == (6 if retained_memory else 5 if initial_macho else 4 if server_startup else 3 if authority else 1) and
            value['kind'] == 'darling-composefs-vm-input' and
            value['actor_uid'] == value['actor_gid'] == 1001, 'Composefs invocation schema differs')
    for key, size in (('nonce', 32), ('root_commit', 40), ('source_digest', 64), ('probe_sha256', 64),
                      ('probe_runtime_sha256', 64), ('payload_sha256', 64)):
        require(isinstance(value[key], str) and re.fullmatch('[0-9a-f]{' + str(size) + '}', value[key]),
                'invalid invocation field: ' + key)
    require(isinstance(value['source_files'], dict) and set(value['source_files']) ==
            set(source_names(authority, server_startup=server_startup, initial_macho=initial_macho,
                             retained_memory=retained_memory)) and
            all(isinstance(item, str) and re.fullmatch('[0-9a-f]{64}', item)
                for item in value['source_files'].values()) and
            sha256(encoded(value['source_files'])) == value['source_digest'], 'source map differs')
    kernel = value['kernel']
    require(isinstance(kernel, dict) and set(kernel) == {'release', 'image_sha256', 'config_sha256'} and
            kernel['release'] == RELEASE and all(isinstance(kernel[key], str) and
                re.fullmatch('[0-9a-f]{64}', kernel[key]) for key in ('image_sha256', 'config_sha256')),
            'kernel binding differs')
    files = value['runtime_files']
    require(isinstance(files, dict) and 1 <= len(files) <= 32 and 'ld-linux-x86-64.so.2' in files,
            'runtime inventory membership differs')
    total = 0
    for name, item in files.items():
        require(isinstance(name, str) and re.fullmatch('[A-Za-z0-9_.+-]+', name) and
                name not in ('.', '..') and isinstance(item, dict) and
                set(item) == {'source_path', 'bytes', 'sha256'} and
                isinstance(item['source_path'], str) and item['source_path'].startswith('/') and
                type(item['bytes']) is int and 0 < item['bytes'] <= MAX_PROBE and
                isinstance(item['sha256'], str) and re.fullmatch('[0-9a-f]{64}', item['sha256']),
                'runtime inventory entry differs: ' + str(name))
        total += item['bytes']
    require(total <= MAX_RUNTIME and value['probe_runtime_sha256'] == sha256(encoded(RUNTIME_MANIFEST)),
            'runtime byte bound or loader manifest differs')
    build = value['build']
    require(isinstance(build, dict) and build.get('rust_version') == RUST_VERSION and
            build.get('upstream_rev') == UPSTREAM_REV and
            build.get('lockfile_sha256') == value['source_files'][MODULE + '/probe/Cargo.lock'] and
            build.get('default_features') is False and build.get('features') == [] and
            build.get('erofs_source_fd_required') is True and build.get('proc_source_fallback') is False and
            isinstance(build.get('resolved_composefs'), dict) and
            set(build['resolved_composefs']) == {'composefs', 'composefs-ioctls'} and
            all(isinstance(item, dict) and set(item) == {'source', 'version', 'features', 'manifest'} and
                item['features'] == [] and item['source'] is None and item['version'] == '0.10.1' and
                item['manifest'] == 'crates/' + name + '/Cargo.toml'
                for name, item in build['resolved_composefs'].items()),
            'pinned Rust build contract differs')
    dependency.validate_receipt(build.get('dependency_patch'), HERE, value['source_files'], MODULE)
    if authority:
        helper = build.get('mount_helper')
        require(isinstance(value['mount_helper_sha256'], str) and
                re.fullmatch('[0-9a-f]{64}', value['mount_helper_sha256']) and
                isinstance(helper, dict) and set(helper) == set(HELPER_BUILD) | {'elf', 'openssl_link'} and
                encoded({key: helper[key] for key in (*HELPER_BUILD, 'elf')}) ==
                encoded({**HELPER_BUILD, 'elf': {
                    'class': 'ELF64', 'machine': 'x86-64', 'type': 'static-pie',
                    'interpreter': False, 'needed': []}}),
                'dedicated static mount-helper binding differs')
        validate_openssl_link(helper['openssl_link'])
        authority_controller().validate_contract(value['authority'])
    if server_startup:
        validate_server_binding(value['server_startup'])
        require(value['server_startup']['root_commit'] == value['root_commit'] and
                value['server_startup']['server_commit'] == value['authority']['server_commit'],
                'Server build does not match the selected root/server commits')
    if initial_macho:
        initial_macho_api().validate_binding(value['initial_macho'])
        require(value['initial_macho']['root_commit'] == value['root_commit'] and
                value['initial_macho']['server_commit'] == value['server_startup']['server_commit'],
                'Initial Mach-O build does not match the selected root/server commits')
        require(not value['initial_macho'].get('regular_file_read', False) or retained_memory,
                'Initial regular-file delivery requires the bound no-force and counted-memory controls')
    if retained_memory:
        validate_retained_memory_binding(value['retained_memory'], value['source_files'])


def validate_retained_memory_binding(value, sources):
    require(isinstance(value, dict) and set(value) == {'format', 'source_sha256', 'binary',
                'elf', 'kernel_parameter', 'runtime_qualified'} and type(value['format']) is int and
            value['format'] == 1 and value['source_sha256'] == sources.get(RETAINED_MEMORY_MODULE + '/probe.c') and
            isinstance(value['source_sha256'], str) and re.fullmatch('[0-9a-f]{64}', value['source_sha256']) and
            bounded_reference(value['binary'], 2 * 1024**2) and
            value['elf'] == {'class': 'ELF64', 'machine': 'x86-64', 'type': 'static-pie',
                             'interpreter': False, 'needed': []} and
            value['kernel_parameter'] == RETAINED_MEMORY_PARAMETER and
            value['runtime_qualified'] is False, 'retained-memory binding differs')


def retained_memory_payload(binding, path, reader=read_file):
    raw = reader(path, 2 * 1024**2)
    require({'bytes': len(raw), 'sha256': sha256(raw)} == binding['binary'] and
            static_helper_elf(raw) == binding['elf'], 'retained-memory executable differs')
    return raw


def vm_commandline(contract, input_sha):
    text = ('root=/dev/vda rootfstype=ext4 rw console=ttyS0 panic=1 '
            'rd.shell=0 rd.emergency=poweroff rd.retry=30 rd.timeout=60 '
            'init=/opt/darling-checkout/' + MODULE + '/vm-init.sh darling.composefs_vm=' + contract['nonce'] +
            ' darling.composefs_input_sha256=' + input_sha)
    return text + (' ' + RETAINED_MEMORY_PARAMETER if 'retained_memory' in contract else '')


def validate_retained_memory_result(value, contract, input_sha):
    binding = contract['retained_memory']
    require(isinstance(value, dict) and set(value) == {'binding_sha256', 'kernel_parameter',
                'cmdline', 'cmdline_sha256', 'binary_before_sha256', 'binary_after_sha256',
                'returncode', 'process_reaped', 'stdout', 'stderr', 'observation',
                'runtime_qualified', 'special_vma_qualified'} and
            value['binding_sha256'] == sha256(encoded(binding)) and
            value['kernel_parameter'] == RETAINED_MEMORY_PARAMETER and
            isinstance(value['cmdline'], str) and len(value['cmdline']) <= 4096 and
            value['cmdline_sha256'] == sha256(value['cmdline'].encode('ascii')) and
            value['cmdline'].split() == vm_commandline(contract, input_sha).split() and
            value['binary_before_sha256'] == value['binary_after_sha256'] == binding['binary']['sha256'] and
            type(value['returncode']) is int and value['returncode'] == 0 and
            value['process_reaped'] is True and value['runtime_qualified'] is False and
            value['special_vma_qualified'] is False and value['stderr'] == '' and
            isinstance(value['stdout'], str) and len(value['stdout']) <= 16384 and
            json.loads(value['stdout']) == value['observation'], 'retained-memory execution binding differs')
    options = [word for word in value['cmdline'].split()
               if word.split('=', 1)[0].replace('-', '_') == 'proc_mem.force_override']
    require(options == [RETAINED_MEMORY_PARAMETER], 'retained-memory no-force boot selection differs')
    observation = value['observation']
    require(isinstance(observation, dict) and type(observation.get('schema')) is int and observation['schema'] == 1 and
            observation.get('result') == 'bounded_compatible' and observation.get('failure') == '' and
            observation.get('kernel_release') == contract['kernel']['release'] and
            observation.get('uids') == [contract['actor_uid']] * 3 and
            observation.get('gids') == [contract['actor_gid']] * 3 and
            observation.get('supplementary_groups') == 0 and
            observation.get('runtime_qualified') is False and all(observation.get(key) is True for key in
                ('permission_controls', 'image_binding', 'same_address_after_exec', 'post_exit_no_delivery')),
            'retained-memory anonymous controls did not pass')
    transfers = observation.get('transfers')
    expected = {'whole': 16, 'zero': 0, 'partial': 8, 'old_image': 0,
                'new_image': 16, 'dead_old': 0, 'dead_new': 0}
    require(isinstance(transfers, dict) and set(transfers) == set(expected) | {'inaccessible', 'readonly', 'unmapped'} and
            all(isinstance(item, dict) and set(item) == {'count', 'errno'} and
                type(item['count']) is int and type(item['errno']) is int for item in transfers.values()) and
            all(transfers[name] == {'count': count, 'errno': 0} for name, count in expected.items()) and
            all(transfers[name] in ({'count': -1, 'errno': 5}, {'count': -1, 'errno': 14})
                for name in ('inaccessible', 'readonly', 'unmapped')),
            'retained-memory native counts or memory-fault observations differ')


def bounded_reference(value, maximum):
    return (isinstance(value, dict) and set(value) == {'bytes', 'sha256'} and
            type(value['bytes']) is int and 0 < value['bytes'] <= maximum and
            isinstance(value['sha256'], str) and re.fullmatch('[0-9a-f]{64}', value['sha256']))


def validate_server_binding(value):
    require(isinstance(value, dict) and set(value) == {
        'format', 'root_commit', 'server_commit', 'bootstrap_commit', 'source_digest',
        'build_inventory', 'build_receipt', 'runtime_manifest', 'binaries'} and
        type(value['format']) is int and value['format'] == 1,
        'Server startup binding schema differs')
    for field, length in (('root_commit', 40), ('server_commit', 40), ('bootstrap_commit', 40),
                          ('source_digest', 64)):
        require(isinstance(value[field], str) and re.fullmatch('[0-9a-f]{' + str(length) + '}', value[field]),
                'invalid Server startup binding: ' + field)
    for field, bound in (('build_inventory', MAX_SERVER_INVENTORY), ('build_receipt', MAX_SERVER_RECEIPT),
                         ('runtime_manifest', MAX_INPUT)):
        require(bounded_reference(value[field], bound), 'invalid Server build reference: ' + field)
    require(isinstance(value['binaries'], dict) and set(value['binaries']) == set(SERVER_BINARIES) and
            all(bounded_reference(entry, MAX_PROBE) for entry in value['binaries'].values()),
            'Server startup executable bindings differ')


def server_payload(binding, directory, reader=read_file):
    """Verify the small guest payload without copying the full host inventory."""
    validate_server_binding(binding)
    result = {}
    for name, reference in {**binding['binaries'], 'build-receipt.json': binding['build_receipt'],
                            'runtime.json': binding['runtime_manifest']}.items():
        raw = reader(directory / name, reference['bytes'])
        require(len(raw) == reference['bytes'] and sha256(raw) == reference['sha256'],
                'Server startup payload differs: ' + name)
        if name in SERVER_BINARIES:
            require(raw.startswith(b'\x7fELF'), 'Server startup executable is not ELF: ' + name)
        result[name] = raw
    receipt = json.loads(result['build-receipt.json'])
    require(isinstance(receipt, dict) and type(receipt.get('format')) is int and receipt['format'] == 1 and
            receipt.get('kind') == 'actual-native-server-build' and
            all(receipt.get(key) == binding[key] for key in ('root_commit', 'server_commit',
                'bootstrap_commit', 'source_digest', 'build_inventory', 'runtime_manifest')) and
            isinstance(receipt.get('binaries'), dict) and set(receipt['binaries']) == set(SERVER_BINARIES) and
            all(isinstance(receipt['binaries'][name], dict) and
                set(receipt['binaries'][name]) == {'built', 'packaged'} and
                receipt['binaries'][name]['packaged'] == binding['binaries'][name] and
                bounded_reference(receipt['binaries'][name]['built'], 256 * 1024**2)
                for name in SERVER_BINARIES) and
            all(receipt.get(key) is False for key in ('stubs', 'runtime_executed',
                'darwin_guest_qualified', 'launchd_qualified')) and
            all(type(receipt.get(key)) is int and receipt[key] > 0 for key in
                ('source_files', 'compiled_project_inputs', 'generated_inputs', 'system_inputs')) and
            type(receipt.get('production_sources')) is int and receipt['production_sources'] >= 30,
            'Server startup build receipt does not bind the real native build')
    manifest = json.loads(result['runtime.json'])
    require(isinstance(manifest, dict) and set(manifest) == {'format', 'libraries', 'ldd_output_sha256'} and
            type(manifest['format']) is int and manifest['format'] == 1 and
            isinstance(manifest['libraries'], dict) and
            0 < len(manifest['libraries']) <= 32 and
            'ld-linux-x86-64.so.2' in manifest['libraries'] and
            isinstance(manifest['ldd_output_sha256'], dict) and
            set(manifest['ldd_output_sha256']) == set(SERVER_BINARIES) and
            all(isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value)
                for value in manifest['ldd_output_sha256'].values()),
            'Server startup runtime manifest differs')
    total = 0
    for name, entry in manifest['libraries'].items():
        require(isinstance(name, str) and re.fullmatch('[A-Za-z0-9_.+-]+', name) and
                name not in ('.', '..') and isinstance(entry, dict) and
                set(entry) == {'source_path', 'bytes', 'sha256'} and
                isinstance(entry['source_path'], str) and entry['source_path'].startswith('/') and
                bounded_reference({key: entry[key] for key in ('bytes', 'sha256')}, MAX_PROBE),
                'Server startup runtime object differs')
        total += entry['bytes']
    require(total <= MAX_RUNTIME, 'Server startup runtime exceeds existing VM bound')
    return result


def server_runtime_matches(binding, directory, runtime, reader=read_file):
    payload = server_payload(binding, directory, reader)
    libraries = json.loads(payload['runtime.json'])['libraries']
    for name, entry in libraries.items():
        require(runtime.get(name) == entry, 'Copied runtime differs for Server library: ' + name)
    return payload


def initial_macho_runtime_matches(binding, directory, runtime=None, reader=read_file):
    """Bind the fixed Mach-O payload and its loader to the shared ELF runtime."""
    manifest = initial_macho_api().verify_payload(binding, directory)
    reference = binding['native_runtime']
    raw = reader(directory / 'native-runtime.json', reference['bytes'])
    require(len(raw) == reference['bytes'] and sha256(raw) == reference['sha256'],
            'Initial Mach-O native runtime reference differs')
    native_runtime = json.loads(raw)
    disk = binding.get('disk_image_generation') is not None
    purposes = {'mldr', 'disk-image-bridge'} if disk else {'mldr'}
    require(isinstance(native_runtime, dict) and
            set(native_runtime) == {'format', 'libraries', 'ldd_output_sha256'} and
            type(native_runtime['format']) is int and native_runtime['format'] == 1 and
            isinstance(native_runtime['libraries'], dict) and
            0 < len(native_runtime['libraries']) <= 32 and
            'ld-linux-x86-64.so.2' in native_runtime['libraries'] and
            isinstance(native_runtime['ldd_output_sha256'], dict) and
            set(native_runtime['ldd_output_sha256']) == purposes and
            all(isinstance(digest, str) and re.fullmatch('[0-9a-f]{64}', digest)
                for digest in native_runtime['ldd_output_sha256'].values()),
            'Initial Mach-O native runtime manifest differs')
    bridge = initial_macho_api().DISK_BRIDGE
    if disk:
        libraries = native_runtime['libraries']
        require(bridge in libraries and 'libblkid.so.1' in libraries and
                {key: libraries[bridge].get(key) for key in ('bytes', 'sha256')} == binding['disk_bridge'],
                'Selected disk bridge or libblkid is absent from the exact native runtime')
    else:
        require(bridge not in native_runtime['libraries'], 'Unrequested selected disk bridge')
    total = 0
    for name, entry in native_runtime['libraries'].items():
        require(isinstance(name, str) and re.fullmatch('[A-Za-z0-9_.+-]+', name) and
                name not in ('.', '..') and isinstance(entry, dict) and
                set(entry) == {'source_path', 'bytes', 'sha256'} and
                isinstance(entry['source_path'], str) and entry['source_path'].startswith('/') and
                bounded_reference({key: entry[key] for key in ('bytes', 'sha256')}, MAX_PROBE),
                'Initial Mach-O native runtime object differs')
        total += entry['bytes']
        if runtime is None:
            # The authority has the fixed installed runtime, not host source
            # paths. Measure those protected bytes without resolving a path
            # supplied by the build inventory.
            raw = reader(Path(RUNTIME_DIRECTORY) / name, entry['bytes'])
            require(len(raw) == entry['bytes'] and sha256(raw) == entry['sha256'],
                    'Installed initial Mach-O native runtime differs: ' + name)
        else:
            require(runtime.get(name) == entry,
                    'Copied runtime does not contain the bound initial Mach-O loader library: ' + name)
    require(total <= MAX_RUNTIME, 'Initial Mach-O native runtime exceeds the shared bound')
    return manifest


def server_build_api():
    return load('composefs_native_server_build', HERE.parent / 'server-startup/build.py')


def verify_server_build(checkout, work, expected_sources, expected=None, *, initial_macho=False,
                        selected_fork=False):
    """Rehash the full native closure before staging and after VM execution."""
    directory, build = work / SERVER_PAYLOAD, work / 'server-startup-build/build'
    receipt_raw = read_file(directory / 'build-receipt.json', MAX_SERVER_RECEIPT)
    inventory_raw = read_file(directory / 'build-inventory.json', MAX_SERVER_INVENTORY)
    receipt, inventory = json.loads(receipt_raw), json.loads(inventory_raw)
    binding = {key: receipt[key] for key in ('root_commit', 'server_commit', 'bootstrap_commit',
        'source_digest', 'build_inventory', 'runtime_manifest')}
    binding.update(format=1, build_receipt={'bytes': len(receipt_raw), 'sha256': sha256(receipt_raw)},
                   binaries={name: receipt['binaries'][name]['packaged'] for name in SERVER_BINARIES})
    validate_server_binding(binding)
    require(expected is None or binding == expected, 'Server startup build binding changed')
    payload = server_payload(binding, directory)
    require(binding['build_inventory'] == {'bytes': len(inventory_raw), 'sha256': sha256(inventory_raw)} and
            inventory.get('format') == 1 and inventory.get('sources') == expected_sources and
            sha256(encoded(expected_sources)) == binding['source_digest'] and
            inventory.get('binaries') == receipt['binaries'] and
            inventory.get('runtime') == json.loads(payload['runtime.json']),
            'Server build inventory or original source snapshot differs')
    adapter = server_build_api()
    try:
        sources = adapter.source_inventory(checkout, **({'initial_macho': True} if initial_macho else {}))
        require(sources == expected_sources and
                adapter.tool_inventory() == inventory['tools'], 'Server source or build tools changed')
    except RuntimeError as error:
        raise ValueError('Server build identity refused: ' + str(error)) from error
    reader = load('composefs_server_artifact_reader', EROFS / 'vm-prepare.py')
    def observed(path):
        return reader.regular(path.resolve(strict=True), 256 * 1024**2, single_link=False)
    for name, entry in inventory['compiled_project_inputs'].items():
        require(expected_sources['files'].get(name) == entry, 'compiled Server input is outside source inventory')
    for name, entry in inventory['generated_inputs'].items():
        path = Path(name)
        require(not path.is_absolute() and path.parts and '..' not in path.parts and
                observed(build / path) == entry, 'generated Server build input changed')
    for name, entry in inventory['system_inputs'].items():
        path = Path(name)
        require(path.is_absolute() and str(path.resolve(strict=True)) == entry['resolved_path'] and
                observed(path) == {key: entry[key] for key in ('bytes', 'sha256')},
                'native Server system build input changed')
    targets = inventory['configuration']['target_summary']
    configure = inventory['configuration']['commands'][0]
    require(('-DDARLING_TEST_FORK_BIRTH=ON' in configure) is selected_fork,
            'native Server fork birth selection differs from the bound core profile')
    for kind, name in (('production', 'darlingserver'), ('fixture', 'server-startup-test')):
        path = Path(targets[kind])
        require(path.is_absolute() and path.is_relative_to(build) and
                observed(path) == receipt['binaries'][name]['built'], 'built Server executable changed')
    if initial_macho:
        initial = inventory.get('initial_macho')
        optional_raw = read_file(directory / 'initial-macho-receipt.json', MAX_SERVER_RECEIPT)
        optional = json.loads(optional_raw)
        require(type(receipt['production_sources']) is int and receipt['production_sources'] >= 2,
                'native production source membership is invalid')
        shared_sources = receipt['production_sources'] - 1
        require(isinstance(initial, dict) and set(initial) ==
                {'fixture', 'runtime', 'shared_sources', 'native_deallocation_link', 'native_submission_link'} and
                isinstance(initial['native_deallocation_link'], dict) and
                isinstance(initial['native_submission_link'], dict) and
                type(initial['shared_sources']) is int and initial['shared_sources'] == shared_sources and
                isinstance(initial['fixture'], dict) and set(initial['fixture']) == {'built', 'packaged'} and
                bounded_reference(initial['fixture']['built'], 256 * 1024**2) and
                bounded_reference(initial['fixture']['packaged'], MAX_PROBE),
                'optional native fixture inventory differs')
        for key, name, label, maximum in (
                ('native_deallocation_link', 'native-deallocation-link.json', 'native deallocation', 16 * 1024),
                ('native_submission_link', 'native-submission-link.json', 'native submission', 64 * 1024)):
            projection_raw = encoded(initial[key])
            require(len(projection_raw) <= maximum and inventory['generated_inputs'].get(name) ==
                    {'bytes': len(projection_raw), 'sha256': sha256(projection_raw)},
                    label + ' link projection is not a bound generated input')
        require(isinstance(optional, dict) and set(optional) == {'format', 'kind', 'root_commit',
                'server_commit', 'xnu_commit', 'fixture', 'server_build_receipt', 'build_inventory',
                'shared_sources', 'native_only', 'macho_guest_executed'} and
                type(optional['format']) is int and optional['format'] == 1 and
                optional['kind'] == 'actual-native-initial-macho-build' and
                optional['root_commit'] == binding['root_commit'] and
                optional['server_commit'] == binding['server_commit'] and
                optional['xnu_commit'] == expected_sources['repositories']['src/external/xnu']['commit'] and
                optional['fixture'] == initial['fixture'] and
                optional['server_build_receipt'] == binding['build_receipt'] and
                optional['build_inventory'] == binding['build_inventory'] and
                type(optional['shared_sources']) is int and optional['shared_sources'] == shared_sources and
                optional['native_only'] is True and optional['macho_guest_executed'] is False,
                'optional native fixture receipt is not linked to the validated Server build')
        runtime = initial['runtime']
        require(isinstance(runtime, dict) and set(runtime) == {'format', 'libraries', 'ldd_output_sha256'} and
                type(runtime['format']) is int and runtime['format'] == 1 and
                isinstance(runtime['libraries'], dict) and runtime['libraries'] and
                'ld-linux-x86-64.so.2' in runtime['libraries'] and
                all(inventory['runtime']['libraries'].get(name) == entry
                    for name, entry in runtime['libraries'].items()) and
                isinstance(runtime['ldd_output_sha256'], dict) and
                set(runtime['ldd_output_sha256']) == {'initial-macho-test'} and
                isinstance(runtime['ldd_output_sha256']['initial-macho-test'], str) and
                re.fullmatch('[0-9a-f]{64}', runtime['ldd_output_sha256']['initial-macho-test']),
                'optional native fixture runtime escapes the bound Server library closure')
        path = Path(targets['initial_fixture'])
        require(path.is_absolute() and path.is_relative_to(build) and
                observed(path) == initial['fixture']['built'], 'built initial Mach-O fixture changed')
        # This live route always uses a fresh current adapter build. Older
        # inventories without either proof remain handled by offline recovery.
        # Repeat both bounded native ELF inspections before staging and after
        # VM execution; hash equality alone cannot stand in for those joins.
        for key, label, inspect, options in (
                ('native_deallocation_link', 'native deallocation', adapter.native_deallocation_link, {}),
                ('native_submission_link', 'native submission', adapter.native_submission_link,
                 {'shared_objects': True})):
            try:
                require(inspect(checkout, build, Path(targets['production']), path, **options) == initial[key],
                        label + ' link observations changed')
            except RuntimeError as error:
                raise ValueError(label + ' link recheck refused: ' + str(error)) from error
        packaged = read_file(directory / 'initial-macho-test', MAX_PROBE)
        require(packaged.startswith(b'\x7fELF') and
                {'bytes': len(packaged), 'sha256': sha256(packaged)} == initial['fixture']['packaged'],
                'packaged initial Mach-O fixture changed')
    else:
        require('initial_macho' not in inventory and 'initial_fixture' not in targets,
                'unrequested initial Mach-O native build')
    for name, field in (('source_files', expected_sources['files']),
                        ('compiled_project_inputs', inventory['compiled_project_inputs']),
                        ('generated_inputs', inventory['generated_inputs']), ('system_inputs', inventory['system_inputs'])):
        require(receipt[name] == len(field), 'Server build inventory count differs: ' + name)
    for repository, field in (('.', 'root_commit'), (SERVER, 'server_commit'),
                              ('src/external/bootstrap_cmds', 'bootstrap_commit')):
        require(expected_sources['repositories'][repository]['commit'] == binding[field],
                'Server build repository identity differs')
    return binding


def openssl_link_arguments(raw):
    """Translate the trusted system OpenSSL closure into final-bin native inputs.

    The pinned pkg-config crate treats GNU -l:archive.a as rustc-link-arg. That
    argument belongs to openssl-sys's build, so it does not reach our final bin.
    Preserve library order and repeats, using explicit static native libraries
    at the final cargo rustc boundary. Never evaluate or forward shell/linker text.
    """
    require(isinstance(raw, bytes) and 0 < len(raw) <= 4096,
            'OpenSSL static pkg-config output exceeds its bound')
    try:
        tokens = raw.decode('ascii').split()
    except UnicodeDecodeError as error:
        raise ValueError('OpenSSL static pkg-config output is not ASCII') from error
    require(1 <= len(tokens) <= 64, 'OpenSSL static closure token count differs')
    arguments, libraries = [], []
    for token in tokens:
        if token.startswith('-L'):
            directory = token[2:]
            require(directory in OPENSSL_LINK_DIRECTORIES, 'OpenSSL static search directory differs')
            arguments.extend(('-L', 'native=' + directory))
            continue
        if token == '-pthread':
            name = 'pthread'
        elif token.startswith('-l:lib') and token.endswith('.a'):
            name = token[6:-2]
        elif token.startswith('-l'):
            name = token[2:]
        else:
            raise ValueError('unexpected OpenSSL static link option: ' + token)
        require(name in OPENSSL_LINK_LIBRARIES, 'unexpected OpenSSL static library: ' + name)
        libraries.append(name)
        # rustc rejects repeated +verbatim modifiers for the same archive.
        # All allowed archives use the libNAME.a convention on this Linux target.
        arguments.extend(('-l', 'static=' + name))
    require(libraries.count('ssl') == libraries.count('crypto') == 1 and
            libraries.index('ssl') < libraries.index('crypto'),
            'OpenSSL static closure lacks its ordered ssl/crypto inputs')
    return arguments


def validate_openssl_link(value):
    require(isinstance(value, dict) and set(value) == {'command', 'stdout', 'stdout_sha256', 'rustc_args'} and
            value['command'] == OPENSSL_LINK_COMMAND and isinstance(value['stdout'], str),
            'OpenSSL static link receipt schema differs')
    try:
        raw = value['stdout'].encode('ascii')
    except UnicodeEncodeError as error:
        raise ValueError('OpenSSL static link receipt is not ASCII') from error
    require(value['stdout_sha256'] == sha256(raw) and
            value['rustc_args'] == openssl_link_arguments(raw),
            'OpenSSL static link arguments differ from pkg-config closure')


def openssl_static_link(commands):
    _, raw, _ = commands.run('resolve system OpenSSL static link closure', OPENSSL_LINK_COMMAND, 15)
    arguments = openssl_link_arguments(raw)
    value = {'command': list(OPENSSL_LINK_COMMAND), 'stdout': raw.decode('ascii'),
             'stdout_sha256': sha256(raw), 'rustc_args': arguments}
    validate_openssl_link(value)
    return value


def static_helper_elf(raw):
    """Check the bounded ELF contract used by the protected execveat helper.

    This is a header/segment check, not a general ELF validator or an assertion
    that an arbitrary executable never opens files. The fixed source and binary
    digest bind the helper behavior separately.
    """
    require(isinstance(raw, bytes) and 64 <= len(raw) <= MAX_PROBE and
            raw[:7] == b'\x7fELF\x02\x01\x01', 'mount helper is not bounded little-endian ELF64')
    header = struct.unpack_from('<16sHHIQQQIHHHHHH', raw)
    require(header[1:4] == (3, 62, 1) and header[8:10] == (64, 56) and
            1 <= header[10] <= 128 and 64 <= header[5] <= len(raw) - 56 * header[10],
            'mount helper ELF header or program table differs')
    executable = False
    for index in range(header[10]):
        kind, flags, offset, _, _, size, _, _ = struct.unpack_from(
            '<IIQQQQQQ', raw, header[5] + index * 56)
        require(offset <= len(raw) and size <= len(raw) - offset,
                'mount helper segment exceeds the bound file')
        require(kind != 3, 'mount helper has a dynamic interpreter')  # PT_INTERP
        executable |= kind == 1 and bool(flags & 1) and size > 0
        if kind == 2:  # PT_DYNAMIC: static PIE has relocation metadata.
            require(0 < size <= 64 * 1024 and size % 16 == 0, 'mount helper dynamic table differs')
            terminated = False
            for position in range(offset, offset + size, 16):
                tag, _ = struct.unpack_from('<qQ', raw, position)
                require(tag != 1, 'mount helper has a DT_NEEDED dependency')
                if tag == 0:
                    terminated = True
                    break
            require(terminated, 'mount helper dynamic table is unterminated')
    require(executable, 'mount helper has no executable load segment')
    return {'class': 'ELF64', 'machine': 'x86-64', 'type': 'static-pie',
            'interpreter': False, 'needed': []}


def kernel_features(raw):
    options = dict(line.split('=', 1) for line in raw.decode('ascii').splitlines()
                   if line.startswith('CONFIG_') and '=' in line)
    require(options.get('CONFIG_FS_VERITY') == 'y' and options.get('CONFIG_OVERLAY_FS') in ('y', 'm') and
            options.get('CONFIG_EROFS_FS') in ('y', 'm') and
            options.get('CONFIG_EROFS_FS_BACKED_BY_FILE') == 'y',
            'kernel lacks Composefs, file-backed EROFS, or fs-verity support')
    # METACOPY is the default mount setting, not a separate implementation switch.
    # The native experiment must observe the actual secure metacopy mount path.
    return {key: options.get(key, 'n') for key in
            ('CONFIG_FS_VERITY', 'CONFIG_FS_VERITY_BUILTIN_SIGNATURES', 'CONFIG_OVERLAY_FS',
             'CONFIG_OVERLAY_FS_METACOPY', 'CONFIG_OVERLAY_FS_INDEX', 'CONFIG_OVERLAY_FS_XINO_AUTO',
             'CONFIG_EROFS_FS', 'CONFIG_EROFS_FS_BACKED_BY_FILE')}


def compiler_identity(path, argument):
    require(path.is_absolute() and path.resolve(strict=True) == path, 'compiler path is not canonical')
    raw = read_file(path, 128 * 1024**2)
    version = subprocess.check_output([str(path), argument], timeout=15).decode('utf-8')
    require(re.search(r'\b' + re.escape(RUST_VERSION) + r'\b', version), 'Rust toolchain version differs')
    return {'path': str(path), 'sha256': sha256(raw), 'version': version}


def tool_inventory(cargo, rustc, *, authority=False):
    result = shared.tool_inventory()
    result['rust'] = {'cargo': compiler_identity(cargo, '-V'), 'rustc': compiler_identity(rustc, '-vV')}
    for name in ('ldd', 'pkg-config', 'cc', 'ar'):
        path = shutil.which(name, path=shared.ENVIRONMENT['PATH'])
        require(path is not None, 'required build tool is missing: ' + name)
        resolved = Path(path).resolve(strict=True)
        result[name] = {'path': path, 'resolved_path': str(resolved), 'sha256': file_digest(resolved)}
    if authority:
        result['authority_compilers'] = {}
        for name in ('cc', 'c++'):
            path = Path('/usr/bin/' + name)
            resolved = path.resolve(strict=True)
            result['authority_compilers'][name] = {'path': str(path), 'resolved_path': str(resolved),
                'sha256': file_digest(resolved), 'version': subprocess.check_output(
                    [str(path), '--version'], timeout=15).decode('utf-8')}
    return result


def pack_runtime(target, work, commands, additional=(), *, bound_bridge=None):
    runtime = work / 'probe-runtime'
    runtime.mkdir(mode=0o700)
    inventory, inventories = {}, {}
    for executable in (target,) + tuple(additional):
        _, raw_ldd, _ = commands.run('inventory ' + executable.name +
            ' runtime libraries', ['/usr/bin/ldd', str(executable)], 15)
        inventories[executable.name] = sha256(raw_ldd)
        seen = set()
        for line in raw_ldd.decode('ascii').splitlines():
            words = line.split()
            if not words or words[0].startswith('linux-vdso.'):
                continue
            path = words[2] if len(words) >= 3 and words[1] == '=>' else words[0]
            require(path.startswith('/') and 'not found' not in line, 'unresolved runtime library: ' + line)
            source = Path(path).resolve(strict=True)
            info = source.stat()
            require(info.st_uid == 0 and not info.st_mode & 0o022, 'unprotected host runtime library')
            name = Path(path).name
            require(re.fullmatch('[A-Za-z0-9_.+-]+', name) and name not in seen,
                    'ambiguous runtime library name')
            seen.add(name)
            contents = read_file(source, MAX_PROBE)
            require(contents.startswith(b'\x7fELF'), 'runtime dependency is not ELF')
            entry = {'source_path': str(source), 'bytes': len(contents), 'sha256': sha256(contents)}
            if name in inventory:
                require(inventory[name] == entry, 'executables require conflicting runtime libraries: ' + name)
                continue
            with (runtime / name).open('xb') as output:
                output.write(contents)
            (runtime / name).chmod(0o444)
            inventory[name] = entry
    if bound_bridge is not None:
        path, expected = bound_bridge
        name = initial_macho_api().DISK_BRIDGE
        require(path.name == name and path.is_absolute() and path.resolve(strict=True) == path and
                name not in inventory and not path.is_symlink(), 'invalid bound native disk bridge path')
        contents = read_file(path, MAX_PROBE)
        require(contents.startswith(b'\x7fELF') and {'bytes': len(contents), 'sha256': sha256(contents)} == expected,
                'native disk bridge differs from its selected build')
        with (runtime / name).open('xb') as output:
            output.write(contents)
        (runtime / name).chmod(0o444)
        inventory[name] = {'source_path': str(path), **expected}
    require(len(inventory) <= 32 and sum(item['bytes'] for item in inventory.values()) <= MAX_RUNTIME,
            'combined runtime exceeds its bound')
    write_json(work / 'probe-runtime.json', RUNTIME_MANIFEST)
    return inventory, sha256(encoded(inventories)) if additional else inventories[target.name]


def runtime_sources_stable(inventory):
    for entry in inventory.values():
        raw = read_file(Path(entry['source_path']), MAX_PROBE)
        require(len(raw) == entry['bytes'] and sha256(raw) == entry['sha256'],
                'host source runtime changed after packaging')


def seed_locked_crates(lock, origin, target):
    """Seed only immutable crates.io archives matching the checked-in Cargo.lock."""
    packages = tomllib.loads(read_file(lock, 1024 * 1024).decode())['package']
    expected = {}
    for package in packages:
        if package.get('source') != 'registry+https://github.com/rust-lang/crates.io-index':
            continue
        filename = package['name'] + '-' + package['version'] + '.crate'
        checksum = package['checksum']
        require(re.fullmatch(r'[A-Za-z0-9_.+-]+\.crate', filename) and
                re.fullmatch(r'[a-f0-9]{64}', checksum) and filename not in expected,
                'invalid locked crate name or checksum')
        expected[filename] = checksum
    source = origin / 'cargo-home/registry/cache'
    if not source.is_dir():
        return 0
    require(source.resolve(strict=True) == source, 'crate archive cache is not canonical')
    total = count = 0
    for index in sorted(source.iterdir()):
        if not re.fullmatch(r'index\.crates\.io-[a-f0-9]{16}', index.name):
            continue
        require(index.is_dir() and not index.is_symlink(), 'invalid crate archive index')
        for filename, checksum in expected.items():
            path = index / filename
            if not path.exists():
                continue
            require(path.is_file() and not path.is_symlink(), 'invalid crate archive')
            size = path.stat().st_size
            if size > 16 * 1024**2 or total + size > 128 * 1024**2:
                continue
            raw = read_file(path, 16 * 1024**2)
            require(sha256(raw) == checksum, 'cached crate differs from lock: ' + filename)
            destination = target / 'registry/cache' / index.name / filename
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open('xb') as archive:
                archive.write(raw)
            count += 1
            total += len(raw)
    return count


def verify_prefetched_crates(parent, origin, lock, commit):
    """Admit only the private archive directory from this exact hosted run."""
    require(origin == parent / 'cli-crate-prefetch' and origin.resolve(strict=True) == origin,
            'prefetched crate archive origin differs')
    marker = json.loads(read_file(origin / 'complete.json', MAX_SOURCE))
    require(marker == {'root_commit': commit, 'github_run_id': os.environ['GITHUB_RUN_ID'],
                       'github_run_attempt': os.environ['GITHUB_RUN_ATTEMPT'],
                       'lock_sha256': file_digest(lock)}, 'prefetched crate archive identity differs')


def compile_probe(checkout, work, commands, tools, consumer, *, crate_origin=None, overlap_builds=False, rust_jobs=None):
    cargo, rustc = (tools['rust'][name]['path'] for name in ('cargo', 'rustc'))
    environment = ['/usr/bin/env', 'CARGO_HOME=' + str(work / 'cargo-home'),
                   'CARGO_TARGET_DIR=' + str(work / 'cargo-target'), 'RUSTC=' + rustc]
    require(rust_jobs is None or rust_jobs == 3, 'invalid Cargo worker budget')
    require(not (rust_jobs and overlap_builds), 'conflicting Cargo scheduling experiments')
    if overlap_builds or rust_jobs:
        environment.append('CARGO_BUILD_JOBS=' + str(rust_jobs or 2))
    manifest = checkout / MODULE / 'probe/Cargo.toml'
    dependency_source, patch_contract, patch_receipt = dependency.stage(HERE, work, commands)
    patch_config = dependency.cargo_config(dependency_source, work)
    config_args = ['--config', str(patch_config)]
    lock_before = file_digest(manifest.parent / 'Cargo.lock')
    if crate_origin is not None:
        count = seed_locked_crates(manifest.parent / 'Cargo.lock', crate_origin, work / 'cargo-home')
        print(f'Verified same-run locked crate archives reused: {count}', flush=True)
    _, raw, _ = commands.run('record resolved Rust dependency graph', environment +
        [cargo, 'metadata', '--locked', '--format-version', '1', '--manifest-path', str(manifest)] + config_args, 180)
    metadata = json.loads(raw)
    resolved = dependency.resolved_packages(metadata, dependency_source)
    commands.run('build pinned source-FD-only Composefs probe', environment +
                 [cargo, 'build', '--locked', '--release', '--bin', 'composefs-probe',
                  '--manifest-path', str(manifest)] + config_args, 420)
    require(dependency.inspect(dependency_source, patch_contract, patched=True) ==
            {key: patch_receipt[key] for key in ('source_digest', 'tracked_files', 'source_bytes')} and
            file_digest(manifest.parent / 'Cargo.lock') == lock_before,
            'patched dependency or Cargo lock changed during build')
    compiled = work / 'cargo-target/release/composefs-probe'
    # Cargo links the release name to its deps output. Read that ordinary build
    # artifact stably, then hand off a new single-link copy; privileged and guest
    # input readers retain their single-link requirements.
    reader = load('composefs_cargo_artifact_reader', EROFS / 'vm-prepare.py')
    binary = reader.regular(compiled, MAX_PROBE, contents=True, single_link=False)
    require(binary.startswith(b'\x7fELF'), 'compiled probe is not an ELF executable')
    target = work / 'composefs-probe'
    with target.open('xb') as output:
        output.write(binary)
    target.chmod(0o555)
    helper_build = None
    if consumer is not None:
        openssl_link = openssl_static_link(commands)
        commands.run('build dedicated static Composefs mount helper', environment +
            ['RUSTFLAGS=' + HELPER_BUILD['rustflags'], 'OPENSSL_STATIC=' + HELPER_BUILD['openssl_static'],
             cargo, 'rustc', '--locked', '--release', '--bin', MOUNT_HELPER,
             '--target', HELPER_BUILD['target'], '--manifest-path', str(manifest)] + config_args +
             ['--'] + openssl_link['rustc_args'], 420)
        helper_raw = reader.regular(work / 'cargo-target' / HELPER_BUILD['target'] / 'release' / MOUNT_HELPER,
                                    MAX_PROBE, contents=True, single_link=False)
        helper_build = {**HELPER_BUILD, 'elf': static_helper_elf(helper_raw), 'openssl_link': openssl_link}
        with (work / MOUNT_HELPER).open('xb') as output:
            output.write(helper_raw)
        (work / MOUNT_HELPER).chmod(0o555)
        require(dependency.inspect(dependency_source, patch_contract, patched=True) ==
                {key: patch_receipt[key] for key in ('source_digest', 'tracked_files', 'source_bytes')} and
                file_digest(manifest.parent / 'Cargo.lock') == lock_before,
                'patched dependency or Cargo lock changed during helper build')
    build = {'rust_version': RUST_VERSION, 'upstream_rev': UPSTREAM_REV,
             'lockfile_sha256': file_digest(manifest.parent / 'Cargo.lock'),
             'default_features': False, 'features': [], 'resolved_composefs': resolved,
             'erofs_source_fd_required': True, 'proc_source_fallback': False,
             'dependency_patch': patch_receipt,
             'dependency_graph_sha256': sha256(raw),
             'compilers': tools['rust']}
    if helper_build is not None:
        build['mount_helper'] = helper_build
    return build, sha256(binary)


def reuse_paired_server(checkout, work, origin, server_sources, commit, *, primary='sudo_version', selected_fork=False):
    """Copy only the previous successful invocation's verified native payload, never guest state."""
    previous = json.loads(read_file(origin / 'report.json', MAX_SOURCE))
    require(previous.get('status') == 'completed' and previous.get('root_commit') == commit and
            previous.get('github_run_id') == os.environ['GITHUB_RUN_ID'] and
            previous.get('github_run_attempt') == os.environ['GITHUB_RUN_ATTEMPT'] and
            previous.get('server_startup_build_stable') is True and
            previous.get('initial_macho_stable') is True and previous.get('source_stable') is True and
            primary in ('sudo_version', 'ordinary_context_lifecycle', 'ordinary_returning_exec', 'selected_fork') and
            previous.get('initial_macho', {}).get(primary) is True and
            (previous.get('initial_macho', {}).get('selected_fork') is True) == selected_fork and
            not previous.get('initial_macho', {}).get('selected_child_exec', False),
            'previous primary run did not complete its native build checks')
    binding = verify_server_build(checkout, origin, server_sources, previous['server_startup'],
                                  initial_macho=True, **({'selected_fork': True} if selected_fork else {}))
    destination = work / SERVER_PAYLOAD
    destination.mkdir(mode=0o700)
    # The original build directory remains the provenance origin; the new VM
    # gets a distinct verified payload with only these known native files.
    for name, maximum in (('build-receipt.json', MAX_SERVER_RECEIPT),
                          ('build-inventory.json', MAX_SERVER_INVENTORY),
                          ('runtime.json', MAX_SERVER_INVENTORY),
                          ('darlingserver', MAX_PROBE), ('server-startup-test', MAX_PROBE),
                          ('initial-macho-receipt.json', MAX_SERVER_RECEIPT),
                          ('initial-macho-test', MAX_PROBE)):
        path = destination / name
        path.write_bytes(read_file(origin / SERVER_PAYLOAD / name, maximum))
        path.chmod(0o755 if name in (*SERVER_BINARIES, 'initial-macho-test') else 0o444)
    server_payload(binding, destination)
    projection = work / 'server-startup-build/build'
    projection.mkdir(parents=True, mode=0o700)
    for name, maximum in (('native-deallocation-link.json', 16 * 1024),
                          ('native-submission-link.json', 64 * 1024)):
        (projection / name).write_bytes(read_file(origin / 'server-startup-build/build' / name, maximum))
    return binding


def reuse_paired_helpers(work, origin, commit, before, tools, authority):
    """Reuse three immutable host binaries, not the earlier VM or its results."""
    previous = json.loads(read_file(origin / 'report.json', MAX_SOURCE))
    require(previous.get('status') == 'completed' and previous.get('root_commit') == commit and
            previous.get('github_run_id') == os.environ['GITHUB_RUN_ID'] and
            previous.get('github_run_attempt') == os.environ['GITHUB_RUN_ATTEMPT'] and
            all(previous.get(key) is True for key in
                ('source_stable', 'tools_stable', 'authority_source_stable', 'consumer_stable',
                 'mount_helper_stable', 'initial_macho_stable', 'server_startup_build_stable')),
            'previous same-run helper inputs or execution did not complete')
    expected_sources = source_receipt(before, authority)
    for name in ('sources-before.json', 'sources-after.json'):
        require(json.loads(read_file(origin / name, MAX_SOURCE)) == expected_sources,
                'shared helper sources differ')
    for name in ('tools-before.json', 'tools-after.json'):
        require(json.loads(read_file(origin / name, MAX_SOURCE)) == tools,
                'shared helper toolchain differs')
    raw = read_file(origin / 'guest-input.json', MAX_SOURCE)
    value = json.loads(raw)
    validate_contract(value)
    require(sha256(raw) == previous['input_sha256'] and value['root_commit'] == commit and
            value['source_files'] == before and value['source_digest'] == previous['source_digest'] and
            value['authority'] == previous['authority'] and
            {key: value['authority'][key] for key in ('server_commit', 'source_files', 'source_digest')} ==
            expected_sources['authority'], 'shared helper input binding differs')
    build = json.loads(read_file(origin / 'build-report.json', MAX_SOURCE))
    require(build == value['build'] == previous['build'] and build['compilers'] == tools['rust'],
            'shared helper build receipt differs')
    consumer_api = authority_controller()
    artifacts = (
        ('composefs-probe', MAX_PROBE, value['probe_sha256'], previous['probe_sha256']),
        (MOUNT_HELPER, MAX_PROBE, value['mount_helper_sha256'], previous['mount_helper_sha256']),
        ('authority-consumer', consumer_api.MAX_CONSUMER, value['authority']['consumer_sha256'],
         previous['authority']['consumer_sha256']),
    )
    verified = {}
    for name, limit, expected, reported in artifacts:
        data = read_file(origin / name, limit)
        require(data.startswith(b'\x7fELF') and sha256(data) == expected == reported,
                'shared helper binary differs: ' + name)
        verified[name] = data
    require(static_helper_elf(verified[MOUNT_HELPER]) == build['mount_helper']['elf'],
            'shared mount helper ELF binding differs')
    for name, data in verified.items():
        with (work / name).open('xb') as output:
            output.write(data)
        (work / name).chmod(0o555)
    # Runtime dependencies are freshly enumerated for the new profile.
    build.pop('runtime_ldd_sha256')
    return build, value['probe_sha256']


def stage_paired_initrd(work, origin, commit, before, kernel):
    """Stage only a previously generated boot archive and its package inventory."""
    previous = json.loads(read_file(origin / 'report.json', MAX_SOURCE))
    preparation = json.loads(read_file(origin / 'prepare-report.json', MAX_SOURCE))
    require(previous.get('status') == 'completed' and previous.get('root_commit') == commit and
            previous.get('github_run_id') == os.environ['GITHUB_RUN_ID'] and
            previous.get('github_run_attempt') == os.environ['GITHUB_RUN_ATTEMPT'] and
            previous.get('source_stable') is True and previous.get('tools_stable') is True and
            previous.get('base_and_boot_artifacts_stable') is True and
            previous.get('expected_kernel') == kernel and
            previous.get('source_digest') == sha256(encoded(before)) and
            preparation.get('status') == 'passed' and
            preparation.get('input_sha256') == previous.get('input_sha256') and
            preparation.get('root_commit') == commit and
            preparation.get('source_digest') == previous['source_digest'],
            'previous boot archive did not complete its same-run bindings')
    commands = [row for row in preparation['commands'] if row.get('name') == 'package-inventory']
    require(len(commands) == 1 and commands[0].get('exit_code') == 0 and
            commands[0].get('process_reaped') is True and
            re.fullmatch(r'prepare-[0-9]+-package-inventory\.log', commands[0].get('log', '')),
            'previous package inventory log differs')
    packages = read_file(origin / commands[0]['log'], MAX_SOURCE)
    require(commands[0]['sha256'] == sha256(packages) and commands[0]['bytes'] == len(packages),
            'previous package inventory bytes differ')
    raw = read_file(origin / 'initrd', 512 * 1024**2)
    require(preparation['artifacts']['initrd'] == {'bytes': len(raw), 'sha256': sha256(raw)},
            'previous boot archive differs')
    seed = {'root_commit': commit, 'source_digest': previous['source_digest'], 'kernel': kernel,
            'packages_sha256': sha256(packages), 'initrd': preparation['artifacts']['initrd']}
    for name, data in (('initrd-seed.json', encoded(seed)), ('initrd-seed-packages', packages),
                       ('initrd-seed-image', raw)):
        with (work / name).open('xb') as output:
            output.write(data)
        (work / name).chmod(0o444)
    return sha256(encoded(seed))


MAX_PACKAGE_ARCHIVE = 128 * 1024**2
MAX_PACKAGE_ARCHIVES = 512 * 1024**2
MAX_PACKAGE_COUNT = 256


def package_archive_identity(name):
    # APT escapes epoch colons in cache leaf names. Allow no separators,
    # glob characters, whitespace or arbitrary URI-encoded bytes.
    require(isinstance(name, str) and len(name) <= 255, 'invalid package archive name')
    match = re.fullmatch(r'([a-z0-9][a-z0-9+.-]*)_([0-9A-Za-z.+~:%-]+)_([a-z0-9-]+)\.deb', name)
    require(match is not None, 'invalid package archive name')
    package, version, arch = match.groups()
    version = version.replace('%3a', ':').replace('%3A', ':')
    require('%' not in version and re.fullmatch(r'[0-9A-Za-z.+~:-]+', version),
            'invalid package archive version')
    return package, version, arch


def validate_package_archive_manifest(rows):
    require(isinstance(rows, dict) and len(rows) <= MAX_PACKAGE_COUNT,
            'package archive count exceeds bound')
    total = 0
    for name, value in rows.items():
        package_archive_identity(name)
        require(isinstance(value, dict) and set(value) == {'bytes', 'sha256'} and
                type(value['bytes']) is int and 0 < value['bytes'] <= MAX_PACKAGE_ARCHIVE and
                isinstance(value['sha256'], str) and re.fullmatch('[0-9a-f]{64}', value['sha256']),
                'invalid package archive binding')
        total += value['bytes']
    require(total <= MAX_PACKAGE_ARCHIVES, 'package archive bytes exceed bound')


def stage_paired_package_archives(work, origin):
    # Called only after stage_paired_initrd checked the successful same-run
    # origin. These are untrusted download candidates until fresh APT metadata
    # in the next guest independently matches size and SHA-256.
    preparation = json.loads(read_file(origin / 'prepare-report.json', MAX_SOURCE))
    rows = preparation.get('package_archive_export', {})
    validate_package_archive_manifest(rows)
    if not rows:
        return None
    exported = origin / 'apt-export'
    require(exported.resolve(strict=True) == exported and exported.is_dir(), 'noncanonical package export directory')
    destination = work / 'apt-seed'
    destination.mkdir(mode=0o700)
    for name, value in rows.items():
        data = read_file(exported / name, MAX_PACKAGE_ARCHIVE)
        require(value == {'bytes': len(data), 'sha256': sha256(data)}, 'previous package archive differs')
        with (destination / name).open('xb') as output:
            output.write(data)
        (destination / name).chmod(0o444)
    raw = encoded(rows)
    with (destination / 'manifest.json').open('xb') as output:
        output.write(raw)
    return sha256(raw)


def build_runtime(checkout, work, commands, consumer, server_sources, initial_core, commit, probe,
                  *, selected_fork=False, server_origin=None):
    server_binding = initial_binding = None
    additional = (consumer,) if consumer is not None else ()
    if server_sources is None:
        require(initial_core is None, 'initial Mach-O build needs Server sources')
    else:
        server_binding = verify_server_build(checkout, server_origin or work, server_sources,
            initial_macho=initial_core is not None, selected_fork=selected_fork)
        if server_origin is not None:
            server_payload(server_binding, work / SERVER_PAYLOAD)
        additional += tuple(work / SERVER_PAYLOAD / name for name in SERVER_BINARIES)
        if initial_core is not None:
            initial_api = initial_macho_api()
            initial_binding = initial_api.make_binding(initial_core, work / SERVER_PAYLOAD)
            require(initial_binding['root_commit'] == commit and
                    initial_binding['server_commit'] == server_binding['server_commit'],
                    'initial Mach-O build selected different source commits')
            initial_api.stage_payload(initial_binding, initial_core, work / SERVER_PAYLOAD,
                                      work / INITIAL_MACHO_PAYLOAD)
            additional += (work / SERVER_PAYLOAD / 'initial-macho-test',
                           initial_api.runtime_loader(initial_binding, initial_core))
    bound_bridge = None
    if initial_binding is not None and 'disk_image_generation' in initial_binding:
        bridge = initial_api.disk_bridge(initial_binding, initial_core)
        additional += (bridge,)
        bound_bridge = (bridge, initial_binding['disk_bridge'])
    build, probe_hash = probe.result()
    inventory, build['runtime_ldd_sha256'] = pack_runtime(work / 'composefs-probe', work, commands, additional,
                                                       bound_bridge=bound_bridge)
    write_json(work / 'build-report.json', build)
    return build, inventory, probe_hash, server_binding, initial_binding


def coordinated_boot_command(work, argv, watch_seconds, lock, *, ready_script=None):
    """Refresh hosted access immediately before QEMU, inside the boot lock."""
    if ready_script is not None:
        require(ready_script.is_absolute() and ready_script.resolve(strict=True) == ready_script and
                ready_script.is_file(), 'invalid KVM readiness helper')
        # The caller admits this only on a verified hosted run. Commands.run
        # uses a scrubbed environment; forward just the required hosted marker.
        # Refresh and open-test the existing device in the same locked lane.
        argv = ['/usr/bin/env', 'RUNNER_ENVIRONMENT=github-hosted', '/bin/bash', '-c',
                '/usr/bin/timeout -k 2s 15s /bin/bash "$1" || exit $?; shift; exec "$@"',
                'kvm-ready', str(ready_script), *argv]
        watch_seconds += 20
    if lock is None:
        return argv, watch_seconds
    require(work.parent.parent.name == 'related-profiles' and
            lock == work.parent.parent / 'boot.lock' and
            lock.resolve(strict=True) == lock, 'invalid related boot lock path')
    state = lock.lstat()
    require(stat.S_ISREG(state.st_mode) and state.st_uid == os.getuid() and
            state.st_nlink == 1 and stat.S_IMODE(state.st_mode) == 0o600,
            'related boot lock is not private')
    # No-fork transfers the lock into timeout/QEMU. The budget includes
    # waiting for a sibling, but QEMU's original timeout is unchanged.
    return ['/usr/bin/flock', '--exclusive', '--timeout', '900', '--no-fork',
            str(lock), *argv], watch_seconds + 900


def record_boot_result(work, report, boot, stderr):
    report.update(qemu_exit_code=boot['exit_code'], qemu_process_reaped=boot['process_reaped'])
    serial = work / 'serial.log'
    if not serial.is_file():
        # A preboot KVM/QEMU failure is not a guest qualification failure.
        # Keep a bounded diagnostic as well as the full command receipt.
        report['qemu_startup_stderr'] = stderr[:MAX_FAILURE_STDERR_TEXT].decode('utf-8', 'replace')
        report['qemu_startup_stderr_truncated'] = len(stderr) > MAX_FAILURE_STDERR_TEXT
        raise ValueError('QEMU did not produce a serial log; exit ' + str(boot['exit_code']))
    report.update(serial_sha256=file_digest(serial), serial_bytes=serial.stat().st_size)


def verify_preparation(work, report, contract, *, parallel_artifacts=False):
    require(report.get('kind') == 'darling-composefs-vm-prepare' and report.get('status') == 'passed' and
            report.get('native_executed') is False and all(report.get(key) is True for key in
                ('rootfs_removed', 'mounts_removed', 'ext4_verity_feature')) and
            all(report.get(key) is False for key in UNQUALIFIED),
            'Composefs preparation or cleanup is incomplete')
    require('initial_macho_joined' not in report and 'macho_initial_execution_qualified' not in report,
            'VM preparation cannot qualify initial Mach-O execution')
    for key in ('root_commit', 'source_digest', 'source_files', 'probe_sha256', 'probe_runtime_sha256', 'runtime_files', 'build'):
        require(report.get(key) == contract[key], 'preparation binding differs: ' + key)
    if contract.get('mode') == 'authority':
        require(report.get('mode') == 'authority' and report.get('authority') == contract['authority'] and
                report.get('mount_helper_sha256') == contract['mount_helper_sha256'],
                'preparation authority binding differs')
    if 'server_startup' in contract:
        require(report.get('server_startup') == contract['server_startup'],
                'preparation Server startup binding differs')
    else:
        require('server_startup' not in report, 'unrequested Server startup preparation')
    if 'initial_macho' in contract:
        require(report.get('initial_macho') == contract['initial_macho'] and
                report.get('initial_macho_staged') is True,
                'preparation initial Mach-O binding or staging differs')
    else:
        require('initial_macho' not in report and 'initial_macho_staged' not in report,
                'unrequested initial Mach-O preparation')
    if 'retained_memory' in contract:
        require(report.get('retained_memory') == contract['retained_memory'] and
                report.get('retained_memory_staged') is True and
                'retained_memory_anonymous_qualified' not in report,
                'retained-memory preparation binding or staging differs')
    else:
        require(all(key not in report for key in ('retained_memory', 'retained_memory_staged',
                    'retained_memory_anonymous_qualified')), 'unrequested retained-memory preparation')
    # The shared validator owns artifact bounds, ownership, hashes and kernel
    # binding. Its two old source digest fields both bind our one complete map.
    adapted = dict(contract, vm_source_digest=contract['source_digest'])
    shared.verify_preparation(work, dict(report, vm_source_digest=report['source_digest']), adapted,
                              **({'parallel_artifacts': True} if parallel_artifacts else {}))


def extract_guest(work, commands, *, convert_jobs=None):
    require(convert_jobs is None or type(convert_jobs) is int and convert_jobs in (2, 4),
            'invalid bounded VM conversion concurrency')
    # Only the fixed receipt directory changes. Reuse the complete transport;
    # rewrite its known debugfs operands, never guest-controlled command text.
    class Transport:
        def run(self, label, argv, seconds, **kwargs):
            arguments = list(argv)
            if arguments[0:2] == ['/usr/bin/qemu-img', 'convert'] and convert_jobs is not None:
                # Only scheduling changes; preserve raw output, journal replay
                # and every subsequent receipt inspection.
                arguments[2:2] = ['-m', str(convert_jobs)]
            if arguments[0] == '/usr/sbin/debugfs':
                require(arguments[1] == '-R' and arguments[2].startswith(('stat ', 'dump ')),
                        'unexpected shared disk read operation')
                arguments[2] = arguments[2].replace('/var/lib/erofs-results/', GUEST_OUTPUT + '/')
            return commands.run(label, arguments, seconds, **kwargs)
    return shared.extract_guest(work, Transport())


def verify_native(value, contract):
    authority = contract.get('mode') == 'authority'
    require(isinstance(value, dict) and value.get('kind') ==
            ('darling-composefs-authority-native' if authority else 'darling-composefs-native'),
            'native receipt kind differs')
    for key in ('nonce', 'source_digest', 'actor_uid', 'actor_gid', 'probe_sha256',
                'probe_runtime_sha256', 'payload_sha256'):
        require(value.get(key) == contract[key], 'native binding differs: ' + key)
    require(all(value.get(key) is False for key in UNQUALIFIED), 'native wider qualification promoted')
    require(all(value.get(key) is True for key in ('root_fixture_removed', 'all_children_reaped',
                'outer_mounts_unchanged', 'private_proc_verified', 'private_proc_removed')),
            'native cleanup or private procfs was not verified')
    require(value.get('status') in ('completed', 'blocked', 'failed'), 'native execution status differs')
    if 'server_startup' not in contract:
        require('server_startup_joined' not in value,
                'unrequested native Server startup outcome')
    if authority:
        require(value.get('mount_helper_sha256') == contract['mount_helper_sha256'],
                'native dedicated helper binding differs')
        for key, field in (('server_commit', 'server_commit'), ('authority_source_digest', 'source_digest'),
                           ('consumer_sha256', 'consumer_sha256')):
            require(value.get(key) == contract['authority'][field], 'native authority binding differs: ' + key)
        require(all(type(value.get(key)) is bool for key in AUTHORITY_OUTCOMES) and
                (value['status'] != 'completed' or value['authority_joined'] is True) and
                all(value[key] is (value['status'] == 'completed') for key in AUTHORITY_OUTCOMES[1:]),
                'authority receipt lacks its verified authority, capture/drop, instance-lifetime or source-FD joins')
        if 'server_startup' in contract:
            require(type(value.get('server_startup_joined')) is bool and
                    value['server_startup_joined'] is (value['status'] == 'completed'),
                    'native Server startup outcome is absent or disagrees with completion')
            if value['status'] == 'completed':
                load('composefs_native_server_result', HERE / 'server.py').validate_result(
                    value.get('authority', {}).get('server_startup'), contract['server_startup'],
                    counted_read='retained_memory' in contract)
        else:
            require('server_startup_joined' not in value and
                    'server_startup' not in value.get('authority', {}),
                    'unrequested native Server startup evidence')
    elif value['status'] == 'completed':
        require(type(value.get('identity_gate')) is bool and type(value.get('adoption_eligible')) is bool and
                value.get('candidate_status') == ('supported' if value['adoption_eligible'] else 'blocked') and
                (value['identity_gate'] or value['adoption_eligible'] is False),
                'candidate status cannot hide an identity refusal')
    if 'initial_macho' in contract:
        require(value.get('initial_macho_binding_sha256') == sha256(encoded(contract['initial_macho'])) and
                all(type(value.get(key)) is bool and value[key] is (value['status'] == 'completed')
                    for key in ('initial_macho_joined', 'macho_initial_execution_qualified')),
                'native initial Mach-O binding or outcome differs from completion')
        if value['status'] == 'completed':
            require(isinstance(value.get('authority'), dict) and
                    all(value['authority'].get(key) is True for key in
                        ('initial_macho_joined', 'macho_initial_execution_qualified')),
                    'namespace initial Mach-O outcome differs from native completion')
            initial_macho_fixture().validate_result(
                value.get('authority', {}).get('initial_macho'), contract['initial_macho'])
    else:
        require(all(key not in value for key in ('initial_macho_joined',
                    'macho_initial_execution_qualified', 'initial_macho_binding_sha256', 'initial_macho')) and
                all(key not in value.get('authority', {}) for key in
                    ('initial_macho', 'initial_macho_joined', 'macho_initial_execution_qualified')),
                'unrequested native initial Mach-O evidence')


def bounded_actor_stderr(value):
    """Project existing actor evidence without replacing its full-byte reference."""
    if (not isinstance(value, dict) or type(value.get('bytes')) is not int or
            not 0 <= value['bytes'] <= 128 * 1024 or
            not isinstance(value.get('sha256'), str) or not re.fullmatch('[0-9a-f]{64}', value['sha256']) or
            not isinstance(value.get('text'), str) or type(value.get('truncated')) is not bool):
        return None
    # At most 2,049 code points are encoded; discard an incomplete final UTF-8
    # character instead of expanding a cut byte into a replacement character.
    preview = value['text'][:MAX_FAILURE_STDERR_TEXT + 1].encode('utf-8', 'replace')
    return {'bytes': value['bytes'], 'sha256': value['sha256'],
            'text': preview[:MAX_FAILURE_STDERR_TEXT].decode('utf-8', 'ignore'),
            'truncated': value['truncated'] or len(preview) > MAX_FAILURE_STDERR_TEXT}


def verify_guest(work, contract, transport, observation):
    require(all(transport['files'][name]['status'] == 'extracted' for name in shared.GUEST_FILES),
            'VM did not supply the complete fixed receipt set')
    output = work / 'guest'
    report = json.loads(read_file(output / 'guest-report.json'))
    native = json.loads(read_file(output / 'native.json'))
    require(report.get('kind') == 'darling-composefs-linux-vm-result' and
            report.get('input_sha256') == file_digest(work / 'guest-input.json'), 'guest invocation differs')
    for key in ('nonce', 'root_commit', 'source_digest', 'actor_uid', 'actor_gid', 'probe_sha256',
                'probe_runtime_sha256', 'payload_sha256', 'runtime_files', 'build'):
        require(report.get(key) == contract[key], 'guest binding differs: ' + key)
    if contract.get('mode') == 'authority':
        require(report.get('mode') == 'authority' and report.get('authority') == contract['authority'] and
                report.get('mount_helper_sha256') == contract['mount_helper_sha256'] and
                report.get('mount_helper_stable') is True and
                report.get('authority_source_stable') is True and report.get('consumer_stable') is True,
                'guest authority binding or stability differs')
    if 'server_startup' in contract:
        require(report.get('server_startup') == contract['server_startup'] and
                report.get('server_startup_stable') is True,
                'guest Server startup binding or stability differs')
    else:
        require('server_startup' not in report and 'server_startup_joined' not in report,
                'unrequested guest Server startup evidence')
    if 'initial_macho' in contract:
        require(report.get('initial_macho') == contract['initial_macho'] and
                report.get('initial_macho_stable') is True,
                'guest initial Mach-O binding or stability differs')
    else:
        require(all(key not in report for key in ('initial_macho', 'initial_macho_joined',
                    'initial_macho_stable', 'macho_initial_execution_qualified')),
                'unrequested guest initial Mach-O evidence')
    for channel in ('stdout', 'stderr'):
        name = 'native.json' if channel == 'stdout' else 'native.stderr'
        require(report.get('native_' + channel + '_sha256') == transport['files'][name]['sha256'],
                'native output bytes differ from guest receipt')
    observation.update(native_launched=report.get('native_launched') is True,
                       native_status=native.get('status'), guest_status=report.get('status'))
    if native.get('status') != 'completed':
        authority_failure = native.get('authority')
        authority_failure = authority_failure if isinstance(authority_failure, dict) else {}
        startup_failure = authority_failure.get('startup')
        startup_failure = startup_failure if isinstance(startup_failure, dict) else {}
        server_failure = authority_failure.get('server_startup')
        server_failure = server_failure if isinstance(server_failure, dict) else {}
        actor_diagnostics = server_failure.get('actor_diagnostics')
        actor_diagnostics = actor_diagnostics if isinstance(actor_diagnostics, dict) else {}
        observation['native_failure'] = {
            'status': native.get('status'),
            'error': native.get('error'),
            'authority_status': authority_failure.get('status'),
            'authority_error': authority_failure.get('error'),
            'startup_status': startup_failure.get('status'),
            'startup_error': startup_failure.get('error'),
            'server_startup_status': server_failure.get('status'),
            'server_startup_error': server_failure.get('error'),
            'server_startup_actor_stderr': bounded_actor_stderr(actor_diagnostics.get('stderr'))}
    verify_native(native, contract)
    if 'retained_memory' in contract:
        require(report.get('retained_memory') == contract['retained_memory'],
                'guest retained-memory binding differs')
        validate_retained_memory_result(report.get('retained_memory_probe'), contract, report['input_sha256'])
        require(report.get('retained_memory_anonymous_qualified') is True,
                'guest retained-memory profile did not complete')
        if native['status'] == 'completed':
            require(report.get('counted_read_fixture_joined') is True and
                    report.get('counted_read_delivery') ==
                        native.get('authority', {}).get('server_startup', {}).get('observations', {}).get('counted_read_delivery') and
                    isinstance(report.get('counted_read_delivery'), dict),
                    'guest counted-read result is absent or differs from native Server execution')
            observation.update(counted_read_delivery=report['counted_read_delivery'],
                               counted_read_fixture_joined=True)
        else:
            require(all(key not in report for key in ('counted_read_delivery', 'counted_read_fixture_joined')),
                    'incomplete native run supplied guest counted-read completion')
        observation.update(retained_memory_probe=report['retained_memory_probe'],
                           retained_memory_anonymous_qualified=True)
    else:
        require(all(key not in report for key in ('retained_memory', 'retained_memory_probe',
                    'retained_memory_anonymous_qualified', 'counted_read_delivery',
                    'counted_read_fixture_joined')), 'unrequested retained-memory guest evidence')
    if contract.get('mode') == 'authority':
        require(all(type(report.get(key)) is bool and report[key] is native[key]
                    for key in AUTHORITY_OUTCOMES),
                'guest authority component outcomes differ from native evidence')
    if 'server_startup' in contract:
        require(type(report.get('server_startup_joined')) is bool and
                report['server_startup_joined'] is native['server_startup_joined'],
                'guest Server startup outcome differs from native evidence')
    if 'initial_macho' in contract:
        require(all(type(report.get(key)) is bool and report[key] is native[key]
                    for key in ('initial_macho_joined', 'macho_initial_execution_qualified')),
                'guest initial Mach-O outcome differs from native evidence')
    require(all(report.get(key) is True for key in ('native_launched', 'native_process_reaped',
        'source_stable', 'tools_stable', 'kernel_artifacts_stable', 'runtime_stable')) and
        all(report.get(key) is False for key in UNQUALIFIED), 'guest stability or qualification differs')
    expected_sources = source_receipt(contract['source_files'], contract.get('authority'))
    require(json.loads(read_file(output / 'sources-before.json')) == expected_sources ==
            json.loads(read_file(output / 'sources-after.json')), 'guest source inventories differ')
    require(read_file(output / 'tools-before.json') == read_file(output / 'tools-after.json'),
            'guest tool inventories changed')
    require(report.get('kernel', {}).get('observed_uname', {}).get('release') == contract['kernel']['release'] and
            report['kernel'].get('image_sha256') == contract['kernel']['image_sha256'] and
            report['kernel'].get('config_sha256') == contract['kernel']['config_sha256'], 'observed kernel differs')
    require(report.get('status') == report.get('native_status') == native['status'] and
            report.get('native_exit_code') == (0 if native['status'] == 'completed' else 2),
            'guest and native status disagree')
    return report, native


def compile_authority(commands, command):
    commands.run('compile production-linked Composefs authority fixture on host', command, 180)


def build_server_and_download(pool, work, commands, pins, server_command, authority_command, build_probe, *, cache=None, overlap_builds=False):
    downloads = pool.submit(shared.download_inputs, work, commands, pins, **({'cache': cache} if cache else {}))
    server = pool.submit(commands.run, 'build actual native Server and startup fixture on host', server_command, 920) if server_command is not None else None
    # The probe owns its Cargo home, target and dependency checkout. During
    # the resource-gated experiment it can start before the authority compiler
    # finishes; the caller joins all workers even on failure before staging.
    probe = pool.submit(build_probe) if overlap_builds else None
    if authority_command is not None:
        compile_authority(commands, authority_command)
    if probe is None:
        probe = pool.submit(build_probe)
    if server is not None:
        server.result()
    return downloads.result(), probe


def prepare_host_inputs(work, commands, pins, tools_before):
    # Work on independent, freshly downloaded kernel and payload paths.
    extracted = work / 'kernel-extract'
    extracted.mkdir(mode=0o700)
    for package in ('kernel-image.deb', 'kernel-modules.deb'):
        commands.run('inspect selected ' + package, ['/usr/bin/dpkg-deb', '-x',
                     str(work / 'downloads' / package), str(extracted)], 120)
    require(pins['kernel']['release'] == RELEASE, 'shared kernel pin changed')
    config_raw = read_file(extracted / ('boot/config-' + RELEASE))
    kernel = {'release': RELEASE, 'image_sha256': file_digest(extracted / ('boot/vmlinuz-' + RELEASE)),
              'config_sha256': sha256(config_raw)}
    features = kernel_features(config_raw)
    payload = work / 'native-payload'
    commands.run('compile inert native payload on host', [tools_before['gcc']['path'], '-std=c11',
        '-O2', '-Wall', '-Wextra', '-Werror', str(EROFS / 'payload.c'), '-o', str(payload)], 30)
    return kernel, features, payload


def native_server_worker_options(jobs, server_origin):
    """Limit only the fresh native CMake producer, never reuse or qualification."""
    if jobs is None:
        return []
    require(type(jobs) is int and jobs in (3, 4) and server_origin is None,
            'native worker tuning requires a fresh bounded Server build')
    return ['--jobs', str(jobs)]


def run(args):
    report = {'format': 1, 'kind': 'darling-composefs-linux73-host-run', 'status': 'blocked',
              'vm_launched': False, 'native_launched': False, **UNQUALIFIED}
    work = commands = None
    try:
        authority_mode = args.authority
        server_mode = args.server_startup
        initial_core = getattr(args, 'initial_macho_build', None)
        initial_mode = initial_core is not None
        selected_fork = False
        server_origin = getattr(args, 'reuse_server_build', None)
        crate_origin = getattr(args, 'reuse_crate_archives', None)
        prefetched_crates = getattr(args, 'prefetched_crates', None)
        require(crate_origin is None or prefetched_crates is None, 'crate archive origins cannot be combined')
        reuse_initrd = getattr(args, 'reuse_prepared_initrd', False)
        require(not reuse_initrd or (server_origin is not None and initial_mode and authority_mode),
                'initramfs reuse requires the exact same-run Server origin')
        reuse_helpers = getattr(args, 'reuse_host_helpers', False)
        require(not reuse_helpers or (server_origin is not None and authority_mode and initial_mode),
                'helper reuse requires validated same-run Server reuse')
        rust_jobs = getattr(args, 'rust_jobs', None)
        parallel_artifacts = getattr(args, 'parallel_image_verification', False)
        if rust_jobs or parallel_artifacts:
            require(initial_mode and server_mode and authority_mode and
                    os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted' and
                    os.environ.get('GITHUB_REF') == MANAGED_EXEC_REF and
                    os.environ.get('MANAGED_EXEC_PROFILE') in ('selected', 'childexec'),
                    'critical path experiment requires selected hosted qualification')
        require(not rust_jobs or server_origin is None, 'Cargo budget requires a fresh producer')
        overlap_builds = getattr(args, 'overlap_host_builds', False)
        require(not overlap_builds or (initial_mode and server_mode and authority_mode and
                server_origin is None and os.environ.get('GITHUB_REF') == MANAGED_EXEC_REF and
                os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted' and
                os.environ.get('MANAGED_EXEC_PROFILE') == 'selected'),
                'overlap requires fresh selected hosted qualification')
        if overlap_builds:
            report['overlapped_host_builds'] = True
        convert_jobs = getattr(args, 'vm_convert_jobs', None)
        package_experiment = getattr(args, 'package_archive_experiment', False)
        packed_metadata = getattr(args, 'packed_ext4_metadata', False)
        initrd_fast = getattr(args, 'initrd_fast_benchmark', False)
        if convert_jobs is not None or package_experiment or packed_metadata or initrd_fast:
            require(initial_mode and authority_mode and server_mode and
                    os.environ.get('GITHUB_REF') == MANAGED_EXEC_REF and
                    os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted' and
                    os.environ.get('MANAGED_EXEC_PROFILE') in ('selected', 'childexec'),
                    'VM preparation benchmarks require grouped selected hosted qualification')
        if convert_jobs is not None:
            report['vm_convert_jobs'] = convert_jobs
        retained_mode = getattr(args, 'retained_memory_probe', False)
        require(not retained_mode or initial_mode, '--retained-memory-probe requires --initial-macho-build')
        approved_workflow = workflow_allowed(os.environ.get('GITHUB_REF'), os.environ.get('GITHUB_WORKFLOW'),
            authority=authority_mode, server_startup=server_mode, initial_macho=initial_mode)
        timeouts = execution_timeouts(initial_macho=initial_mode, retained_memory=retained_mode)
        if authority_mode:
            report.update({key: False for key in AUTHORITY_OUTCOMES})
        if server_mode:
            report['server_startup_joined'] = False
        if initial_mode:
            report.update(initial_macho_joined=False, macho_initial_execution_qualified=False)
        require(os.environ.get('GITHUB_ACTIONS') == 'true' and
                os.environ.get('GITHUB_REPOSITORY') == REPOSITORY and
                approved_workflow,
                'VM requires the approved fork, branch and workflow')
        ref, workflow = os.environ.get('GITHUB_REF'), os.environ.get('GITHUB_WORKFLOW')
        production_handoff = (ref, workflow) == (MANAGED_EXEC_REF, MANAGED_EXEC_WORKFLOW) and (
            os.environ.get('CI_SELECTED_HANDOFF') == '1')
        if production_handoff:
            route = load('ci_selected_route', HERE.parent / 'ci-selected-route.py')
            event_file = Path(os.environ['GITHUB_EVENT_PATH'])
            with event_file.open() as event_handle:
                event = json.load(event_handle)
            require(route.selected_route(ref, os.environ['GITHUB_EVENT_NAME'], event) == 'parallel',
                    'selected handoff requires the exact unmodified production pair')
        combined_handoff = (ref, workflow) == (COMBINED_HANDOFF_REF, COMBINED_HANDOFF_WORKFLOW) or production_handoff
        fresh_server_archive = getattr(args, 'fresh_server_archive', None)
        require((fresh_server_archive is not None) == combined_handoff,
                'fresh Server archive requires exactly the combined selected handoff cohort')
        rust_helper_archive = getattr(args, 'fresh_rust_helper_archive', None)
        require(rust_helper_archive is None or (combined_handoff and not reuse_helpers and not rust_jobs and
                not overlap_builds), 'Rust helper archive requires the exact combined selected cohort')
        transported_core = combined_handoff or os.environ.get('GITHUB_REF') == SELECTED_HANDOFF_REF
        if transported_core:
            require(initial_mode and authority_mode and server_mode and retained_mode and
                    os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted' and
                    os.environ.get('MANAGED_EXEC_PROFILE') in ('selected', 'childexec') and
                    server_origin is None and crate_origin is None and not reuse_initrd and not reuse_helpers,
                    'transported core requires a fresh independent selected hosted VM')
        disk_profile = (os.environ.get('GITHUB_REF') == DISK_IMAGE_REF or
                        os.environ.get('MANAGED_EXEC_PROFILE') in ('disk-a', 'disk-b'))
        if disk_profile:
            require(initial_mode and os.environ.get('MANAGED_EXEC_PROFILE') in ('disk-a', 'disk-b') and
                    server_origin is None and crate_origin is None and not reuse_initrd and not reuse_helpers,
                    'disk-image qualification requires a fresh selected test VM')
        require(sys.flags.isolated and sys.dont_write_bytecode and platform.machine() == 'x86_64',
                'VM requires isolated Python on x86_64')
        uids, gids = os.getresuid(), os.getresgid()
        require(min(uids) > 0 and min(gids) > 0 and len(set(uids)) == len(set(gids)) == 1,
                'VM controller requires ordinary native identities')
        checkout, commit = Path(os.environ['GITHUB_WORKSPACE']), os.environ['GITHUB_SHA']
        require(re.fullmatch('[0-9a-f]{40}', commit) and subprocess.check_output(
            ['/usr/bin/git', '-C', str(checkout), 'rev-parse', 'HEAD'], text=True, timeout=10).strip() == commit,
            'checkout does not match the exact requested commit')
        parent = Path(os.environ['RUNNER_TEMP'])
        name = 'composefs-vm-' + os.environ['GITHUB_RUN_ID'] + '-' + os.environ['GITHUB_RUN_ATTEMPT']
        require(parent.is_absolute() and parent.resolve(strict=True) == parent and
                re.fullmatch('composefs-vm-[0-9]+-[0-9]+', name) and args.work == parent / name,
                'work directory differs from the fixed invocation')
        if combined_handoff:
            require(fresh_server_archive == parent / 'server-artifact/server-proof.tar.gz' and
                    fresh_server_archive.resolve(strict=True) == fresh_server_archive and
                    fresh_server_archive.is_file() and fresh_server_archive.stat().st_uid == os.getuid() and
                    fresh_server_archive.stat().st_nlink == 1 and
                    getattr(args, 'native_server_jobs', None) is None and
                    getattr(args, 'native_compiler_cache', None) is None,
                    'combined handoff requires the exact ordinary same-run archive and no native compiler overrides')
        if rust_helper_archive is not None:
            require(rust_helper_archive == parent / 'rust-artifact/rust-helpers.tar.gz' and
                    rust_helper_archive.resolve(strict=True) == rust_helper_archive and
                    rust_helper_archive.is_file() and rust_helper_archive.stat().st_uid == os.getuid() and
                    rust_helper_archive.stat().st_nlink == 1, 'invalid same-run Rust helper archive')
        args.work.mkdir(mode=0o700)
        work, commands = args.work, shared.Commands(args.work)
        if initial_mode:
            require(initial_core.is_absolute() and initial_core.resolve(strict=True) == initial_core and
                    initial_core.is_dir(), 'initial Mach-O build directory must be canonical')
            core_profile = json.loads(read_file(initial_core / 'core-build-receipt.json', MAX_SERVER_RECEIPT))
            require((core_profile.get('pam_stat_fixture') is True) == (ref == PAM_STAT_REF) and
                    ('pam_stat_fixture' not in core_profile or ref == PAM_STAT_REF),
                    'PAM stat fixture requires its exact hosted test branch and core receipt')
            selected_fork = core_profile.get('selected_fork') is True
            require(core_profile.get('root_commit') == commit and
                    ('selected_fork' not in core_profile or selected_fork),
                    'selected native Server build profile differs from its bound core receipt')
            if transported_core:
                require(initial_core == parent / 'initial-macho-core' and selected_fork and
                        (core_profile.get('selected_child_exec') is True) ==
                        (os.environ['MANAGED_EXEC_PROFILE'] == 'childexec') and
                        not any(key in core_profile for key in ('sudo_version', 'visudo_parser',
                                                                'ordinary_replacement', 'disk_image_generation')),
                        'transported selected core profile differs')
            if disk_profile or 'disk_image_generation' in core_profile:
                require(disk_profile and core_profile.get('disk_image_generation') == os.environ['MANAGED_EXEC_PROFILE'][-1] and
                        not selected_fork, 'selected disk generation differs from the explicit hosted profile')
        reuse_primary = 'sudo_version'
        if server_origin is not None:
            paired = (initial_mode and server_mode and not selected_fork and
                    os.environ.get('GITHUB_REF') == MANAGED_EXEC_REF and parent.name == 'paired-parser' and
                    os.environ.get('MANAGED_EXEC_PROFILE') == 'parser' and
                    core_profile.get('visudo_parser') is True and
                    server_origin == parent.parent / name and
                    server_origin.resolve(strict=True) == server_origin)
            profile = os.environ.get('MANAGED_EXEC_PROFILE')
            related_profiles = {'inverse': ('ordinary_inverse_lifetime', 'ordinary_context_lifecycle'),
                                'refusal': ('ordinary_replacement_refusal', 'ordinary_context_lifecycle'),
                                'user': ('ordinary_user_exec', 'ordinary_returning_exec'),
                                'childexec': ('selected_child_exec', 'selected_fork')}
            related = (initial_mode and server_mode and os.environ.get('GITHUB_REF') == MANAGED_EXEC_REF
                       and profile in related_profiles and parent.name == profile
                       and parent.parent.name == 'related-profiles'
                       and core_profile.get(related_profiles[profile][0]) is True
                       and server_origin == parent.parent.parent / name
                       and server_origin.resolve(strict=True) == server_origin)
            require(paired or related, 'native build reuse requires the exact preceding same-run primary work')
            if related:
                reuse_primary = related_profiles[profile][1]
        if crate_origin is not None:
            profile = os.environ.get('MANAGED_EXEC_PROFILE')
            expected_origin = (parent.parent / name if parent.name == 'paired-parser' and profile == 'parser'
                               else parent.parent.parent / name if parent.parent.name == 'related-profiles' and
                               parent.name == profile and profile in ('inverse', 'refusal', 'user', 'childexec') else None)
            require(initial_mode and os.environ.get('GITHUB_REF') == MANAGED_EXEC_REF and
                    crate_origin == expected_origin and crate_origin.resolve(strict=True) == crate_origin,
                    'crate reuse requires the exact preceding same-run primary work')
        if prefetched_crates is not None:
            require(initial_mode and os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted' and
                    (os.environ.get('GITHUB_REF') == MANAGED_EXEC_REF or transported_core) and server_origin is None,
                    'archive prefetch requires a fresh managed hosted invocation')
            verify_prefetched_crates(parent, prefetched_crates,
                checkout / MODULE / 'probe/Cargo.lock', commit)
            report['prefetched_crate_archives'] = True
        before = source_inventory(checkout, authority=authority_mode,
                                  server_startup=server_mode, initial_macho=initial_mode, retained_memory=retained_mode)
        tools_before = tool_inventory(args.cargo, args.rustc, authority=authority_mode)
        mounts_before = shared.mount_snapshot()
        authority_api = authority_controller() if authority_mode else None
        authority_before = authority_api.source_identity(checkout) if authority_mode else None
        write_json(work / 'sources-before.json', source_receipt(before, authority_before))
        write_json(work / 'tools-before.json', tools_before)
        report.update(root_commit=commit, github_run_id=os.environ['GITHUB_RUN_ID'],
            github_run_attempt=os.environ['GITHUB_RUN_ATTEMPT'], actor_uid=1001, actor_gid=1001,
            host_uid=uids[0], host_gid=gids[0], accelerator='kvm', memory_mib=2048, virtual_cpus=2,
            guest_network=False, host_folder_shares=False, initial_free_disk_bytes=shutil.disk_usage(work).free)
        require(report['initial_free_disk_bytes'] >= 12 * 1024**3, 'VM requires at least 12 GiB free runner disk')
        require(stat.S_ISCHR(Path('/dev/kvm').stat().st_mode) and os.access('/dev/kvm', os.R_OK | os.W_OK),
                'KVM is unavailable to the ordinary runner user')
        pins = json.loads(read_file(EROFS / 'vm-kernel.json'))
        consumer, server_binding, server_sources, initial_binding = None, None, None, None
        if authority_mode:
            consumer = work / 'authority-consumer'
            authority_command = ['/bin/sh', str(checkout / SERVER / 'tests/build-composefs-authority.sh'),
                                 str(consumer)]
        if server_mode:
            try:
                server_sources = server_build_api().source_inventory(checkout,
                    **({'initial_macho': True} if initial_mode else {}))
            except RuntimeError as error:
                raise ValueError('Server build sources refused: ' + str(error)) from error
            server_command = ['/usr/bin/python3', '-I', '-B', str(checkout / SERVER_STARTUP / 'build.py'),
                 '--checkout', str(checkout), '--work', str(work / 'server-startup-build'),
                 '--output', str(work / SERVER_PAYLOAD)]
            native_jobs = getattr(args, 'native_server_jobs', None)
            server_command.extend(native_server_worker_options(native_jobs, server_origin))
            compiler_cache = getattr(args, 'native_compiler_cache', None)
            if compiler_cache:
                require(initial_mode and authority_mode and server_origin is None and
                        os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted' and
                        os.environ.get('GITHUB_REF') == MANAGED_EXEC_REF and
                        os.environ.get('MANAGED_EXEC_PROFILE') == 'selected' and
                        compiler_cache == work.parent / 'ci-core-cache/ccache.conf',
                        'compiler cache requires fresh selected hosted qualification')
                server_command.extend(('--compiler-cache', str(compiler_cache)))

            if native_jobs is not None:
                report['native_server_jobs'] = native_jobs
            if initial_mode:
                server_command.append('--initial-macho')
            if selected_fork:
                server_command.append('--selected-fork')
            if combined_handoff:
                # Restore a build-only proof into the fresh invocation work root.
                # The production verifier repeats all source/tool/system/ELF checks
                # here, then build_runtime and the post-VM checks run unchanged.
                transport = load('selected_server_handoff', HERE.parent / 'ci-server-handoff.py')
                transport.restore(work, fresh_server_archive, transport.identity(work))
                require(selected_fork, 'combined Server archive requires selected fork')
                server_command = None
                report['same_run_server_build_artifact'] = True
            if server_origin is not None:
                reuse_paired_server(checkout, work, server_origin, server_sources, commit,
                                    primary=reuse_primary, selected_fork=selected_fork)
                server_command = None
                report['same_run_server_build_reused'] = True

        # Join every worker on failure as well as success. Downloads and both
        # native builds must pass before the control runs or staging begins.
        archive_origin = crate_origin or prefetched_crates
        build_probe = partial(compile_probe, checkout, work, commands, tools_before, consumer,
                              **({'crate_origin': archive_origin} if archive_origin is not None else {}),
                              **({'rust_jobs': rust_jobs} if rust_jobs else {}),
                              **({'overlap_builds': True} if overlap_builds else {}))
        if rust_helper_archive is not None:
            rust_transport = load('selected_rust_helper_handoff', HERE.parent / 'ci-rust-helper-handoff.py')
            def build_probe():
                build, digest, reused = rust_transport.restore(work, rust_helper_archive,
                    rust_transport.identity(work, vm_work=True), commands=commands,
                    crate_origin=archive_origin, expected_compilers=tools_before['rust'])
                report['same_run_rust_helpers_reused'] = reused
                return build, digest
        if reuse_helpers:
            shared_probe = reuse_paired_helpers(work, server_origin, commit, before, tools_before, authority_before)
            authority_command = None
            build_probe = lambda: shared_probe
            report['same_run_host_helpers_reused'] = True
        with ThreadPoolExecutor(max_workers=3) as pool:
            if server_mode:
                report['upstream_inputs'], probe = build_server_and_download(
                    pool, work, commands, pins, server_command, authority_command, build_probe,
                    cache=getattr(args, 'download_cache', None),
                    **({'overlap_builds': True} if overlap_builds else {}))
            elif authority_mode:
                compile_authority(commands, authority_command)
            if authority_mode:
                commands.run('ordinary Composefs capture refusal control', [str(consumer), '--ordinary-refusal'], 15)
                require(authority_api.source_identity(checkout) == authority_before,
                        'authority source changed during compilation')
            if not server_mode:
                probe = pool.submit(build_probe)
            # Kernel extraction and inert payload compilation have separate
            # inputs/outputs from runtime packaging. Join before any VM staging.
            if server_mode:
                host_inputs = pool.submit(prepare_host_inputs, work, commands, pins, tools_before)
            build, runtime, probe_hash, server_binding, initial_binding = build_runtime(
                checkout, work, commands, consumer, server_sources, initial_core, commit, probe,
                selected_fork=selected_fork, server_origin=server_origin)
            if server_mode:
                kernel, report['kernel_features'], payload = host_inputs.result()
        if initial_mode:
            timeouts = execution_timeouts(initial_macho=True, retained_memory=retained_mode,
                ordinary_replacement=initial_binding.get('ordinary_replacement', False),
                ordinary_replacement_closed_stderr=initial_binding.get('ordinary_replacement_closed_stderr', False),
                ordinary_inverse_lifetime=initial_binding.get('ordinary_inverse_lifetime', False),
                ordinary_replacement_refusal=initial_binding.get('ordinary_replacement_refusal', False),
                ordinary_returning_exec=initial_binding.get('ordinary_returning_exec', False))
        if server_mode:
            server_runtime_matches(server_binding, work / SERVER_PAYLOAD, runtime)
        if initial_mode:
            initial_macho_runtime_matches(initial_binding, work / INITIAL_MACHO_PAYLOAD, runtime)
        runtime_sources_stable(runtime)
        require(source_inventory(checkout, authority=authority_mode,
                                 server_startup=server_mode, initial_macho=initial_mode,
                                 retained_memory=retained_mode) == before,
                'source changed during build')
        retained_binding = None
        if retained_mode:
            retained_binary = work / RETAINED_MEMORY_BINARY
            commands.run('compile source-bound retained-memory native fixture on host',
                [tools_before['gcc']['path'], '-std=c11', '-Wall', '-Wextra', '-Werror', '-O2',
                 '-static-pie', str(checkout / RETAINED_MEMORY_MODULE / 'probe.c'), '-o', str(retained_binary)], 45)
            retained_raw = read_file(retained_binary, 2 * 1024**2)
            retained_binding = {'format': 1, 'source_sha256': before[RETAINED_MEMORY_MODULE + '/probe.c'],
                'binary': {'bytes': len(retained_raw), 'sha256': sha256(retained_raw)},
                'elf': static_helper_elf(retained_raw), 'kernel_parameter': RETAINED_MEMORY_PARAMETER,
                'runtime_qualified': False}
        if not server_mode:
            report['upstream_inputs'] = shared.download_inputs(work, commands, pins,
                **({'cache': args.download_cache} if getattr(args, 'download_cache', None) else {}))
            kernel, report['kernel_features'], payload = prepare_host_inputs(work, commands, pins, tools_before)
        contract = {'format': 1, 'kind': 'darling-composefs-vm-input', 'nonce': secrets.token_hex(16),
            'root_commit': commit, 'actor_uid': 1001, 'actor_gid': 1001, 'source_files': before,
            'source_digest': sha256(encoded(before)), 'probe_sha256': probe_hash,
            'probe_runtime_sha256': file_digest(work / 'probe-runtime.json'),
            'payload_sha256': file_digest(payload), 'kernel': kernel, 'runtime_files': runtime, 'build': build}
        if authority_mode:
            contract.update(format=3, mode='authority', mount_helper_sha256=file_digest(work / MOUNT_HELPER), authority={
                **source_receipt({}, authority_before)['authority'],
                'consumer_sha256': sha256(read_file(consumer, authority_api.MAX_CONSUMER))})
            report.update(mode='authority', authority=contract['authority'],
                          mount_helper_sha256=contract['mount_helper_sha256'],
                          authority_compiler_scope='ordinary GitHub host C/C++ drivers; copied shared runtime')
        if server_mode:
            contract.update(format=4, server_startup=server_binding)
            report.update(server_startup=server_binding, server_startup_build_stable=False,
                          server_startup_stable=False,
                          server_compiler_scope='actual native Server closure; copied host ELF runtime')
        if initial_mode:
            contract.update(format=5, initial_macho=initial_binding)
            report.update(initial_macho=initial_binding, initial_macho_build_stable=False,
                          initial_macho_stable=False)
        if retained_mode:
            contract.update(format=6, retained_memory=retained_binding)
            report.update(retained_memory=retained_binding, retained_memory_anonymous_qualified=False)
        validate_contract(contract)
        write_json(work / 'guest-input.json', contract)
        input_sha = file_digest(work / 'guest-input.json')
        report.update({key: contract[key] for key in ('nonce', 'source_digest', 'probe_sha256',
                      'probe_runtime_sha256', 'payload_sha256', 'build', 'runtime_files')})
        report.update(input_sha256=input_sha, expected_kernel=kernel)
        seed_args = []
        if reuse_initrd:
            seed_args = ['--initrd-seed-sha256', stage_paired_initrd(work, server_origin, commit, before, kernel)]
        if packed_metadata:
            seed_args.append('--packed-ext4-metadata')
        if initrd_fast:
            seed_args.append('--initrd-fast-benchmark')
        if package_experiment:
            if server_origin is None:
                seed_args.append('--package-archive-experiment')
            else:
                # The existing same-run boot archive join authenticates the
                # preceding successful preparation and exact source cohort.
                require(reuse_initrd, 'package archive reuse requires the same-run initrd origin')
                package_seed = stage_paired_package_archives(work, server_origin)
                if package_seed:
                    seed_args.extend(('--package-archive-experiment', '--package-archive-seed-sha256', package_seed))
        pristine = getattr(args, 'pristine_packages_first', False)
        if pristine:
            seed_args.append('--pristine-packages-first')
        commands.run('prepare verity-enabled ext4 VM disk in private namespaces',
            ['/usr/bin/sudo', '-n', '/usr/bin/timeout', '-s', 'KILL', '900', '/usr/bin/unshare',
             '--mount', '--pid', '--fork', '--kill-child=KILL', '--propagation', 'private',
             '/usr/bin/python3', '-I', '-B', str(HERE / 'vm-prepare.py'), '--checkout', str(checkout),
             '--work', str(work), '--input-sha256', input_sha, '--owner-uid', str(uids[0]),
             '--owner-gid', str(gids[0]), *seed_args], 920, restores_work_owner=True)
        preparation = json.loads(read_file(work / 'prepare-report.json'))
        verify_preparation(work, preparation, contract, **({'parallel_artifacts': True} if parallel_artifacts else {}))
        if pristine:
            require(preparation.get('pristine_packages_first') is True, 'pristine preparation not observed')
            report['pristine_packages_first'] = True
        if reuse_initrd:
            report['same_run_initrd_reused'] = preparation.get('same_run_initrd_reused') is True
        if initrd_fast:
            require(preparation.get('initrd_fast_benchmark') is True or
                    (reuse_initrd and preparation.get('same_run_initrd_reused') is True),
                    'fast initramfs preparation was not observed')
            report['initrd_fast_benchmark'] = True
        if packed_metadata:
            require(preparation.get('packed_ext4_metadata') is True, 'packed ext4 metadata lane not observed')
            report['packed_ext4_metadata'] = True
        if package_experiment:
            report['package_archive_export_count'] = len(preparation.get('package_archive_export', {}))
            report['package_archives_seeded'] = preparation.get('package_archives_seeded', 0)
        require(shared.mount_snapshot() == mounts_before, 'VM preparation changed host mounts')
        report['preparation_cleanup_observed'] = True
        commands.run('create disposable VM overlay', ['/usr/bin/qemu-img', 'create', '-f', 'qcow2',
            '-F', 'raw', '-b', str(work / 'base.raw'), str(work / 'run.qcow2')], 30)
        commandline = vm_commandline(contract, input_sha)
        serial = work / 'serial.log'
        ready_script = (checkout / KVM_READY_HELPER if initial_mode and
                        os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted' else None)
        if ready_script is not None:
            require(file_digest(ready_script) == before[KVM_READY_HELPER],
                    'KVM readiness helper changed before launch')
        boot_argv, watch_seconds = coordinated_boot_command(work,
            ['/usr/bin/timeout', '-s', 'KILL', str(timeouts['qemu']), '/usr/bin/qemu-system-x86_64',
             '-machine', 'q35,accel=kvm', '-cpu', 'host', '-smp', '2', '-m', '2048',
             '-kernel', str(work / 'kernel'), '-initrd', str(work / 'initrd'), '-append', commandline,
             '-drive', 'file=' + str(work / 'run.qcow2') + ',format=qcow2,if=virtio,cache=none',
             '-nic', 'none', '-display', 'none', '-monitor', 'none', '-serial', 'file:' + str(serial),
             '-no-reboot'], timeouts['watch'], getattr(args, 'related_boot_lock', None),
            ready_script=ready_script)
        report['kvm_prelaunch_refresh_requested'] = ready_script is not None
        report['related_boot_serialized'] = getattr(args, 'related_boot_lock', None) is not None
        report['vm_launched'] = True
        boot, _, boot_stderr = commands.run('boot isolated Composefs Linux 7.3 investigation',
            boot_argv, watch_seconds, allowed=None, watched=((serial, shared.MAX_SERIAL),))
        record_boot_result(work, report, boot, boot_stderr)
        report['transport'] = extract_guest(work, commands, convert_jobs=convert_jobs) if convert_jobs else extract_guest(work, commands)
        guest, native = verify_guest(work, contract, report['transport'], report)
        report['observed_guest_kernel'] = guest['kernel']['observed_uname']
        if authority_mode:
            report['authority_joined'] = native['authority_joined']
        if not authority_mode:
            report.update(identity_gate=native.get('identity_gate'), adoption_eligible=native.get('adoption_eligible'),
                          candidate_status=native.get('candidate_status'))
        verify_preparation(work, preparation, contract, **({'parallel_artifacts': True} if parallel_artifacts else {}))
        require(file_digest(payload) == contract['payload_sha256'] and file_digest(work / 'composefs-probe') == probe_hash and
                file_digest(work / 'guest-input.json') == input_sha and
                file_digest(work / 'probe-runtime.json') == contract['probe_runtime_sha256'] and all(
                    sha256(read_file(work / 'probe-runtime' / name, MAX_PROBE)) == item['sha256']
                    for name, item in runtime.items()), 'VM inputs changed during execution')
        runtime_sources_stable(runtime)
        if server_mode:
            verify_server_build(checkout, server_origin or work, server_sources, server_binding,
                initial_macho=initial_mode, selected_fork=selected_fork)
            if server_origin is not None:
                server_payload(server_binding, work / SERVER_PAYLOAD)
            server_runtime_matches(server_binding, work / SERVER_PAYLOAD, runtime)
            report.update(server_startup_build_stable=True, server_startup_stable=True)
        if initial_mode:
            require(initial_macho_api().make_binding(initial_core, work / SERVER_PAYLOAD) == initial_binding,
                    'initial Mach-O source build changed during VM execution')
            initial_macho_runtime_matches(initial_binding, work / INITIAL_MACHO_PAYLOAD, runtime)
            report.update(initial_macho_build_stable=True, initial_macho_stable=True)
        if retained_mode:
            retained_memory_payload(retained_binding, work / RETAINED_MEMORY_BINARY)
        after = source_inventory(checkout, authority=authority_mode,
                                 server_startup=server_mode, initial_macho=initial_mode, retained_memory=retained_mode)
        tools_after = tool_inventory(args.cargo, args.rustc, authority=authority_mode)
        authority_after = authority_api.source_identity(checkout) if authority_mode else None
        if authority_mode:
            report.update(authority_source_stable=authority_before == authority_after,
                          mount_helper_stable=file_digest(work / MOUNT_HELPER) == contract['mount_helper_sha256'],
                          consumer_stable=sha256(read_file(consumer, authority_api.MAX_CONSUMER)) ==
                              contract['authority']['consumer_sha256'])
            require(report['authority_source_stable'] and report['consumer_stable'] and report['mount_helper_stable'],
                    'bound authority source or consumer changed during execution')
        write_json(work / 'sources-after.json', source_receipt(after, authority_after))
        write_json(work / 'tools-after.json', tools_after)
        report.update(source_stable=before == after, tools_stable=tools_before == tools_after,
                      host_mounts_unchanged=shared.mount_snapshot() == mounts_before, base_and_boot_artifacts_stable=True)
        require(boot['exit_code'] == 0 and boot['process_reaped'] and all(report[key] for key in
            ('source_stable', 'tools_stable', 'host_mounts_unchanged')), 'host cleanup or stability differs')
        report['status'] = native['status']
        if authority_mode:
            report.update({key: native[key] for key in AUTHORITY_OUTCOMES})
        if server_mode:
            report['server_startup_joined'] = native['server_startup_joined']
        if initial_mode:
            report.update({key: native[key] for key in
                           ('initial_macho_joined', 'macho_initial_execution_qualified')})
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        report.update(status='failed' if report['vm_launched'] else 'blocked',
                      error=type(error).__name__ + ': ' + str(error))
    finally:
        if work is not None:
            if commands is not None:
                write_json(work / 'commands.json', commands.receipts)
            write_json(work / 'report.json', report)
    print(json.dumps(report, sort_keys=True), flush=True)
    return 0 if report['status'] == 'completed' else 2


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--download-cache', type=Path,
                        help='optional read-only archive cache; fresh signer and checksums still required')
    parser.add_argument('--fresh-server-archive', type=Path,
                        help='exact same-run selected Server proof in the independent combined cohort')
    parser.add_argument('--fresh-rust-helper-archive', type=Path,
                        help='same-run exact Rust build proof for independent selected VM')
    parser.add_argument('--reuse-server-build', type=Path,
                        help='opt-in exact preceding same-run native Server build for a paired parser VM')
    parser.add_argument('--rust-jobs', type=int, choices=(3,))
    parser.add_argument('--parallel-image-verification', action='store_true')
    parser.add_argument('--overlap-host-builds', action='store_true',
                        help='experiment with bounded concurrent fresh VM host compilers')
    parser.add_argument('--native-compiler-cache', type=Path)
    parser.add_argument('--native-server-jobs', type=int, choices=(3, 4),
                        help='benchmark bounded Server compilation parallelism')
    parser.add_argument('--related-boot-lock', type=Path,
                        help='serialize KVM boot while related VM preparation overlaps')
    parser.add_argument('--initrd-fast-benchmark', action='store_true',
                        help='measure baseline vs low-level zstd initramfs, then boot the candidate')
    parser.add_argument('--packed-ext4-metadata', action='store_true',
                        help='benchmark fresh ext4 metadata placement without changing features or capacity')
    parser.add_argument('--vm-convert-jobs', type=int, choices=(2, 4),
                        help='experiment with bounded qemu-img conversion concurrency')
    parser.add_argument('--package-archive-experiment', action='store_true',
                        help='experiment with reverified same-run guest package archive bytes')
    parser.add_argument('--pristine-packages-first', action='store_true',
                        help='experiment with fresh package setup before invocation staging')
    parser.add_argument('--reuse-prepared-initrd', action='store_true',
                        help='reuse a same-run boot archive only if the fresh guest package inventory matches')
    parser.add_argument('--reuse-host-helpers', action='store_true',
                        help='reuse verified probe, mount helper and authority binary from same-run Server origin')
    parser.add_argument('--prefetched-crates', type=Path,
                        help='reuse only lock-verified immutable archives fetched during this core build')
    parser.add_argument('--reuse-crate-archives', type=Path,
                        help='opt-in locked immutable crate archives from this run only')
    parser.add_argument('--cargo', type=Path, required=True)
    parser.add_argument('--rustc', type=Path, required=True)
    parser.add_argument('--authority', action='store_true', help='join the source-bound Darling authority consumer')
    parser.add_argument('--server-startup', action='store_true',
                        help='also exercise the actual native Server startup; requires --authority')
    parser.add_argument('--initial-macho-build', type=Path,
                        help='bind a core runtime build to initial Mach-O cases; requires --authority --server-startup')
    parser.add_argument('--retained-memory-probe', action='store_true',
                        help='also test source-bound anonymous memory with explicit no-force boot policy')
    raise SystemExit(run(parser.parse_args()))
