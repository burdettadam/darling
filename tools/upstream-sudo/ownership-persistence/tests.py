#!/usr/bin/env python3
"""Native fixture and backing-receipt controls; never guest acceptance."""
import contextlib
import hashlib
import io
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('ownership_backing', ROOT / 'backing.py')
backing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backing)
fixture_spec = importlib.util.spec_from_file_location('native_ownership_fixture', ROOT / 'native_test_fixture.py')
fixture = importlib.util.module_from_spec(fixture_spec)
fixture_spec.loader.exec_module(fixture)


class HelperImports(unittest.TestCase):
    def test_fixture_directory_does_not_shadow_standard_library_inspect(self):
        # Python 3.14's unittest/argparse import path uses inspect through
        # dataclasses. A fresh interpreter also exposes the collision on older
        # Python versions, independently of unittest's prior imports here.
        result = subprocess.run([sys.executable, '-c',
            "import inspect; assert str(inspect.signature(lambda value: value)) == '(value)'; "
            "import argparse, unittest"], cwd=ROOT, text=True, capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_backing_helper_cli_can_load_its_argument_parser(self):
        result = subprocess.run([sys.executable, str(ROOT / 'backing.py'), '--help'],
            cwd=ROOT, text=True, capture_output=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('snapshot,select-mode,verify', result.stdout)
        self.assertIn('snapshot-links,select-links,verify-links', result.stdout)

    def test_shared_lower_fixture_modes_do_not_depend_on_umask(self):
        with tempfile.TemporaryDirectory(prefix='ownership-native-fixture-') as runtime:
            root = Path(runtime) / backing.FIXTURE
            previous = os.umask(0o077)
            try:
                fixture.create_lower_fixture(root, backing.LOWER)
            finally:
                os.umask(previous)
            result = backing.snapshot_links(runtime, '/' + backing.FIXTURE + '/links',
                                            expected_owner=(os.getuid(), os.getgid()))
            self.assertEqual(result['root']['st_mode'] & 0o7777, 0o755)
            self.assertEqual(result['directory']['st_mode'] & 0o7777, 0o777)
            self.assertEqual((root / 'lower').stat().st_mode & 0o7777, 0o666)
            self.assertEqual(result['lower']['source']['st_mode'] & 0o7777, 0o666)
            self.assertEqual(result['lower']['source'], result['lower']['alias'])
            self.assertFalse(result['guest_ownership_qualified'])


class Fixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='ownership-fixture-')
        cls.work = Path(cls.temporary.name)
        cls.work.chmod(0o755)
        cls.binary = cls.work / 'fixture'
        subprocess.run([os.environ.get('CC', 'cc'), '-std=c11', '-Wall', '-Wextra', '-Werror',
                        str(ROOT / 'ownership-persistence.c'), '-o', str(cls.binary)], check=True)
        cls.uid, cls.gid = (65534, 65534) if os.geteuid() == 0 else (os.getuid(), os.getgid())

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.case = Path(tempfile.mkdtemp(dir=self.work))
        if os.geteuid() == 0:
            os.chown(self.case, self.uid, self.gid)
        self.case.chmod(0o755)
        self.root = self.case / 'persistent'
        self.lower = self.case / 'copy-up'
        self.lower.write_bytes(backing.LOWER)
        self.lower.chmod(0o666)
        info = self.lower.stat()
        self.lower_owner = (info.st_uid, info.st_gid)
        self.links = self.case / 'links'
        self.links.mkdir(mode=0o777)
        self.links.chmod(0o777)
        (self.links / 'source').write_bytes(backing.LOWER)
        (self.links / 'source').chmod(0o666)
        os.link(self.links / 'source', self.links / 'alias')

    def invoke(self, phase, case, passes=True, uid=None):
        def ordinary_child():
            os.setgroups([])
            os.setgid(self.gid)
            os.setuid(self.uid)
        selected = self.links if case == 'copy-up-links' else self.lower
        result = subprocess.run([str(self.binary), phase, case, str(self.root), str(selected),
            str(self.uid if uid is None else uid), str(self.gid), *map(str, self.lower_owner)],
            text=True, capture_output=True, timeout=5,
            preexec_fn=ordinary_child if os.geteuid() == 0 else None)
        output = result.stdout + result.stderr
        if passes:
            self.assertEqual(result.returncode, 0, output)
            self.assertNotIn('COPY_UP_OBJECT', output)
            self.assertRegex(output, rf'case={case} phase={phase} checks=[1-9][0-9]* failures=0')
            self.assertNotIn('FAIL:', output)
        else:
            self.assertNotEqual(result.returncode, 0, output)
            self.assertIn('FAIL:', output)
        return result

    def test_real_native_prepare_and_verify(self):
        for case in ('persistence', 'copy-up', 'copy-up-links'):
            prepared = self.invoke('prepare', case)
            self.invoke('verify', case)
            if case == 'copy-up-links':
                output = prepared.stdout
                markers = ['COPY_UP_LINKS checkpoint=preconditions-passed',
                           'COPY_UP_LINKS checkpoint=write-completed',
                           'COPY_UP_LINKS checkpoint=rename-completed']
                self.assertEqual([output.index(marker) for marker in markers],
                                 sorted(output.index(marker) for marker in markers))

    def test_missing_preparation_is_not_success(self):
        for case in ('persistence', 'copy-up', 'copy-up-links'):
            self.invoke('verify', case, False)

    def test_wrong_entry_identity_stops_before_mutation(self):
        self.invoke('prepare', 'persistence', False, uid=self.uid + 1)
        self.assertFalse(self.root.exists())

    def test_existing_persistence_root_is_not_overwritten(self):
        self.invoke('prepare', 'persistence')
        self.invoke('prepare', 'persistence', False)
        self.invoke('verify', 'persistence')

    def test_changed_mode_is_detected(self):
        self.invoke('prepare', 'persistence')
        (self.root / 'renamed').chmod(0o600)
        self.invoke('verify', 'persistence', False)

    def test_split_hardlink_identity_is_detected(self):
        self.invoke('prepare', 'persistence')
        alias = self.root / 'alias'
        alias.unlink()
        shutil.copyfile(self.root / 'renamed', alias)
        if os.geteuid() == 0:
            os.chown(alias, self.uid, self.gid)
        alias.chmod(0o440)
        self.invoke('verify', 'persistence', False)

    def test_single_copy_up_rejects_alias_before_writing(self):
        alias = self.case / 'extra'
        os.link(self.lower, alias)
        self.invoke('prepare', 'copy-up', False)
        self.assertEqual(alias.read_bytes(), backing.LOWER)

    def test_bad_lower_bytes_stop_before_any_writable_open(self):
        self.binary = self.case / 'inspect-before-write'
        subprocess.run([os.environ.get('CC', 'cc'), '-std=c11', '-Wall', '-Wextra', '-Werror',
                        str(ROOT / 'ownership-persistence.c'), '-Wl,--wrap=open,--wrap=openat',
                        '-x', 'c', '-', '-o', str(self.binary)], text=True, check=True, input=r"""
#include <fcntl.h>
#include <unistd.h>
int __real_open(const char *, int, ...);
int __real_openat(int, const char *, int, ...);
static void check_open(int flags) {
    if ((flags & O_ACCMODE) != O_RDONLY || (flags & O_CREAT))
        _exit(91);
}
int __wrap_open(const char *name, int flags, ...) {
    check_open(flags);
    return __real_open(name, flags);
}
int __wrap_openat(int dir, const char *name, int flags, ...) {
    check_open(flags);
    return __real_openat(dir, name, flags);
}
""")
        for case, path in [('copy-up', self.lower), ('copy-up-links', self.links / 'source')]:
            with self.subTest(case=case):
                path.write_bytes(b'wrong bytes')
                result = self.invoke('prepare', case, False)
                self.assertEqual(result.returncode, 1)
                self.assertIn('FAIL: file contents and length remain exact', result.stdout)
                self.assertEqual(path.read_bytes(), b'wrong bytes')
                self.assertFalse((self.links / 'renamed').exists())

    def test_corrupt_copy_up_bytes_are_detected(self):
        self.invoke('prepare', 'copy-up')
        self.lower.write_bytes(b'wrong bytes\n')
        self.invoke('verify', 'copy-up', False)

    def test_copy_up_does_not_follow_a_symlink(self):
        original = self.lower.with_name('original')
        self.lower.rename(original)
        self.lower.symlink_to(original.name)
        self.invoke('prepare', 'copy-up', False)
        self.assertEqual(original.read_bytes(), backing.LOWER)

    def test_wrong_parent_mode_stops_before_writing_valid_lower_pair(self):
        self.links.chmod(0o755)
        before = [(path.stat(), path.read_bytes()) for path in
                  (self.links / 'source', self.links / 'alias')]
        result = self.invoke('prepare', 'copy-up-links', False)
        self.assertIn('COPY_UP_OBJECT parent path', result.stdout)
        self.assertIn('COPY_UP_OBJECT parent fd', result.stdout)
        self.assertNotIn('one trusted lower hard link opens for an ordinary write', result.stdout)
        self.assertNotIn('the second hard link can be renamed', result.stdout)
        for name, (original, payload) in zip(('source', 'alias'), before):
            path = self.links / name
            state = path.stat()
            self.assertEqual((state.st_dev, state.st_ino, state.st_nlink, state.st_mtime_ns),
                             (original.st_dev, original.st_ino, original.st_nlink, original.st_mtime_ns))
            self.assertEqual(path.read_bytes(), payload)
        self.assertFalse((self.links / 'renamed').exists())

    def test_lower_copies_do_not_replace_a_hard_link(self):
        (self.links / 'alias').unlink()
        shutil.copyfile(self.links / 'source', self.links / 'alias')
        (self.links / 'alias').chmod(0o666)
        self.invoke('prepare', 'copy-up-links', False)
        self.assertEqual((self.links / 'source').read_bytes(), backing.LOWER)
        self.assertFalse((self.links / 'renamed').exists())

    def test_failed_owner_reports_both_views_before_mutation(self):
        self.lower_owner = (self.lower_owner[0] + 1, self.lower_owner[1])
        for case, files in [('copy-up', [('single', self.lower)]),
                            ('copy-up-links', [('source', self.links / 'source'),
                                               ('alias', self.links / 'alias')])]:
            with self.subTest(case=case):
                result = self.invoke('prepare', case, False)
                for label, path in files:
                    info = path.stat()
                    for view in ('path', 'fd'):
                        self.assertIn(f'COPY_UP_OBJECT {label} {view} dev={info.st_dev} '
                                      f'ino={info.st_ino} uid={info.st_uid} gid={info.st_gid} '
                                      f'mode=0666 links={info.st_nlink}', result.stdout)
                    self.assertEqual(path.read_bytes(), backing.LOWER)
                self.assertFalse((self.links / 'renamed').exists())

    def test_lower_owner_or_mode_precondition_prevents_write(self):
        (self.links / 'source').chmod(0o644)
        self.invoke('prepare', 'copy-up-links', False)
        self.assertEqual((self.links / 'source').read_bytes(), backing.LOWER)
        self.assertTrue((self.links / 'alias').exists())

    def test_changed_metadata_on_writable_open_stops_before_mutation(self):
        # Model a changed upper mode only on the newly opened writable fd.
        # The real lower path and read-only observations must pass first.
        self.binary = self.work / 'changed-mode'
        subprocess.run([os.environ.get('CC', 'cc'), '-std=c11', '-Wall', '-Wextra', '-Werror',
                        str(ROOT / 'ownership-persistence.c'), '-Wl,--wrap=fstat',
                        '-x', 'c', '-', '-o', str(self.binary)], text=True, check=True, input=r"""
#include <fcntl.h>
#include <sys/stat.h>
int __real_fstat(int, struct stat *);
int __wrap_fstat(int fd, struct stat *s) {
    int result = __real_fstat(fd, s);
    if (!result && (fcntl(fd, F_GETFL) & O_ACCMODE) == O_RDWR)
        s->st_mode &= ~S_IWOTH;
    return result;
}
""")
        for case, path in [('copy-up', self.lower), ('copy-up-links', self.links / 'source')]:
            with self.subTest(case=case):
                result = self.invoke('prepare', case, False)
                self.assertIn('PASS: ownership and mode match the independent expectation', result.stdout)
                self.assertIn('FAIL: descriptor and path identify the same object', result.stdout)
                self.assertEqual(path.read_bytes(), backing.LOWER)
                self.assertTrue((self.links / 'alias').samefile(self.links / 'source'))
                self.assertFalse((self.links / 'renamed').exists())

    def test_parent_path_disagreement_stops_before_copy_up(self):
        self.binary = self.work / 'changed-parent'
        subprocess.run([os.environ.get('CC', 'cc'), '-std=c11', '-Wall', '-Wextra', '-Werror',
                        str(ROOT / 'ownership-persistence.c'), '-Wl,--wrap=lstat',
                        '-x', 'c', '-', '-o', str(self.binary)], text=True, check=True, input=r"""
#include <sys/stat.h>
int __real_lstat(const char *, struct stat *);
int __wrap_lstat(const char *path, struct stat *s) {
    int result = __real_lstat(path, s);
    if (!result && S_ISDIR(s->st_mode))
        s->st_uid++;
    return result;
}
""")
        result = self.invoke('prepare', 'copy-up-links', False)
        self.assertIn('FAIL: copy-up parent path and descriptor agree', result.stdout)
        self.assertIn('COPY_UP_LINKS checkpoint=precondition-rejected', result.stdout)
        self.assertNotIn('COPY_UP_LINKS checkpoint=write-completed', result.stdout)
        self.assertNotIn('COPY_UP_LINKS checkpoint=rename-completed', result.stdout)
        self.assertIn('COPY_UP_OBJECT parent path ', result.stdout)
        self.assertIn('COPY_UP_OBJECT parent fd ', result.stdout)
        self.assertEqual((self.links / 'source').read_bytes(), backing.LOWER)
        self.assertTrue((self.links / 'alias').samefile(self.links / 'source'))
        self.assertFalse((self.links / 'renamed').exists())

    def test_nonwritable_parent_does_not_qualify_ordinary_rename(self):
        self.links.chmod(0o555)
        result = self.invoke('prepare', 'copy-up-links', False)
        self.assertIn('PASS: copy-up parent path and descriptor agree', result.stdout)
        self.assertIn('COPY_UP_OBJECT parent path ', result.stdout)
        self.assertIn('COPY_UP_OBJECT parent fd ', result.stdout)
        self.assertEqual((self.links / 'source').read_bytes(), backing.LOWER)

    def test_preexisting_rename_destination_is_not_overwritten(self):
        (self.links / 'renamed').write_bytes(b'preexisting destination\n')
        self.invoke('prepare', 'copy-up-links', False)
        self.assertEqual((self.links / 'renamed').read_bytes(), b'preexisting destination\n')
        self.assertEqual((self.links / 'source').read_bytes(), backing.LOWER)

    def test_restart_replaced_hard_link_is_rejected(self):
        self.invoke('prepare', 'copy-up-links')
        (self.links / 'renamed').unlink()
        shutil.copyfile(self.links / 'source', self.links / 'renamed')
        (self.links / 'renamed').chmod(0o666)
        self.invoke('verify', 'copy-up-links', False)

    def test_restart_missing_or_symlink_alias_is_rejected(self):
        self.invoke('prepare', 'copy-up-links')
        (self.links / 'renamed').unlink()
        self.invoke('verify', 'copy-up-links', False)
        (self.links / 'renamed').symlink_to('source')
        self.invoke('verify', 'copy-up-links', False)

    def test_restart_changed_bytes_or_old_name_is_rejected(self):
        self.invoke('prepare', 'copy-up-links')
        (self.links / 'source').write_bytes(b'wrong bytes\n')
        self.invoke('verify', 'copy-up-links', False)
        (self.links / 'source').write_bytes(backing.CHANGED)
        (self.links / 'alias').write_bytes(b'old name returned\n')
        self.invoke('verify', 'copy-up-links', False)


class BackingReceipts(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='ownership-backing-')
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.runtime = self.work / 'runtime'
        self.prefix = self.work / 'prefix'
        self.guest = '/opt/ownership/lower'
        self.lower = self.runtime / self.guest.lstrip('/')
        self.upper = self.prefix / self.guest.lstrip('/')
        self.lower.parent.mkdir(parents=True)
        self.upper.parent.mkdir(parents=True)
        self.lower.write_bytes(backing.LOWER)
        self.lower.chmod(0o666)
        (self.prefix / '.darling-fsmode').write_text('overlayfs\n')
        info = self.lower.stat()
        self.owner = (info.st_uid, info.st_gid)
        self.receipt = backing.snapshot(self.runtime, self.guest, expected_owner=self.owner)
        self.selection = backing.select_mode(self.runtime, self.prefix, self.guest,
                                             self.receipt, expected_owner=self.owner)
        self.upper.write_bytes(backing.CHANGED)

    def verify(self):
        return backing.verify(self.runtime, self.prefix, self.guest, self.receipt, self.selection,
                              expected_owner=self.owner)

    def test_distinct_upper_and_unchanged_lower(self):
        value = self.verify()
        self.assertTrue(value['lower_unchanged'])
        self.assertTrue(value['distinct_upper_present'])
        self.assertFalse(value['guest_ownership_qualified'])

    def test_receipt_uses_held_payload_not_a_second_path_read(self):
        with mock.patch.object(Path, 'read_bytes', side_effect=AssertionError('unexpected path reread')):
            self.assertEqual(backing.snapshot(self.runtime, self.guest,
                expected_owner=self.owner), self.receipt)

    def test_replacement_during_held_payload_read_is_rejected(self):
        publisher = backing.publisher_module()
        hash_descriptor = publisher.hash_descriptor

        def replace_after_read(fd, limit):
            result = hash_descriptor(fd, limit)
            self.lower.rename(self.lower.with_name('old'))
            self.lower.write_bytes(backing.LOWER)
            self.lower.chmod(0o666)
            return result

        with mock.patch.object(publisher, 'hash_descriptor', side_effect=replace_after_read):
            with self.assertRaises(ValueError):
                backing.snapshot(self.runtime, self.guest, expected_owner=self.owner)

    def test_in_place_change_during_held_payload_read_is_rejected(self):
        publisher = backing.publisher_module()
        hash_descriptor = publisher.hash_descriptor

        def change_after_read(fd, limit):
            result = hash_descriptor(fd, limit)
            self.lower.write_bytes(backing.CHANGED)
            return result

        with mock.patch.object(publisher, 'hash_descriptor', side_effect=change_after_read):
            with self.assertRaises(ValueError):
                backing.snapshot(self.runtime, self.guest, expected_owner=self.owner)

    def test_held_metadata_rejects_unbounded_nonregular_and_link_objects(self):
        self.lower.write_bytes(b'x' * 65536)
        with self.assertRaises(ValueError):
            backing.metadata(self.lower)
        self.lower.unlink()
        os.mkfifo(self.lower)
        with self.assertRaises(ValueError):
            backing.metadata(self.lower)
        self.lower.unlink()
        self.lower.symlink_to(self.upper)
        with self.assertRaises(OSError):
            backing.metadata(self.lower)

    def test_single_lower_requires_one_link(self):
        os.link(self.lower, self.lower.with_name('extra'))
        with self.assertRaises(ValueError):
            backing.snapshot(self.runtime, self.guest, expected_owner=self.owner)

    def test_same_bytes_replacement_changes_upper_receipt(self):
        before = self.verify()
        self.upper.rename(self.upper.with_name('original'))
        self.upper.write_bytes(backing.CHANGED)
        self.assertNotEqual(before, self.verify())

    def test_lower_mutation_is_rejected(self):
        self.lower.write_bytes(backing.CHANGED)
        with self.assertRaises(ValueError):
            self.verify()

    def test_lower_inode_replacement_is_rejected(self):
        data = self.lower.read_bytes()
        self.lower.rename(self.lower.with_name('original'))
        self.lower.write_bytes(data)
        self.lower.chmod(0o666)
        with self.assertRaises(ValueError):
            self.verify()

    def test_upper_alias_or_unchanged_content_is_rejected(self):
        self.upper.write_bytes(backing.LOWER)
        with self.assertRaises(ValueError):
            self.verify()
        self.upper.unlink()
        os.link(self.lower, self.upper)
        with self.assertRaises(ValueError):
            self.verify()

    def test_symlink_components_are_rejected(self):
        self.upper.unlink()
        self.upper.symlink_to(self.lower)
        with self.assertRaises(ValueError):
            self.verify()

    def test_copy_mode_or_missing_mode_cannot_claim_copy_up(self):
        mode = self.prefix / '.darling-fsmode'
        mode.write_text('copy\n')
        with self.assertRaises(ValueError):
            self.verify()
        mode.unlink()
        with self.assertRaises(OSError):
            self.verify()

    def test_another_fixture_receipt_is_rejected(self):
        self.receipt['guest'] = '/opt/different/lower'
        with self.assertRaises(ValueError):
            self.verify()

    def test_default_prefix_gets_explicit_selection_before_preparation(self):
        self.upper.unlink()
        mode = self.prefix / '.darling-fsmode'
        mode.unlink()
        result = backing.select_mode(self.runtime, self.prefix, self.guest, self.receipt,
                                     expected_owner=self.owner)
        self.assertEqual(mode.read_text(), 'overlayfs\n')
        self.assertEqual(result['selected_mode'], 'overlayfs')
        self.assertTrue(result['upper_absent_before_preparation'])
        self.assertFalse(result['guest_ownership_qualified'])

    def test_indexed_overlay_requires_read_only_lower_through_verification(self):
        self.upper.unlink()
        mode = self.prefix / '.darling-fsmode'
        mode.write_text('indexed-overlayfs\n')
        def select():
            return backing.select_mode(self.runtime, self.prefix, self.guest,
                                       self.receipt, expected_owner=self.owner)
        with self.assertRaisesRegex(ValueError, 'read-only'):
            select()
        with mock.patch.object(os, 'fstatvfs', return_value=mock.Mock(f_flag=os.ST_RDONLY)):
            mode.write_text(' indexed-overlayfs\n')
            with self.assertRaisesRegex(ValueError, 'exact indexed'):
                select()
            mode.write_text('indexed-overlayfs\n')
            self.selection = select()
            self.upper.write_bytes(backing.CHANGED)
            self.assertEqual(self.verify()['filesystem_mode'], 'indexed-overlayfs')
            stamp = self.prefix / '.darling-image-mirror'
            stamp.touch()
            with self.assertRaisesRegex(ValueError, 'eager mirror'):
                self.verify()
            stamp.unlink()
        with self.assertRaisesRegex(ValueError, 'read-only'):
            self.verify()

    def test_indexed_overlay_refuses_fixture_on_a_different_mount(self):
        mode = self.prefix / '.darling-fsmode'
        mode.write_text('indexed-overlayfs\n')
        publisher = backing.publisher_module()
        actual_mount_id = publisher.mount_id
        fixture_identity = publisher.identity(self.lower.stat())
        def separate_fixture(fd):
            actual = actual_mount_id(fd)
            return actual + 1 if publisher.identity(os.fstat(fd)) == fixture_identity else actual
        with mock.patch.object(os, 'fstatvfs', return_value=mock.Mock(f_flag=os.ST_RDONLY)), \
                mock.patch.object(publisher, 'mount_id', side_effect=separate_fixture):
            with self.assertRaisesRegex(ValueError, 'different lower mount'):
                backing.check_indexed_lower(self.runtime, self.prefix, self.guest, backing.INDEXED)

    def test_indexed_overlay_refuses_replaced_fixture_during_observation(self):
        mode = self.prefix / '.darling-fsmode'
        mode.write_text('indexed-overlayfs\n')
        publisher = backing.publisher_module()
        fixture_identity = publisher.identity(self.lower.stat())
        def replace_on_observe(fd):
            if publisher.identity(os.fstat(fd)) == fixture_identity and not self.lower.with_suffix('.old').exists():
                self.lower.rename(self.lower.with_suffix('.old'))
                self.lower.write_bytes(backing.LOWER)
            return mock.Mock(f_flag=os.ST_RDONLY)
        with mock.patch.object(os, 'fstatvfs', side_effect=replace_on_observe):
            with self.assertRaises(ValueError):
                backing.check_indexed_lower(self.runtime, self.prefix, self.guest, backing.INDEXED)

    def test_indexed_directory_requires_read_only_root_parent_and_leaf_on_recheck(self):
        # The persistent hard-link fixture is a directory, unlike the single
        # copy-up file. Cover every descriptor and a later changed observation
        # without performing any mounts or privileged filesystem operations.
        publisher = backing.publisher_module()
        directory = self.lower.parent
        guest = '/' + directory.relative_to(self.runtime).as_posix()
        identities = {publisher.identity(path.stat()) for path in
                      (self.runtime, directory.parent, directory)}
        self.assertEqual(len(identities), 3)
        for target in (None, *identities):
            for late in (False, True):
                with self.subTest(target=target, late=late):
                    visits = {}
                    def flags(fd):
                        identity = publisher.identity(os.fstat(fd))
                        visits[identity] = visits.get(identity, 0) + 1
                        writable = identity == target and (not late or visits[identity] > 1)
                        return mock.Mock(f_flag=0 if writable else os.ST_RDONLY)
                    with mock.patch.object(os, 'fstatvfs', side_effect=flags):
                        if target is None:
                            backing.require_read_only_lower(self.runtime, guest)
                            self.assertEqual(set(visits), identities)
                            self.assertTrue(all(count >= 2 for count in visits.values()))
                        else:
                            with self.assertRaisesRegex(ValueError, 'read-only'):
                                backing.require_read_only_lower(self.runtime, guest)
                            self.assertGreaterEqual(visits[target], 2 if late else 1)

    def test_indexed_overlay_requires_live_kernel_index_evidence(self):
        mounted = {'mount_id': 44, 'mount_point': str(self.prefix), 'filesystem_type': 'overlay',
                   'mount_source': 'overlay', 'mount_options': 'rw', 'super_options': 'rw,index=on'}
        observation = {'format': 1, 'launcher_mode': 'Root', 'server_pid': 4321,
                       'native_uid': 1001, 'native_gid': 1002, 'observer_userns': [4, 5],
                       'server_userns': [4, 5], 'observer_mountns': [4, 6], 'server_mountns': [4, 7],
                       'mount_owner_matches_userns': True, 'installed_server_matches': True,
                       'prefix_matches': True, 'filesystem_magic': 0x794c7630, 'mount_info': mounted}
        def observe():
            return backing.mounted_observation(json.dumps(observation), self.prefix, 1001, 1002,
                                               'indexed-overlayfs')
        self.assertEqual(observe(), observation)
        for options in ('rw', 'rw,index=off', 'rw,index=on,index=off', 'rw,index=invalid'):
            mounted['super_options'] = options
            with self.subTest(options=options), self.assertRaises(ValueError):
                observe()

    def test_mode_selection_rejects_an_eagerly_copied_upper(self):
        with self.assertRaisesRegex(ValueError, 'absent upper'):
            backing.select_mode(self.runtime, self.prefix, self.guest, self.receipt,
                                expected_owner=self.owner)

    def test_existing_copy_preference_is_preserved_and_rejected(self):
        self.upper.unlink()
        mode = self.prefix / '.darling-fsmode'
        mode.write_text('copy\n')
        with self.assertRaisesRegex(ValueError, 'non-overlay'):
            backing.select_mode(self.runtime, self.prefix, self.guest, self.receipt,
                                expected_owner=self.owner)
        self.assertEqual(mode.read_text(), 'copy\n')

    def test_selection_from_another_prefix_is_rejected(self):
        self.selection['prefix'] = str(self.work / 'other-prefix')
        with self.assertRaises(ValueError):
            self.verify()


class LinkBackingReceipts(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='ownership-link-backing-')
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.runtime, self.prefix = self.work / 'runtime', self.work / 'prefix'
        self.guest = '/opt/darling-ownership-contracts/links'
        self.lower = self.runtime / self.guest.lstrip('/')
        self.upper = self.prefix / self.guest.lstrip('/')
        fixture.create_lower_fixture(self.lower.parent, backing.LOWER)
        self.upper.mkdir(parents=True)
        (self.prefix / '.darling-fsmode').write_text('overlayfs\n')
        self.owner = (os.getuid(), os.getgid())
        self.mode = {'selected_mode': 'overlayfs', 'prefix': str(self.prefix),
                     'guest_ownership_qualified': False}
        self.receipt = backing.snapshot_links(self.runtime, self.guest, expected_owner=self.owner)
        self.selection = backing.select_links(self.runtime, self.prefix, self.guest, self.receipt,
                                              self.mode, expected_owner=self.owner)
        (self.upper / 'source').write_bytes(backing.CHANGED)
        os.link(self.upper / 'source', self.upper / 'renamed')

    def verify(self):
        return backing.verify_links(self.runtime, self.prefix, self.guest, self.receipt,
                                    self.selection, self.mode, expected_owner=self.owner)

    def test_rehashed_guest_identity_or_admission_change_is_rejected(self):
        for field in ('uid', 'gid', 'mode', 'runtime_admitted'):
            evidence = dict(self.receipt['declarations'])
            catalog = json.loads(evidence['catalog'])
            if field == 'runtime_admitted':
                catalog[field] = True
            else:
                catalog['entries'][0][field] = '0755' if field == 'mode' else 501
            evidence['catalog'] = json.dumps(catalog)
            digest = hashlib.sha256(evidence['catalog'].encode()).hexdigest()
            evidence['generation'] = f'darling-guest-metadata-generation 1\n{digest} ownership.json\n'
            payloads = json.loads(evidence['payloads'])
            payloads['declarations'] = hashlib.sha256(evidence['generation'].encode()).hexdigest()
            evidence['payloads'] = json.dumps(payloads)
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'declaration'):
                backing.check_declarations(evidence)

    def test_complete_data_tree_and_alias_group(self):
        evidence = self.receipt['declarations']
        declared = backing.check_declarations(evidence)
        self.assertEqual(declared['root']['mode'], '0755')
        self.assertEqual(set(declared['entries']), {'lower', 'links', 'links/source', 'links/alias'})
        self.assertEqual(evidence['regular_aliases'], [['links/alias', 'links/source']])
        with self.assertRaisesRegex(ValueError, 'alias declaration'):
            backing.check_declarations(dict(evidence, regular_aliases=[['links/alias', 'lower']]))

    def test_lower_tree_cannot_include_an_undeclared_probe(self):
        (self.lower.parent / 'ownership-persistence').write_bytes(b'unexpected')
        with self.assertRaises(ValueError):
            self.verify()

    def test_replaced_root_does_not_inherit_the_original_receipt(self):
        root = self.lower.parent
        original = self.work / 'original'
        root.rename(original)
        root.mkdir()
        root.chmod(0o755)
        for name in ('lower', 'links'):
            (original / name).rename(root / name)
        with self.assertRaises(ValueError):
            self.verify()

    def test_root_mode_is_independent_of_link_directory(self):
        self.lower.parent.chmod(0o777)
        with self.assertRaisesRegex(ValueError, 'root mode'):
            self.verify()

    def test_all_native_modes_are_checked_against_declarations(self):
        for path, mode in ((self.lower, 0o777), (self.lower.parent / 'lower', 0o666),
                           (self.lower / 'source', 0o666)):
            with self.subTest(path=path):
                path.chmod(0o755 if mode == 0o777 else 0o644)
                try:
                    with self.assertRaisesRegex(ValueError, 'fixture .* mode'):
                        self.verify()
                finally:
                    path.chmod(mode)

    def test_alias_observation_must_agree_within_inventory(self):
        publisher = backing.publisher_module()
        inventory = publisher.inventory
        def inconsistent(*args, **kwargs):
            rows = inventory(*args, **kwargs)
            native = rows['links/alias']['native']
            rows['links/alias']['native'] = (*native[:-1], native[-1] + 1)
            return rows
        with mock.patch.object(publisher, 'inventory', side_effect=inconsistent):
            with self.assertRaisesRegex(ValueError, 'observations differ'):
                self.verify()

    def test_link_receipt_uses_inventory_without_a_second_file_observation(self):
        with mock.patch.object(backing, 'link_pair', side_effect=AssertionError('duplicate lower read')):
            result = backing.snapshot_links(self.runtime, self.guest, expected_owner=self.owner)
        self.assertEqual(result, self.receipt)
        self.assertFalse(result['guest_ownership_qualified'])

    def test_single_payload_alias_outside_the_subtree_is_rejected(self):
        os.link(self.lower.parent / 'lower', self.work / 'external')
        with self.assertRaisesRegex(ValueError, 'hard-link topology'):
            self.verify()

    def test_single_lower_payload_is_bound_to_the_same_generation(self):
        (self.lower.parent / 'lower').write_bytes(backing.CHANGED)
        with self.assertRaisesRegex(ValueError, 'payload inventory'):
            self.verify()

    def test_real_distinct_upper_hard_links_and_unchanged_lower(self):
        result = self.verify()
        self.assertTrue(result['distinct_upper_pair_present'])
        self.assertTrue(result['lower_unchanged'])
        self.assertEqual(result['upper']['source'], result['upper']['renamed'])
        self.assertFalse(result['guest_ownership_qualified'])

    def test_additional_native_index_link_is_not_a_guest_alias(self):
        os.link(self.upper / 'source', self.prefix / 'native-index-entry')
        result = self.verify()
        self.assertEqual(result['upper']['source']['st_nlink'], 3)
        self.assertFalse(result['guest_ownership_qualified'])

    def test_two_identical_upper_copies_cannot_claim_alias_preservation(self):
        (self.upper / 'renamed').unlink()
        shutil.copyfile(self.upper / 'source', self.upper / 'renamed')
        with self.assertRaisesRegex(ValueError, 'two hard links'):
            self.verify()

    def test_an_unchanged_alias_cannot_claim_copy_up(self):
        (self.upper / 'source').write_bytes(backing.LOWER)
        with self.assertRaises(ValueError):
            self.verify()

    def test_replaced_lower_pair_is_rejected_even_with_same_bytes(self):
        (self.lower / 'source').rename(self.lower / 'old')
        (self.lower / 'alias').unlink()
        (self.lower / 'source').write_bytes(backing.LOWER)
        (self.lower / 'source').chmod(0o666)
        os.link(self.lower / 'source', self.lower / 'alias')
        with self.assertRaises(ValueError):
            self.verify()

    def test_native_lower_owner_mode_and_pair_are_required(self):
        with self.assertRaises(ValueError):
            backing.snapshot_links(self.runtime, self.guest, expected_owner=(self.owner[0] + 1, self.owner[1]))
        (self.lower / 'source').chmod(0o644)
        with self.assertRaises(ValueError):
            self.verify()

    def test_missing_or_symlink_upper_alias_is_rejected(self):
        (self.upper / 'renamed').unlink()
        with self.assertRaises(OSError):
            self.verify()
        (self.upper / 'renamed').symlink_to('source')
        with self.assertRaises(ValueError):
            self.verify()

    def test_upper_alias_to_lower_does_not_qualify(self):
        for name in ('source', 'renamed'):
            (self.upper / name).unlink()
            os.link(self.lower / 'source', self.upper / name)
        with self.assertRaises(ValueError):
            self.verify()

    def test_unmirrored_parent_has_the_same_file_selection_requirements(self):
        (self.upper / 'source').unlink()
        (self.upper / 'renamed').unlink()
        self.upper.rmdir()
        selection = backing.select_links(self.runtime, self.prefix, self.guest, self.receipt,
                                         self.mode, expected_owner=self.owner)
        self.assertEqual(selection, self.selection)
        self.assertFalse(selection['guest_ownership_qualified'])

    def test_initial_parent_observation_distinguishes_uncreated_prefix_and_upper(self):
        prefix = self.work / 'not-started'
        before = backing.observe_link_parent(self.runtime, prefix, self.guest)
        self.assertFalse(before['prefix_present'])
        self.assertIsNone(before['upper_parent'])
        self.assertFalse(prefix.exists())
        prefix.mkdir()
        empty = backing.observe_link_parent(self.runtime, prefix, self.guest)
        self.assertTrue(empty['prefix_present'])
        self.assertIsNone(empty['upper_parent'])
        directory = prefix / self.guest.lstrip('/')
        directory.mkdir(parents=True)
        directory.chmod(0o777)
        original = directory.stat()
        after = backing.observe_link_parent(self.runtime, prefix, self.guest)
        self.assertEqual(before['lower_parent'], after['lower_parent'])
        self.assertEqual(after['upper_parent']['st_ino'], original.st_ino)
        self.assertEqual(after['upper_parent']['st_mode'], original.st_mode)
        self.assertFalse(after['guest_ownership_qualified'])
        self.assertEqual(list(directory.iterdir()), [])

    def test_initial_parent_observation_refuses_symlink_and_non_directory(self):
        prefix = self.work / 'not-started'
        prefix.symlink_to(self.prefix, target_is_directory=True)
        with self.assertRaises(ValueError):
            backing.observe_link_parent(self.runtime, prefix, self.guest)
        prefix.unlink()
        directory = prefix / self.guest.lstrip('/')
        directory.parent.mkdir(parents=True)
        directory.symlink_to(self.upper, target_is_directory=True)
        with self.assertRaises(ValueError):
            backing.observe_link_parent(self.runtime, prefix, self.guest)
        directory.unlink()
        directory.write_text('not a directory')
        with self.assertRaises(OSError):
            backing.observe_link_parent(self.runtime, prefix, self.guest)

    def test_stopped_parent_observation_does_not_change_selection(self):
        (self.upper / 'source').unlink()
        (self.upper / 'renamed').unlink()
        original = self.upper.stat()
        for present in (True, False):
            with self.subTest(present=present):
                if not present:
                    self.upper.rmdir()
                output = io.StringIO()
                with contextlib.redirect_stderr(output):
                    selection = backing.select_links(self.runtime, self.prefix, self.guest,
                        self.receipt, self.mode, expected_owner=self.owner)
                self.assertEqual(selection, self.selection)
                expected = int(bool(os.statvfs(self.lower).f_flag & os.ST_RDONLY))
                self.assertIn(f'COPY_UP_LOWER_PARENT native_mount_read_only={expected}', output.getvalue())
                self.assertIn('COPY_UP_PARENT upper=' + ('present' if present else 'absent'),
                              output.getvalue())
                if present:
                    current = self.upper.stat()
                    self.assertEqual((current.st_dev, current.st_ino, current.st_mode),
                                     (original.st_dev, original.st_ino, original.st_mode))
                else:
                    self.assertFalse(self.upper.exists())
                self.assertFalse(selection['guest_ownership_qualified'])
                self.assertEqual(backing.snapshot_links(self.runtime, self.guest,
                                 expected_owner=self.owner), self.receipt)

    def test_initial_upper_presence_and_mode_changes_are_rejected(self):
        with self.assertRaisesRegex(ValueError, 'absent upper'):
            backing.select_links(self.runtime, self.prefix, self.guest, self.receipt,
                                 self.mode, expected_owner=self.owner)
        (self.prefix / '.darling-fsmode').write_text('copy\n')
        with self.assertRaises(ValueError):
            self.verify()

    def test_receipts_from_other_fixture_or_selection_are_rejected(self):
        self.selection['guest'] = '/opt/other/links'
        with self.assertRaises(ValueError):
            self.verify()
        self.selection['guest'] = self.guest
        self.mode['unrecorded_change'] = True
        with self.assertRaises(ValueError):
            self.verify()


class IndexedStartup(unittest.TestCase):
    def run_profile(self, fault='', event='push', ref='refs/heads/work/sudo-managed-exec'):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            prefix = work / 'prefix'
            if fault == 'existing':
                prefix.mkdir()
            launcher = work / 'darling'
            launcher.write_text('#!/bin/bash\nset -eu\n[[ $1 == prefix && $2 == create && $3 == --prefix ]]\n'
                                'mkdir -m700 "$4"\necho create\n')
            launcher.chmod(0o755)
            source = (ROOT.parent / 'run-privilege-contracts.sh').read_text()
            fragment = source[source.index('indexed_mount_id='):source.index('cleanup() {')]
            fragment = fragment.replace('/usr/bin/darling', str(launcher))
            script = '''set -euo pipefail
launcher=$1
DPREFIX=$2
fault=$3
GITHUB_REF=$5
GITHUB_EVENT_NAME=$4
DARLING_ROOT=/usr/libexec/darling
ownership_build_status=0
realpath() { echo "$DARLING_ROOT"; }
awk() { [[ $fault != mounted ]]; }
sudo() {
    if [[ $2 == /usr/bin/mount && $3 == -o ]]; then [[ $4 == remount,bind,ro,nosuid,nodev ]] || return 1; fi
    echo "$2 $3";
}
findmnt() {
    if [[ $* == *"-O "* ]]; then
        [[ $* == *"-O ro,nosuid,nodev"* ]] || return 1
        [[ $fault != writable ]] || return 1
    fi
    echo "${mount_id:-42}"
}
assert_stopped() { [[ $(cat "$DPREFIX/.darling-fsmode") == indexed-overlayfs ]]; echo stopped; }
''' + fragment + '''
prepare_indexed_start
if [[ $fault == changed ]]; then mount_id=43; fi
release_indexed_start
'''
            return subprocess.run(['bash', '-c', script, 'test', str(launcher), str(prefix), fault, event, ref],
                                  text=True, capture_output=True, timeout=10)

    def test_failed_cleanup_cannot_publish_stopped(self):
        source = (ROOT.parent / 'run-privilege-contracts.sh').read_text()
        fragment = source[source.index('release_indexed_start() {'):source.index('trap cleanup EXIT')]
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            (work / 'results').mkdir()
            output = work / 'output'
            script = '''set -euo pipefail
work=$1
SUDO_DARLING_EXPERIMENT=$work
GITHUB_OUTPUT=$work/output
started=false
indexed_mount_id=$2
findmnt() { echo 42; }
sudo() { echo release; return "$release_status"; }
survivors=$3
release_status=$4
assert_stopped() { return "$survivors"; }
''' + fragment + 'cleanup\n'
            for identity, survivors, release, expected in (
                    ('unconfirmed', 0, 0, ''), ('42', 1, 0, ''), ('42', 0, 1, 'release')):
                with self.subTest(identity=identity, survivors=survivors, release=release):
                    result = subprocess.run(['bash', '-c', script, 'test', tmp, identity, str(survivors),
                                             str(release)], capture_output=True, text=True, timeout=10)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout.strip(), expected)
                    self.assertFalse(output.exists())

    def test_prepare_stopped_prefix_and_release_matching_mount(self):
        result = self.run_profile()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [
            '/usr/bin/mount --bind', '/usr/bin/mount -o', 'Indexed startup lower mount 42 observed read-only, nosuid, nodev',
            'create', 'stopped', '/usr/bin/umount /usr/libexec/darling'])

    def test_dispatch_is_limited_to_active_sudo_branch(self):
        result = self.run_profile(event='workflow_dispatch')
        self.assertEqual(result.returncode, 0, result.stderr)
        for ref in ('refs/heads/work/credential-consolidation', 'refs/heads/main'):
            with self.subTest(ref=ref):
                result = self.run_profile(event='workflow_dispatch', ref=ref)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn('/usr/bin/mount', result.stdout)

    def test_conflicts_do_not_overwrite_a_prefix_or_release_a_different_mount(self):
        for fault in ('existing', 'mounted', 'writable', 'changed'):
            with self.subTest(fault=fault):
                result = self.run_profile(fault)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn('/usr/bin/umount', result.stdout)
                if fault != 'changed':
                    self.assertNotIn('create', result.stdout)
                if fault in ('existing', 'mounted'):
                    self.assertNotIn('/usr/bin/mount', result.stdout)


class InitialParentSequence(unittest.TestCase):
    """The initial observation must bracket only first startup, not later suites."""

    def run_initial(self, *, ownership_build_status=0, observe_status=0, startup_status=0):
        with tempfile.TemporaryDirectory(prefix='ownership-initial-sequence-') as tmp:
            work = Path(tmp)
            (work / 'logs').mkdir()
            (work / 'contracts').mkdir()
            runner = work / 'contracts/run-contract.sh'
            runner.write_text('#!/bin/bash\nprintf "startup\\n" >>"$EVENTS"\nexit "$STARTUP_STATUS"\n')
            runner.chmod(0o755)
            source = (ROOT.parent / 'run-privilege-contracts.sh').read_text()
            fragment = source[source.index('observe_initial_ownership_parent() {'):
                              source.index('# These public-API cases')]
            script = '''set -euo pipefail
work=$1
contracts=$work/contracts
recipe=$work/recipe
launcher=/mock/launcher
DARLING_ROOT=$work/runtime
DPREFIX=$work/prefix
ownership_guest_dir=/opt/darling-ownership-contracts
ownership_build_status=$OWNERSHIP_BUILD_STATUS
python3() { printf 'observe\\n' >>"$EVENTS"; return "$OBSERVE_STATUS"; }
''' + fragment
            environment = dict(os.environ, EVENTS=str(work / 'events'),
                               OWNERSHIP_BUILD_STATUS=str(ownership_build_status),
                               OBSERVE_STATUS=str(observe_status), STARTUP_STATUS=str(startup_status))
            result = subprocess.run(['bash', '-c', script, 'initial', str(work)],
                                    env=environment, text=True, capture_output=True, timeout=5)
            return result, (work / 'events').read_text().splitlines()

    def test_initial_observations_bracket_first_start(self):
        result, events = self.run_initial()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, ['observe', 'startup', 'observe'])
        self.assertIn('before-first-start', result.stdout)
        self.assertIn('after-first-start', result.stdout)

    def test_missing_diagnostics_do_not_change_startup_outcome(self):
        result, events = self.run_initial(observe_status=1)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, ['observe', 'startup', 'observe'])
        self.assertEqual(result.stdout.count('unavailable'), 2)
        result, events = self.run_initial(startup_status=7)
        self.assertEqual(result.returncode, 7)
        self.assertEqual(events, ['observe', 'startup'])
        result, events = self.run_initial(ownership_build_status=1)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, ['startup'])


class Sequence(unittest.TestCase):
    """Execute the actual shell orchestration with named native test doubles."""
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='ownership-sequence-')
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        for name in ('logs', 'results', 'contracts'):
            (self.work / name).mkdir()
        runner = self.work / 'contracts/run-contract.sh'
        runner.write_text('''#!/bin/bash
set -eu
if [[ $2 == /usr/bin/id ]]; then
    printf 'restart\\n' >>"$EVENTS"
    if [[ -v DARLING_NOOVERLAYFS ]]; then exit 99; fi
    exit "${RESTART_FAILURE:-0}"
fi
[[ $2 == /opt/ownership-probe/ownership-persistence ]] || exit 98
printf 'prepare:%s\\n' "$4" >>"$EVENTS"
if [[ $4 == copy-up ]]; then exit "${PREPARE_FAILURE:-0}"; fi
if [[ $4 == copy-up-links ]]; then exit "${LINKS_PREPARE_FAILURE:-0}"; fi
''')
        runner.chmod(0o755)
        source = (ROOT.parent / 'run-privilege-contracts.sh').read_text()
        self.functions = source[source.index('stop_ownership() {'):source.index('\nownership_status=0\n')]
        self.unset = next(line for line in source.splitlines() if line.startswith('unset '))

    def run_sequence(self, **faults):
        script = self.work / 'sequence.sh'
        script.write_text('''#!/bin/bash
set -euo pipefail
work=$1
SUDO_DARLING_EXPERIMENT=$work
contracts=$work/contracts
recipe=$work/recipe
DARLING_ROOT=$work/runtime
DPREFIX=$work/prefix
launcher=/native-test-double
ownership_guest_dir=/opt/ownership
ownership_probe_dir=/opt/ownership-probe
ownership_root=/private/var/tmp/ownership
host_uid=101
host_gid=202
GITHUB_SHA=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
GITHUB_RUN_ID=123
GITHUB_RUN_ATTEMPT=1
ownership_build_status=0
started=true
backing_calls=0
links_backing_calls=0
timeout() { printf 'stop\\n' >>"$EVENTS"; return "${STOP_FAILURE:-0}"; }
assert_stopped() { printf 'survivors\\n' >>"$EVENTS"; return "${SURVIVOR_FAILURE:-0}"; }
python3() {
    if [[ $2 == select-mode ]]; then
        printf 'mode-selection\\n' >>"$EVENTS"
        return "${SELECTION_FAILURE:-0}"
    fi
    if [[ $2 == select-links ]]; then
        printf 'links-selection\\n' >>"$EVENTS"
        return "${LINKS_SELECTION_FAILURE:-0}"
    fi
    if [[ $2 == observe-mount ]]; then
        printf 'mount-%s\\n' "${@: -1}" >>"$EVENTS"
        return "${MOUNT_FAILURE:-0}"
    fi
    if [[ $2 == verify-links ]]; then
        printf 'links-backing\\n' >>"$EVENTS"
        links_backing_calls=$((links_backing_calls + 1))
        if (( links_backing_calls == 1 )); then return "${LINKS_BACKING_FAILURE:-0}"; fi
        return 0
    fi
    printf 'backing\\n' >>"$EVENTS"
    backing_calls=$((backing_calls + 1))
    if (( backing_calls == 1 )); then return "${BACKING_FAILURE:-0}"; fi
}
cmake() { printf 'configure\\n' >>"$EVENTS"; return "${CONFIGURE_FAILURE:-0}"; }
ctest() { printf 'ctest\\n' >>"$EVENTS"; return "${CTEST_FAILURE:-0}"; }
''' + self.unset + '\n' + self.functions + '''
result=0
run_ownership_sequence || result=$?
printf '%s\\n' "$started" >"$work/started"
exit "$result"
''')
        environment = {key: value for key, value in os.environ.items() if not key.endswith('_FAILURE')}
        environment.update({key.upper() + '_FAILURE': str(value) for key, value in faults.items()})
        environment['EVENTS'] = str(self.work / 'events')
        environment['DARLING_NOOVERLAYFS'] = '1'
        result = subprocess.run(['bash', str(script), str(self.work)], text=True,
                                capture_output=True, env=environment, timeout=5)
        self.events = (self.work / 'events').read_text().splitlines()
        self.started = (self.work / 'started').read_text().strip()
        return result

    def test_exact_preparation_stop_restart_verification_order(self):
        result = self.run_sequence()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.events, ['stop', 'survivors', 'mode-selection', 'links-selection', 'restart',
            'mount-startup', 'prepare:persistence', 'prepare:copy-up', 'prepare:copy-up-links', 'stop', 'survivors',
            'backing', 'links-backing', 'restart', 'mount-restarted', 'configure', 'ctest',
            'stop', 'survivors', 'backing', 'links-backing'])
        self.assertEqual(self.started, 'false')

    def test_failed_preparation_is_retained_after_later_success(self):
        self.assertNotEqual(self.run_sequence(prepare=1).returncode, 0)
        self.assertIn('ctest', self.events)
        self.assertEqual(self.started, 'false')

    def test_failed_link_preparation_is_retained_after_later_success(self):
        self.assertNotEqual(self.run_sequence(links_prepare=1).returncode, 0)
        self.assertIn('ctest', self.events)
        self.assertEqual(self.started, 'false')

    def test_failed_link_selection_prevents_guest_mutation(self):
        self.assertNotEqual(self.run_sequence(links_selection=1).returncode, 0)
        self.assertNotIn('restart', self.events)
        self.assertEqual(self.started, 'false')

    def test_unavailable_mount_observation_does_not_hide_guest_or_cleanup_results(self):
        self.assertNotEqual(self.run_sequence(mount=2).returncode, 0)
        self.assertIn('prepare:copy-up-links', self.events)
        self.assertIn('ctest', self.events)
        self.assertEqual(self.started, 'false')

    def test_failed_mode_selection_prevents_preparation_and_startup(self):
        self.assertNotEqual(self.run_sequence(selection=1).returncode, 0)
        self.assertNotIn('restart', self.events)
        self.assertNotIn('prepare:persistence', self.events)
        self.assertEqual(self.started, 'false')

    def test_failed_shutdown_prevents_host_prefix_inspection_and_restart(self):
        self.assertNotEqual(self.run_sequence(stop=1).returncode, 0)
        self.assertNotIn('backing', self.events)
        self.assertNotIn('restart', self.events)
        self.assertEqual(self.started, 'true')

    def test_survivors_prevent_restart(self):
        self.assertNotEqual(self.run_sequence(survivor=1).returncode, 0)
        self.assertNotIn('restart', self.events)
        self.assertEqual(self.started, 'true')

    def test_failed_startup_prevents_guest_tests_and_keeps_cleanup_armed(self):
        self.assertNotEqual(self.run_sequence(restart=1).returncode, 0)
        self.assertNotIn('ctest', self.events)
        self.assertEqual(self.started, 'true')

    def test_failed_backing_check_is_not_erased_by_later_success(self):
        self.assertNotEqual(self.run_sequence(backing=1).returncode, 0)
        self.assertEqual(self.events.count('backing'), 2)
        self.assertEqual(self.started, 'false')

    def test_failed_link_backing_check_is_not_erased_by_later_success(self):
        self.assertNotEqual(self.run_sequence(links_backing=1).returncode, 0)
        self.assertEqual(self.events.count('links-backing'), 2)
        self.assertEqual(self.started, 'false')

    def test_failed_ctest_still_stops_and_preserves_failure(self):
        self.assertNotEqual(self.run_sequence(ctest=8).returncode, 0)
        self.assertEqual(self.events[-4:], ['stop', 'survivors', 'backing', 'links-backing'])
        self.assertEqual(self.started, 'false')

    def test_failed_configuration_records_ctest_not_run(self):
        self.assertNotEqual(self.run_sequence(configure=1).returncode, 0)
        self.assertNotIn('ctest', self.events)
        self.assertEqual((self.work / 'results/ownership-ctest.status').read_text(), 'not-run\n')
        self.assertEqual(self.started, 'false')


if __name__ == '__main__':
    unittest.main()
