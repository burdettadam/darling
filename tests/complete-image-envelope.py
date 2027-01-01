#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Actual CMake-authored installation and ordinary envelope controls.

No native-root execution is performed or mocked. The downstream positive uses
only its separately named, permanently untrusted development publisher.
"""
import errno
import fcntl
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import resource
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / 'cmake/darling_complete_image.cmake'
PROGRAM = ROOT / 'tools/install/complete-image-envelope.py'
CMAKE = os.environ.get('CMAKE', 'cmake')
SPEC = importlib.util.spec_from_file_location('complete_image_envelope', PROGRAM)
producer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(producer)
publisher = producer.contract


def literal(value):
    value = str(value)
    equals = ''
    while ']' + equals + ']' in value + ']' + equals:
        equals += '='
    return '[' + equals + '[' + value + ']' + equals + ']'


def sha(value):
    return hashlib.sha256(value).hexdigest()


def command(*args):
    env = dict(os.environ)
    env.pop('DESTDIR', None)
    return subprocess.run([str(value) for value in args], env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, timeout=20)


def source(body):
    return ('cmake_minimum_required(VERSION 3.14)\nproject(authored_image NONE)\n'
            'set(CMAKE_INSTALL_DEFAULT_COMPONENT_NAME core)\ninclude(' + literal(MODULE) + ')\n' + body)


def declare(path, kind='file', uid=123, gid=456, mode='6755', component='core', target=None):
    fields = [('PATH', path), ('TYPE', kind), ('UID', uid), ('GID', gid), ('MODE', mode), ('COMPONENT', component)]
    if target is not None:
        fields.append(('TARGET', target))
    return 'darling_declare_guest_metadata(' + ' '.join(key + ' ' + literal(value) for key, value in fields) + ')\n'


BASE_DECLARATIONS = (declare('bin', 'directory', 0, 0, '0755') + declare('bin/tool') +
                     declare('bin/tool-alias', component='cli') +
                     declare('private', 'directory', 500, 501, '0700') +
                     declare('private/config', uid=777, gid=888, mode='0000') +
                     declare('link', 'symlink', 100, 200, '0777', target='../literal-target'))
FINALIZE = ('darling_install_guest_metadata_declarations()\n'
            'darling_declare_guest_image_alias("bin/tool" "bin/tool-alias")\n'
            'darling_generate_guest_image_declarations(ROOT_UID 501 ROOT_GID 502 ROOT_MODE 0755 COMPONENT core COMPONENT cli)\n')


def inventory(path):
    result = {}
    for item in sorted(path.rglob('*')):
        value = item.lstat()
        row = [value.st_dev, value.st_ino, value.st_mode, value.st_uid, value.st_gid, value.st_nlink]
        if stat.S_ISLNK(value.st_mode):
            row.append(os.readlink(item))
        elif stat.S_ISREG(value.st_mode):
            row.append(sha(item.read_bytes()))
        result[str(item.relative_to(path))] = row
    return result


class CompleteEnvelope(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = tempfile.TemporaryDirectory(prefix='darling-authored-image-template-')
        cls.base = Path(cls.fixture.name).resolve()
        cls.src, cls.build, cls.prefix = (cls.base / name for name in ('source', 'build', 'installed'))
        cls.src.mkdir()
        body = '''
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/tool" "actual CMake installed executable bytes\\n")
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/config" "actual CMake installed configuration\\n")
install(FILES "${CMAKE_CURRENT_BINARY_DIR}/tool" DESTINATION libexec/darling/bin PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE COMPONENT core)
install(FILES "${CMAKE_CURRENT_BINARY_DIR}/config" DESTINATION libexec/darling/private COMPONENT core)
install(CODE [[
file(CREATE_LINK "${CMAKE_INSTALL_PREFIX}/libexec/darling/bin/tool" "${CMAKE_INSTALL_PREFIX}/libexec/darling/bin/tool-alias" RESULT link_status)
if(NOT link_status STREQUAL "0")
  message(FATAL_ERROR "native fixture hardlink failed: ${link_status}")
endif()
file(CREATE_LINK "../literal-target" "${CMAKE_INSTALL_PREFIX}/libexec/darling/link" SYMBOLIC RESULT link_status)
if(NOT link_status STREQUAL "0")
  message(FATAL_ERROR "native fixture symlink failed: ${link_status}")
endif()
]] COMPONENT cli)
'''
        (cls.src / 'CMakeLists.txt').write_text(source(body + BASE_DECLARATIONS + FINALIZE + 'darling_install_guest_metadata_payloads()\n'))
        result = command(CMAKE, '-S', cls.src, '-B', cls.build, '-DCMAKE_INSTALL_PREFIX=' + str(cls.prefix))
        if result.returncode:
            raise RuntimeError(result.stdout)
        result = command(CMAKE, '--install', cls.build)
        if result.returncode:
            raise RuntimeError(result.stdout)
        cls.authored_bytes = (cls.build / 'guest-image/declarations.json').read_bytes()

    @classmethod
    def tearDownClass(cls):
        cls.fixture.cleanup()

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='darling-complete-envelope-')
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name).resolve()
        self.stage, self.store = self.work / 'stage', self.work / 'store'
        self.stage.mkdir(mode=0o700)
        self.store.mkdir(mode=0o700)
        self.tree, self.metadata = self.stage / 'tree', self.stage / 'metadata'
        self.copy_tree(self.prefix / 'libexec/darling', self.tree)
        shutil.copytree(self.prefix / 'share/darling/guest-metadata', self.metadata, symlinks=True)
        self.tree.chmod(0o700)
        self.metadata.chmod(0o700)
        self.declaration = self.work / 'authored.json'
        self.declaration.write_bytes(self.authored_bytes)
        self.declaration.chmod(0o600)

    @staticmethod
    def copy_tree(source, target):
        seen = {}
        def independent_copy(source_path, destination_path):
            value = os.stat(source_path, follow_symlinks=False)
            key = value.st_dev, value.st_ino
            if key in seen:
                os.link(seen[key], destination_path)
                return destination_path
            result = shutil.copy2(source_path, destination_path, follow_symlinks=False)
            seen[key] = destination_path
            return result
        shutil.copytree(source, target, symlinks=True, copy_function=independent_copy)

    def complete(self, **more):
        return producer.complete(self.stage, self.declaration, 'a' * 32, **more)

    def stream(self, checksum):
        return subprocess.run([sys.executable, '-I', '-B', PROGRAM.with_name('stream-image-projection.py'),
                               '--staging', self.stage, '--image-sha256', checksum],
                              capture_output=True, timeout=20)

    def test_ordinary_prefix_produces_the_same_envelope_without_sharing_objects(self):
        checksum = self.complete()['image_sha256']
        fresh = self.work / 'fresh'
        fresh.mkdir(mode=0o700)
        before = inventory(self.prefix)
        result = command(sys.executable, '-I', '-B', PROGRAM, '--from-prefix', self.prefix,
                         '--staging', fresh, '--declarations', self.declaration, '--staging-id', 'a' * 32)
        self.assertEqual(result.returncode, 0, result.stdout)
        receipt = json.loads(result.stdout)
        self.assertEqual(receipt['image_sha256'], checksum)
        self.assertEqual(receipt['status'], 'completed-unadmitted')
        self.assertFalse(receipt['selected'] or receipt['runtime_admitted'])
        self.assertEqual(inventory(self.prefix), before)
        self.assertEqual((fresh / 'image.json').read_bytes(), (self.stage / 'image.json').read_bytes())
        target = fresh / 'tree/bin/tool'
        self.assertTrue(target.samefile(fresh / 'tree/bin/tool-alias'))
        self.assertFalse(target.samefile(self.prefix / 'libexec/darling/bin/tool'))
        self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
        self.assertEqual(os.readlink(fresh / 'tree/link'), '../literal-target')
        self.assertEqual((fresh / 'tree/private/config').read_bytes(), (self.tree / 'private/config').read_bytes())

    def test_prefix_stages_more_aliases_than_the_soft_descriptor_limit(self):
        prefix = self.work / 'installed'
        tree = prefix / 'libexec/darling'
        metadata = prefix / 'share/darling/guest-metadata'
        aliases = ['bin/tool', 'bin/tool-alias']
        core = json.loads((self.metadata / 'core.json').read_bytes())
        original = next(row for row in core['entries'] if row['path'] == aliases[0])
        for index in range(96):
            path = f'bin/tool-copy-{index:03d}'
            os.link(self.tree / aliases[0], self.tree / path)
            aliases.append(path)
            core['entries'].append(dict(original, path=path))
        (self.metadata / 'core.json').write_bytes(publisher.encoded(core))
        self.refresh_bindings()
        self.change_plan(lambda plan: plan.update(regular_aliases=[aliases]))
        tree.parent.mkdir(parents=True)
        metadata.parent.mkdir(parents=True)
        self.tree.rename(tree)
        self.metadata.rename(metadata)
        parser = publisher.producer()
        parser.produce(tree, metadata, sha((metadata / 'generation.manifest').read_bytes()))
        soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
        try:
            resource.setrlimit(resource.RLIMIT_NOFILE, (min(soft, 64), hard))
            self.assertTrue(self.complete(from_prefix=prefix)['completed'])
        finally:
            resource.setrlimit(resource.RLIMIT_NOFILE, (soft, hard))
        self.assertEqual((self.tree / aliases[0]).stat().st_nlink, len(aliases))
        self.assertTrue((self.tree / aliases[0]).samefile(self.tree / aliases[-1]))

    def test_prefix_requires_empty_disjoint_stage_and_complete_install(self):
        prefix = self.work / 'prefix'
        self.copy_tree(self.prefix, prefix)
        before = inventory(self.stage)
        with self.assertRaisesRegex(producer.EnvelopeError, 'empty private stage'):
            self.complete(from_prefix=prefix)
        self.assertEqual(inventory(self.stage), before)
        nested = prefix / 'nested'
        nested.mkdir(mode=0o700)
        with self.assertRaisesRegex(producer.EnvelopeError, 'overlap'):
            producer.complete(nested, self.declaration, 'a' * 32, from_prefix=prefix)
        self.assertEqual(list(nested.iterdir()), [])
        fresh = self.work / 'fresh'
        fresh.mkdir(mode=0o700)
        (prefix / 'share/darling/guest-metadata/payloads.manifest').unlink()
        with self.assertRaisesRegex(producer.EnvelopeError, 'component selection'):
            producer.complete(fresh, self.declaration, 'a' * 32, from_prefix=prefix)
        self.assertEqual(list(fresh.iterdir()), [])

    def test_prefix_rejects_changed_sources_and_staged_copies_without_an_envelope(self):
        for when, member in [('installation-checked', 'libexec/darling/private/config'),
                             ('installation-copied', 'libexec/darling/bin/tool'),
                             ('installation-copied', 'share/darling/guest-metadata/core.json'),
                             ('installation-copied', 'tree/private/config')]:
            with self.subTest(when=when, member=member), tempfile.TemporaryDirectory(dir=self.work) as directory:
                prefix, stage = Path(directory) / 'prefix', Path(directory) / 'stage'
                self.copy_tree(self.prefix, prefix)
                stage.mkdir(mode=0o700)
                path = (stage if member.startswith('tree/') else prefix) / member
                def change(step):
                    if step == when:
                        path.write_bytes(b'changed')
                with self.assertRaises(producer.EnvelopeError):
                    producer.complete(stage, self.declaration, 'a' * 32, from_prefix=prefix, fault=change)
                self.assertEqual(path.read_bytes(), b'changed')
                self.assertFalse((stage / 'image.json').exists())

    def test_projection_stream_uses_native_backing_modes_and_explicit_aliases(self):
        checksum = self.complete()['image_sha256']
        before = inventory(self.stage)
        result = self.stream(checksum)
        self.assertEqual(result.returncode, 0, result.stderr)
        with tarfile.open(fileobj=io.BytesIO(result.stdout)) as archive:
            self.assertCountEqual(archive.getnames(), ['.', *inventory(self.tree)])
            for member in archive:
                self.assertEqual((member.uid, member.gid), (os.geteuid(), os.getegid()))
                self.assertEqual(member.mtime, 0)
                self.assertEqual(member.mode, 0o777 if member.issym() else
                                 0o444 if member.name == 'private/config' else 0o555)
            self.assertTrue(archive.getmember('bin/tool-alias').islnk())
            self.assertEqual(archive.getmember('bin/tool-alias').linkname, 'bin/tool')
            self.assertEqual(archive.getmember('link').linkname, '../literal-target')
            for name in ('bin/tool', 'private/config'):
                self.assertEqual(archive.extractfile(name).read(), (self.tree / name).read_bytes())
        self.assertEqual(before, inventory(self.stage))

    def test_projection_stream_rejects_wrong_binding_before_output(self):
        checksum = self.complete()['image_sha256']
        for expected in ('0' * 64, checksum):
            if expected == checksum:
                (self.tree / 'private/config').write_bytes(b'changed')
            result = self.stream(expected)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(result.stdout, b'')
            self.assertIn(b'digest differs' if expected != checksum else b'payload differs', result.stderr)

    def projection(self):
        checksum = self.complete()['image_sha256']
        root = self.work / 'copy'
        self.copy_tree(self.tree, root)
        for directory in (root, root / 'bin', root / 'private'):
            directory.chmod(0o555)
            self.addCleanup(directory.chmod, 0o700)
        (root / 'bin/tool').chmod(0o555)
        (root / 'private/config').chmod(0o444)
        return root, checksum

    def verify_copy(self, root, checksum):
        return command(sys.executable, '-I', '-B', PROGRAM.with_name('verify-image-projection.py'),
                       '--staging', self.stage, '--projection', root, '--image-sha256', checksum)

    def assert_projection_rejected(self, root, checksum, reason):
        result = self.verify_copy(root, checksum)
        self.assertEqual(result.returncode, 1, result.stdout)
        record = json.loads(result.stdout)
        self.assertEqual(record['status'], 'failed')
        self.assertFalse(record['runtime_admitted'])
        self.assertIn(reason, record['reason'])

    def test_projection_preserves_payload_links_and_separate_guest_modes(self):
        root, checksum = self.projection()
        before = inventory(self.work)
        result = self.verify_copy(root, checksum)
        self.assertEqual(result.returncode, 0, result.stdout)
        record = json.loads(result.stdout)
        self.assertEqual(record['entries'], 6)
        self.assertEqual(record['image_sha256'], checksum)
        self.assertTrue(record['development_untrusted'])
        self.assertFalse(record['runtime_admitted'])
        self.assertEqual(inventory(self.work), before)

    def test_projection_requires_pinned_envelope_and_original_bytes(self):
        root, checksum = self.projection()
        self.assert_projection_rejected(root, '0' * 64, 'digest differs')
        self.assert_projection_rejected(self.tree, checksum, 'directories overlap')
        (self.tree / 'private/config').write_bytes(b'changed')
        self.assert_projection_rejected(root, checksum, 'payload differs')

    def test_projection_rejects_native_set_id_and_content_changes(self):
        root, checksum = self.projection()
        tool = root / 'bin/tool'
        tool.chmod(0o4555)
        self.assert_projection_rejected(root, checksum, 'mode differs')
        tool.chmod(0o600)
        tool.write_bytes(b'changed')
        tool.chmod(0o555)
        self.assert_projection_rejected(root, checksum, 'payload differs')

    def test_projection_rejects_split_aliases_and_changed_link_text(self):
        root, checksum = self.projection()
        alias = root / 'bin/tool-alias'
        alias.parent.chmod(0o755)
        alias.unlink()
        shutil.copy2(root / 'bin/tool', alias)
        alias.parent.chmod(0o555)
        self.assert_projection_rejected(root, checksum, 'hard-link topology differs')
        alias.parent.chmod(0o755)
        alias.unlink()
        os.link(root / 'bin/tool', alias)
        alias.parent.chmod(0o555)
        root.chmod(0o755)
        (root / 'link').unlink()
        (root / 'link').symlink_to('other')
        root.chmod(0o555)
        self.assert_projection_rejected(root, checksum, 'symlink text')

    def change_plan(self, change):
        value = json.loads(self.declaration.read_bytes())
        change(value)
        self.declaration.write_bytes(publisher.encoded(value))

    def rejected(self, text=None, **more):
        with self.assertRaises(producer.EnvelopeError) as caught:
            self.complete(**more)
        self.assertFalse(caught.exception.receipt['completed'])
        if text:
            self.assertIn(text, str(caught.exception))
        return caught.exception.receipt

    def configure(self, body):
        directory = self.work / ('project-' + str(len(list(self.work.glob('project-*')))))
        directory.mkdir()
        (directory / 'CMakeLists.txt').write_text(source(body))
        return command(CMAKE, '-S', directory, '-B', directory / 'build'), directory

    def test_actual_cmake_authored_values_remain_separate_from_partial_catalogs(self):
        plan = json.loads(self.authored_bytes)
        self.assertEqual(plan['root'], {'uid': 501, 'gid': 502, 'mode': '0755'})
        self.assertEqual(plan['components'], ['cli', 'core'])
        self.assertEqual(plan['regular_aliases'], [['bin/tool', 'bin/tool-alias']])
        self.assertEqual(plan['coverage'], 'unverified')
        self.assertIs(plan['installation_complete'], False)
        self.assertEqual(plan['declarations_sha256'], sha((self.metadata / 'generation.manifest').read_bytes()))
        self.assertFalse((self.prefix / 'share/darling/guest-metadata/declarations.json').exists())
        for path in self.metadata.glob('*.json'):
            value = json.loads(path.read_bytes())
            self.assertEqual(value['coverage'], 'partial')
            self.assertIs(value['runtime_admitted'], False)

    def test_completed_input_is_consumed_by_actual_development_publisher(self):
        before = inventory(self.stage)
        result = self.complete()
        self.assertEqual(result['status'], 'completed-unadmitted')
        self.assertTrue(result['completed'])
        self.assertFalse(result['native_root_protection_observed'])
        self.assertEqual(result['entry_count'], 6)
        self.assertEqual(result['declared_regular_files'], 3)
        self.assertEqual(result['image_sha256'], sha((self.stage / 'image.json').read_bytes()))
        self.assertEqual({name: value for name, value in inventory(self.stage).items() if name != 'image.json'}, before)
        self.assertEqual(stat.S_IMODE((self.stage / 'image.json').stat().st_mode), 0o600)
        published = publisher.publish_development_component(self.stage, self.store)
        self.assertTrue(published['development_untrusted'])
        self.assertFalse(published['native_root_protection_observed'])
        for key in publisher.FALSE_QUALIFICATIONS:
            self.assertIs(published[key], False)
            self.assertIs(result[key], False)
        generation = json.loads((Path(published['generation_path']) / 'generation.json').read_bytes())
        self.assertEqual(generation['root'], {'uid': 501, 'gid': 502, 'mode': '0755'})
        self.assertEqual(generation['regular_aliases'], [['bin/tool', 'bin/tool-alias']])
        native = (self.tree / 'bin/tool').stat()
        declared = next(item for item in generation['entries'] if item['path'] == 'bin/tool')
        self.assertEqual((declared['uid'], declared['gid'], declared['mode']), (123, 456, '6755'))
        self.assertNotEqual(native.st_uid, declared['uid'])
        self.assertEqual(stat.S_IMODE(native.st_mode), 0o700)

    def test_actual_cli_writes_only_envelope(self):
        result = command(sys.executable, '-I', '-B', PROGRAM, '--staging', self.stage,
                         '--declarations', self.declaration, '--staging-id', 'b' * 32)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(json.loads(result.stdout)['status'], 'completed-unadmitted')
        self.assertEqual(sorted(path.name for path in self.stage.iterdir()), ['image.json', 'metadata', 'tree'])

    def test_cli_requires_isolated_no_bytecode_context_before_input_access(self):
        missing = self.work / 'does-not-exist'
        result = command(sys.executable, PROGRAM, '--staging', missing, '--declarations', missing, '--staging-id', 'a' * 32)
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertEqual(json.loads(result.stdout)['status'], 'blocked')
        self.assertFalse(missing.exists())

    def test_unknown_actual_payload_cannot_be_promoted_from_partial_catalog(self):
        (self.tree / 'unlisted').write_bytes(b'not declared')
        before = inventory(self.stage)
        self.rejected('exactly covered')
        self.assertEqual(inventory(self.stage), before)

    def test_missing_actual_entry_refuses(self):
        (self.tree / 'private/config').unlink()
        self.rejected('exactly covered')

    def test_stale_payload_completion_refuses(self):
        (self.tree / 'private/config').write_bytes(b'replaced bytes')
        self.rejected('content binding')

    def test_literal_symlink_target_mismatch_refuses(self):
        (self.tree / 'link').unlink()
        (self.tree / 'link').symlink_to('different')
        self.rejected('symlink text')

    def test_unlisted_actual_hardlink_group_refuses(self):
        self.change_plan(lambda value: value.update(regular_aliases=[]))
        self.rejected('hard-link topology')

    def test_false_authored_alias_group_refuses_identical_independent_bytes(self):
        content = (self.tree / 'bin/tool-alias').read_bytes()
        (self.tree / 'bin/tool-alias').unlink()
        (self.tree / 'bin/tool-alias').write_bytes(content)
        self.rejected('hard-link topology')

    def test_external_regular_link_refuses(self):
        os.link(self.tree / 'private/config', self.work / 'external')
        self.rejected('hard-link topology')

    def test_native_symlink_alias_refuses(self):
        os.link(self.tree / 'link', self.work / 'external-link', follow_symlinks=False)
        self.rejected('symlink text or unsupported')

    def test_conflicting_authored_alias_metadata_refuses(self):
        value = json.loads((self.metadata / 'cli.json').read_bytes())
        value['entries'][0]['uid'] = 999
        (self.metadata / 'cli.json').write_bytes(publisher.encoded(value))
        self.refresh_bindings()
        self.rejected('conflicting explicit metadata')

    def refresh_bindings(self):
        names = sorted(path.name for path in self.metadata.glob('*.json'))
        raw = ('darling-guest-metadata-generation 1\n' + ''.join(sha((self.metadata / name).read_bytes()) + ' ' + name + '\n' for name in names)).encode('ascii')
        (self.metadata / 'generation.manifest').write_bytes(raw)
        value = json.loads((self.metadata / 'payloads.manifest').read_bytes())
        value['declarations'] = sha(raw)
        (self.metadata / 'payloads.manifest').write_bytes(publisher.encoded(value))
        self.change_plan(lambda value: value.update(declarations_sha256=sha(raw)))

    def test_missing_explicit_ancestor_refuses_even_when_native_directory_exists(self):
        value = json.loads((self.metadata / 'core.json').read_bytes())
        value['entries'] = [entry for entry in value['entries'] if entry['path'] != 'bin']
        (self.metadata / 'core.json').write_bytes(publisher.encoded(value))
        self.refresh_bindings()
        self.rejected('missing explicitly declared directory ancestor')

    def test_extra_metadata_component_refuses(self):
        (self.metadata / 'extra.json').write_bytes(b'{}')
        self.rejected('exact authored component selection')

    def test_plan_catalog_digest_binds_selected_authored_generation(self):
        self.change_plan(lambda value: value.update(declarations_sha256='0' * 64))
        self.rejected('catalog generation differs')

    def test_implicit_root_identity_or_all_ones_id_refuses(self):
        self.change_plan(lambda value: value['root'].pop('uid'))
        self.rejected('explicit canonical guest')
        self.declaration.write_bytes(self.authored_bytes)
        self.change_plan(lambda value: value['root'].update(uid=4294967295))
        self.rejected('explicit canonical guest')

    def test_duplicate_json_field_refuses(self):
        self.declaration.write_bytes(self.authored_bytes.replace(b'"format":1', b'"format":1,"format":1'))
        self.rejected('duplicate JSON field')

    def test_duplicate_or_noncanonical_alias_members_refuse(self):
        for aliases in [[['bin/tool', 'bin/tool']], [['bin/tool-alias', 'bin/tool']], [['private', 'private/config']]]:
            with self.subTest(aliases=aliases):
                self.declaration.write_bytes(self.authored_bytes)
                self.change_plan(lambda value: value.update(regular_aliases=aliases))
                self.rejected()

    def test_stage_or_metadata_permissions_refuse(self):
        self.stage.chmod(0o755)
        self.rejected('private 0700')
        self.stage.chmod(0o700)
        self.metadata.chmod(0o755)
        self.rejected('private, same-mount')

    def test_plan_and_metadata_symlinks_are_not_followed(self):
        outside = self.work / 'real-plan'
        self.declaration.rename(outside)
        self.declaration.symlink_to(outside)
        self.rejected()
        self.declaration.unlink()
        outside.rename(self.declaration)
        real = self.metadata / 'core.json'
        destination = self.work / 'real-catalog'
        real.rename(destination)
        real.symlink_to(destination)
        self.rejected()

    def test_stage_path_parent_symlink_refuses(self):
        alias = self.work / 'stage-alias'
        alias.symlink_to(self.stage, target_is_directory=True)
        with self.assertRaises(producer.EnvelopeError):
            producer.complete(alias, self.declaration, 'a' * 32)
        self.assertFalse((self.stage / 'image.json').exists())

    def test_existing_envelope_or_pending_residue_is_preserved(self):
        for name in ['image.json', '.image-pending-owned-by-another-writer']:
            with self.subTest(name=name):
                target = self.stage / name
                target.write_bytes(b'preserve this object')
                self.rejected('fresh stage')
                self.assertEqual(target.read_bytes(), b'preserve this object')
                target.unlink()

    def test_independent_stage_lock_refuses(self):
        with publisher.opened(str(self.stage), publisher.DIRECTORY) as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.rejected()
        self.assertFalse((self.stage / 'image.json').exists())

    def test_source_or_author_mutation_before_publication_refuses_and_cleans_only_owned_pending(self):
        for target in ['source', 'author']:
            with self.subTest(target=target):
                original = (self.tree / 'private/config').read_bytes()
                def fault(point):
                    if point == 'before-publication':
                        if target == 'source':
                            (self.tree / 'private/config').write_bytes(b'changed during finalizer')
                        else:
                            self.change_plan(lambda value: value['root'].update(uid=999))
                result = self.rejected(fault=fault)
                self.assertFalse(result['publication_attempted'])
                self.assertEqual(result['pending_cleanup'], 'removed-owned')
                self.assertEqual(sorted(path.name for path in self.stage.iterdir()), ['metadata', 'tree'])
                (self.tree / 'private/config').write_bytes(original)
                self.declaration.write_bytes(self.authored_bytes)

    def test_detached_tree_replacement_is_rejected(self):
        def fault(point):
            if point == 'before-publication':
                self.tree.rename(self.work / 'detached-original')
                self.tree.mkdir(mode=0o700)
        self.rejected('named leaf changed', fault=fault)
        self.assertFalse((self.stage / 'image.json').exists())

    def test_pending_byte_corruption_is_rejected_before_publication(self):
        def fault(point):
            if point == 'before-publication':
                path = next(self.stage.glob('.image-pending-*'))
                path.write_bytes(b'changed pending bytes')
        result = self.rejected(fault=fault)
        self.assertFalse(result['publication_attempted'])
        self.assertFalse((self.stage / 'image.json').exists())

    def test_substituted_pending_name_is_preserved(self):
        replacement = None
        def fault(point):
            nonlocal replacement
            if point == 'file-synced':
                pending = next(self.stage.glob('.image-pending-*'))
                pending.rename(self.work / 'detached-owned-pending')
                pending.write_bytes(b'unknown replacement')
                replacement = pending
        result = self.rejected(fault=fault)
        self.assertEqual(result['pending_cleanup'], 'retained-unverified')
        self.assertEqual(replacement.read_bytes(), b'unknown replacement')
        self.assertFalse((self.stage / 'image.json').exists())

    def test_prepublication_io_failures_remove_owned_file_and_leave_inputs(self):
        for phase in ['before-write', 'written', 'file-synced', 'before-publication']:
            with self.subTest(phase=phase):
                before = inventory(self.stage)
                def fault(point):
                    if point == phase:
                        raise OSError(errno.EIO, 'bounded per-invocation failure')
                result = self.rejected(fault=fault)
                self.assertEqual(result['pending_cleanup'], 'removed-owned')
                self.assertEqual(inventory(self.stage), before)

    def test_postpublication_failure_retains_envelope_but_never_reports_completion(self):
        def fault(point):
            if point == 'published':
                raise OSError(errno.EIO, 'acknowledgement failure')
        result = self.rejected(fault=fault)
        self.assertTrue(result['publication_attempted'])
        self.assertTrue(result['envelope_written'])
        self.assertFalse(result['completed'])
        self.assertTrue((self.stage / 'image.json').is_file())
        self.assertEqual(result['pending_cleanup'], 'published-retained')

    def test_configure_requires_explicit_root_and_known_component(self):
        for suffix in ['ROOT_UID 0 ROOT_GID 0 COMPONENT core', 'ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755 COMPONENT unknown',
                       'ROOT_UID 4294967295 ROOT_GID 0 ROOT_MODE 0755 COMPONENT core',
                       'ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755 COMPONENT core COMPONENT core']:
            with self.subTest(suffix=suffix):
                result, _ = self.configure(declare('plain') + 'darling_install_guest_metadata_declarations()\n'
                                           'darling_generate_guest_image_declarations(' + suffix + ')\n')
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn('Complete image declarations:', result.stdout)

    def test_cli_image_requires_the_current_full_catalog_set(self):
        components = ['cli', 'cli_gui_common', 'cli_python_common', 'core', 'core_native', 'ffi', 'system']
        def project(names):
            return ('set(COMPONENTS cli)\nset(DARLING_BUILD_MACHO ON)\n' +
                    ''.join(declare(name, 'directory', 0, 0, '0755', name) for name in names) +
                    'darling_install_guest_metadata_declarations()\n'
                    'darling_generate_cli_image_declarations()\n')
        result, directory = self.configure(project(reversed(components)))
        self.assertEqual(result.returncode, 0, result.stdout)
        build = directory / 'build'
        plan = json.loads((build / 'guest-image/declarations.json').read_bytes())
        self.assertEqual(plan['components'], components)
        self.assertEqual(plan['root'], {'uid': 0, 'gid': 0, 'mode': '0755'})
        self.assertEqual(plan['declarations_sha256'], sha((build / 'guest-metadata/generation.manifest').read_bytes()))
        self.assertEqual(plan['coverage'], 'unverified')
        self.assertIs(plan['installation_complete'], False)
        self.assertIs(plan['runtime_admitted'], False)
        # Reuse the same cache when switching from a native descriptor
        # build to Composefs. Only the managed path dispatch supports both.
        for managed in ('OFF', 'ON'):
            result = command(CMAKE, '-S', directory, '-B', build,
                             '-DDARLING_COMPOSEFS_INSTALLATION_ROOT:PATH=/fixture/composefs',
                             '-DDARLING_HELD_PATH_METADATA:BOOL=ON',
                             '-DDARLING_MANAGED_PATH_STAT:BOOL=' + managed)
            if managed == 'OFF':
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn('DARLING_MANAGED_PATH_STAT=ON', result.stdout)
            else:
                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertEqual(json.loads((build / 'guest-image/declarations.json').read_bytes()), plan)
        # Reuse the build directory so a stale system.json really exists.
        for names in [components[:-1], [c for c in components if c != 'ffi'], components + ['gui']]:
            with self.subTest(names=names):
                (directory / 'CMakeLists.txt').write_text(source(project(names)))
                result = command(CMAKE, '-S', directory, '-B', build)
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn('CLI image declarations:', result.stdout)

    def test_configure_requires_complete_selected_ancestor_structure(self):
        result, _ = self.configure(declare('implicit/child') + 'darling_install_guest_metadata_declarations()\n'
                                   'darling_generate_guest_image_declarations(ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755 COMPONENT core)\n')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('explicit selected directory ancestor', ' '.join(result.stdout.split()))

    def test_configure_rejects_overlapping_or_nonregular_alias_members(self):
        for alias in ['darling_declare_guest_image_alias("bin/tool" "bin/tool-alias")\ndarling_declare_guest_image_alias("bin/tool" "private/config")\n',
                      'darling_declare_guest_image_alias("bin" "bin/tool")\n',
                      'darling_declare_guest_image_alias("bin/tool-alias" "bin/tool")\n']:
            with self.subTest(alias=alias):
                result, _ = self.configure(BASE_DECLARATIONS + 'darling_install_guest_metadata_declarations()\n' + alias +
                                           'darling_generate_guest_image_declarations(ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755 COMPONENT core COMPONENT cli)\n')
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('Complete image declarations:', result.stdout)

    def test_configure_alias_arguments_preserve_semicolon_path_data(self):
        body = (declare('a;one') + declare('b;two') + 'darling_install_guest_metadata_declarations()\n'
                'darling_declare_guest_image_alias([=[a;one]=] [=[b;two]=])\n'
                'darling_generate_guest_image_declarations(ROOT_UID 0 ROOT_GID 0 ROOT_MODE 0755 COMPONENT core)\n')
        result, project = self.configure(body)
        self.assertEqual(result.returncode, 0, result.stdout)
        plan = json.loads((project / 'build/guest-image/declarations.json').read_bytes())
        self.assertEqual(plan['regular_aliases'], [['a;one', 'b;two']])


if __name__ == '__main__':
    if not shutil.which(CMAKE) or os.geteuid() == 0 or os.getuid() != os.geteuid() or os.getgid() != os.getegid():
        print('BLOCKED: native CMake and actual equal nonzero ordinary IDs are required', flush=True)
        raise SystemExit(2)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(CompleteEnvelope)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if result.skipped or result.testsRun == 0:
        print('BLOCKED: required envelope controls were not executed', flush=True)
        raise SystemExit(2)
    raise SystemExit(0 if result.wasSuccessful() else 1)
