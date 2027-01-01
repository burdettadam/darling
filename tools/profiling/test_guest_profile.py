# SPDX-License-Identifier: GPL-3.0-or-later
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("guest_profile", Path(__file__).with_name("guest-profile.py"))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class GuestProfileTest(unittest.TestCase):
    def test_parse_requires_identity_and_complete_metrics(self):
        data = ("reader rust\nfresh prefix 1.25 s\n" + "a" * 64 + "  /proc/22/exe\n"
                "VmHWM:\t345 kB\n/usr/bin/true 1.000 ms\n/usr/bin/false 2.000 ms\n"
                "PASS\nmldr-complete\n")
        result = module.parse(data, "rust", 1)
        self.assertEqual(result["spawn_ms"]["/usr/bin/false"], [2])
        for bad in (data.replace("reader rust", "reader c"), data.replace("mldr-complete", ""),
                    data.replace("/usr/bin/true 1.000 ms", ""), data.replace("2.000", "0.000")):
            with self.assertRaises(ValueError):
                module.parse(bad, "rust", 1)


if __name__ == "__main__":
    unittest.main()
