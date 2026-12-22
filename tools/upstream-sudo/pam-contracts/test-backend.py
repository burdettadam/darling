"""Host-only OpenDirectory adapter control with no guest qualification."""
import os
from pathlib import Path
import subprocess
import tempfile

with tempfile.TemporaryDirectory() as tmp:
    program = Path(tmp) / 'account-control'
    subprocess.run([os.environ.get('CC_FOR_BUILD', 'cc'), '-std=c11', '-Wall', '-Wextra',
                    '-Werror', '-pthread', str(Path(__file__).with_name('account-backend-control.c')),
                    '-o', str(program)], check=True)
    subprocess.run([str(program)], check=True, timeout=5)
