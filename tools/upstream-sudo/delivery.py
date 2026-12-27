#!/usr/bin/env python3
"""Check guest startup files, inspect a signed system stage or rehearse its files.

All commands run on the host and leave the supplied runtime unchanged.
The receipt always leaves runtime unqualified.
"""
import argparse
import contextlib
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import shutil
import stat
import struct
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import pam_policy
from manifest import GUEST_LIBRARIES, SHELLSPAWN_PLIST, STARTUP_LIBRARIES, check_shellspawn_plist


POLICY_PLUGIN = '/usr/libexec/sudo/sudoers.so'
UTILITY_LIBRARY = '/usr/libexec/sudo/libsudo_util.0.dylib'
UTILITY_LINK = ('usr/libexec/sudo/libsudo_util.dylib', PurePosixPath(UTILITY_LIBRARY).name)
ORDINARY_IMAGES = ('usr/bin/cvtsudoers', 'usr/bin/sudoreplay', 'usr/sbin/visudo',
                   'usr/sbin/sudo_logsrvd', 'usr/sbin/sudo_sendlog', UTILITY_LIBRARY[1:])
# Darwin installs both MH_BUNDLE and MH_DYLIB modules with a .so suffix.
PLUGIN_BUNDLES = ('/usr/libexec/sudo/audit_json.so', '/usr/libexec/sudo/group_file.so',
                  '/usr/libexec/sudo/system_group.so')
PLUGIN_DYLIBS = ('/usr/libexec/sudo/sudo_intercept.so', '/usr/libexec/sudo/sudo_noexec.so')
# Installed tools retain the upstream modes. The read-only runtime bundle
# has a separate layout and must never supply installation metadata.
ORDINARY_TOOL_MODES = {
    **dict.fromkeys(ORDINARY_IMAGES, 0o755),
    **{path[1:]: 0o644 for path in (POLICY_PLUGIN, *PLUGIN_BUNDLES)},
}
REQUIRED_IMAGES = ('usr/bin/sudo', *ORDINARY_IMAGES, POLICY_PLUGIN[1:],
                   *(path[1:] for path in (*PLUGIN_BUNDLES, *PLUGIN_DYLIBS)))
REQUIRED_FILES = (*REQUIRED_IMAGES, 'etc/sudoers', 'etc/sudo.conf')
# Initial system layout from the upstream installer. Only the fresh stage
# must be empty of runtime data. Never apply that rule to an existing prefix.
SYSTEM_DIRECTORIES = {'etc/sudoers.d': 0o750, 'var/db/sudo': 0o711,
                      'var/db/sudo/lectured': 0o700, 'var/run/sudo': 0o711}
DYLIB_COMMANDS = (0xC, 0x80000018, 0x8000001F, 0x80000023)
LC_LOAD_DYLINKER, LC_ID_DYLINKER = 0xE, 0xF
DYLD = '/usr/lib/dyld'
FAT_FORMATS = {
    b'\xca\xfe\xba\xbe': ('>', False), b'\xbe\xba\xfe\xca': ('<', False),
    b'\xca\xfe\xba\xbf': ('>', True), b'\xbf\xba\xfe\xca': ('<', True),
}
MACHO_MAGICS = {b'\xcf\xfa\xed\xfe', *FAT_FORMATS}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def entry(path):
    info = path.lstat()
    result = {'mode': stat.S_IMODE(info.st_mode)}
    if stat.S_ISLNK(info.st_mode):
        result.update(kind='symlink', target=os.readlink(path))
    elif stat.S_ISREG(info.st_mode):
        result.update(kind='file', sha256=digest(path))
    elif stat.S_ISDIR(info.st_mode):
        result['kind'] = 'directory'
    else:
        raise ValueError(f'Unsupported staged object: {path}')
    return result


def inventory(root):
    return {str(path.relative_to(root)): entry(path)
            for path in sorted(root.rglob('*'))}


def staged_directory_errors(files):
    # The CLI already owns pam.d. Check the package's copy without adding
    # this shared directory to the transaction's sudo-owned directories.
    for name, mode in {'etc/pam.d': 0o755, **SYSTEM_DIRECTORIES}.items():
        if files.get(name) != {'kind': 'directory', 'mode': mode}:
            yield f'Expected staged directory /{name} with mode {mode:04o}'
    if any(name.startswith('etc/sudoers.d/') for name in files):
        yield 'Expected empty staged directory /etc/sudoers.d'
    for name in files:
        if name.startswith(('var/db/sudo/', 'var/run/sudo/')) and name not in SYSTEM_DIRECTORIES:
            yield 'Unexpected staged state: /' + name


def resolve_in_root(root, name, *, aliases=None):
    """Resolve one tree component by component, never host absolute symlinks."""
    if not name.startswith('/'):
        raise ValueError(f'Guest dependency is not absolute: {name}')
    pending = name.split('/')[1:]
    resolved = []
    links = 0
    while pending:
        part = pending.pop(0)
        if part in ('', '.'):
            continue
        if part == '..':
            if not resolved:
                raise ValueError(f'Guest path escapes its root: {name}')
            resolved.pop()
            continue
        relative = PurePosixPath(*resolved, part)
        path = root / relative
        if not os.path.lexists(path):
            raise FileNotFoundError(f'Missing guest dependency: /{relative}')
        if path.is_symlink():
            links += 1
            if links > 40:
                raise ValueError(f'Guest symlink loop: {name}')
            target = os.readlink(path)
            if aliases is not None:
                aliases['/' + str(relative)] = target
            if target.startswith('/'):
                resolved = []
            pending = target.split('/') + pending
        else:
            if pending and not path.is_dir():
                raise ValueError(f'Non-directory in guest path: {name}')
            resolved.append(part)
    if not resolved or not path.is_file():
        raise ValueError(f'Guest dependency is not a regular file: {name}')
    return path, '/' + '/'.join(resolved)


def virtual_file(roots, name):
    """Prefer complete staged files, then resolve within the installed guest."""
    for label, root in roots:
        try:
            path, resolved = resolve_in_root(root, name)
            return label, path, resolved
        except FileNotFoundError:
            if len(roots) == 1:
                # Keep the missing symlink target for runtime-only diagnostics.
                raise
            pass
    raise FileNotFoundError(f'Missing guest dependency: {name}')


def x86_64_slice(data, path):
    """Select a bounded, unambiguous slice from public Mach-O fat metadata."""
    if data[:4] not in FAT_FORMATS:
        return data
    if len(data) < 8:
        raise ValueError(f'Truncated universal Mach-O header: {path}')
    endian, wide = FAT_FORMATS[data[:4]]
    count = struct.unpack_from(endian + 'I', data, 4)[0]
    row_size = 32 if wide else 20
    table_end = 8 + count * row_size
    if not 1 <= count <= 128 or table_end > len(data):
        raise ValueError(f'Invalid universal Mach-O architecture table: {path}')
    slices, matches = [], []
    for index in range(count):
        values = struct.unpack_from(endian + ('IIQQII' if wide else 'IIIII'),
                                    data, 8 + index * row_size)
        cpu, subtype, offset, size, alignment = values[:5]
        if (wide and values[5] != 0) or not 0 <= alignment < (64 if wide else 32):
            raise ValueError(f'Invalid universal Mach-O architecture metadata: {path}')
        if (size == 0 or offset < table_end or offset > len(data) or
                size > len(data) - offset or offset % (1 << alignment)):
            raise ValueError(f'Invalid universal Mach-O slice bounds/alignment: {path}')
        slices.append((offset, offset + size))
        if cpu == 0x01000007:
            matches.append((offset, size, subtype))
    ordered = sorted(slices)
    if any(previous[1] > following[0] for previous, following in zip(ordered, ordered[1:])):
        raise ValueError(f'Overlapping universal Mach-O slices: {path}')
    if len(matches) != 1:
        raise ValueError(f'Expected exactly one x86_64 Mach-O slice: {path}')
    offset, size, subtype = matches[0]
    selected = data[offset:offset + size]
    if (len(selected) < 32 or selected[:4] != b'\xcf\xfa\xed\xfe' or
            struct.unpack_from('<II', selected, 4) != (0x01000007, subtype)):
        raise ValueError(f'Universal Mach-O slice disagrees with its architecture table: {path}')
    return selected


def linked_images(path):
    """Read x86_64 load commands from a thin or universal public Mach-O image."""
    return image_metadata(path.read_bytes(), path)['loads']


def image_metadata(contents, path):
    """Read image type, install name, dynamic linker and dylib load commands."""
    data = x86_64_slice(contents, path)
    if len(data) < 32 or data[:4] != b'\xcf\xfa\xed\xfe':
        raise ValueError(f'Expected a thin x86_64 Mach-O image: {path}')
    header = struct.unpack_from('<8I', data)
    end = 32 + header[5]
    if header[1] != 0x01000007 or end > len(data):
        raise ValueError(f'Invalid Mach-O header: {path}')
    offset = 32
    dependencies = []
    install_name = None
    linker = {}
    for unused in range(header[4]):
        if offset + 8 > end:
            raise ValueError(f'Truncated Mach-O load command: {path}')
        command, size = struct.unpack_from('<II', data, offset)
        if size < 8 or size % 4 or offset + size > end:
            raise ValueError(f'Invalid Mach-O load command size: {path}')
        is_linker = command in (LC_LOAD_DYLINKER, LC_ID_DYLINKER)
        if is_linker or command in DYLIB_COMMANDS or command == 0xD:  # LC_ID_DYLIB
            minimum = 12 if is_linker else 24
            if size < minimum:
                raise ValueError(f'Truncated Mach-O name command: {path}')
            start = struct.unpack_from('<I', data, offset + 8)[0]
            if not minimum <= start < size:
                raise ValueError(f'Invalid Mach-O name offset: {path}')
            raw = data[offset + start:offset + size]
            if b'\0' not in raw:
                raise ValueError(f'Unterminated Mach-O name: {path}')
            name = raw.split(b'\0', 1)[0].decode('utf-8')
            if not name:
                raise ValueError(f'Empty Mach-O name: {path}')
            if is_linker:
                if command in linker:
                    raise ValueError(f'Duplicate dynamic linker command: {path}')
                linker[command] = name
            elif command == 0xD:
                if install_name is not None:
                    raise ValueError(f'Duplicate Mach-O dylib identity: {path}')
                install_name = name
            else:
                dependencies.append(name)
        offset += size
    if offset != end:
        raise ValueError(f'Mach-O load-command count differs from size: {path}')
    return {'filetype': header[3], 'install_name': install_name, 'loads': dependencies,
            'dylinker': linker.get(LC_LOAD_DYLINKER), 'dylinker_id': linker.get(LC_ID_DYLINKER)}


def runtime_image(contents, name):
    """Match the pinned dynamic executables and their loader in the guest namespace."""
    info = image_metadata(contents, name)
    executable = info['filetype'] == 2  # MH_EXECUTE
    loader = info['filetype'] == 7  # MH_DYLINKER
    if loader != (name == DYLD) or (name.startswith(('/usr/bin/', '/usr/sbin/')) and not executable):
        raise ValueError(f'Unexpected guest image type: {name}')
    if (info['dylinker'] != (DYLD if executable else None) or
            info['dylinker_id'] != (DYLD if loader else None)):
        raise ValueError(f'Unexpected dynamic linker command: {name}')
    return info


def inspect(stage, runtime, build, services):
    files = inventory(stage)
    blockers = []
    receipt = {'format': 1, 'kind': 'sudo-system-delivery', 'guest_execution': False,
               'replacement_qualified': False, 'files': files,
               'pam_services': {}, 'blockers': blockers}
    configuration = json.loads((build / 'build-configuration.json').read_text())
    if configuration.get('format') != 1 or configuration.get('layout') != 'system':
        raise ValueError('Delivery requires the separate system-layout build')
    for key, filename in (('inputs_sha256', 'input-manifest.json'),
                          ('config_sha256', 'config.h'),
                          ('signing_sha256', 'signing-manifest.json'),
                          ('pam_policy_sha256', 'pam-policy.json')):
        if configuration.get(key) != digest(build / filename):
            raise ValueError(f'Build receipt no longer matches {filename}')
    receipt['build_configuration'] = configuration
    inputs = json.loads((build / 'input-manifest.json').read_text())
    receipt['source_cohort'] = {key: inputs[key] for key in ('darling', 'sudo')}
    for name, expected in inputs['runtime']['files'].items():
        if name.startswith('libexec/darling/'):
            path, unused = resolve_in_root(runtime, '/' + name[len('libexec/darling/'):])
            if digest(path) != expected:
                raise ValueError(f'Guest runtime differs from the input receipt: {name}')
    config = (build / 'config.h').read_text()
    if '#define HAVE_PAM 1' not in config or '#define NO_PAM_SESSION 1' in config:
        blockers.append('Build must enable real PAM authentication and sessions')
    try:
        receipt['production_pam'] = pam_policy.verify_policy(stage, build / 'config.h',
                                                           build / 'pam-policy.json')
    except (OSError, ValueError) as error:
        blockers.append(str(error))
    # The selected build services cannot be omitted through the CLI. Additional
    # administrator policy services still need their own inspected closure.
    configured = pam_policy.configured_services(build / 'config.h') if not blockers else []
    services = sorted(set(services) | set(configured))
    for name in REQUIRED_FILES:
        if files.get(name, {}).get('kind') != 'file':
            blockers.append(f'Missing system-layout regular file: /{name}')
    # Signing covers image bytes, not the modes or literal link targets
    # declared by darling_runtime_file_metadata.cmake.
    expected_modes = {'usr/bin/sudo': 0o4755, 'etc/sudoers': 0o440, **ORDINARY_TOOL_MODES}
    for name in files:
        if name.rpartition('/')[0] == 'usr/libexec/sudo' and name.endswith(('.so', '.la')):
            expected_modes.setdefault(name, 0o644)
    for name, expected_mode in expected_modes.items():
        if name in files and files[name]['mode'] != expected_mode:
            blockers.append(f'Unexpected staged mode for /{name}: {files[name]["mode"]:o}')
    for name, target in (('usr/bin/sudoedit', 'sudo'),
                         UTILITY_LINK,
                         ('usr/share/man/man8/sudoedit.8', 'sudo.8')):
        source = str(PurePosixPath(name).with_name(target))
        if name not in files and source not in files:
            continue
        if (files.get(source, {}).get('kind') != 'file' or
                files.get(name) != {'kind': 'symlink', 'mode': 0o777, 'target': target}):
            blockers.append(f'Unexpected staged link for /{name}')
    blockers.extend(staged_directory_errors(files))
    # Only the fresh system stage must match the build. Never compare a
    # pre-existing administrator configuration with the distribution files.
    for name, key, mode in (('etc/sudo.conf', 'sudo_configuration', 0o644),
                            ('etc/sudoers', 'sudoers', 0o440)):
        staged = files.get(name, {})
        if (staged.get('kind') != 'file' or staged.get('mode') != mode or
                configuration.get(key) != {'path': '/' + name, 'mode': mode, 'sha256': staged.get('sha256')} or
                (name == 'etc/sudoers' and files.get('etc/sudoers.dist') != staged)):
            blockers.append(f'Staged /{name} differs from its build receipt')
    for name in ('etc/sudo.conf', 'etc/sudoers'):
        if name in files and files[name]['mode'] & 0o022:
            blockers.append(f'Group/other writable configuration: /{name}')
    if any(name.startswith('opt/sudo-upstream/') for name in files):
        blockers.append('System stage contains isolated-layout paths')

    signed = json.loads((build / 'signing-manifest.json').read_text())
    images = signed.get('images', [])
    if not images:
        raise ValueError('No signed images in the build receipt')
    pending = []
    for image in images:
        name = image['path']
        if files.get(name, {}).get('sha256') != image['sha256']:
            raise ValueError(f'Staged signed image differs from its build: {name}')
        pending.append('/' + name)
    signed_paths = {image['path'] for image in images}
    missing = set(REQUIRED_IMAGES) - signed_paths
    if missing:
        raise ValueError('Signing receipt lacks required images: ' + ', '.join(sorted(missing)))
    staged_images = set()
    for name, value in files.items():
        if value['kind'] == 'file':
            with (stage / name).open('rb') as stream:
                if stream.read(4) in MACHO_MAGICS:
                    staged_images.add(name)
    if staged_images != signed_paths:
        raise ValueError('Staged Mach-O image set differs from the signing receipt')

    roots = [('stage', stage), ('runtime', runtime)]
    for service in services:
        if not service or PurePosixPath(service).name != service or service in ('.', '..'):
            raise ValueError('PAM service names must be single path components')
        name = '/etc/pam.d/' + service
        try:
            label, path, resolved = virtual_file(roots, name)
            if entry(path)['mode'] & 0o022:
                blockers.append(f'Group/other writable PAM service: {name}')
            receipt['pam_services'][name] = {'source': label, 'path': resolved, 'sha256': digest(path)}
            # A complete service policy is supplied/reviewed separately. Inspect
            # ordinary OpenPAM lines; unsupported forms fail closed for review.
            kinds = set()
            for line in path.read_text().splitlines():
                fields = line.split('#', 1)[0].split()
                if not fields:
                    continue
                if len(fields) < 3 or fields[0] not in ('auth', 'account', 'password', 'session'):
                    raise ValueError(f'Unsupported PAM service entry in {name}')
                kind, control, module = fields[:3]
                if control not in ('required', 'requisite', 'sufficient', 'optional', 'binding'):
                    raise ValueError(f'PAM include/extended control needs an explicit reviewed closure: {name}')
                kinds.add(kind)
                if module.startswith('/'):
                    pending.append(module)
                else:
                    candidates = ['/usr/lib/pam/' + module, '/usr/lib/pam/' + module + '.2']
                    chosen = None
                    for candidate in candidates:
                        try:
                            virtual_file(roots, candidate)
                            chosen = candidate
                            break
                        except FileNotFoundError:
                            pass
                    if chosen is None:
                        raise ValueError(f'Missing PAM module: {module}')
                    pending.append(chosen)
            if not {'auth', 'account', 'session'}.issubset(kinds):
                blockers.append(f'PAM service lacks auth/account/session entries: {name}')
        except (OSError, ValueError) as error:
            blockers.append(str(error))

    receipt['dependencies'] = inspect_dependencies(roots, pending, blockers)
    startup = inspect_startup(runtime)
    receipt['startup_dependencies'] = startup['dependencies']
    receipt['shellspawn_plist'] = startup['shellspawn_plist']
    blockers.extend('Guest startup: ' + reason for reason in startup['blockers'])
    return receipt


def package_vm_inputs(macho, vm_build, prefix, output, images, loader_hash):
    """Use the managed VM loader layout without modifying installed files."""
    api = macho.contract
    built = vm_build / 'src/startup/mldr/mldr'
    tree = output / 'runtime'
    loader = tree / api.MLDR
    # Check the original before the native packager inspects its dependencies.
    if (prefix.name != 'usr' or built.resolve(strict=True) != built or
            api.reference(api.read_regular(built))['sha256'] != loader_hash):
        raise ValueError('VM build loader differs from the installed CLI')
    for name, raw in images.items():
        signature, _ = macho.macho_sections(x86_64_slice(raw, name))
        if signature is None:
            raise ValueError('Missing program signature: ' + name)
    tool = shutil.which('patchelf', path=macho.ENVIRONMENT['PATH'])
    if not tool:
        raise ValueError('VM runtime packaging requires patchelf')
    loader.chmod(0o755)  # patchelf writes only this private copy.
    try:
        with (output / 'packaging.log').open('x') as log, contextlib.redirect_stdout(log):
            native, stages, _ = macho.package_loader(vm_build, prefix.parent, tree, output,
                                                      tool, macho.Commands(output))
    finally:
        loader.chmod(0o555)
    if stages['built']['sha256'] != loader_hash:
        raise ValueError('VM build loader changed during packaging')
    # Only inert bytes cross this boundary. Never copy owner or set-ID bits.
    programs = {}
    for name, raw in images.items():
        path = output / 'images' / api.relative_name(name[1:])
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        programs[name] = macho.write_raw(path, raw, api.MAX_FILE)
        path.chmod(0o444)
    return {'images': programs, 'mldr_stages': stages,
            'native_runtime': macho.write(output / 'native-runtime.json', native),
            'guest_execution': False, 'replacement_qualified': False}


def package_runtime(stage, runtime, build, receipt, output, *, vm_build=None, include_policy_plugin=False):
    """Build an ordinary, non-activated loader tree from the inspected system stage."""
    if receipt['blockers']:
        raise ValueError('Cannot package an incomplete delivery')
    sources = [stage, runtime, build]
    if vm_build is not None:
        vm_build = vm_build.resolve(strict=True)
        sources.append(vm_build)
    if any(output.resolve().is_relative_to(root.resolve()) for root in sources):
        raise ValueError('Runtime output must be separate from the inputs')
    spec = importlib.util.spec_from_file_location(
        'delivery_macho', Path(__file__).resolve().parent / 'initial-macho/build.py')
    macho = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(macho)
    api = macho.contract
    programs = ('/usr/bin/sudo', '/usr/sbin/visudo')
    roots = [('stage', stage), ('runtime', runtime)]
    problems = []
    # A dynamically loaded bundle is a dependency root, never an executable.
    requested = programs
    if include_policy_plugin:
        modules = sorted({module for _, _, module in pam_policy.STACK})
        requested = (*programs, POLICY_PLUGIN, *modules)
    closure = inspect_dependencies(roots, requested, problems)
    if problems:
        raise ValueError(problems[0])
    inputs = api.read_regular(build / 'input-manifest.json', api.MAX_INVENTORY)
    if api.reference(inputs)['sha256'] != receipt['build_configuration']['inputs_sha256']:
        raise ValueError('Runtime input manifest changed after inspection')
    loader = '/' + api.MLDR
    loader_hash = json.loads(inputs)['runtime']['files']['libexec/darling' + loader]
    output.mkdir(mode=0o700)
    tree = output / 'runtime'
    tree.mkdir(mode=0o700)
    total = 0

    def install(name, raw, mode):
        nonlocal total
        total += len(raw)
        if total > api.MAX_RUNTIME:
            raise ValueError('Application runtime exceeds the bootstrap size limit')
        dest = api.runtime_destination(tree, name[1:])
        macho.write_raw(dest, raw, api.MAX_FILE)
        dest.chmod(mode)

    path, _ = resolve_in_root(runtime, loader)
    raw = api.read_regular(path)
    if api.reference(raw)['sha256'] != loader_hash or not path.stat().st_mode & 0o111:
        raise ValueError('Installed native loader differs from the input manifest')
    install(loader, raw, 0o555)
    images = {}
    for name, item in closure.items():
        source, path, resolved = virtual_file(roots, name)
        raw = api.read_regular(path)
        if (item != receipt['dependencies'].get(name) or source != item['source'] or
                resolved != item['path'] or api.reference(raw)['sha256'] != item['sha256']):
            raise ValueError('Inspected dependency changed: ' + name)
        if name == POLICY_PLUGIN and (source != 'stage' or resolved != name or
                receipt['files'][name[1:]]['sha256'] != item['sha256']):
            raise ValueError('Expected the signed stage policy plugin')
        if name in programs:
            if source != 'stage' or resolved != name or receipt['files'][name[1:]]['sha256'] != item['sha256']:
                raise ValueError('Expected the signed stage program: ' + name)
            images[name] = raw
        else:
            install(name, raw, 0o444)
    prefix = runtime.parent.parent
    if runtime != prefix / 'libexec/darling':
        raise ValueError('Runtime packaging requires the installed libexec/darling tree')
    if vm_build is not None:
        vm = package_vm_inputs(macho, vm_build, prefix, output, images, loader_hash)
    tree.chmod(0o755)
    manifest = api.tree_manifest(tree)
    macho.check_returning_libraries(tree, manifest, *(images[name] for name in programs),
                                    select_slice=x86_64_slice)
    # Keep the real install records and inert config outside the loader tree.
    expected = receipt['build_configuration']['sudo_configuration']
    config, resolved = resolve_in_root(stage, expected['path'])
    if resolved != expected['path'] or stat.S_IMODE(config.lstat().st_mode) != expected['mode']:
        raise ValueError('Staged configuration path or mode changed after inspection')
    sample = api.read_regular(config, 8192)
    if api.reference(sample)['sha256'] != expected['sha256']:
        raise ValueError('Staged configuration changed after inspection')
    records = macho.installed_records(prefix, manifest, sample)
    records['runtime_manifest'] = api.reference(api.encoded(manifest))
    example = output / api.CONFIG_EXAMPLE
    example.parent.mkdir()
    macho.write_raw(example, sample, 8192)
    example.chmod(0o444)
    # The loader tree contains inert copies. Recheck the source inventory before
    # writing receipts so that identical bytes cannot mask a changed installation.
    current = inventory(stage)
    inspected = receipt['files']
    for name in sorted(current.keys() | inspected.keys()):
        if current.get(name) != inspected.get(name):
            raise ValueError('Stage changed after inspection: /' + name)
    record_path = output / 'installed-records.json'
    macho.write(record_path, records)
    api.installed_inputs(json.loads(api.read_regular(record_path, api.MAX_RECEIPT)), manifest, tree, example)
    if vm_build is not None:
        vm['installed_records'] = api.reference(api.read_regular(record_path, api.MAX_RECEIPT))
        vm['runtime_manifest'] = records['runtime_manifest']
        macho.write(output / 'vm-inputs.json', vm)
    macho.write(output / 'runtime-manifest.json', manifest)


def inspect_startup(runtime):
    """Inspect the pre-install commands without consulting any staged files."""
    blockers = []
    dependencies = inspect_dependencies([('runtime', runtime)], STARTUP_LIBRARIES, blockers)
    service = None
    try:
        path, resolved = resolve_in_root(runtime, SHELLSPAWN_PLIST)
        checksum = digest(path)
        check_shellspawn_plist(checksum)
        service = {'path': resolved, 'sha256': checksum}
    except (OSError, ValueError) as error:
        blockers.append(f'{SHELLSPAWN_PLIST}: {error}')
    return {'format': 1, 'kind': 'sudo-guest-startup-inputs', 'guest_execution': False,
            'shellspawn_plist': service,
            'replacement_qualified': False, 'dependencies': dependencies, 'blockers': blockers}


def copied_runtime_inputs(receipt):
    """Collect the installed inputs shared by host and stopped VM checks."""
    expected = {}
    blockers = receipt['blockers']
    for group in ('dependencies', 'startup_dependencies'):
        for name, item in receipt.get(group, {}).items():
            if item['source'] == 'runtime':
                if name in expected and expected[name] != item:
                    blockers.append('Inconsistent installed dependency: ' + name)
                expected[name] = item
    if receipt['shellspawn_plist']:
        expected[SHELLSPAWN_PLIST] = receipt['shellspawn_plist']
    return expected


def copied_runtime_manifest(receipt, installed):
    """Describe the resolved runtime for the ordinary VM, which has no Python."""
    expected = copied_runtime_inputs(receipt)
    if receipt['blockers'] or not receipt['shellspawn_plist'] or not set(STARTUP_LIBRARIES) <= expected.keys():
        raise ValueError('Incomplete copied runtime inventory')
    aliases, files = {}, {}
    for name, item in sorted(expected.items()):
        path, resolved = resolve_in_root(installed, name, aliases=aliases)
        mode = stat.S_IMODE(path.stat().st_mode)
        if resolved != item['path'] or digest(path) != item['sha256']:
            raise ValueError('Installed runtime changed: ' + name)
        if mode & 0o6000 or (name in STARTUP_LIBRARIES and not mode & 0o111):
            raise ValueError('Unexpected ordinary runtime mode: ' + name)
        files[resolved] = (format(mode, 'o'), item['sha256'])
    # Check every ancestor before inspecting a child. Absolute links must
    # remain guest-relative, so compare literal targets without following.
    dirs = {str(parent) for name in (*files, *aliases)
            for parent in PurePosixPath(name).parents if str(parent) != '/'}
    rows = [('dir', path, '-', '-') for path in sorted(dirs)]
    rows.extend(('link', path, target, '-') for path, target in sorted(aliases.items()))
    rows.extend(('file', path, *entry) for path, entry in sorted(files.items()))
    if any(not field.isprintable() for row in rows for field in row):
        raise ValueError('Invalid copied runtime field')
    return ''.join('\t'.join(row) + '\n' for row in rows)


def check_copied_runtime(receipt, root, installed):
    """Compare a stopped NonRoot prefix against the installed runtime inputs."""
    expected = copied_runtime_inputs(receipt)
    blockers = receipt['blockers']

    # Different directories, matching bytes and even different guest paths
    # can still refer to one file. Allow aliases within each tree.
    installed_files = set()
    for name in sorted(expected):
        try:
            path, _ = resolve_in_root(installed, name)
            info = path.stat()
            installed_files.add((info.st_dev, info.st_ino))
        except (OSError, ValueError) as error:
            blockers.append(f'Installed runtime {name}: {error}')

    observed = receipt['copied_runtime'] = {}
    for name, item in sorted(expected.items()):
        try:
            path, resolved = resolve_in_root(root, name)
            info = path.stat()
            if (info.st_dev, info.st_ino) in installed_files:
                blockers.append('Copied runtime shares an installed file: ' + name)
            checksum = digest(path)
            observed[name] = {'path': resolved, 'sha256': checksum}
            if resolved != item['path']:
                blockers.append('Copied runtime target differs: ' + name)
            if checksum != item['sha256']:
                blockers.append('Copied runtime bytes differ: ' + name)
            if name in STARTUP_LIBRARIES and not info.st_mode & 0o111:
                blockers.append('Copied command has no execute bits: ' + name)
        except (OSError, ValueError) as error:
            blockers.append(f'Copied runtime {name}: {error}')


def check_guest_identity(name, info):
    """Check the requested guest path, including when it resolves through a link."""
    kind = 2 if name in STARTUP_LIBRARIES else 7 if name == DYLD else 6
    if info['filetype'] != kind or info['install_name'] != (name if kind == 6 else None):
        raise ValueError('Unexpected guest image type or install name: ' + name)


def check_startup_loads(name, loads):
    if not set(loads).issuperset(STARTUP_LIBRARIES.get(name, ())):
        raise ValueError('Guest command lacks a required library load: ' + name)


def inspect_dependencies(roots, names, blockers):
    pending = list(names)
    records = {}
    seen = set()
    while pending:
        name = pending.pop(0)
        if name in seen:
            continue
        seen.add(name)
        if len(seen) > 4096:
            raise ValueError('Dependency closure exceeds the inspection bound')
        try:
            label, path, resolved = virtual_file(roots, name)
            info = runtime_image(path.read_bytes(), name)
            # sudo loads its policy dynamically, outside the executable's load commands.
            if name == POLICY_PLUGIN and (info['filetype'] != 8 or '/usr/lib/libpam.2.dylib' not in info['loads']):
                raise ValueError('Expected a PAM-linked sudoers bundle: ' + name)
            if name in PLUGIN_BUNDLES and (info['filetype'] != 8 or info['install_name'] is not None):
                raise ValueError('Expected a sudo plugin bundle: ' + name)
            if name in GUEST_LIBRARIES or name in STARTUP_LIBRARIES or name in (DYLD, UTILITY_LIBRARY, *PLUGIN_DYLIBS):
                check_guest_identity(name, info)
            if name in STARTUP_LIBRARIES:
                if not path.stat().st_mode & 0o111:
                    raise ValueError(f'Guest command has no execute bits: {name}')
                check_startup_loads(name, info['loads'])
            dependencies = info['loads']
            records[name] = {'source': label, 'path': resolved, 'sha256': digest(path),
                             'loads': dependencies}
            if info['dylinker']:
                records[name]['dylinker'] = info['dylinker']
                pending.append(info['dylinker'])
            if info['dylinker_id']:
                records[name]['dylinker_id'] = info['dylinker_id']
            for dependency in dependencies:
                if dependency.startswith('@loader_path/'):
                    dependency = posixpath.normpath(posixpath.dirname(resolved) + '/' + dependency[13:])
                elif dependency.startswith('@'):
                    raise ValueError(f'Unresolved contextual dependency {dependency} in {name}')
                pending.append(dependency)
        except (OSError, ValueError, UnicodeError) as error:
            blockers.append(f'{name}: {error}' if name in STARTUP_LIBRARIES else str(error))
    return records


def cli_path(name):
    path = PurePosixPath(name)
    if (not name or path.is_absolute() or '..' in path.parts or str(path) != name or
            any(char in name for char in '\n\r\0"')):
        raise ValueError('Unsupported package payload path: ' + name)
    if path.parts[0] in ('etc', 'var'):
        return str(PurePosixPath('private') / path)
    if path.parts[0] == 'usr':
        return name
    raise ValueError('Unexpected top-level path in the system sudo stage: ' + name)


def target_path(root, name):
    path = root
    parts = PurePosixPath(name).parts
    for index, part in enumerate(parts):
        path /= part
        if index < len(parts) - 1 and os.path.lexists(path) and (path.is_symlink() or not path.is_dir()):
            raise ValueError('Package staging has an aliased or non-directory parent: ' + name)
    return path


def cli_layout(target):
    # Accept the CLI's literal pair only. Never follow a destination link
    # when placing files, taking backups or restoring the physical names.
    if not any((target / name).is_symlink() for name in ('etc', 'var')):
        return False
    for name in ('etc', 'var'):
        physical = cli_path(name)
        alias = target / name
        directory = target_path(target, physical)
        if (not alias.is_symlink() or os.readlink(alias) != physical or
                directory.is_symlink() or not directory.is_dir()):
            raise ValueError(f'Invalid guest directory alias or target: {name}')
    return True


def copy_object(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    if os.path.lexists(target):
        if target.is_dir() and not target.is_symlink():
            raise ValueError(f'Refusing to replace a directory with a file: {target}')
        target.unlink()
    if source.is_symlink():
        target.symlink_to(os.readlink(source))
    else:
        shutil.copy2(source, target)


def apply_files(stage, target, backup):
    """Test helper: apply exact stage bytes; preserve every existing /etc file."""
    changed = {}
    directories = {}
    cli = cli_layout(target)
    for guest, value in inventory(stage).items():
        name = cli_path(guest) if cli else guest
        destination = target_path(target, name)
        if value['kind'] == 'directory':
            if not os.path.lexists(destination):
                destination.mkdir()
                destination.chmod(value['mode'])
                directories[name] = value
            elif not destination.is_dir() or destination.is_symlink():
                raise ValueError(f'Conflicting destination directory: {name}')
            continue
        if guest.startswith('etc/') and os.path.lexists(destination):
            continue
        existed = os.path.lexists(destination)
        if existed:
            copy_object(destination, backup / name)
        copy_object(stage / guest, destination)
        changed[name] = {'existed': existed, 'installed': entry(destination)}
    return {'files': changed, 'directories': directories, 'cli': cli}


def rollback_files(target, backup, change):
    # Check the whole set before altering anything; preserve intervening edits.
    if cli_layout(target) != change['cli']:
        raise ValueError('Rollback refused because the guest layout changed')
    for name, expected in change['directories'].items():
        path = target_path(target, name)
        if not os.path.lexists(path) or entry(path) != expected:
            raise ValueError(f'Rollback refused because an installed directory changed: {name}')
    for name, value in change['files'].items():
        path = target_path(target, name)
        if not os.path.lexists(path) or entry(path) != value['installed']:
            raise ValueError(f'Rollback refused because an installed object changed: {name}')
    for name, value in change['files'].items():
        if value['existed']:
            copy_object(backup / name, target / name)
        else:
            (target / name).unlink()
    for name in sorted(change['directories'], key=lambda item: len(PurePosixPath(item).parts), reverse=True):
        (target / name).rmdir()


def rehearse(stage):
    results = []
    for scenario in ('fresh', 'existing'):
        with tempfile.TemporaryDirectory(prefix='sudo-delivery-') as temporary:
            root = Path(temporary)
            target, backup = root / 'guest', root / 'backup'
            target.mkdir()
            backup.mkdir()
            cli = scenario == 'existing'
            if cli:
                for name in ('etc', 'var'):
                    physical = cli_path(name)
                    (target / physical).mkdir(parents=True)
                    (target / name).symlink_to(physical)
                for name in ('usr/bin/sudo', 'etc/sudoers', 'etc/sudo.conf', 'etc/pam.d/sudo',
                             'var/db/sudo/preserved-state', 'home/fixture/unrelated'):
                    path = target / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text('pre-existing fixture: ' + name + '\n')
            before = inventory(target)
            change = apply_files(stage, target, backup)
            for name, value in inventory(stage).items():
                physical = cli_path(name) if cli else name
                if physical in before and (value['kind'] == 'directory' or name.startswith('etc/')):
                    continue
                if entry(target / physical) != value:
                    raise ValueError(f'Installed bytes or mode changed: {name}')
            for name, value in before.items():
                if name != 'usr/bin/sudo' and entry(target / name) != value:
                    raise ValueError(f'Existing configuration/state changed: {name}')
            rollback_files(target, backup, change)
            if inventory(target) != before:
                raise ValueError(f'{scenario} rollback did not restore the original tree')
            results.append({'scenario': scenario, 'files_rehearsed': len(change['files']),
                            'configuration_preserved': True, 'rollback_matches': True})
    return {'format': 1, 'kind': 'sudo-delivery-file-rehearsal', 'guest_execution': False,
            'replacement_qualified': False, 'scenarios': results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('inspect', 'inspect-startup', 'rehearse-files'))
    parser.add_argument('--stage', type=Path)
    parser.add_argument('--runtime-root', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--copied-runtime-root', type=Path,
                      help='also check installed inputs in a stopped NonRoot prefix')
    parser.add_argument('--build', type=Path)
    parser.add_argument('--pam-service', action='append', default=[])
    mode.add_argument('--package-runtime', type=Path,
                      help='package verified program dependencies in a new private directory')
    parser.add_argument('--include-policy-plugin', action='store_true',
                        help='include the signed sudoers bundle and its dependencies in the ordinary runtime')
    parser.add_argument('--vm-build', type=Path,
                        help='prepare a VM copy using the matching trusted CLI build directory')
    args = parser.parse_args()
    if args.include_policy_plugin and not args.package_runtime:
        parser.error('--include-policy-plugin requires --package-runtime')
    if args.vm_build and not args.package_runtime:
        parser.error('--vm-build requires --package-runtime')
    if args.package_runtime and args.command != 'inspect':
        parser.error('--package-runtime requires a system delivery inspection')
    if args.copied_runtime_root:
        if args.command == 'rehearse-files' or not args.runtime_root or not args.copied_runtime_root.is_dir():
            parser.error('--copied-runtime-root requires an inspection and an existing prefix directory')
        installed, copied = args.runtime_root.resolve(), args.copied_runtime_root.resolve()
        if installed == copied or installed in copied.parents or copied in installed.parents:
            parser.error('the installed and copied runtime roots must be separate')
    if args.command == 'inspect-startup':
        if not args.runtime_root or not args.runtime_root.is_dir():
            parser.error('inspect-startup requires an existing --runtime-root')
        if args.stage or args.build or args.pam_service:
            parser.error('inspect-startup accepts only runtime roots')
        receipt = inspect_startup(args.runtime_root.resolve())
    elif not args.stage or not args.stage.is_dir():
        parser.error('--stage must be an existing stage directory')
    elif args.command == 'inspect':
        if args.build is None or args.runtime_root is None:
            parser.error('inspect requires --build and --runtime-root')
        receipt = inspect(args.stage.resolve(), args.runtime_root.resolve(), args.build.resolve(),
                          args.pam_service or ['sudo'])
    else:
        receipt = rehearse(args.stage.resolve())
    if args.copied_runtime_root:
        check_copied_runtime(receipt, copied, installed)
    if args.package_runtime and not receipt['blockers']:
        try:
            package_runtime(args.stage.resolve(), args.runtime_root.resolve(), args.build.resolve(),
                            receipt, args.package_runtime, vm_build=args.vm_build,
                            include_policy_plugin=args.include_policy_plugin)
        except (OSError, ValueError, KeyError, TypeError, struct.error, RuntimeError, subprocess.SubprocessError) as error:
            receipt['blockers'].append(f'Runtime packaging failed: {error}')
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return int(bool(receipt.get('blockers')))


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, struct.error) as error:
        sys.exit(str(error))
