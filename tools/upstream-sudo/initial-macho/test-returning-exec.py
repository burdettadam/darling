#!/usr/bin/env python3
"""Modeled receipt and controller ordering only; no native execution evidence."""
import copy
from contextlib import contextmanager
import errno
import importlib.util
import json
from pathlib import Path
import signal
import tempfile
import unittest
from unittest.mock import Mock, patch


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('initial_returning_receipt_helpers', HERE / 'tests.py')
helpers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helpers)
c, f = helpers.c, helpers.f
HELD = (128 << 16) | (signal.SIGTRAP << 8) | 0x7f
SYSCALL = ((signal.SIGTRAP | 0x80) << 8) | 0x7f


def controls(initial):
    result = {}
    for key, phase in (('bind', 'returning-exec-bind'), ('bind_sent', 'returning-exec-bind-sent'),
                       ('cancelled', 'returning-exec-cancelled')):
        cancelled = key == 'cancelled'
        result[key] = {'format': 1, 'phase': phase, 'native_pid': initial['child_pid'],
            'process_identity': initial['request']['process_identity'], 'thread_identity': 8,
            'attempt': 1, 'image_sequence': 0, 'exec_sequence': 1, 'checkout_replies': 1,
            'bind_replies': int(key != 'bind'), 'cancel_replies': int(cancelled),
            'selected_pending': not cancelled, 'idle_predecessor': cancelled,
            'weak_attempt_expired': cancelled, 'weak_domain_expired': cancelled,
            'process_thread_alive': True}
    return result


def native_return(initial, generation=3):
    return {'format': 1, 'scope': 'owned-native-execve-error-return',
        **{key: copy.deepcopy(initial[key]) for key in
           ('actor_pid', 'child_pid', 'outer_actor_pid', 'outer_child_pid', 'source_identity', 'source_executable')},
        'tracer_pid': initial['supervisor_pid'], 'tracer_tid': initial['supervisor_pid'],
        'generation': generation, 'audit_arch': 0xc000003e, 'syscall_number': 59,
        'expected_errno': errno.E2BIG, 'stops_observed': 6,
        'arm': {'wait_status': HELD, 'seconds': 5, 'max_stops': 128},
        'entry': {'wait_status': SYSCALL, 'stop_index': 5, 'audit_arch': 0xc000003e, 'syscall_number': 59},
        'exit': {'wait_status': SYSCALL, 'stop_index': 6, 'audit_arch': 0xc000003e,
                 'return_value': -errno.E2BIG, 'is_error': True},
        'initial_unpaired_exit': True, 'syscall_info_metadata_only': True,
        'guest_transaction_qualified': False}


def final_observation(row):
    initial = row['initial_image_memory_handoff']
    value = {'format': 1, 'scope': 'ordinary-returning-exec', 'failure': 0,
        'native_pid': initial['child_pid'], 'process_identity': initial['request']['process_identity'],
        'thread_identity': 8, 'request_pid': 1, 'request_tid': 1, 'request_architecture': 2,
        'credential_pid': initial['child_pid'], 'credential_uid': 1001, 'credential_gid': 1001,
        'bind_gate_count': 1, 'bind_sent_stage_count': 1, 'cancelled_stage_count': 1,
        'armed': True, 'failed': False, 'retry_released': True}
    for number, key, used in ((1, 'attempt_a', {'checkout', 'bind', 'cancel'}),
                              (2, 'attempt_b', {'checkout', 'bind', 'checkin', 'admit', 'confirm', 'complete'})):
        value[key] = {'attempt': number, 'image_sequence_at_bind': 0, 'exec_sequence_at_bind': number,
            # Each preparation may capture a distinct sealed native payload.
            'source_device': 13, 'source_inode': 113 + number,
            'source_size': row['replacement_image']['bytes'],
            'source_sha256': row['replacement_image']['sha256'],
            **dict.fromkeys(('pending_selected_observed', 'credential_plan_observed',
                             'startup_bound_observed', 'weak_attempt_expired', 'weak_domain_expired'), True),
            'rpc': {phase: {'requests': int(phase in used), 'sent_replies': int(phase in used),
                           'reply_code': 0, 'authenticated': phase in used, 'destination_matched': phase in used}
                    for phase in ('checkout', 'bind', 'cancel', 'checkin', 'admit', 'confirm', 'complete')}}
    value['checkpoint'] = {'image_sequence': 0, 'last_exec_attempt': 1,
        **dict.fromkeys(('idle_predecessor', 'same_process_thread', 'memory_owner_same', 'memory_identity_same',
                        'committed_credentials_same', 'groups_same', 'signing_same', 'accepted_signing_same',
                        'process_thread_alive', 'weak_attempt_expired', 'weak_domain_expired'), True)}
    value['replacement_submission'] = {'attempt': 2, 'image_sequence': 2, 'exec_sequence': 2,
        'capture_count': 1, 'admission_observed': 1, 'seal_attempted': False,
        **dict.fromkeys(('active_call_matches_request', 'current_selection_observed', 'capture_unpublished',
                        'supplied_domain_matches_selected', 'domain_idle_before', 'completed', 'pre_completion_credentials_same'), True)}
    return value


def complete_result(binding):
    value = helpers.OrdinaryReplacementReceiptControls.result(binding)
    row = copy.deepcopy(value['cases'][-1])
    row['name'] = row['native']['case'] = c.RETURNING_EXEC_CASE
    row['replacement_output'] = list(f.RETURNING_EXEC_OUTPUT)
    stdout = ('\n'.join(f.RETURNING_EXEC_OUTPUT) + '\n').encode()
    row['native']['startup_streams'].update(stdout_bytes=len(stdout), stdout_sha256=c.reference(stdout)['sha256'])
    replacement = row['native']['ordinary_replacement']
    replacement.update(attempt=2, image_sequence=2, last_exec_attempt=2)
    replacement['replacement_image_memory']['image_sequence'] = 2
    row['replacement_image_memory_transport']['last_capture']['image_sequence'] = 2
    for phase in ('admit', 'confirm'):
        row['replacement_standard_slots'][phase].update(attempt=2, image_sequence=2)
    trace = row['native_exec_observation']
    # Real loader layout retries can precede the initial capture. Do not assume
    # that the initial selected image always corresponds to native generation 1.
    trace['captures'][0]['generation'] = 3
    trace['captures'][1]['image_sequence'] = 2
    for sample in trace['samples']:
        sample.update(attempt=2, image_sequence=2)
    row['returning_exec_controls'] = controls(row['initial_image_memory_handoff'])
    row['native_exec_return_observation'] = native_return(row['initial_image_memory_handoff'])
    row['native']['returning_exec_observation'] = final_observation(row)
    value['cases'].append(row)
    value.update(format=15, case_count=5, ordinary_returning_exec_observed=True)
    return value


def failed_rows(complete, raw):
    rows = copy.deepcopy(complete['cases'])
    row = rows[-1]
    row.update(status='failed', error='ValueError: unexpected terminal output',
               cleanup_error='OSError: root cleanup failed', namespace_retired=False,
               root_fixture_removed=False, payload_unchanged=False)
    actor = object.__new__(f.InitialActor)
    actor.error, actor.pending = raw, raw[:4096]
    actor.last_record = c.encoded(row['native'])
    actor._last_returning_marker = 'DONE'
    actor.records = []
    actor.output_bytes = len(actor.error) + len(actor.pending) + len(actor.last_record)
    actor._native_exec_observer = None
    row['actor_diagnostics'] = actor.diagnostics()
    row['server_diagnostic'] = {**c.reference(raw), 'text': raw[:4096].decode('utf-8', 'replace'),
                                'truncated': len(raw) > 4096}
    return rows


def returning_result(binding, rows):
    with patch.object(f, 'run_case', side_effect=copy.deepcopy(rows)):
        return f.run_cases('/unused', {'initial_macho': binding}, 1001, 1001,
                           ordinary_replacement=True, ordinary_returning_exec=True)


class ScriptedController:
    """Scripted Python collaborators, never an emulation of Server or ptrace."""
    def __init__(self, stages, receipt):
        self.stages = iter(copy.deepcopy(list(stages.values())))
        self.receipt = copy.deepcopy(receipt)
        self.actions = []
        self.held = False

    def receive_returning_exec_stage(self, *, marker=None, seconds):
        value = next(self.stages)
        self.actions.append(('receive', value['phase'], marker, self.held))
        return value

    def release_returning_exec(self, command):
        self.actions.append(('release', command, self.held))

    def diagnostics(self):
        return {'captures': 1, 'samples': 0, 'last_error': None, 'last_capture_generation': 3}

    @contextmanager
    def held_sample(self, *, expected_generation):
        self.held = True
        self.actions.append(('hold', expected_generation))
        try:
            yield expected_generation
        finally:
            self.actions.append(('resume', expected_generation))
            self.held = False

    def arm_exec_return(self, *, expected_generation, expected_errno):
        self.actions.append(('arm', expected_generation, expected_errno, self.held))

    def exec_return_receipt(self):
        self.actions.append(('receipt', self.held))
        return copy.deepcopy(self.receipt)


class ReturningExecModeledControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = helpers.PayloadControls(methodName='runTest')
        cls.payload.setUp()
        cls.addClassCleanup(cls.payload.tearDown)
        cls.binding = cls.payload.streams_binding(regular_file_read=True, directory_descriptions=True,
            directory_enumeration=True, path_queries=True, ordinary_replacement=True, ordinary_returning_exec=True)
        cls.result = complete_result(cls.binding)
        cls.row = cls.result['cases'][-1]

    def test_complete_result15_fits_existing_bound_and_requires_return_marker(self):
        self.assertIs(f.validate_result(self.result, self.binding), self.result)
        self.assertEqual(self.result['case_count'], 5)
        self.assertLessEqual(len(c.encoded(self.result)), 48 * 1024)
        native = self.row['native']
        attempts = native['returning_exec_observation']
        self.assertNotEqual(attempts['attempt_a']['source_inode'], attempts['attempt_b']['source_inode'])
        def receive(markers):
            actor = object.__new__(f.InitialActor)
            actor.pending = bytearray(('\n'.join([*markers, json.dumps(native)]) + '\n').encode())
            actor.records = []
            return actor.receive_replacement(name=c.RETURNING_EXEC_CASE)
        self.assertEqual(receive(f.RETURNING_EXEC_OUTPUT), (native, list(f.RETURNING_EXEC_OUTPUT)))
        with self.assertRaises(ValueError):
            receive(f.REPLACEMENT_OUTPUT)
        actor = object.__new__(f.InitialActor)
        actor.pending = bytearray(('\n'.join([*f.RETURNING_EXEC_OUTPUT[2:], json.dumps(native)]) + '\n').encode())
        actor.records = []
        self.assertEqual(actor.receive_replacement(name=c.RETURNING_EXEC_CASE,
            prefix_markers=f.RETURNING_EXEC_OUTPUT[:2]), (native, list(f.RETURNING_EXEC_OUTPUT)))

    def test_late_failure_keeps_structured_evidence_within_export_bound(self):
        def previews(row):
            yield row['server_diagnostic']
            for key in ('stderr', 'pending_stdout', 'last_record'):
                yield row['actor_diagnostics'][key]

        for raw in (b'x' * 8192, b'\x80' * 8192, b'\0' * 8192, 'large "line"\n🌎'.encode() * 512):
            with self.subTest(prefix=raw[:8]):
                rows = failed_rows(self.result, raw)
                failed = returning_result(self.binding, rows)
                self.assertLessEqual(len(c.encoded(failed)), 48 * 1024)
                self.assertEqual(failed['cases'][-1]['actor_diagnostics']['last_returning_marker'], 'DONE')
                self.assertEqual(failed['status'], 'failed')
                for key in ('ordinary_returning_exec_observed', 'initial_macho_joined',
                            'macho_initial_execution_qualified'):
                    self.assertIs(failed[key], False)
                with self.assertRaises(ValueError):
                    f.validate_result(failed, self.binding)
                for original, actual in zip(previews(rows[-1]), previews(failed['cases'][-1])):
                    self.assertTrue(actual['text'])
                    self.assertLess(len(actual['text']), len(original['text']))
                    self.assertTrue(original['text'].startswith(actual['text']))
                    original.update(text=actual['text'], truncated=True)
                self.assertEqual(failed['cases'], rows)

    def test_irreducible_failure_preserves_errors_even_when_export_must_refuse(self):
        rows = failed_rows(self.result, b'x' * 8192)
        rows[-1]['error'] = 'x' * f.MAX_CLOSED_STDERR_RESULT
        failed = returning_result(self.binding, rows)
        self.assertGreater(len(c.encoded(failed)), f.MAX_CLOSED_STDERR_RESULT)
        self.assertEqual(failed['status'], 'failed')
        for key in ('error', 'cleanup_error', 'returning_exec_controls', 'native_exec_return_observation'):
            self.assertEqual(failed['cases'][-1][key], rows[-1][key])
        self.assertFalse(failed['ordinary_returning_exec_observed'])

    def test_small_failure_and_completed_receipts_are_unchanged(self):
        self.assertEqual(returning_result(self.binding, self.result['cases']), self.result)
        rows = failed_rows(self.result, b'short')
        rows[-1]['actor_diagnostics']['last_record'] = rows[-1]['actor_diagnostics']['stderr'].copy()
        failed = returning_result(self.binding, rows)
        self.assertLess(len(c.encoded(failed)), 48 * 1024)
        self.assertEqual(failed['cases'], rows)

    def test_failed_receive_survives_owner_close_error_and_retires_actor_and_pins(self):
        # Stop at the first receive, using only private temporary directories.
        owner, replacement, actor = Mock(), Mock(), Mock()
        owner.close.side_effect = OSError('owner close failed')
        replacement.proof = replacement.standard_slots = replacement.confirmed_standard_slots = None
        actor.receive.side_effect = ValueError('first receive failed')
        actor.diagnostics.return_value = {'records_received': 0}
        inputs = {'selection': {'generation_id': 'b' * 32, 'manifest_sha256': 'c' * 64},
                  'image': {'digest': 'a' * 64}, 'generation': 'g', 'image_path': 'i',
                  'target': 't', 'installed': 'd'}
        fixture = {'initial_macho': self.binding, 'probe': 'unused',
                   'runtime': {'loader': 'unused', 'library_path': 'unused'}}
        mkdir, real_open = tempfile.mkdtemp, f.os.open
        pins = []
        def open_pin(*args):
            pins.append(real_open(*args))
            return pins[-1]
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(f.contract, 'verify_payload'), \
                patch.object(f.tempfile, 'mkdtemp', side_effect=lambda **kw: mkdir(dir=directory)), \
                patch.object(f.os, 'open', side_effect=open_pin), patch.object(f.os, 'fchown'), \
                patch.object(f.startup, 'installation_fixture', return_value=inputs), \
                patch.object(f.server, 'InitialImageMemoryOwner', return_value=owner), \
                patch.object(f.server, 'ReplacementImageMemoryOwner', return_value=replacement), \
                patch.object(f, 'InitialActor', return_value=actor), \
                patch.object(f.server, 'cleanup_prefix') as prefix, patch.object(f.native, 'cleanup') as root:
            result = f.run_case(Path('/root/modeled'), fixture, 1001, 1001, c.RETURNING_EXEC_CASE,
                                memory_proc_root=99, replacement_memory=True)
            self.assertEqual(result['error'], 'ValueError: first receive failed')
            self.assertIn('owner close failed', result['cleanup_error'])
            self.assertEqual(result['status'], 'failed')
            self.assertTrue(result['all_children_reaped'])
            self.assertFalse(result['root_fixture_removed'])
            self.assertFalse(result['prefix_fixture_removed'])
            replacement.close.assert_called_once()
            actor.diagnostics.assert_called_once_with(collect_stderr=True)
            actor.close.assert_called_once()
            prefix.assert_not_called()
            root.assert_not_called()
            self.assertEqual(len(pins), 2)
            for pin in pins:
                with self.assertRaises(OSError):
                    f.os.fstat(pin)

    @staticmethod
    def actor_for(chunks):
        actor = object.__new__(f.InitialActor)
        actor.pending, actor.records = bytearray(), []
        actor.error, actor.last_record = b'', b''
        actor._native_exec_observer = None
        actor.output_bytes = 0
        remaining = iter(chunks)
        def read(unused_deadline):
            chunk = next(remaining)
            if not chunk:
                actor._stdout_eof = True
            actor.pending.extend(chunk)
            actor.output_bytes += len(chunk)
        actor._read = read
        return actor

    def test_stdout_eof_after_return_keeps_marker_and_incomplete_stage(self):
        marker = f.RETURNING_EXEC_OUTPUT[1]
        actor = self.actor_for([(marker + '\n').encode() + b'{"partial":', b''])
        with self.assertRaisesRegex(ValueError, 'stdout closed before a complete record'):
            actor.receive_returning_exec_stage(marker=marker)
        self.assertEqual(actor.diagnostics()['last_returning_marker'], 'RETURN')
        self.assertEqual(actor.pending, b'{"partial":')
        self.assertEqual(actor.records, [])

    def test_live_marker_stage_framing_accepts_coalesced_and_fragmented_reads(self):
        for key, marker in (('bind', f.RETURNING_EXEC_OUTPUT[0]), ('bind_sent', None),
                            ('cancelled', f.RETURNING_EXEC_OUTPUT[1])):
            stage = self.row['returning_exec_controls'][key]
            wire = ((marker + '\n') if marker else '').encode() + c.encoded(stage)
            for chunks in ([wire], [wire[:7], wire[7:len(wire) // 2], wire[len(wire) // 2:]]):
                with self.subTest(stage=key, fragments=len(chunks)):
                    actor = self.actor_for(chunks)
                    self.assertEqual(actor.receive_returning_exec_stage(marker=marker), stage)
                    self.assertFalse(actor.pending)
        stage = c.encoded(self.row['returning_exec_controls']['cancelled'])
        expected = (f.RETURNING_EXEC_OUTPUT[1] + '\n').encode()
        for wire in (stage, (f.RETURNING_EXEC_OUTPUT[0] + '\n').encode() + stage,
                     expected + expected + stage, expected + stage + b'{}\n'):
            with self.subTest(wire=wire), self.assertRaises(ValueError):
                self.actor_for([wire]).receive_returning_exec_stage(marker=f.RETURNING_EXEC_OUTPUT[1])

    def test_premature_return_marker_identifies_missing_bind_without_releasing_retry(self):
        pre, returned = [(line + '\n').encode() for line in f.RETURNING_EXEC_OUTPUT[:2]]
        for chunks in ([pre, returned], [pre + returned + b'{}\n'], [pre + returned[:12], returned[12:]]):
            with self.subTest(parts=len(chunks)):
                actor = self.actor_for(chunks)
                actor.release_returning_exec = Mock()
                observer, result = Mock(), {}
                with self.assertRaisesRegex(ValueError, '^returning exec received RETURN before Bind record$'):
                    f.observe_returning_exec_controls(actor, observer, self.row['initial_image_memory_handoff'], result)
                self.assertEqual(actor.last_record, returned.rstrip(b'\n'))
                self.assertEqual(actor.diagnostics()['last_returning_marker'], 'PRE')
                self.assertEqual(result['returning_exec_controls'], {})
                self.assertFalse(actor.records)
                actor.release_returning_exec.assert_not_called()
                self.assertFalse(observer.mock_calls)

    def test_returning_marker_survives_rejected_control_or_final_record(self):
        pre, returned, post, done = [(line + '\n').encode() for line in f.RETURNING_EXEC_OUTPUT]
        rejected = b'invalid record\n'
        for chunks, label in (([returned, rejected], 'RETURN'), ([post + rejected], 'POST'),
                              ([post, done + rejected], 'DONE')):
            with self.subTest(label=label):
                actor = self.actor_for(chunks)
                with self.assertRaises(ValueError):
                    if label == 'RETURN':
                        actor.receive_returning_exec_stage(marker=f.RETURNING_EXEC_OUTPUT[1])
                    else:
                        actor.receive_replacement(name=c.RETURNING_EXEC_CASE,
                                                  prefix_markers=f.RETURNING_EXEC_OUTPUT[:2])
                diagnostic = actor.diagnostics()
                self.assertEqual(diagnostic['last_returning_marker'], label)
                self.assertEqual(diagnostic['last_record']['text'], 'invalid record')
                self.assertFalse(actor.records)

        for name, wire in ((c.RETURNING_EXEC_CASE, returned), (c.REPLACEMENT_CASE, pre + rejected)):
            actor = self.actor_for([wire])
            with self.assertRaises(ValueError):
                actor.receive_replacement(name=name)
            self.assertNotIn('last_returning_marker', actor.diagnostics())

    def test_known_markers_identify_later_missing_records_without_echoing_payloads(self):
        pre, returned, post, done = [(line + '\n').encode() for line in f.RETURNING_EXEC_OUTPUT]
        for wire, marker, expected in ((returned, None, 'RETURN before BindSent'),
                (returned + post, f.RETURNING_EXEC_OUTPUT[1], 'POST before Cancel'),
                (returned + done, f.RETURNING_EXEC_OUTPUT[1], 'DONE before Cancel'),
                (pre + pre, f.RETURNING_EXEC_OUTPUT[0], 'PRE before Bind')):
            with self.subTest(expected=expected):
                actor = self.actor_for([wire + b'unrelated output\n'])
                with self.assertRaisesRegex(ValueError, '^returning exec received ' + expected + ' record$'):
                    actor.receive_returning_exec_stage(marker=marker)
                self.assertFalse(actor.records)
                self.assertEqual(actor.pending, b'unrelated output\n')

    def test_final_result_rejects_reused_attempt_or_unretired_predecessor_state(self):
        for path, change in (
                (('attempt_b', 'attempt'), 1),
                (('attempt_a', 'rpc', 'cancel', 'sent_replies'), 0),
                (('attempt_a', 'weak_domain_expired'), False),
                (('checkpoint', 'memory_owner_same'), False),
                (('attempt_a', 'source_size'), self.row['replacement_image']['bytes'] + 1),
                (('attempt_b', 'source_sha256'), 'f' * 64),
                (('replacement_submission', 'pre_completion_credentials_same'), False),
                (('replacement_submission', 'pre_completion_credentials_same'), 1),
                (('replacement_submission', 'seal_attempted'), True)):
            with self.subTest(path=path):
                changed = copy.deepcopy(self.result)
                target = changed['cases'][-1]['native']['returning_exec_observation']
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = change
                with self.assertRaises(ValueError):
                    f.validate_result(changed, self.binding)
        # Matching A/B content must still join the independently bound image.
        changed = copy.deepcopy(self.result)
        for key in ('attempt_a', 'attempt_b'):
            changed['cases'][-1]['native']['returning_exec_observation'][key]['source_sha256'] = 'f' * 64
        with self.assertRaises(ValueError):
            f.validate_result(changed, self.binding)

    def test_stages_reject_wrong_identity_order_and_missing_cancellation(self):
        for phase, field, value in (('bind', 'process_identity', 99), ('bind_sent', 'thread_identity', 9),
                ('bind_sent', 'phase', 'returning-exec-cancelled'), ('cancelled', 'cancel_replies', 0),
                ('cancelled', 'weak_attempt_expired', False), ('cancelled', 'attempt', True)):
            with self.subTest(phase=phase, field=field):
                changed = copy.deepcopy(self.row['returning_exec_controls'])
                changed[phase][field] = value
                with self.assertRaises(ValueError):
                    f.validate_returning_exec_controls(changed, self.row['initial_image_memory_handoff'])

    def test_native_return_rejects_wrong_error_abi_order_and_generation(self):
        for path, value in ((('audit_arch',), 0x40000003), (('exit', 'return_value'), -errno.ENOENT),
                (('exit', 'stop_index'), 4), (('arm', 'seconds'), 6), (('generation',), 4),
                (('guest_transaction_qualified',), True)):
            with self.subTest(path=path):
                changed = copy.deepcopy(self.row['native_exec_return_observation'])
                target = changed
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = value
                with self.assertRaises(ValueError):
                    f.validate_native_exec_return(changed, self.row['returning_exec_controls'],
                        self.row['initial_image_memory_handoff'], self.row['native_exec_observation'])

    def test_controller_keeps_bind_sent_held_and_releases_retry_after_native_return(self):
        model = ScriptedController(self.row['returning_exec_controls'], self.row['native_exec_return_observation'])
        result = {}
        f.observe_returning_exec_controls(model, model, self.row['initial_image_memory_handoff'], result)
        self.assertEqual(model.actions, [
            ('receive', 'returning-exec-bind', f.RETURNING_EXEC_OUTPUT[0], False),
            ('hold', 3), ('arm', 3, errno.E2BIG, True), ('release', b'B', True),
            ('receive', 'returning-exec-bind-sent', None, True), ('resume', 3),
            ('receive', 'returning-exec-cancelled', f.RETURNING_EXEC_OUTPUT[1], False),
            ('receipt', False), ('release', b'R', False)])
        self.assertEqual(result['returning_exec_controls'], self.row['returning_exec_controls'])
        self.assertEqual(result['native_exec_return_observation'], self.row['native_exec_return_observation'])
        self.assertEqual(result['replacement_output'], list(f.RETURNING_EXEC_OUTPUT[:2]))

    def test_controller_does_not_release_retry_after_invalid_stage_or_native_return(self):
        for failure in ('bind_sent', 'cancelled', 'native_return'):
            with self.subTest(failure=failure):
                stages, receipt = copy.deepcopy(self.row['returning_exec_controls']), copy.deepcopy(self.row['native_exec_return_observation'])
                if failure == 'native_return':
                    receipt['exit']['return_value'] = -errno.ENOENT
                else:
                    stages[failure]['thread_identity'] = 9
                model = ScriptedController(stages, receipt)
                result = {}
                with self.assertRaises(ValueError):
                    f.observe_returning_exec_controls(model, model, self.row['initial_image_memory_handoff'], result)
                self.assertNotIn(('release', b'R', False), model.actions)
                self.assertFalse(model.held)
                self.assertIn('returning_exec_controls', result)


if __name__ == '__main__':
    unittest.main()
