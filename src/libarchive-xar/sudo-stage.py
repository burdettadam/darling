"""Build and compare a non-privileged transport fixture from the isolated sudo stage."""
import hashlib
import json
import os
import plistlib
import shutil
import stat
import subprocess
import sys
from pathlib import Path

IDENTIFIER = "org.darling.test.xarsudostage"


def inventory(root):
    result = {}
    for path in sorted(root.rglob('*')):
        name = path.relative_to(root).as_posix()
        mode = path.lstat().st_mode
        if stat.S_ISLNK(mode):
            result[name] = ('link', os.readlink(path))
        elif stat.S_ISDIR(mode):
            result[name] = ('dir',)
        elif stat.S_ISREG(mode):
            result[name] = ('file', stat.S_IMODE(mode), hashlib.sha256(path.read_bytes()).hexdigest())
        else:
            raise ValueError(f"Unexpected file type: {name}")
    return result


def check_images(root, files):
    manifest = json.loads((root / 'sudo-build/signing-manifest.json').read_text())
    images = {image['path']: image['sha256'] for image in manifest['images']}
    if 'opt/sudo-upstream/bin/sudo' not in images:
        raise ValueError('Missing staged sudo image')
    for name, digest in images.items():
        if files[name][0] != 'file' or files[name][2] != digest:
            raise ValueError(f"Staged Mach-O mismatch: {name}")
    return len(images)


def build(root):
    source = root / 'sudo-stage'
    tree = root / 'transport'
    # Break hard links for the odc fixture. Retain symlinks as link records.
    shutil.copytree(source, tree, symlinks=True)
    for path in tree.rglob('*'):
        mode = path.lstat().st_mode
        if stat.S_ISREG(mode):
            path.chmod(mode & 0o777)
    files = inventory(tree)
    check_images(root, files)
    package = root / 'package'
    package.mkdir()
    subprocess.run(['bsdtar', '--format', 'odc', '-czf', package / 'Payload',
                    '-C', tree, '.'], check=True)
    size = sum(p.lstat().st_size for p in tree.rglob('*'))
    (package / 'PackageInfo').write_text(
        f'<pkg-info format-version="2" identifier="{IDENTIFIER}" version="1.0" '
        f'install-location="/" auth="root"><payload installKBytes="{(size+1023)//1024}" '
        f'numberOfFiles="{len(files)}"/></pkg-info>')
    subprocess.run(['bsdtar', '--format', 'xar', '--options', 'xar:compression=gzip',
                    '-cf', root / 'sudo-stage.pkg', '-C', package, 'PackageInfo', 'Payload'], check=True)


def verify(root):
    expected = inventory(root / 'transport')
    actual = inventory(root / 'installed-stage')
    differences = sorted(k for k in expected.keys() | actual.keys() if expected.get(k) != actual.get(k))
    if differences:
        raise ValueError(f"Installed paths, file modes, contents or link targets differ: {differences[:12]}")
    count = check_images(root, actual)
    receipt = plistlib.loads((root / 'sudo-stage.plist').read_bytes())
    if (receipt.get('PackageIdentifier'), receipt.get('PackageVersion'), receipt.get('PackageFileName')) != (
            IDENTIFIER, '1.0', 'sudo-stage.pkg'):
        raise ValueError('Unexpected sudo stage receipt')
    print(f'PASS: {len(actual)} stage entries, {count} signed images and guest receipt')


if __name__ == '__main__':
    {'build': build, 'verify': verify}[sys.argv[1]](Path(sys.argv[2]).resolve())
