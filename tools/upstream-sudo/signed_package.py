"""Compare the isolated sudo payload with its build's signing receipt."""


def verify_signed_images(package, images, digest):
    actual = {}
    for path in package.rglob('*'):
        if path.is_symlink() or not path.is_file():
            continue
        with path.open('rb') as stream:
            if stream.read(4) == b'\xcf\xfa\xed\xfe':
                actual['opt/sudo-upstream/' + path.relative_to(package).as_posix()] = digest(path)
    if (len(images) != 13 or len(actual) != 13 or
            'opt/sudo-upstream/bin/sudo' not in actual or
            actual != {image['path']: image['sha256'] for image in images}):
        raise ValueError('isolated package differs from the signed sudo build')
    return len(actual)
