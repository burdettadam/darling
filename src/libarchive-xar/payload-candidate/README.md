# Archive consolidation candidate

Non-production candidate based on `work/libarchive-modernization`.
Installer gitlink: `ef8d5471efaacb3f3c815105387c7ff58bddcac4`; libarchive
release base: `03036ffa409a2aa1c5bbad35be2202641a040fda` (3.8.11).
Fork pin: `e41fe436f23551ac79c6702f91dc00f161e93b1f` on `work/gzip-trailer-validation`.
Installer executables and installation policy are unchanged. The topic
branch's shared archive dependency now points to the fork; the active
libarchive-modernization branch is unchanged.
No private Apple code was used.

## Gzip integrity

The fork contains the upstream-ready change against the pinned release,
including a regression in test_compat_gzip. It measures output CRC and
uncompressed size modulo 2^32 before comparing both trailer fields, resetting
the accumulators for each member. It preserves upstream trailing-garbage
compatibility; header CRC and strict trailing-byte policy are separate concerns.
The source and test commits are on https://github.com/burdettadam/libarchive/tree/work/gzip-trailer-validation.
Both files were checked byte-for-byte against the qualified patch. The patch
is retained in previous Git history but is no longer applied locally.
No upstream PR has been opened.

An isolated test compiled the actual pinned filter C source with real zlib and
a deterministic memory-input shim (not the full archive core). Before the patch,
CRC, ISIZE and corruption in either concatenated member were accepted. After
the patch all eight checks passed: large input, concatenation, empty stream,
bad CRC, bad ISIZE, bad first member, bad second member and truncated trailer.
The patch applies cleanly with zero fuzz, including the upstream test.
The first exact pinned host run passed all sixteen payload cases:
https://github.com/burdettadam/darling/actions/runs/50628621532 .
Direct fork qualification passed upstream test_compat_gzip and all sixteen
payload checks: https://github.com/burdettadam/darling/actions/runs/50629070374 .

## Payload qualification

The candidate stages gzip through the raw format to an independent temporary
file before opening CPIO, rather than allowing CPIO's TRAILER!!! to terminate
the gzip stream early. Input/output buffers are bounded; decoded disk space
is proportional to payload size. Raw CPIO uses no decompression filter.
Member data is independently readable and symlink targets are adapted to
the current Installer contract. PBZX is unchanged.

### Hardlink preflight

CPIO groups can place their only file body on a later entry. A metadata pass
indexes regular-file link groups using libarchive's hardlink target and stages
only their unique nonempty bodies into one shared temporary file. Iteration
returns the resolved bytes on every name and exposes the original target via
hardlinkTarget(). Empty groups have zero-length readers. Conflicting repeated
bodies, sizes or inode metadata fail before any entry becomes visible. An
unresolved or non-regular link target fails closed. Independent readers share
bounded ranges of the spool; one descriptor is used for group staging, rather
than one per group. Ordinary entries are not staged in the preflight. This adds
a second CPIO header scan and temporary space for unique linked file content.
The installer has not yet been changed to create actual filesystem hardlinks;
that requires destination-path and installation-policy qualification.

26 new host hardlink checks on system libarchive 3.7.4 passed: ODC and NEWC,
raw and gzip, first/last/repeated/empty bodies, interleaved groups, and rejection
of repeated-body, length and metadata conflicts. The pinned host run will
repeat these checks.

On the local system libarchive 3.7.4, eight positive/truncated checks pass
(raw ODC/NEWC, gzip and concatenated gzip ODC/NEWC, two truncated CPIO).
Eight integrity gates fail as expected on the unpatched library (CRC, ISIZE,
concatenated CRC and CRC after CPIO end, each for ODC and NEWC).
No corrupt gzip is allowed to expose an entry in the candidate's release gate.

To run with exact pinned host libarchive, initialize just the two recorded
submodules and execute:

    sh src/libarchive-xar/payload-candidate/qualify-pinned.sh

Requires CMake, a C/C++ compiler, zlib development headers and git.
Builds a disposable source export of the fork and proves the loaded
runtime version before running the payload test. No guest install or scripts
are run. No production removal before exact host and guest gates pass.

## Remaining

- Qualify actual installer hardlink creation and PBZX; qualify large members,
  temporary storage failures, malformed
  inputs and complete CLI/GUI installation semantics, scripts and receipts.
- Move final adapter/test into the installer fork and pin it; replace old
  CPIO/GZIP files only after validation. Avoid introducing duplicate backends.
- Run XAR and isolated sudo package-delivery regressions as well.

## Sync

Before every development batch, merge the current parent without force-pushing.

    git fetch origin
    git switch work/archive-consolidation
    git merge --no-edit origin/work/libarchive-modernization

Check both installer and archive gitlinks after synchronization.
