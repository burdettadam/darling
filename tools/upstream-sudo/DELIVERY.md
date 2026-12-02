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
runs before and after the build. For the system layout it also binds
`pam-policy.json`, which records the [production PAM policy](PRODUCTION-PAM.md)
and the services selected by the generated configuration. This command stages
files only.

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

Dependency inspection accepts a thin x86_64 image or selects exactly one x86_64
slice from a universal image. Both byte orders and 32/64-bit fat architecture
tables are supported, with a 128-entry inspection bound. Truncated tables,
out-of-file or overlapping slices, invalid alignment, ambiguous/missing x86_64
slices and disagreement between a selected slice and its architecture record
fail inspection. Load commands remain bounded by the selected slice. Receipts
hash the complete image, including unselected slices; this is metadata inspection
and does not establish that an image can load or execute in the guest.
It records file bytes and modes; it does not establish guest ownership authority.

The build-selected service is `/etc/pam.d/sudo`; `sudo-i` is also staged and
required only when generated `HAVE_PAM_LOGIN` enables it. Add `--pam-service NAME`
for additional services configured by administrator policy. The inspector
always checks the build-selected services and accepts simple OpenPAM entries
and records their module closure. Include/extended-control policies require an
explicit reviewed closure before they can pass this inspector. Service entries
and loadable modules alone do not prove authentication or session behavior.

After upstream `make install`, the recipe stages Darling's production policy
using real OpenDirectory auth/account and utmpx session modules. The inspector
binds it to its source and build receipt; an installed-runtime or disposable
fixture service cannot substitute for the staged policy. Production account
and session behavior remains subject to the independent real PAM and sudo
contracts. Nonterminal accounting is outside this profile's session scope.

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

## Stopped-runtime transaction API

`delivery-transaction.py` supplies `prepare`, `apply` and `restore` operations
for the root runner. It does not launch or shut down a guest. Before every
operation it reuses `runtime-stopped.py`; the root runner remains the sole owner
of this disposable installation. The CLI is limited to the public fork's
standard hosted-runner paths and requires host root for file ownership. It
never changes host account credentials or the ownership/lifecycle backend.

`prepare` and `apply` require the exact candidate/run acceptance ledger's sealed
prerequisites to pass. Every existing gate is required except the delivery
runtime gate being established and the later package-manager lifecycle gate,
which depends on this installation and would otherwise create a cycle.
This includes credential/fork/exec, persistent
ownership, direct and active policy, real PAM, commands and prefix lifecycle.
The normal manifest verifier rechecks actual clean source/gitlinks and installed
runtime bytes immediately before preparation and application. It runs as the
original unprivileged runner user, without broadening Git's ownership trust.
Preparation and application each inspect the canonical
`$work/sudo-system-stage` against `$work/sudo-system-build` and the stopped
runtime. The complete fresh result must equal `logs/delivery-inventory.json`
from the validated system-phase seal, including staged files and modes,
configuration/signing/input digests, source cohort, runtime dependency images
and PAM profiles. A different but internally consistent build is not qualified
by an earlier inventory. Alternate build/stage directories and aliases are
rejected. The journal records the sealed inventory digest, and application
requires that same digest again before any file changes. The phase evidence is
rechecked around inspection, so a concurrent inventory/seal change is rejected.
Missing real PAM and milestone 1 runtime results prevent this transaction from
applying; a complete production policy inventory alone does not remove them.

The interface is:

```sh
python3 tools/upstream-sudo/delivery-transaction.py prepare \
  --work "$work" --transaction "$work/normal-path-transaction" \
  --source-sha "$GITHUB_SHA" --run-id "$GITHUB_RUN_ID:$GITHUB_RUN_ATTEMPT" \
  --stage "$work/sudo-system-stage" --build "$work/sudo-system-build"

python3 tools/upstream-sudo/delivery-transaction.py apply \
  --work "$work" --transaction "$work/normal-path-transaction" \
  --source-sha "$GITHUB_SHA" --run-id "$GITHUB_RUN_ID:$GITHUB_RUN_ATTEMPT"

python3 tools/upstream-sudo/delivery-transaction.py restore \
  --work "$work" --transaction "$work/normal-path-transaction" \
  --source-sha "$GITHUB_SHA" --run-id "$GITHUB_RUN_ID:$GITHUB_RUN_ATTEMPT"
```

The runner invokes these with host `sudo -n`, explicitly preserving only the
required `GITHUB_ACTIONS`, `RUNNER_ENVIRONMENT`, `GITHUB_REPOSITORY`,
`RUNNER_TEMP`, `DARLING_SRC`, `SUDO_SRC`, `DARLING_PREFIX` and `INPUT_MANIFEST`
environment values. Host sudo supplies `SUDO_UID` and `SUDO_GID` for the
unprivileged manifest check. The native paths default to the existing
`/usr/libexec/darling` runtime and `/usr/bin/darling` launcher. The CLI accepts
no override to bypass prerequisite checks. The ordinary guest must still start
as the original unprivileged runner user.

Preparation records native object identity, bytes, owner/group, modes,
modification times and an extended-attribute digest. Existing configuration
under `/etc` is preserved, including symlinked `/etc -> /private/etc` layouts.
Application moves original file objects into a private backup on the same
filesystem before installing exact staged bytes. Moving the original object
preserves its inode, hardlink relationships and extended attributes for restore;
cross-filesystem backup is refused. New payload ownership is native `0:0`, with
staged modes applied after ownership changes. Guest-visible ownership remains
a runtime assertion, not a claim derived from native metadata.

Restoration does not require the qualification ledger or build/inventory inputs
to remain valid: a failed test or missing build receipt must still be
recoverable. A prepared transaction rejected by a later input recheck has made
no file changes and restores as an explicit successful no-op. For an applying
or installed transaction, restoration verifies the whole affected file set
before restoring anything, preserves intervening edits, and can restore an
original after an interrupted payload copy. Existing configurations are never
replaced.
New runtime-created state is retained; nonempty new directories are recorded
instead of recursively deleted. Access/change timestamps affected by inspection
or rename are not claimed to be unchanged. The JSON journal distinguishes
prepared, applying, installed and restored states and records retained state.

## Reusing runtime contracts at normal paths

The `delivery-runtime` CMake project reuses the same eleven policy, seven command
and one PAM lifecycle tests. It fixes sudo to `/usr/bin/sudo`, visudo to
`/usr/sbin/visudo`, and active policy to `/etc/sudoers`; isolated-path overrides
are rejected. Full account-matrix and real session-accounting PAM flags are
required (`PAM_FIXTURE_ACCOUNTS=ON`, `PAM_UTMPX_SESSION=ON`) when composing the
corresponding PAM fixture component. The existing signed fixtures, reviewed PAM service and disposable
guest account/password files must already be provisioned by their owning
runner. No fake authentication service or host credentials are introduced.

```sh
cmake -S tools/upstream-sudo/delivery-runtime -B "$work/delivery-fresh-ctest" \
  -DDELIVERY_SCENARIO=fresh \
  -DGUEST_RUNNER="$recipe/contracts/run-contract.sh;$DARLING_LAUNCHER" \
  -DGUEST_REAL_UID="$guest_uid" -DGUEST_REAL_GID="$guest_gid" \
  -DCOMMAND_CONTRACT_GUEST_BINARY=/opt/darling-command-contracts/command-contract \
  -DCOMMAND_PROBE_GUEST_BINARY=/opt/darling-command-contracts/command-probe \
  -DPAM_GUEST_BINARY=/opt/darling-pam-contracts/pam-contract \
  -DPAM_SERVICE="$reviewed_pam_service" \
  -DPAM_FIXTURE_USER="$disposable_guest_user" \
  -DPAM_CORRECT_PASSWORD_FILE="$correct_guest_file" \
  -DPAM_WRONG_PASSWORD_FILE="$wrong_guest_file"
```

The root runner must execute this suite serially in actual `fresh`, `existing` and
`restarted` prefixes, with separate build/results directories and the existing
bounded guest runner. Merely setting the scenario flag establishes no lifecycle
result. The caller must preserve and compare its guest-created state and
metadata across shutdown/restart, retain both guest and launcher statuses, stop
and check for survivors before restoration, then verify the restored original
installation. The PAM test calls real PAM independently; authenticated sudo
command execution and locked/unknown accounts remain separate required tests.

Actual runtime execution needs a dedicated phase in the root acceptance
orchestrator. The current `system` phase seals its absent future
`delivery-runtime` outputs; adding those files later without a new phase would
correctly invalidate that seal. This patch does not change the phase map, run
the transaction, or manufacture lifecycle/rollback JUnit results.

## Native package-manager integration seam

The transaction proves file replacement mechanics once run; it does not prove
Debian/RPM package ownership, dependency declarations, maintainer scripts or
upgrade/remove behavior. `src/tools/CMakeLists.txt` currently places the shim in
the `cli` install component, which Debian and RPM map to `darling-cli`. That
component already sits above the system/PAM framework dependencies. The
[qualified package producer](PACKAGE-PRODUCER.md) now supplies an explicit
`DARLING_SUDO_PROVIDER=qualified-stage` choice in that actual install graph.
The shim remains the default; only a fully checked prerequisite run can select
the system stage as the sole producer. Existing Debian/RPM recipes carry this
choice and bind package modes/configuration metadata. They introduce no overlay
package and do not qualify package-manager behavior by themselves.

Use the existing package build and installation workflow on the same public
disposable runner. Inspect the actual candidate archives (`dpkg-deb --contents`,
`--field`, `--fsys-tarfile`, or corresponding RPM queries), compare the packaged
sudo/plugin bytes and modes with the signed system-stage receipt, and verify
configuration-file declarations and the selected PAM/library dependency closure.
Then test a real package-manager fresh install, upgrade from the recorded shim
package, retained configuration/state, and rollback to that exact old package.
Archive inspection and the transaction rehearsal must stay distinct from those
actual package-manager runs. Existing-prefix migration rules remain owned by
milestone 1; this helper supplies no substitute metadata migration.

## Provenance and tests

Path configuration follows the pinned upstream
[sudo installation options](https://github.com/sudo-project/sudo/blob/d1b48c651cec19fe37d1f0d3299d2283fb0f88e4/INSTALL.md).
The image inspector reads public Mach-O header/load-command fields, including
the universal structures documented in LLVM's public
[MachO.h](https://github.com/llvm/llvm-project/blob/main/llvm/include/llvm/BinaryFormat/MachO.h);
it performs no instruction-level inspection. Implementation and fixtures were written for
this recipe without copied third-party implementation or restricted sources.

`python3 tools/upstream-sudo/tests/delivery.py` runs 19 host tests covering both
configure layouts, immutable build/signing inputs, dependency and service
omissions, guest absolute symlinks, mode checks, thin/universal image bounds,
complete-file hash binding, malformed images, preservation
and rollback. Their synthetic images and PAM files are test data only.

The registered `upstream_sudo_delivery_transaction` runs 22 additional host and
CTest-discovery controls, including original inode/hardlink/xattr restoration,
interrupted installation, preservation after edits, and all 19 reused normal-path
cases for each scenario. Inventory controls reject coherently rewritten signed
images/configuration, changed unsigned policy, alternate inputs, changed sealed
inventory and runtime-dependency drift after preparation; restoration remains
available after those failures. These controls never execute the synthetic
guest runner and do not supply runtime or package-manager acceptance evidence.
