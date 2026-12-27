"""Exercise runtime selection without a VM, mounts or supervisor."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guest


class RuntimeSelection(unittest.TestCase):
    def test_same_loader_different_kernel(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            contract = guest.f.contract
            for name in (contract.MLDR, 'bin/mldr', contract.KERNEL_LIBRARY):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_bytes(b'loader')
            loader = contract.reference(b'loader')['sha256']
            kernel = contract.reference(b'diagnostic')['sha256']
            library = root / contract.KERNEL_LIBRARY
            library.write_bytes(b'ordinary')
            with self.assertRaisesRegex(ValueError, 'libsystem_kernel'):
                guest.check_runtime(root, loader, kernel)
            library.write_bytes(b'diagnostic')
            path, ref = guest.check_runtime(root, loader, kernel)
            self.assertEqual((path, ref['sha256']), (root / contract.MLDR, loader))
            (root / 'bin/mldr').write_bytes(b'other')
            with self.assertRaisesRegex(ValueError, 'loader copies'):
                guest.check_runtime(root, loader, kernel)


if __name__ == '__main__':
    unittest.main()
