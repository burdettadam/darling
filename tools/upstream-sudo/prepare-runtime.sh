#!/usr/bin/env bash
# Prepare the pinned CLI/development runtime on a fresh Ubuntu 26.04 VM.
# This script installs packages normally; it does not start a Darling guest.
# Reuses the proven package route from burdettadam/darling run 46125803711.
set -euo pipefail

if [[ $# != 1 ]]; then
    printf 'Usage: %s EMPTY_WORK_DIRECTORY\n' "$0" >&2
    exit 2
fi

for tool in gh python3 dpkg-deb dpkg-query sha256sum sudo apt-get unzip stat ldd; do
    command -v "$tool" >/dev/null || { printf 'Missing host tool: %s\n' "$tool" >&2; exit 1; }
done
[[ $(uname -m) == x86_64 ]] || { printf 'An x86_64 host is required.\n' >&2; exit 1; }
[[ $EUID != 0 ]] || { printf 'Run as the ordinary VM user with sudo available.\n' >&2; exit 1; }
python3 - <<'PY_PLATFORM'
import platform
release = platform.freedesktop_os_release()
if (release.get('ID'), release.get('VERSION_ID')) != ('ubuntu', '26.04'):
    raise SystemExit('This pinned package preparation was qualified on Ubuntu 26.04.')
PY_PLATFORM

launcher=/usr/bin/darling
server=/usr/bin/darlingserver
darling_root=/usr/libexec/darling
for path in "$launcher" "$server" "$darling_root"; do
    [[ ! -e $path && ! -L $path ]] || { printf 'Refusing an existing Darling installation: %s\n' "$path" >&2; exit 1; }
done
python3 - <<'PY_EXISTING'
import subprocess
result = subprocess.run(['dpkg-query', '-W', '-f=${binary:Package}\t${db:Status-Status}\n',
                         'darling*'], text=True, capture_output=True)
if result.returncode not in (0, 1):
    raise SystemExit(result.stderr)
installed = [line for line in result.stdout.splitlines() if line.endswith('\tinstalled')]
if installed:
    raise SystemExit('Refusing installed Darling packages: ' + ', '.join(installed))
PY_EXISTING

work=$1
mkdir -p "$work"
work=$(cd "$work" && pwd -P)
python3 - "$work" <<'PY_EMPTY'
from pathlib import Path
import sys
if any(Path(sys.argv[1]).iterdir()):
    raise SystemExit('The preparation work directory must be empty.')
PY_EMPTY
mkdir "$work/debs"

artifact_sha256=310f92fe7e942265475680123dc8ab890ccace6acfabd30844ed10a9071c9c35
if [[ -n ${DARLING_DEBS_ARCHIVE:-} ]]; then
    cp -- "$DARLING_DEBS_ARCHIVE" "$work/runtime.zip"
else
    # GH_TOKEN belongs only in this preparation step. Do not pass it to guest tests.
    if ! gh api repos/darlinghq/darling/actions/artifacts/15065757973/zip >"$work/runtime.zip"; then
        printf '%s\n' \
            'Could not download pinned upstream artifact 15065757973.' \
            'The endpoint requires authorized Actions read access to darlinghq/darling.' \
            'The fork github.token succeeded in prior run 46125803711; check the reported HTTP error.' \
            'Alternatively, set DARLING_DEBS_ARCHIVE to an authorized download of this same ZIP.' >&2
        exit 1
    fi
fi
printf '%s  %s\n' "$artifact_sha256" "$work/runtime.zip" | sha256sum --check --strict
unzip -q "$work/runtime.zip" -d "$work/debs"

# Select the CLI/development package roots and their Darling dependency closure.
# Native Ubuntu dependency versions remain the package manager's responsibility.
python3 - "$work" <<'PY_PACKAGES'
import email.parser
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

work = Path(sys.argv[1])
version = '0.1.20261125~resolute-1'
available = {}
for path in sorted((work / 'debs').rglob('*.deb')):
    fields = email.parser.Parser().parsestr(subprocess.check_output(
        ['dpkg-deb', '--field', str(path)], text=True))
    if fields['Architecture'] not in ('all', 'amd64'):
        continue
    name = fields['Package']
    if name in available or fields['Version'] != version:
        raise SystemExit(f'Unexpected duplicate or package version: {name}')
    available[name] = path, fields

pending = ['darling-core-native', 'darling-core', 'darling-system',
           'darling-cli', 'darling-cli-devenv']
selected = set()
while pending:
    name = pending.pop()
    if name in selected:
        continue
    if name not in available:
        raise SystemExit(f'Pinned artifact is missing required package {name}')
    selected.add(name)
    _, fields = available[name]
    for group in (fields.get('Depends', '') + ',' + fields.get('Pre-Depends', '')).split(','):
        for alternative in group.split('|'):
            match = re.match(r'\s*([a-z0-9][a-z0-9+.-]*)', alternative)
            if match and match[1].startswith('darling'):
                pending.append(match[1])

manifest = []
with (work / 'packages.list').open('wb') as output:
    for name in sorted(selected):
        path, fields = available[name]
        output.write(os.fsencode(path.resolve()) + b'\0')
        manifest.append({'package': name, 'version': fields['Version'],
                         'architecture': fields['Architecture'],
                         'file': path.name,
                         'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
        print(f"Runtime: {name} {fields['Version']} {fields['Architecture']}")
(work / 'selected-packages.json').write_text(json.dumps(manifest, indent=2) + '\n')
PY_PACKAGES
[[ -s "$work/packages.list" ]]
mapfile -d '' -t packages <"$work/packages.list"

sudo -n env DEBIAN_FRONTEND=noninteractive apt-get update
sudo -n env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    xdg-user-dirs "${packages[@]}"
[[ $(stat -c '%u %g %a' "$launcher") == '0 0 4755' ]]

runtime_files=(
    "$launcher" "$server"
    "$darling_root/usr/libexec/darling/mldr"
    "$darling_root/usr/lib/dyld"
    "$darling_root/usr/lib/libSystem.B.dylib"
    "$darling_root/usr/lib/system/libsystem_c.dylib"
)
sha256sum "${runtime_files[@]}" >"$work/runtime.sha256"
ldd "$server" >"$work/darlingserver-dependencies.log"
if grep -q 'not found' "$work/darlingserver-dependencies.log"; then
    cat "$work/darlingserver-dependencies.log" >&2
    exit 1
fi
python3 - "$work" <<'PY_RECEIPT'
import json
from pathlib import Path
import subprocess
import sys
work = Path(sys.argv[1])
for package in json.loads((work / 'selected-packages.json').read_text()):
    installed = subprocess.check_output(
        ['dpkg-query', '-W', '-f=${Version}', package['package']], text=True)
    if installed != package['version']:
        raise SystemExit(f"Installed package version differs: {package['package']}")
receipt = {
    'darling_commit': 'bfd3cae463fd45a4cfd1b164d438e68b73e35ab6',
    'upstream_run': 45704448943,
    'artifact_id': 15065757973,
    'artifact_sha256': '310f92fe7e942265475680123dc8ab890ccace6acfabd30844ed10a9071c9c35',
    'known_good_fork_run': 46125803711,
    'launcher': '/usr/bin/darling',
    'darling_root': '/usr/libexec/darling',
    'launcher_uid_gid_mode': '0 0 4755',
    'installation': 'normal apt installation of pinned CLI/development package closure',
    'guest_started': False,
}
(work / 'runtime-provenance.json').write_text(json.dumps(receipt, indent=2) + '\n')
PY_RECEIPT
cat >"$work/runtime.env" <<'ENV_RUNTIME'
export DARLING_LAUNCHER=/usr/bin/darling
export DARLING_RUNTIME_ROOT=/usr/libexec/darling
ENV_RUNTIME
printf 'Pinned Darling CLI/development runtime prepared; receipt: %s/runtime-provenance.json\n' "$work"
printf 'Core runtime hashes: %s/runtime.sha256\n' "$work"
printf 'The owner must start a fresh DPREFIX and verify guest startup/shutdown separately.\n'
