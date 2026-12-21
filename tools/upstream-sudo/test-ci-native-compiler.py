import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('native_compiler', Path(__file__).with_name('ci-native-compiler.py'))
api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(api)


class NativeCompilerTests(unittest.TestCase):
    def test_real_split_compilation_and_link(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            a, b, out = (root / name for name in ('a.cpp', 'b.cpp', 'test'))
            a.write_text('int number(); int main(){return number() != 7;}\n')
            b.write_text('int number(){return VALUE;}\n')
            args = ['-g', '-O1', '-Wall', '-Werror', '-std=c++17', '-DVALUE=7', str(a), str(b), '-pthread', '-o', str(out)]
            self.assertEqual(api.split_compile('/usr/bin/c++', args, root, []), 0)
            self.assertEqual(subprocess.call([str(out)]), 0)
            self.assertEqual(sorted(p.name for p in root.iterdir()), ['a.cpp', 'b.cpp', 'test'])

    def test_split_preserves_compile_flags_and_link_order(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = ['-g', '-O1', '-isystem', str(root), '-DKEY=2', str(root/'a.cpp'),
                    str(root/'x.o'), str(root/'b.cpp'), '-Wl,--wrap=close,--wrap=open', '-lcrypto', '-o', str(root/'test')]
            with patch.object(api.subprocess, 'call', return_value=0) as run:
                self.assertEqual(api.split_compile('/usr/bin/c++', args, root, ['cache']), 0)
                first, second, link = [call.args[0] for call in run.call_args_list]
                self.assertEqual(first[:2], ['cache', '/usr/bin/c++'])
                self.assertIn('-DKEY=2', first)
                self.assertNotIn('-lcrypto', first)
                self.assertEqual(first[first.index('-c')+1], str(root/'a.cpp'))
                self.assertEqual(second[second.index('-c')+1], str(root/'b.cpp'))
                self.assertEqual(link[1:6], args[:5])
                self.assertEqual(link[7], str(root/'x.o'))
                self.assertEqual(link[-4:], args[-4:])

    def test_unknown_driver_mode_falls_back(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for flag in ('-flto', '-shared', '-Xlinker', '@response'):
                args = [flag, str(root/'a.cpp'), '-o', str(root/'test')]
                with patch.object(api.subprocess, 'call', return_value=8) as run:
                    self.assertEqual(api.split_compile('/usr/bin/c++', args, root, ['cache']), 8)
                    self.assertEqual(run.call_args.args[0], ['/usr/bin/c++', *args])


if __name__ == '__main__':
    unittest.main()
