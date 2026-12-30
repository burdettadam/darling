#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Publish an explicit, installer-owned Composefs startup selection.

The production CLI requires native root and protected installation inputs.
It creates selection.json once, beside repo/generation/mount, never inside
the independent generation publisher's store. It does not activate a guest.
"""

from contextlib import ExitStack
import argparse
import errno
import fcntl
import importlib.util
import os
from pathlib import Path
import secrets
import stat
import struct
import sys


HERE = Path(__file__).resolve()
PUBLISHER = HERE.with_name('publish-image-generation.py')
SPEC = importlib.util.spec_from_file_location('darling_selection_contract', PUBLISHER)
contract = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(contract)

SELECTION_NAME = 'selection.json'
SELECTION_KIND = 'darling-composefs-startup-selection'
DEVELOPMENT_KIND = 'darling-development-composefs-selection'
MAX_SELECTION = 4096
MAX_HELPER = 128 * 1024 * 1024
# Public Linux x86-64 UAPI: _IOWR('f', 134, struct fsverity_digest).
MEASURE_VERITY = 0xc0046686


class SelectionError(ValueError):
    def __init__(self, message, receipt):
        super().__init__(message)
        self.receipt = receipt


def _reporting(guest_device, guest_stat_source, guest_stat_flags, guest_stat_generation):
    contract.require(type(guest_device) is int and 0 < guest_device <= 2147483647,
                     'guest_device must be an explicit positive signed 32-bit value')
    contract.require(guest_stat_source == 'backing-observation',
                     'guest_stat_source must explicitly select backing-observation')
    for name, value in (('guest_stat_flags', guest_stat_flags), ('guest_stat_generation', guest_stat_generation)):
        contract.require(type(value) is int and 0 <= value <= 4294967295,
                         name + ' must be an explicit uint32 reporting value')
    return dict(guest_device=guest_device, guest_stat_source=guest_stat_source,
                guest_stat_flags=guest_stat_flags, guest_stat_generation=guest_stat_generation)


def authored(generation_id, manifest_sha256, image_fsverity_sha256, volume_id,
             helper_sha256, launcher_uid, launcher_gid, *, guest_device=None,
             guest_stat_source=None, guest_stat_flags=None, guest_stat_generation=None):
    """Validate explicit choices; native metadata supplies none of these values."""
    contract.require(isinstance(generation_id, str) and contract.ID.fullmatch(generation_id),
                     'generation_id must be 32 lowercase hexadecimal digits')
    for name, value in (('manifest_sha256', manifest_sha256),
                        ('image_fsverity_sha256', image_fsverity_sha256),
                        ('helper_sha256', helper_sha256), ('volume_id', volume_id)):
        pattern = contract.ID if name == 'volume_id' else contract.HEX
        contract.require(isinstance(value, str) and pattern.fullmatch(value) and int(value, 16) != 0,
                         name + ' must be nonzero canonical lowercase hexadecimal')
    for name, value in (('launcher_uid', launcher_uid), ('launcher_gid', launcher_gid)):
        contract.require(type(value) is int and 0 < value < 4294967295,
                         name + ' must be a nonzero native ID, excluding the sentinel')
    selected = {'format': 1, 'kind': SELECTION_KIND, 'generation_id': generation_id,
                'manifest_sha256': manifest_sha256, 'image_fsverity_sha256': image_fsverity_sha256,
                'volume_id': volume_id, 'helper_sha256': helper_sha256,
                'launcher_uid': launcher_uid, 'launcher_gid': launcher_gid, 'guest_activation': False}
    reporting = (guest_device, guest_stat_source, guest_stat_flags, guest_stat_generation)
    if any(value is not None for value in reporting):
        selected.update(format=2, **_reporting(*reporting))
    return selected


def validated_choice(value):
    contract.require(isinstance(value, dict) and type(value.get('format')) is int and
                     value['format'] in (1, 2), 'unsupported selection version')
    required = {
        'format', 'kind', 'generation_id', 'manifest_sha256', 'image_fsverity_sha256',
        'volume_id', 'helper_sha256', 'launcher_uid', 'launcher_gid', 'guest_activation'}
    reporting = ('guest_device', 'guest_stat_source', 'guest_stat_flags', 'guest_stat_generation')
    if value['format'] == 2:
        required.update(reporting)
    contract.require(set(value) == required, 'selection fields differ from the explicit installation contract')
    contract.require(value['kind'] == SELECTION_KIND and value['guest_activation'] is False,
                     'unsupported selection kind or guest activation')
    selected = authored(*(value[name] for name in (
        'generation_id', 'manifest_sha256', 'image_fsverity_sha256', 'volume_id',
        'helper_sha256', 'launcher_uid', 'launcher_gid')),
        **({name: value[name] for name in reporting} if value['format'] == 2 else {}))
    contract.require(selected['format'] == value['format'], 'format 2 requires a complete reporting policy')
    return selected


def writable_inventory(selection_bytes, manifest_bytes, *, mount, volume_id, generation,
                       guest_device, guest_stat_source, guest_stat_flags, guest_stat_generation,
                       resume=None):
    """Encode the independently pinned writable.json input without activating it.

    Supply the exact trusted selection and generation bytes. Only the empty
    declared directory is seeded. Use resume='committed' for the clean
    protected writer snapshot or supply a complete parent-first list from
    trusted storage. Neither mode accepts replacement ownership metadata.
    """
    require = contract.require
    require(isinstance(selection_bytes, bytes) and len(selection_bytes) <= MAX_SELECTION,
            'expected bounded selector bytes')
    selected = validated_choice(contract.json_input(selection_bytes))
    require(selected['format'] == 2, 'writable mounts require image reporting')
    require(isinstance(manifest_bytes, bytes) and len(manifest_bytes) <= contract.MAX_METADATA and
            contract.digest(manifest_bytes) == selected['manifest_sha256'], 'wrong generation manifest')
    manifest = contract.json_input(manifest_bytes)
    require(isinstance(manifest, dict) and type(manifest.get('format')) is int and manifest['format'] == 1 and
            manifest.get('kind') == 'darling-installed-image-generation' and
            manifest.get('generation_id') == selected['generation_id'] and
            manifest.get('native_root_protection_observed') is True and
            manifest.get('development_untrusted') is False and manifest.get('runtime_admitted') is False,
            'expected the selected native publication')
    require(isinstance(volume_id, str) and contract.ID.fullmatch(volume_id) and int(volume_id, 16) and
            volume_id != selected['volume_id'], 'expected distinct writable volume')
    require(isinstance(generation, str) and contract.HEX.fullmatch(generation) and int(generation, 16),
            'expected nonzero writable generation')
    reporting = _reporting(guest_device, guest_stat_source, guest_stat_flags, guest_stat_generation)
    require(guest_device != selected['guest_device'], 'guest devices must differ')
    parser = contract.producer()

    def check_path(path):
        require(parser.path_valid(path) and all(len(part) <= 255 for part in path.split('/')),
                'invalid inventory path')

    check_path(mount)
    covered = [row for row in manifest['entries'] if row['path'] == mount or row['path'].startswith(mount + '/')]
    require(len(covered) == 1 and covered[0]['path'] == mount and covered[0]['type'] == 'directory' and
            not int(covered[0]['mode'], 8) & 0o6000, 'mount must cover one empty declared directory')
    plan = dict(format=1, kind='darling-writable-inventory', selection_sha256=contract.digest(selection_bytes),
                mount=mount, volume_id=volume_id, generation=generation, guest_activation=False, **reporting)
    if resume is None:
        plan['seed'] = covered
    elif resume == 'committed':
        plan['resume'] = 'committed'
    else:
        require(isinstance(resume, list) and 0 < len(resume) <= contract.MAX_ENTRIES + 1 and
                resume[0] == mount, 'expected a complete bounded resume inventory')
        seen = set()
        for name in resume:
            check_path(name)
            require(name not in seen and (name == mount or name.rpartition('/')[0] in seen),
                    'duplicate or missing parent in resume inventory')
            seen.add(name)
        plan['resume'] = resume
    raw = contract.encoded(plan)
    require(len(raw) <= 32 * 1024 * 1024, 'writable inventory exceeds server bound')
    return raw


def measure_verity(descriptor):
    # The production entry first checks the shared Linux x86-64 native ABI.
    # This ioctl measures the kernel fs-verity digest, never a raw file hash.
    result = bytearray(struct.pack('<HH', 0, 32) + bytes(32))
    fcntl.ioctl(descriptor, MEASURE_VERITY, result)
    contract.require(struct.unpack_from('<HH', result) == (1, 32),
                     'the image must have a SHA-256 fs-verity digest')
    return result[4:].hex()


class InstallationInputs:
    """Pin the fixed input paths using the publisher's native protection rules."""
    def __init__(self, installation, stack, trusted, owner):
        self.root = installation
        self.stack = stack
        self.trusted = trusted
        self.owner = owner
        self.mount = contract.mount_id(installation.fd)
        self.nodes = []

    def open(self, parent, name, directory=False, limit=None):
        descriptor = self.stack.enter_context(contract.opened(
            name, contract.DIRECTORY if directory else contract.READ, parent))
        before = os.fstat(descriptor)
        contract.require((before.st_uid, before.st_gid) == self.owner and not before.st_mode & 0o022 and
                         contract.mount_id(descriptor) == self.mount,
                         'installation input must have the installer owner and protected same-mount backing')
        contract.require(stat.S_ISDIR(before.st_mode) if directory else
                         stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and not before.st_mode & 0o7000,
                         'installation input has an unsupported type, link count or special mode')
        if self.trusted:
            contract.require(contract.native_mount(descriptor)['filesystem_magic'] == 0xef53,
                             'installation input requires unmapped ext-family backing')
        if limit is not None:
            contract.require(0 < before.st_size <= limit, 'installation input exceeds its byte bound')
        self.nodes.append((parent, name, descriptor, before))
        return descriptor

    def regular_bytes(self, parent, name, limit):
        descriptor = self.open(parent, name, limit=limit)
        data = contract.read_regular(parent, name, limit, self.mount, self.owner)
        contract.same_named(parent, name, descriptor, self.nodes[-1][3])
        return descriptor, data

    def recheck(self):
        self.root.revalidate()
        root_state = os.fstat(self.root.fd)
        contract.require((root_state.st_uid, root_state.st_gid, stat.S_IMODE(root_state.st_mode)) == (*self.owner, 0o700),
                         'installation root must remain private and owned by the installer')
        for parent, name, descriptor, before in self.nodes:
            contract.same_named(parent, name, descriptor, before)
            contract.require(contract.mount_id(descriptor) == self.mount,
                             'installation input mount changed')
            if self.trusted:
                contract.require(contract.native_mount(descriptor)['filesystem_magic'] == 0xef53,
                                 'installation input protection changed')


def _publish(installation_path, choice, native, *, fault=None):
    trusted = native['kind'] == 'native-root-identity-mapped'
    owner = native['uid'], native['gid']
    receipt = {'format': 1, 'kind': 'darling-composefs-selection-result', 'status': 'failed',
               'publication_attempted': False, 'selection_published': False,
               'pending_cleanup': 'not-created', 'native_root_protection_observed': trusted,
               'development_untrusted': not trusted, 'image_fsverity_measured': False,
               'trusted_selection_qualified': False,
               **contract.FALSE_QUALIFICATIONS}

    def point(name):
        if fault is not None:
            fault(name)

    try:
        selected = validated_choice(choice)
        if not trusted:
            selected['kind'] = DEVELOPMENT_KIND
        raw = contract.encoded(selected)
        contract.require(len(raw) <= MAX_SELECTION, 'selection record exceeds its byte bound')
        with ExitStack() as stack:
            installation = stack.enter_context(contract.BoundDirectory(
                installation_path, trusted=trusted, private=True))
            fcntl.flock(installation.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            # Refuse an existing record, symlink or old pending residue without
            # deleting it. This also rejects a strict generation-store layout.
            contract.require(contract.bounded_names(installation.fd, 6) == ['code', 'generation', 'mount', 'repo'],
                             'a fresh fixed installation layout without selection or residue is required')
            inputs = InstallationInputs(installation, stack, trusted, owner)
            code = inputs.open(installation.fd, 'code', directory=True)
            generation = inputs.open(installation.fd, 'generation', directory=True)
            repository = inputs.open(installation.fd, 'repo', directory=True)
            target = inputs.open(installation.fd, 'mount', directory=True)
            contract.require(contract.bounded_names(target, 1) == [], 'mount target must be empty')
            helper, helper_bytes = inputs.regular_bytes(code, 'darling-composefs-mount', MAX_HELPER)
            contract.require(os.fstat(helper).st_mode & stat.S_IXUSR and
                             contract.digest(helper_bytes) == selected['helper_sha256'],
                             'installed executable differs from the explicitly selected helper')
            try:
                os.getxattr(helper, 'security.capability')
            except OSError as error:
                if error.errno != errno.ENODATA:
                    raise
            else:
                raise ValueError('installed helper must not have file capabilities')
            del helper_bytes
            _, manifest_bytes = inputs.regular_bytes(generation, 'generation.json', contract.MAX_METADATA)
            contract.require(contract.digest(manifest_bytes) == selected['manifest_sha256'],
                             'installed generation manifest differs from the explicit digest')
            manifest = contract.json_input(manifest_bytes)
            expected_kind = 'darling-installed-image-generation' if trusted else 'darling-development-image-generation'
            contract.require(isinstance(manifest, dict) and type(manifest.get('format')) is int and
                             manifest['format'] == 1 and manifest.get('kind') == expected_kind and
                             manifest.get('generation_id') == selected['generation_id'] and
                             manifest.get('native_root_protection_observed') is trusted and
                             manifest.get('development_untrusted') is (not trusted) and
                             manifest.get('runtime_admitted') is False,
                             'installed generation identity or publication provenance differs')
            del manifest_bytes
            inputs.regular_bytes(repository, 'meta.json', contract.MAX_MANIFEST)
            objects = inputs.open(repository, 'objects', directory=True)
            images = inputs.open(repository, 'images', directory=True)
            image_digest = selected['image_fsverity_sha256']
            prefix = inputs.open(objects, image_digest[:2], directory=True)
            image = inputs.open(prefix, image_digest[2:], limit=contract.MAX_TOTAL)
            registration = stack.enter_context(contract.opened(image_digest, contract.PIN, images))
            registration_state = os.fstat(registration)
            contract.require(stat.S_ISLNK(registration_state.st_mode) and
                             (registration_state.st_uid, registration_state.st_gid) == owner and
                             contract.mount_id(registration) == inputs.mount and
                             os.readlink('', dir_fd=registration) == '../objects/' + image_digest[:2] + '/' + image_digest[2:],
                             'registered image must name the explicitly selected repository object')

            def recheck(expected_names):
                inputs.recheck()
                contract.same_named(images, image_digest, registration, registration_state)
                contract.require(contract.bounded_names(target, 1) == [], 'mount target changed')
                contract.require(contract.bounded_names(installation.fd, 6) == sorted(expected_names),
                                 'installation membership changed')
                if trusted:
                    contract.require(measure_verity(image) == image_digest,
                                     'kernel image fs-verity digest differs from the explicit selection')
                    receipt['image_fsverity_measured'] = True

            members = ['code', 'generation', 'mount', 'repo']
            recheck(members)
            point('verified')
            pending = '.selection-pending-' + secrets.token_hex(16)
            receipt.update(pending_name=pending, selection_sha256=contract.digest(raw))
            with contract.opened(pending, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                                 installation.fd, 0o600) as owned:
                receipt['pending_cleanup'] = 'owned'
                try:
                    os.fchmod(owned, 0o600)
                    contract.write_all(owned, raw)
                    point('written')
                    os.fsync(owned)
                    point('file-synced')
                    before = os.fstat(owned)
                    point('before-publication')
                    recheck(members + [pending])
                    contract.same_named(installation.fd, pending, owned, before)
                    contract.require((before.st_uid, before.st_gid, stat.S_IMODE(before.st_mode), before.st_nlink) ==
                                     (*owner, 0o600, 1) and
                                     contract.read_regular(installation.fd, pending, MAX_SELECTION, inputs.mount, owner) == raw,
                                     'pending selection ownership or contents changed')
                    receipt.update(publication_attempted=True, selection_published=None,
                                   pending_cleanup='publication-attempted-retained')
                    contract.rename_no_replace(installation.fd, pending, SELECTION_NAME)
                    receipt.update(selection_published=True, pending_cleanup='published-retained')
                    point('published')
                    os.fsync(installation.fd)
                    point('directory-synced')
                    recheck(members + [SELECTION_NAME])
                    final = os.fstat(owned)
                    contract.require((final.st_uid, final.st_gid, stat.S_IMODE(final.st_mode), final.st_nlink, final.st_size) ==
                                     (*owner, 0o600, 1, len(raw)), 'published selection metadata changed')
                    contract.same_named(installation.fd, SELECTION_NAME, owned, final)
                    contract.require(contract.read_regular(installation.fd, SELECTION_NAME, MAX_SELECTION, inputs.mount, owner) == raw,
                                     'published selection readback differs')
                    receipt.update(status='selection-published-unadmitted' if trusted else 'development-selection-published',
                                   selection_path=str(Path(installation.path) / SELECTION_NAME))
                except BaseException:
                    if not receipt['publication_attempted']:
                        try:
                            installation.revalidate()
                            observed = os.stat(pending, dir_fd=installation.fd, follow_symlinks=False)
                            contract.require(stat.S_ISREG(observed.st_mode) and
                                             contract.identity(observed) == contract.identity(os.fstat(owned)),
                                             'pending selection no longer belongs to this writer')
                            os.unlink(pending, dir_fd=installation.fd)
                            os.fsync(installation.fd)
                            receipt['pending_cleanup'] = 'removed-owned'
                        except (OSError, ValueError):
                            receipt['pending_cleanup'] = 'retained-unverified'
                    raise
        return receipt
    except (OSError, ValueError) as error:
        receipt.update(status='blocked' if isinstance(error, contract.Unavailable) else 'failed', reason=str(error))
        raise SelectionError(str(error), receipt) from error


def publish_native(installation, choice):
    native = contract.native_context()
    contract.protected_program(HERE)
    contract.protected_program(PUBLISHER)
    return _publish(installation, choice, native)


def publish_development_component(installation, choice, *, fault=None):
    """Exercise file publication under ordinary IDs, with an inadmissible kind."""
    uids, gids = os.getresuid(), os.getresgid()
    contract.require(len(set(uids)) == len(set(gids)) == 1 and uids[0] != 0 and gids[0] != 0,
                     'development component requires fully ordinary native IDs')
    return _publish(installation, choice, {'kind': 'development-untrusted', 'uid': uids[0], 'gid': gids[0]}, fault=fault)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--installation', type=Path, required=True)
    for name in ('generation-id', 'manifest-sha256', 'image-fsverity-sha256', 'volume-id', 'helper-sha256'):
        parser.add_argument('--' + name, required=True)
    for name in ('launcher-uid', 'launcher-gid'):
        parser.add_argument('--' + name, type=int, required=True)
    parser.add_argument('--guest-device', type=int)
    parser.add_argument('--guest-stat-source', choices=('backing-observation',))
    parser.add_argument('--guest-stat-flags', type=int)
    parser.add_argument('--guest-stat-generation', type=int)
    arguments = parser.parse_args()
    try:
        selected = authored(arguments.generation_id, arguments.manifest_sha256,
                            arguments.image_fsverity_sha256, arguments.volume_id,
                            arguments.helper_sha256, arguments.launcher_uid, arguments.launcher_gid,
                            guest_device=arguments.guest_device, guest_stat_source=arguments.guest_stat_source,
                            guest_stat_flags=arguments.guest_stat_flags, guest_stat_generation=arguments.guest_stat_generation)
        receipt = publish_native(arguments.installation, selected)
    except contract.Unavailable as error:
        receipt = {'status': 'blocked', 'reason': str(error), 'selection_published': False,
                   **contract.FALSE_QUALIFICATIONS}
    except SelectionError as error:
        receipt = error.receipt
    except (OSError, ValueError) as error:
        receipt = {'status': 'failed', 'reason': str(error), 'selection_published': False,
                   **contract.FALSE_QUALIFICATIONS}
    sys.stdout.buffer.write(contract.encoded(receipt))
    return 0 if receipt['status'] == 'selection-published-unadmitted' else 2 if receipt['status'] == 'blocked' else 1


if __name__ == '__main__':
    raise SystemExit(main())
