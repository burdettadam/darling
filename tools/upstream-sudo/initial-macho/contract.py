#!/usr/bin/env python3
"""Typed, bounded payload binding for the initial Mach-O bootstrap fixture."""
import base64
from functools import lru_cache
import gzip
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import zlib

HERE = Path(__file__).resolve().parent
MODULE = 'tools/upstream-sudo/initial-macho'
PAYLOAD = Path('/opt/initial-macho')
MLDR = 'usr/libexec/darling/mldr'
SYSTEM_LIBRARY = 'usr/lib/libSystem.B.dylib'
SYSTEM_PATHS = ('usr', 'usr/lib', SYSTEM_LIBRARY)
DYLD = 'usr/lib/dyld'
KERNEL_LIBRARY = 'usr/lib/system/libsystem_kernel.dylib'
CORE_IMAGES = (SYSTEM_LIBRARY, DYLD, KERNEL_LIBRARY)
APPLICATION_LIBRARIES = {'cli': 'usr/lib/libutil1.0.dylib', 'system': 'usr/lib/libcrypto.46.dylib'}
STARTUP_IMAGES = (*CORE_IMAGES, *APPLICATION_LIBRARIES.values())
CORE_PATHS = (*SYSTEM_PATHS, DYLD, 'usr/lib/system', KERNEL_LIBRARY)
STARTUP_PATHS = tuple(sorted((*CORE_PATHS, *APPLICATION_LIBRARIES.values())))
PAM_SERVICE = 'private/etc/pam.d/sudo'
PAM_SERVICE_REFERENCE = {'bytes': 501, 'sha256': '7a80831ab90d8f8cfac7fc979350fe87ba9cdbe7ba1f0f8e25d813175387c265'}
PAM_PATHS = {'private/etc/pam.d': '0755', 'usr/lib/pam': '0755',
             'usr/lib/pam/pam_deny.so.2': '0644', 'usr/lib/pam/pam_opendirectory.so.2': '0444',
             'usr/lib/pam/pam_uwtmp.so.2': '0444'}
CONFIG_PARENTS = ('etc', 'private/etc')
CONFIG_EXAMPLE = 'examples/sudo.conf'
POLICY_COPY = 'sudoers.dist'
POLICY_REFERENCE = {'bytes': 5053, 'sha256': 'b7470379a30f819b6eedab9bd723795545c244d49e96c423ec390228371b2ae7'}
CASES = ('signed', 'unsigned', 'tampered')
REPLACEMENT_CASE = 'ordinary-replacement'
CLOSED_STDERR_CASE = 'ordinary-replacement-closed-stderr'
PARSER_CASE = 'ordinary-visudo-parser'
INVALID_PARSER_CASE = 'ordinary-visudo-invalid'
PARSER_CASES = (INVALID_PARSER_CASE, PARSER_CASE)
PARSER_DIAGNOSTIC = b'stdin:1:14: syntax error\nroot ALL=(ALL\n             ^\n'
PARSER_DEFINE = '-DDARLING_POLICY_VISUDO_PARSER=1'
PAM_STAT_MACRO = '-DDARLING_POLICY_PAM_STAT_FIXTURE'
PAM_STAT_DEFINE = PAM_STAT_MACRO + '=1'
LOADER_SOURCES = ('src/startup/mldr/mldr.c', 'src/startup/mldr/loader.c',
                  'src/startup/mldr/initial_image.c', 'src/startup/mldr/image_protection.c',
                  'src/startup/mldr/elfcalls/threads.c')
STAT_PROBE_SOURCE = 'src/external/xnu/darling/tests/recorded-stat/macho-probe.c'
PAM_STAT_SOURCE = 'tools/upstream-sudo/pam_fixture_metadata.py'
MAX_PAM_STAT_HEADER = 8192
DISK_DEFINE = '-DDARLING_POLICY_DISK_IMAGE_PARSER=1'
DISK_B_DEFINE = '-DDARLING_POLICY_DISK_GENERATION_B=1'
DISK_BRIDGE = 'libdarling-dmg-probe.so'
SUDO_COMMIT = 'd1b48c651cec19fe37d1f0d3299d2283fb0f88e4'
PARSER_TARGET = {'guest_path': '/usr/sbin/visudo', 'guest_uid': 501, 'guest_gid': 502, 'guest_mode': '0755',
                 'source_commit': SUDO_COMMIT, 'arguments': ['-c', '-f', '-']}
PARSER_DIRECTORY = {'path': 'usr/sbin', 'type': 'directory', 'uid': 0, 'gid': 0, 'mode': '0755'}
SUDO_CASE = 'ordinary-sudo-version'
SUDO_DEFINE = '-DDARLING_POLICY_SUDO_VERSION=1'
SUDO_TARGET = dict(PARSER_TARGET, guest_path='/usr/bin/sudo', arguments=['-V'])
SUDO_DIRECTORY = dict(PARSER_DIRECTORY, path='usr/bin')
SUDO_DIAGNOSTIC = b'sudo: /usr/bin/sudo must be owned by uid 0 and have the setuid bit set\n'
USER_EXEC_CASE = 'ordinary-user-exec'
USER_EXEC_DEFINE = '-DDARLING_POLICY_ORDINARY_USER_EXEC=1'
INVERSE_LIFETIME_CASE = 'ordinary-replacement-inverse-lifetime'
REFUSAL_CASE = 'ordinary-replacement-capture-refused'
RETURNING_EXEC_CASE = 'ordinary-replacement-returning-exec'
REPLACEMENT_OUTPUT = (
    'MACH_ORDINARY_EXEC_PRE ids=1 taint_clear=1 input=1',
    'MACH_ORDINARY_EXEC_POST same_pid=1 argv=1 environment=1 ids=1 taint_clear=1',
    'MACH_ORDINARY_EXEC_DONE stdin_eof=1')
USER_EXEC_OUTPUT = (
    'MACH_USER_EXEC_PRE uid=503 gid=504 groups=0 tainted=1 input=1',
    'MACH_USER_EXEC_POST same_pid=1 argv=1 environment=1 uid=503 gid=504 groups=0 tainted=1',
    REPLACEMENT_OUTPUT[2])
PARSER_OUTPUT = (USER_EXEC_OUTPUT[0] + ' metadata=1 denied=1 library=1 startup_images=5',
                 'stdin: parsed OK', '/etc/parser-check: parsed OK', '/etc/parser.d/commands: parsed OK',
                 'parser-local: parsed OK')
RETURNING_EXEC_OUTPUT = (REPLACEMENT_OUTPUT[0],
    'MACH_ORDINARY_EXEC_RETURN errno=E2BIG same_pid=1 ids=1 taint_clear=1 streams=1',
    *REPLACEMENT_OUTPUT[1:])
RETURNING_MARKERS = dict(zip(RETURNING_EXEC_OUTPUT, ('PRE', 'RETURN', 'POST', 'DONE')))
ORDINARY_CASES = (REPLACEMENT_CASE, CLOSED_STDERR_CASE, INVERSE_LIFETIME_CASE, REFUSAL_CASE, RETURNING_EXEC_CASE, USER_EXEC_CASE, *PARSER_CASES, SUDO_CASE)
REPLACEMENT_IMAGE = 'replacement'
MAX_FILE = 64 * 1024**2
MAX_RUNTIME = 512 * 1024**2
MAX_INVENTORY = 64 * 1024**2
MAX_CORE_INVENTORY_JSON = 256 * 1024**2
MAX_CORE_INVENTORY_GZIP = 48 * 1024**2
MAX_RECEIPT = 256 * 1024
CORE_INVENTORY_KIND = 'darling-initial-macho-core-inputs'
CORE_ENVELOPE_KIND = 'darling-initial-macho-core-inventory-envelope'
META = {'core_receipt': ('core-build-receipt.json', MAX_RECEIPT),
        'core_inventory': ('core-build-inventory.json', MAX_INVENTORY),
        'runtime_manifest': ('runtime-manifest.json', MAX_INVENTORY),
        'native_runtime': ('native-runtime.json', MAX_RECEIPT),
        'fixture_receipt': ('fixture-receipt.json', MAX_RECEIPT)}
FALSE_SCOPES = ('public_guest_file_syscalls_qualified', 'managed_exec_qualified',
                'fork_exec_inheritance_qualified', 'launchd_qualified',
                'sudo_qualified', 'production_selection_enabled')


def require(value, message):
    if not value:
        raise ValueError(message)


def validate_compiled_core(compiled):
    require(all(name in compiled for name in LOADER_SOURCES) and
            any('/dyld/' in name for name in compiled) and
            any('/libsystem_kernel/' in name for name in compiled),
            'required loader/dyld/kernel compiled inputs absent')
    # The caller uses dlsym, so a kernel built without the probe still links.
    require(STAT_PROBE_SOURCE in compiled, 'initial Mach-O kernel stat probe missing from compiler inputs')


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def reference(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def payload_meta(binding):
    if binding.get('visudo_parser') or binding.get('sudo_version'):
        return dict(META, policy_distribution=(POLICY_COPY, 8192))
    return META


def image_names(binding):
    return CASES + ((REPLACEMENT_IMAGE,) if binding.get('ordinary_replacement', False) or
                    binding.get('selected_child_exec', False) else ())


def replacement_target_profile(*, closed_stderr=False, user_exec=False, selected_child_exec=False):
    require(type(closed_stderr) is bool and type(user_exec) is bool and type(selected_child_exec) is bool and
            not (user_exec and closed_stderr) and not (selected_child_exec and (closed_stderr or user_exec)),
            'invalid replacement target profile')
    result = {'source': 'tools/upstream-sudo/policy/command.c', 'mode': 'replacement-post',
            'defines': ['-DDARLING_POLICY_REPLACEMENT_TARGET=1'],
            'guest_path': '/bin/replacement', 'guest_uid': 501, 'guest_gid': 502, 'guest_mode': '0755'}
    if user_exec:
        result['mode'] = 'replacement-post-user'
        result['defines'].append(USER_EXEC_DEFINE)
    if closed_stderr:
        result['modes'] = [result.pop('mode'), 'replacement-post-closed-stderr']
        result['defines'].append('-DDARLING_POLICY_REPLACEMENT_CLOSED_STDERR=1')
    if selected_child_exec:
        result['mode'] = 'selected-child-post'
        result['defines'].append('-DDARLING_POLICY_SELECTED_CHILD_EXEC=1')
    return result


def check_installed_rows(rows, paths):
    required = [{'path': path, 'type': 'file' if path in STARTUP_IMAGES else 'directory',
                 'uid': 0, 'gid': 0, 'mode': '0755'} for path in paths]
    # Serialized comparison distinguishes a boolean or floating-point ID from zero.
    require(encoded(rows) == encoded(required), 'installed ownership declarations differ')


def installed_library(rows, raw, expected):
    """Accept just the fixed core declarations and the manifest-bound file."""
    check_installed_rows(rows, SYSTEM_PATHS)
    require(isinstance(raw, bytes) and 0 < len(raw) <= MAX_FILE and reference(raw) == expected,
            'installed library differs from the bound runtime')
    return rows, raw


def installed_images(rows, manifest, runtime, *, application):
    """Use the same verified bytes for loader packaging and the recorded filesystem."""
    if not application:
        name = SYSTEM_LIBRARY
        record = manifest['entries'][name]
        return installed_library(rows, read_regular(runtime / name), {k: record[k] for k in ('bytes', 'sha256')})
    check_installed_rows(rows, STARTUP_PATHS)
    images = {}
    for name in STARTUP_IMAGES:
        raw = read_regular(runtime / name)
        record = manifest['entries'][name]
        require(raw and reference(raw) == {k: record[k] for k in ('bytes', 'sha256')},
                'installed image differs from the bound runtime: ' + name)
        images[name] = raw
    return rows, images


def pam_inputs(rows, service, manifest, runtime):
    """Join the staged service to the installed module bytes used by dyld."""
    expected = [dict(path=path, type='directory' if mode == '0755' else 'file', uid=0, gid=0, mode=mode)
                for path, mode in sorted(PAM_PATHS.items())]
    require(encoded(rows) == encoded(expected), 'installed PAM declarations differ')
    require(isinstance(service, str) and reference(service.encode()) == PAM_SERVICE_REFERENCE,
            'unexpected staged PAM service')
    images = {PAM_SERVICE: service.encode()}
    for row in rows:
        if row['type'] == 'file':
            name = row['path']
            raw = read_regular(runtime / name)
            require(manifest['entries'].get(name) == dict(kind='file', mode=0o444, **reference(raw)),
                    'installed PAM module differs: ' + name)
            images[name] = raw
    return rows + [dict(path=PAM_SERVICE, type='file', uid=0, gid=0, mode='0644')], images


def installed_policy(raw):
    """Only the unchanged public distribution file may enter the disposable guest."""
    require(reference(raw) == POLICY_REFERENCE, 'unexpected policy distribution file')
    # Mirror darling_declare_sudo_installation_metadata, never a live prefix.
    return [{'path': 'private/etc/sudoers', 'type': 'file', 'uid': 0, 'gid': 0, 'mode': '0440'},
            {'path': 'private/etc/sudoers.d', 'type': 'directory', 'uid': 0, 'gid': 0, 'mode': '0750'}], raw


def installed_config(parents, raw):
    """The pinned system-layout example is inert data in the returning test only."""
    required = [{'path': 'etc', 'type': 'symlink', 'uid': 0, 'gid': 0, 'mode': '0777', 'target': 'private/etc'},
                {'path': 'private/etc', 'type': 'directory', 'uid': 0, 'gid': 0, 'mode': '0755'}]
    require(encoded(parents) == encoded(required), 'installed configuration parents differ')
    require(isinstance(raw, bytes) and reference(raw) == {
        'bytes': 4360, 'sha256': '9400d9b70b02de9589e865beee0713f07e94b06bd937cdecb622e9a3fe6f9b1f'},
        'system-layout example differs from the pinned upstream installation')
    # Fixture policy only. This never selects a package or replaces a live configuration.
    return parents + [{'path': 'private/etc/sudo.conf', 'type': 'file', 'uid': 0, 'gid': 0, 'mode': '0644'}], raw


def installed_inputs(records, manifest, runtime, example, *, parser=False, sudo_version=False):
    """Join an already checked runtime to its installed images and inert example."""
    require(isinstance(records, dict), 'invalid installation records')
    validate_reference(records.get('runtime_manifest'), MAX_INVENTORY)
    require(records['runtime_manifest'] == reference(encoded(manifest)), 'installed runtime manifest differs')
    library = installed_images(records.get('installed_library'), manifest, runtime,
                               application=parser or sudo_version)
    if sudo_version:
        rows, data = pam_inputs(records.get('pam_rows'), records.get('pam_service'), manifest, runtime)
        library = (library[0] + rows, {**library[1], **data})
    sample = read_regular(example, 8192)
    require(reference(sample) == records.get('config_example'), 'returning configuration example changed')
    if parser or sudo_version:
        directory = records.get('sudo_directory' if sudo_version else 'parser_directory')
        require(not (parser and sudo_version) and
                encoded(directory) == encoded(SUDO_DIRECTORY if sudo_version else PARSER_DIRECTORY),
                'installed program parent differs')
        library = (library[0] + [directory], library[1])
    return {'installed_library': library, 'installed_config': installed_config(records.get('config_parents'), sample)}


def read_regular(path, maximum=MAX_FILE):
    descriptor = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(descriptor)
        require(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= maximum,
                'invalid bounded regular file: ' + str(path))
        blocks, size = [], 0
        while True:
            block = os.read(descriptor, min(1024 * 1024, maximum + 1 - size))
            if not block:
                break
            blocks.append(block)
            size += len(block)
            require(size <= maximum, 'file exceeded bound while reading: ' + str(path))
        after = os.fstat(descriptor)
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns) and
                size == before.st_size, 'file changed while reading: ' + str(path))
        return b''.join(blocks)
    finally:
        os.close(descriptor)


def validate_reference(value, maximum=MAX_FILE):
    require(isinstance(value, dict) and set(value) == {'bytes', 'sha256'} and
            type(value['bytes']) is int and 0 <= value['bytes'] <= maximum and
            isinstance(value['sha256'], str) and re.fullmatch('[0-9a-f]{64}', value['sha256']),
            'invalid initial Mach-O artifact reference')


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, 'duplicate core inventory JSON member')
        result[key] = value
    return result


def canonical_object(raw):
    value = json.loads(raw, object_pairs_hook=unique_object,
                       parse_constant=lambda name: require(False, 'non-finite core inventory JSON constant: ' + name))
    require(isinstance(value, dict) and encoded(value) == raw,
            'core inventory JSON is not canonical')
    return value


def validate_core_inventory_kind(value):
    require(isinstance(value, dict) and type(value.get('format')) is int and value['format'] == 1 and
            value.get('kind') == CORE_INVENTORY_KIND, 'invalid decoded core inventory kind or version')


def pack_core_inventory(value, diagnostics=None):
    """Preserve every canonical inventory byte inside bounded textual evidence."""
    validate_core_inventory_kind(value)
    sizes = {} if diagnostics is None else diagnostics
    sizes.update(encoded_bytes=None, compressed_bytes=None, decoded_bytes=None,
                 encoded_maximum=MAX_INVENTORY, compressed_maximum=MAX_CORE_INVENTORY_GZIP,
                 decoded_maximum=MAX_CORE_INVENTORY_JSON)
    raw = encoded(value)
    original = reference(raw)
    sizes.update(decoded_bytes=original['bytes'], decoded_sha256=original['sha256'])
    require(len(raw) <= MAX_CORE_INVENTORY_JSON,
            f'decoded core inventory exceeds bound: {len(raw)} > {MAX_CORE_INVENTORY_JSON}')
    compressed = gzip.compress(raw, mtime=0)
    sizes['compressed_bytes'] = len(compressed)
    require(len(compressed) <= MAX_CORE_INVENTORY_GZIP,
            f'compressed core inventory exceeds bound: {len(compressed)} > {MAX_CORE_INVENTORY_GZIP}')
    envelope = encoded({'format': 1, 'kind': CORE_ENVELOPE_KIND, 'encoding': 'gzip+base64',
                        'decoded': original, 'data': base64.b64encode(compressed).decode('ascii')})
    sizes['encoded_bytes'] = len(envelope)
    require(len(envelope) <= MAX_INVENTORY,
            f'encoded core inventory exceeds bound: {len(envelope)} > {MAX_INVENTORY}')
    return envelope


def decode_core_inventory(raw):
    require(isinstance(raw, bytes) and len(raw) <= MAX_INVENTORY, 'encoded core inventory exceeds bound')
    envelope = canonical_object(raw)
    # Historical format-1 evidence remains readable with its original bound.
    if envelope.get('kind') == CORE_INVENTORY_KIND:
        validate_core_inventory_kind(envelope)
        return envelope
    require(set(envelope) == {'format', 'kind', 'encoding', 'decoded', 'data'} and
            type(envelope['format']) is int and envelope['format'] == 1 and
            envelope['kind'] == CORE_ENVELOPE_KIND and envelope['encoding'] == 'gzip+base64' and
            isinstance(envelope['data'], str), 'invalid core inventory envelope')
    expected = envelope['decoded']
    validate_reference(expected, MAX_CORE_INVENTORY_JSON)
    require(expected['bytes'] > 0, 'empty decoded core inventory')
    compressed = base64.b64decode(envelope['data'], validate=True)
    require(len(compressed) <= MAX_CORE_INVENTORY_GZIP and
            base64.b64encode(compressed).decode('ascii') == envelope['data'],
            'core inventory compressed bytes exceed bound or base64 is not canonical')
    try:
        decoder = zlib.decompressobj(wbits=31)
        decoded = decoder.decompress(compressed, expected['bytes'] + 1)
    except zlib.error as error:
        raise ValueError('invalid core inventory gzip stream') from error
    require(len(decoded) == expected['bytes'] and decoder.eof and not decoder.unconsumed_tail and
            not decoder.unused_data, 'core inventory gzip is incomplete, oversized or has trailing bytes')
    require(reference(decoded) == expected, 'decoded core inventory bytes differ')
    value = canonical_object(decoded)
    validate_core_inventory_kind(value)
    return value


def read_core_inventory(path):
    return decode_core_inventory(read_regular(path, MAX_INVENTORY))


@lru_cache(maxsize=1)
def _profile_bytes(raw):
    """Reuse only a byte-identical inventory in this process.

    Keep immutable bytes, never the expanded source tables or a caller's
    mutable dict. The full inventory reader used by recovery stays separate.
    """
    inventory = decode_core_inventory(raw)
    for table in ('sources', 'compiled_project_inputs', 'generated_inputs',
                  'system_inputs', 'generated_include_mappings'):
        inventory.pop(table, None)
    return encoded(inventory)


def source_names():
    return tuple(sorted((MODULE + '/' + name for name in
        ('contract.py', 'build.py', 'fixture.py', 'recover.py', 'tests.py', 'test-returning-exec.py', 'README.md',
          CONFIG_EXAMPLE, 'initial_macho_test.cpp', 'native-submission-observer.cpp', 'native-submission-observer.hpp')))) + (
        'THIRD-PARTY-NOTICES.md',
        '.github/workflows/initial-macho-vm.yaml',
        *LOADER_SOURCES, 'src/startup/supervisor-initial-image.hpp', 'tests/mldr/supervisor_initial_image.cpp',
        'src/startup/mldr/loader.h', 'src/startup/mldr/initial_image.h',
        'src/startup/mldr/image_protection.h', 'src/startup/mldr/CMakeLists.txt',
        'tests/mldr/image_protection.c',
        'tests/mldr/initial_image.c', 'tests/mldr/exec_image.c',
        'tests/mldr/run-exec-transition.py', 'tools/upstream-sudo/policy/command.c', PAM_STAT_SOURCE,
        'tools/upstream-sudo/policy/legacy-stat.c', 'tools/upstream-sudo/policy/legacy-stat.h',
        'tools/upstream-sudo/policy/runtime-dependencies.h',
        'tools/upstream-sudo/darling-clang',
        'tools/upstream-sudo/composefs-backing/recover-server.py',
        'tools/upstream-sudo/composefs-backing/recover-selection.py',
        'tools/upstream-sudo/local-evidence/composefs-coordinator-2026-12-04/recovery-tools/verify-composefs-coordinator.py',
        'tools/upstream-sudo/local-evidence/composefs-coordinator-2026-12-04/recovery-tools/recover-composefs-attempt3.py',
        'tools/upstream-sudo/local-evidence/composefs-coordinator-2026-12-04/recovery-tools/verify-startup-recovery.py')


def relative_name(value):
    require(isinstance(value, str) and 0 < len(value) < 4096 and '\\' not in value,
            'invalid runtime member name')
    path = PurePosixPath(value)
    require(value != '.' and not path.is_absolute() and '..' not in path.parts and '.' not in path.parts and
            str(path) == value, 'runtime member escapes its root')
    return path


def link_target(name, target):
    require(isinstance(target, str) and target and not target.startswith('/') and
            '\\' not in target and len(target) < 4096, 'runtime symlink must stay relative')
    parts = list(PurePosixPath(name).parent.parts)
    for part in PurePosixPath(target).parts:
        if part == '..':
            require(parts, 'runtime symlink escapes its root')
            parts.pop()
        elif part != '.':
            parts.append(part)
    require(parts, 'runtime symlink targets the root')
    return '/'.join(parts)


def runtime_destination(root, name):
    """Create only the missing parents of a member in a fresh loader tree."""
    member = relative_name(name)
    parent = root
    for part in member.parts[:-1]:
        parent = parent / part
        try:
            parent.mkdir(mode=0o700)
        except FileExistsError:
            require(stat.S_ISDIR(parent.lstat().st_mode), 'invalid runtime parent: ' + name)
        else:
            parent.chmod(0o755)
    return parent / member.name


def tree_manifest(directory):
    directory = Path(directory)
    require(directory.is_dir() and not directory.is_symlink(), 'runtime root is not a directory')
    entries, total = {}, 0
    for parent, directories, files in os.walk(directory, followlinks=False):
        for leaf in sorted(directories + files):
            path = Path(parent) / leaf
            name = str(path.relative_to(directory))
            relative_name(name)
            state = path.lstat()
            mode = stat.S_IMODE(state.st_mode)
            if stat.S_ISLNK(state.st_mode):
                target = os.readlink(path)
                link_target(name, target)
                entries[name] = {'kind': 'symlink', 'target': target}
            elif stat.S_ISDIR(state.st_mode):
                require(not mode & 0o7022, 'runtime directory has unsafe mode: ' + name)
                entries[name] = {'kind': 'directory', 'mode': mode}
            else:
                require(stat.S_ISREG(state.st_mode), 'special file in runtime: ' + name)
                require(not mode & 0o7022, 'runtime file has unsafe mode: ' + name)
                row = reference(read_regular(path))
                total += row['bytes']
                require(total <= MAX_RUNTIME, 'core runtime exceeds bounded fixture size')
                entries[name] = {'kind': 'file', 'mode': mode, **row}
    result = {'format': 1, 'kind': 'darling-initial-macho-runtime', 'entries': entries, 'bytes': total}
    validate_manifest(result)
    return result


def validate_manifest(value):
    require(isinstance(value, dict) and set(value) == {'format', 'kind', 'entries', 'bytes'} and
            type(value['format']) is int and value['format'] == 1 and value['kind'] == 'darling-initial-macho-runtime' and
            isinstance(value['entries'], dict) and 5 <= len(value['entries']) <= 30000,
            'invalid core runtime manifest')
    entries, total = value['entries'], 0
    for name, row in entries.items():
        path = relative_name(name)
        if str(path.parent) != '.':
            require(entries.get(str(path.parent), {}).get('kind') == 'directory',
                    'runtime parent is absent or not a directory')
        require(isinstance(row, dict), 'invalid runtime entry')
        if row.get('kind') == 'symlink':
            require(set(row) == {'kind', 'target'}, 'invalid runtime link fields')
            target, visited = name, set()
            while entries.get(target, {}).get('kind') == 'symlink':
                require(target not in visited and len(visited) < 40, 'runtime symlink loop')
                visited.add(target)
                target = link_target(target, entries[target]['target'])
            require(target in entries, 'runtime symlink target is absent')
        else:
            require(row.get('kind') in ('file', 'directory') and type(row.get('mode')) is int and
                    0 <= row['mode'] <= 0o777 and not row['mode'] & 0o022,
                    'invalid runtime member mode')
            if row['kind'] == 'file':
                require(set(row) == {'kind', 'mode', 'bytes', 'sha256'}, 'invalid runtime file fields')
                validate_reference({key: row[key] for key in ('bytes', 'sha256')})
                total += row['bytes']
            else:
                require(set(row) == {'kind', 'mode'}, 'invalid runtime directory fields')
    require(total == value['bytes'] and total <= MAX_RUNTIME, 'runtime byte count differs')
    for name in (MLDR, *CORE_IMAGES):
        require(entries.get(name, {}).get('kind') == 'file', 'required runtime image is absent: ' + name)
    return value


def validate_binding(value):
    fields = {'format', 'root_commit', 'server_commit', 'xnu_commit', 'core_receipt', 'core_inventory',
              'runtime_manifest', 'native_runtime', 'fixture_receipt', 'fixture', 'mldr', 'images'}
    require(isinstance(value, dict), 'invalid initial Mach-O binding schema')
    streams = 'startup_pipe_streams' in value
    files = 'regular_file_read' in value
    directories = 'directory_descriptions' in value
    enumeration = 'directory_enumeration' in value
    pam_stat_fixture = 'pam_stat_fixture' in value
    paths = 'path_queries' in value
    disk = 'disk_image_generation' in value
    replacement = 'ordinary_replacement' in value
    closed_stderr = 'ordinary_replacement_closed_stderr' in value
    lifecycle = 'ordinary_context_lifecycle' in value
    destruction = 'predecessor_native_destruction' in value
    version = 'sudo_version' in value
    parser = 'visudo_parser' in value
    user = 'ordinary_user_exec' in value
    inverse = 'ordinary_inverse_lifetime' in value
    refusal = 'ordinary_replacement_refusal' in value
    returning = 'ordinary_returning_exec' in value
    selected = 'selected_fork' in value
    selected_child_exec = 'selected_child_exec' in value
    require(set(value) == fields | ({'startup_pipe_streams'} if streams else set()) |
                ({'regular_file_read'} if files else set()) |
                ({'directory_descriptions'} if directories else set()) |
                ({'directory_enumeration'} if enumeration else set()) | ({'path_queries'} if paths else set()) |
                ({'pam_stat_fixture'} if pam_stat_fixture else set()) |
                ({'ordinary_replacement'} if replacement else set()) |
                ({'ordinary_replacement_closed_stderr'} if closed_stderr else set()) |
                ({'ordinary_context_lifecycle'} if lifecycle else set()) |
                ({'predecessor_native_destruction'} if destruction else set()) |
                ({'visudo_parser', 'policy_distribution'} if parser else set()) |
                ({'sudo_version', 'policy_distribution'} if version else set()) |
                ({'ordinary_user_exec'} if user else set()) |
                ({'ordinary_inverse_lifetime'} if inverse else set()) |
                ({'ordinary_replacement_refusal'} if refusal else set()) |
                ({'ordinary_returning_exec'} if returning else set()) |
                ({'selected_fork'} if selected else set()) |
                ({'selected_child_exec'} if selected_child_exec else set()) |
                ({'disk_image_generation', 'disk_bridge'} if disk else set()) and
            type(value['format']) is int and value['format'] == (21 if pam_stat_fixture else 20 if disk else 19 if selected_child_exec else 18 if selected else 17 if version else 16 if parser else 14 if user else 13 if returning else 12 if refusal else 11 if inverse else 10 if destruction else 9 if lifecycle else 8 if closed_stderr else 7 if replacement else 6 if paths else 5 if enumeration else 4 if directories else 3 if files else 2 if streams else 1) and
            (not streams or value['startup_pipe_streams'] is True) and
            (not files or (streams and value['regular_file_read'] is True)) and
            (not directories or (files and value['directory_descriptions'] is True)) and
            (not enumeration or (directories and value['directory_enumeration'] is True)) and
            (not pam_stat_fixture or (enumeration and not paths and not replacement and not disk and
                                      value['pam_stat_fixture'] is True)) and
            (not paths or (enumeration and value['path_queries'] is True)) and
            (not disk or (paths and not replacement and not selected and value['disk_image_generation'] in ('a', 'b'))) and
            (not replacement or (paths and value['ordinary_replacement'] is True)) and
            (not closed_stderr or (replacement and value['ordinary_replacement_closed_stderr'] is True)) and
            (not lifecycle or (closed_stderr and value['ordinary_context_lifecycle'] is True)) and
            (not destruction or (lifecycle and value['predecessor_native_destruction'] is True)) and
            (not parser or (user and value['visudo_parser'] is True)) and
            (not version or (user and not parser and value['sudo_version'] is True)) and
            (not user or (replacement and not closed_stderr and not lifecycle and not destruction and
                          not inverse and not refusal and not returning and value['ordinary_user_exec'] is True)) and
            (not inverse or (replacement and not closed_stderr and not lifecycle and not destruction and
                             value['ordinary_inverse_lifetime'] is True)) and
            (not refusal or (replacement and not closed_stderr and not lifecycle and not destruction and not inverse and
                             value['ordinary_replacement_refusal'] is True)) and
            (not returning or (replacement and not closed_stderr and not lifecycle and not destruction and
                               not inverse and not refusal and value['ordinary_returning_exec'] is True)) and
            (not selected or (paths and not replacement and value['selected_fork'] is True)) and
            (not selected_child_exec or (selected and value['selected_child_exec'] is True)),
            'invalid initial Mach-O binding schema')
    for key in ('root_commit', 'server_commit', 'xnu_commit'):
        require(isinstance(value[key], str) and re.fullmatch('[0-9a-f]{40}', value[key]),
                'invalid initial Mach-O source identity')
    if parser or version:
        require(value['policy_distribution'] == POLICY_REFERENCE, 'unrecognized parser policy distribution')
    for key, (_, maximum) in payload_meta(value).items():
        validate_reference(value[key], maximum)
    for key in ('fixture', 'mldr'):
        validate_reference(value[key])
        require(value[key]['bytes'] > 0, 'empty executable binding')
    require(isinstance(value['images'], dict) and set(value['images']) == set(image_names(value)),
            'missing initial image cases')
    if disk:
        validate_reference(value['disk_bridge'])
        require(value['disk_bridge']['bytes'] > 0, 'empty native disk bridge')
    for row in value['images'].values():
        validate_reference(row)
        require(row['bytes'] > 32, 'empty Mach-O image case')
    require(len({row['sha256'] for row in value['images'].values()}) == len(image_names(value)),
            'initial positive and negative images are not distinct')
    return value


def make_binding(core_dir, native_dir):
    core_dir, native_dir = Path(core_dir), Path(native_dir)
    core_raw = read_regular(core_dir / 'core-build-receipt.json', MAX_RECEIPT)
    native_raw = read_regular(native_dir / 'initial-macho-receipt.json', MAX_RECEIPT)
    base_raw = read_regular(native_dir / 'build-receipt.json', MAX_RECEIPT)
    inventory_raw = read_regular(native_dir / 'build-inventory.json', MAX_INVENTORY)
    core, native = json.loads(core_raw), json.loads(native_raw)
    base, inventory = json.loads(base_raw), json.loads(inventory_raw)
    require(type(core.get('format')) is int and core['format'] == 1 and
            core.get('kind') == 'darling-initial-macho-core-build' and core.get('status') == 'completed' and
            core.get('stubs') is False and core.get('macho_guest_executed') is False,
            'initial core build is absent or misqualified')
    require(type(native.get('format')) is int and native['format'] == 1 and
            native.get('kind') == 'actual-native-initial-macho-build' and
            native.get('native_only') is True and native.get('macho_guest_executed') is False and
            base.get('kind') == 'actual-native-server-build' and type(base.get('production_sources')) is int and
            base['production_sources'] >= 30 and native.get('shared_sources') == base['production_sources'] - 1,
            'native initial fixture build is incomplete')
    require(native.get('server_build_receipt') == reference(base_raw) and
            native.get('build_inventory') == base.get('build_inventory') == reference(inventory_raw) and
            inventory.get('initial_macho', {}).get('fixture') == native.get('fixture') and
            inventory.get('initial_macho', {}).get('shared_sources') == native['shared_sources'] and
            all(native.get(key) == base.get(key) for key in ('root_commit', 'server_commit')) and
            native.get('xnu_commit') == inventory.get('sources', {}).get('repositories', {}).get(
                'src/external/xnu', {}).get('commit'), 'initial fixture does not join actual native Server build')
    runtime = inventory.get('initial_macho', {}).get('runtime', {})
    require(runtime.get('format') == 1 and isinstance(runtime.get('libraries'), dict) and
            isinstance(runtime.get('ldd_output_sha256'), dict) and set(runtime['ldd_output_sha256']) == {'initial-macho-test'} and
            all(inventory.get('runtime', {}).get('libraries', {}).get(name) == row
                for name, row in runtime['libraries'].items()), 'initial fixture runtime differs from native Server closure')
    require(all(core.get(key) == native.get(key) for key in ('root_commit', 'server_commit', 'xnu_commit')),
            'core runtime and selected Server fixture use different source candidates')
    value = {key: core[key] for key in ('root_commit', 'server_commit', 'xnu_commit')}
    value.update(format=1, core_receipt=reference(core_raw), fixture_receipt=reference(native_raw),
                 fixture=native['fixture']['packaged'], mldr=core['mldr'], images=core['images'])
    if 'startup_pipe_streams' in core:
        require(core['startup_pipe_streams'] is True, 'invalid core startup-stream selection')
        value.update(format=2, startup_pipe_streams=True)
    if 'regular_file_read' in core:
        require(core['regular_file_read'] is True and value.get('startup_pipe_streams') is True,
                'invalid core regular-file selection')
        value.update(format=3, regular_file_read=True)
    if 'directory_descriptions' in core:
        require(core['directory_descriptions'] is True and value.get('regular_file_read') is True,
                'invalid core directory-description selection')
        value.update(format=4, directory_descriptions=True)
    if 'directory_enumeration' in core:
        require(core['directory_enumeration'] is True and value.get('directory_descriptions') is True,
                'invalid core directory-enumeration selection')
        value.update(format=5, directory_enumeration=True)
    if 'path_queries' in core:
        require(core['path_queries'] is True and value.get('directory_enumeration') is True,
                'invalid core path-query selection')
        value.update(format=6, path_queries=True)
    if 'ordinary_replacement' in core:
        require(core['ordinary_replacement'] is True and value.get('path_queries') is True,
                'ordinary replacement requires the composed path-query build')
        value.update(format=7, ordinary_replacement=True)
    if 'ordinary_replacement_closed_stderr' in core:
        require(core['ordinary_replacement_closed_stderr'] is True and value.get('ordinary_replacement') is True,
                'closed stderr requires the ordinary replacement build')
        value.update(format=8, ordinary_replacement_closed_stderr=True)
    if 'ordinary_context_lifecycle' in core:
        require(core['ordinary_context_lifecycle'] is True and value.get('ordinary_replacement_closed_stderr') is True,
                'owned context lifecycle observation requires the five-case ordinary replacement build')
        value.update(format=9, ordinary_context_lifecycle=True)
    if 'predecessor_native_destruction' in core:
        require(core['predecessor_native_destruction'] is True and value.get('ordinary_context_lifecycle') is True,
                'native predecessor destruction requires the owned context lifecycle build')
        value.update(format=10, predecessor_native_destruction=True)
    if 'ordinary_inverse_lifetime' in core:
        require(core['ordinary_inverse_lifetime'] is True and value.get('ordinary_replacement') is True and
                not any(key in value for key in ('ordinary_replacement_closed_stderr', 'ordinary_context_lifecycle',
                                                 'predecessor_native_destruction')),
                'inverse lifetime requires its separate four-case ordinary replacement build')
        value.update(format=11, ordinary_inverse_lifetime=True)
    if 'ordinary_replacement_refusal' in core:
        require(core['ordinary_replacement_refusal'] is True and value.get('ordinary_replacement') is True and
                not any(key in value for key in ('ordinary_replacement_closed_stderr', 'ordinary_context_lifecycle',
                                                 'predecessor_native_destruction', 'ordinary_inverse_lifetime')),
                'replacement refusal requires its separate ordinary profile')
        value.update(format=12, ordinary_replacement_refusal=True)
    if 'ordinary_returning_exec' in core:
        require(core['ordinary_returning_exec'] is True and value.get('ordinary_replacement') is True and
                not any(key in value for key in ('ordinary_replacement_closed_stderr', 'ordinary_context_lifecycle',
                    'predecessor_native_destruction', 'ordinary_inverse_lifetime', 'ordinary_replacement_refusal')),
                'returning exec requires its separate ordinary profile')
        value.update(format=13, ordinary_returning_exec=True)
    if 'selected_fork' in core:
        require(core['selected_fork'] is True and value.get('path_queries') is True and
                value.get('ordinary_replacement') is not True and value['format'] == 6,
                'selected fork requires its separate path-query build')
        value.update(format=18, selected_fork=True)
    if 'selected_child_exec' in core:
        require(core['selected_child_exec'] is True and value.get('selected_fork') is True and
                value['format'] == 18, 'selected child exec requires its separate selected fork build')
        value.update(format=19, selected_child_exec=True)
    if 'ordinary_user_exec' in core:
        require(core['ordinary_user_exec'] is True and value['format'] == 7,
                'ordinary user exec requires its separate four-case replacement build')
        value.update(format=14, ordinary_user_exec=True)
    for profile, number in (('visudo_parser', 16), ('sudo_version', 17)):
        if profile in core:
            require(core[profile] is True and value['format'] == 14,
                    'upstream program requires a distinct ordinary user build')
            value[profile] = True
            value.update(format=number, policy_distribution=reference(read_regular(core_dir / POLICY_COPY, 8192)))
    if 'disk_image_generation' in core:
        require(value['format'] == 6 and core['disk_image_generation'] in ('a', 'b'),
                'disk parser requires the separate path-query build')
        value.update(format=20, disk_image_generation=core['disk_image_generation'], disk_bridge=core['disk_bridge'])
    if 'pam_stat_fixture' in core:
        require(core['pam_stat_fixture'] is True and value['format'] == 5,
                'PAM stat fixture requires the standalone directory enumeration build')
        value.update(format=21, pam_stat_fixture=True)
    for key in ('core_inventory', 'runtime_manifest', 'native_runtime'):
        value[key] = core[key]
    validate_binding(value)
    require(reference(read_regular(native_dir / 'initial-macho-test')) == value['fixture'],
            'native initial fixture bytes differ')
    require(reference(read_regular(core_dir / 'runtime' / MLDR)) == value['mldr'], 'built loader differs')
    for name in image_names(value):
        require(reference(read_regular(core_dir / 'images' / name)) == value['images'][name],
                'built initial image differs: ' + name)
    for key in ('core_inventory', 'runtime_manifest', 'native_runtime'):
        raw = read_regular(core_dir / META[key][0], META[key][1])
        require(reference(raw) == value[key], 'core receipt link differs: ' + key)
        if key == 'core_inventory':
            inventory_bytes = raw
    stages = core.get('mldr_stages')
    require(isinstance(stages, dict) and set(stages) == {'built', 'installed', 'packaged'} and
            stages['built'] == stages['installed'] and stages['packaged'] == value['mldr'] and
            stages['packaged'] != stages['built'], 'core loader packaging stages differ')
    for row in stages.values():
        validate_reference(row)
    core_inventory = json.loads(_profile_bytes(inventory_bytes))
    require(core_inventory.get('mldr_stages') == stages and
            core_inventory.get('elf_packaging', {}).get('runtime_inspection_stage') == 'built' and
            core_inventory.get('elf_packaging', {}).get('interpreter') == '/opt/composefs-runtime/ld-linux-x86-64.so.2' and
            core_inventory.get('elf_packaging', {}).get('rpath') == '/opt/composefs-runtime',
            'core loader packaging does not join its compiler inventory')
    validate_core_profile(value, core, core_inventory)
    runtime_loader(value, core_dir)
    if 'disk_image_generation' in value:
        disk_bridge(value, core_dir)
    return value


def validate_core_profile(binding, core, inventory):
    streams = binding.get('startup_pipe_streams', False)
    files = binding.get('regular_file_read', False)
    directories = binding.get('directory_descriptions', False)
    enumeration = binding.get('directory_enumeration', False)
    pam_stat_fixture = binding.get('pam_stat_fixture', False)
    paths = binding.get('path_queries', False)
    disk = binding.get('disk_image_generation')
    replacement = binding.get('ordinary_replacement', False)
    closed_stderr = binding.get('ordinary_replacement_closed_stderr', False)
    lifecycle = binding.get('ordinary_context_lifecycle', False)
    destruction = binding.get('predecessor_native_destruction', False)
    parser = binding.get('visudo_parser', False)
    version = binding.get('sudo_version', False)
    user = binding.get('ordinary_user_exec', False)
    inverse = binding.get('ordinary_inverse_lifetime', False)
    refusal = binding.get('ordinary_replacement_refusal', False)
    returning = binding.get('ordinary_returning_exec', False)
    selected = binding.get('selected_fork', False)
    selected_child_exec = binding.get('selected_child_exec', False)
    configuration = inventory.get('configuration', [])
    caller = inventory.get('policy_caller', {})
    defines = caller.get('defines', [])
    if selected:
        require(paths and core.get('selected_fork') is True and inventory.get('selected_fork') is True and
                [item for item in defines if item.startswith('-DDARLING_POLICY_SELECTED_FORK=')] ==
                    ['-DDARLING_POLICY_SELECTED_FORK=1'] and caller.get('mode') == 'caller-path-queries' and
                all([item for item in configuration if item.startswith('-D' + option + '=')] ==
                    ['-D' + option + '=ON'] for option in
                    ('DARLING_TEST_ORDINARY_FORK_OPERATIONS', 'DARLING_TEST_SELECTED_FORK_CHANNELS', 'DARLING_TEST_FORK_BIRTH',
                     'DARLING_SELECTED_FORK_BINDING_READY')),
                'selected fork guest and runtime configuration differ')
    else:
        require('selected_fork' not in core and 'selected_fork' not in inventory and
                '-DDARLING_POLICY_SELECTED_FORK=1' not in defines,
                'unrequested selected fork build')
    if selected_child_exec:
        require(selected and core.get('selected_child_exec') is True and
                inventory.get('selected_child_exec') is True and
                [item for item in defines if item.startswith('-DDARLING_POLICY_SELECTED_CHILD_EXEC=')] ==
                    ['-DDARLING_POLICY_SELECTED_CHILD_EXEC=1'] and
                inventory.get('replacement_target') == replacement_target_profile(selected_child_exec=True),
                'selected child replacement target or caller differs')
    else:
        require('selected_child_exec' not in core and 'selected_child_exec' not in inventory and
                '-DDARLING_POLICY_SELECTED_CHILD_EXEC=1' not in defines,
                'unrequested selected child exec build')
    if streams:
        require(core.get('startup_pipe_streams') is True and inventory.get('startup_pipe_streams') is True,
                'initial startup-stream profile does not join its core build')
        require(isinstance(configuration, list) and all(isinstance(item, str) for item in configuration) and
                [item for item in configuration if item.startswith('-DDARLING_TEST_STARTUP_PIPE_STREAMS=')] ==
                    ['-DDARLING_TEST_STARTUP_PIPE_STREAMS=ON'] and
                caller.get('mode') == ('caller-path-queries' if paths else 'caller-enumeration' if enumeration else 'caller-directories' if directories else 'caller-files' if files else 'caller-streams') and isinstance(defines, list) and
                all(isinstance(item, str) for item in defines) and
                [item for item in defines if item.startswith('-DDARLING_POLICY_STARTUP_PIPE_STREAMS=')] ==
                    ['-DDARLING_POLICY_STARTUP_PIPE_STREAMS=1'],
                'initial startup-stream guest and runtime configuration differ')
    else:
        require('startup_pipe_streams' not in core and 'startup_pipe_streams' not in inventory and
                inventory.get('policy_caller', {}).get('mode') not in ('caller-streams', 'caller-files', 'caller-directories', 'caller-enumeration', 'caller-path-queries') and
                '-DDARLING_TEST_STARTUP_PIPE_STREAMS=ON' not in inventory.get('configuration', []) and
                '-DDARLING_POLICY_STARTUP_PIPE_STREAMS=1' not in inventory.get('policy_caller', {}).get('defines', []),
                'unrequested initial startup-stream build')
    if files:
        require(streams and core.get('regular_file_read') is True and inventory.get('regular_file_read') is True and
                all([item for item in configuration if item.startswith('-D' + option + '=')] ==
                    ['-D' + option + '=ON'] for option in
                    ('DARLING_TEST_PUBLIC_FILE_OPEN', 'DARLING_TEST_PUBLIC_FILE_READ')) and
                [item for item in defines if item.startswith('-DDARLING_POLICY_PUBLIC_FILE_READ=')] ==
                    ['-DDARLING_POLICY_PUBLIC_FILE_READ=1'],
                'initial regular-file guest and runtime configuration differ')
    else:
        require('regular_file_read' not in core and 'regular_file_read' not in inventory and
                caller.get('mode') not in ('caller-files', 'caller-directories', 'caller-enumeration', 'caller-path-queries') and
                all('-D' + option + '=ON' not in configuration for option in
                    ('DARLING_TEST_PUBLIC_FILE_OPEN', 'DARLING_TEST_PUBLIC_FILE_READ')) and
                '-DDARLING_POLICY_PUBLIC_FILE_READ=1' not in defines,
                'unrequested initial regular-file build')
    if directories:
        require(files and streams and core.get('directory_descriptions') is True and
                inventory.get('directory_descriptions') is True and
                [item for item in configuration if item.startswith('-DDARLING_TEST_PUBLIC_DIRECTORY=')] ==
                    ['-DDARLING_TEST_PUBLIC_DIRECTORY=ON'] and
                [item for item in defines if item.startswith('-DDARLING_POLICY_PUBLIC_DIRECTORY=')] ==
                    ['-DDARLING_POLICY_PUBLIC_DIRECTORY=1'],
                'initial directory guest and runtime configuration differ')
    else:
        require('directory_descriptions' not in core and 'directory_descriptions' not in inventory and
                caller.get('mode') not in ('caller-directories', 'caller-enumeration', 'caller-path-queries') and
                '-DDARLING_TEST_PUBLIC_DIRECTORY=ON' not in configuration and
                '-DDARLING_POLICY_PUBLIC_DIRECTORY=1' not in defines,
                'unrequested initial directory build')
    if enumeration:
        require(directories and files and streams and core.get('directory_enumeration') is True and
                inventory.get('directory_enumeration') is True and
                [item for item in configuration if item.startswith('-DDARLING_TEST_PUBLIC_ENUMERATION=')] ==
                    ['-DDARLING_TEST_PUBLIC_ENUMERATION=ON'] and
                [item for item in defines if item.startswith('-DDARLING_POLICY_PUBLIC_ENUMERATION=')] ==
                    ['-DDARLING_POLICY_PUBLIC_ENUMERATION=1'],
                'initial enumeration guest and runtime configuration differ')
    else:
        require('directory_enumeration' not in core and 'directory_enumeration' not in inventory and
                caller.get('mode') not in ('caller-enumeration', 'caller-path-queries') and
                '-DDARLING_TEST_PUBLIC_ENUMERATION=ON' not in configuration and
                '-DDARLING_POLICY_PUBLIC_ENUMERATION=1' not in defines,
                'unrequested initial enumeration build')
    pam_stat_defines = [item for item in defines if isinstance(item, str) and
                        item.partition('=')[0] == PAM_STAT_MACRO]
    if pam_stat_fixture:
        header = core.get('pam_stat_header')
        validate_reference(header, MAX_PAM_STAT_HEADER)
        generator = importlib.util.spec_from_file_location(
            'initial_pam_stat_contract', HERE.parents[2] / PAM_STAT_SOURCE)
        pam_metadata = importlib.util.module_from_spec(generator)
        generator.loader.exec_module(pam_metadata)
        require(enumeration and not paths and not replacement and disk is None and
                core.get('pam_stat_fixture') is True and inventory.get('pam_stat_fixture') is True and
                pam_stat_defines == [PAM_STAT_DEFINE] and header['bytes'] > 0 and
                caller.get('pam_stat_header') == header == reference(pam_metadata.stat_probe_header()) and
                [item for item in configuration if item.startswith('-DCOMPONENTS=')] == ['-DCOMPONENTS=core'] and
                [item for item in configuration if item.startswith('-DDSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION=')] ==
                    ['-DDSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION=OFF'],
                'PAM stat fixture caller and generated inventory differ from the core build')
    else:
        require('pam_stat_fixture' not in core and 'pam_stat_fixture' not in inventory and
                'pam_stat_header' not in core and 'pam_stat_header' not in caller and not pam_stat_defines,
                'unrequested PAM stat fixture build')
    if paths:
        require(enumeration and core.get('path_queries') is True and inventory.get('path_queries') is True and
                [item for item in configuration if item.startswith('-DDARLING_TEST_PUBLIC_PATH_QUERIES=')] ==
                    ['-DDARLING_TEST_PUBLIC_PATH_QUERIES=ON'] and
                [item for item in defines if item.startswith('-DDARLING_POLICY_PUBLIC_PATH_QUERIES=')] ==
                    ['-DDARLING_POLICY_PUBLIC_PATH_QUERIES=1'],
                'initial path-query guest and runtime configuration differ')
    else:
        require('path_queries' not in core and 'path_queries' not in inventory and
                caller.get('mode') != 'caller-path-queries' and
                '-DDARLING_TEST_PUBLIC_PATH_QUERIES=ON' not in configuration and
                '-DDARLING_POLICY_PUBLIC_PATH_QUERIES=1' not in defines,
                'unrequested initial path-query build')
    if disk is not None:
        require(paths and not replacement and not selected and disk in ('a', 'b') and
                core.get('disk_image_generation') == inventory.get('disk_image_generation') == disk and
                core.get('disk_bridge') == inventory.get('disk_bridge') == binding['disk_bridge'] and
                '-DCOMPONENTS=cli' in configuration and '-DWITH_GUEST_BLKID_SNAPSHOT=ON' in configuration and
                [x for x in configuration if x.startswith('-DDARLING_SELECTED_DISK_GENERATION=')] ==
                    ['-DDARLING_SELECTED_DISK_GENERATION=' + disk] and
                defines.count(DISK_DEFINE) == 1 and defines.count(DISK_B_DEFINE) == int(disk == 'b') and
                caller.get('linked_parser') == 'tools/disk-image-consolidation/test-integrated-partitions.cpp',
                'selected disk caller or native bridge does not join its core build')
    else:
        require(all(key not in item for item in (core, inventory) for key in ('disk_image_generation', 'disk_bridge')) and
                DISK_B_DEFINE not in defines and DISK_DEFINE not in defines and 'linked_parser' not in caller, 'unrequested selected disk build')
    if replacement:
        require(paths and core.get('ordinary_replacement') is True and
                inventory.get('ordinary_replacement') is True and
                [item for item in defines if item.startswith('-DDARLING_POLICY_ORDINARY_REPLACEMENT=')] ==
                    ['-DDARLING_POLICY_ORDINARY_REPLACEMENT=1'] and
                not any(item.startswith('-DDARLING_POLICY_REPLACEMENT_TARGET=') for item in defines) and
                inventory.get('replacement_target') == (SUDO_TARGET if version else PARSER_TARGET if parser else
                    replacement_target_profile(closed_stderr=closed_stderr, user_exec=user)),
                'ordinary replacement target, caller or authored metadata differs')
    else:
        require('ordinary_replacement' not in core and 'ordinary_replacement' not in inventory and
                (selected_child_exec or 'replacement_target' not in inventory) and
                not any(item.startswith(('-DDARLING_POLICY_ORDINARY_REPLACEMENT=',
                                         '-DDARLING_POLICY_REPLACEMENT_TARGET=')) for item in defines),
                'unrequested ordinary replacement build')
    if closed_stderr:
        require(replacement and core.get('ordinary_replacement_closed_stderr') is True and
                inventory.get('ordinary_replacement_closed_stderr') is True and
                [item for item in defines if item.startswith('-DDARLING_POLICY_REPLACEMENT_CLOSED_STDERR=')] ==
                    ['-DDARLING_POLICY_REPLACEMENT_CLOSED_STDERR=1'],
                'closed-stderr replacement caller and target profile differ')
    else:
        require('ordinary_replacement_closed_stderr' not in core and
                'ordinary_replacement_closed_stderr' not in inventory and
                not any(item.startswith('-DDARLING_POLICY_REPLACEMENT_CLOSED_STDERR=') for item in defines),
                'unrequested closed-stderr replacement build')
    # This selects only the native observer. Guest image compiler options and
    # production Task/Thread ownership remain those of the five-case profile.
    if lifecycle:
        require(closed_stderr and core.get('ordinary_context_lifecycle') is True and
                inventory.get('ordinary_context_lifecycle') is True,
                'owned context lifecycle selection does not join the bound core build')
    else:
        require('ordinary_context_lifecycle' not in core and 'ordinary_context_lifecycle' not in inventory,
                'unrequested owned context lifecycle observation')
    if destruction:
        require(lifecycle and core.get('predecessor_native_destruction') is True and
                inventory.get('predecessor_native_destruction') is True,
                'native predecessor destruction does not join the bound core build')
    else:
        require('predecessor_native_destruction' not in core and 'predecessor_native_destruction' not in inventory,
                'unrequested native predecessor destruction observation')
    application_defines = [item for item in defines if item.startswith((
        '-DDARLING_POLICY_VISUDO_PARSER=', '-DDARLING_POLICY_SUDO_VERSION='))]
    for selected, profile, key in ((parser, 'visudo_parser', 'parser'), (version, 'sudo_version', 'sudo')):
        if not selected:
            require(profile not in core and key + '_directory' not in core and key + '_delivery' not in inventory,
                    'unrequested upstream build')
    shared_program = inventory.get('parser_shared_sudo_build')
    require('parser_shared_sudo_build' not in inventory or
            (parser and isinstance(shared_program, dict)), 'unrequested shared upstream stage')
    if parser or version:
        key = 'sudo' if version else 'parser'
        delivery = inventory.get(key + '_delivery')
        require(user is True and core.get('sudo_version' if version else 'visudo_parser') is True and
                application_defines == [SUDO_DEFINE if version else PARSER_DEFINE] and
                [item for item in configuration if item.startswith('-DCOMPONENTS=')] == ['-DCOMPONENTS=cli'] and
                [item for item in configuration if item.startswith('-DDSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION=')] ==
                ['-DDSERVER_TEST_CREDENTIAL_TOKEN_ACTIVATION=OFF'] and
                [item for item in configuration if item.startswith('-DDARLING_GENERATE_CLI_IMAGE_DECLARATIONS=')] ==
                ['-DDARLING_GENERATE_CLI_IMAGE_DECLARATIONS=ON'] and
                isinstance(delivery, dict) and set(delivery) == {
                    'program', 'inputs', 'signatures', 'inspection', 'policy', 'installation'} and
                delivery['policy'] == binding['policy_distribution'] and
                delivery['program'] == binding['images'][REPLACEMENT_IMAGE] and
                encoded(core.get(key + '_directory')) == encoded(SUDO_DIRECTORY if version else PARSER_DIRECTORY),
                'upstream build or staged image differs')
        installation = delivery['installation']
        require(isinstance(installation, dict) and set(installation) == {
                'declarations', 'generation', 'payloads', 'core', *APPLICATION_LIBRARIES,
                *(('cli_gui_common',) if version else ())},
                'missing CLI installation records')
        for item in installation.values():
            validate_reference(item, MAX_INVENTORY)
            require(item['bytes'] > 0, 'empty CLI installation record')
        for record in ('inputs', 'signatures', 'inspection'):
            validate_reference(delivery[record], MAX_INVENTORY)
            require(delivery[record]['bytes'] > 0, 'empty application build record')
        commands = inventory.get('commands')
        require(isinstance(commands, list) and all(isinstance(row, dict) for row in commands),
                'missing upstream build commands')
        stages = [(key + '-inputs', 'inputs'), (key + '-build', None), (key + '-delivery', 'inspection')]
        if shared_program is not None:
            require(set(shared_program) == {'inputs', 'signatures', 'build_log'} and
                    shared_program['inputs'] == delivery['inputs'] and
                    shared_program['signatures'] == delivery['signatures'] and
                    not any(row.get('stage') == 'parser-build' for row in commands),
                    'shared upstream build bindings differ')
            validate_reference(shared_program['build_log'], MAX_FILE)
            shared_rows = [row for row in commands if row.get('stage') == 'sudo-build']
            require(len(shared_rows) == 1 and shared_rows[0].get('log') == shared_program['build_log'],
                    'shared upstream build log differs')
            stages = [(key + '-inputs', 'inputs'), ('sudo-build', None),
                      ('parser-verify-shared-build', None), (key + '-delivery', 'inspection')]
        for stage, record in stages:
            rows = [row for row in commands if row.get('stage') == stage]
            require(len(rows) == 1 and rows[0].get('status') == 'completed' and
                    type(rows[0].get('returncode')) is int and rows[0]['returncode'] == 0 and
                    (record is None or rows[0].get('log') == delivery[record]),
                    'upstream receipt differs from completed build command: ' + stage)
    else:
        require(not application_defines, 'unrequested application build')
    user_defines = [item for item in defines if item.startswith('-DDARLING_POLICY_ORDINARY_USER_EXEC=')]
    if user:
        require(user is True and replacement and not any((closed_stderr, lifecycle, destruction, inverse, refusal, returning))
                and core.get('ordinary_user_exec') is True and inventory.get('ordinary_user_exec') is True
                and user_defines == [USER_EXEC_DEFINE], 'ordinary user exec caller and bound core build differ')
    else:
        require('ordinary_user_exec' not in core and 'ordinary_user_exec' not in inventory and not user_defines,
                'unrequested ordinary user exec build')
    # This selects a different native teardown order without adding a sixth
    # case or changing the authored guest/compiler profile. Its core receipts
    # are independently bound; the existing five-case selection cannot stand
    # in for this profile (or be silently selected with the marker removed).
    if inverse:
        require(inverse is True and replacement and not closed_stderr and not lifecycle and not destruction and
                core.get('ordinary_inverse_lifetime') is True and inventory.get('ordinary_inverse_lifetime') is True,
                'inverse lifetime selection does not join its separate bound core build')
    else:
        require('ordinary_inverse_lifetime' not in core and 'ordinary_inverse_lifetime' not in inventory,
                'unrequested inverse lifetime observation')
    if refusal:
        require(refusal is True and replacement and not closed_stderr and not lifecycle and not destruction and not inverse and
                core.get('ordinary_replacement_refusal') is True and inventory.get('ordinary_replacement_refusal') is True,
                'replacement refusal does not join its separate bound core build')
    else:
        require('ordinary_replacement_refusal' not in core and 'ordinary_replacement_refusal' not in inventory,
                'unrequested replacement refusal observation')
    if returning:
        require(returning is True and replacement and not closed_stderr and not lifecycle and not destruction and
                not inverse and not refusal and core.get('ordinary_returning_exec') is True and
                inventory.get('ordinary_returning_exec') is True and
                [item for item in defines if item.startswith('-DDARLING_POLICY_RETURNING_EXEC=')] ==
                    ['-DDARLING_POLICY_RETURNING_EXEC=1'],
                'returning exec caller and separate bound core build differ')
    else:
        require('ordinary_returning_exec' not in core and 'ordinary_returning_exec' not in inventory and
                not any(item.startswith('-DDARLING_POLICY_RETURNING_EXEC=') for item in defines),
                'unrequested returning exec build')


def runtime_loader(binding, core_dir):
    """Exact unchanged built ELF for host ldd; never the guest executable.

    The packaged loader names the fixed guest ELF interpreter. Inspecting that
    pathname on the build host would require an unrelated host fallback. The
    core receipt binds this original and the packaging records unchanged
    DT_NEEDED; only the final packaged bytes are staged into the VM.
    """
    validate_binding(binding)
    core_dir = Path(core_dir)
    raw = read_regular(core_dir / 'core-build-receipt.json', MAX_RECEIPT)
    require(reference(raw) == binding['core_receipt'], 'runtime inspection receipt differs')
    core = json.loads(raw)
    stages = core.get('mldr_stages', {})
    require(set(stages) == {'built', 'installed', 'packaged'} and stages['built'] == stages['installed'] and
            stages['packaged'] == binding['mldr'], 'runtime inspection loader stages differ')
    path = core_dir / 'mldr-native-build'
    source = read_regular(path)
    require(source.startswith(b'\x7fELF') and reference(source) == stages['built'],
            'runtime inspection original loader differs')
    return path


def disk_bridge(binding, core_dir):
    validate_binding(binding)
    require('disk_image_generation' in binding, 'unrequested disk bridge')
    path = Path(core_dir) / DISK_BRIDGE
    raw = read_regular(path)
    require(raw.startswith(b'\x7fELF') and reference(raw) == binding['disk_bridge'],
            'built disk bridge differs from the bound ELF')
    return path


def stage_payload(binding, core_dir, native_dir, destination):
    core_dir, native_dir, destination = map(Path, (core_dir, native_dir, destination))
    require(make_binding(core_dir, native_dir) == binding, 'initial payload source changed')
    require(not destination.exists() and not destination.is_symlink(), 'initial payload destination exists')
    destination.mkdir(mode=0o700)
    manifest = validate_manifest(json.loads(read_regular(core_dir / 'runtime-manifest.json', MAX_INVENTORY)))
    require(tree_manifest(core_dir / 'runtime') == manifest, 'core runtime tree changed before staging')
    shutil.copytree(core_dir / 'runtime', destination / 'runtime', symlinks=True)
    (destination / 'images').mkdir(mode=0o700)
    (destination / 'images').chmod(0o755)
    for name in image_names(binding):
        shutil.copyfile(core_dir / 'images' / name, destination / 'images' / name)
        (destination / 'images' / name).chmod(0o444)
    for key, (leaf, _) in payload_meta(binding).items():
        source = native_dir / 'initial-macho-receipt.json' if key == 'fixture_receipt' else core_dir / leaf
        shutil.copyfile(source, destination / leaf)
        (destination / leaf).chmod(0o444)
    shutil.copyfile(native_dir / 'initial-macho-test', destination / 'initial-macho-test')
    (destination / 'initial-macho-test').chmod(0o555)
    (destination / 'binding.json').write_bytes(encoded(binding))
    (destination / 'binding.json').chmod(0o444)
    destination.chmod(0o755)
    return verify_payload(binding, destination)


def verify_payload(binding, directory):
    validate_binding(binding)
    directory = Path(directory)
    def protected(path, expected, kind):
        state = path.lstat()
        require((stat.S_ISDIR(state.st_mode) if kind == 'directory' else stat.S_ISREG(state.st_mode)) and
                stat.S_IMODE(state.st_mode) == expected, 'unsafe initial payload mode: ' + str(path))
    protected(directory, 0o755, 'directory')
    protected(directory / 'runtime', 0o755, 'directory')
    protected(directory / 'images', 0o755, 'directory')
    protected(directory / 'binding.json', 0o444, 'file')
    require(read_regular(directory / 'binding.json', MAX_RECEIPT) == encoded(binding),
            'staged initial binding differs')
    require(set(os.listdir(directory)) == {'runtime', 'images', 'initial-macho-test', 'binding.json'} |
            {value[0] for value in payload_meta(binding).values()}, 'unexpected initial payload member')
    for key, (leaf, maximum) in payload_meta(binding).items():
        protected(directory / leaf, 0o444, 'file')
        raw = read_regular(directory / leaf, maximum)
        require(reference(raw) == binding[key], 'staged initial receipt differs: ' + key)
        if key == 'core_inventory':
            inventory_bytes = raw
        elif key == 'core_receipt':
            receipt_bytes = raw
    protected(directory / 'initial-macho-test', 0o555, 'file')
    require(reference(read_regular(directory / 'initial-macho-test')) == binding['fixture'],
            'staged native initial fixture differs')
    require(set(os.listdir(directory / 'images')) == set(image_names(binding)), 'unexpected initial image member')
    for name in image_names(binding):
        protected(directory / 'images' / name, 0o444, 'file')
        require(reference(read_regular(directory / 'images' / name)) == binding['images'][name],
                'staged initial image differs: ' + name)
    validate_core_profile(binding, json.loads(receipt_bytes), json.loads(_profile_bytes(inventory_bytes)))
    manifest = validate_manifest(json.loads(read_regular(directory / 'runtime-manifest.json', MAX_INVENTORY)))
    require(tree_manifest(directory / 'runtime') == manifest and
            reference(read_regular(directory / 'runtime' / MLDR)) == binding['mldr'],
            'staged core runtime differs')
    return manifest


def copy_payload(binding, source, destination):
    """Copy one already-bound payload into a fresh privileged rootfs location.

    The caller supplies the fixed destination directory. Content and relative
    symlinks are accepted only from the exact bounded manifest, and are checked
    again after copying. No source path is interpreted as a runtime authority.
    """
    source, destination = Path(source), Path(destination)
    manifest = verify_payload(binding, source)
    require(not destination.exists() and not destination.is_symlink(), 'initial payload destination exists')
    # The preparer may have root privileges while the build belongs to an
    # ordinary user. Pin every source ancestor with O_NOFOLLOW, require that
    # objects belong to that same owner, and validate bytes before publishing
    # them. A check followed by copytree would reopen raced paths as root.
    expected = {'runtime': {'kind': 'directory', 'mode': 0o755},
                'images': {'kind': 'directory', 'mode': 0o755},
                'binding.json': {'kind': 'file', 'mode': 0o444, **reference(encoded(binding))},
                'initial-macho-test': {'kind': 'file', 'mode': 0o555, **binding['fixture']}}
    expected.update({'runtime/' + name: row for name, row in manifest['entries'].items()})
    expected.update({leaf: {'kind': 'file', 'mode': 0o444, **binding[key]} for key, (leaf, _) in payload_meta(binding).items()})
    expected.update({'images/' + name: {'kind': 'file', 'mode': 0o444, **row} for name, row in binding['images'].items()})
    destination.mkdir(mode=0o700)
    root = os.open(source, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    owner = os.fstat(root).st_uid
    try:
        for name in sorted(expected, key=lambda value: (value.count('/'), value)):
            row, parent = expected[name], os.dup(root)
            try:
                parts = relative_name(name).parts
                for part in parts[:-1]:
                    child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=parent)
                    os.close(parent); parent = child
                    require(os.fstat(parent).st_uid == owner, 'source payload ancestor changed owner')
                state = os.stat(parts[-1], dir_fd=parent, follow_symlinks=False)
                require(state.st_uid == owner, 'source payload object changed owner')
                target = destination / name
                if row['kind'] == 'symlink':
                    require(stat.S_ISLNK(state.st_mode) and os.readlink(parts[-1], dir_fd=parent) == row['target'],
                            'source runtime link changed')
                    target.symlink_to(row['target'])
                elif row['kind'] == 'directory':
                    require(stat.S_ISDIR(state.st_mode) and stat.S_IMODE(state.st_mode) == row['mode'],
                            'source runtime directory changed')
                    target.mkdir(mode=0o755)
                else:
                    fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK, dir_fd=parent)
                    try:
                        opened = os.fstat(fd)
                        require(stat.S_ISREG(opened.st_mode) and opened.st_uid == owner and
                                stat.S_IMODE(opened.st_mode) == row['mode'] and opened.st_size == row['bytes'],
                                'source payload regular file changed')
                        # Metadata inventories have their own bound, which is
                        # already represented by the validated binding.
                        blocks, remaining = [], row['bytes']
                        while remaining:
                            block = os.read(fd, min(1024 * 1024, remaining))
                            require(block, 'source payload shortened during copy')
                            blocks.append(block); remaining -= len(block)
                        require(not os.read(fd, 1), 'source payload grew during copy')
                        raw = b''.join(blocks)
                        require(reference(raw) == {key: row[key] for key in ('bytes', 'sha256')},
                                'source payload content changed')
                    finally:
                        os.close(fd)
                    with target.open('xb') as output:
                        output.write(raw)
                    target.chmod(row['mode'])
            finally:
                os.close(parent)
        for name, row in expected.items():
            if row['kind'] == 'directory':
                (destination / name).chmod(row['mode'])
        verify_payload(binding, source)
    finally:
        os.close(root)
    destination.chmod(0o755)
    return verify_payload(binding, destination)
