#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Focused native libarchive contract tests; no installed guest code is run.

Python's standard tarfile reader independently checks produced pax metadata.
Its writer supplies malformed/unselected fixtures to the libarchive parser.
These are current command tests, not historical-evidence validation.
"""

import copy
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
ADAPTER = ROOT / 'cmake/guest-install-archive.py'


class GuestInstallArchive(unittest.TestCase):
    def setUp(self):
        evidence = os.environ.get('DARLING_GUEST_ARCHIVE_EVIDENCE')
        if evidence:
            Path(evidence).mkdir(parents=True, exist_ok=True)
            self.base = Path(tempfile.mkdtemp(prefix=self._testMethodName + '-', dir=evidence))
        else:
            temporary = tempfile.TemporaryDirectory(prefix='darling-guest-archive-')
            self.addCleanup(temporary.cleanup)
            self.base = Path(temporary.name)
        self.source = self.base / 'source ;[$]"\\ bytes'
        self.source.write_bytes(b'original payload\n')
        self.plan = self.base / 'plan.json'
        self.archive = self.base / 'output.pax'
        self.destination = self.base / 'stage'
        self.manifest = self.base / 'installed.txt'
        self.commands = []
        self.entries = [
            dict(path='etc', type='directory', uid=17, gid=29, mode='1777', native_mode='0755'),
            dict(path='etc/literal ;[$]"\\ ${value} $<CONFIG>', type='file', uid=4294967294,
                 gid=345, mode='4755', native_mode='0644', source=str(self.source)),
            dict(path='etc/alias', type='symlink', uid=17, gid=29, mode='0777', native_mode='0777',
                 target='../literal ;[$]"\\ ${value} $<CONFIG>'),
        ]
        self.save_plan()

    def save_plan(self, entries=None):
        self.plan.write_text(json.dumps(dict(format=1, component='fixture',
                                            entries=self.entries if entries is None else entries)) + '\n')

    def command(self, operation, *, success=True, reason=None):
        arguments = [sys.executable, '-I', '-B', str(ADAPTER), operation,
                     '--plan', str(self.plan), '--archive', str(self.archive)]
        if operation == 'install':
            arguments += ['--destination', str(self.destination), '--manifest', str(self.manifest)]
        result = subprocess.run(arguments, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, timeout=30)
        log = self.base / ('command-%03d.log' % len(self.commands))
        log.write_text(result.stdout)
        self.commands.append(dict(argv=arguments, returncode=result.returncode,
                                  output=log.name, output_sha256=hashlib.sha256(result.stdout.encode()).hexdigest()))
        (self.base / 'commands.json').write_text(json.dumps(self.commands, indent=2) + '\n')
        if success:
            self.assertEqual(result.returncode, 0, result.stdout)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            if reason:
                self.assertIn(reason, result.stdout)
            self.assertFalse(self.manifest.exists(), 'failed install must not leave a success manifest')
        return result

    def sidecar(self):
        Path(str(self.archive) + '.sha256').write_text(hashlib.sha256(self.archive.read_bytes()).hexdigest() + '\n')

    def fixture_archive(self, records, *, extended=None):
        with tarfile.open(self.archive, 'w', format=tarfile.PAX_FORMAT) as output:
            for record in records:
                entry = tarfile.TarInfo(record['path'])
                entry.uid, entry.gid, entry.mode = record['uid'], record['gid'], int(record['mode'], 8)
                kind = record['type']
                entry.type = {'file': tarfile.REGTYPE, 'directory': tarfile.DIRTYPE,
                              'symlink': tarfile.SYMTYPE, 'fifo': tarfile.FIFOTYPE,
                              'hardlink': tarfile.LNKTYPE}[kind]
                if extended and kind == 'file':
                    entry.pax_headers.update(extended)
                data = b'fixture payload\n' if kind == 'file' else b''
                entry.size = len(data)
                if kind in ('symlink', 'hardlink'):
                    entry.linkname = record['target']
                output.addfile(entry, io.BytesIO(data) if data else None)
        self.sidecar()

    def test_pax_guest_headers_and_native_snapshot_are_separate(self):
        zero = dict(path='etc/zero', type='file', uid=66, gid=77, mode='0000', native_mode='0000',
                    source=str(self.source))
        self.entries.append(zero)
        self.save_plan()
        self.command('build')
        with tarfile.open(self.archive) as archive:
            members = {member.name: member for member in archive.getmembers()}
            self.assertEqual(set(members), {entry['path'] for entry in self.entries})
            for entry in self.entries:
                member = members[entry['path']]
                self.assertEqual((member.uid, member.gid, member.mode),
                                 (entry['uid'], entry['gid'], int(entry['mode'], 8)))
                self.assertFalse(member.uname or member.gname)
                if entry['type'] == 'file':
                    self.assertEqual(archive.extractfile(member).read(), b'original payload\n')
                elif entry['type'] == 'symlink':
                    self.assertEqual(member.linkname, entry['target'])
        # Installation consumes the already-built archive, never a fresh source
        # copy. Removal also proves install does not require source availability.
        self.source.unlink()
        self.command('install')
        for entry in self.entries:
            installed = self.destination / entry['path']
            metadata = installed.lstat()
            self.assertEqual((metadata.st_uid, metadata.st_gid), (os.geteuid(), os.getegid()))
            self.assertEqual(stat.S_IMODE(metadata.st_mode), int(entry['native_mode'], 8))
            if entry['type'] == 'symlink':
                self.assertEqual(os.readlink(installed), entry['target'])
        self.assertEqual((self.destination / self.entries[1]['path']).read_bytes(), b'original payload\n')
        expected = {str(self.destination / entry['path']) for entry in self.entries if entry['type'] != 'directory'}
        self.assertEqual(set(self.manifest.read_text().splitlines()), expected)

    def test_generated_selection_and_adjacent_files(self):
        generated = self.base / 'generated'
        self.entries[1]['source'] = str(generated)
        self.save_plan()
        self.command('build', success=False, reason='No such file')
        self.assertFalse(self.archive.exists())
        generated.write_bytes(b'generated output\n')
        (self.base / 'unexpected-output').write_bytes(b'not selected\n')
        self.command('build')
        self.command('install')
        self.assertEqual((self.destination / self.entries[1]['path']).read_bytes(), b'generated output\n')
        self.assertFalse((self.destination / 'unexpected-output').exists())

    def test_selected_sources_must_be_bounded_regular_files(self):
        for kind in ('directory', 'symlink', 'fifo', 'oversize', 'ancestor-symlink'):
            with self.subTest(kind=kind):
                source = self.base / kind
                if kind == 'directory':
                    source.mkdir()
                elif kind == 'symlink':
                    source.symlink_to(self.source)
                elif kind == 'fifo':
                    os.mkfifo(source)
                elif kind == 'ancestor-symlink':
                    source.symlink_to(self.base, target_is_directory=True)
                    source = source / self.source.name
                else:
                    with source.open('wb') as output:
                        output.truncate(1024 * 1024 * 1024 + 1)
                self.entries[1]['source'] = str(source)
                self.save_plan()
                self.command('build', success=False)
                self.assertFalse(self.archive.exists())

    def test_generated_plan_rejects_policy_and_path_mistakes(self):
        changes = (
            ('duplicate', lambda entries: entries.append(copy.deepcopy(entries[1]))),
            ('traversal', lambda entries: entries[1].update(path='etc/../escape')),
            ('absolute', lambda entries: entries[1].update(path='/escape')),
            ('native privilege', lambda entries: entries[1].update(native_mode='4755')),
            ('boolean identity', lambda entries: entries[1].update(uid=True)),
            ('unknown field', lambda entries: entries[1].update(optional=True)),
            ('ancestor type', lambda entries: entries[1].update(path='etc/alias/child')),
            ('link mode', lambda entries: entries[2].update(native_mode='0644')),
        )
        for name, change in changes:
            with self.subTest(name=name):
                entries = copy.deepcopy(self.entries)
                change(entries)
                self.save_plan(entries)
                self.command('build', success=False)
                self.assertFalse(self.archive.exists())

    def test_corruption_and_truncated_payload_refuse_before_install(self):
        self.command('build')
        original = self.archive.read_bytes()
        damaged = bytearray(original)
        damaged[len(damaged) // 2] ^= 1
        self.archive.write_bytes(damaged)
        self.command('install', success=False, reason='digest mismatch')
        self.assertFalse(self.destination.exists())
        # A separately authored malformed fixture has a matching checksum;
        # parser/header/payload validation must still reject it.
        self.archive.write_bytes(original[:512])
        self.sidecar()
        self.command('install', success=False)
        self.assertFalse(self.destination.exists())
        damaged = bytearray(original)
        damaged[0] ^= 1
        self.archive.write_bytes(damaged)
        self.sidecar()
        self.command('install', success=False)
        self.assertFalse(self.destination.exists())

    def test_archive_headers_require_exact_selection_and_policy(self):
        changes = (
            ('duplicate', lambda entries: entries.append(copy.deepcopy(entries[1]))),
            ('unknown', lambda entries: entries[1].update(path='etc/unknown')),
            ('traversal', lambda entries: entries[1].update(path='../escape')),
            ('fifo', lambda entries: entries[1].update(type='fifo')),
            ('hardlink', lambda entries: entries[1].update(type='hardlink', target='etc/alias')),
            ('uid', lambda entries: entries[1].update(uid=4)),
            ('mode', lambda entries: entries[1].update(mode='0644')),
            ('target', lambda entries: entries[2].update(target='wrong literal target')),
            ('missing', lambda entries: entries.pop()),
        )
        for name, change in changes:
            with self.subTest(name=name):
                entries = copy.deepcopy(self.entries)
                change(entries)
                self.fixture_archive(entries)
                self.command('install', success=False)
                self.assertFalse(self.destination.exists())
        self.fixture_archive(self.entries, extended={'SCHILY.xattr.user.test': 'must not restore'})
        self.command('install', success=False, reason='unsupported extended metadata')
        self.assertFalse(self.destination.exists())
        # Zero-block padding cannot hide a second unselected tar stream.
        self.command('build')
        original = self.archive.read_bytes()
        self.fixture_archive(self.entries)
        self.archive.write_bytes(original + self.archive.read_bytes())
        self.sidecar()
        self.command('install', success=False, reason='duplicate')
        self.assertFalse(self.destination.exists())

    def test_destination_symlinks_and_wrong_kinds_refuse(self):
        self.command('build')
        outside = self.base / 'outside'
        outside.mkdir()
        self.destination.symlink_to(outside, target_is_directory=True)
        self.command('install', success=False)
        self.assertEqual(list(outside.iterdir()), [])
        self.destination.unlink()
        self.destination.mkdir()
        (self.destination / 'etc').symlink_to(outside, target_is_directory=True)
        self.command('install', success=False)
        self.assertEqual(list(outside.iterdir()), [])
        (self.destination / 'etc').unlink()
        (self.destination / 'etc').mkdir()
        leaf = self.destination / self.entries[1]['path']
        leaf.symlink_to(self.source)
        self.command('install', success=False, reason='kind mismatch')
        self.assertEqual(self.source.read_bytes(), b'original payload\n')

    def test_safe_writes_break_old_native_hardlinks_and_manifest_is_success_only(self):
        self.command('build')
        (self.destination / 'etc').mkdir(parents=True)
        outside = self.base / 'unrelated-original'
        outside.write_bytes(b'keep this separate file\n')
        installed = self.destination / self.entries[1]['path']
        os.link(outside, installed)
        self.command('install')
        self.assertEqual(outside.read_bytes(), b'keep this separate file\n')
        self.assertEqual(installed.read_bytes(), b'original payload\n')
        self.assertNotEqual(outside.stat().st_ino, installed.stat().st_ino)
        Path(str(self.archive) + '.sha256').write_text('0' * 64 + '\n')
        self.command('install', success=False, reason='digest mismatch')


if __name__ == '__main__':
    unittest.main(verbosity=2)
