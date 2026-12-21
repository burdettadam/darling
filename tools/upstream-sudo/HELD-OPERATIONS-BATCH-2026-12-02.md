# Held filesystem operations and registration ownership — 2 December 2026

This continues the [installation/filesystem batch](INSTALLATION-FILESYSTEM-BATCH-2026-12-02.md)
with changes in the existing XNU adapters and darlingserver authority. The
accepted metadata source remains explicit installation-supplied guest UID,
GID and mode. No native owner projection or guest set-ID activation is added.

The component bases are server `32965c9cfba4bb11ce6ad562119355622b7e70fd` and
XNU `e39b5e105585acce056704e99ab84028bd4790b5`. The root base before composition
is `e0f76d8b6dbedfd2ec041c5e3163b1878ca1e874`. Source manifests and exact
published gitlinks identify the subsequent tested composition; older complete
CI results continue to belong to their own source revisions.

| Published component | Commit |
| --- | --- |
| darlingserver | `50b8925be31f7dd2c296d901dec188fa9a2a3028` |
| XNU | `25f43c3bf5ae3bbc837f00470883e3bafe9e48b1` |

## Installation membership tied to a retained snapshot

The server can now look up installation membership using an already-open
descriptor. It first pins the borrowed descriptor, then compares its native
mount/device/inode identity against the eager snapshot's retained members.
Both references stay open throughout the comparison. A different name for the
same hard-linked object may match; a pathname, similar contents, native owner
or inode number without its retained lifetime cannot supply membership.

Each eager snapshot has an opaque shared lifetime token. The declaration digest
continues to describe declaration content, while the token identifies this
particular capture. Two loads with equal digests have different tokens. A move
preserves the token; a returned binding and token can outlive the original
snapshot without retaining every other member descriptor. The token is internal
process-local identity, not serialized authority or authentication.

`lookup` requires that exact token and returns a duplicate of the stored
path-only member, with the explicit declaration, digest and historical
protected-input observation. An input descriptor's read/write privileges are
not transferred to the result. Errors preserve the entire previous output.
Lazy/unavailable input returns `ENODATA`, a missing token `EINVAL`, a different
instance `ESTALE`, and an unmatched object `ENOENT`; native descriptor/stat and
allocation errors remain explicit. The merged overlay and unrelated upper/host
objects do not acquire lower membership.

This is a source-bound input for a future operation decision. It does not
authorize the caller's access route, assert immutable payload bytes or persistent
prefix origin, or turn the declared owner into a permission grant. See the
[server contract and controls](../../src/external/darlingserver/tests/guest-metadata.md).

## One retained target for metadata changes

The shared native metadata helper now carries one owned descriptor through
`chmod`/`fchmodat`, `chflags`/`fchflags` and the supported `setattrlist` variants.
Path calls obtain the existing resolver's object; descriptor calls duplicate
their input once. Renaming, replacing or unlinking the diagnostic pathname, or
reusing the caller's descriptor after duplication, does not redirect the later
metadata changes to another inode.

The former no-follow chmod path discarded native lookup errors and could
classify one pathname target before changing another. Errors now propagate
through the ordinary Darwin translation, and unsupported flag combinations are
rejected. A symlink mode that the native backing cannot store returns filesystem
`ENOTSUP`; it no longer reports success without changing anything or follows the
link to change another object.

`setattrlist` copies packed scalars into aligned local storage, validates the
bitmap, supplied buffer and every requested field before its first write, and
updates access/modification times together. Invalid later timestamps cannot
follow an earlier timestamp mutation. A requested mode is still a separate
native operation: a later permission or I/O failure can leave a partial request.
No multi-attribute transaction or rollback is claimed.

Ordinary descriptors use native descriptor operations. Path-only descriptors
use supported empty-path calls; an older-kernel proc-fd fallback is permitted
only where it cannot follow a held symlink to another object. BSD flags keep
the existing user-xattr representation and native access restrictions. The
change does not implement immutable/append enforcement, guest flag privilege,
ACL storage or guest owner/group mutation.

The compatibility resolver also rejects truncated symbolic-link text and
reports expanded-path overflow as `ENAMETOOLONG`. Long nested targets use one
bounded native scratch mapping, released on success or error, instead of
multiplying large stack frames or adding a higher-layer allocator dependency.
Its final object is retained;
its intermediate pathname walk remains a separate ancestor-continuity problem.
The [mutation controls](../../src/external/xnu/darling/tests/metadata-mutations/README.md)
exercise actual native objects, replacements and older-kernel error paths.

## Registry construction and publication

Registry factories previously used a per-entry-type thread-local boolean for
reentrant lookups. A throwing factory left that boolean set, causing later
lookups on that thread to bypass locking. The boolean also bypassed locks on
other Registry instances and lost outer factory state after nested calls.

An allocation-free scope stack now records the actual locked instances and
restores the previous state on every exit. Legitimate same-instance lookups
remain reentrant; other instances acquire their own locks. Registration prepares
all three potentially allocating index slots before changing existing mappings
or identity. Failure erases only newly created slots, preserving prior mappings,
the candidate identity and the identity counter. Publication then uses the
existing scalar identity setter and nonallocating shared-pointer assignments.

Candidate and displaced owners outlive the publication lock, so their destruction
can safely enter an ordinary registry lookup. Existing replacement behavior is
preserved. External side effects inside an arbitrary factory are not rolled
back. See [Registry controls](../../src/external/darlingserver/tests/registry.md).

## Process lifetime descriptor transfer

The registration path now transfers a lifetime descriptor through a move-owned
`FD`, rather than releasing Message ownership into a raw integer before
`make_shared<Process>` can allocate. The constructor also guards a newly opened
pidfd locally before allocating its shared FD owner. Allocation failure at either
boundary therefore closes the descriptor; successful transfer leaves one
intended lifetime owner. The existing constructor and Call controls use the
real FD implementation to exercise these ownership boundaries.

This fixes descriptor ownership only. An unpublished duct-tape task still needs
a separate two-phase ownership and cleanup-dispatch design: its raw Process
context must stay alive through final asynchronous task disposal, including
allocation failure. No partial cleanup scheme, unauthenticated fork inheritance
or new saved-ID rule is introduced here.

## Bounded native installation control

Four earlier attempts remain recorded in
[the installation batch report](INSTALLATION-FILESYSTEM-BATCH-2026-12-02.md):
two prerequisite tool failures, a strict compile failure, and a native fixture
parent refusal before fixture creation. None established a protected snapshot.
The next control uses Ubuntu's protected system CMake, fortified strict
compilation and a fresh fixed subtree beneath `/usr/lib`. It records that
parent's actual native owner, mode and filesystem and keeps every original
input/ancestor protection requirement.

The native control now also exercises retained-instance descriptor membership
and rejects merged-overlay membership. It still contains no guest build or
guest execution. A local compile or refusal result cannot fill its positive
native gate. Every hosted result must identify its exact commit, component pin,
tool/runtime inventory, receipts and cleanup outcome.

That [fifth native execution](NATIVE-INSTALLATION-PROTECTION-RESULTS-2026-12-02.md)
passed on root `11c9d069a30a6fcc364b5cbef4974bfd1331ff64` and server `50b8925b`.
It observed the actual protected production snapshot, retained-instance
membership, all mandatory rejection paths, real ID-mapped mount refusal,
all-child reaping and verified fixture removal. The FUSE-specific fixture was
not run. Workflow timestamps span 34 seconds; no full Darling build or guest
ran. The native result does not activate guest owners or set-ID policy.

## Local validation

The composed `filesystem` and `exec` profiles passed **14/14 direct drivers in
14.863 seconds**, from 23:13:53 to 23:14:08 MST on 2 December. All **850 scoped
source objects** were unchanged during the run. This includes the new membership,
mutation, registry and lifetime controls and the affected existing filesystem,
Process, constructor, transport and loader controls. The unrelated declaration
producer profile was not repeated. The root acceptance controls passed all
**71 tests** in 3.351 seconds.

| Focused evidence | Result |
| --- | --- |
| Server declaration/membership reader | 220 controls passed, including 23 new membership/lifetime controls; ASan/UBSan also passed |
| Held metadata mutations | 149 controls passed natively and under ASan/UBSan |
| Existing shared pathname and held-statfs driver | 110 + 6 controls passed |
| Registry | 56 controls passed with UBSan and ASan/UBSan |
| Process constructor and Call lifetime handoff | 26 + 12 controls passed with ASan/UBSan |
| Seven adjacent Call fixtures | 208 controls passed with UBSan |
| New CTest registrations | Registry 1/1 and metadata mutations 1/1 passed; only the relevant targets were built/run |
| Final native control compiled locally | Fortified strict real-source compile and seven ordinary refusal cases passed in 6.632 seconds; positive native execution was not run locally |

Leak detection was disabled for the retained ASan runs. The unchanged published
sources fail the same targeted fixtures: Registry reports 44 failed assertions
out of 56; mutation regression controls report 18 failures out of 19; constructor
ownership reports two failures and Call ownership one. These counts include
consequences of preceding failures and are not independent defect counts. The
historical comparisons, sanitizers, CTest output and exact commands remain
separate from the final composed record.

The [evidence index](local-evidence/held-operations-2026-12-02/index.json) binds
the retained records and logs. Composed report SHA-256:
`1484178738dcede336318676f75bb6bc18330ad90fd1c19582e849797bc8d1f5`.
Both composed source-manifest SHA-256 values:
`bbcf01d10c0411161f6bdb407be3a109dc9f3b159c663d3ccc882a175c8c8448`.
The earlier Registry sanitizer record predates unrelated changes to its shared
driver/CMake file for the FD controls; its actual Registry header and fixture
remain unchanged, and the composed run and new CTest use the final files.

## Qualification and remaining contracts

Future full compositions require **150 unique host test names**, adding
`darlingserver_registry` and `xnu_metadata_mutations` without replacing an earlier
case. The focused runner provides fifteen direct drivers in its three profiles.
The unchanged declaration producer need not be rerun for every filesystem or
registration increment.

The latest complete guest composition remains
[candidate 18](EIGHTEENTH-CANDIDATE-RESULTS.md): **9 passed, 10 failed, 5 not-run
gates; NOT_QUALIFIED**. Its full build, 146 required hosts and two 32-case sudo
recipe suites are evidence for that older composition. This batch does not
rewrite that ledger or qualify delivery, package lifecycle or ordinary-caller
sudo.

The remaining implementation contracts include payload generation/admission,
protected creation receipts and existing-prefix migration, alias/copy-up/restart
continuity, shared ancestor and operation authorization with Process credentials,
and authenticated native fork capture before the first guest operation.
The saved-ID pair rule still requires permitted behavioral evidence and explicit
maintainer approval under AGENTS.md sections 3 and 10. The previously rejected
libkqueue repair remains paused; this batch neither retries nor routes around it.

Public API documentation linked in the component records, the project's own
interfaces, and standalone native controls informed these changes. No restricted
Apple implementation, upstream submission or application-specific behavior was
introduced. All publication and hosted execution remain on the public forks.
