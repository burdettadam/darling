#!/usr/bin/env python3
"""Synthetic ledger controls only; no control is guest replacement evidence."""
import importlib.util
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET


spec = importlib.util.spec_from_file_location(
    "acceptance", Path(__file__).resolve().parents[1] / "acceptance.py")
ledger = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = ledger
spec.loader.exec_module(ledger)
phase_spec = importlib.util.spec_from_file_location(
    "phase_runner", Path(ledger.__file__).with_name("run-phase.py"))
phase_runner = importlib.util.module_from_spec(phase_spec)
phase_spec.loader.exec_module(phase_runner)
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

    def test_authentication_entry_requires_complete_sealed_failures(self):
        report = "pam-contracts/results/sudo-authentication.xml"
        path = self.work / report
        path.parent.mkdir(parents=True)
        gate = {"status": "failed", "phase_seal_sha256": "a" * 64}
        gates = {"Supplementary groups": {"status": "passed"},
                 "Credential fork and exec transition boundaries": {"status": "passed"},
                 "Sudo authentication and account rejection": gate}
        suite = ET.Element("testsuite", tests="5", failures="5")
        for name in ledger.AUTHENTICATION_CASES:
            case = ET.SubElement(suite, "testcase", name=name)
            ET.SubElement(case, "failure")
            ET.SubElement(case, "properties")
            output = ET.SubElement(case, "system-out")
            output.text = ("FAIL: the fixture enters through the separately validated ordinary-to-root guest set-ID path\n"
                           f"SUDO_AUTH_CONTRACT_RESULT case={name.split('.')[1]} checks=2 failures=1")

        def seal():
            path.write_bytes(ET.tostring(suite))
            gate["evidence"] = {report: ledger.digest(path)}

        seal()
        self.assertIn("before PAM ran", ledger.entry_diagnostics(self.work, gates)[0])
        self.assertEqual(gate["status"], "failed")
        for field, invalid in (("status", "passed"), ("phase_seal_sha256", "")):
            with mock.patch.dict(gate, {field: invalid}):
                self.assertEqual(ledger.entry_diagnostics(self.work, gates), [])
        path.write_bytes(path.read_bytes() + b" ")
        self.assertEqual(ledger.entry_diagnostics(self.work, gates), [])
        original = output.text
        for invalid_output in ("", original * 2, original.replace("checks=2", "checks=3"),
                            original.replace("session-close", "wrong-password")):
            output.text = invalid_output
            seal()
            self.assertEqual(ledger.entry_diagnostics(self.work, gates), [])
        output.text = original
        suite.remove(case)
        seal()
        self.assertEqual(ledger.entry_diagnostics(self.work, gates), [])

    def test_entry_diagnostics_require_matching_sealed_observations(self):
        groups = {"status": "failed", "phase_seal_sha256": "a" * 64}
        gates = {"Supplementary groups": groups,
                 "Credential fork and exec transition boundaries": dict(groups, status="not_run")}
        results = self.work / "privilege-contracts/results"
        results.mkdir(parents=True)
        metadata = results / "credential-entry-metadata.json"
        metadata.write_text(json.dumps(dict(complete_match=True, qualifies_credential_entry=False)))
        root = ET.Element("testsuite")
        for lane, uid, gid in (("normal", 9, 8), ("setuid", 0, 8), ("setgid", 9, 0), ("setid", 0, 0)):
            case = ET.SubElement(root, "testcase", name="guest-groups." + lane)
            output = ET.SubElement(case, "system-out")
            output.text = f"Group lane: expected=9:{uid}/8:{gid} observed=9:9/8:8"
        xml = results / "groups.xml"
        def inspect(status="failed"):
            ET.ElementTree(root).write(xml)
            groups.clear()
            groups.update(status=status, phase_seal_sha256="a" * 64, problems=[],
                          evidence={"privilege-contracts/results/groups.xml": ledger.digest(xml)})
            ledger.inspect_execution(self.work, groups)
        inspect("passed")
        self.assertEqual(groups["status"], "failed")
        self.assertEqual(len(ledger.entry_diagnostics(self.work, gates)), 1)
        output.text = output.text.replace("observed=9:9/8:8", "observed=9:0/8:0")
        inspect()
        self.assertEqual(ledger.entry_diagnostics(self.work, gates), [])
        for case in root:
            item = case.find("system-out")
            item.text = item.text.split(" observed=")[0] + " observed=" + item.text.split("=")[1].split()[0]
        inspect()
        self.assertEqual(groups["status"], "failed")
        inspect("passed")
        self.assertEqual(groups["status"], "passed")
        self.assertEqual(set(groups["execution_entry"].values()), {"matched"})
        output.text += "\n" + output.text
        inspect("passed")
        self.assertEqual(groups["status"], "failed")
        self.assertNotIn("execution_entry", groups)
        metadata.write_text("bad")
        for suffix, value in (("-build", "0"), ("", "1")):
            (self.work / f"results/credential-fork-boundary{suffix}.status").write_text(value)
        self.assertIn("separate fork probe failed", ledger.entry_diagnostics(self.work, gates)[0])
        report = results / "credential-fork-boundary.json"
        data = dict(kind="credential-fork-boundary", format=1, status="not_reached",
                    stage="fixture-entry-rejected", fork_qualified=False, cleanup=dict(completed=True),
                    events=[dict(event="fixture-entry-rejected")], native_expected=dict(uid=9, gid=8),
                    observations=dict(fixture_error=dict(detail=1, ruid=9, euid=9, rgid=8, egid=8)))
        report.write_text(json.dumps(data))
        self.assertIn("stopped before fork()", ledger.entry_diagnostics(self.work, gates)[0])
        for change in (dict(stage="setup"), dict(status="failed"), dict(events=[]),
                       dict(observations={}), dict(fork_qualified=True), dict(native_expected=dict(uid=7, gid=8))):
            report.write_text(json.dumps(dict(data, **change)))
            self.assertIn("separate fork probe failed", ledger.entry_diagnostics(self.work, gates)[0])
        report.write_text(json.dumps(data))
        del gates["Credential fork and exec transition boundaries"]["phase_seal_sha256"]
        self.assertEqual(ledger.entry_diagnostics(self.work, gates), [])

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

    def test_pam_entry_failure_keeps_unrun_transactions_visible(self):
        names = ("guest-pam.entry", "guest-pam.password-pair", "guest-pam.password-lifecycle")
        root = ET.Element("testsuite", tests="3", failures="1", skipped="2")
        ET.SubElement(ET.SubElement(root, "testcase", name=names[0]), "failure")
        for name in names[1:]:
            ET.SubElement(ET.SubElement(root, "testcase", name=name, status="notrun"), "skipped")
        ET.ElementTree(root).write(self.xml)
        gate = ledger.inspect_gate(self.work, (*GATE[:4], names, 3))
        self.assertEqual((gate["status"], gate["tests"], gate["skipped"]), ("failed", 3, 2))
        self.assertIn("| FAILED | 3 | 2 |", ledger.markdown({
            "source": SOURCE, "conclusion": "NOT_QUALIFIED", "gates": [gate], "publication": "",
            "receipt": {"status": "passed"}}))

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

    def test_recovered_component_controls_are_required_with_baseline(self):
        self.assertEqual(len(set(ledger.COMPONENT_HOST_CASES)), 63)
        self.assertEqual(len(ledger.REQUIRED_HOST_CASES), 187)
        self.assertEqual(len(set(ledger.REQUIRED_HOST_CASES)), 187)
        self.assertIn('darlingserver_exec_retirement', ledger.COMPONENT_HOST_CASES)
        self.assertIn('darlingserver_credential_transition', ledger.COMPONENT_HOST_CASES)
        self.assertIn('darlingserver_recorded_stat_projection', ledger.COMPONENT_HOST_CASES)
        self.assertIn('darlingserver_executable_preparation', ledger.COMPONENT_HOST_CASES)
        self.assertIn('framework_resource_metadata', ledger.COMPONENT_HOST_CASES)
        self.assertIn('installed_library_metadata', ledger.COMPONENT_HOST_CASES)
        self.assertIn('guest_cctools_metadata', ledger.COMPONENT_HOST_CASES)
        self.assertIn('guest_runtime_support_metadata', ledger.COMPONENT_HOST_CASES)
        self.assertIn('guest_resource_metadata', ledger.COMPONENT_HOST_CASES)
        self.assertIn('darlingserver_open_file_description', ledger.COMPONENT_HOST_CASES)
        self.assertIn('darlingserver_process_filesystem', ledger.COMPONENT_HOST_CASES)
        self.assertIn('framework_install_ownership', ledger.COMPONENT_HOST_CASES)
        self.assertIn('setcap_installation_staging', ledger.COMPONENT_HOST_CASES)
        self.assertIn('darlingserver_image_generation_authority', ledger.COMPONENT_HOST_CASES)
        self.assertIn('darlingserver_guest_metadata', ledger.COMPONENT_HOST_CASES)
        self.assertIn('xnu_shared_path_operations', ledger.COMPONENT_HOST_CASES)
        self.assertIn('xnu_metadata_mutations', ledger.COMPONENT_HOST_CASES)
        self.assertIn('darlingserver_registry', ledger.COMPONENT_HOST_CASES)
        self.assertIn('guest_metadata_payloads', ledger.COMPONENT_HOST_CASES)
        self.assertIn('direct_uninstall', ledger.COMPONENT_HOST_CASES)
        self.assertIn('darlingserver_workqueue_prepared', ledger.COMPONENT_HOST_CASES)
        self.assertIn('darlingserver_kernel_cleanup', ledger.COMPONENT_HOST_CASES)
        self.assertIn('darlingserver_thread_registration', ledger.COMPONENT_HOST_CASES)
        for name in ('darlingserver_credential_pairs', 'darlingserver_kernel_async', 'darlingserver_stack_pool',
                     'darlingserver_ordinary_lifetime',
                     'darlingserver_ordinary_lifetime_scheduler',
                     'darlingserver_impersonation_admission', 'darlingserver_machport_admission',
                     'darlingserver_filesystem_records', 'darlingserver_filesystem_account',
                     'darlingserver_filesystem_authority', 'darlingserver_filesystem_path_bound',
                     'darlingserver_filesystem_path_context', 'darlingserver_filesystem_path_resolver',
                     'darlingserver_filesystem_identity_profile', 'darlingserver_filesystem_path_mutations',
                     'xnu_vchroot_ancestor_resolution', 'xnu_credential_pairs_client',
                     'package_metadata', 'package_metadata_triggers', 'image_generation_publisher',
                     'complete_image_envelope', 'native_image_publication_control'):
            self.assertIn(name, ledger.COMPONENT_HOST_CASES)
        required = ledger.REQUIREMENTS[0]
        fake = (required[0], required[1], ('control',), 'results/control.xml', required[4], required[5])
        self.write_cases(ledger.REQUIRED_HOST_CASES)
        self.assertEqual(ledger.inspect_gate(self.work, fake)['status'], 'passed')
        for missing in ledger.COMPONENT_HOST_CASES + ledger.ASTC_PUBLIC_CASES:
            with self.subTest(missing=missing):
                self.write_cases(tuple(name for name in ledger.REQUIRED_HOST_CASES if name != missing)
                                 + ('unrelated-control',))
                self.assertEqual(ledger.inspect_gate(self.work, fake)['status'], 'failed')

    def test_focused_credential_pam_profile_is_host_only_and_independent(self):
        spec = importlib.util.spec_from_file_location('credential_host_runner',
            Path(ledger.__file__).with_name('run-local-checks.py'))
        runner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runner)
        tools = {'python': {'path': '/native/python'}, 'sh': {'path': '/bin/sh'},
                 'cmake': {'path': '/native/cmake'}, 'ctest': {'path': '/native/ctest'}}
        selected = runner.cases(('credential-pam',), tools, False)
        names = {case['name']: case for case in selected}
        self.assertEqual(len(names), len(selected))
        self.assertEqual(len(names), 31)
        self.assertIn("darlingserver_startup_directories", names)
        self.assertEqual(names["darlingserver_protected_legacy_config"]["command"][-1], "/native/cmake")
        self.assertIn("darlingserver_executable_preparation", names)
        self.assertIn("xnu_vchroot_object_metadata", names)
        self.assertIn("darlingserver_recorded_stat_projection", names)
        self.assertIn("darlingserver_credential_transition", names)
        self.assertEqual(names['upstream_sudo_pam_runner']['command'][-3:],
                         ['--suite-tools', '/native/cmake', '/native/ctest'])
        self.assertEqual(names['darlingserver_credential_exec_plans']['environment'],
                         {'SANITIZE': 'undefined'})
        self.assertTrue(all(case['command'][0] in ('/native/python', '/bin/sh') for case in selected))
        self.assertNotIn('credential-pam', runner.DEFAULT_PROFILES)
        combined = runner.cases(('credential-pam', 'exec'), tools, False)
        self.assertEqual(len(combined), len({case['name'] for case in combined}))
        with mock.patch.object(runner, 'git', return_value=b''):
            scopes = runner.source_state(('credential-pam',))
        self.assertIn('tools/upstream-sudo', scopes['.']['scopes'])
        self.assertIn('duct-tape/src/task-credentials.c', scopes[runner.SERVER]['scopes'])
        self.assertIn("cmake/ProtectedLegacy.cmake", scopes[runner.SERVER]["scopes"])
        self.assertIn("cmake/protected-legacy.hpp.in", scopes[runner.SERVER]["scopes"])
        self.assertIn('string/FreeBSD/timingsafe_bcmp.c', scopes['src/external/libc']['scopes'])
        self.assertIn("darling/src/libsystem_kernel/emulation/src/conversion/stat/common.c",
                      scopes[runner.XNU]["scopes"])
        self.assertIn("darling/tests/vchroot-object", scopes[runner.XNU]["scopes"])

    def test_focused_installation_and_generation_cases_keep_profiles_native_tools_and_sanitizer_selection(self):
        spec = importlib.util.spec_from_file_location('focused_host_runner', Path(ledger.__file__).with_name('run-local-checks.py'))
        runner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runner)
        tools = {'python': {'path': '/native/python with spaces'}, 'sh': {'path': '/bin/sh'},
                 'cc': {'path': '/native/c compiler'}, 'cxx': {'path': '/native/c++ compiler'},
                 'cmake': {'path': '/native/cmake with spaces'},
                 'clang': {'path': '/native/clang with spaces'}}
        metadata_names = {'installed_library_metadata', 'framework_install_ownership', 'setcap_installation_staging',
                          'guest_cctools_metadata', 'guest_runtime_support_metadata', 'guest_resource_metadata'}
        generation_name = 'darlingserver_image_generation_authority'
        with mock.patch.object(runner, 'git', return_value=b''):
            scopes = runner.source_state(('exec',))[runner.XNU]['scopes']
        for source in ('common/user_memory.c', 'xnu_syscall/bsd/helper/misc/exec_environment.c'):
            self.assertIn('darling/src/libsystem_kernel/emulation/src/' + source, scopes)
        for sanitize in (False, True):
            with self.subTest(sanitize=sanitize):
                cases = runner.cases(runner.DEFAULT_PROFILES, tools, sanitize)
                self.assertEqual(len(cases), 58)
                self.assertEqual(len({case['name'] for case in cases}), 58)
                by_name = {case['name']: case for case in cases}
                retry = by_name['mldr_xnu_selected_retry']
                self.assertIn(retry, runner.cases(('exec',), tools, sanitize))
                self.assertEqual(retry['driver'], 'tests/mldr/run-xnu-exec-transition.py')
                self.assertEqual(retry['command'][4:], [
                    '--selected-retry', '--cc', "'/native/c compiler'", *(['--sanitize'] if sanitize else [])])
                self.assertEqual(retry['environment'], {'CXX_FOR_BUILD': "'/native/c++ compiler'"})
                self.assertNotIn('--selected-retry', by_name['mldr_xnu_exec_transition']['command'])
                for name in metadata_names | {generation_name}:
                    case = by_name[name]
                    self.assertEqual(case['command'][:3], ['/native/python with spaces', '-I', '-B'])
                    self.assertIn(name, ledger.COMPONENT_HOST_CASES)
                    if name in metadata_names:
                        expected = {'CMAKE': '/native/cmake with spaces'}
                        if name == 'guest_runtime_support_metadata':
                            expected['CLANG'] = '/native/clang with spaces'
                        self.assertEqual(case['environment'], expected)
                generation = by_name[generation_name]
                self.assertEqual(generation['driver'], 'tests/image-generation-authority.py')
                self.assertEqual(generation['command'][-2:], ['--server-root', str(runner.ROOT / runner.SERVER)])
                self.assertEqual(generation['environment'], {'IMAGE_GENERATION_AUTHORITY_SANITIZE': '1' if sanitize else '0'})
                metadata = {case['name'] for case in runner.cases(('metadata',), tools, sanitize)}
                filesystem = {case['name'] for case in runner.cases(('filesystem',), tools, sanitize)}
                self.assertTrue(metadata_names <= metadata)
                self.assertNotIn(generation_name, metadata)
                self.assertIn(generation_name, filesystem)
                self.assertNotIn('mldr_xnu_selected_retry', metadata | filesystem)
                process = by_name['darlingserver_process_filesystem']
                self.assertEqual(process['driver'], runner.SERVER + '/tests/run-process-filesystem.sh')
                self.assertEqual(process['environment'], {'PROCESS_FILESYSTEM_SANITIZE': '1' if sanitize else '0'})
                self.assertIn('darlingserver_process_filesystem', filesystem)
                self.assertNotIn('darlingserver_process_filesystem', metadata)
                description = by_name['darlingserver_open_file_description']
                self.assertEqual(description['driver'], runner.SERVER + '/tests/run-open-file-description.sh')
                self.assertEqual(description['environment'], {'OPEN_DESCRIPTION_SANITIZE': '1' if sanitize else '0'})
                self.assertIn('darlingserver_open_file_description', filesystem)
                self.assertNotIn('darlingserver_open_file_description', metadata)
                self.assertTrue(metadata_names.isdisjoint(filesystem))

    def test_matching_receipt_passes(self):
        self.make_receipt()
        self.assertEqual(ledger.source_receipt(self.work, SOURCE)["status"], "passed")

    def test_recipe_count_cannot_replace_required_cases_in_either_layout(self):
        self.assertEqual(len(set(ledger.SUDO_RECIPE_CASES)), 45)
        self.assertIn('upstream_sudo_od_account_backend', ledger.SUDO_RECIPE_CASES)
        for stage in ('initialization', 'conversation', 'authentication', 'account',
                      'credentials', 'session', 'entry', 'inputs'):
            self.assertIn('upstream_sudo_pam_control_' + stage, ledger.SUDO_RECIPE_CASES)
        self.assertIn('upstream_sudo_lifecycle', ledger.SUDO_RECIPE_CASES)
        self.assertIn('upstream_sudo_credential_boundaries', ledger.SUDO_RECIPE_CASES)
        self.assertIn('upstream_sudo_pam_inputs', ledger.SUDO_RECIPE_CASES)
        for name in ('delivery_runtime', 'ownership_persistence', 'production_pam', 'package_producer',
                     'package_artifacts', 'package_baseline', 'package_isolation', 'package_lifecycle',
                     'account_contracts', 'saved_id_review', 'saved_id_decision', 'saved_id_fixture'):
            self.assertIn('upstream_sudo_' + name, ledger.SUDO_RECIPE_CASES)
        self.assertIn('upstream_sudo_direct_runner', ledger.SUDO_RECIPE_CASES)
        self.assertIn('upstream_sudo_ownership_observations', ledger.SUDO_RECIPE_CASES)
        labels = ('Unchanged sudo build', 'System layout build', 'Package inventory and file rehearsal')
        for label in labels:
            with self.subTest(label=label):
                required = next(row for row in ledger.REQUIREMENTS if row[0] == label)
                fake = (label, required[1], ('control',), 'results/control.xml', required[4], required[5])
                self.write_cases(ledger.SUDO_RECIPE_CASES)
                self.assertEqual(ledger.inspect_gate(self.work, fake)['status'], 'passed')
                self.write_cases(tuple(name for name in ledger.SUDO_RECIPE_CASES
                                       if name != 'upstream_sudo_package_lifecycle') + ('unrelated-control',))
                self.assertEqual(ledger.inspect_gate(self.work, fake)['status'], 'failed')
                self.write_cases(tuple('unrelated-' + str(i) for i in range(21)))
                self.assertEqual(ledger.inspect_gate(self.work, fake)['status'], 'failed')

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

    def run_phase(self, phase='direct', outputs=None, after='', exit_code=0, verifier=None):
        command = ('import hashlib,json; from pathlib import Path; w=Path(' + repr(str(self.work)) + '); '
                   'outputs=json.loads(' + repr(json.dumps(outputs or {})) + '); '
                   '[( (w/n).parent.mkdir(parents=True,exist_ok=True), (w/n).write_text(v)) '
                   'for n,v in outputs.items()]; ' + after + '; raise SystemExit(' + str(exit_code) + ')')
        command = command.replace('; ;', ';')
        # These are explicitly synthetic ledger controls. Inject only through
        # the Python API; the CLI has no option to omit live verification.
        if verifier is None:
            verifier = lambda work, source: ledger.digest(work / 'runtime-inputs.json')
        env = {'DARLING_SRC': str(self.work / 'synthetic-source'),
               'SUDO_SRC': str(self.work / 'synthetic-sudo-source'),
               'DARLING_PREFIX': str(self.work / 'synthetic-prefix'),
               'INPUT_MANIFEST': str(self.work / 'runtime-inputs.json')}
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, env), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                status = phase_runner.run(phase, self.work, SOURCE, RUN,
                    [sys.executable, '-c', command], verifier=verifier)
            except (OSError, ValueError, KeyError, TypeError) as error:
                print(str(error), file=sys.stderr)
                status = 1
        return subprocess.CompletedProcess([], status, out.getvalue(), err.getvalue())

    def direct_outputs(self):
        requirement = next(row for row in ledger.REQUIREMENTS if row[0] == 'Direct sudo and policy')
        root = ET.Element('testsuite', tests=str(len(requirement[4])), failures='0', errors='0')
        for name in requirement[4]:
            ET.SubElement(root, 'testcase', name=name)
        # Explicit synthetic evidence for this ledger control. The real checker
        # separately validates actual files, profiles and dependency closure.
        stage = '{}\n'
        inputs = json.dumps({'format': 1, 'kind': 'installed-pam-inputs', 'source_sha': SOURCE,
            'runtime_inputs_sha256': ledger.digest(self.work / 'runtime-inputs.json'),
            'account_stage_manifest_sha256': hashlib.sha256(stage.encode()).hexdigest(),
            'signed_images': {'synthetic-image': 'a' * 64}, 'services': {'synthetic': {}},
            'modules': {'synthetic': {}}})
        result = {'results/' + name + '.status': '0\n' for name in requirement[2]}
        result.update({requirement[3]: ET.tostring(root, encoding='unicode'),
            'direct-contracts/account-stage/manifest.json': stage,
            'direct-contracts/results/pam-inputs-before.json': inputs,
            'direct-contracts/results/pam-inputs-after.json': inputs})
        return result

    def test_success_status_and_junit_alone_cannot_qualify_guest_metadata(self):
        self.make_receipt()
        outputs = self.direct_outputs()
        for requirement in ledger.REQUIREMENTS:
            if 'pam-guest-metadata' not in requirement[2]:
                continue
            root = ET.Element('testsuite', tests=str(len(requirement[4])), failures='0', errors='0')
            for name in requirement[4]:
                ET.SubElement(root, 'testcase', name=name)
            outputs.update({'results/' + name + '.status': '0\n' for name in requirement[2]})
            outputs[requirement[3]] = ET.tostring(root, encoding='unicode')
        self.assertEqual(self.run_phase(outputs=outputs).returncode, 0)
        gates = {row['gate']: row for row in ledger.collect(self.work, SOURCE, RUN)['gates']}
        for name in ('Real PAM and account/session', 'Sudo authentication and account rejection'):
            self.assertEqual(gates[name]['status'], 'failed')
            self.assertIn('Missing direct guest stat evidence', gates[name]['problems'])

    def test_pam_status_without_input_receipts_cannot_pass(self):
        self.make_receipt()
        outputs = self.direct_outputs()
        del outputs['direct-contracts/results/pam-inputs-before.json']
        self.assertEqual(self.run_phase(outputs=outputs).returncode, 0)
        gate = next(row for row in ledger.collect(self.work, SOURCE, RUN)['gates']
                    if row['gate'] == 'Direct sudo and policy')
        self.assertEqual(gate['status'], 'failed')
        self.assertIn('PAM input verification lacks', ' '.join(gate['problems']))

    def test_different_pam_before_after_receipts_cannot_pass(self):
        self.make_receipt()
        outputs = self.direct_outputs()
        path = 'direct-contracts/results/pam-inputs-after.json'
        changed = json.loads(outputs[path])
        changed['modules'] = {'changed': {}}
        outputs[path] = json.dumps(changed)
        self.assertEqual(self.run_phase(outputs=outputs).returncode, 0)
        gate = next(row for row in ledger.collect(self.work, SOURCE, RUN)['gates']
                    if row['gate'] == 'Direct sudo and policy')
        self.assertEqual(gate['status'], 'failed')

    def test_matching_pam_receipts_from_other_cohort_cannot_pass(self):
        self.make_receipt()
        outputs = self.direct_outputs()
        for path in ('direct-contracts/results/pam-inputs-before.json',
                     'direct-contracts/results/pam-inputs-after.json'):
            changed = json.loads(outputs[path])
            changed['source_sha'] = 'd' * 40
            outputs[path] = json.dumps(changed)
        self.assertEqual(self.run_phase(outputs=outputs).returncode, 0)
        gate = next(row for row in ledger.collect(self.work, SOURCE, RUN)['gates']
                    if row['gate'] == 'Direct sudo and policy')
        self.assertEqual(gate['status'], 'failed')

    def account_outputs(self):
        outputs = self.direct_outputs()
        requirement = next(row for row in ledger.REQUIREMENTS if 'account-contracts' in row[2])
        root = ET.Element('testsuite', tests=str(len(requirement[4])), failures='0', errors='0')
        for name in requirement[4]:
            ET.SubElement(root, 'testcase', name=name)
        outputs.update({'results/' + name + '.status': '0\n' for name in requirement[2]})
        outputs[requirement[3]] = ET.tostring(root, encoding='unicode')
        outputs['results/account-fixture-build.status'] = '0\n'
        for path in ('direct-contracts/results/pam-inputs-before.json',
                     'direct-contracts/results/pam-inputs-after.json'):
            inputs = json.loads(outputs[path])
            # A synthetic dependency record validates ledger behavior only.
            inputs['entry_images'] = [ledger.ACCOUNT_IMAGE]
            inputs['modules'][ledger.ACCOUNT_IMAGE] = {'sha256': 'f' * 64}
            outputs[path] = json.dumps(inputs)
        return outputs

    def test_ordinary_accounts_do_not_require_or_qualify_privileged_metadata(self):
        self.make_receipt()
        outputs = self.account_outputs()
        outputs['results/pam-guest-metadata.status'] = '1\n'
        self.assertEqual(self.run_phase(outputs=outputs, exit_code=1).returncode, 1)
        report = ledger.collect(self.work, SOURCE, RUN)
        gates = {row['gate']: row for row in report['gates']}
        ordinary = gates['Ordinary account, directory and PAM account checks']
        self.assertEqual(ordinary['status'], 'passed', ordinary)
        self.assertEqual(ordinary['tests'], 8)
        self.assertEqual(ordinary['evidence']['account_fixture_sha256'], 'f' * 64)
        for name in ('Real PAM and account/session', 'Sudo authentication and account rejection'):
            self.assertEqual(gates[name]['status'], 'failed')
        self.assertEqual(report['conclusion'], 'NOT_QUALIFIED')

    def test_ordinary_accounts_require_the_fixture_in_the_input_closure(self):
        self.make_receipt()
        outputs = self.account_outputs()
        for path in ('direct-contracts/results/pam-inputs-before.json',
                     'direct-contracts/results/pam-inputs-after.json'):
            inputs = json.loads(outputs[path])
            inputs['entry_images'] = []
            outputs[path] = json.dumps(inputs)
        self.assertEqual(self.run_phase(outputs=outputs).returncode, 0)
        gate = next(row for row in ledger.collect(self.work, SOURCE, RUN)['gates']
                    if row['gate'] == 'Ordinary account, directory and PAM account checks')
        self.assertEqual(gate['status'], 'failed')
        self.assertIn('bound fixture dependency input', ' '.join(gate['problems']))

    def test_same_count_cannot_replace_the_account_contracts(self):
        self.make_receipt()
        outputs = self.account_outputs()
        requirement = next(row for row in ledger.REQUIREMENTS if 'account-contracts' in row[2])
        xml = ET.fromstring(outputs[requirement[3]])
        xml.find('testcase').set('name', 'unrelated-account-result')
        outputs[requirement[3]] = ET.tostring(xml, encoding='unicode')
        self.assertEqual(self.run_phase(outputs=outputs).returncode, 0)
        gate = next(row for row in ledger.collect(self.work, SOURCE, RUN)['gates']
                    if row['gate'] == requirement[0])
        self.assertEqual(gate['status'], 'failed')
        self.assertIn('missing cases:', ' '.join(gate['problems']))

    def test_previous_six_account_cases_cannot_qualify_reentrant_contracts(self):
        self.make_receipt()
        outputs = self.account_outputs()
        requirement = next(row for row in ledger.REQUIREMENTS if 'account-contracts' in row[2])
        xml = ET.fromstring(outputs[requirement[3]])
        for node in list(xml):
            if node.get('name') in ('guest-accounts.reentrant-concurrent',
                                     'guest-accounts.reentrant-buffers'):
                xml.remove(node)
        xml.set('tests', '6')
        outputs[requirement[3]] = ET.tostring(xml, encoding='unicode')
        self.assertEqual(self.run_phase(outputs=outputs).returncode, 0)
        gate = next(row for row in ledger.collect(self.work, SOURCE, RUN)['gates']
                    if row['gate'] == requirement[0])
        self.assertEqual(gate['status'], 'failed')
        problems = ' '.join(gate['problems'])
        self.assertIn('guest-accounts.reentrant-concurrent', problems)
        self.assertIn('guest-accounts.reentrant-buffers', problems)

    def test_skipped_account_rejection_cannot_pass(self):
        self.make_receipt()
        outputs = self.account_outputs()
        requirement = next(row for row in ledger.REQUIREMENTS if 'account-contracts' in row[2])
        xml = ET.fromstring(outputs[requirement[3]])
        case = next(node for node in xml.findall('testcase')
                    if node.get('name') == 'guest-accounts.pam-unknown')
        ET.SubElement(case, 'skipped')
        outputs[requirement[3]] = ET.tostring(xml, encoding='unicode')
        self.assertEqual(self.run_phase(outputs=outputs).returncode, 0)
        gate = next(row for row in ledger.collect(self.work, SOURCE, RUN)['gates']
                    if row['gate'] == requirement[0])
        self.assertEqual(gate['status'], 'failed')
        self.assertIn('not passed: guest-accounts.pam-unknown', gate['problems'])

    def test_artifact_preparation_cannot_fill_package_manager_lifecycle(self):
        self.make_receipt()
        outputs = {name: json.dumps({'synthetic': True, 'status': 'passed',
                                    'guest_execution': False, 'package_manager_qualified': False})
                   for name in ledger.expected_outputs('package-artifacts')}
        outputs['results/package-artifacts.status'] = '0\n'
        self.assertEqual(self.run_phase(phase='package-artifacts', outputs=outputs).returncode, 0)
        report = ledger.collect(self.work, SOURCE, RUN)
        self.assertEqual(report['phases']['package-artifacts']['status'], 'passed')
        gate = next(row for row in report['gates'] if row['gate'] == 'Package-manager install, upgrade and removal')
        self.assertEqual(gate['status'], 'not_run')
        self.assertEqual(gate['tests'], 0)
        self.assertFalse((self.work / ledger.phase_record_path('packages')).exists())
        self.assertEqual(report['conclusion'], 'NOT_QUALIFIED')

    def test_blocked_artifact_preparation_seals_only_its_observation(self):
        self.make_receipt()
        outputs = {'results/package-artifacts.status': 'blocked\n',
            'package-artifacts/results/prerequisites.json': '{"synthetic":true,"missing":["lifecycle"]}',
            'package-artifacts/results/report.json': '{"synthetic":true,"status":"blocked","commands":[]}'}
        self.assertEqual(self.run_phase(phase='package-artifacts', outputs=outputs, exit_code=1).returncode, 1)
        phase = self.phase('package-artifacts')
        self.assertEqual(phase['status'], 'passed')
        self.assertFalse((self.work / 'package-artifacts/results/archives.json').exists())
        self.assertFalse((self.work / 'results/package-lifecycle.status').exists())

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

    def test_server_profile_requires_sealed_unambiguous_build_cache(self):
        receipt = self.make_receipt()
        key = 'DARLING_COMPOSEFS_INSTALLATION_ROOT:PATH='
        outputs = {'runtime-inputs.json': receipt.read_text(),
                   'results/runtime-inputs.sha256': (self.work / 'results/runtime-inputs.sha256').read_text(),
                   ledger.SERVER_CACHE: key + '\n'}
        receipt.unlink()
        (self.work / 'results/runtime-inputs.sha256').unlink()
        result = self.run_phase(phase='build', outputs=outputs)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("unset", ledger.server_build_notes(self.work, self.phase("build"))[0])
        cache = self.work / ledger.SERVER_CACHE
        cache.write_text(key + "/private/build-path\n")
        self.assertEqual(self.phase("build")["status"], "failed")
        self.assertEqual(ledger.server_build_notes(self.work, self.phase("build")), [])
        passed = {"status": "passed"}
        notes = ledger.server_build_notes(self.work, passed)
        self.assertIn("configured", notes[0])
        self.assertNotIn("build-path", notes[0])
        for content in ("", key + "relative", key + "\n" + key, key.replace(":PATH", ":STRING")):
            cache.write_text(content)
            self.assertEqual(ledger.server_build_notes(self.work, passed), [])

    def test_server_profile_requires_guest_support_before_relink(self):
        check = Path(ledger.__file__).parent / "sudo_evidence/build_profile.py"
        cache = self.work / ledger.SERVER_CACHE
        cache.parent.mkdir(parents=True, exist_ok=True)
        managed = "DARLING_MANAGED_PATH_STAT:BOOL="
        held = "DARLING_HELD_PATH_METADATA:BOOL=ON\n"
        plan = "DARLING_GENERATE_CLI_IMAGE_DECLARATIONS:BOOL=ON\n"
        for flags, expected in (
                (managed + "OFF\nDARLING_HELD_PATH_METADATA:BOOL=OFF\n", 1),
                (held, 1),
                (managed + "OFF\n" + held * 2, 1),
                (managed + "OFF\n" + held.replace(":BOOL", ":STRING"), 1),
                (managed + "OFF\n" + held, 0),
                (managed + "ON\nDARLING_HELD_PATH_METADATA:BOOL=OFF\n", 0)):
            with self.subTest(flags=flags):
                cache.write_text(plan + flags)
                result = subprocess.run([sys.executable, "-IB", check, cache], capture_output=True)
                self.assertEqual(result.returncode, expected, result.stderr)
                self.assertEqual(cache.read_text(), plan + flags)

    def test_server_profile_distinguishes_indexed_overlay_from_protected_legacy(self):
        keys = ("DARLING_COMPOSEFS_INSTALLATION_ROOT:PATH=",
                "DARLING_LEGACY_GENERATION_ROOT:STRING=",
                "DARLING_LEGACY_GENERATION_ID:STRING=",
                "DARLING_LEGACY_MANIFEST_SHA256:STRING=",
                "DARLING_MANAGED_PATH_STAT:BOOL=")
        passed = {"status": "passed"}
        cache = self.work / ledger.SERVER_CACHE
        cache.parent.mkdir(parents=True)

        def notes(values):
            cache.write_text("".join(key + value + "\n" for key, value in zip(keys, values)))
            return ledger.server_build_notes(self.work, passed)

        self.assertIn("protected legacy generation unset", notes(("", "", "", "", "OFF"))[1])
        selected = ("", "/private/generation", "1" * 32, "2" * 64, "ON")
        configured = notes(selected)[1]
        self.assertIn("configured a protected legacy generation", configured)
        self.assertNotIn("private/generation", configured)
        self.assertNotIn("1" * 32, configured)
        self.assertNotIn("2" * 64, configured)
        self.assertIn("managed stat", configured)
        held = "DARLING_HELD_PATH_METADATA:BOOL=ON\n"
        cache.write_text(cache.read_text() + held)
        self.assertEqual(ledger.server_build_notes(self.work, passed)[1], configured)
        notes((*selected[:4], "OFF"))
        base = cache.read_text()
        cache.write_text(base + held)
        self.assertIn(configured.replace("managed stat", "held descriptor metadata"),
                      ledger.server_build_notes(self.work, passed))
        for extra in (held * 2, held + keys[4] + "ON\n",
                      held.replace(":BOOL", ":STRING"), held.replace("=ON", "=OFF")):
            cache.write_text(base + extra)
            self.assertEqual(len(ledger.server_build_notes(self.work, passed)), 1)
        for index, invalid in ((0, "/also-composefs"), (1, "/private/../other"),
                               (2, ""), (3, "0" * 64), (4, "OFF")):
            values = list(selected)
            values[index] = invalid
            self.assertEqual(len(notes(values)), 1)
        notes(selected)
        with cache.open("a") as stream:
            stream.write(keys[1] + "/other\n")
        self.assertEqual(len(ledger.server_build_notes(self.work, passed)), 1)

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

    def test_build_seal_rejects_coordinated_signing_and_configuration_rewrite(self):
        receipt = self.make_receipt()
        outputs = {'runtime-inputs.json': receipt.read_text(),
                   'results/runtime-inputs.sha256': (self.work / 'results/runtime-inputs.sha256').read_text()}
        names = ('build-configuration.json', 'input-manifest.json', 'config.h', 'signing-manifest.json')
        outputs.update({'sudo-build/' + name: 'original ' + name + '\n' for name in names})
        receipt.unlink()
        (self.work / 'results/runtime-inputs.sha256').unlink()
        self.assertEqual(self.run_phase(phase='build', outputs=outputs).returncode, 0)
        self.assertEqual(self.phase('build')['status'], 'passed')
        for name in ('build-configuration.json', 'signing-manifest.json'):
            (self.work / 'sudo-build' / name).write_text('coordinated replacement\n')
        self.assertEqual(self.phase('build')['status'], 'failed')

    def test_phase_cannot_be_reused_or_reassigned_to_another_run(self):
        self.make_receipt()
        self.assertEqual(self.run_phase(outputs=self.direct_outputs()).returncode, 0)
        self.assertNotEqual(self.run_phase(outputs=self.direct_outputs()).returncode, 0)
        self.assertEqual(self.phase(run_id='46800000000:2')['status'], 'failed')
        self.assertEqual(self.phase(source='d' * 40)['status'], 'failed')

    def test_system_seal_rejects_coordinated_signing_and_configuration_rewrite(self):
        self.make_receipt()
        names = ('build-configuration.json', 'input-manifest.json', 'config.h', 'signing-manifest.json')
        outputs = {'sudo-system-build/' + name: 'original ' + name + '\n' for name in names}
        outputs.update({'logs/delivery-inventory.json': '{}\n', 'logs/delivery-files.json': '{}\n'})
        self.assertEqual(self.run_phase(phase='system', outputs=outputs).returncode, 0)
        self.assertEqual(self.phase('system')['status'], 'passed')
        for name in ('build-configuration.json', 'signing-manifest.json'):
            (self.work / 'sudo-system-build' / name).write_text('coordinated replacement\n')
        self.assertEqual(self.phase('system')['status'], 'failed')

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

    def active_outputs(self):
        requirement = next(row for row in ledger.REQUIREMENTS if row[0] == 'Active policy rejection')
        root = ET.Element('testsuite', tests=str(len(requirement[4])), failures='0', errors='0')
        for name in requirement[4]:
            ET.SubElement(root, 'testcase', name=name)
        return {'results/direct-active-policy.status': '0\n',
                requirement[3]: ET.tostring(root, encoding='unicode')}

    def test_active_rejection_requires_matching_direct_positive_gate(self):
        self.make_receipt()
        self.assertEqual(self.run_phase(phase='active-policy', outputs=self.active_outputs()).returncode, 0)
        report = ledger.collect(self.work, SOURCE, RUN)
        active = next(row for row in report['gates'] if row['gate'] == 'Active policy rejection')
        self.assertEqual(active['status'], 'failed')
        self.assertIn('same-cohort direct positive', ' '.join(active['problems']))
        self.assertEqual(self.run_phase(outputs=self.direct_outputs()).returncode, 0)
        report = ledger.collect(self.work, SOURCE, RUN)
        gates = {row['gate']: row for row in report['gates']}
        self.assertEqual(gates['Active policy rejection']['status'], 'passed')
        self.assertEqual(gates['Active policy rejection']['positive_phase_seal_sha256'],
                         gates['Direct sudo and policy']['phase_seal_sha256'])

    def test_active_rejection_cannot_use_a_failed_direct_positive_gate(self):
        self.make_receipt()
        outputs = self.direct_outputs()
        outputs['results/direct-policy.status'] = '8\n'
        self.assertEqual(self.run_phase(outputs=outputs, exit_code=1).returncode, 1)
        self.assertEqual(self.run_phase(phase='active-policy', outputs=self.active_outputs()).returncode, 0)
        report = ledger.collect(self.work, SOURCE, RUN)
        active = next(row for row in report['gates'] if row['gate'] == 'Active policy rejection')
        self.assertEqual(active['status'], 'failed')

    def test_live_verification_runs_before_and_after_nonbuild_phase(self):
        self.make_receipt()
        calls = []
        def verify(work, source):
            calls.append(source)
            return ledger.digest(work / 'runtime-inputs.json')
        self.assertEqual(self.run_phase(outputs=self.direct_outputs(), verifier=verify).returncode, 0)
        self.assertEqual(calls, [SOURCE, SOURCE])

    def test_live_verification_failure_after_command_invalidates_seal(self):
        self.make_receipt()
        calls = []
        def verify(work, source):
            calls.append(source)
            if len(calls) == 2:
                raise ValueError('Synthetic changed installed image')
            return ledger.digest(work / 'runtime-inputs.json')
        result = self.run_phase(outputs=self.direct_outputs(), verifier=verify)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.phase()['status'], 'failed')

    def test_seal_without_live_verification_cannot_pass(self):
        self.make_receipt()
        self.assertEqual(self.run_phase(outputs=self.direct_outputs()).returncode, 0)
        path = self.work / ledger.phase_record_path('direct')
        seal = json.loads(path.read_text())
        del seal['verified_runtime_after']
        path.write_text(json.dumps(seal))
        self.assertEqual(self.phase()['status'], 'failed')


class LiveRuntimeControls(unittest.TestCase):
    """Tiny real Git repositories and regular files, never actual guest images."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='sudo-live-runtime-control-')
        self.addCleanup(self.temporary.cleanup)
        self.work = Path(self.temporary.name)
        (self.work / 'results').mkdir()
        self.source = self.work / 'source'
        self.sudo = self.work / 'sudo-source'
        self.prefix = self.work / 'prefix'
        self.new_repo(self.source)
        for name in ('darlingserver', 'xnu', 'libc', 'libutil'):
            path = 'src/external/' + name
            revision = self.new_repo(self.source / path)
            self.git(self.source, 'update-index', '--add', '--cacheinfo', '160000,' + revision + ',' + path)
        self.git(self.source, 'commit', '-qm', 'Record synthetic component revisions')
        self.source_sha = self.git(self.source, 'rev-parse', 'HEAD')
        self.sudo_sha = self.new_repo(self.sudo)
        manifest_spec = importlib.util.spec_from_file_location(
            'runtime_manifest', Path(ledger.__file__).with_name('manifest.py'))
        manifest = importlib.util.module_from_spec(manifest_spec)
        manifest_spec.loader.exec_module(manifest)
        for name in manifest.RUNTIME_FILES:
            path = self.prefix / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('Synthetic loader' if name in manifest.LOADER_PATHS
                            else 'Synthetic runtime file: ' + name + '\n')
        args = type('Inputs', (), {'darling_source': self.source, 'sudo_source': self.sudo,
                                  'prefix': self.prefix})()
        self.receipt = self.work / 'runtime-inputs.json'
        self.receipt.write_text(json.dumps(manifest.record(args, self.source_sha, self.sudo_sha)))
        (self.work / 'results/runtime-inputs.sha256').write_text(ledger.digest(self.receipt) + '\n')
        self.environment = {'DARLING_SRC': str(self.source), 'SUDO_SRC': str(self.sudo),
                            'DARLING_PREFIX': str(self.prefix), 'INPUT_MANIFEST': str(self.receipt)}
        patch = mock.patch.dict(os.environ, self.environment)
        patch.start()
        self.addCleanup(patch.stop)

    def git(self, directory, *args):
        return subprocess.check_output(['git', '-c', 'commit.gpgsign=false',
            '-c', 'core.hooksPath=/dev/null', '-C', str(directory), *args], text=True).strip()

    def new_repo(self, directory):
        directory.mkdir(parents=True)
        self.git(directory, 'init', '-q')
        self.git(directory, 'config', 'user.name', 'Synthetic acceptance control')
        self.git(directory, 'config', 'user.email', 'synthetic@example.invalid')
        (directory / 'fixture.txt').write_text('Synthetic source fixture\n')
        self.git(directory, 'add', 'fixture.txt')
        self.git(directory, 'commit', '-qm', 'Create synthetic source fixture')
        return self.git(directory, 'rev-parse', 'HEAD')

    def test_source_preflight_is_independent_of_runtime_and_cannot_replace_receipt(self):
        command = [sys.executable, '-IB', str(Path(ledger.__file__).with_name('manifest.py'))]
        sources = ['--darling-source', str(self.source), '--sudo-source', str(self.sudo)]
        pins = ['--darling-commit', self.source_sha, '--sudo-commit', self.sudo_sha]
        check = command + ['check-sources'] + sources + pins
        inventory = subprocess.check_output(check)
        receipt = json.loads(self.receipt.read_bytes())
        self.assertEqual(json.loads(inventory), {k: receipt[k] for k in ('darling', 'sudo')})
        saved = self.work / 'sources.json'
        saved.write_bytes(inventory)
        verify = command + ['verify', *sources, '--prefix', str(self.prefix), '--manifest', str(saved)]
        result = subprocess.run(verify, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b'Unsupported receipt format', result.stderr)
        (self.source / 'src/external/xnu/fixture.txt').write_text('Changed')
        result = subprocess.run(check, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b'not clean', result.stderr)
        self.assertEqual(result.stdout, b'')

    def test_exact_clean_sources_and_runtime_images_pass(self):
        self.assertEqual(phase_runner.verify_live_runtime(self.work, self.source_sha),
                         ledger.digest(self.receipt))

    def test_changed_image_fails_with_unchanged_saved_receipt(self):
        previous = self.receipt.read_bytes()
        (self.prefix / 'libexec/darling/usr/lib/system/libsystem_kernel.dylib').write_text('Changed image\n')
        with self.assertRaisesRegex(ValueError, 'Live source/runtime verification failed'):
            phase_runner.verify_live_runtime(self.work, self.source_sha)
        self.assertEqual(self.receipt.read_bytes(), previous)

    def test_dirty_source_and_component_fail(self):
        for path in (self.source / 'fixture.txt', self.source / 'src/external/xnu/fixture.txt'):
            original = path.read_bytes()
            path.write_text('Changed source\n')
            with self.assertRaisesRegex(ValueError, 'Live source/runtime verification failed'):
                phase_runner.verify_live_runtime(self.work, self.source_sha)
            path.write_bytes(original)

    def test_environment_and_receipt_path_are_mandatory(self):
        for key in self.environment:
            with mock.patch.dict(os.environ):
                os.environ.pop(key)
                with self.assertRaisesRegex(ValueError, key):
                    phase_runner.verify_live_runtime(self.work, self.source_sha)
        with mock.patch.dict(os.environ, {'INPUT_MANIFEST': str(self.work / 'other-receipt.json')}):
            with self.assertRaisesRegex(ValueError, 'this experiment'):
                phase_runner.verify_live_runtime(self.work, self.source_sha)

    def test_phase_refuses_changed_live_runtime_before_running_child(self):
        (self.prefix / 'bin/darling').write_text('Changed launcher\n')
        marker = self.work / 'child-ran'
        # The repositories here are deliberate synthetic inputs, so only their
        # source pin is substituted. The live verifier itself is not mocked.
        with mock.patch.object(ledger, 'SUDO_COMMIT', self.sudo_sha):
            with self.assertRaisesRegex(ValueError, 'Live source/runtime verification failed'):
                phase_runner.run('direct', self.work, self.source_sha, RUN,
                    [sys.executable, '-c', 'from pathlib import Path; Path(' + repr(str(marker)) + ').touch()'])
        self.assertFalse(marker.exists())
        self.assertFalse((self.work / ledger.phase_record_path('direct', started=True)).exists())

    def test_actual_image_drift_during_phase_invalidates_seal(self):
        image = self.prefix / 'libexec/darling/usr/lib/dyld'
        command = 'from pathlib import Path; Path(' + repr(str(image)) + ').write_text("Changed dyld")'
        with mock.patch.object(ledger, 'SUDO_COMMIT', self.sudo_sha):
            result = phase_runner.run('direct', self.work, self.source_sha, RUN,
                                     [sys.executable, '-c', command])
            self.assertNotEqual(result, 0)
            checked = ledger.inspect_phase(self.work, 'direct', self.source_sha, RUN, ledger.digest(self.receipt))
            self.assertEqual(checked['status'], 'failed')

    def test_build_checks_real_sources_and_images_after_child(self):
        checksum_path = self.work / 'results/runtime-inputs.sha256'
        outputs = {str(self.receipt): self.receipt.read_text(), str(checksum_path): checksum_path.read_text()}
        self.receipt.unlink()
        checksum_path.unlink()
        command = ('from pathlib import Path; values=' + repr(outputs) + '; '
                   '[Path(name).write_text(value) for name,value in values.items()]')
        with mock.patch.object(ledger, 'SUDO_COMMIT', self.sudo_sha):
            result = phase_runner.run('build', self.work, self.source_sha, RUN,
                                     [sys.executable, '-c', command])
            self.assertEqual(result, 0)
            seal = json.loads((self.work / ledger.phase_record_path('build')).read_text())
            self.assertIsNone(seal['verified_runtime_before'])
            self.assertEqual(seal['verified_runtime_after'], ledger.digest(self.receipt))


class AdditionalEvidenceControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(ledger.__file__).with_name('ownership-persistence') / 'backing.py'
        spec = importlib.util.spec_from_file_location('lower_backing', path)
        backing = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(backing)
        fixture_spec = importlib.util.spec_from_file_location('native_ownership_fixture',
            path.with_name('native_test_fixture.py'))
        fixture = importlib.util.module_from_spec(fixture_spec)
        fixture_spec.loader.exec_module(fixture)
        with tempfile.TemporaryDirectory() as runtime:
            fixture.create_lower_fixture(Path(runtime) / backing.FIXTURE, backing.LOWER)
            cls.declarations, _ = backing.lower_declarations(
                runtime, expected_owner=(os.getuid(), os.getgid()), cmake=os.environ.get('CMAKE', 'cmake'))

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='sudo-extra-evidence-')
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        (self.work / 'results').mkdir()

    def write(self, name, value):
        path = self.work / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, sort_keys=True) if isinstance(value, dict) else value)
        return path

    def ownership(self, *, mode='overlayfs', **lower_changes):
        stages = ('build', 'stop-initialized', 'mode-selection', 'mode-startup', 'prepare-persistence',
            'prepare-copy-up', 'stop-prepared', 'backing-prepared', 'restart', 'configure', 'ctest',
            'stop-verified', 'backing-verified', 'links-selection', 'prepare-copy-up-links',
            'links-backing-prepared', 'links-backing-verified', 'mount-startup', 'mount-restarted')
        for name in stages:
            self.write('results/ownership-' + name + '.status', '0\n')
        observer = str(self.work / 'privilege-contracts/bin/lifecycle-mode')
        self.write('privilege-contracts/results/probes.sha256', 'd' * 64 + '  ' + observer + '\n')
        guest = '/opt/darling-ownership-contracts/lower'
        before = {'format': 1, 'runtime': '/usr/libexec/darling', 'guest': guest,
            'guest_ownership_qualified': False, 'lower': {'st_uid': 0, 'st_gid': 0, 'st_mode': 0o100666,
                'st_dev': 1, 'st_ino': 2, 'st_size': len(b'Darling copy-up lower payload.\n'), 'st_nlink': 1, 'st_mtime_ns': 3,
                'sha256': hashlib.sha256(b'Darling copy-up lower payload.\n').hexdigest()}}
        before['lower'].update(lower_changes)
        selection = {'format': 1, 'guest': guest, 'prefix': str(self.work / 'privilege-contracts/prefix'),
            'selected_mode': mode, 'upper_absent_before_preparation': True,
            'lower_snapshot_sha256': hashlib.sha256(json.dumps(before, sort_keys=True).encode()).hexdigest(),
            'guest_ownership_qualified': False}
        after = {'format': 1, 'filesystem_mode': mode, 'guest': guest,
            'selection_sha256': hashlib.sha256(json.dumps(selection, sort_keys=True).encode()).hexdigest(),
            'lower_unchanged': True, 'distinct_upper_present': True,
            'upper_identity': {'st_dev': 1, 'st_ino': 3},
            'upper_sha256': hashlib.sha256(b'Darling copy-up modified payload.\n').hexdigest(),
            'guest_ownership_qualified': False}
        self.write('privilege-contracts/results/ownership-lower-before.json', before)
        self.write('privilege-contracts/results/ownership-mode-selection.json', selection)
        for name in ('prepared', 'verified'):
            self.write('privilege-contracts/results/ownership-backing-' + name + '.json', after)
        links_guest = '/opt/darling-ownership-contracts/links'
        lower = dict(before['lower'], st_nlink=2, st_ino=20, st_size=len(b'Darling copy-up lower payload.\n'))
        links_before = {'format': 1, 'runtime': '/usr/libexec/darling', 'guest': links_guest,
            'guest_ownership_qualified': False, 'directory': {'st_uid': 0, 'st_gid': 0, 'st_mode': 0o40777,
                'st_dev': 1, 'st_ino': 19}, 'lower': {'source': lower, 'alias': dict(lower)}}
        links_before['root'] = dict(links_before['directory'], st_ino=18, st_mode=0o40755)
        links_before['declarations'] = self.declarations
        links_selection = {'format': 1, 'guest': links_guest, 'prefix': selection['prefix'],
            'selected_mode': mode, 'upper_names_absent_before_preparation': True,
            'lower_snapshot_sha256': hashlib.sha256(json.dumps(links_before, sort_keys=True).encode()).hexdigest(),
            'mode_selection_sha256': hashlib.sha256(json.dumps(selection, sort_keys=True).encode()).hexdigest(),
            'guest_ownership_qualified': False}
        upper = dict(lower, st_ino=30, st_size=len(b'Darling copy-up modified payload.\n'),
                     sha256=hashlib.sha256(b'Darling copy-up modified payload.\n').hexdigest())
        links_after = {'format': 1, 'guest': links_guest, 'filesystem_mode': mode,
            'selection_sha256': hashlib.sha256(json.dumps(links_selection, sort_keys=True).encode()).hexdigest(),
            'lower_unchanged': True, 'distinct_upper_pair_present': True,
            'upper': {'source': upper, 'renamed': dict(upper)}, 'guest_ownership_qualified': False}
        self.write('privilege-contracts/results/ownership-links-lower-before.json', links_before)
        self.write('privilege-contracts/results/ownership-links-selection.json', links_selection)
        for name in ('prepared', 'verified'):
            self.write('privilege-contracts/results/ownership-links-backing-' + name + '.json', links_after)
        self.mount_reports = {}
        for stage in ('startup', 'restarted'):
            observation = {'format': 1, 'launcher_mode': 'Root', 'server_pid': 4321,
                'native_uid': 1001, 'native_gid': 1002, 'observer_userns': [4, 5], 'server_userns': [4, 5],
                'observer_mountns': [4, 6], 'server_mountns': [4, 7], 'mount_owner_matches_userns': True,
                'installed_server_matches': True, 'prefix_matches': True, 'filesystem_magic': 0x794c7630,
                'mount_info': {'mount_id': 44, 'mount_point': selection['prefix'], 'filesystem_type': 'overlay',
                    'mount_source': 'overlay', 'mount_options': 'rw', 'super_options': 'rw,index=off'}}
            log = 'privilege-contracts/logs/ownership-mount-' + stage + '.log'
            self.write(log, observation)
            report = {'format': 1, 'stage': stage, 'source_sha': SOURCE, 'run_id': RUN,
                'input_manifest_sha256': 'b' * 64, 'prefix': selection['prefix'],
                'native_expected': {'uid': 1001, 'gid': 1002}, 'observer_sha256': 'd' * 64,
                'selection_sha256': hashlib.sha256(json.dumps(selection, sort_keys=True).encode()).hexdigest(),
                'status': 0, 'command': ['timeout', '-s', 'KILL', '30', 'sudo', '-n', observer,
                    selection['prefix'], '/usr/bin/darlingserver', '1001', '1002', '--mount-info'],
                'log': log, 'log_sha256': hashlib.sha256((self.work / log).read_bytes()).hexdigest(),
                'observation': observation, 'guest_ownership_qualified': False}
            self.mount_reports[stage] = report
            self.write('privilege-contracts/results/ownership-mount-' + stage + '.json', report)
        return stages, before, selection, after

    def verify_ownership(self):
        return ledger.ownership_evidence(self.work, SOURCE, RUN, 'b' * 64)

    def test_complete_ownership_receipts_require_all_nineteen_boundaries(self):
        stages, unused_before, unused_selection, unused_after = self.ownership()
        self.assertEqual(len(stages), 19)
        self.assertEqual(len(self.verify_ownership()), 32)

    def test_rehashed_selection_cannot_substitute_copy_up_declarations(self):
        root = self.work / 'privilege-contracts/results'
        for key in ('catalog', 'generation', 'payloads', 'regular_aliases', None):
            self.ownership()
            path = root / 'ownership-links-lower-before.json'
            before = json.loads(path.read_text())
            if key is None:
                del before['declarations']
            else:
                before['declarations'][key] = '{}'
            path.write_text(json.dumps(before))
            selection = root / 'ownership-links-selection.json'
            value = json.loads(selection.read_text())
            value['lower_snapshot_sha256'] = hashlib.sha256(json.dumps(before, sort_keys=True).encode()).hexdigest()
            selection.write_text(json.dumps(value))
            # Keep both later receipts internally consistent with this selection.
            for stage in ('prepared', 'verified'):
                upper = root / ('ownership-links-backing-' + stage + '.json')
                record = json.loads(upper.read_text())
                record['selection_sha256'] = hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()
                upper.write_text(json.dumps(record))
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'catalog|generation|payload|declaration'):
                self.verify_ownership()

    def test_each_missing_or_failed_ownership_stage_is_rejected(self):
        stages, unused_before, unused_selection, unused_after = self.ownership()
        for name in stages:
            path = self.work / ('results/ownership-' + name + '.status')
            with self.subTest(stage=name):
                path.unlink()
                with self.assertRaises(ValueError):
                    self.verify_ownership()
                path.write_text('1\n')
                with self.assertRaises(ValueError):
                    self.verify_ownership()
                path.write_text('0\n')

    def test_backing_mode_selection_and_payload_cannot_be_replaced_by_flags(self):
        for key, value in (('filesystem_mode', 'none'), ('selection_sha256', '0' * 64),
                ('lower_unchanged', False), ('distinct_upper_present', False), ('upper_sha256', '0' * 64),
                ('guest_ownership_qualified', True)):
            with self.subTest(field=key):
                unused_stages, unused_before, unused_selection, after = self.ownership()
                after[key] = value
                for name in ('prepared', 'verified'):
                    self.write('privilege-contracts/results/ownership-backing-' + name + '.json', after)
                with self.assertRaises(ValueError):
                    self.verify_ownership()

    def test_single_copy_up_requires_stable_distinct_upper_identity(self):
        for change in ({'st_nlink': 2}, {'st_size': 29}, {'st_ino': 20}):
            with self.subTest(change=change):
                self.ownership(**change)
                with self.assertRaises(ValueError):
                    self.verify_ownership()
        for inode in (2, 30, True, -1):
            with self.subTest(inode=inode):
                _, _, _, after = self.ownership()
                after['upper_identity'] = {'st_dev': 1, 'st_ino': inode}
                for phase in ('prepared', 'verified'):
                    self.write('privilege-contracts/results/ownership-backing-' + phase + '.json', after)
                with self.assertRaises(ValueError):
                    self.verify_ownership()
        _, _, _, after = self.ownership()
        after['upper_identity'] = {'st_dev': 1, 'st_ino': 90}
        self.write('privilege-contracts/results/ownership-backing-verified.json', after)
        with self.assertRaises(ValueError):
            self.verify_ownership()

    def test_lower_native_owner_and_exact_initial_absence_are_required(self):
        unused_stages, before, selection, unused_after = self.ownership()
        before['lower']['st_uid'] = 1001
        self.write('privilege-contracts/results/ownership-lower-before.json', before)
        with self.assertRaises(ValueError):
            self.verify_ownership()
        unused_stages, unused_before, selection, unused_after = self.ownership()
        selection['upper_absent_before_preparation'] = False
        self.write('privilege-contracts/results/ownership-mode-selection.json', selection)
        with self.assertRaises(ValueError):
            self.verify_ownership()

    def test_lower_alias_pair_and_rename_case_are_required(self):
        requirement = next(row for row in ledger.REQUIREMENTS if row[0] == 'Persistent ownership and copy-up')
        self.assertEqual(requirement[4], ('guest-files.persistence', 'guest-files.copy-up', 'guest-files.copy-up-links'))
        self.assertEqual(requirement[5], 3)
        self.ownership()
        path = self.work / 'privilege-contracts/results/ownership-links-lower-before.json'
        before = json.loads(path.read_text())
        before['lower']['alias']['st_ino'] += 1
        self.write(str(path.relative_to(self.work)), before)
        with self.assertRaises(ValueError):
            self.verify_ownership()

    def test_identical_upper_copies_do_not_qualify_as_hard_links(self):
        self.ownership()
        path = self.work / 'privilege-contracts/results/ownership-links-backing-prepared.json'
        after = json.loads(path.read_text())
        after['upper']['renamed']['st_ino'] += 1
        for stage in ('prepared', 'verified'):
            self.write('privilege-contracts/results/ownership-links-backing-' + stage + '.json', after)
        with self.assertRaises(ValueError):
            self.verify_ownership()

    def test_restart_cannot_replace_the_observed_upper_pair(self):
        self.ownership()
        path = self.work / 'privilege-contracts/results/ownership-links-backing-verified.json'
        after = json.loads(path.read_text())
        for name in ('source', 'renamed'):
            after['upper'][name]['st_ino'] += 10
        self.write(str(path.relative_to(self.work)), after)
        with self.assertRaises(ValueError):
            self.verify_ownership()

    def test_native_upper_index_links_do_not_replace_public_guest_link_count(self):
        self.ownership()
        path = self.work / 'privilege-contracts/results/ownership-links-backing-prepared.json'
        after = json.loads(path.read_text())
        for stage, count in (('prepared', 3), ('verified', 4)):
            for name in ('source', 'renamed'):
                after['upper'][name]['st_nlink'] = count
            self.write('privilege-contracts/results/ownership-links-backing-' + stage + '.json', after)
        self.assertEqual(len(self.verify_ownership()), 32)

    def test_mount_observation_requires_exact_source_runtime_command_and_log(self):
        for field, value in (('source_sha', 'c' * 40), ('run_id', RUN + '0'),
                ('input_manifest_sha256', 'c' * 64), ('observer_sha256', 'c' * 64),
                ('status', 1), ('command', ['/bin/true']), ('log_sha256', 'c' * 64)):
            with self.subTest(field=field):
                self.ownership()
                report = self.mount_reports['startup']
                report[field] = value
                self.write('privilege-contracts/results/ownership-mount-startup.json', report)
                with self.assertRaises(ValueError):
                    self.verify_ownership()

    def test_filesystem_configuration_cannot_replace_actual_mount_type(self):
        self.ownership()
        report = self.mount_reports['startup']
        report['observation']['mount_info']['filesystem_type'] = 'ext4'
        self.write(report['log'], report['observation'])
        report['log_sha256'] = hashlib.sha256((self.work / report['log']).read_bytes()).hexdigest()
        self.write('privilege-contracts/results/ownership-mount-startup.json', report)
        with self.assertRaises(ValueError):
            self.verify_ownership()

    def change_mount_options(self, stage, options):
        report = self.mount_reports[stage]
        report['observation']['mount_info']['super_options'] = options
        self.write(report['log'], report['observation'])
        report['log_sha256'] = hashlib.sha256((self.work / report['log']).read_bytes()).hexdigest()
        self.write('privilege-contracts/results/ownership-mount-' + stage + '.json', report)

    def test_indexed_profile_needs_both_observations_on_each_boot(self):
        self.ownership(mode='indexed-overlayfs')
        for stage, report in self.mount_reports.items():
            report['native_lower_read_only'] = True
            self.change_mount_options(stage, 'rw,index=on')
        self.assertEqual(len(self.verify_ownership()), 32)
        for stage, report in self.mount_reports.items():
            del report['native_lower_read_only']
            self.change_mount_options(stage, 'rw,index=on')
            with self.assertRaisesRegex(ValueError, 'read-only lower'):
                self.verify_ownership()
            report['native_lower_read_only'] = True
            for options in ('rw', 'rw,index=off'):
                self.change_mount_options(stage, options)
                with self.assertRaisesRegex(ValueError, 'observed index=on'):
                    self.verify_ownership()
            self.change_mount_options(stage, 'rw,index=on')

    def test_overlay_profile_across_restart(self):
        self.ownership()
        self.change_mount_options('startup', 'rw,index=on,xino=on')
        self.change_mount_options('restarted', 'rw,xino=on,index=on')
        self.assertEqual(len(self.verify_ownership()), 32)
        for options in ('rw,index=off,xino=on', 'rw,index=on,xino=off',
                        'rw,xino=on', 'rw,index=unknown,xino=on',
                        'rw,index=on,index=on,xino=on', 'rw,index=on,index=off,xino=on'):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.change_mount_options('restarted', options)
                self.verify_ownership()

    def test_an_omitted_index_option_remains_unknown(self):
        self.ownership()
        for stage in self.mount_reports:
            self.change_mount_options(stage, 'rw')
        self.assertEqual(len(self.verify_ownership()), 32)
        self.mount_reports['startup']['observed_overlay_options'] = {'index': 'off'}
        self.change_mount_options('startup', 'rw')
        with self.assertRaisesRegex(ValueError, 'differ from actual mountinfo'):
            self.verify_ownership()

    def test_runtime_and_future_package_outputs_have_independent_phases(self):
        self.assertEqual(ledger.PHASE_FOR_STATUS['delivery-runtime'], 'delivery-runtime')
        self.assertEqual(ledger.PHASE_FOR_STATUS['package-lifecycle'], 'packages')
        for name in ('results/delivery-runtime.status', 'delivery-runtime/results/ctest.xml',
                     'delivery-runtime/results/package-lifecycle.xml'):
            self.assertNotIn(name, ledger.expected_outputs('system'))
        self.assertNotIn('results/package-lifecycle.status', ledger.expected_outputs('delivery-runtime'))
        self.assertNotIn('results/package-lifecycle.status', ledger.expected_outputs('package-artifacts'))
        self.assertNotIn('package-artifacts/results/archives.json', ledger.expected_outputs('packages'))
        self.assertIn('sudo-system-build/pam-policy.json', ledger.expected_outputs('system'))

    def test_seven_runtime_summaries_do_not_replace_seventy_two_real_cases(self):
        requirement = next(row for row in ledger.REQUIREMENTS if row[0] == 'Normal-path fresh/upgrade/persistence/rollback')
        for name in requirement[2]:
            self.write('results/' + name + '.status', '0\n')
        root = ET.Element('testsuite', tests='7')
        for name in ledger.DELIVERY_SUMMARY_CASES:
            ET.SubElement(root, 'testcase', name=name)
        path = self.work / requirement[3]
        path.parent.mkdir(parents=True)
        ET.ElementTree(root).write(path)
        result = ledger.inspect_gate(self.work, requirement)
        self.assertEqual(result['status'], 'failed')
        self.assertIn('incomplete suite: 7 cases, at least 79 required', result['problems'])

    def test_aggregate_and_passed_report_without_execution_receipts_cannot_pass(self):
        LedgerControls.make_receipt(self)
        for name in ledger.expected_outputs('delivery-runtime'):
            self.write(name, {'status': 'passed', 'restoration': 'passed'})
        with self.assertRaises((ValueError, KeyError)):
            ledger.delivery_runtime_evidence(self.work, SOURCE, RUN, {})

    def test_unresolved_saved_id_review_does_not_fill_the_guest_gate(self):
        self.assertIn('results/credential-saved-id-review.status', ledger.expected_outputs('primitives'))
        requirement = next(row for row in ledger.REQUIREMENTS if row[0] == 'Reviewed saved-ID transition rules')
        self.write('results/credential-saved-id-review.status', '2\n')
        self.write('privilege-contracts/results/credential-saved-id-review.json',
                   {'status': 'unresolved', 'review_qualified': False, 'runtime_qualified': False})
        self.assertEqual(ledger.inspect_gate(self.work, requirement)['status'], 'not_run')

    def saved_id_inputs(self):
        """Synthetic source/image metadata only; no image or guest is executed."""
        LedgerControls.make_receipt(self)
        runtime = ledger.source_receipt(self.work, SOURCE)
        approved_path = Path(ledger.__file__).with_name('credential-saved-ids') / 'development-decision.json'
        approved = json.loads(approved_path.read_text())
        old = json.loads((approved_path.parent.parent / 'credential-pairs/saved-id-review.json').read_text())
        native = {key: old['native_observation'][key] for key in
                  ('source_sha', 'run_id', 'job_id', 'decoded_log_sha256', 'fixture_sha256')}
        decision = {'format': 1, 'kind': 'paired-id-development-decision', 'source_sha': SOURCE,
            'review_status': 'approved-development', 'development_rule_approved': True,
            'runtime_qualified': False, 'native_target_qualified': False,
            'decision_sha256': ledger.digest(approved_path), 'bound_sources': approved['bound_sources'],
            'component_bound_sources': approved['component_bound_sources'],
            'component_heads': {name: runtime['components'][name] for name in approved['component_bound_sources']},
            'historical_review_sha256': approved['historical_review_sha256'], 'native_evidence': native,
            'required_guest_test': 'guest-credentials.saved-ids',
            'required_gate': 'Reviewed saved-ID transition rules'}
        prefix = 'privilege-contracts/results/'
        self.write(prefix + 'credential-saved-id-decision.json', decision)
        self.write(prefix + 'credential-saved-id-review.json', {
            'format': 1, 'kind': 'paired-id-review', 'source_sha': SOURCE, 'review_status': 'unresolved',
            'review_qualified': False, 'runtime_qualified': False,
            'review_ledger_sha256': approved['historical_review_sha256'], 'native_evidence': native})
        self.write('results/credential-saved-id-review.status', '2\n')
        self.write('results/credential-saved-ids-build.status', '0\n')
        built = str(self.work / 'privilege-contracts/bin/credential-saved-ids')
        identity = {'dev': 1, 'ino': 1, 'mode': stat.S_IFREG | 0o755, 'uid': 1000, 'gid': 1000,
                    'size': 100, 'mtime_ns': 1, 'ctime_ns': 1}
        image = '/opt/darling-privilege-contracts/credential-saved-ids'
        inputs = {'format': 1, 'kind': 'saved-id-probe-inputs', 'source_sha': SOURCE,
            'runtime_inputs_sha256': runtime['sha256'],
            'decision_receipt_sha256': ledger.digest(self.work / (prefix + 'credential-saved-id-decision.json')),
            'guest_image': image, 'built_path': built, 'installed_path': '/usr/libexec/darling' + image,
            'built_identity': identity, 'installed_identity': dict(identity, ino=2, uid=0, gid=0, mode=stat.S_IFREG | 0o6755),
            'image_sha256': 'c' * 64, 'guest_executed': False, 'runtime_qualified': False}
        for suffix in ('before', 'after'):
            self.write(prefix + 'credential-saved-ids-' + suffix + '.json', inputs)
        self.write(prefix + 'probes.sha256', inputs['image_sha256'] + '  ' + built + '\n')
        return runtime, decision, inputs

    def test_approved_decision_and_inputs_still_require_independent_guest_xml(self):
        runtime, decision, inputs = self.saved_id_inputs()
        self.assertEqual(len(ledger.saved_id_evidence(self.work, SOURCE, runtime)), 7)
        requirement = next(row for row in ledger.REQUIREMENTS if row[0] == 'Reviewed saved-ID transition rules')
        self.write('results/credential-saved-id-decision.status', '0\n')
        self.write('results/credential-saved-ids.status', '0\n')
        self.assertEqual(ledger.inspect_gate(self.work, requirement)['status'], 'not_run')
        xml = '<testsuite tests="1"><testcase name="guest-credentials.pairs"/></testsuite>'
        self.write(requirement[3], xml)
        self.assertEqual(ledger.inspect_gate(self.work, requirement)['status'], 'failed')

    def test_saved_id_decision_source_component_and_qualification_drift_fail(self):
        runtime, original, inputs = self.saved_id_inputs()
        name = 'privilege-contracts/results/credential-saved-id-decision.json'
        for key, value in (('source_sha', 'f' * 40), ('decision_sha256', '0' * 64),
                           ('component_heads', {}), ('component_bound_sources', {}),
                           ('development_rule_approved', False), ('runtime_qualified', True),
                           ('native_target_qualified', True)):
            self.write(name, dict(original, **{key: value}))
            with self.subTest(key=key), self.assertRaises(ValueError):
                ledger.saved_id_evidence(self.work, SOURCE, runtime)

    def test_saved_id_changed_missing_and_unprotected_probe_inputs_fail(self):
        runtime, decision, original = self.saved_id_inputs()
        prefix = 'privilege-contracts/results/credential-saved-ids-'
        after = dict(original, image_sha256='d' * 64)
        self.write(prefix + 'after.json', after)
        with self.assertRaises(ValueError): ledger.saved_id_evidence(self.work, SOURCE, runtime)
        for key, value in (('runtime_inputs_sha256', 'd' * 64), ('built_path', '/other/image'),
                           ('guest_executed', True), ('runtime_qualified', True),
                           ('installed_identity', dict(original['installed_identity'], uid=1000))):
            changed = dict(original, **{key: value})
            for suffix in ('before', 'after'): self.write(prefix + suffix + '.json', changed)
            with self.subTest(key=key), self.assertRaises(ValueError):
                ledger.saved_id_evidence(self.work, SOURCE, runtime)
        (self.work / (prefix + 'after.json')).unlink()
        with self.assertRaises(ValueError): ledger.saved_id_evidence(self.work, SOURCE, runtime)

    def test_saved_id_signed_probe_inventory_and_build_status_are_required(self):
        runtime, decision, inputs = self.saved_id_inputs()
        inventory = 'privilege-contracts/results/probes.sha256'
        valid = (self.work / inventory).read_text()
        for value in ('', valid + valid, valid.replace('c' * 64, 'd' * 64)):
            self.write(inventory, value)
            with self.assertRaises(ValueError): ledger.saved_id_evidence(self.work, SOURCE, runtime)
        self.write(inventory, valid)
        self.write('results/credential-saved-ids-build.status', '1\n')
        with self.assertRaises(ValueError): ledger.saved_id_evidence(self.work, SOURCE, runtime)

    def test_existing_credential_cases_cannot_fill_transition_boundaries(self):
        original = next(row for row in ledger.REQUIREMENTS if 'credential-completion' in row[2])
        boundary = next(row for row in ledger.REQUIREMENTS if 'credential-transition-boundaries' in row[2])
        self.write('results/credential-completion.status', '0\n')
        root = ET.Element('testsuite', tests=str(len(original[4])))
        for name in original[4]:
            ET.SubElement(root, 'testcase', name=name)
        self.write(original[3], ET.tostring(root, encoding='unicode'))
        self.assertEqual(ledger.inspect_gate(self.work, original)['status'], 'passed')
        self.assertEqual(ledger.inspect_gate(self.work, boundary)['status'], 'not_run')
        # Reusing the successful original cases under the new filename also
        # fails: their observable ordering does not test the missing boundary.
        self.write('results/credential-transition-boundaries.status', '0\n')
        self.write(boundary[3], ET.tostring(root, encoding='unicode'))
        self.assertEqual(ledger.inspect_gate(self.work, boundary)['status'], 'failed')
        self.assertEqual(ledger.PHASE_FOR_STATUS['credential-transition-boundaries'], 'primitives')

    def test_partial_fork_evidence_cannot_fill_the_full_transition_gate(self):
        boundary = next(row for row in ledger.REQUIREMENTS if 'credential-transition-boundaries' in row[2])
        self.write('results/credential-fork-boundary.status', '0\n')
        self.write('privilege-contracts/results/credential-fork-boundary.json',
                   {'synthetic': True, 'status': 'passed', 'full_transition_qualified': False})
        root = ET.Element('testsuite', tests='1', failures='0', errors='0')
        ET.SubElement(root, 'testcase', name='guest-credentials.fork-boundary-snapshot')
        xml = ET.tostring(root, encoding='unicode')
        self.write('privilege-contracts/results/credential-fork-boundary.xml', xml)
        self.assertIn('privilege-contracts/results/credential-fork-boundary.json',
                      ledger.expected_outputs('primitives'))
        self.assertEqual(ledger.inspect_gate(self.work, boundary)['status'], 'not_run')
        # Even moving a successful fork case under the full gate's filenames
        # cannot supply its still-missing independently observed exec boundary.
        self.write('results/credential-transition-boundaries.status', '0\n')
        self.write(boundary[3], xml)
        result = ledger.inspect_gate(self.work, boundary)
        self.assertEqual(result['status'], 'failed')
        self.assertIn('guest-credentials.exec-transaction-boundary', ' '.join(result['problems']))


if __name__ == "__main__":
    unittest.main()
