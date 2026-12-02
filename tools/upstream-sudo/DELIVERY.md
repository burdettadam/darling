# System-layout delivery preparation

The isolated `/opt/sudo-upstream` build remains the default. `SUDO_LAYOUT=system`
builds the same unchanged upstream source with `/usr/bin/sudo`,
`/usr/sbin/visudo`, `/etc/sudoers`, `/etc/sudo.conf`, `/var/run/sudo` and
`/var/db/sudo`. Use separate empty build and stage directories for this layout:

```sh
SUDO_LAYOUT=system \
BUILD_DIR="$SUDO_DARLING_EXPERIMENT/sudo-system-build" \
STAGE_DIR="$SUDO_DARLING_EXPERIMENT/sudo-system-stage" \
tools/upstream-sudo/build-and-stage.sh
```

All other explicit recipe inputs remain required. The additional
`build-configuration.json` binds the layout to the existing input receipt,
generated configuration and signed-image receipt. Source verification still
runs before and after the build. This command stages files only.

## Delivery checks

```sh
python3 tools/upstream-sudo/delivery.py inspect \
  --stage "$SUDO_DARLING_EXPERIMENT/sudo-system-stage" \
  --build "$SUDO_DARLING_EXPERIMENT/sudo-system-build" \
  --runtime-root "$DARLING_ROOT"
python3 tools/upstream-sudo/delivery.py rehearse-files \
  --stage "$SUDO_DARLING_EXPERIMENT/sudo-system-stage"
```

`inspect` emits a JSON receipt and returns nonzero when required delivery
inputs are absent. It checks normal paths and modes, every staged signed Mach-O
image, installed guest files from the input receipt, and the transitive load
commands of executables, plugins and PAM modules. Absolute guest symlinks are
resolved within their guest tree. Missing libraries, malformed metadata and
unresolved contextual load paths remain failures. This conservative inspector
requires every declared dylib dependency, including weak loads, to be present.
It records file bytes and modes; it does not establish guest ownership authority.

The default service is `/etc/pam.d/sudo`. Add `--pam-service NAME` for each
additional service actually configured by the build or policy. A separate
`sudo-i` service is not presumed. The inspector accepts simple OpenPAM entries
and records their module closure. Include/extended-control policies require an
explicit reviewed closure before they can pass this inspector. Service entries
and loadable modules alone do not prove authentication or session behavior.

Upstream `make install` does not provision a reviewed Darling PAM service.
The currently missing real service/account/session setup therefore keeps this
inspection incomplete. Do not install a success-only module or test service to
remove that gate. PAM runtime acceptance belongs to its independent contracts.

`rehearse-files` copies the stage into newly created temporary trees. It checks
exact bytes and modes, preservation of existing configuration and unrelated
state, and rollback for fresh and existing file trees. Rollback checks all
installed objects before restoring any object and refuses intervening edits.
The supplied installed runtime is never changed. These are host file-operation
checks, not an existing-prefix upgrade, guest restart or package-manager test.

## Remaining runtime acceptance

After independent credentials, ownership, set-ID and real PAM gates pass, the
root integration runner must install this signed stage into its stopped,
disposable guest runtime and repeat direct policy/PAM/command contracts through
`/usr/bin/sudo`. It must record the original shim, configuration and state before
installation, preserve user configuration across upgrade, test fresh and reused
prefixes, check state after shutdown/restart, restore the original installation,
and verify bounded shutdown with no surviving processes. Do not edit a running
prefix through the host or count isolated-path tests as normal-path acceptance.
Native Debian/RPM packaging and its upgrade/remove behavior also remain gates;
this preparation does not change the installed Darling packages.

Both JSON formats deliberately report `guest_execution: false` and
`replacement_qualified: false`. A successful stage or file rehearsal cannot
qualify sudo replacement.

## Provenance and tests

Path configuration follows the pinned upstream
[sudo installation options](https://github.com/sudo-project/sudo/blob/d1b48c651cec19fe37d1f0d3299d2283fb0f88e4/INSTALL.md).
The image inspector reads public Mach-O header/load-command fields; it performs
no instruction-level inspection. Implementation and fixtures were written for
this recipe without copied third-party implementation or restricted sources.

`python3 tools/upstream-sudo/tests/delivery.py` runs 11 host tests covering both
configure layouts, immutable build/signing inputs, dependency and service
omissions, guest absolute symlinks, mode checks, malformed images, preservation
and rollback. Their synthetic images and PAM files are test data only.
