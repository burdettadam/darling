# Native installation protection control

This fixed native control executes the production declaration reader and
installer-matching payload capture on an actual root-installed fixture. It is
separate from full Darling guest CI.
Success establishes only the reported native protection observations; guest
ownership/access activation, set-ID execution, credential transitions, fork
qualification, persistent prefix migration, payload immutability and installation
freshness remain false in every report.

## Exact hosted invocation

The public `burdettadam/darling` branch `test/sudo-installation-protection` uses
the **Native installation protection** workflow, existing `ci-approval`
environment and standard `ubuntu-26.04` runner. Only its pinned darlingserver
submodule is needed; no Darling runtime build, package install, cache or artifact
upload is used.

```sh
python3 -B tools/upstream-sudo/installation-protection/run.py \
  --work "$RUNNER_TEMP/installation-protection-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
```

The controller accepts only that new direct child of canonical `RUNNER_TEMP`.
It verifies the public event, fixed repository/branch/workflow, x86_64 Ubuntu
26.04, ordinary native IDs, exact root commit and matching server gitlink.
Relevant root/component source files are compared with their committed bytes
before and after execution. Native compiler, CMake, sudo, timeout, Git, loader
inspection and Python files are hashed, checked for protected ownership/modes,
and recorded with version output. The shell and the compiled probe's resolved
runtime libraries are recorded too. Kernel identity and actual lower filesystem
type, block size, device and native owner are captured. These are execution-input
observations, not a reproducible-toolchain attestation.

CMake is discovered once from the original hosted `PATH`, resolved to an
absolute regular executable, and subjected to the same native ownership/mode
inventory before use. Its resolved path, version and hash are recorded, and that
same path is used for every producer build and subsequent inventory. The hosted
workflow installs Ubuntu's ordinary CMake package with bounded apt commands and
uses `/usr/bin:/bin` for this step: the image's `/usr/local/bin/cmake` did not
meet those native protection checks. There is no fallback to an unverified tool
and no change to the protection criteria. This prerequisite installation does
not build or install Darling or run a guest.

The ordinary strict build enables `_FORTIFY_SOURCE=3` and runs actual CMake
3.14-or-newer full installs for three fixed catalog variants. The existing Python
payload finalizer observes their installed regular-file bytes; its interpreter
is the controller's inventoried Python executable. Exact installed catalog,
declaration-manifest, payload-manifest and file bytes are embedded in the probe.
Their individual hashes are retained in the build receipt. This ordinary
preparation installs only a private fixture; the root probe subsequently creates
its fixed protected tree from those recorded bytes.
The complete production `procFdPath`, `makeSetupDir`, `optionPathsArePlain`,
`moveOntoPrefix` and `mountOverlayfs` helpers are extracted verbatim and linked
with actual PrefixSetup, Object/FD, StartupDirectories, ProtectedInstallation
and InstallationDeclarations implementations. Only configured fixture endpoints
replace normal startup configuration; mount syscalls are real.

The root invocation is fixed:

```text
/usr/bin/sudo -n -- /usr/bin/timeout -s KILL 70 WORK/probe ORDINARY_UID ORDINARY_GID
```

The probe accepts no command or pathname argument. It checks that its numeric
IDs match sudo's invoking user, creates one new root-owned subtree under `/usr/lib`,
and performs setup inside a private native mount namespace. `/usr/lib` must already
be a protected ext-family directory; unsupported backing fails explicitly.
The prefix and work directory have the invoking ordinary user's native ownership,
as in production Root setup. The actual mount helper pins the lower used by the
kernel overlay, moves the
merged mount onto its fixed prefix, and supplies that exact pair to startup
capture. This satisfies the capture API's setup precondition; passing the same
ordinary directory twice cannot substitute for it.

Each reader is a separate child with permanent ordinary real/effective/saved
UID and GID, no supplementary groups, cleared capabilities, and no-new-privileges.
Only the captured path-only lower/merged references, an optional path-only
idmapped reference, and standard I/O survive descriptor cleanup. Privileged
read-open or writable setup references are closed before reader execution.
Descriptor enumeration or closure failures refuse the child before admission.
For payload capture, the ordinary child then obtains its own read-only source
description through the retained lower reference. Production capture must match
that description to its protected snapshot. No root-opened readable source is
passed to the child.

## Fixed observations

| Case | Required actual outcome |
|---|---|
| Protected root fixture | Production `load()` reaches `ProtectedSnapshot`; explicit guest `123:456:0600` remains distinct from native root ownership. |
| Equal hard-link declarations | Both retained objects compare equal and carry one consistent explicit view. |
| Final root-owned `1777` directory | Its node can be bound while strict parent/root checks and descendant traversal refuse it. |
| Ordinary-owned catalog or payload node | Production load rejects the entire candidate with `EPERM`. |
| Writable intermediate, lower root or catalog directory | Production load rejects with `EPERM`. |
| Explicit declaration below the writable directory | Production traversal rejects with `EPERM`. |
| Conflicting hard-link declarations | Production load rejects with `EINVAL`. |
| Protected matching payload record | Ordinary production capture returns the exact installed bytes, a retained protected source binding and a distinct read-only sealed copy. |
| Sealed-copy mutation attempts | A separate writable description of that same new copy cannot write bytes, grow or shrink it; all four required seals are present and contents remain unchanged. The copy stays readable after its declaration snapshot is released. |
| Ordinary-owned or writable payload record | Production load rejects with `EPERM`, just as it does for the existing protected metadata inputs. |
| Malformed payload record or mismatched declaration generation | Production load rejects with `EINVAL` or `ESTALE`, respectively. |
| Root-changed native payload bytes | The fixed supervisor changes one byte of its held source without changing object identity or length. A later ordinary reader observes that change and production capture returns `ESTALE`; it publishes no copy. |
| Restored native payload bytes | Restoring the original source byte permits a fresh protected capture and the same sealed-copy checks again. |
| Overlay-backed object | The real merged mount is refused as a protected input. |
| ID-mapped ext clone | When native namespace/mount APIs permit creation, an ordinary reader's exact held-mount query rejects it. Unsupported setup is explicitly `NOT_RUN`. |
| FUSE-specific mount | `NOT_RUN`; this small control does not install or implement a FUSE daemon. |

Directory/owner changes and catalog variants are performed by the fixed root
supervisor between reader lifetimes. Root keeps descriptor-bound setup handles;
it does not reopen mutable catalog names for writes. These sequential cases do
not claim installation-update atomicity or malicious administrator isolation.
The copied memfd's enforced immutability and the root-owned source's demonstrated
mutability are separate observations. Copy checks never reopen the installation
source with greater access: the writable-description control refers only to the
ordinary caller's new sealed copy. These controls neither admit a guest access
route nor activate ownership, set-ID or executable delivery. All existing false
qualification fields remain false.
The optional ID-mapped detector control is a direct held-mount test; it does not
invent an overlay/capture relationship for that separate mount.

Reader waits use pidfds with an eight-second bound and SIGKILL on timeout;
if opening a pidfd fails, the single-threaded supervisor kills and reaps its
still-owned child before reporting failure. The supervisor explicitly installs
default `SIGCHLD` handling before creating children, so their numeric PIDs cannot
be reused before its waits reap them. The final receipt requires no unreaped
or living child and verifies the fresh root subtree is absent after cleanup.
Readers bind their lifetime to the supervisor and have their own alarm. The
supervisor has a sixty-second alarm, an independent seventy-second root timeout,
and an eighty-second ordinary controller bound. Cleanup unmounts only the two
known mountpoints and removes only fixed entries in the fresh subtree. Unexpected
entries, incomplete teardown or a missing receipt fail the run. No recursive
cleanup, lazy-unmount fallback, arbitrary shell or broader recovery exists.

Outputs are `report.json`, `native.jsonl`, `native.stderr`, `build.log`,
`producer.log`, `source-inventory.json` and `tool-inventory.json`. The workflow
prints them to its ordinary logs. A successful native run requires every mandatory
receipt and completed cleanup; optional `NOT_RUN` cases remain visible. Once the
private work directory exists, ordinary build or inventory exceptions produce a
bounded failure report with the failed stage, partial receipts and whether native
execution started. Cleanup remains unestablished if its complete receipts are
missing, including incomplete setup and early termination.

Local validation may import the ordinary `build()` function and test the
compiled probe's argument/non-root refusals. It must not describe that compilation
as a successful protected installation or attempt restricted mounts/namespaces.
No hosted measurement is claimed by merely adding these files.
