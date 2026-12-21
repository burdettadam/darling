#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Finalize explicit metadata for the currently installed Debian components.

The package manager serializes package changes. This helper observes the
installed catalogs and payloads; it does not certify package state, establish
runtime admission, or make an interrupted package transaction atomic.
"""

import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import importlib.util
import os
import secrets
from pathlib import Path
import stat
import sys


def load_producer():
    # The core package installs the same ordinary-install producer alongside
    # this program. No caller-selected module or system Python search path is
    # used to choose the declaration parser or payload recorder.
    path = Path(__file__).with_name('guest-metadata-payloads.py')
    spec = importlib.util.spec_from_file_location('darling_metadata_payloads', path)
    producer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(producer)
    return producer


@contextmanager
def directory(producer, path, readable=False, *, trusted=False):
    producer.require(os.path.isabs(path) and os.path.normpath(path) == path and
                     len(path) <= 4095 and len(path.split('/')) <= 65,
                     'installation path must be canonical and absolute')
    descriptor = os.open('/', producer.PATH_FLAGS)
    try:
        def check_owner():
            info = os.fstat(descriptor)
            producer.require(info.st_uid == 0 and not info.st_mode & 0o022,
                             'zoneinfo migration requires protected installation directories')

        if trusted:
            check_owner()
        parts = path.split('/')[1:]
        if not parts or parts == ['']:
            if readable:
                replacement = os.open('.', os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC,
                                      dir_fd=descriptor)
                os.close(descriptor)
                descriptor = replacement
        else:
            for index, part in enumerate(parts):
                flags = producer.PATH_FLAGS
                if readable and index == len(parts) - 1:
                    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW
                replacement = os.open(part, flags, dir_fd=descriptor)
                os.close(descriptor)
                descriptor = replacement
                if trusted:
                    check_owner()
        yield descriptor
    finally:
        os.close(descriptor)


def installed_catalogs(producer, catalog):
    names = producer.catalog_names(catalog)
    producer.require(0 < len(names) <= producer.MAX_CATALOGS, 'invalid installed catalog count')
    result = {}
    remaining = producer.MAX_METADATA_BYTES
    for name in sorted(names):
        producer.require(name.endswith('.json') and producer.component_valid(name[:-5]),
                         'unexpected installed catalog entry: ' + name)
        data = producer.read_regular(catalog, name, remaining)
        remaining -= len(data)
        result[name] = hashlib.sha256(data).hexdigest()
    return result


def validate_nonfiles(producer, lower, entries):
    # Files are read and checked by the shared payload recorder. The other
    # explicitly declared object kinds must also exist with their declared
    # type, and links must retain their literal authored target.
    for path, entry in entries.items():
        if entry['type'] == 'file':
            continue
        with producer.physical_parent(lower, path) as (parent, leaf):
            with producer.opened(leaf, os.O_PATH | os.O_NOFOLLOW | os.O_CLOEXEC,
                                 parent=parent) as descriptor:
                before = os.fstat(descriptor)
                if entry['type'] == 'directory':
                    producer.require(stat.S_ISDIR(before.st_mode), path + ' is not an installed directory')
                else:
                    producer.require(stat.S_ISLNK(before.st_mode), path + ' is not an installed symlink')
                    producer.require(os.readlink('', dir_fd=descriptor) == entry['target'],
                                     path + ' has a different installed symlink target')
                producer.require(producer.observation(before) == producer.observation(
                    os.stat(leaf, dir_fd=parent, follow_symlinks=False)),
                    path + ' changed its installed name while checking')


ZONEINFO = 'private/var/db/timezone/zoneinfo'
ZONEINFO_TARGET = '/usr/share/zoneinfo'
LEGACY_ZONEINFO_TARGET = '../../../../../../share/zoneinfo'


def repair_zoneinfo(producer, lower_path, lower, entries):
    # dpkg can retain the older dh_link spelling during an upgrade. Only repair
    # that exact packaged link, and keep the normal literal-target validation.
    declaration = entries.get(ZONEINFO)
    if (declaration is None or declaration['type'] != 'symlink' or
            declaration['target'] != ZONEINFO_TARGET or
            (declaration['uid'], declaration['gid']) != (0, 0)):
        return
    with producer.physical_parent(lower, ZONEINFO) as (parent, leaf):
        current = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
        if (not stat.S_ISLNK(current.st_mode) or
                os.readlink(leaf, dir_fd=parent) != LEGACY_ZONEINFO_TARGET):
            return
        parent_before = os.fstat(parent)
        parent_path = lower_path + '/' + ZONEINFO.rsplit('/', 1)[0]
        with directory(producer, parent_path, trusted=True) as checked_parent:
            parent_checked = os.fstat(checked_parent)
            producer.require((parent_checked.st_dev, parent_checked.st_ino) ==
                             (parent_before.st_dev, parent_before.st_ino),
                             'zoneinfo installation directory changed before migration')
            with producer.opened(leaf, os.O_PATH | os.O_NOFOLLOW | os.O_CLOEXEC,
                                 parent=checked_parent) as descriptor:
                before = os.fstat(descriptor)
                producer.require(stat.S_ISLNK(before.st_mode) and before.st_uid == 0 and
                                 before.st_gid == 0 and
                                 os.readlink('', dir_fd=descriptor) == LEGACY_ZONEINFO_TARGET,
                                 'zoneinfo migration requires the old package link')
                pending = '.zoneinfo-' + secrets.token_hex(16)
                os.symlink(ZONEINFO_TARGET, pending, dir_fd=checked_parent)
                try:
                    new_link = os.stat(pending, dir_fd=checked_parent, follow_symlinks=False)
                    producer.require((new_link.st_uid, new_link.st_gid) == (before.st_uid, before.st_gid),
                                     'zoneinfo migration cannot preserve link ownership')
                    producer.require(producer.observation(before) == producer.observation(
                        os.stat(leaf, dir_fd=checked_parent, follow_symlinks=False)),
                        'zoneinfo link changed before migration')
                    os.replace(pending, leaf, src_dir_fd=checked_parent, dst_dir_fd=checked_parent)
                finally:
                    try:
                        os.unlink(pending, dir_fd=checked_parent)
                    except FileNotFoundError:
                        pass


def finalize(prefix, producer=None, *, repair_legacy_zoneinfo=False):
    producer = load_producer() if producer is None else producer
    producer.require(os.path.isabs(prefix) and os.path.normpath(prefix) == prefix,
                     'installation prefix must be canonical and absolute')
    catalog_path = prefix.rstrip('/') + '/share/darling/guest-metadata'
    lower_path = prefix.rstrip('/') + '/libexec/darling'
    with directory(producer, catalog_path, readable=True) as catalog:
        # A second finalizer refuses immediately. This advisory lock does not
        # replace dpkg serialization or constrain uncooperative file writers.
        fcntl.flock(catalog, fcntl.LOCK_EX | fcntl.LOCK_NB)
        producer.invalidate(catalog)
        producer.invalidate(catalog, producer.GENERATION_NAME)
        catalogs = installed_catalogs(producer, catalog)
        entries = producer.declarations(catalogs, catalog)
        generation = ('darling-guest-metadata-generation 1\n' + ''.join(
            digest + ' ' + name + '\n' for name, digest in catalogs.items())).encode('ascii')
        producer.manifest_entries(generation)
        expected = hashlib.sha256(generation).hexdigest()
        with directory(producer, lower_path) as lower:
            if repair_legacy_zoneinfo:
                repair_zoneinfo(producer, lower_path, lower, entries)
            validate_nonfiles(producer, lower, entries)
            producer.require(installed_catalogs(producer, catalog) == catalogs,
                             'installed catalog set changed before finalization')
            own_generation = producer.publish(catalog, generation, producer.GENERATION_NAME)
            try:
                count, payload_digest = producer.record_opened(lower, catalog, expected)
            except BaseException:
                # The writer returns its held inode identity. Rollback needs
                # no new descriptor after publication, including on EMFILE.
                # Preserve a different publisher's replacement if an
                # unsupported concurrent update occurred.
                try:
                    current = os.stat(producer.GENERATION_NAME, dir_fd=catalog, follow_symlinks=False)
                except FileNotFoundError:
                    pass
                else:
                    if (current.st_dev, current.st_ino) == own_generation:
                        os.unlink(producer.GENERATION_NAME, dir_fd=catalog)
                raise
        return {'catalogs': len(catalogs), 'regular_files': count,
                'generation': expected, 'payloads_sha256': payload_digest}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prefix', default='/usr')
    parser.add_argument('--repair-legacy-zoneinfo', action='store_true')
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    try:
        result = finalize(args.prefix, repair_legacy_zoneinfo=args.repair_legacy_zoneinfo)
    except (OSError, ValueError, UnicodeError, RecursionError) as error:
        print('Darling package metadata: ' + str(error), file=sys.stderr)
        return 1
    print('Darling package metadata: finalized {} catalogs and {} regular files'.format(
        result['catalogs'], result['regular_files']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
