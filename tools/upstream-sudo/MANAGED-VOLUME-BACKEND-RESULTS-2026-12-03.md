# Managed-volume backend observations — 3 December 2026

**The candidate is not admitted and replacement remains NOT_QUALIFIED.** This
report records a separate fixed native indexed-OverlayFS experiment. It does
not replace the earlier index-disabled alias-divergence result, the latest full
guest ledger, or any guest ownership, permission, package or set-ID gate.

## First hosted execution

| Input or observation | Exact result |
| --- | --- |
| Root source | `9999b56f85bdcaf4bc00bf5ef7a0ad8549bdc8be` |
| Source tree | `61f2f7011e76e19289c71dfbda52829edad97e50` |
| Workflow | `Native managed volume identity`, existing `ci-approval` environment |
| Run / attempt / job | [47091463147:1](https://github.com/burdettadam/darling/actions/runs/47091463147) / `144201236261` |
| Native runner | Standard public Ubuntu 26.04, x86_64, Linux `7.0.0-1020-azure`; ext4 backing |
| Host controls in that job | 49 passed, zero failures/errors/skips, 1.670 seconds |
| Native protocol | All 61 records; both ordinary actors and both normal mount cycles completed |
| Fixed candidate features | 13 true, two false, twelve unavailable |
| Controller / workflow outcome | Failed, exit 1 / failure |
| Cleanup and input binding | Exact native teardown, fixture removal, unchanged lower, source, tools, outer mounts and package-state observations |

The native helper completed its protocol and returned zero. The independent
controller correctly retained a failed support result. Helper success alone
does not establish the candidate's identity, metadata or data requirements.
The [first hosted evidence index](local-evidence/managed-volume-backend-2026-12-03/hosted-first/index.json)
binds the complete decoded job log and the nine workflow-preserved files.
Reconstructed command outputs match every SHA-256 in the original controller
receipt. The original report is preserved unchanged.

## What was actually observed

Both actors used native real/effective/saved/filesystem UID and GID 1001,
no supplementary groups, empty capability sets, no-new-privileges and an
independently checked process lifetime. They were unable to traverse either
the root-owned raw lower or its separately retained read-only bind.

The single request used `index=on,nfs_export=on,uuid=on,metacopy=off,redirect_dir=on,xino=on`.
Both observed mount records explicitly contained `index=on`, `nfs_export=on`
and `uuid=on`; the other requested defaults were omitted and remain recorded
as unknown in mountinfo. There was no fallback request. Layer objects and
request strings remained the same through normal unmount/remount.

Ordinary writable copy-up preserved changed bytes through both regular-file
aliases. A real readable descriptor opened before the writable open also read
the changed bytes. Rename, directory creation/rename, symlink rename, held
unlink and name reuse completed. The old unlinked descriptor retained its
data while the replacement name held different data. Stopped upper snapshots
and complete lower snapshots were retained independently of actor reports.
These are observations of this source, kernel and fixed fixture; they are not
a general implementation contract or guest execution.

The symlink exposed a separate metadata discrepancy. It reported native
UID/GID 0:0, mode 0777 and link count **1** after rename. After remount, the
same path and target text reported the same UID/GID/mode but link count **2**.
Consequently both `native_modes_and_owners_preserved_across_remount` and
`native_object_metadata_matches_fixed_operations` failed. The requirement and
the failed observations remain intact; changing an expected count after seeing
the result would not establish the original contract.

## Handle observer defect and narrow correction

Every one of the 29 required and two optional handle calls returned `EINVAL`.
The first implementation supplied `handle_bytes=256`. The public Linux
[name_to_handle_at API](https://man7.org/linux/man-pages/man2/open_by_handle_at.2.html)
specifies `EINVAL` when that input exceeds `MAX_HANDLE_SZ`; the reviewed native
header defines that limit as 128. This is an invalid observer request, so these
errors do **not** prove that the mounted backend lacks opaque-handle support.
No failed or empty handle was compared as a successful identity.

The narrow observer correction bounds both the storage and request by the
published API limit and the existing 256-byte receipt ceiling. It retains the
actual request/header capacities and preserves the same single `AT_EMPTY_PATH`
call and flags. All 52 host controls pass. A production-body ABI regression
against the exact first source reproduces its 256-byte rejection; the corrected
body requests 128 bytes and receives the synthetic successful handle. This
seam follows the public ABI and is not a mounted-backend observation.

The [correction evidence](local-evidence/managed-volume-backend-2026-12-03/handle-abi-correction/index.json)
also verifies AST equality of the complete feature evaluator. No candidate
feature, actor, mount recipe, identity comparison, symlink link-count requirement
or cleanup requirement changed. The corrected observer still needs its own
exact-source hosted result.

## Architecture and qualification boundary

The [filesystem authority assessment](FILESYSTEM-AUTHORITY-ASSESSMENT-2026-12-03.md)
still describes development work. A persistent object-record format cannot be
approved from unavailable handle measurements. Likewise, the native link-count
discrepancy prevents adopting all native metadata as a coherent guest view.
Any later managed namespace accounting must be an explicit implementation
with its own complete operation and persistence evidence.

All nine wider qualification fields remain false: guest execution, guest-root
authority, ownership projection, filesystem replacement, persistent ownership
policy, package lifecycle, general security sandbox, installed generation and
native backing authority. The experiment creates only test-owned native files.
It does not install or launch Darling, publish an immutable production image,
admit an existing prefix, activate guest metadata, or run a package transaction.
