import pathlib,types,importlib.util,sys,unittest,json,hashlib,os
root=pathlib.Path('/workspace/scratch/8c7f57c41726/darling')
label=sys.argv[1]
source=pathlib.Path('/workspace/scratch/4f20db6481f9/image-generation-root-review/publisher-before-review.py') if label=='intermediate' else root/'tools/install/publish-image-generation.py'
assert min(os.getresuid())>0 and min(os.getresgid())>0
body=source.read_bytes();module=types.ModuleType('constructor_review_'+label);module.__file__=str(root/'tools/install/publish-image-generation.py');sys.modules[module.__name__]=module;exec(compile(body,str(source),'exec'),module.__dict__)
spec=importlib.util.spec_from_file_location('constructor_review_tests',root/'tests/image-generation.py');tests=importlib.util.module_from_spec(spec);spec.loader.exec_module(tests);tests.publisher=module
result=unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([tests.ImageGeneration('test_failed_builder_root_observation_closes_its_actual_duplicate_descriptor')]))
print(json.dumps({'source_label':label,'source_sha256':hashlib.sha256(body).hexdigest(),'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'skips':len(result.skipped),'native_root_qualified':False}))
assert result.testsRun==1 and not result.errors and not result.skipped
raise SystemExit(0 if (len(result.failures)==1 if label=='intermediate' else result.wasSuccessful()) else 1)
