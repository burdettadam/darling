import importlib.util,pathlib,sys,unittest
p=pathlib.Path(sys.argv[1]);s=importlib.util.spec_from_file_location("fixed_native_controls",p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
if sys.argv[2]!="current":m.RETIREMENT_MODULE=pathlib.Path(sys.argv[2])
suite=unittest.TestSuite([m.Controls("test_actual_cli_retires_when_its_ordinary_parent_dies")]) if sys.argv[3]=="one" else unittest.defaultTestLoader.loadTestsFromTestCase(m.Controls)
r=unittest.TextTestRunner(verbosity=2).run(suite)
raise SystemExit(0 if r.wasSuccessful() else 1)
