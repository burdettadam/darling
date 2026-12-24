"""Read-only tests of the disposable probe selector. No mount privileges needed."""

from pathlib import Path
import runpy
import unittest


selector = runpy.run_path(str(Path(__file__).with_name('subordinate_ids.py')))
choose_base = selector['choose_base']
PASSWD = b'root:x:0:0:root:/root:/bin/bash\n'
GROUP = b'root:x:0:\n'


class SubordinateIDs(unittest.TestCase):
    def test_disjoint_and_adjacent_ranges(self):
        self.assertEqual(choose_base(b'# test\n\nuser:134464:65536\n',
                                     b'user:265536:1\n', PASSWD, GROUP), 200000)

    def test_both_subordinate_tables_and_overlapping_allocations(self):
        self.assertEqual(choose_base(b'user:265535:2\nother:200000:1\n',
                                     b'root:331072:65536\n', PASSWD, GROUP), 396608)

    def test_uid_primary_gid_and_group(self):
        passwd = PASSWD + b'user:x:200000:265536:User:/home/user:/bin/sh\n'
        group = GROUP + b'other:x:396607:\n'
        self.assertEqual(choose_base(b'', b'', passwd, group), 396608)

    def test_malformed_ranges_even_after_a_gap(self):
        for row in (b'bad', b':1:5', b'u:0:0', b'u:-1:2', b'u:1:2:3',
                    b'u:1:4294967295', b'u:4294967295:1', b'u:1:+1'):
            with self.subTest(row=row), self.assertRaises(ValueError):
                choose_base(b'u:1000000:1\n' + row, b'', PASSWD, GROUP)

    def test_unusable_account_databases(self):
        for passwd, group in ((b'', GROUP), (PASSWD, b''), (b'bad', GROUP),
                              (PASSWD, b'group:x:4294967295:'),
                              (b'root:x:0:bad:root:/root:/bin/sh', GROUP)):
            with self.subTest(passwd=passwd, group=group), self.assertRaises(ValueError):
                choose_base(b'', b'', passwd, group)

    def test_exhaustion(self):
        with self.assertRaises(ValueError):
            choose_base(b'', b'user:0:2000000000', PASSWD, GROUP)


if __name__ == '__main__':
    unittest.main()
