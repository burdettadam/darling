#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ordinary real-file controls for the explicitly untrusted image publisher.

No native-root success is fabricated. The actual production CLI must refuse
this process before accessing either selected directory. Positive publication
controls call the separate development component and retain its false flags.
"""

import errno
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
PROGRAM = ROOT / 'tools/install/publish-image-generation.py'
SPEC = importlib.util.spec_from_file_location('image_generation', PROGRAM)
publisher = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(publisher)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode('ascii')


def entry(path, entry_type='file', uid=124, gid=457, mode='6755', **more):
    return {'path': path, 'type': entry_type, 'uid': uid, 'gid': gid, 'mode': mode, **more}


def snapshot(path):
    result = {}
    for current in sorted(path.rglob('*')):
        value = current.lstat()
        row = [value.st_dev, value.st_ino, value.st_mode, value.st_uid, value.st_gid, value.st_nlink]
        if current.is_symlink():
            row.append(os.readlink(current))
        elif current.is_file():
            row.append(sha(current.read_bytes()))
        result[str(current.relative_to(path))] = row
    return result


class ImageGeneration(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='darling-image-generation-')
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()
        self.stage, self.store = self.base / 'staging', self.base / 'generations'
        self.tree, self.metadata = self.stage / 'tree', self.stage / 'metadata'
        for path in (self.stage, self.store, self.tree, self.metadata):
            path.mkdir(mode=0o700)
        for path in ('bin', 'private', 'private/cache'):
            (self.tree / path).mkdir(mode=0o700)
        (self.tree / 'bin/tool').write_bytes(b'fixed installed executable bytes\n')
        (self.tree / 'bin/tool').chmod(0o750)
        os.link(self.tree / 'bin/tool', self.tree / 'bin/tool-alias')
        (self.tree / 'private/config').write_bytes(b'private declared configuration\n')
        (self.tree / 'private/config').chmod(0o640)
        (self.tree / 'link').symlink_to('../literal-host-export/../target')
        self.catalogs = {
            'cli': [entry('bin/tool-alias')],
            'core': [entry('bin', 'directory', 0, 0, '0755'), entry('bin/tool'),
                     entry('private', 'directory', 0, 0, '0755'),
                     entry('private/cache', 'directory', 44, 55, '1777'),
                     entry('private/config', uid=999, gid=888, mode='0000'),
                     entry('link', 'symlink', 501, 502, '0777', target='../literal-host-export/../target')],
        }
        self.envelope = {'format': 1, 'kind': 'darling-complete-image-input', 'coverage': 'complete',
                         'installation_complete': True, 'runtime_admitted': False,
                         'staging_id': 'a' * 32, 'root': {'uid': 0, 'gid': 0, 'mode': '0755'},
                         'components': ['cli', 'core'], 'regular_aliases': [['bin/tool', 'bin/tool-alias']]}
        self.refresh()

    def refresh(self):
        names = []
        rows = []
        for name, entries in sorted(self.catalogs.items()):
            value = {'format': 1, 'kind': 'darling-guest-metadata-declarations', 'component': name,
                     'coverage': 'partial', 'runtime_admitted': False, 'entries': entries}
            data = json_bytes(value)
            (self.metadata / (name + '.json')).write_bytes(data)
            names.append(sha(data) + ' ' + name + '.json\n')
            for record in entries:
                if record['type'] == 'file':
                    content = (self.tree / record['path']).read_bytes()
                    rows.append({'path': record['path'], 'size': str(len(content)), 'sha256': sha(content)})
        manifest = ('darling-guest-metadata-generation 1\n' + ''.join(names)).encode('ascii')
        (self.metadata / 'generation.manifest').write_bytes(manifest)
        payload = json_bytes({'format': 1, 'kind': 'darling-guest-payloads', 'declarations': sha(manifest), 'files': rows})
        (self.metadata / 'payloads.manifest').write_bytes(payload)
        self.envelope.update(declarations_sha256=sha(manifest), payloads_sha256=sha(payload))
        self.save_envelope()
        for path in self.metadata.iterdir():
            path.chmod(0o600)

    def save_envelope(self):
        (self.stage / 'image.json').write_bytes(json_bytes(self.envelope))
        (self.stage / 'image.json').chmod(0o600)

    def publish(self):
        result = publisher.publish_development_component(self.stage, self.store)
        self.assertEqual(result['status'], 'published-unselected')
        self.assertTrue(result['published'])
        self.assertTrue(result['development_untrusted'])
        self.assertFalse(result['native_root_protection_observed'])
        self.assertFalse(result['selected'])
        for name in publisher.FALSE_QUALIFICATIONS:
            self.assertIs(result[name], False)
        destination = Path(result['generation_path'])
        manifest = json.loads((destination / 'generation.json').read_text())
        self.assertEqual(manifest['kind'], 'darling-development-image-generation')
        self.assertTrue(manifest['development_untrusted'])
        self.assertFalse(manifest['native_root_protection_observed'])
        for name in publisher.FALSE_QUALIFICATIONS:
            self.assertIs(manifest[name], False)
        return result, destination, manifest

    def rejected(self, message=None):
        with self.assertRaises(publisher.PublicationError) as caught:
            publisher.publish_development_component(self.stage, self.store)
        result = caught.exception.receipt
        self.assertNotEqual(result['status'], 'published-unselected')
        self.assertTrue(result['development_untrusted'])
        for name in publisher.FALSE_QUALIFICATIONS:
            self.assertIs(result[name], False)
        if message:
            self.assertIn(message, str(caught.exception))
        return result

    def test_production_cli_refuses_actual_ordinary_ids_before_selected_path_access(self):
        missing = self.base / 'must-not-be-created'
        result = subprocess.run([sys.executable, '-I', '-B', str(PROGRAM), '--staging', str(missing),
                                 '--store', str(missing / 'store')], capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 2, result.stderr)
        value = json.loads(result.stdout)
        self.assertEqual(value['status'], 'blocked')
        self.assertIn('native UID and GID zero', value['reason'])
        self.assertFalse(value['published'])
        self.assertFalse(missing.exists())

    def test_public_native_abi_headers_match_observer_layout_without_privileged_execution(self):
        source, binary = self.base / 'public-abi.c', self.base / 'public-abi'
        source.write_text(r'''
#define _GNU_SOURCE
#include <stdio.h>
#include <stddef.h>
#include <linux/stat.h>
#include <linux/mount.h>
#include <linux/fs.h>
#include <asm/unistd.h>
int main(void) {
    printf("{\"statx_size\":%zu,\"statx_mount_offset\":%zu,\"statmount_size\":%zu,"
           "\"statmount_magic_offset\":%zu,\"statmount_id_offset\":%zu,\"statmount_attr_offset\":%zu,"
           "\"mount_request_v0_size\":%u,\"statmount_syscall_x86_64\":%u,"
           "\"statx_unique_mount_mask\":%u,\"statmount_basic_mask\":%u,"
           "\"idmap_attribute\":%u,\"rename_noreplace\":%u}\n",
           sizeof(struct statx), offsetof(struct statx, stx_mnt_id), sizeof(struct statmount),
           offsetof(struct statmount, sb_magic), offsetof(struct statmount, mnt_id),
           offsetof(struct statmount, mnt_attr), MNT_ID_REQ_SIZE_VER0, __NR_statmount,
           STATX_MNT_ID_UNIQUE, STATMOUNT_SB_BASIC | STATMOUNT_MNT_BASIC,
           MOUNT_ATTR_IDMAP, RENAME_NOREPLACE);
    return 0;
}
''')
        subprocess.run(['/usr/bin/cc', '-std=c11', '-Wall', '-Wextra', '-Werror', str(source), '-o', str(binary)],
                       check=True, capture_output=True, timeout=15)
        result = subprocess.run([str(binary)], check=True, capture_output=True, text=True, timeout=5)
        self.assertEqual(json.loads(result.stdout), publisher.NATIVE_ABI)

    def test_complete_independent_copy_preserves_explicit_guest_values_and_private_native_projection(self):
        source = snapshot(self.stage)
        result, directory, manifest = self.publish()
        self.assertEqual(snapshot(self.stage), source)
        self.assertEqual(set(p.name for p in directory.iterdir()), {'tree', 'metadata', 'input.json', 'generation.json'})
        self.assertEqual(manifest['root'], self.envelope['root'])
        self.assertEqual(manifest['regular_aliases'], self.envelope['regular_aliases'])
        self.assertEqual(manifest['entries'], sorted(sum(self.catalogs.values(), []), key=lambda item: item['path']))
        self.assertEqual((directory / 'input.json').read_bytes(), (self.stage / 'image.json').read_bytes())
        for source_path in self.metadata.iterdir():
            self.assertEqual((directory / 'metadata' / source_path.name).read_bytes(), source_path.read_bytes())
        for path in directory.rglob('*'):
            value = path.lstat()
            self.assertEqual((value.st_uid, value.st_gid), (os.getuid(), os.getgid()))
            self.assertEqual(stat.S_IMODE(value.st_mode), 0o777 if path.is_symlink() else 0o700 if path.is_dir() else 0o600)
        self.assertEqual(sha((directory / 'generation.json').read_bytes()), result['manifest_sha256'])
        self.assertEqual(os.readlink(directory / 'tree/link'), '../literal-host-export/../target')

    def test_mutating_or_removing_source_does_not_change_published_payloads(self):
        _, directory, _ = self.publish()
        before = snapshot(directory)
        (self.tree / 'bin/tool').write_bytes(b'replacement source content')
        (self.tree / 'private/config').unlink()
        self.assertEqual(snapshot(directory), before)
        self.assertNotEqual((self.tree / 'bin/tool').stat().st_ino, (directory / 'tree/bin/tool').stat().st_ino)

    def test_declared_aliases_share_only_the_new_destination_inode(self):
        _, directory, _ = self.publish()
        first, second = directory / 'tree/bin/tool', directory / 'tree/bin/tool-alias'
        self.assertEqual(first.stat().st_ino, second.stat().st_ino)
        self.assertEqual(first.stat().st_nlink, 2)
        self.assertNotEqual(first.stat().st_ino, (self.tree / 'bin/tool').stat().st_ino)
        self.assertEqual((self.tree / 'bin/tool').stat().st_nlink, 2)

    def test_repeated_publication_retains_previous_generation_without_selector_or_cross_generation_links(self):
        _, first, _ = self.publish()
        old = snapshot(first)
        (self.tree / 'private/config').write_bytes(b'next independently declared generation\n')
        self.envelope['staging_id'] = 'b' * 32
        self.refresh()
        _, second, _ = self.publish()
        self.assertNotEqual(first, second)
        self.assertEqual(snapshot(first), old)
        self.assertEqual(set(self.store.iterdir()), {first, second})
        self.assertNotEqual((first / 'tree/bin/tool').stat().st_ino, (second / 'tree/bin/tool').stat().st_ino)

    def test_missing_root_or_complete_coverage_marker_cannot_be_inferred(self):
        for change in ('root', 'coverage', 'installation_complete'):
            original = dict(self.envelope)
            if change == 'root':
                del self.envelope['root']
            elif change == 'coverage':
                self.envelope['coverage'] = 'partial'
            else:
                self.envelope['installation_complete'] = False
            self.save_envelope()
            self.rejected('complete-image input envelope')
            self.envelope = original
        self.assertEqual(list(self.store.iterdir()), [])

    def test_unknown_physical_entry_refuses_partial_namespace_copy(self):
        (self.tree / 'unlisted').write_bytes(b'cannot be silently omitted')
        self.rejected('not exactly covered')
        self.assertEqual(list(self.store.iterdir()), [])

    def test_missing_physical_entry_refuses_publication(self):
        (self.tree / 'private/config').unlink()
        self.rejected('not exactly covered')

    def test_implicit_ancestor_does_not_receive_inferred_guest_metadata(self):
        self.catalogs['core'] = [row for row in self.catalogs['core'] if row['path'] != 'private']
        self.refresh()
        self.rejected('explicit directory ancestor')

    def test_nonregular_and_redirected_file_inputs_are_refused_without_following(self):
        path = self.tree / 'private/config'
        path.unlink()
        outside = self.base / 'outside'
        outside.write_text('must remain')
        path.symlink_to(outside)
        self.rejected('physical type differs')
        self.assertEqual(outside.read_text(), 'must remain')
        path.unlink()
        os.mkfifo(path)
        self.rejected('unsupported installation object type')

    def test_unknown_catalog_and_duplicate_or_wrong_payload_bindings_are_refused(self):
        (self.metadata / 'unknown.json').write_text('{}')
        self.rejected('metadata filenames differ')
        (self.metadata / 'unknown.json').unlink()
        self.envelope['payloads_sha256'] = '0' * 64
        self.save_envelope()
        self.rejected('manifest digest mismatch')
        self.refresh()
        payload = json.loads((self.metadata / 'payloads.manifest').read_text())
        payload['files'].append(dict(payload['files'][0]))
        data = json_bytes(payload)
        (self.metadata / 'payloads.manifest').write_bytes(data)
        self.envelope['payloads_sha256'] = sha(data)
        self.save_envelope()
        self.rejected('duplicate payload record')

    def test_conflicting_alias_guest_metadata_is_refused(self):
        self.catalogs['cli'][0]['gid'] = 458
        self.refresh()
        self.rejected('conflicting metadata or bytes')

    def test_undeclared_native_aliases_and_external_links_are_refused(self):
        original = self.envelope['regular_aliases']
        self.envelope['regular_aliases'] = []
        self.save_envelope()
        self.rejected('hard-link topology')
        self.envelope['regular_aliases'] = original
        self.save_envelope()
        os.link(self.tree / 'bin/tool', self.base / 'outside-alias')
        self.rejected('hard-link topology')
        self.assertTrue((self.base / 'outside-alias').exists())

    def test_declared_aliases_must_refer_to_one_actual_source_object(self):
        path = self.tree / 'bin/tool-alias'
        data = path.read_bytes()
        path.unlink()
        path.write_bytes(data)
        self.rejected('hard-link topology')

    def test_symlink_target_is_literal_and_exact(self):
        (self.tree / 'link').unlink()
        (self.tree / 'link').symlink_to('../different')
        self.rejected('symlink text')

    def test_file_and_aggregate_byte_bounds_fail_before_publication(self):
        with mock.patch.object(publisher, 'MAX_FILE', 8):
            self.rejected('payload exceeds its byte bound')
        with mock.patch.object(publisher, 'MAX_TOTAL', 8):
            self.rejected('complete payload byte bound')
        self.assertEqual(list(self.store.iterdir()), [])

    def test_exact_byte_bound_and_empty_regular_file_are_supported(self):
        (self.tree / 'bin/tool').write_bytes(b'12345678')
        (self.tree / 'private/config').write_bytes(b'')
        self.refresh()
        with mock.patch.object(publisher, 'MAX_FILE', 8), mock.patch.object(publisher, 'MAX_TOTAL', 16):
            result, directory, _ = self.publish()
        self.assertEqual(result['declared_payload_bytes'], 16)
        self.assertEqual((directory / 'tree/private/config').read_bytes(), b'')

    def test_entry_and_metadata_bounds_refuse_without_partial_generation(self):
        with mock.patch.object(publisher, 'MAX_ENTRIES', 3):
            self.rejected('entry count')
        with mock.patch.object(publisher, 'MAX_METADATA', 10):
            self.rejected('metadata byte bound')
        self.assertEqual(list(self.store.iterdir()), [])

    def add_depth(self, count):
        current = self.tree
        parts = []
        for index in range(count):
            parts.append('d' + str(index))
            current = current / parts[-1]
            current.mkdir(mode=0o700)
            self.catalogs['core'].append(entry('/'.join(parts), 'directory', 0, 0, '0755'))
        self.refresh()

    def test_deep_valid_image_and_extra_output_container_do_not_reduce_input_depth_limit(self):
        self.add_depth(64)
        self.publish()

    def test_excessive_depth_is_explicitly_refused(self):
        self.add_depth(65)
        self.rejected('invalid physical declaration path')

    def test_source_and_store_alias_paths_or_containment_are_refused(self):
        alias = self.base / 'alias-store'
        alias.symlink_to(self.store)
        with self.assertRaises(publisher.PublicationError):
            publisher.publish_development_component(self.stage, alias)
        with self.assertRaises(publisher.PublicationError):
            publisher.publish_development_component(self.stage, self.stage)
        nested = self.stage / 'nested-store'
        nested.mkdir(mode=0o700)
        with self.assertRaises(publisher.PublicationError):
            publisher.publish_development_component(self.stage, nested)
        self.assertEqual(list(self.store.iterdir()), [])

    def test_private_roots_and_cooperating_serialization_are_required(self):
        self.stage.chmod(0o755)
        self.rejected('private 0700')
        self.stage.chmod(0o700)
        import fcntl
        with publisher.opened(str(self.stage), publisher.DIRECTORY) as descriptor:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.rejected('temporarily unavailable')
        with publisher.opened(str(self.store), publisher.DIRECTORY) as descriptor:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.rejected('temporarily unavailable')

    def test_source_change_during_copy_refuses_and_cleans_only_owned_pending_tree(self):
        original = publisher.Builder.copy
        changed = []
        def copy_then_change(builder, *arguments):
            original(builder, *arguments)
            if not changed:
                changed.append(True)
                (self.tree / 'private/config').write_bytes(b'changed after input inventory')
        with mock.patch.object(publisher.Builder, 'copy', copy_then_change):
            value = self.rejected('source payload was substituted')
        self.assertEqual(value['pending_cleanup'], 'removed-owned-pending')
        self.assertEqual(list(self.store.iterdir()), [])

    def test_input_envelope_substitution_is_detected(self):
        original = publisher.Builder.synchronize
        def substitute(builder):
            original(builder)
            self.stage.rename(self.base / 'old-stage')
            self.stage.mkdir(mode=0o700)
        with mock.patch.object(publisher.Builder, 'synchronize', substitute):
            value = self.rejected('input path was substituted')
        self.assertFalse(value['publication_attempted'])
        self.assertEqual(list(self.store.iterdir()), [])
        self.assertTrue((self.base / 'old-stage/tree/bin/tool').is_file())

    def test_partial_write_failure_cleans_owned_inodes(self):
        original = publisher.write_all
        calls = []
        def fail_after_partial(descriptor, value):
            calls.append(True)
            if len(calls) == 2:
                os.write(descriptor, value[:3])
                raise OSError(errno.ENOSPC, 'injected write failure')
            return original(descriptor, value)
        with mock.patch.object(publisher, 'write_all', fail_after_partial):
            result = self.rejected('injected write failure')
        self.assertEqual(result['pending_cleanup'], 'removed-owned-pending')
        self.assertEqual(list(self.store.iterdir()), [])

    def test_named_tree_leaf_substitution_cannot_publish_the_detached_old_tree(self):
        original = publisher.Builder.synchronize
        detached = self.base / 'detached-original-tree'
        def substitute_tree(builder):
            original(builder)
            self.tree.rename(detached)
            self.tree.mkdir(mode=0o700)
            (self.tree / 'undeclared').write_bytes(b'replacement namespace')
        with mock.patch.object(publisher.Builder, 'synchronize', substitute_tree):
            result = self.rejected('held input or its named leaf changed')
        self.assertFalse(result['publication_attempted'])
        self.assertFalse(result['published'])
        self.assertEqual(list(self.store.iterdir()), [])
        self.assertEqual((self.tree / 'undeclared').read_bytes(), b'replacement namespace')
        self.assertTrue((detached / 'bin/tool').is_file())

    def test_created_object_pins_remain_live_and_nonwritable_across_cleanup_boundary_then_close(self):
        import fcntl
        original = publisher.Builder.cleanup
        witnessed = []
        def inspect_then_clean(builder):
            pins = dict(getattr(builder, 'pins', {}))
            self.assertEqual(set(pins), set(builder.owned), 'every created object requires a retained live pin')
            self.assertEqual(pins[''], builder.fd)
            for path, descriptor in pins.items():
                value = os.fstat(descriptor)
                self.assertEqual((publisher.identity(value), publisher.kind(value)), builder.owned[path])
                self.assertEqual(fcntl.fcntl(descriptor, fcntl.F_GETFL) & os.O_ACCMODE, os.O_RDONLY)
            witnessed.extend(pins.values())
            return original(builder)
        with mock.patch.object(publisher.Builder, 'synchronize', side_effect=OSError(errno.EIO, 'fail before rename')), \
                mock.patch.object(publisher.Builder, 'cleanup', inspect_then_clean):
            result = self.rejected('fail before rename')
        self.assertEqual(result['pending_cleanup'], 'removed-owned-pending')
        self.assertGreater(len(witnessed), 10)
        for descriptor in witnessed:
            with self.assertRaises(OSError) as caught:
                os.fstat(descriptor)
            self.assertEqual(caught.exception.errno, errno.EBADF)

    def test_insufficient_descriptor_capacity_leaves_store_ready_for_retry(self):
        for i in range(96):
            name = f'bin/library-{i}'
            (self.tree / name).write_bytes(b'payload')
            self.catalogs['cli'].append(entry(name))
        self.refresh()
        original = resource.getrlimit(resource.RLIMIT_NOFILE)
        try:
            resource.setrlimit(resource.RLIMIT_NOFILE, (64, original[1]))
            with mock.patch.object(publisher, 'inventory') as inventory:
                result = self.rejected('descriptor capacity')
                inventory.assert_not_called()
            self.assertEqual(resource.getrlimit(resource.RLIMIT_NOFILE), (64, original[1]))
            self.assertFalse(result['publication_attempted'])
            self.assertEqual(result['pending_cleanup'], 'not-created')
            self.assertEqual(list(self.store.iterdir()), [])
        finally:
            resource.setrlimit(resource.RLIMIT_NOFILE, original)
        self.publish()

    def test_failed_object_pin_allocation_retains_pending_output_instead_of_using_bare_inode_numbers(self):
        original = publisher.os.open
        def refuse_pin(name, flags, *arguments, **keywords):
            if name == 'input.json' and flags == publisher.PIN:
                raise OSError(errno.EMFILE, 'injected created-object pin exhaustion')
            return original(name, flags, *arguments, **keywords)
        with mock.patch.object(publisher.os, 'open', refuse_pin):
            result = self.rejected('created-object pin exhaustion')
        self.assertEqual(result['pending_cleanup'], 'retained-unverified')
        self.assertIn('lifetime pins are incomplete', result['cleanup_problem'])
        self.assertTrue((self.store / result['pending_name'] / 'input.json').is_file())

    def test_failed_builder_root_observation_closes_its_actual_duplicate_descriptor(self):
        original = publisher.os.dup
        duplicates = []
        def record_duplicate(descriptor):
            result = original(descriptor)
            duplicates.append(result)
            return result
        with publisher.opened(str(self.store), publisher.DIRECTORY) as source:
            count = len(os.listdir('/proc/self/fd'))
            with mock.patch.object(publisher.os, 'dup', record_duplicate), \
                    mock.patch.object(publisher, 'mount_id', side_effect=OSError(errno.EIO, 'injected constructor observation failure')):
                with self.assertRaises(OSError):
                    publisher.Builder(source, (os.getuid(), os.getgid()))
            self.assertEqual(len(os.listdir('/proc/self/fd')), count)
            self.assertEqual(len(duplicates), 1)
            with self.assertRaises(OSError) as caught:
                os.fstat(duplicates[0])
            self.assertEqual(caught.exception.errno, errno.EBADF)
            self.assertTrue(stat.S_ISDIR(os.fstat(source).st_mode))

    def test_output_substitution_refuses_deletion_of_unknown_entries(self):
        original = publisher.Builder.synchronize
        def introduce_unknown(builder):
            with publisher.opened('foreign', os.O_WRONLY | os.O_CREAT | os.O_EXCL, builder.fd) as fd:
                os.write(fd, b'must be preserved')
            original(builder)
        with mock.patch.object(publisher.Builder, 'synchronize', introduce_unknown):
            result = self.rejected('unowned objects')
        self.assertEqual(result['pending_cleanup'], 'retained-unverified')
        residue = self.store / result['pending_name']
        self.assertEqual((residue / 'foreign').read_bytes(), b'must be preserved')

    def test_copied_input_bytes_are_read_back_before_publication(self):
        original = publisher.verify_copied_inputs
        calls = []
        def change_then_check(output, *arguments):
            if not calls:
                calls.append(True)
                with publisher.opened('input.json', os.O_WRONLY | os.O_TRUNC | os.O_NOFOLLOW, output) as fd:
                    os.write(fd, b'{}\n')
            return original(output, *arguments)
        with mock.patch.object(publisher, 'verify_copied_inputs', change_then_check):
            result = self.rejected('copied complete-image envelope')
        self.assertFalse(result['publication_attempted'])
        self.assertEqual(result['pending_cleanup'], 'removed-owned-pending')

    def test_actual_no_replace_primitive_preserves_an_existing_generation(self):
        generation_id = 'c' * 32
        final = self.store / ('generation-' + generation_id)
        final.mkdir(mode=0o700)
        (final / 'existing').write_bytes(b'must remain unchanged')
        old = snapshot(final)
        with mock.patch.object(publisher.secrets, 'token_hex', return_value=generation_id):
            result = self.rejected('File exists')
        self.assertTrue(result['publication_attempted'])
        self.assertEqual(snapshot(final), old)
        self.assertTrue((self.store / result['pending_name']).is_dir())
        self.assertEqual(result['pending_cleanup'], 'retained-after-publication-attempt')

    def test_unsupported_no_replace_never_falls_back_to_replacement(self):
        with mock.patch.object(publisher, 'rename_no_replace', side_effect=publisher.Unavailable('native no-replace unavailable')):
            result = self.rejected('no-replace unavailable')
        self.assertEqual(result['status'], 'blocked')
        self.assertIsNone(result['published'])
        self.assertTrue((self.store / result['pending_name']).is_dir())

    def test_post_publication_sync_failure_retains_new_and_previous_generations(self):
        _, old_path, _ = self.publish()
        old = snapshot(old_path)
        original = publisher.os.fsync
        store_identity = publisher.identity(self.store.stat())
        def fail_store(descriptor):
            if publisher.identity(os.fstat(descriptor)) == store_identity:
                raise OSError(errno.EIO, 'injected final directory sync failure')
            return original(descriptor)
        with mock.patch.object(publisher.os, 'fsync', fail_store):
            result = self.rejected('final directory sync failure')
        self.assertTrue(result['published'])
        self.assertEqual(snapshot(old_path), old)
        new_path = self.store / result['generation_name']
        self.assertTrue((new_path / 'tree/bin/tool').is_file())
        self.assertEqual(set(self.store.iterdir()), {old_path, new_path})

    def test_ambiguous_error_after_actual_rename_retains_unselected_output(self):
        original = publisher.rename_no_replace
        def rename_then_error(*arguments):
            original(*arguments)
            raise OSError(errno.EIO, 'injected ambiguous rename result')
        with mock.patch.object(publisher, 'rename_no_replace', rename_then_error):
            result = self.rejected('ambiguous rename')
        self.assertIsNone(result['published'])
        self.assertFalse((self.store / result['pending_name']).exists())
        self.assertTrue((self.store / result['generation_name'] / 'generation.json').is_file())

    def test_store_path_substitution_after_publication_retains_original_output_and_new_path(self):
        original = publisher.rename_no_replace
        def rename_then_substitute(*arguments):
            original(*arguments)
            self.store.rename(self.base / 'old-store')
            self.store.mkdir(mode=0o700)
            (self.store / 'sentinel').write_bytes(b'must remain')
        with mock.patch.object(publisher, 'rename_no_replace', rename_then_substitute):
            result = self.rejected('input path was substituted')
        self.assertTrue(result['published'])
        self.assertTrue((self.base / 'old-store' / result['generation_name'] / 'tree/bin/tool').exists())
        self.assertEqual((self.store / 'sentinel').read_bytes(), b'must remain')

    def test_unknown_store_entry_is_preserved_and_refuses_publication(self):
        (self.store / 'administrator-file').write_bytes(b'untouched')
        self.rejected('unknown entry')
        self.assertEqual((self.store / 'administrator-file').read_bytes(), b'untouched')


def main():
    if (min(os.getresuid()) <= 0 or min(os.getresgid()) <= 0 or
            len(set(os.getresuid())) != 1 or len(set(os.getresgid())) != 1 or
            sys.platform != 'linux' or publisher.platform.machine() != 'x86_64' or not os.access('/usr/bin/cc', os.X_OK)):
        print(json.dumps({'status': 'BLOCKED', 'reason': 'actual ordinary IDs and Linux x86_64 public-header compiler controls are required'}))
        return 2
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    if result.skipped or result.testsRun == 0:
        print(json.dumps({'status': 'BLOCKED', 'tests': result.testsRun, 'skips': len(result.skipped)}))
        return 2
    print(json.dumps({'status': 'passed' if result.wasSuccessful() else 'failed', 'tests': result.testsRun,
                      'failures': len(result.failures), 'errors': len(result.errors),
                      'scope': 'actual ordinary file operations; development-untrusted publications; production refusal only',
                      'native_root_publication_executed': False, 'guest_execution_qualified': False,
                      'package_lifecycle_qualified': False}))
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
