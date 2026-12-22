#!/usr/bin/env python3
"""Synthetic decision/input controls, never a saved-ID guest qualification."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def load(name):
    specification = importlib.util.spec_from_file_location('saved_id_' + name, HERE / (name + '.py'))
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


decision = load('decision')
inputs = load('inputs')


def git(root, *arguments):
    return subprocess.run(['git', '-C', str(root), *arguments], check=True,
                          capture_output=True, timeout=15).stdout.decode().strip()


def commit(root):
    git(root, 'add', '.')
    git(root, '-c', 'user.name=Synthetic decision control',
        '-c', 'user.email=control@example.invalid', '-c', 'commit.gpgsign=false',
        'commit', '-qm', 'Synthetic control inputs')
    return git(root, 'rev-parse', 'HEAD')


class DecisionControls(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='saved-id-decision-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        old = decision.historical_module()
        for name in decision.ROOT_SOURCES | old.BOUND_SOURCES | {old.LEDGER, old.REVIEWER, decision.DECISION}:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        for relative, names in decision.COMPONENT_SOURCES.items():
            repository = self.root / relative
            repository.mkdir(parents=True)
            for name in names:
                target = repository / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / relative / name, target)
            git(repository, 'init', '-q')
            commit(repository)
        git(self.root, 'init', '-q')
        self.sha = commit(self.root)

    def record(self):
        return decision.receipt(self.root, self.sha)

    def change_decision(self, value):
        (self.root / decision.DECISION).write_text(json.dumps(value, sort_keys=True) + '\n')
        self.sha = commit(self.root)

    def decision(self):
        return json.loads((self.root / decision.DECISION).read_text())

    def test_bound_decision_preserves_historical_review_and_no_runtime_claim(self):
        original = (self.root / decision.historical_module().LEDGER).read_bytes()
        result = self.record()
        self.assertEqual(result, self.record())
        self.assertEqual(result['source_sha'], self.sha)
        self.assertTrue(result['development_rule_approved'])
        self.assertFalse(result['runtime_qualified'])
        self.assertFalse(result['native_target_qualified'])
        self.assertEqual((self.root / decision.historical_module().LEDGER).read_bytes(), original)
        self.assertEqual(set(result['component_heads']), set(decision.COMPONENT_SOURCES))

    def test_wrong_source_and_uncommitted_root_input_are_rejected(self):
        with self.assertRaises(ValueError): decision.receipt(self.root, 'f' * 40)
        path = self.root / (decision.DIRECTORY + 'credential-saved-ids.c')
        path.write_bytes(path.read_bytes() + b'\n/* changed input */\n')
        with self.assertRaisesRegex(ValueError, 'committed source'): self.record()
        self.sha = commit(self.root)
        with self.assertRaisesRegex(ValueError, 'development input changed'): self.record()

    def test_sourced_ipc_builder_is_bound_to_the_runner(self):
        path = self.root / 'tools/upstream-sudo/ordinary-ipc/build.sh'
        path.write_bytes(path.read_bytes() + b'\n# modified helper\n')
        self.sha = commit(self.root)
        with self.assertRaisesRegex(ValueError, 'development input changed: .*ordinary-ipc/build'):
            self.record()

    def test_prebuild_cli_rejects_changed_committed_runner_without_receipt(self):
        # Regression from integration run 187: a diagnostic-only change is
        # still a change to a bound input, even before any guest is built.
        name = 'tools/upstream-sudo/run-privilege-contracts.sh'
        path = self.root / name
        path.write_bytes(path.read_bytes() + b'\n# synthetic diagnostic\n')
        self.sha = commit(self.root)
        result = subprocess.run(
            [sys.executable, '-I', '-B', str(self.root / decision.PRODUCER),
             '--source-root', str(self.root), '--source-sha', self.sha],
            capture_output=True, text=True, timeout=15)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, '')
        self.assertIn('Approved development input changed: ' + name, result.stderr)

    def test_runtime_and_native_qualification_cannot_be_promoted(self):
        original = self.decision()
        for key in ('runtime_qualified', 'native_target_qualified'):
            changed = dict(original, **{key: True})
            self.change_decision(changed)
            with self.subTest(key=key), self.assertRaises(ValueError): self.record()

    def test_authorization_scope_and_rule_cannot_silently_change(self):
        original = self.decision()
        for key in ('approval', 'rule', 'target_scope'):
            changed = json.loads(json.dumps(original))
            changed[key] = {}
            self.change_decision(changed)
            with self.subTest(key=key), self.assertRaises(ValueError): self.record()

    def test_missing_root_or_component_binding_is_rejected(self):
        original = self.decision()
        for key in ('bound_sources', 'component_bound_sources'):
            changed = json.loads(json.dumps(original))
            changed[key].pop(next(iter(changed[key])))
            self.change_decision(changed)
            with self.subTest(key=key), self.assertRaises(ValueError): self.record()

    def test_dirty_component_wrong_gitlink_and_changed_committed_component_fail(self):
        relative = 'src/external/darlingserver'
        repository = self.root / relative
        path = repository / 'duct-tape/src/task-credentials.c'
        path.write_bytes(path.read_bytes() + b'\n/* changed component */\n')
        with self.assertRaisesRegex(ValueError, 'committed source'): self.record()
        commit(repository)
        with self.assertRaisesRegex(ValueError, 'candidate gitlink'): self.record()
        self.sha = commit(self.root)
        with self.assertRaisesRegex(ValueError, 'component input changed'): self.record()

    def test_moved_credential_comparison_remains_source_bound(self):
        relative = 'src/external/darlingserver'
        header = 'duct-tape/include/darlingserver/duct-tape/credentials.h'
        original = self.decision()
        self.assertIn(header, self.record()['component_bound_sources'][relative])
        changed = json.loads(json.dumps(original))
        changed['component_bound_sources'][relative].pop(header)
        self.change_decision(changed)
        with self.assertRaisesRegex(ValueError, 'component source set changed'):
            self.record()
        self.change_decision(original)
        path = self.root / relative / header
        path.write_bytes(path.read_bytes() + b'\n/* changed comparison input */\n')
        commit(self.root / relative)
        self.sha = commit(self.root)
        with self.assertRaisesRegex(ValueError, 'component input changed: .*credentials.h'):
            self.record()

    def test_pure_credential_transition_remains_source_bound(self):
        relative = 'src/external/darlingserver'
        header = 'duct-tape/src/credential-transition.h'
        original = self.decision()
        self.assertIn(header, self.record()['component_bound_sources'][relative])
        changed = json.loads(json.dumps(original))
        changed['component_bound_sources'][relative].pop(header)
        self.change_decision(changed)
        with self.assertRaisesRegex(ValueError, 'component source set changed'):
            self.record()
        self.change_decision(original)
        path = self.root / relative / header
        path.write_bytes(path.read_bytes() + b'\n/* changed transition input */\n')
        commit(self.root / relative)
        self.sha = commit(self.root)
        with self.assertRaisesRegex(ValueError, 'component input changed: .*credential-transition.h'):
            self.record()

    def test_historical_observation_change_is_not_upgraded(self):
        path = self.root / decision.historical_module().LEDGER
        value = json.loads(path.read_text())
        value['security_rule_approved'] = True
        path.write_text(json.dumps(value))
        self.sha = commit(self.root)
        with self.assertRaises(ValueError): self.record()

    def test_root_and_component_aliases_are_rejected(self):
        path = self.root / (decision.DIRECTORY + 'APPROVED-DEVELOPMENT.md')
        saved = self.root / 'outside'
        path.rename(saved)
        path.symlink_to(saved)
        with self.assertRaises(ValueError): self.record()

    def test_cli_success_is_only_development_receipt_and_no_junit(self):
        command = [sys.executable, '-I', str(self.root / decision.PRODUCER),
                   '--source-root', str(self.root), '--source-sha', self.sha]
        result = subprocess.run(command, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(json.loads(result.stdout)['runtime_qualified'])
        self.assertEqual(result.stderr, '')
        self.assertFalse(list(self.root.rglob('*.xml')))
        command[-1] = 'f' * 40
        result = subprocess.run(command, capture_output=True, text=True, timeout=15)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, '')


class ProbeInputControls(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='saved-id-inputs-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.built = self.root / 'built'
        self.installed = self.root / 'installed'
        self.runtime = self.root / 'runtime.json'
        self.decision = self.root / 'decision.json'
        self.sha = 'a' * 40
        # These are inert bytes, never executed or represented as a real image.
        self.built.write_bytes(b'\xcf\xfa\xed\xfe' + b'synthetic probe bytes')
        shutil.copyfile(self.built, self.installed)
        self.runtime.write_text(json.dumps({'darling': {'commit': self.sha}}))
        self.decision.write_text(json.dumps({'format': 1, 'kind': 'paired-id-development-decision',
            'source_sha': self.sha, 'review_status': 'approved-development',
            'development_rule_approved': True, 'runtime_qualified': False, 'native_target_qualified': False}))

    def record(self):
        return inputs.observe(self.built, self.installed, self.runtime, self.decision, self.sha)

    def modeled_protection(self):
        # Only native protection metadata is modeled. Actual opens, bytes,
        # paths and before/after identity checks remain real ordinary files.
        original_fstat = os.fstat
        original_stat = os.stat
        inode = self.installed.stat().st_ino
        def rewrite(value):
            if value.st_ino != inode:
                return value
            result = {name: getattr(value, name) for name in dir(value) if name.startswith('st_')}
            result.update(st_uid=0, st_gid=0, st_mode=stat.S_IFREG | 0o6755)
            return SimpleNamespace(**result)
        return (patch.object(inputs.os, 'fstat', lambda fd: rewrite(original_fstat(fd))),
                patch.object(inputs.os, 'stat', lambda *a, **kw: rewrite(original_stat(*a, **kw))))

    def test_ordinary_unprotected_input_is_not_accepted(self):
        with self.assertRaisesRegex(ValueError, 'backing precondition'): self.record()

    def test_modeled_input_stays_unqualified_and_binds_actual_bytes(self):
        first, second = self.modeled_protection()
        with first, second:
            result = self.record()
            self.assertEqual(result, self.record())
        self.assertFalse(result['guest_executed'])
        self.assertFalse(result['runtime_qualified'])
        self.assertEqual(result['image_sha256'], hashlib.sha256(self.built.read_bytes()).hexdigest())

    def test_different_payload_and_non_macho_bytes_are_rejected(self):
        self.installed.write_bytes(self.built.read_bytes() + b'different')
        with self.assertRaisesRegex(ValueError, 'differs'): self.record()
        self.built.write_bytes(b'not Mach-O')
        self.installed.write_bytes(self.built.read_bytes())
        with self.assertRaisesRegex(ValueError, 'Mach-O'): self.record()

    def test_symlink_fifo_empty_and_oversize_inputs_are_rejected(self):
        self.installed.unlink()
        self.installed.symlink_to(self.built)
        with self.assertRaises(OSError): self.record()
        self.installed.unlink()
        os.mkfifo(self.installed)
        with self.assertRaises(ValueError): self.record()
        self.installed.unlink()
        self.installed.touch()
        with self.assertRaises(ValueError): self.record()
        self.installed.write_bytes(self.built.read_bytes())
        with patch.object(inputs, 'IMAGE_LIMIT', 4), self.assertRaises(ValueError): self.record()

    def test_wrong_source_or_promoted_decision_is_rejected(self):
        original = json.loads(self.decision.read_text())
        for key, value in (('source_sha', 'b' * 40), ('runtime_qualified', True),
                           ('native_target_qualified', True), ('development_rule_approved', False)):
            self.decision.write_text(json.dumps(dict(original, **{key: value})))
            with self.subTest(key=key), self.assertRaises(ValueError): self.record()

    def test_before_after_record_detects_an_installed_image_replacement(self):
        first, second = self.modeled_protection()
        with first, second: before = self.record()
        replacement = self.root / 'replacement'
        replacement.write_bytes(self.built.read_bytes())
        replacement.replace(self.installed)
        first, second = self.modeled_protection()
        with first, second: after = self.record()
        self.assertEqual(before['image_sha256'], after['image_sha256'])
        self.assertNotEqual(before, after)


if __name__ == '__main__':
    unittest.main()
