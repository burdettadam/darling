#!/usr/bin/env python3
"""Preparation controls using real native archives, without install or guest runs.

Existing candidate/baseline fixture builders are reused. Only prior guest/live
qualification and the fixed release pins are modeled in Python; the production
CLI exposes no such replacements. Native dpkg readers and version comparison,
phase sealing, input reinspection and preparation logic execute unchanged.
"""
import contextlib
import copy
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest import mock

sys.dont_write_bytecode = True
RECIPE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RECIPE))
import package_lifecycle as lifecycle


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    value = importlib.util.module_from_spec(spec)
    # The older archive fixture accepts an optional dpkg-deb argv. Importing
    # its builders must not consume this suite's unittest command line.
    with mock.patch.object(sys, 'argv', [str(path)]):
        spec.loader.exec_module(value)
    return value


archive_controls = module('lifecycle_archive_fixtures', RECIPE / 'tests/package-artifacts.py')
baseline_controls = module('lifecycle_baseline_fixtures', RECIPE / 'tests/package-baseline.py')
entry = module('lifecycle_preparation_entry', RECIPE / 'prepare-package-lifecycle.py')
SOURCE, RUN = 'a' * 40, '1:1'


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True) + '\n'
                    if isinstance(value, (dict, list)) else value)


class PreparationControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for tool in (lifecycle.artifacts.DPKG_DEB, lifecycle.artifacts.candidate.DPKG, 'cc'):
            if shutil.which(tool) is None:
                raise RuntimeError('Required native archive control tool is unavailable: ' + tool)
        archive_controls.CandidateArchives.setUpClass()

    @classmethod
    def tearDownClass(cls):
        archive_controls.CandidateArchives.doClassCleanups()

    def setUp(self):
        self.candidate = archive_controls.CandidateArchives(
            'test_combined_native_set_derives_exact_cli_closure_and_complete_runtime_expectation')
        self.addCleanup(self.candidate.doCleanups)
        self.candidate.setUp()
        self.historical = baseline_controls.HistoricalBaseline(
            'test_actual_native_reads_never_execute_scripts_or_qualify_runtime')
        self.addCleanup(self.historical.doCleanups)
        self.historical.setUp()
        self.work, self.checkout = self.candidate.work, self.candidate.checkout
        self.directory = self.work / 'package-artifacts'
        self.directory.mkdir()
        (self.directory / 'results').mkdir()
        self.paths = []
        for source in self.candidate.archive_paths.values():
            target = self.directory / source.name
            shutil.copyfile(source, target)
            self.paths.append(target)
        self.selected = self.candidate.selected
        self.selected['source'] = str(self.directory / 'source')
        self.selection = self.directory / 'source/debbuild/sudo-package-selection.json'
        write(self.selection, self.selected)
        self.digest = self.candidate.original_digest
        self.prior = {'format': 1, 'source': SOURCE, 'run_id': RUN,
            'receipt': {'status': 'passed', 'sha256': self.digest},
            'gates': [{'gate': item[0], 'status': 'not_run' if item[0] == lifecycle.producer.PACKAGE_GATE
                       else 'passed'} for item in lifecycle.acceptance.REQUIREMENTS]}
        self.changes()
        with mock.patch.object(lifecycle.producer, 'load_selection', return_value=self.selected):
            self.inspected = lifecycle.artifacts.inspect_artifacts(self.selection, self.paths)
        self.inspected['source_copy'] = {'path': str(self.directory / 'source'),
            'scope': 'synthetic source verification boundary; no qualified runtime'}
        self.inspected['debian_build_metadata'] = lifecycle.artifact_reader.changed_archives(self.directory)[1]
        self.save_artifacts()

    def changes(self):
        lines = ['Format: 1.8', 'Source: darling', 'Version: 1.2.3-1',
                 'Binary: ' + ', '.join(sorted(self.candidate.archive_paths)), 'Checksums-Sha256:']
        for path in sorted(self.paths):
            lines.append(' %s %d %s' % (lifecycle.artifacts.digest(path), path.stat().st_size, path.name))
        lines.append('Files:')
        for path in sorted(self.paths):
            lines.append(' %s %d misc optional %s' % ('0' * 32, path.stat().st_size, path.name))
        write(self.directory / 'darling_fixture.changes', '\n'.join(lines) + '\n')

    def save_artifacts(self):
        write(self.directory / 'results/archives.json', self.inspected)
        write(self.directory / 'results/prerequisites.json', self.prior)
        write(self.directory / 'results/report.json', {'format': 1,
            'status': 'inspected', 'source_sha': SOURCE, 'run_id': RUN,
            'runtime_receipt_sha256': self.digest,
            'archives_receipt_sha256': lifecycle.artifacts.digest(self.directory / 'results/archives.json')})
        write(self.work / 'results/package-artifacts.status', '0\n')
        self.seal()

    def seal(self, command_status=0):
        phase = 'package-artifacts'
        start = {'format': 1, 'phase': phase, 'source': SOURCE, 'run_id': RUN,
            'invocation': 'e' * 32, 'runtime_before': self.digest,
            'verified_runtime_before': self.digest, 'command_sha256': 'f' * 64}
        path = self.work / lifecycle.acceptance.phase_record_path(phase, started=True)
        write(path, start)
        sealed = dict(start, started_sha256=lifecycle.artifacts.digest(path), completed=True,
            command_status=command_status, runtime_after=self.digest,
            verified_runtime_after=self.digest, problems=[],
            outputs={name: lifecycle.acceptance.output_digest(self.work, name)
                     for name in lifecycle.acceptance.expected_outputs(phase)})
        write(self.work / lifecycle.acceptance.phase_record_path(phase), sealed)

    @contextlib.contextmanager
    def ready(self):
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(lifecycle.acceptance, 'collect',
                side_effect=lambda *args: copy.deepcopy(self.prior)))
            stack.enter_context(mock.patch.object(lifecycle.producer, 'qualified_inventory',
                return_value=({}, 'b' * 64, self.digest)))
            stack.enter_context(mock.patch.object(lifecycle.producer, 'load_selection',
                return_value=self.selected))
            stack.enter_context(mock.patch.object(lifecycle.baseline, 'SPEC', self.historical.spec_path))
            yield

    def prepare(self):
        return lifecycle.prepare(self.work, self.checkout, SOURCE, RUN, self.historical.archive)

    def result_path(self, name):
        return self.work / lifecycle.OUTPUT_DIRECTORY / name

    def assert_unexecuted(self, report):
        self.assertEqual(report['execution_status'], 'NOT_EXECUTED')
        for name in lifecycle.UNQUALIFIED:
            self.assertIs(report[name], False, name)
        self.assertFalse((self.work / 'results/package-lifecycle.status').exists())
        self.assertFalse((self.work / 'delivery-runtime/results/package-lifecycle.xml').exists())
        self.assertFalse((self.work / lifecycle.acceptance.phase_record_path('packages')).exists())
        self.assertFalse((self.work / lifecycle.acceptance.phase_record_path('packages', started=True)).exists())
        self.assertFalse(self.historical.executed.exists())

    def test_ready_native_archive_inputs_still_produce_no_execution_or_qualification(self):
        original = self.candidate.original_path.read_bytes()
        calls, popen = [], subprocess.Popen

        def read_only(argv, *args, **kwargs):
            self.assertIn(argv[0], (lifecycle.artifacts.DPKG_DEB, lifecycle.artifacts.candidate.DPKG))
            self.assertIn(argv[1], ('--ctrl-tarfile', '--fsys-tarfile', '--compare-versions', '--version'))
            calls.append(argv)
            return popen(argv, *args, **kwargs)

        with self.ready(), mock.patch.object(subprocess, 'Popen', side_effect=read_only):
            report = self.prepare()
        self.assertEqual(report['status'], 'prepared', report)
        self.assertTrue(report['identity_rechecked'])
        self.assert_unexecuted(report)
        plan = json.loads(self.result_path('plan.json').read_text())
        self.assert_unexecuted(plan)
        self.assertEqual(report['plan_sha256'], lifecycle.artifacts.digest(self.result_path('plan.json')))
        self.assertEqual(len(plan['baseline_packages']), 5)
        self.assertEqual(len(plan['candidate_packages']), 6)
        self.assertEqual(len(plan['architecture_transitions']), 5)
        self.assertEqual({item['candidate_owner'] for item in plan['native_ownership_transfers']},
                         {'darling-core-native'})
        self.assertEqual(plan['rollback_removes'], ['darling-core-native'])
        self.assertEqual({item['package'] for item in plan['excluded_candidate_packages']},
                         {'darling-cli-devenv', 'darling-gui', 'darling-gui-stubs'})
        self.assertEqual({item['id'] for item in plan['execution_blockers']},
                         {'private_package_root', 'installed_metadata_finalization', 'packaged_runtime_witness'})
        self.assertTrue(any(argv[1] == '--compare-versions' for argv in calls))
        self.assertEqual(self.candidate.original_path.read_bytes(), original)

    def test_each_missing_or_failed_earlier_gate_blocks_before_inspection(self):
        original = copy.deepcopy(self.prior)
        with self.ready(), mock.patch.object(lifecycle, 'reinspect_candidate',
                side_effect=AssertionError('blocked preparation inspected archives')):
            for row in original['gates']:
                if row['gate'] == lifecycle.producer.PACKAGE_GATE:
                    continue
                for state in ('missing', 'failed'):
                    self.prior = copy.deepcopy(original)
                    self.prior['gates'] = [value for value in self.prior['gates']
                                           if state != 'missing' or value['gate'] != row['gate']]
                    for value in self.prior['gates']:
                        if value['gate'] == row['gate']:
                            value['status'] = state
                    with self.subTest(gate=row['gate'], state=state):
                        report = self.prepare()
                        self.assertEqual(report['status'], 'blocked')
                        self.assert_unexecuted(report)
                        self.assertFalse(self.result_path('plan.json').exists())
                    shutil.rmtree(self.result_path('report.json').parent)

    def test_only_package_gate_is_excluded_and_duplicate_gates_are_rejected(self):
        for state in ('failed', 'not_run', 'passed'):
            value = copy.deepcopy(self.prior)
            next(row for row in value['gates'] if row['gate'] == lifecycle.producer.PACKAGE_GATE)['status'] = state
            self.assertEqual(lifecycle.require_prerequisites(value, SOURCE, RUN), self.digest)
        self.prior['gates'].append(self.prior['gates'][0])
        with self.assertRaisesRegex(lifecycle.Blocked, 'duplicate'):
            lifecycle.require_prerequisites(self.prior, SOURCE, RUN)

    def test_wrong_source_run_and_runtime_identity_are_rejected(self):
        for key, value in (('source', 'b' * 40), ('run_id', '1:2'),
                           ('receipt', {'status': 'failed', 'sha256': self.digest})):
            changed = dict(self.prior, **{key: value})
            with self.subTest(key=key), self.assertRaises(lifecycle.Blocked):
                lifecycle.require_prerequisites(changed, SOURCE, RUN)

    def test_missing_or_nonzero_artifact_phase_blocks(self):
        path = self.work / lifecycle.acceptance.phase_record_path('package-artifacts')
        path.unlink()
        with self.ready():
            report = self.prepare()
        self.assertEqual(report['status'], 'blocked')
        shutil.rmtree(self.result_path('report.json').parent)
        self.seal(command_status=1)
        with self.ready():
            report = self.prepare()
        self.assertEqual(report['status'], 'blocked')

    def test_sealed_artifact_receipt_change_is_not_relabelled_as_ready(self):
        with (self.directory / 'results/archives.json').open('a') as stream:
            stream.write('\n')
        with self.ready():
            report = self.prepare()
        self.assertEqual(report['status'], 'blocked')
        self.assertFalse(self.result_path('plan.json').exists())

    def test_changed_archive_is_detected_even_when_sealed_receipt_is_unchanged(self):
        with self.paths[0].open('ab') as stream:
            stream.write(b'changed archive')
        with self.ready():
            report = self.prepare()
        self.assertEqual(report['status'], 'failed')
        self.assertIn('changes checksum', ' '.join(report['problems']))
        self.assert_unexecuted(report)

    def test_actual_native_parser_rejects_missing_native_package(self):
        path = next(path for path in self.paths if path.name.startswith('darling-core-native_'))
        self.paths.remove(path)
        path.unlink()
        self.inspected['archives'] = [value for value in self.inspected['archives'] if value['path'] != str(path)]
        self.changes()
        self.inspected['debian_build_metadata'] = lifecycle.artifact_reader.changed_archives(self.directory)[1]
        self.save_artifacts()
        with self.ready():
            report = self.prepare()
        self.assertEqual(report['status'], 'failed')
        self.assertIn('actual amd64', ' '.join(report['problems']))

    def test_archive_path_cannot_select_an_unsealed_external_location(self):
        self.inspected['archives'][0]['path'] = str(self.candidate.archive)
        self.save_artifacts()
        with self.ready():
            report = self.prepare()
        self.assertEqual(report['status'], 'failed')
        self.assertIn('direct artifact outputs', ' '.join(report['problems']))

    def test_fixed_production_baseline_pins_reject_synthetic_release(self):
        with self.ready(), mock.patch.object(lifecycle.baseline, 'SPEC',
                                            RECIPE / 'package-baseline/official-20260608.json'):
            report = self.prepare()
        self.assertEqual(report['status'], 'failed')
        self.assertIn('pinned release', ' '.join(report['problems']))

    def test_changed_baseline_bytes_fail_before_plan_publication(self):
        with self.historical.archive.open('ab') as stream:
            stream.write(b'changed baseline')
        with self.ready():
            report = self.prepare()
        self.assertEqual(report['status'], 'failed')
        self.assertFalse(self.result_path('plan.json').exists())

    def test_actual_version_comparison_rejects_equal_or_older_candidate(self):
        path = next(path for path in self.paths if path.name.startswith('darling-cli_'))
        for version in ('1.2.3-1', '9.0'):
            with self.subTest(baseline=version), self.assertRaisesRegex(ValueError, 'strictly older'):
                lifecycle.baseline.compare_candidate(path, version)

    def test_changed_maintainer_script_is_rejected_by_existing_baseline_reader(self):
        script = self.historical.roots['darling-core'] / 'DEBIAN/postinst'
        script.write_text('#!/bin/sh\nexit 92\n')
        self.historical.build('darling-core')
        self.historical.make_zip(update_selected_hashes=True)
        with self.ready():
            report = self.prepare()
        self.assertEqual(report['status'], 'failed')
        self.assertIn('control', ' '.join(report['problems']))

    def test_postinspection_input_change_cannot_become_a_new_trusted_capture(self):
        inspect = lifecycle.baseline.inspect_baseline

        def mutate(*args):
            value = inspect(*args)
            with self.paths[0].open('ab') as stream:
                stream.write(b'changed after archive inspection')
            return value

        with self.ready(), mock.patch.object(lifecycle.baseline, 'inspect_baseline', side_effect=mutate):
            report = self.prepare()
        self.assertEqual(report['status'], 'failed')
        self.assertIn('before capture', ' '.join(report['problems']))
        self.assertFalse(self.result_path('plan.json').exists())

    def test_failed_final_live_verification_cannot_publish_a_plan(self):
        with self.ready(), mock.patch.object(lifecycle.producer, 'qualified_inventory',
                side_effect=[({}, 'b' * 64, self.digest), ValueError('late live source change')]):
            report = self.prepare()
        self.assertEqual(report['status'], 'failed')
        self.assertIn('late live source change', ' '.join(report['problems']))
        self.assertFalse(self.result_path('plan.json').exists())

    def test_inspection_timeout_does_not_restart_lengthy_verification(self):
        with self.ready(), mock.patch.object(lifecycle, 'reinspect_candidate',
                side_effect=TimeoutError('inspection deadline expired')), \
                mock.patch.object(lifecycle.producer, 'qualified_inventory',
                    return_value=({}, 'b' * 64, self.digest)) as verify:
            report = self.prepare()
        self.assertEqual(report['status'], 'failed')
        self.assertTrue(report['timed_out'])
        self.assertIs(report['identity_rechecked'], False)
        self.assertEqual(verify.call_count, 1)
        self.assert_unexecuted(report)
        self.assertFalse(self.result_path('plan.json').exists())

    def test_changed_prerequisite_cohort_cannot_publish_a_plan(self):
        changed = copy.deepcopy(self.prior)
        changed['gates'][0]['status'] = 'failed'
        with self.ready(), mock.patch.object(lifecycle.acceptance, 'collect',
                                            side_effect=[self.prior, changed]):
            report = self.prepare()
        self.assertEqual(report['status'], 'failed')
        self.assertIn('evidence changed', ' '.join(report['problems']))
        self.assertFalse(self.result_path('plan.json').exists())

    def test_new_output_directory_cannot_overwrite_prior_evidence_or_follow_alias(self):
        phase = self.work / lifecycle.OUTPUT_DIRECTORY
        phase.symlink_to(self.directory, target_is_directory=True)
        with self.ready(), self.assertRaises(FileExistsError):
            self.prepare()
        phase.unlink()
        phase.mkdir()
        sentinel = phase / 'report.json'
        sentinel.write_text('retained previous result\n')
        with self.ready(), self.assertRaises(FileExistsError):
            self.prepare()
        self.assertEqual(sentinel.read_text(), 'retained previous result\n')

    def test_missing_native_tool_is_a_failure_not_a_skipped_success(self):
        with self.ready(), mock.patch.object(lifecycle.artifacts, 'DPKG_DEB', '/no/such/native-dpkg-deb'):
            report = self.prepare()
        self.assertEqual(report['status'], 'failed')
        self.assert_unexecuted(report)

    def test_cli_refuses_local_execution_before_creating_any_output(self):
        output = subprocess.run([sys.executable, '-I', str(RECIPE / 'prepare-package-lifecycle.py'),
            '--baseline-archive', str(self.historical.archive)],
            env={'PATH': '/usr/bin:/bin'}, capture_output=True, text=True, timeout=10)
        self.assertNotEqual(output.returncode, 0)
        self.assertIn('ordinary public hosted fork runner', output.stdout + output.stderr)
        self.assertFalse((self.work / lifecycle.OUTPUT_DIRECTORY).exists())


if __name__ == '__main__':
    unittest.main()
