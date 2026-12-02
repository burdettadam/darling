#!/usr/bin/env python3
"""Synthetic ledger controls only; no control is guest replacement evidence."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET


spec = importlib.util.spec_from_file_location(
    "acceptance", Path(__file__).resolve().parents[1] / "acceptance.py")
ledger = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ledger)
SOURCE = "a" * 40
RUN = "46800000000:1"
REQUIRED = ("first", "second")
GATE = ("Synthetic control", 6, ("control",), "results/control.xml", REQUIRED, 2)


class LedgerControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="sudo-ledger-control-")
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)
        (self.work / "results").mkdir()
        self.status = self.work / "results/control.status"
        self.status.write_text("0\n")
        self.xml = self.work / "results/control.xml"
        self.write_cases(REQUIRED)

    def write_cases(self, names, problem=None):
        root = ET.Element("testsuite", tests=str(len(names)))
        for name in names:
            case = ET.SubElement(root, "testcase", name=name)
            if problem and name == names[0]:
                ET.SubElement(case, problem)
        ET.ElementTree(root).write(self.xml, encoding="unicode")

    def gate(self):
        return ledger.inspect_gate(self.work, GATE)

    def make_receipt(self):
        receipt = {"format": 1, "darling": {"commit": SOURCE, "submodules": {
            "src/external/" + name: "b" * 40
            for name in ("darlingserver", "xnu", "libc", "libutil")}},
            "sudo": {"commit": ledger.SUDO_COMMIT}, "runtime": {"files": {
            name: "c" * 64 for name in ("bin/darling", "bin/darlingserver",
                "libexec/darling/bin/sh", "libexec/darling/usr/lib/dyld",
                "libexec/darling/usr/lib/libpam.2.dylib",
                "libexec/darling/usr/lib/system/libsystem_kernel.dylib",
                "libexec/darling/usr/lib/system/libsystem_c.dylib")}}}
        path = self.work / "runtime-inputs.json"
        path.write_text(json.dumps(receipt))
        (self.work / "results/runtime-inputs.sha256").write_text(ledger.digest(path) + "  receipt\n")
        return path

    def test_complete_gate_passes(self):
        self.assertEqual(self.gate()["status"], "passed")
        self.assertEqual(self.gate()["tests"], 2)

    def test_absent_status_cannot_pass(self):
        self.status.unlink()
        self.assertEqual(self.gate()["status"], "not_run")

    def test_absent_junit_cannot_pass(self):
        self.xml.unlink()
        self.assertEqual(self.gate()["status"], "not_run")

    def test_nonzero_status_overrides_success_xml(self):
        self.status.write_text("8\n")
        self.assertEqual(self.gate()["status"], "failed")

    def test_pending_status_cannot_pass(self):
        for value in ("not-run", "blocked"):
            with self.subTest(value=value):
                self.status.write_text(value + "\n")
                self.assertEqual(self.gate()["status"], "not_run")

    def test_bad_status_cannot_pass(self):
        for value in ("", "success", "0\n1"):
            with self.subTest(value=value):
                self.status.write_text(value)
                self.assertEqual(self.gate()["status"], "failed")

    def test_xml_failure_error_or_skip_overrides_zero_status(self):
        for problem in ("failure", "error", "skipped"):
            with self.subTest(problem=problem):
                self.write_cases(REQUIRED, problem)
                self.assertEqual(self.gate()["status"], "failed")

    def test_zero_tests_cannot_pass(self):
        self.write_cases(())
        self.assertEqual(self.gate()["status"], "failed")

    def test_wrong_case_names_cannot_pass(self):
        self.write_cases(("first", "unrelated"))
        self.assertEqual(self.gate()["status"], "failed")

    def test_duplicate_cases_cannot_fill_coverage(self):
        self.write_cases(("first", "first", "second"))
        self.assertEqual(self.gate()["status"], "failed")

    def test_malformed_xml_cannot_pass(self):
        self.xml.write_text("<testsuite")
        self.assertEqual(self.gate()["status"], "failed")

    def test_unrecognized_xml_root_cannot_pass(self):
        self.xml.write_text('<not_junit><testcase name="first"/><testcase name="second"/></not_junit>')
        self.assertEqual(self.gate()["status"], "failed")

    def test_suite_errors_and_bad_counters_cannot_pass(self):
        for attribute, value in (('errors', '1'), ('failures', '1'), ('skipped', '1'),
                                 ('disabled', '1'), ('errors', '-1'), ('tests', 'invalid'),
                                 ('tests', '3'), ('tests', '1')):
            with self.subTest(attribute=attribute, value=value):
                self.write_cases(REQUIRED)
                tree = ET.parse(self.xml)
                tree.getroot().set(attribute, value)
                tree.write(self.xml, encoding='unicode')
                self.assertEqual(self.gate()['status'], 'failed')

    def test_aggregate_suite_counts_are_validated(self):
        self.xml.write_text('<testsuites tests="2" errors="0"><testsuite tests="1">'
                            '<testcase name="first"/></testsuite><testsuite tests="1">'
                            '<testcase name="second"/></testsuite></testsuites>')
        self.assertEqual(self.gate()['status'], 'passed')
        self.xml.write_text(self.xml.read_text().replace('testsuites tests="2"', 'testsuites tests="3"'))
        self.assertEqual(self.gate()['status'], 'failed')

    def test_required_baseline_host_names_cannot_be_replaced_by_count(self):
        self.assertEqual(len(set(ledger.BASELINE_HOST_CASES)), 128)
        self.assertIn('darlingserver_credential_operations', ledger.BASELINE_HOST_CASES)
        self.assertIn('xnu_getattrlist_basic_metadata', ledger.BASELINE_HOST_CASES)
        required = ledger.REQUIREMENTS[0]
        self.write_cases(tuple('unrelated-' + str(i) for i in range(128)))
        fake = (required[0], required[1], ('control',), 'results/control.xml', required[4], required[5])
        self.assertEqual(ledger.inspect_gate(self.work, fake)['status'], 'failed')

    def test_matching_receipt_passes(self):
        self.make_receipt()
        self.assertEqual(ledger.source_receipt(self.work, SOURCE)["status"], "passed")

    def test_different_candidate_cannot_pass(self):
        self.make_receipt()
        self.assertEqual(ledger.source_receipt(self.work, "d" * 40)["status"], "failed")

    def test_changed_receipt_cannot_pass(self):
        path = self.make_receipt()
        path.write_text(path.read_text() + "\n")
        self.assertEqual(ledger.source_receipt(self.work, SOURCE)["status"], "failed")

    def test_other_source_cannot_replace_pinned_sudo(self):
        path = self.make_receipt()
        receipt = json.loads(path.read_text())
        receipt["sudo"]["commit"] = "e" * 40
        path.write_text(json.dumps(receipt))
        (self.work / "results/runtime-inputs.sha256").write_text(ledger.digest(path) + "\n")
        self.assertEqual(ledger.source_receipt(self.work, SOURCE)["status"], "failed")

    def test_partial_run_is_not_qualified(self):
        self.make_receipt()
        report = ledger.collect(self.work, SOURCE, RUN)
        self.assertEqual(report["conclusion"], "NOT_QUALIFIED")
        self.assertIn("NOT RUN", ledger.markdown(report))

    def run_phase(self, phase='direct', outputs=None, after='', exit_code=0):
        command = ('import hashlib,json; from pathlib import Path; w=Path(' + repr(str(self.work)) + '); '
                   'outputs=json.loads(' + repr(json.dumps(outputs or {})) + '); '
                   '[( (w/n).parent.mkdir(parents=True,exist_ok=True), (w/n).write_text(v)) '
                   'for n,v in outputs.items()]; ' + after + '; raise SystemExit(' + str(exit_code) + ')')
        command = command.replace('; ;', ';')
        return subprocess.run([sys.executable, str(Path(ledger.__file__).with_name('run-phase.py')),
                               '--phase', phase, '--work', str(self.work), '--source-sha', SOURCE,
                               '--run-id', RUN, '--', sys.executable, '-c', command],
                              text=True, capture_output=True)

    def direct_outputs(self):
        requirement = next(row for row in ledger.REQUIREMENTS if row[0] == 'Direct sudo and policy')
        root = ET.Element('testsuite', tests=str(len(requirement[4])), failures='0', errors='0')
        for name in requirement[4]:
            ET.SubElement(root, 'testcase', name=name)
        return {'results/direct-policy.status': '0\n', 'results/direct-runtime.status': '0\n',
                requirement[3]: ET.tostring(root, encoding='unicode')}

    def phase(self, phase='direct', source=SOURCE, run_id=RUN):
        receipt = ledger.source_receipt(self.work, source)
        return ledger.inspect_phase(self.work, phase, source, run_id, receipt.get('sha256'))

    def test_completed_phase_preserves_independent_gate_when_command_nonzero(self):
        self.make_receipt()
        result = self.run_phase(outputs=self.direct_outputs(), exit_code=1)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(self.phase()['status'], 'passed')
        report = ledger.collect(self.work, SOURCE, RUN)
        gate = next(row for row in report['gates'] if row['gate'] == 'Direct sudo and policy')
        self.assertEqual(gate['status'], 'passed', gate)
        self.assertEqual(report['conclusion'], 'NOT_QUALIFIED')

    def test_build_phase_creates_and_seals_new_runtime_receipt(self):
        receipt = self.make_receipt()
        outputs = {'runtime-inputs.json': receipt.read_text(),
                   'results/runtime-inputs.sha256': (self.work / 'results/runtime-inputs.sha256').read_text()}
        receipt.unlink()
        (self.work / 'results/runtime-inputs.sha256').unlink()
        result = self.run_phase(phase='build', outputs=outputs)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.phase('build')['status'], 'passed')

    def test_phase_refuses_old_evidence_and_does_not_overwrite_it(self):
        self.make_receipt()
        path = self.work / 'results/direct-policy.status'
        path.write_text('old evidence\n')
        result = self.run_phase(outputs=self.direct_outputs())
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(path.read_text(), 'old evidence\n')
        self.assertFalse((self.work / ledger.phase_record_path('direct', started=True)).exists())

    def test_phase_cannot_be_reused_or_reassigned_to_another_run(self):
        self.make_receipt()
        self.assertEqual(self.run_phase(outputs=self.direct_outputs()).returncode, 0)
        self.assertNotEqual(self.run_phase(outputs=self.direct_outputs()).returncode, 0)
        self.assertEqual(self.phase(run_id='46800000000:2')['status'], 'failed')
        self.assertEqual(self.phase(source='d' * 40)['status'], 'failed')

    def test_changed_or_late_outputs_invalidate_phase(self):
        self.make_receipt()
        self.assertEqual(self.run_phase(outputs=self.direct_outputs()).returncode, 0)
        path = self.work / 'policy-contracts/results/ctest.xml'
        original = path.read_text()
        path.write_text(original + '\n')
        self.assertEqual(self.phase()['status'], 'failed')
        path.write_text(original)
        late = self.work / 'results/pam-contracts.status'
        late.write_text('0\n')
        self.assertEqual(self.phase()['status'], 'failed')

    def test_incomplete_or_signalled_phase_cannot_pass(self):
        self.make_receipt()
        result = self.run_phase(outputs=self.direct_outputs(),
                                after='import os,signal; os.kill(os.getpid(),signal.SIGTERM)')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.phase()['status'], 'failed')
        (self.work / ledger.phase_record_path('direct')).unlink()
        self.assertEqual(self.phase()['status'], 'failed')

    def test_runtime_change_during_phase_cannot_pass_even_with_new_checksum(self):
        self.make_receipt()
        after = ("p=w/'runtime-inputs.json'; p.write_text(p.read_text()+'\\n'); "
                 "(w/'results/runtime-inputs.sha256').write_text(hashlib.sha256(p.read_bytes()).hexdigest()+'\\n')")
        result = self.run_phase(outputs=self.direct_outputs(), after=after)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.phase()['status'], 'failed')

    def test_unsealed_passing_results_do_not_qualify(self):
        self.make_receipt()
        for name, value in self.direct_outputs().items():
            path = self.work / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value)
        report = ledger.collect(self.work, SOURCE, RUN)
        gate = next(row for row in report['gates'] if row['gate'] == 'Direct sudo and policy')
        self.assertEqual(gate['status'], 'failed')


if __name__ == "__main__":
    unittest.main()
