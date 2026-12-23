#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify a completed authored stage and add its unadmitted image envelope.

This installer input producer does not publish or select a generation. The
optional native installed-prefix copy verifies protected source access, and
the existing publisher independently applies its own rules to the stage.
"""
import argparse
from contextlib import closing
import fcntl
import importlib.util
import os
from pathlib import Path
import secrets
import stat
import sys


PUBLISHER = Path(__file__).with_name('publish-image-generation.py')
SPEC = importlib.util.spec_from_file_location('darling_envelope_contract', PUBLISHER)
contract = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(contract)


class EnvelopeError(ValueError):
    def __init__(self, message, receipt):
        super().__init__(message)
        self.receipt = receipt


def authored(data, parser):
    value = contract.json_input(data)
    fields = {'format', 'kind', 'coverage', 'installation_complete', 'runtime_admitted',
              'root', 'components', 'declarations_sha256', 'regular_aliases'}
    contract.require(isinstance(value, dict) and set(value) == fields and type(value['format']) is int and
                     value['format'] == 1 and value['kind'] == 'darling-complete-image-declarations' and
                     value['coverage'] == 'unverified' and value['installation_complete'] is False and
                     value['runtime_admitted'] is False, 'invalid authored complete-image declarations')
    contract.guest_tuple(value['root'])
    components = value['components']
    contract.require(isinstance(components, list) and 1 <= len(components) <= parser.MAX_CATALOGS and
                     all(parser.component_valid(name) for name in components) and
                     components == sorted(set(components)), 'exact sorted authored components are required')
    contract.require(isinstance(value['declarations_sha256'], str) and contract.HEX.fullmatch(value['declarations_sha256']),
                     'authored catalog-generation digest is required')
    contract.require(isinstance(value['regular_aliases'], list) and len(value['regular_aliases']) <= contract.MAX_ENTRIES,
                     'explicit regular alias groups are required')
    return value


def metadata_bundle(directory, owner, mount, plan, parser):
    expected = sorted([name + '.json' for name in plan['components']] + ['generation.manifest', 'payloads.manifest'])
    contract.require(contract.bounded_names(directory, parser.MAX_CATALOGS + 3) == expected,
                     'stage metadata differs from exact authored component selection')
    files, budget = {}, contract.MAX_METADATA
    for name in expected:
        limit = min(budget, contract.MAX_MANIFEST) if name == 'generation.manifest' else budget
        data = contract.read_regular(directory, name, limit, mount, owner)
        files[name] = data
        budget -= len(data)
    contract.require(contract.digest(files['generation.manifest']) == plan['declarations_sha256'],
                     'staged catalog generation differs from authored declarations')
    catalogs = parser.manifest_entries(files['generation.manifest'])
    contract.require(set(catalogs) == {name + '.json' for name in plan['components']}, 'manifest component selection differs')
    entries = parser.declarations(catalogs, directory)
    contract.require(0 < len(entries) <= contract.MAX_ENTRIES, 'complete image entry bound exceeded')
    for path in entries:
        parts = path.split('/')
        for index in range(1, len(parts)):
            parent = '/'.join(parts[:index])
            contract.require(parent in entries and entries[parent]['type'] == 'directory',
                             'missing explicitly declared directory ancestor: ' + parent)

    payload = contract.json_input(files['payloads.manifest'])
    contract.require(isinstance(payload, dict) and set(payload) == {'format', 'kind', 'declarations', 'files'} and
                     type(payload['format']) is int and payload['format'] == 1 and
                     payload['kind'] == 'darling-guest-payloads' and payload['declarations'] == plan['declarations_sha256'] and
                     isinstance(payload['files'], list), 'invalid staged payload manifest')
    records, total = {}, 0
    for row in payload['files']:
        contract.require(isinstance(row, dict) and set(row) == {'path', 'size', 'sha256'} and
                         isinstance(row['path'], str) and row['path'] not in records and
                         isinstance(row['size'], str) and contract.re.fullmatch(r'0|[1-9][0-9]{0,19}', row['size']) and
                         isinstance(row['sha256'], str) and contract.HEX.fullmatch(row['sha256']), 'invalid staged payload record')
        size = int(row['size'])
        total += size
        contract.require(size <= contract.MAX_FILE and total <= contract.MAX_TOTAL, 'staged payload byte bound exceeded')
        records[row['path']] = row
    contract.require(set(records) == {path for path, entry in entries.items() if entry['type'] == 'file'},
                     'payload manifest does not exactly cover authored regular files')

    aliases, used = {}, set()
    for group in plan['regular_aliases']:
        contract.require(isinstance(group, list) and 2 <= len(group) <= contract.MAX_ENTRIES and
                         all(isinstance(path, str) for path in group) and group == sorted(set(group)),
                         'regular aliases must have distinct sorted authored members')
        reference = None
        for path in group:
            contract.require(path not in used and path in records, 'alias member is overlapping or not an authored regular file')
            used.add(path)
            entry = entries[path]
            current = (entry['uid'], entry['gid'], entry['mode'], records[path]['size'], records[path]['sha256'])
            contract.require(reference is None or current == reference, 'conflicting explicit metadata or payload in aliases')
            reference = current
            aliases[path] = tuple(group)
    contract.require(plan['regular_aliases'] == sorted(plan['regular_aliases']), 'regular alias groups must be sorted')
    # Re-read exact membership and bytes after the shared parser has opened the
    # catalogs. Catalog formats remain partial; this function never rewrites them.
    contract.require(contract.bounded_names(directory, parser.MAX_CATALOGS + 3) == expected, 'metadata membership changed')
    for name, data in files.items():
        contract.require(contract.read_regular(directory, name, len(data), mount, owner) == data, 'metadata changed while parsing: ' + name)
    return {'metadata': files, 'entries': entries, 'payloads': records, 'aliases': aliases,
            'total_declared_bytes': total}


def private_directory(descriptor, owner, mount):
    value = os.fstat(descriptor)
    contract.require(stat.S_ISDIR(value.st_mode) and (value.st_uid, value.st_gid, stat.S_IMODE(value.st_mode)) == (*owner, 0o700) and
                     contract.mount_id(descriptor) == mount, 'stage directories must be private, same-mount and owned by the installer')


def authored_empty_sticky_leaves(entries):
    """Only explicitly authored sticky directories without declared children."""
    parents = {path.rsplit('/', 1)[0] for path in entries if '/' in path}
    return frozenset(path for path, entry in entries.items()
                     if entry['type'] == 'directory' and entry['mode'] == '1777' and path not in parents)


def stage_install(prefix, stage, owner, plan, parser, point, *, native=False):
    """Copy a quiescent install without changing its links or metadata."""
    if native:
        contract.native_context()
        contract.require(owner == (0, 0) and stage.trusted,
                         'native prefix staging requires a root-protected private stage')
    else:
        contract.require(min(owner) > 0 and os.getresuid() == (owner[0],) * 3 and
                         os.getresgid() == (owner[1],) * 3, 'prefix staging requires ordinary native IDs')
    with os.scandir(stage.fd) as names:
        contract.require(next(names, None) is None, 'prefix staging needs an empty private stage')
    with contract.BoundDirectory(prefix, trusted=native) as base, \
            contract.BoundDirectory(Path(prefix) / 'libexec/darling', trusted=native) as tree, \
            contract.BoundDirectory(Path(prefix) / 'share/darling/guest-metadata', trusted=native) as metadata:
        for source in (base, tree, metadata):
            contract.require(source.pins[-1][0] not in [pin[0] for pin in stage.pins] and
                             stage.pins[-1][0] not in [pin[0] for pin in source.pins],
                             'installation and staging directories overlap')
            fcntl.flock(source.fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        mount = contract.mount_id(base.fd)
        contract.require(contract.mount_id(metadata.fd) == mount, 'installed metadata crosses a mount')
        bundle = metadata_bundle(metadata.fd, owner, mount, plan, parser)
        empty = authored_empty_sticky_leaves(bundle['entries']) if native else ()
        rows = contract.inventory(tree.fd, owner, mount, contents=True, protected_source=native,
                                  protected_empty_directories=empty)
        contract.check_inventory(rows, bundle, owner)
        point('installation-checked')

        # No automatic rollback or publication. Scope construction pins to a
        # single object and, when linking, its primary file.
        with closing(contract.Builder(stage.fd, owner)) as output:
            output.directory('tree')
            output.directory('metadata')
        for name, data in bundle['metadata'].items():
            with closing(contract.Builder(stage.fd, owner)) as output:
                output.bytes('metadata/' + name, data)
        entries = sorted(bundle['entries'].items())
        for path, entry in entries:
            if entry['type'] == 'directory':
                with closing(contract.Builder(stage.fd, owner)) as output:
                    output.directory('tree/' + path)
        for path, entry in entries:
            group = bundle['aliases'].get(path, (path,))
            if entry['type'] == 'directory' or group[0] != path:
                continue
            with closing(contract.Builder(stage.fd, owner)) as output:
                if entry['type'] == 'symlink':
                    output.symlink('tree/' + path, entry['target'])
                else:
                    output.copy(tree.fd, path, rows[path], bundle['payloads'][path])
                    for alias in group[1:]:
                        # Retain the primary throughout, including across separate
                        # alias builders. Each link is verified against its pin.
                        with closing(contract.Builder(stage.fd, owner)) as link:
                            link.remember('tree/' + path, output.pins['tree/' + path])
                            link.link('tree/' + path, 'tree/' + alias)
        point('installation-copied')
        contract.require(contract.inventory(tree.fd, owner, mount, contents=True, protected_source=native,
                                                    protected_empty_directories=empty) == rows and
                         metadata_bundle(metadata.fd, owner, mount, plan, parser) == bundle,
                         'installation changed during staging')
        for source in (base, tree, metadata, stage):
            source.revalidate()
        return bundle['metadata'], {row['native'][:2] for row in rows.values()}


def complete(stage_path, declaration_path, staging_id, *, from_prefix=None, native_prefix=None, fault=None):
    """Complete one fixed-layout stage; fault is a per-invocation test hook.

    There is no trust/mode switch. Native fields only bind observed objects and
    topology. Intended root and entry UID/GID/mode come from authored inputs.
    """
    receipt = {'format': 1, 'kind': 'darling-complete-image-envelope-result', 'status': 'failed',
               'completed': False, 'publication_attempted': False, 'envelope_written': False,
               'pending_cleanup': 'not-created', 'native_root_protection_observed': False,
               'native_installed_prefix_checked': False,
               'selected': False, **contract.FALSE_QUALIFICATIONS}
    def point(name):
        if fault is not None:
            fault(name)
    try:
        contract.require(from_prefix is None or native_prefix is None, 'prefix sources are mutually exclusive')
        native = native_prefix is not None
        if native:
            # No ordinary or test-supplied trust switch. Verify actual root IDs,
            # namespace, supported native mounts and every installed code copy
            # before opening any caller-selected source, stage or plan.
            contract.native_context()
            for program in (Path(__file__).resolve(), contract.HERE, contract.PRODUCER):
                contract.protected_program(program)
        source_prefix = native_prefix if native else from_prefix
        contract.require(os.getuid() == os.geteuid() and os.getgid() == os.getegid(), 'installer IDs must be equal')
        contract.require(isinstance(staging_id, str) and contract.ID.fullmatch(staging_id), 'explicit staging ID must be 32 lowercase hexadecimal digits')
        owner = os.geteuid(), os.getegid()
        parser = contract.producer()
        declaration_path = str(declaration_path)
        contract.require(os.path.isabs(declaration_path) and os.path.normpath(declaration_path) == declaration_path and
                         len(declaration_path) <= contract.MAX_PATH, 'authored declaration path must be canonical and absolute')
        plan_parent, plan_leaf = os.path.split(declaration_path)
        contract.require(plan_leaf not in ('', '.', '..'), 'authored declaration leaf is required')
        with contract.BoundDirectory(stage_path, trusted=native, private=True) as stage, \
                contract.BoundDirectory(plan_parent, trusted=native) as author:
            fcntl.flock(stage.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            mount = contract.mount_id(stage.fd)
            with contract.opened(plan_leaf, contract.READ, author.fd) as plan_fd:
                plan_state = os.fstat(plan_fd)
                plan_bytes = contract.read_regular(author.fd, plan_leaf, contract.MAX_METADATA, contract.mount_id(author.fd), owner)
                contract.same_named(author.fd, plan_leaf, plan_fd, plan_state)
                plan = authored(plan_bytes, parser)
                receipt.update(staging_id=staging_id, authored_declarations_sha256=contract.digest(plan_bytes))
                if source_prefix is not None:
                    installed, identities = stage_install(source_prefix, stage, owner, plan, parser,
                                                          point, native=native)
                    receipt['native_installed_prefix_checked'] = native
                contract.require(contract.bounded_names(stage.fd, 3) == ['metadata', 'tree'],
                                 'fresh stage must contain exactly metadata and tree, without an old envelope or residue')
                with contract.opened('metadata', contract.DIRECTORY, stage.fd) as metadata, contract.opened('tree', contract.DIRECTORY, stage.fd) as tree:
                    private_directory(stage.fd, owner, mount)
                    private_directory(metadata, owner, mount)
                    private_directory(tree, owner, mount)
                    metadata_state, tree_state = os.fstat(metadata), os.fstat(tree)
                    bundle = metadata_bundle(metadata, owner, mount, plan, parser)
                    before = contract.inventory(tree, owner, mount, contents=True)
                    contract.check_inventory(before, bundle, owner)
                    if source_prefix is not None:
                        contract.require(bundle['metadata'] == installed and
                                         all(row['native'][:2] not in identities for row in before.values()),
                                         'staged inputs differ or share installed objects')
                    envelope = {'format': 1, 'kind': 'darling-complete-image-input', 'coverage': 'complete',
                                'installation_complete': True, 'runtime_admitted': False, 'staging_id': staging_id,
                                'root': plan['root'], 'components': plan['components'], 'regular_aliases': plan['regular_aliases'],
                                'declarations_sha256': plan['declarations_sha256'],
                                'payloads_sha256': contract.digest(bundle['metadata']['payloads.manifest'])}
                    raw = contract.encoded(envelope)
                    receipt.update(image_sha256=contract.digest(raw), entry_count=len(bundle['entries']),
                                   declared_regular_files=len(bundle['payloads']),
                                   declarations_sha256=envelope['declarations_sha256'], payloads_sha256=envelope['payloads_sha256'])
                    point('verified')

                    def recheck(expected_names):
                        stage.revalidate()
                        author.revalidate()
                        private_directory(stage.fd, owner, mount)
                        private_directory(metadata, owner, mount)
                        private_directory(tree, owner, mount)
                        contract.same_named(stage.fd, 'metadata', metadata, metadata_state)
                        contract.same_named(stage.fd, 'tree', tree, tree_state)
                        contract.same_named(author.fd, plan_leaf, plan_fd, plan_state)
                        contract.require(contract.read_regular(author.fd, plan_leaf, len(plan_bytes), contract.mount_id(author.fd), owner) == plan_bytes,
                                         'authored declarations changed')
                        contract.require(contract.bounded_names(stage.fd, 4) == sorted(expected_names), 'stage membership changed')
                        contract.require(metadata_bundle(metadata, owner, mount, plan, parser) == bundle, 'staged metadata changed')
                        after = contract.inventory(tree, owner, mount, contents=True)
                        contract.check_inventory(after, bundle, owner)
                        contract.require(after == before, 'completed source tree changed during envelope construction')

                    pending = '.image-pending-' + secrets.token_hex(16)
                    receipt['pending_name'] = pending
                    with contract.opened(pending, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
                                         stage.fd, 0o600) as owned:
                        receipt['pending_cleanup'] = 'owned'
                        try:
                            os.fchmod(owned, 0o600)
                            point('before-write')
                            contract.write_all(owned, raw)
                            point('written')
                            os.fsync(owned)
                            point('file-synced')
                            recheck(['metadata', 'tree', pending])
                            state = os.fstat(owned)
                            contract.same_named(stage.fd, pending, owned, state)
                            contract.require(stat.S_ISREG(state.st_mode) and state.st_nlink == 1 and
                                             (state.st_uid, state.st_gid, stat.S_IMODE(state.st_mode)) == (*owner, 0o600),
                                             'owned envelope publication object changed')
                            point('before-publication')
                            # The final hook is also inside the recheck boundary.
                            recheck(['metadata', 'tree', pending])
                            contract.same_named(stage.fd, pending, owned, state)
                            contract.require(contract.read_regular(stage.fd, pending, len(raw), mount, owner) == raw,
                                             'pending envelope bytes differ before publication')
                            receipt['publication_attempted'] = True
                            receipt['envelope_written'] = None
                            receipt['pending_cleanup'] = 'publication-attempted-retained'
                            contract.rename_no_replace(stage.fd, pending, 'image.json')
                            receipt['envelope_written'] = True
                            receipt['pending_cleanup'] = 'published-retained'
                            point('published')
                            os.fsync(stage.fd)
                            point('directory-synced')
                            recheck(['image.json', 'metadata', 'tree'])
                            contract.same_named(stage.fd, 'image.json', owned, os.fstat(owned))
                            contract.require(contract.read_regular(stage.fd, 'image.json', len(raw), mount, owner) == raw,
                                             'published envelope readback differs')
                            # Use the unchanged downstream parser on the actual
                            # resulting input, in addition to prepublication checks.
                            parsed = contract.input_bundle(stage.fd, owner, parser)
                            contract.require(parsed['envelope_bytes'] == raw and parsed['entries'] == bundle['entries'] and
                                             parsed['payloads'] == bundle['payloads'] and parsed['aliases'] == bundle['aliases'],
                                             'downstream publisher contract differs from completed input')
                            receipt['completed'] = True
                            receipt['status'] = 'completed-unadmitted'
                        except BaseException:
                            if not receipt['publication_attempted']:
                                try:
                                    current = os.stat(pending, dir_fd=stage.fd, follow_symlinks=False)
                                    held = os.fstat(owned)
                                    contract.require(stat.S_ISREG(current.st_mode) and contract.identity(current) == contract.identity(held),
                                                     'pending envelope name no longer belongs to this writer')
                                    os.unlink(pending, dir_fd=stage.fd)
                                    os.fsync(stage.fd)
                                    receipt['pending_cleanup'] = 'removed-owned'
                                except (OSError, ValueError):
                                    receipt['pending_cleanup'] = 'retained-unverified'
                            raise
        return receipt
    except (OSError, ValueError, UnicodeError, RecursionError) as error:
        receipt['reason'] = str(error)
        if isinstance(error, contract.Unavailable):
            receipt['status'] = 'blocked'
        raise EnvelopeError(str(error), receipt) from error


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--staging', required=True)
    prefix = parser.add_mutually_exclusive_group()
    prefix.add_argument('--from-prefix', help='copy a finished ordinary install into an empty private stage')
    prefix.add_argument('--native-installed-prefix', help='copy a finished, root-protected native installation into a private root stage')
    parser.add_argument('--declarations', required=True)
    parser.add_argument('--staging-id', required=True)
    args = parser.parse_args()
    if not sys.flags.isolated or not sys.dont_write_bytecode:
        print(contract.encoded({'status': 'blocked', 'completed': False, 'reason': 'invoke with python3 -I -B'}).decode('ascii'), end='')
        return 2
    try:
        receipt = complete(args.staging, args.declarations, args.staging_id,
                           from_prefix=args.from_prefix, native_prefix=args.native_installed_prefix)
    except EnvelopeError as error:
        print(contract.encoded(error.receipt).decode('ascii'), end='')
        return 2 if error.receipt['status'] == 'blocked' else 1
    print(contract.encoded(receipt).decode('ascii'), end='')
    return 0


if __name__ == '__main__':
    sys.exit(main())
