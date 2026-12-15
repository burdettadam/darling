# Working architecture for the sudo replacement

The [4 December storage-audit boundaries](ARCHITECTURE-BOUNDARIES-2026-12-04.md)
record the approved EROFS investigation and the responsibilities that subsequent
development must preserve. They govern the completed storage comparisons and
subsequent joins without activating an image backend or changing the historical
qualifications below.
The [initial native EROFS results](EROFS-BACKING-RESULTS-2026-12-04.md) record
the directory controls and Linux 7.0 source-FD blocker. The user-authorized
[Linux 7.3 continuation](EROFS-LINUX73-RESULTS-2026-12-04.md) passed the same
native comparison and complete VM workflow. The subsequent
[typed EROFS authority join](EROFS-AUTHORITY-RESULTS-2026-12-04.md) now binds guest
policy to fresh image objects and passes the actual Linux 7.3 component profile
through the existing authority, path and open-description layers. Production
admission remains unavailable.

The [Composefs assessment](COMPOSEFS-FIT-2026-12-04.md) led to the separately
passing [native responsibility comparison](COMPOSEFS-INVESTIGATION-RESULTS-2026-12-04.md).
The distinct dormant Composefs image/policy/FID binding and private capture/drop
adapter have separate passing [Linux 7.3 component results](COMPOSEFS-AUTHORITY-RESULTS-2026-12-04.md).
They cover cross-image and same-image policy isolation, retained-description
lifetime, confinement withdrawal and the native transition with one idle root
descriptor. The transition finishes effective/filesystem ID changes and confines
the empty process before opening protected inputs, then preserves confinement
through the permanent native drop.

The [startup continuation](COMPOSEFS-STARTUP-RESULTS-2026-12-04.md) implements a
dormant typed owner and the parent-only validation before Server workers or
sockets. The native component fixture provides the populated-handoff test;
live production selection was empty at that checkpoint. That earlier fixture launched and reaped
the fixed upstream helper and gated capture on independent source-FD observation
while a launchd-like ordinary child waits in the existing instance mount
namespace. Its five lifecycle cases pass the corrected source-bound native
profile, including bounded retirement of every case and the shared fixture.
Local model, ordinary-refusal and direct production-translation-unit
syntax checks do not constitute a full linked Darling build or guest run.

The [source-FD helper continuation](COMPOSEFS-SOURCE-FD-RESULTS-2026-12-04.md)
now enforces the original EROFS image descriptor through a small pinned upstream
policy patch. Native injected `EINVAL`, `EOPNOTSUPP` and `EIO` return their original
errno before fallback or attachment, retire both descriptors and leave no image
lock behind. The same run repeats all five lifetimes and cleanup with the strict
helper. The checked build binds the entire patched upstream tree and both Cargo
path packages; default upstream compatibility behavior remains available to
other callers.

The [protected coordinator continuation](COMPOSEFS-COORDINATOR-RESULTS-2026-12-04.md)
now implements the fixed installed-helper boundary at the actual parent-only
startup point. It binds protected code, repository, policy and target inputs,
executes the dedicated static helper through fixed descriptors, and owns helper
retirement and the waiting-child readiness handoff. The native fixture calls
this same coordinator and retains the real startup directory pair. Its complete
Linux 7.3 native profile now passes all eleven lifecycle cases and all five
component joins, with required cleanup and stable inputs. The same run verifies
the dedicated helper's three source-FD refusals and 32 same-UID access denials.
Both earlier build/fixture failures remain preserved. The fixture performs main's
recursive slave operation but does not reproduce a live shared-master topology;
full Server and Darwin guest startup are not established. Production selection
was empty at that checkpoint.

The [trusted installation selection continuation](COMPOSEFS-SELECTION-RESULTS-2026-12-04.md)
adds an installer-published record and the real parent call site. A fixed
build-time installation root defaults to empty; a configured root requires
successful protected selection with no legacy fallback. The record binds the
authored generation and manifest, measured image, logical volume, exact static
helper and permitted native launcher UID/GID. Runtime IDs and groups remain
independently captured. The parent owns the waiting child and re-establishes
non-dumpability before selection, then calls the existing coordinator. This
configured component path does not activate guest authority or replace the
legacy Server installation declarations with private-image declarations.

The complete Linux 7.3 selector component profile now passes all sixteen native
lifecycle cases and six component joins with actual installer publication,
required cleanup and exact source/transport recovery. It preserves the original
source-FD and access-denial controls. This is a component qualification.

The verified [native Server continuation](COMPOSEFS-SERVER-STARTUP-RESULTS-2026-12-04.md) introduces a
single startup filesystem owner. The selected branch consumes the captured
authored policy/object context and leaves legacy declarations empty; the legacy
branch retains its existing directory/catalog behavior. Ownership is established
before the actual Server starts worker threads or opens its listener.

The selected Process bridge accepts its first attachment only for the original
waiting native child, bound by duplicating the coordinator guard's existing
pidfd. Real check-in passes the registered Process/main Thread to this private
adapter before fork readiness can be consumed. Attachment rechecks process and
thread membership, exec sequence and attachment state under the existing locks.
Repeated check-in preserves the same context, cwd and open descriptions. No
caller-authored context or arbitrary native image descriptor enters this route.
There is no guest umask import yet, so selected creation/umask operations refuse;
development detach and fork capture cannot replace or inherit the startup state.

Its source-bound native fixture now passes with the real Server constructor,
event loop, generated check-in/credential RPCs and actual registries. The native
observer calls internal filesystem methods on those registered objects. Run
`47467560941` and frozen-source recovery verify 249 Server assertions, all seven
component joins and the sixteen preserved startup lifecycle cases, including
required cleanup and live/retired GC. This qualifies the native Server join;
public Darwin file syscall routing remains separate. The production main is compiled but not executed. Neither the legacy
prefix nor an opaque internal handle becomes the selected image's guest file
descriptor. Full launchd, descriptor allocation/lifetime across fork and exec,
Darwin file routing and end-to-end sudo still need their own implementation and
evidence. Composefs and SQLite responsibilities remain unchanged.

The next implementation adds bounded authenticated read-only open and positional
read transport, explicit recorded metadata and Process-owned inert descriptor
leases. Actual kernel identity binds a lease; numeric descriptor values alone
confer no authority. Native duplication and final-close lifetime must coexist
with independent Process/image revocation. Public Darwin wrappers, sequential
read/copyout completion, descriptor fork/exec behavior, complete production
startup and Darwin set-ID exec remain later joins.
**Unchanged upstream sudo remains NOT_QUALIFIED.** The last full guest ledger
remains **9 passed / 10 failed / 5 not run**; the component work does not replace it.

The [broader reuse audit](REUSE-AUDIT-2026-12-04.md) identifies SQLite as the
clearest replacement for existing mutable-record infrastructure, and bounded
comparisons for native launch, signature tooling and selected path/work helpers.
It distinguishes required Darwin behavior from revisitable ownership, worker,
transport and persistence choices. This source/API audit adds no runtime evidence
and preserves the storage-audit boundaries.

This is the fork's working design for continuing milestones 1–6 in one
implementation track, following the user's 2 December instruction to include
milestone 1 code. It incorporates the architecture proposal and
its integration follow-up supplied on 2 December 2026. It is not an upstream
approval or a claim that replacement works. The follow-up supersedes the earlier
suggestion to start with fuse-overlayfs: continue the next storage experiment on
the existing path whose recorded selection was `overlayfs`.

The recovered pre-continuation baseline is
[`9aa282ff908d92fd0134ac85f9d697834c6ee7fe`](https://github.com/burdettadam/darling/commit/9aa282ff908d92fd0134ac85f9d697834c6ee7fe),
with **7 passed, 11 failed and 6 not-run gates** in
[run 46903583888](https://github.com/burdettadam/darling/actions/runs/46903583888).
All eight ordinary-account cases passed 185 checks, including real account-only
PAM and the new reentrant cases. The partial fork producer built but stopped at
its required effective-root entry; the argument-limit exec body was not reached.
Those results are preserved in
[EIGHTH-CANDIDATE-RESULTS.md](EIGHTH-CANDIDATE-RESULTS.md).
The combined continuation has since executed changed component pins and a real
milestone 1 lifecycle producer. Consult the
[approved development continuation](CONTINUATION-APPROVED-DEVELOPMENT-2026-12-03.md)
for the current component composition, execution results and remaining work.
The last complete guest execution remains candidate 18, with nine passed,
ten failed and five not-run gates. This design does not substitute for that
source-bound evidence.

## Scope and evidence

The first replacement target is x86_64 through the existing **Root launcher
mode**, with direct sudo starting as an ordinary guest account. Root describes
startup and namespace setup; it does not permit native-root test execution or a
guest-root bootstrap as evidence of sudo's privilege transition.

| Launcher mode | Qualification requirement |
|---|---|
| Root | First target; record actual startup mode and exact source/runtime inputs, then require every independent and end-to-end gate. It remains unqualified. |
| Rootless | Separate follow-on row and disposable prefix. Select an ordinary guest account independently of namespace UID 0, then run the same contracts. No qualification is inherited from Root. |
| NonRoot | Separate follow-on row and disposable prefix using its copied image. It must supply the same guest contracts. No qualification is inherited from Root. |

Launcher mode and filesystem selection are different observations. The existing
`ownership-mode-selection.json` records the selected overlay configuration; it
does not establish the actual launcher mode, mounted filesystem implementation,
backend executable version/hash, or complete ownership semantics. Milestone 1
owns the real lifecycle producer and those runtime observations. Its exact
status, JUnit and phase interface remains in
[INTEGRATION-HANDOFF-2-6.md](INTEGRATION-HANDOFF-2-6.md).

## Ownership across launch modes

Follow [Darwin stat(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/stat.2.html)
for object ownership and [execve(2)](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/execve.2.html)
for process identity. Keep one guest view of an object across stat, fstat and
getattrlist. Reuse the existing resolved descriptors and DarlingServer's
filesystem records. The [installation catalogs](../../cmake/guest-metadata.md)
describe intended values. Only a separately admitted generation can supply
guest policy. Never infer a trusted owner from the caller, the pathname or
a native UID. In particular, leave the external-file suggestion in
[issue 711](https://github.com/darlinghq/darling/issues/711) out of the
installation policy.

[NonRoot copies the image and Rootless uses a user namespace](https://github.com/darlinghq/darlingserver/pull/64).
For Rootless attribute reporting, reuse [XNU 339](https://github.com/darlinghq/darling-xnu/pull/339)
when integrating the corresponding upstream changes. Its mapping handles
namespace IDs. It cannot establish ownership for a copied NonRoot prefix.
Keep the shared Linux statx birth-time conversion when reconciling these changes.

At `ac3e9226d1c1297ed8a5b16f0564d6176c4e1ed8` on Linux 7.3.7, a fresh
NonRoot prefix reported UID/GID 1000/1000 for launchd, launchctl, shellspawn
and the bundled sudo shim. Both partial catalogs declared 0/0 and explicitly
disabled runtime admission. The guest inode matched the prefix copy in each
case. Bytes and mode 0755 matched the installation. The native owner and
caller were identical, so the values alone cannot distinguish those sources.
This observation gives no evidence about privileged entry.

Keep Linux responsible for file operations and [OverlayFS copy-up](https://docs.kernel.org/filesystems/overlayfs.html)
where that backend is selected. Defer SQLite to the [mutable store comparison](REUSE-AUDIT-2026-12-04.md).
A database transaction alone cannot cover a separate filesystem mutation.
The next ownership check requires an independently reviewed guest mapping
and agreement across the three metadata APIs on the same ordinary object.
Saved-ID review, real PAM and production selection remain separate decisions.

## Shared filesystem operations and object metadata

Keep filesystem behavior in the existing libsystem_kernel and vchroot paths.
Use a common guest metadata and resolved-object interface, with operation
credentials supplied by darlingserver. This does not require a new filesystem
daemon or an independent credential authority in the syscall adapters.

Guest-managed image/prefix objects and exported host objects have different
ownership sources, but each resolved object must have one consistent guest view
through paths, aliases and descriptors. Guest-managed ownership comes from
trusted installation metadata or documented guest creation semantics. A
system-looking pathname is not evidence that an existing object belongs to
guest root. Exported host objects retain native access and ownership constraints;
guest root obtains no authority over arbitrary host-root objects.

On 2 December the user selected **explicit installation-supplied guest metadata**
as the source of installed guest UID/GID/mode. Native ownership and modes remain
backing constraints; they are not automatically interpreted as the intended
Darwin metadata. The installation producer must declare the guest values, and
runtime admission must bind them to the actual installation and resolved
objects. The record format, generation and operation mechanics are engineering
work under that contract. This decision does not itself admit old prefixes,
classify merged objects or activate set-ID behavior.

The [ordinary-install declaration producer](../../cmake/guest-metadata.md)
supplies explicit values for 28 literal core directories/symlinks and now
extends coverage to framework helper payloads and selected executable install
paths. Its deterministic component catalogs remain partial and unadmitted,
without defaults for unlisted objects. The server's strict declaration reader
and held-lower object binder consume these inputs. The subsequent
[installation/filesystem batch](INSTALLATION-FILESYSTEM-BATCH-2026-12-02.md)
binds exact catalog sets with SHA-256 manifests and adds restricted protected
declaration snapshots, eager held-object membership and conflicting hard-link
metadata refusal. Protection is checked on the same native objects, in a fully
identity-mapped ordinary native context, on supported non-ID-mapped ext-family
mounts. A final declared writable directory retains only its root-controlled
node; writable contents do not become protected parents or payloads.

This is capture-time declaration provenance, not immutable file contents,
anti-rollback, a durable installed-payload generation or merged-prefix origin.
The same batch fixes native access flags and binds multi-read metadata queries
to one held object. Complete guest credential authorization, creation/mutation
and storage continuity still precede ownership/set-ID activation.

The [held operations batch](HELD-OPERATIONS-BATCH-2026-12-02.md) additionally
matches a pinned descriptor to an eager snapshot's retained members and exact
process-local snapshot token. Matching declaration digests do not identify the
same capture. This membership is independent of the caller's access route and
remains separate from current permission authority. Supported chmod, flags and
attribute mutations retain one native target through the operation; their
native checks remain in force. The subsequent reviewed XNU ancestor-resolution
unit retains each searched ancestor, symlink and final object, including a
duplicated cwd/dirfd input. It transfers the final object without reopening its
path. That change establishes retained-object traversal, not a complete guest
filesystem authority or an atomic snapshot of a changing namespace.

The [payload and lifecycle batch](PAYLOAD-LIFECYCLE-BATCH-2026-12-03.md) adds an
optional full-install content record tied to the declaration generation. A
caller-supplied read-only member descriptor and the exact snapshot token can
produce an installer-matching sealed copy. Verification hashes that copy after
sealing; the original native inode stays mutable. This supplies retained bytes
for a later authorized operation, not current permission authority, freshness,
persistent prefix origin or set-ID eligibility. The install graph now explicitly
orders shutdown, base aliases, component files, catalogs and payload recording
under CMake 3.14's `CMP0082 NEW` policy.

Native backing ownership is separate from guest ownership. The earlier proposed
projection from host owners to guest owners is not the selected source for
managed-image metadata: the user's explicit installation-declaration choice
requires authored guest UID/GID/mode values and coherent guest creation records.
A native owner mapping may instead be a backing-access mechanism, provided its
actual scope is measured and it grants no authority over arbitrary host exports.
Neither a native mapping nor matching file contents can create a guest ownership
record or admit an existing prefix.

Reuse the existing storage path while measuring its limitations. In the sixth
candidate, ordinary persistence passed 27 preparation and 16 post-restart
checks. The copy-up fixture instead observed guest ownership `1001:1001` for a
trusted lower object that requires `0:0`. It stopped before opening for write or
mutating that object. An absent upper object therefore does not independently
demonstrate a copy-up failure.

The remaining milestone 1 guest experiment must establish that lower object's guest
ownership through the general interface, retain the existing assertion, then
exercise the permitted ordinary-user write and verify changed upper bytes,
unchanged lower bytes, guest ownership and restart persistence. Preserve the
passing ordinary persistence case. The later native experiment and development
record component below now supply bounded key and metadata evidence; they do
not supply this public guest operation or migration result. See
[FILESYSTEM-BACKEND.md](FILESYSTEM-BACKEND.md).

The separate [native backing-access experiment](NATIVE-BACKING-ACCESS-RESULTS-2026-12-02.md)
now measures one access arrangement on ext4 with kernel `7.0.0-1020-azure`:
a read-only lower clone mapping native owner `0` to caller `1001`, with the
ordinary upper/work ownership unchanged. The mapped lane passed all 11 controls
and observed all eight access features, including restrictive reads, directory
search and copy-up to a caller-owned upper. Its 13-control unmapped baseline
retained the expected denials. Original sources and native host fixtures remained
unchanged; mode-zero, unmapped-owner and private host controls stayed denied.
This is a bounded native capability result, not a production mount selection,
guest metadata source or general native DAC override. Coherent guest operation
authorization and the remaining object/generation contracts precede activation.

The 3 December [filesystem assessment](FILESYSTEM-AUTHORITY-ASSESSMENT-2026-12-03.md)
selects a fresh indexed managed-volume engine for development. Its
[corrected native discriminator](MANAGED-VOLUME-BACKEND-RESULTS-2026-12-03.md)
measured all 27 fixed requirements: 25 passed and two metadata requirements
failed. Full opaque handles and the specified alias/data relationships survived
copy-up, rename and remount, but a symlink's native link count changed from one
to two. The original requirements and failed result remain intact. Guest logical
link counts therefore need explicit namespace accounting alongside the authored
UID/GID/mode records; native metadata cannot be adopted as the complete guest
view. The existing production backend remains unchanged and unqualified.

The reviewed [development operation and record component](FILESYSTEM-AUTHORITY-RESULTS-2026-12-03.md)
now combines explicit guest metadata, actual retained native objects, full opaque
object keys, managed namespace edges and logical link accounting. Query, access,
open, data operations, creation and namespace mutations use that same state.
The component retains unlinked objects, records content revisions, poisons
uncertain mutations, and supports explicit orderly close and re-admission after
full namespace reconciliation. Every edge, alias and moved descendant must fit
the shared path and depth bounds before native mutation. Its 204 controls include
actual native operations and a fresh-exec resume; representation/accounting seams
are labeled separately. Production activation returns `EOPNOTSUPP`. It does not
yet join the installer, managed OverlayFS mount, public syscall adapters,
credential sampling or executable handoff, and it provides no crash recovery.

Installation generations must also be independent of the mutable installed
tree. The selected publication design requires an explicit root declaration,
complete namespace and ancestor coverage, declared alias groups, fresh copied
payload inodes and append-only generation publication. Old generations remain
available to their existing volumes. Publishing a new generation cannot replace
the lower image beneath an existing indexed upper. A fixed native backing policy
is separate from the guest metadata, and its runtime access arrangement still
requires its own native evidence. Current partial catalogs cannot satisfy this
complete-generation input contract.

The [standalone image publisher](IMAGE-GENERATION-RESULTS-2026-12-03.md) implements
this copy/publication unit with nonwritable live object pins, a held and named
staging-root check, atomic no-replace publication, and explicit uncertain-outcome
retention. Its 38 controls exercise the untrusted development API. The later
[actual native execution](NATIVE-PUBLICATION-AND-FID-RESULTS-2026-12-03.md), bound
to root `2ca800ab`, passed 18/18 production-publication observations and 27/27
identity-only FID requirements on two separate workers. They did not share one
installed generation or mounted runtime. Complete normal installation input,
generation selection and the runtime backing-access join remain requirements.

The [retained-mutation composition](MUTATION-AND-AUTHORING-RESULTS-2026-12-03.md)
connects internal pathname consumers to the shared authority mutation cores and
revalidates selected source/destination identities under the mutation lock.
Direct tools and nested framework resources now supply more explicit metadata;
normal-image coverage remains incomplete. The subsequent
[generation and installation composition](GENERATION-AND-INSTALLATION-RESULTS-2026-12-03.md)
adds the actual published-generation reader and a fresh read-only development
authority bound to its exact retained tree. It also authors selected libraries
and explicitly owned shared framework objects. The development reader does not
establish protected immutable backing, typed generation resume or runtime
selection. Managed startup and authenticated public adapters remain required.
Process default cwd, guest umask, optional Thread cwd and registered retained
descriptor identities must join that admission; a credential snapshot alone
cannot supply it.

## Server credential authority and existing lifecycle boundaries

The existing darlingserver `Process` interface owns guest credential decisions.
Its task credential fields and Process group storage form one logical state;
physical relocation of every field is not a prerequisite. Libc, syscall
adapters and the loader consume this authority rather than maintaining separate
authoritative copies.

The [pending-registration cleanup increment](PAYLOAD-LIFECYCLE-BATCH-2026-12-03.md)
creates the shared Process owner and cleanup dispatch before native task
acquisition. Registry reserves all index slots first, hands out a non-reused
identity before task creation, and publishes only after initialization and
monitor installation. An unpublished task retains its Process context until
actual final disposal. A prestarted, narrowly scoped kernel cleanup worker uses
prepared jobs and a reusable native queue slot; rollback posting does not depend
on general `kernelAsync` allocation. This ownership repair changes no fork-time
snapshot rule or credential transition formula.

Fork inheritance must be a coherent snapshot tied to the actual fork boundary,
installed before the child's first guest-visible operation. Reuse native_fork,
child check-in and the existing vfork/posix_spawn paths. Reading the parent's
later state at child check-in does not establish fork-time inheritance.

The accepted lifecycle refinement separates replacement main-thread registration
from successful loader completion. Exact-attempt registration prepares the new
task without applying the ordinary exec saved-ID effect; completion after image,
code-signing and stack preparation commits that existing effect immediately
before guest entry. Returned native exec failure retains the previous image and
committed credentials. Failure after native replacement cannot resume that old
address space. Preserve real IDs, supplementary groups and the native host
boundary according to the public contracts. See the
[lifecycle record](LIFECYCLE-TRANSITIONS-2026-12-02.md) and subsequent
[direct-source handoff](EXEC-IMAGE-HANDOFF-2026-12-02.md).

The later protocol-3 batch adds exact-attempt cancellation acknowledgement after
returning failure, with the listener retained as fallback. The caller restores
its prior native signal mask and preserves borrowed lifetime-descriptor flags.
These locally tested changes require matched components and restart; they do
not supply the independent guest transition witness.

The [credential completion suite](credential-completion/README.md) and existing
group, paired-ID and privilege suites remain independent evidence. Their eighth
candidate entry failures did not execute the transition bodies or distinguish
between alternative lifecycle implementations. On 3 December the user explicitly
approved saved-ID development and delegated architecture choice. The
[approved development rule](SAVED-ID-DEVELOPMENT-RESULTS-2026-12-03.md) now binds
the paired-ID server operation, public adapters and independent guest fixture.
The [historical native review](credential-pairs/SAVED-ID-REVIEW.md) remains
unchanged as evidence of its measured scope and uncertainties. The new decision
authorizes development; it supplies no missing guest observation.

The current child-independence test changes the parent only after `fork()` has
returned, which the selected path defers until child check-in. The malformed
binary exec case also does not prepare a managed-image replacement. Preserve
those useful tests, but require the separate
[transition-boundary cases](credential-completion/TRANSITION-BOUNDARIES.md)
before claiming actual fork capture or managed-exec commit/cancellation coverage.
The [fork-only producer](credential-boundaries/README.md) now supplies a separate
controlled experiment, whose guest entry, native ordering and cleanup all need
actual evidence. The eighth candidate rejected guest entry before attachment;
it supplied no fork-ordering observation. Its partial outputs cannot fill the
full gate. The managed-exec transaction witness remains missing milestone 2 work;
host models, returned-call checks and prefix startup/shutdown results cannot
fill it.

The reviewed [scoped Thread admission unit](IMPERSONATION-ADMISSION-RESULTS-2026-12-03.md)
keeps fresh borrowing separate from an already admitted native use. Death,
release submission and disposal refuse fresh admission; nested scopes restore
the previous admitted context without re-admitting it. Owned reservations and
prepared wakes preserve unrelated public deferral and running-state observers.
Late work after disposal is discarded while a dead Thread's active call can
still finish. The three MachPort callers contain refusal with their existing
wire outcomes. Host controls cover the real production bodies and explicit
native/dispatch seams; linked-server execution, broader channel teardown,
ordinary active-call wake allocation and selected-task birth/exec coordination
remain separate.

## Account lookup, OpenDirectory and PAM

| Layer | Responsibility |
|---|---|
| Libinfo providers and source selection | Account/group data, lookup, enumeration and directory group discovery. Ordinary account APIs use this layer directly. |
| CFOpenDirectory local/search nodes | Framework records, queries and membership through Libinfo. |
| pam_opendirectory and service configuration | Authentication and account checks through the existing framework path; credential/session behavior through their existing PAM interfaces. |
| Guest credential layer | Installed process IDs and supplementary groups. Discovery of groups does not itself install them. |
| Unchanged upstream sudo | Consume these general interfaces, with no private account or permission bypass. |

The current CFOpenDirectory local implementation already uses Libinfo. Keep that
direction and qualify the existing path before considering a new account
service. Account lookup and a same-user PAM account transaction can be tested
from ordinary guest entry independently of set-ID authentication. They cannot
qualify passwords, credential establishment, sessions, intended privileged file
metadata, or actual sudo authentication. Those existing gates remain required.

Account fixtures must stay inside owned disposable prefixes, use the existing
account formats, preserve native ownership and restore original objects after a
verified shutdown. Source/runtime receipts, real module dependencies and
before/after input equality bind the results to the candidate. Never use host
password data or add a successful fallback for a missing account backend.
Reentrant passwd/group APIs must retain caller-owned records and buffers across
concurrent lookups. Buffer tests use valid bounded storage, inspect only the
documented `ERANGE` and exterior guards after an insufficient-buffer error, and
retry with full storage. Directory lookup must not mutate installed groups.
The [Libinfo follow-up](account-contracts/LIBINFO-FOLLOWUP.md) records selected
source findings that remain separate from these bounded passing cases.

## Delivery and composition

The existing CLI component remains the package owner. Its default stays the shim
until the explicit qualified-stage selection verifies every earlier required
gate, the live source/runtime and the sealed system inventory. That producer
selects the unchanged upstream payload; it supplies no exemption from native
package archive or package-manager lifecycle acceptance.

Normal-path execution/restoration and native package install, upgrade, remove
and rollback are separate evidence. Temporary host file transactions do not
establish package-manager behavior. New ordinary-account results also cannot
substitute for the full authentication and command tests during delivery.

The combined native/guest Debian build uses one recipe-generated source version
and derives a compatible CLI subset from the finished dependency metadata.
Package runtime bytes receive their own archive-derived expectation. They do
not inherit qualification from the source-installed runtime or permit its
original receipt to be rewritten. External native dependencies, an authentic
prior baseline, and execution against the actually installed package set remain
independent lifecycle requirements.

Every newly composed implementation needs an exact candidate, fresh build and
experiment, and evidence produced inside its owning phase before sealing. Keep
the previous failed and absent results intact. This continuation includes
milestone 1 implementation; saved-ID review remains milestone 2, account/PAM
work milestone 4, and native packaging milestone 5. The recovered scope and
new local evidence are recorded in [CONTINUATION-2026-12-02.md](CONTINUATION-2026-12-02.md).
No upstream submission or message
follows from this working design or a partial ledger.

## Provenance

The user supplied the architecture proposal and subsequent integration review.
The public design anchors include the historical
[real-sudo roadmap](https://github.com/darlinghq/darling/issues/711),
[shared syscall entry points](https://docs.darlinghq.org/internals/basics/system-call-emulation.html),
[darlingserver architecture](https://docs.darlinghq.org/internals/darlingserver/index.html),
[startup modes](https://github.com/darlinghq/darlingserver/pull/64), and
[same-user PAM account case](https://github.com/darlinghq/darling-pam_modules/issues/3).
The recorded source cohort and local test contracts provide the implementation
references. These sources support the extension points; they do not constitute
approval of a persistent metadata format, host projection or undocumented
credential rule. No restricted source or binary instruction inspection informed
this alignment.
