import importlib.util
import json
from pathlib import Path
import sys
import unittest

current, baseline, output = map(Path, sys.argv[1:])
spec = importlib.util.spec_from_file_location('direct_install_current_controls', current)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.ROOT = baseline
module.MODULE = baseline / 'cmake/darling_guest_metadata.cmake'
names = [
    'test_direct_producer_install_rules_preserve_payloads_components_and_host_boundary',
    'test_optional_direct_producers_leave_no_unselected_declarations',
    'test_direct_producer_shared_directories_refuse_duplicate_authoring',
    'test_direct_producer_complete_fixture_requires_exact_declared_namespace',
    'test_direct_producer_complete_child_selection_requires_core_directories',
]
suite = unittest.TestSuite(module.GuestMetadataDeclarations(name) for name in names)
result = unittest.TextTestRunner(verbosity=2).run(suite)
failed = sorted({getattr(test, '_test_case', test)._testMethodName
                 for test, _ in result.failures + result.errors})
receipt = {
    'kind': 'direct-install-authoring-delta-on-exact-pre-change-producers',
    'baseline': str(baseline),
    'current_test_source': str(current),
    'methods_run': result.testsRun,
    'failure_events': len(result.failures),
    'error_events': len(result.errors),
    'skipped': len(result.skipped),
    'failed_methods': failed,
    'expected_failed_methods': sorted(names),
    'expected_discrimination_observed': failed == sorted(names) and result.testsRun == 5 and not result.errors and not result.skipped,
    'scope': 'Baseline had no authoring for these selected outputs; these failures are declaration-delta observations, not claims of previously qualified whole-image behavior.',
}
output.write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
raise SystemExit(0 if receipt['expected_discrimination_observed'] else 1)
