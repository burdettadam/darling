#!/usr/bin/env python3
"""Offline parser/transport refusal controls; no native execution is claimed."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest


HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location('selection_recovery', HERE / 'recover-selection.py')
recovery = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(recovery)


class SelectionRecovery(unittest.TestCase):
    def test_coherent_case_policy_cannot_replace_independent_outer_selection(self):
        independent = {'generation_id': 'a' * 32, 'manifest_sha256': 'b' * 64}
        recovery.policy_binding(dict(independent), independent)
        for field, changed in (('generation_id', 'c' * 32), ('manifest_sha256', 'd' * 64)):
            with self.subTest(field=field):
                # A record and its argv can agree with each other while both
                # selecting a different policy from the native invocation.
                with self.assertRaisesRegex(ValueError, 'independent outer selection'):
                    recovery.policy_binding({**independent, field: changed}, independent)
        with self.assertRaisesRegex(ValueError, 'independent outer selection'):
            recovery.policy_binding(independent, None)

    def test_old_five_join_evidence_and_changed_case_membership_are_refused(self):
        api = SimpleNamespace(AUTHORITY_OUTCOMES=recovery.OUTCOMES)
        lifecycle = SimpleNamespace(CASES=recovery.CASES, expanded_details=lambda value: value,
                                    validate_selector=lambda value: None)
        recovery.profile(api, lifecycle)
        api.AUTHORITY_OUTCOMES = recovery.common.OUTCOMES
        with self.assertRaisesRegex(ValueError, 'six-join, sixteen-case'):
            recovery.profile(api, lifecycle)
        api.AUTHORITY_OUTCOMES = recovery.OUTCOMES
        lifecycle.CASES = recovery.CASES[:-1]
        with self.assertRaisesRegex(ValueError, 'six-join, sixteen-case'):
            recovery.profile(api, lifecycle)

    def test_transport_rechecks_actual_preserved_and_working_bytes(self):
        with tempfile.TemporaryDirectory(prefix='darling-selection-recovery-') as temporary:
            base = Path(temporary)
            args = SimpleNamespace(work=base / 'work', evidence=base / 'evidence')
            for name in recovery.ORIGINAL_FILES[:-1]:
                for parent in (args.work, args.evidence):
                    path = parent / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes((name + '\n').encode())
            host, rows = {'transport': {'files': {}}}, []
            for name in ('guest-report.json', 'native.json', 'native.stderr', 'sources-before.json',
                         'sources-after.json', 'tools-before.json', 'tools-after.json'):
                preserved = 'sources-before.json' if name.startswith('sources-') else \
                    'guest/tools-before.json' if name.startswith('tools-') else 'guest/' + name
                raw = (args.evidence / preserved).read_bytes()
                (args.work / 'guest' / name).write_bytes(raw)
                host['transport']['files'][name] = {'status': 'extracted', 'bytes': len(raw), 'sha256': recovery.sha(raw)}
                rows.append({'guest_file': name, 'preserved_as': preserved, 'bytes': len(raw),
                             'sha256': recovery.sha(raw), 'transport_match': True})
            extraction = {'guest_transport_reconciliation': rows}
            recovery.transport(args, host, extraction)
            changed = args.work / 'guest/native.json'
            changed.write_bytes(changed.read_bytes() + b' ')
            with self.assertRaisesRegex(ValueError, 'transported guest bytes changed'):
                recovery.transport(args, host, extraction)
            changed.write_bytes((args.evidence / 'guest/native.json').read_bytes())
            bad = copy.deepcopy(extraction)
            bad['guest_transport_reconciliation'][0]['preserved_as'] = '../escape'
            with self.assertRaisesRegex(ValueError, 'preservation map differs'):
                recovery.transport(args, host, bad)

    def test_compressed_failure_details_expand_without_promoting_a_result(self):
        lifecycle = recovery.load('selection_recovery_detail_control', HERE / 'startup.py')
        detail = {'image_lock': {'digest': 'a' * 64}, 'lock_observations': [],
                  'selected_image_retained': False, 'selected_unique_retained': False}
        receipt = {'status': 'failed', 'startup_owner_joined': False, 'startup_coordinator_joined': False,
                   'installed_selector_joined': False, 'cases': {'normal': {
                       'status': 'failed', 'retired_gc': {'detail_ref': 0},
                       'selector_publication_failure': {'status': 'failed', 'selection_published': None}}},
                   'detail_table': [{'sha256': lifecycle.backing.sha256(lifecycle.encoded(detail)), 'value': detail}]}
        original = copy.deepcopy(receipt)
        expanded, summary = recovery.startup_summary(receipt, lifecycle,
            {'mount_helper_sha256': 'b' * 64, 'authority': {'consumer_sha256': 'c' * 64}}, None)
        self.assertEqual(expanded['cases']['normal']['retired_gc'], detail)
        self.assertEqual(summary['cases']['normal']['retired_gc'], detail)
        self.assertIs(summary['validated'], False)
        self.assertEqual(summary['cases']['normal']['selector_publication_failure'],
                         {'status': 'failed', 'selection_published': None})
        self.assertEqual(receipt, original)
        damaged = copy.deepcopy(receipt)
        damaged['detail_table'][0]['value']['selected_image_retained'] = True
        with self.assertRaisesRegex(ValueError, 'digest differs'):
            recovery.startup_summary(damaged, lifecycle, {}, None)

    def test_compressed_commands_keep_failure_and_count_real_table_entries(self):
        lifecycle = recovery.load('selection_recovery_inline_control', HERE / 'startup.py')
        command = {'label': 'retirement observation', 'elapsed_ms': 1}
        receipt = {'status': 'failed', 'startup_owner_joined': False, 'startup_coordinator_joined': False,
                   'installed_selector_joined': False, 'cases': {'normal': {
                       'status': 'failed', 'commands': [{'detail_ref': 0}],
                       'cleanup_error': 'actor not retired'}},
                   'detail_table': [{'sha256': lifecycle.backing.sha256(lifecycle.encoded(command)),
                                     'value': command}]}
        original = lifecycle.expanded_details(receipt)
        compressed = lifecycle._pack_inline_commands(receipt)
        compressed['detail_table'] = lifecycle._compressed_list(lifecycle.encoded(receipt['detail_table']))
        for value in (receipt, compressed):
            before = lifecycle.encoded(value)
            expanded, summary = recovery.startup_summary(value, lifecycle, {'mount_helper_sha256': 'b' * 64}, None)
            self.assertEqual(expanded, original)
            self.assertFalse(summary['validated'])
            self.assertEqual(summary['detail_entries'], 1)
            self.assertEqual(lifecycle.encoded(value), before)

    def test_log_path_and_generated_evidence_refusals_preserve_originals(self):
        with self.assertRaisesRegex(ValueError, 'unsafe evidence group'):
            recovery.common.safe_log_groups(b'::group::composefs-authority-linux73/../escape\n{}\n\n::endgroup::\n')
        with tempfile.TemporaryDirectory(prefix='darling-selection-recovery-') as temporary:
            path = Path(temporary) / 'verification.json'
            recovery.write_once(path, b'{"result":"failed"}\n')
            with self.assertRaisesRegex(ValueError, 'already differs'):
                recovery.write_once(path, b'{"result":"completed"}\n')
            self.assertEqual(json.loads(path.read_bytes())['result'], 'failed')


if __name__ == '__main__':
    unittest.main()
