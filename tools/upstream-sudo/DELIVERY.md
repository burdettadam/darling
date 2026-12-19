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
generated configuration and signed-image receipt. Both layouts record the
staged `sudo.conf` path, mode and SHA-256. System delivery checks the fresh
stage against this record before rehearsal. Existing guest settings remain
untouched. Source verification runs before and after the build. For the
system layout the build receipt also binds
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

The system job adds `--package-runtime "$SUDO_DARLING_EXPERIMENT/sudo-system-runtime"` to
`inspect`. Use a fresh directory outside the stage, build and runtime roots.
The packager rechecks the two programs' linked dependencies against the
delivery inventory and checks the installed native loader against the build
inputs. It writes the loader and linked files under `runtime/`, then verifies
the Mach-O imports and writes `runtime-manifest.json` last. Universal files
retain their original bytes while the checker reads their x86_64 slice.
Use a separate invocation for stopped-prefix inspection. The job keeps
the output local and the manifest outside the system phase seal.

Packaging requires the installed `libexec/darling` directory and the matching
`share/darling/guest-metadata/core.json` under the same prefix. Alongside the
runtime tree, `installed-records.json` carries the checked libSystem and
configuration parent declarations, plus references to the runtime manifest
and an inert copy of the staged `etc/sudo.conf` at `examples/sudo.conf`.
The same checks used by the returning test require the pinned example bytes.
No owner is inferred from the copy. The default package excludes both programs,
sudoers policy and dynamically loaded plugins. It does not select a guest
filesystem, authorize a launch or qualify the replacement. The managed VM
still requires its own source-bound core and pinned example.

For a disposable Linux VM, add `--vm-build "$SUDO_DARLING_EXPERIMENT/darling-build"`
to the same `inspect --package-runtime` command. Use the trusted build tree
that produced the installed CLI. This optional mode needs `patchelf` and
uses the managed VM packager to inspect the native build with `ldd` and set
the interpreter and RPATH on a private loader copy. The VM provider must
supply the libraries from `native-runtime.json` under `/opt/composefs-runtime`.

The two signed stage programs are copied byte for byte under `images/usr/`
as mode 0444 data outside the runtime. `vm-inputs.json` records their hashes,
the three loader stages and the references to the native libraries, installed
records and runtime manifest. Check the final `runtime-manifest.json` before
using any output. The inputs confer no guest admission, installation authority
or permission to activate privileges.

Before building a system stage, inspect the commands that start the
existing guest prefix with the following host-only check.

```sh
python3 -I -B tools/upstream-sudo/delivery.py inspect-startup \
  --runtime-root "$DARLING_ROOT"
```

For a stopped NonRoot prefix that contains a full copy, add
`--copied-runtime-root "$DPREFIX"` to `inspect-startup` or `inspect`. This
compares the resolved guest paths and SHA-256 digests of installed inputs,
including the shellspawn job, and checks command execute bits. The full
inspection also covers installed dependencies of the staged commands.
Files supplied by the separate stage are excluded from this comparison.

Use independent, quiescent trees. The comparison rejects a prefix input
that shares a device and inode with any checked installation input, even
under another name. Hard links within one tree are allowed. This checks
only the selected dependencies, not every file in the two trees.

Reproducible images can give different
library versions identical modification times, so a successful refresh
or launch alone cannot confirm which bytes reached the prefix. A mismatch
blocks the check and leaves the existing files intact. This comparison
does not establish ownership, qualify execution or apply to overlay upper
directories that only contain changes.

### Rehearse a single stale library refresh

Use only a disposable, stopped NonRoot copy in an isolated Linux workspace.
The ordinary user must be able to run the full process check. If procfs
denies inspection, stop there. Keep the prefix and both installations
quiescent for the entire operation, with no concurrent launcher or writers.
Keep an independent backup of the test prefix.

When the only startup mismatch is a physical dylib under `/usr/lib`, supply
its file from the previous installation and the current installed runtime.
Run the command from the checkout.

```sh
python3 -I -B tools/upstream-sudo/prepare-copied-library.py \
  --runtime-root "$DARLING_ROOT" --copied-runtime-root "$DPREFIX" \
  --library /usr/lib/system/libsystem_kernel.dylib \
  --previous-library "$OLD_DARLING_ROOT/usr/lib/system/libsystem_kernel.dylib"
```

Use absolute physical paths. The helper compares bytes with the supplied
previous file, checks equal timestamps and modes against the current library,
and refuses linked files, extended attributes or an existing backup. It moves
the old file to the reported backup name in the same directory. **The library
is now absent.** Normal NonRoot startup copies it from the installation.
After shutdown, repeat the copied-runtime inspection and retain the backup.
If startup fails, keep the stopped prefix for inspection. Restore the backup
only to an absent original name. A failed directory sync can follow a
successful rename, so inspect both names before retrying.

This is an offline test operation. It grants no ownership or execution
authority. Run its dedicated check with
`python3 -I -B tools/upstream-sudo/tests/prepare-copied-library.py` in an
isolated ordinary-user Linux process namespace.

DarlingServer starts `/sbin/launchd`, which runs `/bin/launchctl` to bootstrap
services. The launcher waits for `/usr/libexec/shellspawn` before sending a
command. The installed `org.darlinghq.shellspawn.plist` must match the job
definition in `src/shellspawn` before staging. The
[contract runner](contracts/run-contract.sh) uses `/bin/sh`, and
[normal delivery](run-delivery-runtime.py) starts each prefix with
`/usr/bin/id`. Before applying the system stage, the runner reads the
existing prefix state with `/bin/cat` and `/usr/bin/stat`. All seven programs
must have execute bits and load libSystem.B. The check also requires libbsm.0
for launchd, libxpc, CoreFoundation and libedit.3 for launchctl, and
libncurses.5.4 for the shell. The installed guest tree must
also contain the loader and transitive libraries.
The check resolves guest links within that tree and uses the package
inspector's image checks for commands, dyld and pinned guest libraries.
Each such library must be a Mach-O dylib with the requested install name,
including those loaded through other libraries. Missing or mismatched
inputs produce a nonzero exit. The check never runs these commands. Service
configuration and actual startup still require guest validation. The full
inspection records this separate inventory in `startup_dependencies`
so files in the later sudo stage cannot mask a missing startup input.
The standalone check does not establish guest execution or qualification.

`inspect` emits a JSON receipt and returns nonzero when required delivery
inputs are absent. It checks normal paths and modes, every staged signed Mach-O
image, installed guest files from the input receipt, and the transitive load
commands of executables, plugins and PAM modules. The pinned system stage
requires six executables, libsudo_util, four bundles (sudoers, audit_json,
group_file and system_group) and two dynamic libraries (sudo_intercept and
sudo_noexec). Both dynamic libraries use the .so suffix and must carry their
system install names. Inspection leaves the VM runtime selection unchanged.
Absolute guest symlinks are
resolved within their guest tree. Missing libraries, malformed metadata and
unresolved contextual load paths remain failures. This conservative inspector
requires every declared dylib dependency, including weak loads, to be present.

The system layout requires signing records for sudo, visudo and the dynamically
loaded sudoers policy bundle. Inspection follows the bundle's direct PAM load
through the same guest library checks as the executable dependencies. The
managed version benchmark also runs the file rehearsal below on that stage.
Its host result leaves guest policy loading and authentication unqualified.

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
state, and rollback for fresh and existing file trees. The fresh tree uses
plain directories. The existing tree uses Darling's literal `etc` and `var`
links to `private/etc` and `private/var`. The rehearsal shares the package
producer's physical path mapping and refuses partial or redirected links.
New directories retain staged modes regardless of umask. Existing directories
keep their modes. Rollback checks the links, new directories and installed
files before restoring any file.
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

## Dedicated normal-path runtime phase

The workflow invokes `run-delivery-runtime.py` through the separate
`delivery-runtime` phase. It checks every earlier sealed gate before starting a
guest or changing an installation. Missing credential, ownership, saved-ID,
policy, real PAM, command or milestone 1 lifecycle results produce explicit
`blocked` statuses and no guest JUnit. The system phase now seals only its build
and inventory evidence. Future package-manager evidence has its own reserved
`packages` phase, so later execution cannot change either completed seal.

The CMake composer requires `/usr/bin/sudo`, `/usr/sbin/visudo`, `/etc/sudoers`
and production PAM service `sudo`. It registers eleven policy, seven command,
one complete raw-PAM lifecycle and all five actual-sudo authentication cases.
The runner executes these 24 cases in fresh, existing and restarted scenarios,
with the policy/command profile and password-required profile separated by
verified shutdown. It preserves the 72 original case nodes, qualifies their
names by scenario, and adds seven lifecycle/coverage assertions derived from
actual command logs, state comparisons and restoration receipts.

The normal-path input checker independently binds the exact installed system
sudo, visudo and policy plugin, production PAM profiles and their full dependency
closure, and earlier-qualified fixture images through the merged guest
namespace. Guest-visible `/etc/sudo.conf` must match the exact reviewed staged
default configuration, preventing a prefix overlay from selecting an unused
alternate plugin. Required guest owner/mode checks remain independent of native
storage metadata. Account preparation omits the disposable `sudo` PAM alias.

The runner creates a pre-upgrade prefix and guest state before applying the
system transaction, creates a fresh prefix afterwards, and reuses the existing
prefix for restart acceptance. Cleanup stops the runtime, restores policies and
accounts, restores the exact original system objects, then starts the restored
prefix to check its retained state. Historical startup/shutdown failures remain
failures even when cleanup later succeeds. See
[the normal-path phase contract](delivery-runtime/README.md) for its execution
interface, receipt boundaries and explicit limitations.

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

The system-stage dependency walk follows `LC_LOAD_DYLINKER` separately
from library loads. Each dynamic executable must name `/usr/lib/dyld`.
The inspector resolves that file inside the guest, records its digest
and checks its Mach-O type and `LC_ID_DYLINKER`. Duplicate commands or
commands on the wrong image type block delivery.

`python3 tools/upstream-sudo/tests/delivery.py` runs 26 host tests covering both
configure layouts, immutable build/signing inputs, dependency and service
omissions, guest absolute symlinks, mode checks, thin/universal image bounds,
complete-file hash binding, malformed images, preservation
and rollback. Their synthetic images and PAM files are test data only.

The registered `upstream_sudo_delivery_transaction` runs 24 additional host and
CTest-discovery controls, including original inode/hardlink/xattr restoration,
interrupted installation, preservation after edits, and all 24 reused normal-path
cases for each scenario. Inventory controls reject coherently rewritten signed
images/configuration, changed unsigned policy, alternate inputs, changed sealed
inventory and runtime-dependency drift after preparation; restoration remains
available after those failures. These controls never execute the synthetic
guest runner and do not supply runtime or package-manager acceptance evidence.

`upstream_sudo_delivery_runtime` adds 19 synthetic host controls for the real
result producer, command ordering, shutdown failure latching, restore retries,
blocked prerequisites, configuration overlays and original-object receipts.
These controls execute neither a fake guest success path nor an actual guest.
