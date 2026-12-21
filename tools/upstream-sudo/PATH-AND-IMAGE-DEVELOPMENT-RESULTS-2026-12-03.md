# Retained paths, authored image envelopes, and native candidates

This composition adds reviewed retained pathname operations, an authored
complete-envelope producer, and two independent bounded native controls.
**The unchanged-upstream-sudo replacement remains NOT_QUALIFIED.** The last
complete guest result is still candidate 18: nine passed, ten failed and five
not run. No new guest or full Darling build is represented here.

## Exact development composition

The retained-path server implementation was first published as
[`c5f028e79402a8155c0c9f30e13d1a9788228465`](https://github.com/burdettadam/darlingserver/commit/c5f028e79402a8155c0c9f30e13d1a9788228465),
tree `3deda8ac262a08a05fe655ec08135db7e4be4b67`, on the existing
`work/sudo-runtime-foundations` fork branch. XNU remains at
`59c72a5cbc6a9e666aa321ad0177ed15878c06eb`. The
[server publication receipt](local-evidence/path-image-composition-2026-12-03/server-publication.json)
binds the fourteen reviewed files and the expected parent.

The current composition selects the subsequent header correction
[`d1862bba016dc796f13343f98f78fb45390ae612`](https://github.com/burdettadam/darlingserver/commit/d1862bba016dc796f13343f98f78fb45390ae612),
tree `ff0ab5893f9addb81d5d78d10438de62a3f2b9a1`. Its
[publication](local-evidence/filesystem-path-enum-2026-12-03/publication.json) and
[independent review](local-evidence/filesystem-path-enum-2026-12-03/independent-review.json)
record the exact seven-file follow-up.

The [combined local receipt](local-evidence/path-image-composition-2026-12-03/focused/report.json)
records **45/45 drivers passed in 104.988 seconds**. All **1,096 scoped source
files** remained unchanged: 230 root, 308 server, and 558 XNU. The run used root
HEAD `791ed6fc6d407308c826287540df94df95e9fdd3` with the recorded working-tree
changes and the already-published server commit above. Subsequent root
publication composes those bytes; it is not the HEAD at which the run began.

Source-before and source-after both have SHA-256
`8f90f0699ba4b00dfe755af1007c97653ed3afb4fd2bb8291c310a6488b16a16`.
The [composition index](local-evidence/path-image-composition-2026-12-03/index.json)
binds 57 evidence files totaling 725,582 bytes, SHA-256
`a272392f2b739e49574e7e6c66846a802a94a63f5690185f3c1c56acca2c9915`.

The two new root registrations were configured from their exact actual CMake
blocks and executed in an isolated project: **2/2 passed**, covering 34 envelope
controls and 17 native-fixture host controls. This is not a complete Darling
configure. Acceptance passed **75/75**. Future full compositions require
**175 unique host names**: the unchanged historical 128 plus 47 component names.
The independent 35-recipe requirement for each layout remains unchanged; the
standalone configuration still excludes its two opt-in input/build cases.

## Retained pathname component

`PathContext` holds the managed root and cwd; `PathResolver` selects that root
for absolute paths and a retained cwd or dirfd for relative paths. It evaluates
components in order, so a missing or denied prefix cannot disappear through
lexical normalization. Search uses current real or effective credentials as
requested by the operation. Relative symlinks start from their containing
directory, absolute links restart at the managed root, and root `..` clamps.

The retained route checks directories actually traversed. A retained cwd or
dirfd can therefore remain usable after an untraversed upper ancestor loses
permission. An absolute walk through that ancestor still fails. The existing
component-name APIs preserve their documented conservative whole-ancestry
checks. The new route is an interface extension, not a reinterpretation of an
earlier passing contract.

Current recorded parents are compared with their actual native identities, so
managed rename updates `..` without a cached pathname stack. Removed retained
directories remain inspectable as `.`; an unrecorded former parent produces
`EOPNOTSUPP`. Final links support follow, retain and reject policies; trailing
directory requirements and missing-final selection are explicit. Selecting a
missing final name grants no creation rights.

Selected regular-file opens recheck parent search, final permissions and the
complete expected object key under the volume lock. Managed replacement
returns `ESTALE`, and absence returns `ENOENT`. The component exports no raw
native descriptor. Individual authority operations serialize; the entire
multi-component walk is not an atomic namespace snapshot.

The [frozen evidence](local-evidence/filesystem-path-2026-12-03/bundle-index.json)
preserves 157 passing current path controls, two passing real CTest targets,
all 204 earlier authority controls, and the exact published-baseline comparison.
That comparator builds successfully at `46ca29c`, passes five of seven checks,
and fails the two new retained-route expectations with actual `EACCES` results.
The corrected route passes them while preserving the old interface's refusal.
ASan/UBSan passed all 157 controls with leak scanning explicitly disabled. Six
symlink-substitution cases are labeled language-only, including the empty-link
case that the ordinary Linux fixture cannot create natively.

Production activation remains `EOPNOTSUPP`. Public process/RPC authentication,
full namespace/create flags, altered roots, mount routing and complete descriptor
adapters remain separate work. The internal bounds and exact-byte names are
explicit component policies, not full target-version filesystem qualification.

### Header integration correction

A later combined-header audit found that the new resolver and the existing native
object API both declared `Filesystem::FinalSymlink` with incompatible members.
The 45-driver cohort above did not compile those two headers together. Its
original 190-entry prepared root tree was withheld and remains recorded as a
superseded candidate; no root ref ever selected it.

The correction names the new type `PathFinalSymlink`, preserving the existing
native `FinalSymlink::{Follow,NoFollow}` interface. The existing context control
now includes both headers and three compile-time assertions. The identical
combined-header translation unit fails against exact published `c5f028e` and
passes the corrected source. This is a compile-time regression, not an inferred
runtime failure. The corrected standalone controls again pass 50+107, and the
actual two CTests pass. The assertions add no runtime-control count.

The authority implementation, native object API and registrations are unchanged;
the earlier 204 authority controls remain historical evidence. No complete
45-driver rerun or new sanitizer result is claimed for this mechanical rename.
The [correction evidence](local-evidence/filesystem-path-enum-2026-12-03/index.json)
preserves exact sources, compiler output, controls, the superseded root manifest
and its blocked independent review.

## Authored complete-image envelope

The new [producer](../install/complete-image-envelope.py) fills the input step
between completed installation staging and the existing append-only generation
publisher. Its [CMake module](../../cmake/darling_complete_image.cmake) generates
an unverified authored plan with mandatory root UID/GID/mode, exact components,
the catalog-generation digest, and explicitly declared regular alias groups.

Completion requires exact tree coverage, every directory ancestor, every regular
payload, literal symlink targets and exact actual alias topology. Intended guest
metadata comes from the authored plan and catalogs; native fields only validate
objects, ownership and topology. Existing partial catalogs are not rewritten or
promoted by assumption.

The producer retains input descriptors and rechecks names, membership and bytes
around a no-replace publication of `image.json`. Pre-attempt cleanup removes only
the pending object still belonging to this writer. Once rename has been
attempted, uncertain output is retained. A post-publication failure never reports
completion. The existing publisher independently applies its protection and
publication rules when consuming the result.

All 34 controls pass, including actual CMake configure/install, envelope
completion and consumption by the existing explicitly untrusted development
publisher. The [independent review](local-evidence/path-image-composition-2026-12-03/independent-reviews.json)
verified all six authored files, three dependencies and five indexed evidence
files. The [coverage inventory](../install/complete-image-coverage-2026-12-03.md)
binds 452 CMake sources plus two supporting sources at historical root `791ed6f`.
It identifies 47 literal declarations, nine framework templates, fourteen
required undeclared ancestors and thirteen unresolved installation mechanisms.
Normal-image completeness remains false.

## Native-root publisher candidate

The [native publication control](image-generation-native/README.md) invokes the
actual production CLI using exact source-bound program copies in a fresh private
root-owned fixture. It observes explicit metadata, private backing modes, fresh
inodes, declared aliases, literal symlinks, source independence, and retention of
two distinct generations. A real dropped-credential actor must be denied access;
its credentials and capabilities are observed independently before release.

The controller requires the fixed public fork, branch and workflow, compares
source and tools before and after execution, and requires all eighteen native
features plus terminal child observations and confirmed bounded fixture cleanup.
It performs no mount, installation replacement, selection or runtime activation.

The exact first unpublished harness allowed a CLI child to survive its parent's
death. A real ordinary-process discriminator preserves that failure. The
corrected helper binds children to their parent before ordinary exec, installs
the actor's binding after credential changes, observes termination through
pidfds and reaps its children. Both comparison runs ultimately reaped their
actual child; only the corrected implementation passed the required lifetime
observation. All seventeen host controls pass. Synthetic receipts test validator
refusals only and cannot supply native publication evidence.

The [independent native-fixture review](local-evidence/path-image-composition-2026-12-03/native-publication-independent-review.json)
approved its exact frozen source. **Actual production publication remains
unmeasured at this candidate checkpoint.**

## Indexed identity-only candidate

The existing export-profile experiment and all 24 historical evidence files
remain unchanged. Replaying its corrected 61-record receipt still produces
**25 passed / 2 failed**. The two failures concern a copied symlink's link count
changing from one to two across remount.

The Linux maintainers' [indexed non-directory link-count fix](https://lists.openwall.net/linux-cve-announce/2026/11/19/89)
describes a matching mechanism under `nfs_export=on`. This is a causal inference
from the observed signature, not proof of the runner's patch inventory or of
other effects described in that announcement. The experiment never calls
`open_by_handle_at`.

The new closed `indexed-fid` profile requests `index=on,nfs_export=off` and captures
identity-only handles with exactly `AT_EMPTY_PATH | AT_HANDLE_FID`. All other
fixed options and operations remain the same. The public
[identity-only handle change](https://git.zx2c4.com/wireguard-linux/commit/fs/overlayfs?h=devel&id=16aac5ad1fa94894b798dd522c5c3a6a0628d7f0)
supports testing stable identifiers without decoding handles or enabling export.
The candidate has no arbitrary mount flags, adaptive retries or fallback.

Independent review verified 64 passing ordinary controls, the exact four-file
freeze, all 17 candidate evidence files, the unchanged 27-feature evaluator and
the unchanged historical result. Every actual capture records the flags used;
profile, branch and workflow are explicitly bound. The default export profile
and its original workflow remain available. **All 27 requirements must still
pass in a real native execution before this profile can support a later design
decision.** The server's capture profile has not been switched by this unit.

## Hosted scope and retained boundaries

The combined workflow runs publisher and identity controls as independent jobs
on separate standard public Ubuntu 26.04 runners using the existing
`ci-approval` environment. It uses fixed deadlines, no caches, no artifact
uploads, no package installation and no paid infrastructure. Logs preserve each
job's own result; one success cannot cover the other job's failure.

The retained [automatic-review boundaries](CONTINUATION-APPROVED-DEVELOPMENT-2026-12-03.md#automatic-review-boundary-and-protected-refs)
still exclude the rejected libkqueue process-event receipt and native StackPool
failure-handling follow-ons. Neither was retried, rerouted, inspected or included.
Protected integration and PR #2831 refs remain outside all publication requests.
No upstream messages, issues, comments or pull requests were created.
