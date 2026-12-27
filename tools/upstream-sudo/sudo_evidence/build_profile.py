"""Read the CLI configuration without exposing cache paths or changing the build."""

from pathlib import Path
import sys


class BuildProfile:
    def __init__(self, cache):
        self.entries = cache.read_bytes().splitlines()

    def value(self, name, kind):
        prefix = name + b":"
        key = prefix + kind + b"="
        matches = [line for line in self.entries if line.startswith(prefix)]
        if len(matches) == 1 and matches[0].startswith(key):
            return matches[0][len(key):]
        return None

    def stat_route(self):
        # Managed stat also enables held descriptor metadata in XNU.
        managed = self.value(b"DARLING_MANAGED_PATH_STAT", b"BOOL")
        if managed == b"ON":
            return "managed stat"
        if managed == b"OFF" and self.value(b"DARLING_HELD_PATH_METADATA", b"BOOL") == b"ON":
            return "held descriptor metadata"
        return None


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(64)
    cache = Path(sys.argv[1])
    if cache.is_symlink() or not cache.is_file() or not BuildProfile(cache).stat_route():
        raise SystemExit("The CLI build must already support guest ownership lookup before server relinking.")
