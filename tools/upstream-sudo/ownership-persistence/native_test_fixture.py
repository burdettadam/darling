"""Construct the inert lower tree for native Python controls only."""
import os
from pathlib import Path


def create_lower_fixture(root, payload):
    """Create the explicitly permissioned fixture in a fresh test directory."""
    root = Path(root)
    links = root / 'links'
    links.mkdir(parents=True)
    root.chmod(0o755)
    links.chmod(0o777)
    for path in (root / 'lower', links / 'source'):
        path.write_bytes(payload)
        path.chmod(0o666)
    os.link(links / 'source', links / 'alias')
