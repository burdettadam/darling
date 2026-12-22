#!/usr/bin/env python3
"""Generated-command reader controls; these files are not Mach-O archives."""
import importlib.util
from pathlib import Path
import shlex
import tempfile
import unittest


spec = importlib.util.spec_from_file_location(
    'built_archives', Path(__file__).with_name('qualify-built-archives.py'))
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


class GeneratedCommandControls(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='real-archive-command-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.directory = self.root / 'build directory'
        self.objects = self.directory / 'CMakeFiles/actual.dir'
        self.objects.mkdir(parents=True)
        self.first = self.file(self.objects / 'first.o')
        self.second = self.file(self.objects / 'nested/second.o')
        self.archive = self.file(self.directory / 'libactual.a')
        self.ar = self.file(self.root / 'retained ar')
        self.ranlib = self.file(self.root / 'retained ranlib')
        self.link = self.objects / 'link.txt'

    def file(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'fixture')
        return path

    def line(self, executable, *args):
        return shlex.join([str(executable), *map(str, args)])

    def put(self, *lines):
        self.link.write_text('\n'.join(lines) + '\n')

    def read(self):
        return gate.link_objects(self.directory, 'actual', self.ar, self.ranlib)

    def ar_line(self, *objects):
        return self.line(self.ar, 'qc', self.archive.name, *objects)

    def ranlib_line(self):
        return self.line(self.ranlib, self.archive.name)

    def test_order_and_quoted_paths(self):
        self.put(self.ar_line(self.second, self.first), self.ranlib_line())
        archive, objects = self.read()
        self.assertEqual(archive, self.archive)
        self.assertEqual(objects, [self.second, self.first])

    def test_chunked_command_and_response_file(self):
        response = self.objects / 'objects list.rsp'
        response.write_text(shlex.quote(str(self.second)))
        self.put(self.ar_line(self.first), self.ar_line('@' + str(response)), self.ranlib_line())
        self.assertEqual(self.read()[1], [self.first, self.second])

    def test_same_member_basename_keeps_both_objects(self):
        other = self.file(self.objects / 'nested/first.o')
        self.put(self.ar_line(self.first, other), self.ranlib_line())
        self.assertEqual(self.read()[1], [self.first, other])

    def test_outside_object_and_symlink_escape(self):
        external = self.file(self.root / 'outside.o')
        alias = self.objects / 'escape.o'
        alias.symlink_to(external)
        for path in (external, alias):
            with self.subTest(path=path):
                self.put(self.ar_line(path), self.ranlib_line())
                with self.assertRaises(ValueError):
                    self.read()

    def test_unknown_command_and_option(self):
        for line in (self.line(self.ranlib, 'qc', self.archive.name, self.first),
                     self.line(self.ar, '-x', self.archive.name, self.first)):
            with self.subTest(line=line):
                self.put(line, self.ranlib_line())
                with self.assertRaises(ValueError):
                    self.read()

    def test_nested_response_file_and_wrong_target(self):
        response = self.objects / 'nested.rsp'
        response.write_text('@nested.rsp')
        wrong = self.file(self.directory / 'other.a')
        for line in (self.ar_line('@' + str(response)),
                     self.line(self.ar, 'qc', wrong, self.first)):
            with self.subTest(line=line):
                self.put(line, self.ranlib_line())
                with self.assertRaises(ValueError):
                    self.read()

    def test_requires_ranlib_after_complete_archive(self):
        for lines in ((self.ar_line(self.first),),
                      (self.ranlib_line(), self.ar_line(self.first)),
                      (self.ar_line(self.first), self.ranlib_line(), self.ar_line(self.second))):
            with self.subTest(lines=lines):
                self.put(*lines)
                with self.assertRaises(ValueError):
                    self.read()


if __name__ == '__main__':
    unittest.main()
