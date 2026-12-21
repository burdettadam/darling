# Latest sudo development checkpoint

Updated 5 December 2026. **Unchanged upstream sudo remains NOT_QUALIFIED.**
Read this short entry first; load the linked detail only for the current task.
The preceding long checkpoint is preserved unchanged in
[checkpoint history](CHECKPOINT-HISTORY-THROUGH-2026-12-04.md).

## Recovered and verified

The bounded **initial Mach-O launch and real guest shared-memory profile pass**.
[Run 47501638776](https://github.com/burdettadam/darling/actions/runs/47501638776),
attempt 1, job `145616771581`, executed:

| Component | Exact tested commit |
| --- | --- |
| Root | `1b4c9af3c257840072ab0eaf3c92b25ddd612860` |
| Server | `64388d5dbba57438e75cb25397245da0fefca998` |
| XNU | `2c536a0321dc5a6cbb997212bccdaee1666d585c` |

All three cases completed. The signed guest ran with its expected credentials,
created two aligned shared-memory views, checked zero-fill and shared writes,
and released mappings and its named-entry port. Unsigned and tampered images
were refused without caller output. Required startup, signing, lifetime, GC
and cleanup checks passed.

Offline recovery used the exact executed validators. The
[verification receipt](initial-macho/local-evidence/native-attempt-5/verification.json)
has SHA-256
`b8f5f70ec4f1497f6f155566202e98673f454347eb8b85289e28f0bad69db7dc`.
Native recovery rehashed 9,455 tracked source entries and bound 847 compiled
project inputs. The separate core inventory is hash-bound build evidence;
recovery did not independently rehash every core dependency or reproduce
executables. See the [profile](initial-macho/README.md) and
[evidence index](initial-macho/local-evidence/native-attempt-5/README.md).

The previous actual native descriptor/final-symlink gate remains verified at
root `a7bcbc42cdd1ec2a6c9fdee29c39be570b5f7b7c`,
[run 47493625695](https://github.com/burdettadam/darling/actions/runs/47493625695).
Its 380 assertions and 44 positive transport observations are historical to
that source. Earlier failed attempts remain preserved; no successful hosted
run was repeated during recovery.

## Current development and next gates

The work branch is `work/sudo-metadata-exec-batch`; verify its live head before
writing. The hosted test branch `test/sudo-initial-macho-linux73` retains the
exact executed root above. A documentation or later implementation commit does
not replace a historical tested-source identity.

The dormant guest-pathname prerequisite is implemented in XNU
`ccbd9d44206c66caae9cace748a7f132de9d311c` on `work/sudo-guest-pathname`.
It copies at native page boundaries through the existing counted-copy helper,
then reuses private open policy and descriptor adoption. Public wrappers remain
inactive. [Source and evidence](GUEST-PATHNAME-2026-12-05.md) preserve the local
memory-copy EPERM failures and passing hosted native result:
[run 47542020019](https://github.com/burdettadam/darling/actions/runs/47542020019)
at root `74432d276bf9b9af12a21793ff916ac1469f4010` passes **39 memory/pathname
checks and 131 adapter checks, zero failures**. The test branch
`test/sudo-guest-pathname-native` retains that exact source. This is native helper
coverage; the earlier Mach-O result does not qualify these new guest paths.

Prepared sequential-read accounting in Server
`04d080d0b3844bab07d86b6eb70f68fc33d05cdf` separates source bytes from accepted
cursor progress within the existing description lock. Existing trusted reads
accept the full result. The [implementation and evidence](SEQUENTIAL-READ-ACCOUNTING-2026-12-05.md)
record partial/zero acceptance, abandonment, state/refusal and alias controls.
Local and hosted suites pass **282/282 description and 394/394 Process controls**.
[Run 47545616491](https://github.com/burdettadam/darling/actions/runs/47545616491)
executes root `13b3572c6ec4cc0e3b95765427f833978812ae43`; branch
`test/sudo-sequential-read-accounting-native` retains that exact source.
This is a prerequisite: no new guest-memory operation or RPC is active. Native
target/image lifetime and irrevocable completion remain required before delivery.

The dormant managed-open admission helper in XNU
`a9ff6f5b3cff55c3fa5a00c8c63e382f8d109432` on `work/sudo-managed-open-admission` now accepts only
read-only CLOEXEC opens (optional NOFOLLOW), reuses the private pathname/lease
adapter and checks the existing guest descriptor limit before publishing an
operand. [Run 47564610551](https://github.com/burdettadam/darling/actions/runs/47564610551)
at root `1c06548ae843b747a5da862daf439f91b177ffdc` passes **39 memory and 157 adapter checks,
zero failures**. The test branch `test/sudo-managed-open-admission-native`
retains that exact source; [details and evidence](MANAGED-OPEN-ADMISSION-2026-12-05.md).
This is a dormant native helper with a controlled limit-query seam, not
public guest routing. Linux 7.3 lacks the proposed pidfd-targeted memory-copy
interface; stable native target and image lifetime still gate sequential
delivery. No public routing or held acknowledgment path changes.

Backing-stat observations in Server `56bceac4c46a0218f8792f8ddc2ff2d6e184ac0a` on
`work/sudo-backing-stat-observations` preserve native access/modification/change
timestamps and block information from the existing verified-object fstat
sample, separately from authoritative guest metadata and opaque identity.
[Run 47571045959](https://github.com/burdettadam/darling/actions/runs/47571045959) at root
`4c8941bdd83710922b1f5660b368e9c71c7419a4` passed 282 description, 394 Process, 127 authority, 83 records,
2 account and 30 path-bound controls. The exact test source is retained on
`test/sudo-backing-stat-native`; [details and evidence](BACKING-STAT-OBSERVATIONS-2026-12-05.md).
Guest device/inode, timestamps, birth time, flags and ABI projection remain
unqualified; no new RPC or public wrapper was activated.

Two parallel native prerequisites pass at joined root `0aa1c0df0068d47518d33ea496fd1e8c59604c2a`:
Server `64dd31278ead816afef83c889e5c1e6f25672b08` derives exact read-only record-set ordinals
([run 47580386272](https://github.com/burdettadam/darling/actions/runs/47580386272):
132 authority, 282 description, 394 Process controls); XNU `ea33f12e284b11a80495b9bced918747c53e7d95`
adds dormant counted positional vector delivery
([run 47580388418](https://github.com/burdettadam/darling/actions/runs/47580388418):
39 memory, 172 adapter controls). See [parallel results and evidence](PARALLEL-READONLY-PREREQUISITES-2026-12-05.md).
Ordinals are not public inode numbers. Positional vectors do not establish
sequential transfer, public preadv or cancellation semantics.

Remaining gates, in dependency order:

1. Finish guest path routing/metadata policy and sequential delivery that commits
   only bytes copied to guest memory. Preserve cancellation and lifetime rules.
2. Qualify public guest file operations with the actual provider. The existing
   push-reply acknowledgment dependency remains held; do not activate public
   managed read routing through it.
3. Complete authenticated descriptor imports, fork/exec inheritance, trusted
   executable-image delivery and Darwin saved-ID/set-ID transitions.
4. Run unchanged sudo/PAM/policy/PTY acceptance, then full installation,
   launchd and application/developer-tool lifecycle gates.

Production selection, public managed file routing, managed exec, general
application installation and sudo remain unqualified. The last broader guest
ledger remains **9 passed / 10 failed / 5 not run**; the initial-launch result
does not replace that ledger.

## Recovery and publication discipline

- Keep code and bounded receipts on the public forks. Full run-5 evidence is
  preserved in its original job log and the separate
  `Darling_Initial_MachO_Evidence_2026-12-05.zip` recovery archive. The committed
  publication index records exact sizes/hashes and retention scope.
- Resume from repository commits and this checkpoint. Do not replay completed
  uploads or recover old full histories as a routine gate.
- Write large logs and payloads to files; return only sizes, hashes, outcomes
  and narrow excerpts to chat. The 40 MB core inventory is not another source
  upload. Use the archive plus pinned `initial-macho/recover.py` if needed.
- Use [bounded publication](CHECKPOINT-PUBLICATION.md) with verified parent/tree
  identities, journaled batches, a non-forced leased update and final readback.
- Current recovery workspace: `/workspace/scratch/d4481a4cc653`. Its raw log is
  `recovery-evidence/latest-job.log`; extracted originals are in
  `initial-macho-evidence`. These paths are temporary; published receipts and
  the saved archive are the durable recovery inputs.

## Standing boundaries

Use explicit installation-authored guest ownership. Keep Linux backing ownership
separate. Reuse libarchive, Composefs and shared authority/descriptor mechanisms;
SQLite remains the planned mutable-record backend.

Development stays on the user's forks. Preserve `integration/sudo-replacement`
at `c5a461469684328fa5fb47a4b9c9c4e192cbf0ba` and PR #2831's branch at
`e90c7efd507719a14f83a31f6870991bb04a01ad`. Held push-reply acknowledgment,
libkqueue and native StackPool drafts remain excluded. Use the existing public
GitHub runner and `ci-approval` environment; no paid infrastructure, caches or
artifact uploads. Preserve failures and distinguish local controls from actual
guest qualification.
