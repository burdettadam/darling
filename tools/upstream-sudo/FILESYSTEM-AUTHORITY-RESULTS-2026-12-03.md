# Internal filesystem authority component — 2026-12-03

## Result

The bounded development component is implemented and independently reviewed.
The corrected source passes **204/204 internal controls** in ordinary and
AddressSanitizer/UBSan runs. Its **four actual registered CTests pass 4/4**,
covering the same 204 controls. The registered tests were built and executed
once; unrelated tests were not rerun.

The component retains actual native objects, associates complete opaque keys
with explicit metadata, accounts for managed namespace links, performs its
bounded file operations, persists atomic snapshots, and supports explicit
orderly restart. Production activation remains unavailable. This result does
not qualify a guest, package, installation, privileged operation, mounted
backend, or crash-recovery procedure.

The [evidence index](local-evidence/filesystem-authority-2026-12-03/index.json)
records SHA-256 and byte length for every bundled file. The
[final server manifest](local-evidence/filesystem-authority-2026-12-03/registration/frozen-files.json)
contains the exact fourteen server files, including both registrations. Its
SHA-256 is:

`3666ce54409f3e4751ed4df0c26fd5b1c1191e3abab61f72f952177548072d53`

The integration owner subsequently published the exact fourteen frozen files as
server commit `46ca29cc770a4b3866ac5b885e122ad2891343f2`, tree
`a333fe4a590c992f2426696d2e338a6761ec4ff4`, on the user's
`work/sudo-runtime-foundations` branch. The
[publication receipt](local-evidence/filesystem-authority-2026-12-03/publication-receipt.json)
records the verified file hashes and parent commit. Root composition and runtime
qualification remain separate steps.

## Component behavior and boundary

Identity includes explicit volume and generation IDs, native handle type,
length, and every opaque byte. Handle capture uses the retained object and a
single bounded `name_to_handle_at` call with `AT_EMPTY_PATH`. It has no inode,
path, owner, or alternate-API identity fallback. Live mount ID is not persisted
as object identity. The corrected local scratch runs captured actual native
handles for regular files, directories, and symlinks: type 1, eight bytes.

Root and every managed name need complete explicit metadata. Missing or
conflicting aliases, native-kind disagreement, invalid IDs, and malformed
records refuse. Native owner and mode never supply guest ownership defaults.
The store's SHA-256 digest detects corrupt bytes; it does not authenticate the
ordinary owner or create trusted metadata admission.

Supported internal operations include retained lookup/status, literal
readlink, access, regular opening and positional I/O, truncate, creation,
recorded chmod/chown, hardlink, rename with replacement, unlink, and empty
directory removal. Each takes a single component name relative to a retained
directory; no guest pathname interpreter is installed. All data writes remain
inside content-revision and recorded set-ID accounting. No raw writable data
descriptor is exported.

Parent-key/name/target-key edges account for the managed namespace. They never
replace identity. Regular and symlink link counts derive from those managed
edges; directory counts include immediate child directories. A real native
symlink hardlink outside the managed subtree, created before admission,
demonstrates native nlink 2 alongside one managed edge. Held references retain
the original admitted record and actual descriptor across final unlink,
replacement, and name reuse without re-encoding an unlinked handle.

A private store publishes complete bounded snapshots through file
synchronization, atomic rename, and directory synchronization. An active
session is persisted as unclean before operations. A failed or indeterminate
mutation poisons the live component: reads, status, lookup, access, mutations,
and clean close all refuse. Earlier successful native data/namespace mutations
are synchronized before their record commits.

Explicit close requires all issued references to retire and reconciles every
surviving managed native name, key, and kind. It reports failure before clean
rename, indeterminate acknowledgement after clean rename, or confirmed close
separately. An explicit development resume may revalidate a coherent observed
clean checkpoint after lost acknowledgement; that does not prove the earlier
close returned success or establish power-loss durability. File contents are
not authenticated by namespace reconciliation.

The full API contract, bounds, public interface sources, conservative
development policies, and unavailable semantics are documented in
[filesystem-authority.md](../../src/external/darlingserver/tests/filesystem-authority.md).
Special creation bits refuse; nonmember set-GID chmod refuses; literal symlink
creation has an explicit mode-0777 policy. These are labeled unqualified
component policies. Trusted-generation admission, native backing capability,
publisher protection, authenticated process adapters, public dirfd/path
compatibility, ACLs/flags, descriptor adoption, mmap, and exec remain outside
this unit.

## Independent review corrections and preserved evidence

### Opaque-key ordering

An early unpublished draft initialized directory link counts during the same
edge traversal that incremented child counts. Opaque-key order can oppose
tree depth and erase an earlier increment. The corrected code establishes all
directory baselines first and counts children separately.

The actual-body control uses explicitly synthetic opaque keys to force that
ordering. The archived draft passes **0/2** and the corrected body passes
**2/2**. It is an unpublished draft comparison, not a published Git baseline.
The [exact source and receipt](local-evidence/filesystem-authority-2026-12-03/unpublished-account-draft/discriminating-control.json)
are retained.

### Accumulated relative-path bound

The first reviewed candidate passed its original 174 controls but allowed
mutations to commit paths that its later native scanner rejected. Sixteen
255-byte directory names plus separators form a 4095-byte parent; adding a
one-byte child produces 4097 bytes. A moved directory can also fit while its
descendants exceed the limit.

The corrected record layer defines a shared 4096-byte maximum and validates
every edge and moved descendant. Create checks the existing parent path and
prospective name before native staging; link and rename validate before native
namespace mutation. Directory depth 65 also refuses before staging. Exactly
4096 bytes remains valid.

The same 30-control fixture uses actual native file operations and handles
against both versions. It also checks representation validation, encoder and
decoder refusal of an overlong graph with a valid digest, unchanged namespace,
staging and record state, continued use after refusal, and successful close and
resume.

| Exact source comparison | Passed | Failed |
|---|---:|---:|
| Archived eleven-file candidate | 9/30 | 21 |
| Corrected component | 30/30 | 0 |

The original candidate's full eleven files, original manifest and 174-control
evidence are preserved in
[pre-path-bound-candidate](local-evidence/filesystem-authority-2026-12-03/pre-path-bound-candidate/archive-receipt.json).
The [discriminating receipt](local-evidence/filesystem-authority-2026-12-03/path-bound-correction/discriminating-control.json)
binds the same controls to exact before/after source hashes. Independent final
review approved the corrected twelve-file manifest
`46a30d936e684f0d95d66dc8e0e72c8d1d08a9e2dec5511b7893b25e629f6436`.

## Verification and registration

| Control group | Passing controls |
|---|---:|
| Canonical records and actual store publication | 47 |
| Actual accounting body with reversed key ordering | 2 |
| Actual native component operations and failure behavior | 124 |
| Fresh-executable explicit resume | 1 |
| Accumulated path/depth boundaries | 30 |
| **Total** | **204** |

The [source-bound ordinary and sanitizer receipts](local-evidence/filesystem-authority-2026-12-03/path-bound-correction/final-runs.json)
record unchanged sources before and after both runs. Ordinary execution took
26.2 seconds including builds; ASan/UBSan took 48.3 seconds. Both passed all
204 controls.

LeakSanitizer itself cannot run under this traced execution environment. Its
[failed observation](local-evidence/filesystem-authority-2026-12-03/sanitized-controls.log)
is preserved. Successful sanitizer runs explicitly set `detect_leaks=0`; no
leak-scan success is claimed.

Actual registrations in server `tests/CMakeLists.txt` are:

| CTest name | Constituent controls |
|---|---:|
| `darlingserver_filesystem_records` | 47 |
| `darlingserver_filesystem_account` | 2 |
| `darlingserver_filesystem_authority` | 124 + 1 fresh-executable control |
| `darlingserver_filesystem_path_bound` | 30 |

All use the actual implementation and existing libcrypto/pthread dependencies.
The existing private-directory wrapper supplies fixtures where required. Each
registration has a 60-second timeout and fails on `FAIL` or `BLOCKED`; absent
native capability is never converted into success.

The [registration receipt](local-evidence/filesystem-authority-2026-12-03/registration/receipt.json)
preserves configure/build commands, exact discovered names, full CTest output,
source hashes and the base server commit
`5fe02e1f8ee25f76b2b8cd4d40672e728da06459`. The four selected CTests ran once and
passed in 0.90 seconds after their selected builds. The collector originally
expected an older CTest summary sentence; it was corrected from the already
saved successful output, with no test rerun. That distinction is preserved in
[collector-note.json](local-evidence/filesystem-authority-2026-12-03/registration/collector-note.json).

The single aggregate standalone entry is
`tests/run-host.sh filesystem_authority`, delegating to the existing
`tests/run-filesystem-authority.sh`. Its dispatcher received syntax verification
and review; the previously source-bound standalone runs were not duplicated.
The approved production and control files remain byte-identical. Subsequent
changes are limited to the allowed documentation/receipt additions and the
two test-registration files. No production executable or startup hook was
added.

## Existing native result remains unchanged

The separate corrected hosted managed-volume discriminator remains **25/27**,
with both required symlink-nlink metadata failures retained:

- `native_modes_and_owners_preserved_across_remount`
- `native_object_metadata_matches_fixed_operations`

That result is bound to source
`9729c2a19a191e4065b97828339d4b5dbf9f03db`, run `47093639026:1`, job
`144208765685`, in the
[existing hosted evidence](local-evidence/managed-volume-backend-2026-12-03/hosted-corrected/index.json).
Logical namespace accounting in this component does not change or waive either
native requirement. The local component controls do not claim OverlayFS
copy-up/remount measurement or complete installation authority.
