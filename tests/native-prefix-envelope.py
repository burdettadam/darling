#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ordinary controls plus an opt-in, actual root-owned CLI staging fixture."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ENVELOPE = ROOT / 'tools/install/complete-image-envelope.py'
PUBLISHER = ROOT / 'tools/install/publish-image-generation.py'
spec = importlib.util.spec_from_file_location('prefix_envelope', ENVELOPE)
envelope = importlib.util.module_from_spec(spec)
spec.loader.exec_module(envelope)
contract = envelope.contract
validator_spec = importlib.util.spec_from_file_location('native_cli_receipt', ROOT / 'tools/install/native-cli-receipt.py')
validator = importlib.util.module_from_spec(validator_spec)
validator_spec.loader.exec_module(validator)
STAGING_ID = 'ab' * 16


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    data = contract.encoded(value)
    path.write_bytes(data)
    path.chmod(0o600)
    return digest(data)


class Fixture:
    def __init__(self, work):
        self.work = work
        self.prefix = work / 'prefix'
        self.tree = self.prefix / 'libexec/darling'
        self.tree.mkdir(parents=True)
        self.metadata = self.prefix / 'share/darling/guest-metadata'
        self.metadata.mkdir(parents=True)
        directory = self.tree / 'bin'
        directory.mkdir(mode=0o755)
        self.tool = directory / 'tool'
        self.tool.write_bytes(b'inert authored payload')
        self.tool.chmod(0o755)
        self.alias = directory / 'alias'
        os.link(self.tool, self.alias)
        (directory / 'link').symlink_to('tool')
        self.tmp = self.tree / 'tmp'
        self.tmp.mkdir(mode=0o755)
        self.tmp.chmod(0o1777)
        entries = [
            dict(path='bin', type='directory', uid=0, gid=0, mode='0755'),
            dict(path='bin/alias', type='file', uid=17, gid=23, mode='6755'),
            dict(path='bin/tool', type='file', uid=17, gid=23, mode='6755'),
            dict(path='bin/link', type='symlink', uid=0, gid=0, mode='0777', target='tool'),
            dict(path='tmp', type='directory', uid=0, gid=0, mode='1777'),
        ]
        catalog_digest = write_json(self.metadata / 'cli.json', dict(
            format=1, kind='darling-guest-metadata-declarations', component='cli',
            coverage='partial', runtime_admitted=False, entries=entries))
        manifest = ('darling-guest-metadata-generation 1\n' + catalog_digest + ' cli.json\n').encode()
        (self.metadata / 'generation.manifest').write_bytes(manifest)
        payload = self.tool.read_bytes()
        write_json(self.metadata / 'payloads.manifest', dict(
            format=1, kind='darling-guest-payloads', declarations=digest(manifest),
            files=[dict(path=p, size=str(len(payload)), sha256=digest(payload))
                   for p in ('bin/alias', 'bin/tool')]))
        self.plan = work / 'plan.json'
        write_json(self.plan, dict(format=1, kind='darling-complete-image-declarations',
                  coverage='unverified', installation_complete=False, runtime_admitted=False,
                  root=dict(uid=0, gid=0, mode='0755'), components=['cli'],
                  declarations_sha256=digest(manifest), regular_aliases=[['bin/alias', 'bin/tool']]))

    def new_stage(self, name):
        path = self.work / name
        path.mkdir(mode=0o700)
        return path

    def run_envelope(self, stage, native):
        return cli(ENVELOPE, '--native-installed-prefix' if native else '--from-prefix',
                   self.prefix, '--staging', stage, '--declarations', self.plan,
                   '--staging-id', STAGING_ID)


def cli(program, *args):
    completed = subprocess.run([sys.executable, '-I', '-B', str(program), *map(str, args)],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=45)
    try:
        receipt = json.loads(completed.stdout)
    except ValueError as error:
        raise AssertionError(f'CLI output not a receipt: {completed.stdout} {completed.stderr}') from error
    return completed.returncode, receipt


class Ordinary(unittest.TestCase):
    def test_native_entry_refuses_ordinary_before_touching_stage(self):
        with tempfile.TemporaryDirectory() as work:
            fixture = Fixture(Path(work))
            stage = fixture.new_stage('unadmitted')
            code, result = fixture.run_envelope(stage, native=True)
            self.assertEqual(code, 2, result)
            self.assertFalse(result['native_installed_prefix_checked'])
            self.assertFalse(result['runtime_admitted'])
            self.assertEqual(list(stage.iterdir()), [])

    def test_ordinary_staging_still_copies_without_protection_claim(self):
        with tempfile.TemporaryDirectory() as work:
            fixture = Fixture(Path(work))
            stage = fixture.new_stage('ordinary')
            code, result = fixture.run_envelope(stage, native=False)
            self.assertEqual(code, 0, result)
            self.assertEqual(result['status'], 'completed-unadmitted')
            self.assertFalse(result['native_installed_prefix_checked'] or result['native_root_protection_observed'])
            self.assertFalse(result['runtime_admitted'])
            self.assertTrue(result['publication_attempted'] and result['envelope_written'])
            # Ordinary staging is never a native input. The real receipt
            # also exercises the staging rename field that run 315 rejected.
            args = (STAGING_ID, digest((fixture.metadata / 'generation.manifest').read_bytes()),
                    digest((fixture.metadata / 'payloads.manifest').read_bytes()), 5)
            with self.assertRaises(ValueError):
                validator.validate_envelope(result, *args)
            synthetic = dict(result, native_installed_prefix_checked=True)
            validator.validate_envelope(synthetic, *args)
            for field, invalid in [('publication_attempted', False), ('envelope_written', False),
                                   ('runtime_admitted', True), ('native_root_protection_observed', True),
                                   ('staging_id', '00' * 16), ('entry_count', 6)]:
                with self.subTest(field=field), self.assertRaises(ValueError):
                    validator.validate_envelope(dict(synthetic, **{field: invalid}), *args)
            tool = stage / 'tree/bin/tool'
            self.assertNotEqual(tool.stat().st_ino, fixture.tool.stat().st_ino)
            self.assertEqual(tool.stat().st_ino, (stage / 'tree/bin/alias').stat().st_ino)
            self.assertEqual(stat.S_IMODE(tool.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE((stage / 'tree/tmp').stat().st_mode), 0o700)

    def test_startup_selection_requires_exact_published_identity(self):
        generation = 'ab' * 16
        receipt = dict.fromkeys(validator.UNQUALIFIED, False)
        receipt.update(format=1, kind='darling-image-generation-publication',
                       status='published-unselected', published=True, publication_attempted=True,
                       pending_cleanup='published-retained', native_root_protection_observed=True,
                       development_untrusted=False, independent_source_inodes=True,
                       staging_id=STAGING_ID, entries=5, generation_id=generation,
                       generation_name='generation-' + generation, manifest_sha256='cd' * 32)
        validator.validate_publication(receipt, STAGING_ID, 5)
        for key, value in [('generation_id', '../bad'), ('generation_id', None),
                           ('generation_name', 'generation-' + 'ef' * 16),
                           ('manifest_sha256', '0' * 64), ('selected', True),
                           ('development_untrusted', True), ('entries', 4)]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                validator.validate_publication(dict(receipt, **{key: value}), STAGING_ID, 5)

    def test_sticky_leaf_requires_explicit_mode_and_no_declared_descendants(self):
        entries = {'tmp': {'type': 'directory', 'mode': '1777'},
                   'other': {'type': 'directory', 'mode': '0777'},
                   'nested': {'type': 'directory', 'mode': '1777'},
                   'nested/item': {'type': 'file', 'mode': '0644'}}
        self.assertEqual(envelope.authored_empty_sticky_leaves(entries), {'tmp'})

    def test_protected_inventory_cannot_be_requested_with_ordinary_owner(self):
        with tempfile.TemporaryDirectory() as work:
            fixture = Fixture(Path(work))
            with contract.BoundDirectory(fixture.tree) as tree:
                with self.assertRaisesRegex(ValueError, 'root-owned backing'):
                    contract.inventory(tree.fd, (os.getuid(), os.getgid()),
                                       contract.mount_id(tree.fd), protected_source=True)


def require(condition, message):
    if not condition:
        raise AssertionError(message)
    print('PASS:', message, flush=True)


def native_fixture(work):
    contract.native_context()
    # The hosted harness puts these exact programs under /root and uses a new
    # independent private work directory. No arbitrary live install is touched.
    for program in (Path(__file__).resolve(), ENVELOPE, PUBLISHER, contract.PRODUCER):
        contract.protected_program(program)
    with contract.BoundDirectory(work, trusted=True, private=True) as checked:
        require(not os.listdir(checked.fd), 'new empty protected fixture root')
    fixture = Fixture(work)
    ancestor = fixture.prefix / 'libexec'
    original = stat.S_IMODE(ancestor.stat().st_mode)
    ancestor.chmod(0o775)
    rejected = fixture.new_stage('writable-ancestor')
    code, result = fixture.run_envelope(rejected, native=True)
    require(code != 0 and 'directory hierarchy is not protected' in result.get('reason', '') and
            str(ancestor) in result['reason'] and 'mode=0775' in result['reason'] and
            not result['native_installed_prefix_checked'] and not list(rejected.iterdir()),
            'writable native ancestor identified and refused before staging')
    ancestor.chmod(original)
    for name, target in [('writable-directory', fixture.tree / 'bin'), ('writable-file', fixture.tool)]:
        original = stat.S_IMODE(target.stat().st_mode)
        target.chmod(original | 0o022)
        stage = fixture.new_stage(name)
        code, result = fixture.run_envelope(stage, native=True)
        require(code != 0 and 'group/other writable' in result.get('reason', '') and
                not result['native_installed_prefix_checked'] and not list(stage.iterdir()),
                name + ' refused before copying native input')
        target.chmod(original)
    # The only writable source directory accepted is a declared sticky leaf.
    # A FIFO is never opened: its very name must refuse the leaf.
    residue = fixture.tmp / 'unexpected-fifo'
    os.mkfifo(residue)
    sticky = fixture.new_stage('nonempty-sticky-leaf')
    code, result = fixture.run_envelope(sticky, native=True)
    require(code != 0 and 'sticky leaf is not empty' in result.get('reason', '') and
            not list(sticky.iterdir()), 'nonempty sticky leaf refused without opening a child')
    residue.unlink()
    bad_plan = fixture.new_stage('writable-plan')
    fixture.plan.chmod(0o666)
    code, result = fixture.run_envelope(bad_plan, native=True)
    require(code != 0 and not list(bad_plan.iterdir()), 'writable authored plan refused before copy')
    fixture.plan.chmod(0o600)

    original_bytes = fixture.tool.read_bytes()
    fixture.tool.write_bytes(b'changed payload')
    changed = fixture.new_stage('changed')
    code, result = fixture.run_envelope(changed, native=True)
    require(code != 0 and not list(changed.iterdir()), 'changed payload refused before copy')
    fixture.tool.write_bytes(original_bytes)
    with contract.BoundDirectory(fixture.tree, trusted=True) as source:
        before = contract.inventory(source.fd, (0, 0), contract.mount_id(source.fd),
                                    contents=True, protected_source=True, protected_empty_directories={'tmp'})
    stage = fixture.new_stage('complete')
    code, result = fixture.run_envelope(stage, native=True)
    require(code == 0 and result['completed'] and result['native_installed_prefix_checked'],
            'real protected installed prefix copied into complete stage')
    validator.validate_envelope(result, STAGING_ID,
                                digest((fixture.metadata / 'generation.manifest').read_bytes()),
                                digest((fixture.metadata / 'payloads.manifest').read_bytes()), 5)
    require(not result['runtime_admitted'] and not result['selected'] and not result['native_root_protection_observed'],
            'completed input is not generation publication, selection or guest authority')
    tool = stage / 'tree/bin/tool'
    require(tool.stat().st_ino != fixture.tool.stat().st_ino and
            tool.stat().st_ino == (stage / 'tree/bin/alias').stat().st_ino and
            stat.S_IMODE(tool.stat().st_mode) == 0o600 and
            os.readlink(stage / 'tree/bin/link') == 'tool' and
            stat.S_IMODE((stage / 'tree/tmp').stat().st_mode) == 0o700,
            'fresh private bytes, alias partition, private sticky leaf and literal symlink verified')
    store = fixture.new_stage('store')
    code, published = cli(PUBLISHER, '--staging', stage, '--store', store)
    require(code == 0 and published['published'] and published['native_root_protection_observed'] and
            not published['runtime_admitted'] and not published['selected'],
            'unchanged production publisher accepts the native stage without activation')
    validator.validate_publication(published, STAGING_ID, 5)
    generation = store / published['generation_name']
    data = generation / 'tree/bin/tool'
    require(data.read_bytes() == original_bytes and stat.S_IMODE(data.stat().st_mode) == 0o600 and
            data.stat().st_ino not in (tool.stat().st_ino, fixture.tool.stat().st_ino) and
            data.stat().st_ino == (generation / 'tree/bin/alias').stat().st_ino,
            'published private data has independent inode and preserved aliases')
    with contract.BoundDirectory(fixture.tree, trusted=True) as source:
        after = contract.inventory(source.fd, (0, 0), contract.mount_id(source.fd),
                                   contents=True, protected_source=True, protected_empty_directories={'tmp'})
        require(after == before, 'native installed source remains unchanged by staging and publication')
    print('native installed-prefix staging fixture passed; guest activation NOT exercised')


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--native-fixture':
        native_fixture(Path(sys.argv[2]))
    else:
        unittest.main()
