#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Join actual ordinary publication to the actual C++ generation authority.

Successful generation.json bytes are produced only by the existing publisher.
Negative cases deliberately alter an already published development fixture.
No native-root trust, successful handle result, or admission is mocked.
"""
import argparse
import errno
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('generation_publication_controls', ROOT / 'tests/image-generation.py')
publication = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(publication)
CONSUMER = None


def compile_consumer(server, destination):
    sources = ['image-generation', 'guest-metadata', 'startup-directories', 'protected-installation',
               'filesystem-object', 'readable-object', 'filesystem-authority', 'filesystem-records',
               'filesystem-path-context', 'filesystem-path-resolver', 'utility']
    command = [os.environ.get('CXX', 'c++'), '-std=c++17', '-g', '-O1', '-Wall', '-Wextra', '-Werror',
               '-pthread', '-I' + str(server / 'include'),
               '-I' + str(server / 'internal-include')]
    if os.environ.get('IMAGE_GENERATION_AUTHORITY_SANITIZE') == '1':
        command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-sanitize-recover=undefined']
    command += [str(server / 'tests/host/image_generation_authority_test.cpp')]
    command += [str(server / ('src/' + name + '.cpp')) for name in sources]
    command += ['-lcrypto', '-lmount', '-Wl,--wrap=name_to_handle_at', '-o', str(destination)]
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=90)
    if result.returncode:
        raise RuntimeError(result.stdout)


class GenerationAuthority(unittest.TestCase):
    def setUp(self):
        self.fixture = publication.ImageGeneration('runTest')
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.receipt, self.generation, self.manifest = self.fixture.publish()
        self.identifier = self.receipt['generation_id']

    def consumer(self, command='read', identifier=None, scenario=None, work=None):
        args = [str(CONSUMER), command, str(self.generation), identifier or self.identifier]
        if command != 'read':
            work = work or Path(tempfile.mkdtemp(prefix='consumer-', dir=self.fixture.base))
            args += [str(work), str(scenario)]
        result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stdout)
        if command == 'read':
            match = re.fullmatch(r'RESULT: (-?\d+)\n', result.stdout)
            self.assertIsNotNone(match, result.stdout)
            return int(match.group(1))
        print(result.stdout, end='')
        self.assertNotIn('FAIL', result.stdout)
        return result.stdout

    def save_manifest(self):
        (self.generation / 'generation.json').write_bytes(publication.json_bytes(self.manifest))

    def bind_changed_input(self, name, value):
        data = publication.json_bytes(value)
        (self.generation / name).write_bytes(data)
        if name == 'input.json':
            self.manifest['input_sha256'] = publication.sha(data)
        else:
            self.manifest['metadata_sha256'][name.removeprefix('metadata/')] = publication.sha(data)
        self.save_manifest()

    def rebind_metadata(self, name, value):
        data = publication.json_bytes(value)
        (self.generation / 'metadata' / name).write_bytes(data)
        self.manifest['metadata_sha256'][name] = publication.sha(data)
        envelope = json.loads((self.generation / 'input.json').read_text())
        if name == 'payloads.manifest':
            envelope['payloads_sha256'] = publication.sha(data)
        self.bind_changed_input('input.json', envelope)

    def test_actual_publisher_to_authority_both_profiles(self):
        before = publication.snapshot(self.generation)
        for profile in (1, 2):
            with self.subTest(profile=profile):
                self.consumer('run', scenario=profile)
        self.assertEqual(publication.snapshot(self.generation), before)

    def test_actual_checkpoint_and_typed_resume_across_processes(self):
        before = publication.snapshot(self.generation)
        for profile in (1, 2):
            with self.subTest(profile=profile):
                work = Path(tempfile.mkdtemp(prefix='restart-', dir=self.fixture.base))
                self.consumer('checkpoint', scenario=profile, work=work)
                self.consumer('restart', scenario=profile, work=work)
        self.assertEqual(publication.snapshot(self.generation), before)

    def test_resume_identity_and_lifecycle_refusals_before_native_capture(self):
        for scenario in ('binding', 'unbound', 'profile', 'volume', 'generation', 'active', 'overflow', 'generic'):
            with self.subTest(scenario=scenario):
                self.consumer('resume-negative', scenario=scenario)

    def test_resume_compares_complete_stored_metadata_and_graph(self):
        for scenario in ('metadata-owner', 'metadata-mode', 'graph'):
            with self.subTest(scenario=scenario):
                self.consumer('resume-negative', scenario=scenario)

    def test_typed_resume_rejects_changed_retained_input(self):
        self.consumer('resume-negative', scenario='changed-input')

    def test_typed_resume_binds_exact_manifest_bytes_across_processes(self):
        work = Path(tempfile.mkdtemp(prefix='manifest-restart-', dir=self.fixture.base))
        self.consumer('checkpoint', scenario=2, work=work)
        path = self.generation / 'generation.json'
        path.write_bytes(path.read_bytes() + b' ')
        self.assertEqual(self.consumer(), 0)
        self.consumer('restart-refusal', scenario=2, work=work)

    def test_typed_resume_record_failure_before_replacement(self):
        self.consumer('resume-boundary', scenario='record-write-error')

    def test_typed_resume_record_failure_after_replacement(self):
        self.consumer('resume-boundary', scenario='record-renamed-error')

    def test_typed_resume_input_change_after_active_publication(self):
        self.consumer('resume-boundary', scenario='changed-after-publication')

    def test_typed_resume_preserves_live_output(self):
        self.consumer('resume-busy')

    def test_typed_resume_allocation_failure_after_active_publication(self):
        self.consumer('resume-allocation')

    def test_expected_id_mismatch(self):
        wrong = ('a' if self.identifier[0] != 'a' else 'b') + self.identifier[1:]
        self.assertEqual(self.consumer(identifier=wrong), -errno.ESTALE)

    def test_production_kind_and_claims_cannot_enter_development_reader(self):
        self.manifest.update(kind='darling-installed-image-generation', development_untrusted=False,
                             native_root_protection_observed=True)
        self.save_manifest()
        self.assertEqual(self.consumer(), -errno.EPERM)

    def test_development_native_root_claim_refuses(self):
        self.manifest['native_root_protection_observed'] = True
        self.save_manifest()
        self.assertEqual(self.consumer(), -errno.EPERM)

    def test_native_backing_owner_is_actual_caller(self):
        self.manifest['native_backing']['uid'] += 1
        self.save_manifest()
        self.assertEqual(self.consumer(), -errno.EPERM)

    def test_duplicate_root_field(self):
        path = self.generation / 'generation.json'
        data = path.read_bytes().replace(b'"format":1', b'"format":1,"format":1', 1)
        path.write_bytes(data)
        self.assertEqual(self.consumer(), -errno.EINVAL)

    def test_duplicate_nested_field(self):
        path = self.generation / 'generation.json'
        data = path.read_bytes().replace(b'"directory_mode":"0700"', b'"directory_mode":"0700","directory_mode":"0700"', 1)
        path.write_bytes(data)
        self.assertEqual(self.consumer(), -errno.EINVAL)

    def test_unknown_manifest_field(self):
        self.manifest['assume_trusted'] = True
        self.save_manifest()
        self.assertEqual(self.consumer(), -errno.EINVAL)

    def test_every_qualification_claim_refuses(self):
        for name in publication.publisher.FALSE_QUALIFICATIONS:
            with self.subTest(field=name):
                self.manifest[name] = True
                self.save_manifest()
                self.assertEqual(self.consumer(), -errno.EINVAL)
                self.manifest[name] = False

    def test_unsupported_format_refuses(self):
        self.manifest['format'] = 2
        self.save_manifest()
        self.assertEqual(self.consumer(), -errno.EINVAL)

    def test_incomplete_input_envelope_refuses_even_rehashed(self):
        envelope = json.loads((self.generation / 'input.json').read_text())
        envelope['coverage'] = 'partial'
        self.bind_changed_input('input.json', envelope)
        self.assertEqual(self.consumer(), -errno.EINVAL)

    def test_root_metadata_is_explicit_and_bound(self):
        self.manifest['root']['uid'] = 123
        self.save_manifest()
        self.assertEqual(self.consumer(), -errno.ESTALE)

    def test_declaration_metadata_cannot_disagree_with_bound_catalog(self):
        self.manifest['entries'][0]['uid'] += 1
        self.save_manifest()
        self.assertEqual(self.consumer(), -errno.ESTALE)

    def test_exact_catalog_input_bytes_are_bound(self):
        path = self.generation / 'metadata/core.json'
        path.write_bytes(path.read_bytes() + b' ')
        self.assertEqual(self.consumer(), -errno.ESTALE)

    def test_metadata_manifest_hash_set_is_exact(self):
        self.manifest['metadata_sha256']['unknown.json'] = '0' * 64
        self.save_manifest()
        self.assertEqual(self.consumer(), -errno.EINVAL)

    def test_payload_bytes_must_match_published_manifest(self):
        (self.generation / 'tree/bin/tool').write_bytes(b'altered payload')
        self.assertEqual(self.consumer(), -errno.ESTALE)

    def test_literal_symlink_text_must_match(self):
        link = self.generation / 'tree/link'
        link.unlink()
        link.symlink_to('/arbitrary/host/path')
        self.assertEqual(self.consumer(), -errno.ESTALE)

    def test_extra_tree_object_refuses(self):
        extra = self.generation / 'tree/extra'
        extra.write_bytes(b'extra')
        extra.chmod(0o600)
        self.assertEqual(self.consumer(), -errno.ESTALE)

    def test_missing_tree_object_refuses(self):
        (self.generation / 'tree/private/config').unlink()
        self.assertEqual(self.consumer(), -errno.ENOENT)

    def test_metadata_extra_name_refuses(self):
        (self.generation / 'metadata/unexpected').write_bytes(b'extra')
        self.assertEqual(self.consumer(), -errno.ESTALE)

    def test_container_extra_name_refuses(self):
        (self.generation / 'unexpected').mkdir(mode=0o700)
        self.assertEqual(self.consumer(), -errno.ESTALE)

    def test_metadata_symlink_refuses(self):
        path = self.generation / 'metadata/core.json'
        saved = self.fixture.base / 'saved-catalog'
        path.rename(saved)
        path.symlink_to(saved)
        self.assertEqual(self.consumer(), -errno.ELOOP)

    def test_declared_alias_cannot_be_replaced_by_equal_bytes(self):
        path = self.generation / 'tree/bin/tool-alias'
        data = path.read_bytes()
        path.unlink()
        path.write_bytes(data)
        path.chmod(0o600)
        self.assertEqual(self.consumer(), -errno.ESTALE)

    def test_external_regular_alias_refuses(self):
        os.link(self.generation / 'tree/bin/tool', self.fixture.base / 'external-alias')
        self.assertEqual(self.consumer(), -errno.ESTALE)

    def test_external_symlink_alias_refuses(self):
        os.link(self.generation / 'tree/link', self.fixture.base / 'external-symlink', follow_symlinks=False)
        self.assertEqual(self.consumer(), -errno.EINVAL)

    def test_nonprivate_published_input_refuses(self):
        (self.generation / 'metadata/core.json').chmod(0o640)
        self.assertEqual(self.consumer(), -errno.EPERM)

    def test_nonprivate_native_tree_mode_refuses(self):
        (self.generation / 'tree/bin').chmod(0o755)
        self.assertEqual(self.consumer(), -errno.EPERM)

    def test_missing_alias_declaration_refuses(self):
        self.manifest['regular_aliases'] = []
        envelope = json.loads((self.generation / 'input.json').read_text())
        envelope['regular_aliases'] = []
        self.bind_changed_input('input.json', envelope)
        self.assertEqual(self.consumer(), -errno.ESTALE)

    def test_overlapping_alias_groups_refuse(self):
        self.manifest['regular_aliases'] *= 2
        self.save_manifest()
        self.assertEqual(self.consumer(), -errno.EINVAL)

    def test_generation_manifest_byte_bound_before_allocation(self):
        with (self.generation / 'generation.json').open('r+b') as output:
            output.truncate(publication.publisher.MAX_METADATA + 1)
        self.assertEqual(self.consumer(), -errno.E2BIG)

    def test_input_envelope_byte_bound_before_allocation(self):
        with (self.generation / 'input.json').open('r+b') as output:
            output.truncate(publication.publisher.MAX_METADATA + 1)
        self.assertEqual(self.consumer(), -errno.E2BIG)

    def test_payload_size_bound_even_with_consistent_input_hashes(self):
        payload = json.loads((self.generation / 'metadata/payloads.manifest').read_text())
        payload['files'][0]['size'] = str(publication.publisher.MAX_FILE + 1)
        self.rebind_metadata('payloads.manifest', payload)
        self.assertEqual(self.consumer(), -errno.E2BIG)

    def test_metadata_hard_alias_refuses(self):
        os.link(self.generation / 'metadata/core.json', self.fixture.base / 'catalog-alias')
        self.assertEqual(self.consumer(), -errno.EINVAL)

    def test_missing_explicit_ancestor_refuses(self):
        # A valid publisher must itself reject the incomplete stage; the reader
        # also rejects an altered manifest before it can infer the missing owner.
        self.manifest['entries'] = [row for row in self.manifest['entries'] if row['path'] != 'private']
        self.save_manifest()
        self.assertEqual(self.consumer(), -errno.ESTALE)

    def test_complete_namespace_count_bound(self):
        # The reader and record capacity now cover the same complete namespace.
        # Deliberately alter only the manifest: no oversized image is published.
        template = self.manifest['entries'][0]
        self.manifest['entries'] = [dict(template, path='overflow%05d' % index) for index in range(16385)]
        self.save_manifest()
        self.assertEqual(self.consumer(), -errno.E2BIG)

    def test_large_complete_image_with_actual_publisher_and_pins(self):
        for index in range(12281):
            name = 'retained%05d' % index
            (self.fixture.tree / name).write_bytes(b'fixed large-image data\n')
            self.fixture.catalogs['core'].append(publication.entry(name, uid=124, gid=457, mode='0644'))
        self.fixture.refresh()
        self.receipt, self.generation, self.manifest = self.fixture.publish()
        self.identifier = self.receipt['generation_id']
        self.assertEqual(len(self.manifest['entries']), 12288)
        self.consumer('shared-pins')

    def test_shared_image_pins_with_actual_descriptor_budget(self):
        for index in range(600):
            name = 'retained%04d' % index
            (self.fixture.tree / name).write_bytes(b'fixed retained data\n')
            self.fixture.catalogs['core'].append(publication.entry(name, uid=124, gid=457, mode='0644'))
        self.fixture.refresh()
        self.receipt, self.generation, self.manifest = self.fixture.publish()
        self.identifier = self.receipt['generation_id']
        self.consumer('shared-pins')

    def test_source_change_before_construction(self):
        self.consumer('boundary', scenario='before')

    def test_actual_pin_key_substitution_during_construction(self):
        (self.fixture.tree / 'aaa-substitution').write_bytes(b'unchanged bytes at a replaced native object\n')
        self.fixture.catalogs['core'].append(publication.entry('aaa-substitution', uid=124, gid=457, mode='0644'))
        self.fixture.refresh()
        self.receipt, self.generation, self.manifest = self.fixture.publish()
        self.identifier = self.receipt['generation_id']
        self.consumer('substituted-pin')

    def test_tree_substitution_after_capture(self):
        self.consumer('boundary', scenario='tree-substitution')

    def test_source_change_after_record_publication(self):
        self.consumer('boundary', scenario='after-publication')

    def test_record_error_before_publication(self):
        self.consumer('boundary', scenario='record-write-error')

    def test_record_error_after_publication(self):
        self.consumer('boundary', scenario='record-renamed-error')

    def test_source_change_before_close(self):
        self.consumer('boundary', scenario='close-change')

    def test_source_change_after_clean_record_replacement(self):
        self.consumer('boundary', scenario='close-after-publication')

    def test_allocation_failure_after_clean_record_replacement(self):
        self.consumer('close-allocation')

    def test_actual_descriptor_exhaustion_preserves_output(self):
        self.consumer('exhaust')


def main():
    global CONSUMER
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--consumer', type=Path)
    parser.add_argument('--server-root', type=Path, default=ROOT / 'src/external/darlingserver')
    args, extra = parser.parse_known_args()
    if os.geteuid() == 0 or os.getegid() == 0:
        print('BLOCKED: ordinary native IDs are required; no root success stand-in', file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory(prefix='darling-image-authority-build-') as temporary:
        CONSUMER = args.consumer or Path(temporary) / 'consumer'
        if args.consumer is None:
            compile_consumer(args.server_root, CONSUMER)
        result = unittest.main(argv=[sys.argv[0]] + extra, exit=False, verbosity=2)
        return 0 if result.result.wasSuccessful() else 1


if __name__ == '__main__':
    sys.exit(main())
