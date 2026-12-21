#!/usr/bin/env python3
"""Replay four root-review regressions against frozen unpublished/current bodies."""
import importlib.util,json,os
from pathlib import Path
import sys,unittest
repo=Path('/workspace/scratch/8c7f57c41726/darling')
evidence=Path(__file__).resolve().parent
if min(os.getresuid())<=0 or min(os.getresgid())<=0:
    raise SystemExit('ordinary native IDs required')
label=sys.argv[1]
source=(evidence/'pre-pinned-cleanup-source/tools/install/publish-image-generation.py') if label=='before' else repo/'tools/install/publish-image-generation.py'
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
module=load('review_'+label,source)
# Both source bodies consume the same unchanged repository parser dependency.
module.PRODUCER=repo/'cmake/guest-metadata-payloads.py'
tests=load('review_controls',repo/'tests/image-generation.py')
tests.publisher=module
names=[
 'test_named_tree_leaf_substitution_cannot_publish_the_detached_old_tree',
 'test_created_object_pins_remain_live_and_nonwritable_across_cleanup_boundary_then_close',
 'test_failed_object_pin_allocation_retains_pending_output_instead_of_using_bare_inode_numbers',
 'test_failed_builder_root_observation_closes_its_actual_duplicate_descriptor',
]
result=unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(tests.ImageGeneration(name) for name in names))
print(json.dumps({'label':label,'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'skips':len(result.skipped),'source':str(source),'scope':'ordinary exact unpublished/current production-body replay; no root trust success'}))
if result.testsRun!=4 or result.errors or result.skipped:
    raise SystemExit(2)
raise SystemExit(0 if (len(result.failures)==4 if label=='before' else result.wasSuccessful()) else 1)
