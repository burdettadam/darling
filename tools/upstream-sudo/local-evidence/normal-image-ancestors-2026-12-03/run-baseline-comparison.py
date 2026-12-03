import importlib.util, json, pathlib, sys, unittest
current = pathlib.Path(sys.argv[1])
baseline = pathlib.Path(sys.argv[2])
output = pathlib.Path(sys.argv[3])
loader = importlib.util.spec_from_file_location("ancestor_current_controls", current)
module = importlib.util.module_from_spec(loader)
loader.loader.exec_module(module)
# This is an observer selecting exact archived sources, not a production seam.
module.ROOT = baseline
module.MODULE = baseline / "cmake/darling_guest_metadata.cmake"
names = [
 "test_actual_core_layout_installs_42_partial_declarations",
 "test_shared_ancestor_composition_preserves_component_selection",
 "test_shared_ancestor_uniqueness_and_guest_alias_traversal_refuse",
 "test_complete_ancestor_fixture_finishes_without_promoting_unknown_paths",
 "test_complete_child_component_selection_requires_explicit_core_ancestors",
]
suite = unittest.TestSuite(module.GuestMetadataDeclarations(name) for name in names)
result = unittest.TextTestRunner(verbosity=2).run(suite)
failed = sorted({test.id().split(" (")[0].rsplit(".", 1)[-1] for test, _ in result.failures + result.errors})
expected = sorted(names[:4])
receipt = {"kind": "current-ancestor-controls-against-exact-committed-baseline",
           "baseline": str(baseline), "current_test_source": str(current),
           "methods_run": result.testsRun, "failure_events": len(result.failures),
           "error_events": len(result.errors), "skipped": len(result.skipped),
           "failed_methods": failed, "expected_failed_methods": expected,
           "expected_discrimination_observed": failed == expected and result.testsRun == 5 and not result.errors and not result.skipped,
           "native_root_executed": False}
output.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
raise SystemExit(0 if receipt["expected_discrimination_observed"] else 1)
