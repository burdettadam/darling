"""Source inputs for the stage-core-support rule in Debian install fixtures."""
from pathlib import Path
import shutil


CORE_SUPPORT = ('tools/shutdown-user.sh', 'tools/debian/finalize-guest-metadata.py',
                'cmake/guest-metadata-payloads.py')


def copy_core_support(source, destination):
    for name in CORE_SUPPORT:
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)


def check_core_support(case, source, staged):
    for name in CORE_SUPPORT:
        target = staged / Path(name).name
        case.assertEqual(target.read_bytes(), (source / name).read_bytes())
        case.assertEqual(target.stat().st_mode & 0o7777, 0o755 if name.endswith('.sh') else 0o644)
