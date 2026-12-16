# Composefs responsibility comparison

This is an isolated Linux integration experiment. It compares upstream
composefs-rs with the existing plain-EROFS control before Darling acquires a
custom immutable-content repository or fixes its startup backing interface.
It does not install a new Darling backing or change guest syscall behavior.

The design and required boundaries are recorded in
[the Composefs assessment](../COMPOSEFS-FIT-2026-12-04.md) and
[the architecture boundaries](../ARCHITECTURE-BOUNDARIES-2026-12-04.md).
The existing EROFS source and test branch remain separate controls.

## Questions this experiment answers

- Can upstream code create two images with shared external contents while
  retaining actual hardlinks, independent equal-content files and literal
  symlinks as distinct filesystem concepts?
- Can the mounted view provide the native object identities and confined lazy
  access required by Darling's existing authority boundary?
- Do explicitly selected image digests and mandatory fs-verity reject wrong,
  absent, unverified and substituted backing objects?
- Does upstream garbage collection retain a mounted generation's unopened
  external contents after its named reference is removed, and collect them
  after the mount and retained descriptors are retired?
- What are the measured two-generation size, incremental-content, mount and
  descriptor costs compared with the plain-EROFS control?
- Which mechanisms can Darling adopt, and which small integration obligations
  remain?

## Ownership being evaluated

| Responsibility | Intended owner |
| --- | --- |
| Image construction and immutable object naming | composefs-rs |
| Shared content, image references and garbage collection | composefs-rs repository |
| EROFS/OverlayFS mount composition | composefs-rs mount implementation |
| Sealed-file verification | Linux fs-verity and upstream enforcement |
| Expected image selection and explicit guest policy | Darling's selection boundary |
| Native namespace exposure, ordinary-server confinement and retirement | Darling's startup owner |
| Guest credentials, permissions, paths and open descriptions | Existing shared Darling components |
| Production mutable guest-record persistence | Planned SQLite backend |
| Writable file bytes and copy-up | Separate native writable-backend work |

SQLite is not a substitute content-addressed repository. This comparison must
not duplicate upstream object storage or collection algorithms. Immutable guest
records need not acquire a SQLite copy. File payloads remain native files.

## Evidence rules

The fixed Linux 7.3 VM runs on the existing public GitHub runner behind
`ci-approval`. The experiment records the actual kernel, filesystem features,
mount options, upstream revision, build features, Rust dependency lock and
source/binary digests. A version number alone does not establish a capability.

The ordinary reader is observed after its native identity and privilege drop.
Its retained root descriptor is the starting point for lazy reads. The live-GC
test closes userspace repository and image handles and does not preopen the
generation-only content. A separate process invokes upstream GC. Both source
FD mounting and mounted-image locking need observation; compatibility fallback
must not be silently reported as that profile.

An unsupported required FID profile is a candidate blocker, not an invitation to
substitute inode numbers or widen the existing `ErofsGeneration` type. The
experiment may finish collecting independent integrity, size and lifetime
results after such a refusal. Reports distinguish successful execution of the
investigation from eligibility of the candidate backing. Production admission,
Darling guest execution, writable semantics, Darwin exec and unchanged upstream
sudo remain unqualified by this native experiment.

## Running and interpreting the investigation

The `Composefs investigation on Linux 7.3` workflow runs only on the public
fork's `test/sudo-composefs-linux73` branch. It builds the pinned helper, prepares
a disposable ext4 VM disk with fs-verity enabled, boots the existing pinned
Linux 7.3.7 kernel and preserves the build, source, host, guest and native
receipts in its job log. It uses neither a guest network nor a host directory
share. The previous EROFS workflow and test branch remain the independent
control.

For ordinary local checks, run:

```sh
python3 -I -B tools/upstream-sudo/composefs-backing/test-fixture.py
python3 -I -B tools/upstream-sudo/composefs-backing/test-dependency-contract.py
```

These commands do not establish the native mount, identity, integrity or GC
results. The native harness requires the controlled root VM environment; its
early ordinary-user refusal is intentional. See [the helper contract](probe/CLI.md)
for the narrow upstream adapter, checked patch preparation, Cargo invocation
and its remaining integration obligations. A direct Cargo invocation without the
two checked path overrides intentionally cannot build the strict helper.

The upstream application profiles keep the eight installer and projection
copies under a second pinned private root. Both roots use the existing
64 MiB inventory limit. The combined entry count still charges every original
path once. Cleanup preflights both inventories and requires both roots removed.
If command compression alone cannot fit the Server receipt, the existing
bounded codec packs the related image, partition, GC and command records
together. Validation restores the full records before checking the image
identity and lifetime. Both the encoded receipt and expanded group are
independently limited to 28 KiB.

For a focused local check of the authority fixture's cleanup object budget:

```sh
python3 -I -B tools/upstream-sudo/composefs-backing/test-cleanup-budget.py -v
```

This uses private Linux user and mount namespaces with a temporary root. It
checks real filesystem traversal and removal, including partial preparation and
over-limit refusal. It does not launch a VM or qualify guest/native authority.

A native `status: completed` means the study ran to completion. Candidate
eligibility additionally requires every explicit gate: `identity_gate`,
`live_gc_gate`, `integrity_gate`, `source_fd_gate` and `plain_control_gate`.
Inspect the actual observations and refusal reasons even when the workflow is
green. The differently instrumented timing fields are observations, not a
performance ranking. Storage counters exclude directory allocation and are not
a device-level deduplication measurement.

## Distinct authority investigation

The subsequent `Composefs authority on Linux 7.3` workflow uses only
`test/sudo-composefs-authority-linux73`. It invokes `vm-run.py --authority` and
the distinct `authority.py` consumer harness. The original comparison keeps its
format-1 invocation and branch; authority uses format 2 with an exact server
gitlink, complete compilation-source digest and C++ executable digest. The VM
stages the union of the Rust and C++ runtime libraries and invokes both programs
through that copied loader. The shared helper and fixed Linux 7.3.7 VM remain
unchanged in scope.

This component joins a distinct `ComposefsGeneration` capsule to the existing
Darling authority, path resolver, Process credential sampling and regular open
descriptions. Capture checks the selected fs-verity image and strict read-only
OverlayFS profile. Guest ownership and mode still come from explicit protected
installation declarations, including the config's mode `0000` and executable's
guest mode `06755`. Native image ownership is not guest permission authority.

The harness uses the real installation-envelope producer and publisher. It
preserves all three original, unselected publications, then makes explicitly
recorded test-only policy copies with the same publisher identifier and logical
volume. A and B have different images and policies; C selects A's exact image
with only a different declared config owner. C's exact same native FID must have
a different complete key. A/B FID collisions are measured separately. The
selected internal key namespace binds publisher ID, manifest digest, fs-verity
image digest and volume; it does not introduce another persistent record format.

After native identity drop, an independent supervisor checks ordinary IDs,
groups, capabilities, nondumpability and exactly two idle root descriptors.
Same-UID sibling attempts must not reach either private mount or retained root.
The consumer then checks guest permission denial, explicit stat metadata,
hardlinks, literal and resolved symlinks, read-only refusals, shared and independent
description offsets, foreign-reference refusal and old-description lifetime
after selecting B for new path operations. A separate actor deliberately loses
confinement and must remain withdrawn after restoring dumpability for cleanup.
All actor descriptors retire before the supervisor normally unmounts both views.

The same source-bound executable also runs a separate single-generation native
capture/drop component against A while those mounts remain attached. Its
`--native-transition` path uses the shared ordered credential transition and
performs protected capture during that transition. After the permanent native
drop, the supervisor independently checks the ordinary identity, single retained
root descriptor and sibling denials before allowing the shared authority/path/
description checks. The actor also reports signal-mask restoration and complete
descriptor retirement. A separate wrong-image-digest invocation must terminate
with `EX_OSERR` (71), emit no readiness or other stdout, and be reaped within its
fixed deadline. It cannot return a usable capture or proceed to guest operations.

`capture_drop_joined` is a separate component outcome in the native, VM and host
receipts. It stays false unless both transition controls and their required
cleanup pass; completed authority runs require it and `authority_joined` to be
literal `true` values. This is a component transition under the fixture's trusted
mount owner. It supplies no production selector or whole-startup ownership.

The two-image actors retain their original capture-before-ID-change scope; the
new transition is measured independently. The following startup component has
its own lifetime observations. None supplies detached-root lifetime, a production
selector, a public guest syscall route, set-ID exec admission, production
activation or sudo qualification. All existing wider qualification fields remain
false. The Process fixture uses the existing bounded lifetime seam; it does not
convert development handle serials into guest file descriptors.

## Fixed instance lifetime component

After retiring both original mounted views, `authority.py` calls the bounded
`startup.py` cases. Each uses a fresh upstream repository and an instance mount
namespace. A launchd-like child shares that mount namespace, occupies a new PID
namespace, drops to ordinary native credentials and waits for parent readiness.
The native parent starts and reaps the fixed mount helper, then hands the selected
view through the real dormant `StartupComposefsGeneration` capture/drop and
validation boundary. Its internal capsule remains subject to the shared
filesystem authority and explicit guest policy checks.

The protected coordinator owns the fixed helper protocol and the atomic
helper/capture handoff. It accepts no arbitrary command, callback or intermediate
privilege permit. The attributed patch adds an opt-in EROFS source-FD requirement
to the pinned upstream API, and this helper always selects it. A rejected source
descriptor returns its original errno before mount creation or a procfs retry.
Separate source-FD fault controls trace the dedicated helper; the coordinator
lifecycle itself is untraced. Default Darling startup still supplies an empty
request; no trusted image selector or installed production route is enabled.

The cases exercise normal exit, helper failure, wrong-image termination after
credential mutation, abrupt parent death and a deliberately retained namespace
descriptor. An independent supervisor remains outside the instance namespace.
It removes only the image's named reference, closes userspace repository/image
handles and runs upstream GC while the instance is alive and after retirement.
The registered image and its unique payload must remain protected for
the entire attached lifetime; collection is allowed only after the last
required reference retires. Capture has already hashed the regular payloads;
the actor retains no data descriptor during GC and reopens A-only afterward.
This is not a first-ever or cold-cache read. A retained namespace descriptor
deliberately extends that lifetime even after the member processes exit. No custom collector or
permanent privileged management process is added.

Each lifecycle case has its own root-owned `0700` fixture, pinned by the outer
observer and removed through the existing identity-checked cleanup after its
processes and namespace reference retire. A literal `root_fixture_removed`
is required for every case. The original 256-object, 64 MiB, per-file, depth,
owner, mount and membership bounds remain unchanged; completed repositories
do not accumulate under the shared outer fixture. Cleanup failure revokes the
case result and the combined startup join.

`startup_owner_joined` is a third component outcome, separate from
`authority_joined` and `capture_drop_joined`. It becomes true only when the
lifecycle case validator and the nested/outer cleanup and stability checks pass.
All three, plus the separate source-FD refusal and protected coordinator outcomes
below, must be literal `true` for a completed authority invocation. Receipts
remain bound to the exact root sources, server gitlink and executed binaries;
the new native source files are part of those inventories.

Focused ordinary checks are:

```sh
python3 -I -B tools/upstream-sudo/composefs-backing/test-vm-contract.py
python3 -I -B tools/upstream-sudo/composefs-backing/test-startup-contract.py
python3 -I -B tools/upstream-sudo/composefs-backing/test-source-fd-contract.py
sh src/external/darlingserver/tests/build-composefs-authority.sh /absolute/scratch/composefs-authority-consumer
timeout -s KILL 30 /absolute/scratch/composefs-authority-consumer --ordinary-refusal
```

The C++ builder requires the public statmount and fs-verity UAPI at compile time.
Ordinary checks supply no mounted-image success. The native result must report
every authority behavior, exact entry counts, sticky withdrawal and full cleanup;
its wider qualification flags remain false.

## Required EROFS source descriptor

The small [upstream patch](patches/composefs-source-fd.patch) preserves the
existing public `erofs_mount` and default `MountOptions` behavior. The fixed
helper opts into `set_require_erofs_source_fd(true)`, uses the original image
descriptor without loop conversion, and has no command to disable the requirement.
Optional Composefs compatibility features remain absent. Repository, image,
mount composition, locks and GC remain owned by Composefs.

`dependency.py` prepares a fresh checkout at the exact upstream commit, checks
its full Git tree, applies the exact bounded patch, and verifies the resulting
index and every tracked file against the [patch contract](patches/composefs-source-fd.json).
It rejects staged extras, unstaged changes, ignored or untracked inputs, changed
file bytes hidden with index flags, and unexpected Cargo package paths or features.
Upstream example symlinks are hashed as literal links without following targets.
Cargo's two path packages are reported with `source: null`, their exact manifests,
and the separate dependency provenance. The original Git source is never reported
as though the compiled dependency were pristine. The lockfile and complete staged
source inventory must remain stable through compilation.

Before ordinary successful mounts, `source-fd.py` injects `EINVAL`, `EOPNOTSUPP`
and `EIO` into the helper's source-FD syscall. These are test-only strace controls;
there is no production fault hook. The trace must independently identify the
live EROFS context, original locked descriptor, readonly configuration and exact
injected `FSCONFIG_SET_FD` operation. A syscall ordinal alone cannot pass. Each
case requires the original helper errno and terminal exit, descriptor retirement,
no fallback or subsequent mount operation, unchanged target and mount table,
and an available image lock after the helper retires. Unexpected attachments
enter the shared cleanup ownership list before response validation.

`source_fd_contract_joined` is a bounded component outcome at the
namespace, native, VM and host receipt layers. It requires all three refusal
cases and the existing successful authority/capture/startup and cleanup results.
The refusal controls execute the dedicated static helper through its fixed
descriptor ABI. The investigation CLI supplies repository/profile/GC observations
and shares the same strict mount implementation. This does not supply a trusted
production selector, actual Darling guest startup or unchanged sudo.

## Protected startup coordinator

The server's dormant `StartupComposefsCoordinator` accepts a move-only
`StartupComposefsRequest` created from a protected installation root and an
independently supplied `ComposefsGenerationSelection`. Root ownership does not
authorize the selection: the caller still owes trusted installation choice,
generation/manifest/image/volume identity and the intended final native IDs.
The live main path leaves that request empty.

The request has one fixed layout, with no caller-selected command or loader:

| Relative path | Purpose |
| --- | --- |
| `code/darling-composefs-mount` | Dedicated static mount executable |
| `repo` | Upstream Composefs repository |
| `generation` | Protected installation-authored guest policy |
| `mount` | Empty attachment target in the existing instance namespace |

The selected regular image is derived from the digest under `repo/objects`.
Upstream's `images/<digest>` registration remains upstream-owned; it is a
symlink and is not confused with the protected regular image used for capture.

The narrow helper takes one canonical digest argument, repository descriptor 3
and target descriptor 4. It exposes no repository creation, ref removal, GC,
alternative integrity profile or fallback command. `probe/src/lib.rs` owns the
shared strict mounting adapter. A successful `DSCM1` response is emitted after
the helper closes its repository, target, image and mount handles; the
coordinator additionally waits for process retirement before capture/drop.

The helper is built separately for `x86_64-unknown-linux-gnu` with
`-C target-feature=+crt-static` and `OPENSSL_STATIC=1`. The builder queries the
trusted host's static OpenSSL closure and supplies its ordered native-library
arguments to the final `cargo rustc` helper target. The build receipt binds the
query, exact output/hash and argument vector; it is not a content inventory of
every static system archive. Ubuntu's jitterentropy development archive is an
explicit prerequisite, with its [copyright and license notice](../COMPOSEFS-JITTERENTROPY-NOTICE.txt)
preserved. Both preparation and the
guest verify the exact bound bytes and bounded ELF headers: static PIE, no
interpreter and no `DT_NEEDED` entries. This checks linkage, not a claim that
arbitrary static executables cannot open files. The source-bound helper and the
coordinator's fixed environment provide the separate behavioral contract.
The broader investigation probe and C++ fixture retain their copied, checked
dynamic runtime; it is not the privileged mount helper's execution mechanism.

The coordinator runs in the existing mount namespace and retires its temporary
privileged descriptors before the existing typed capture/drop transition. Its
waiting-child guard remains armed until the final readiness send succeeds.
The native fixture invokes this production coordinator, retains the actual
`StartupDirectories` pair across the parent/child split, and performs the same
`MS_SLAVE | MS_REC` operation as main. The outer supervisor has already made its
mounts recursively private, so a live shared-master/slave topology is not
reproduced. Its launchd-like child supplies Linux process-lifetime evidence;
Darwin guest execution and full Server startup remain separate qualifications.
Coordinator-owned terminal paths retire the waiting-child guard explicitly.
A terminal failure inside the nested capture transaction exits without guard
unwinding; the fixture prearms the child's parent-death signal after its ID drop
and verifies bounded retirement and reaping from the outer supervisor.

`startup_coordinator_joined` is a separate required outcome through namespace,
native, guest and host receipts. It depends on all coordinator cases, the
previous authority/capture/owner controls, mandatory source-FD refusals and
complete cleanup. Authority VM input format 3 binds the dedicated helper's
SHA-256 separately from the probe and consumer. All broader qualification flags
remain false; successful component evidence does not enable the selector.

## Upstream basis and provenance

- composefs-rs **v0.10.1**, commit
  `9e20e108876790b34500e24607a76ff2e5377fc5`, is the pinned implementation, with
  the exact attributed EROFS source-FD policy patch described above.
- The selected native format is V1 EROFS, with SHA-256 fs-verity and 4096-byte
  verity blocks. The experiment must measure the effective descriptor values.
- The repository format is upstream's format; integration uses its public
  repository/image/mount operations. Where a public named-reference removal
  operation is absent, any minimal documented-layout adapter is recorded as
  remaining integration code.
- composefs-rs declares `MIT OR Apache-2.0`. Dependency versions and licenses
  are recorded with the actual Rust build. The experiment links upstream code;
  it does not transcribe its implementation into Darling.
- Behavioral expectations come from the pinned upstream implementation and
  public Linux documentation. No Apple implementation, restricted source or
  application-specific workaround informs this experiment.

Primary references:

- <https://github.com/composefs/composefs-rs/tree/v0.10.1>
- <https://github.com/composefs/composefs-rs/blob/v0.10.1/crates/composefs/src/repository_format.rs>
- <https://github.com/composefs/composefs-rs/blob/v0.10.1/crates/composefs/src/repository.rs>
- <https://github.com/composefs/composefs-rs/blob/v0.10.1/crates/composefs/src/mount.rs>
- <https://docs.kernel.org/filesystems/overlayfs.html>
- <https://docs.kernel.org/filesystems/fsverity.html>
- <https://docs.kernel.org/filesystems/erofs.html>
