#!/usr/bin/env python3
"""Use Darling's repositories for unset sibling submodules in a fresh checkout.

Run from the repository root, before `git submodule update --init --recursive`.
Forks need not mirror every dependency. An explicit URL in .gitmodules, or a
previously configured submodule URL, still selects a contributor's component
fork. This does not change origin, .gitmodules, or the recorded commit IDs.

Git documents relative URL resolution and local overrides at:
https://git-scm.com/docs/git-submodule#Documentation/git-submodule.txt-init
"""
import re
import subprocess


def configure():
    result = subprocess.run(
        ['git', 'config', '--null', '--file', '.gitmodules', '--get-regexp',
         r'^submodule\..*\.url$'], text=True, stdout=subprocess.PIPE)
    if result.returncode == 1:  # No submodule URLs.
        return
    result.check_returncode()
    for entry in result.stdout.split('\0'):
        if not entry:
            continue
        key, url = entry.split('\n', 1)
        # Only sibling repositories use Darling's upstream organization.
        # Other relative forms and absolute URLs retain Git's usual behavior.
        if not re.fullmatch(r'\.\./[^/]+', url):
            continue
        existing = subprocess.run(['git', 'config', '--get', key],
                                  stdout=subprocess.DEVNULL)
        if existing.returncode == 1:
            subprocess.run(['git', 'config', '--local', key,
                            'https://github.com/darlinghq/' + url[3:]], check=True)
        else:
            existing.check_returncode()


if __name__ == '__main__':
    configure()
