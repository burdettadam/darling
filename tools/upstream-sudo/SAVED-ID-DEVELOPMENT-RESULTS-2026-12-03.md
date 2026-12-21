# Approved saved-ID development and independent guest gate — 3 December 2026

**Development is approved and implemented; runtime qualification remains false.**
The user's subsequent instruction explicitly approved saved-ID development and
delegated architecture choice. The [new decision](credential-saved-ids/APPROVED-DEVELOPMENT.md)
records the selected rule, its evidence, and its target limits separately from
the unchanged historical native observation and unresolved review.

## Production changes

The server implementation is published in
[`f438fce97030a159570f04374c728dbf2ecfd498`](https://github.com/burdettadam/darlingserver/commit/f438fce97030a159570f04374c728dbf2ecfd498).
The XNU adapter implementation is published in
[`59c72a5cbc6a9e666aa321ad0177ed15878c06eb`](https://github.com/burdettadam/darling-xnu/commit/59c72a5cbc6a9e666aa321ad0177ed15878c06eb).
These changes belong to the general credential layer and public syscall route.

The complete pre-call credential tuple decides whether both operands are
allowed. Effective UID zero authorizes either UID or GID changes. For other
callers, a real operand may remain unchanged or select the old real/effective
value; an effective operand may remain unchanged or select the old
real/effective/saved value. A saved-only real operand remains conservatively
denied because that extra permission was not established by the retained
native measurements or public contract.

Every successful pair updates the saved value to the resulting effective
value, including `(-1, -1)`. The implementation marks this approved
generalization `QUIRK:` and links its evidence. Both operands are validated
before one locked commit. Refusal preserves the entire tuple, tokens, taint,
and notification state. Supplementary groups retain their independent
contract. Notifications happen after unlocking.

The XNU client sends both 32-bit operands in a single typed RPC. The two
public BSD dispatch slots use these adapters, and the existing generated
conforming public libsyscall aliases remain intact. There is no client identity
cache or sequential scalar-setter emulation. Native host credentials are not
changed by these guest task-credential operations.

## What the evidence establishes

| Control | Observation | Limit |
| --- | --- | --- |
| Server credential cohort | Nine sanitizer drivers, 945 checks passed | Component execution; no guest |
| New pair fixture | 650 checks passed | Real production credential implementation with explicit surrounding stand-ins |
| Same pair fixture on exact previous server `1eb530e` | 650 checks, 228 failing assertions | Behavioral historical comparison, including its intentional unsupported-pair contract |
| Conditional saved-ID alternative | 650 checks, 40 failing assertions | Explicit synthetic formula discriminator, not a native or historical implementation |
| Original unsupported-operation expectations | 135 operation, 14 Process, and 23 taint checks passed on their original contract | Four intentionally unsupported pair assertions were migrated; original evidence retained |
| Server CMake controls | 4/4 passed | Component targets |
| XNU paired client | 51 checks passed | Both operands, sentinel values, errno conversion, refusal propagation and single-RPC routing |
| Existing XNU credential/group clients | 47 and 25 checks passed | Existing behavior retained |
| XNU CMake controls | 3/3 passed | Source-bound client targets; no linked guest image |
| Approval and input controls | 15 tests passed | Synthetic private Git repositories and bounded input observations |
| Independent guest-fixture controls | 26 host tests passed | Explicitly synthetic public-API model; not guest success |
| Expanded acceptance controls | 75 tests passed | Receipt joining and independent gate requirements |

The server receipt retains the unsuccessful LeakSanitizer attempt and its
ptrace infrastructure error. ASan/UBSan checks completed with leak scanning
disabled. Neither failed infrastructure nor the conditional formula model is
reported as native qualification.

The retained native measurement was on macOS 26.6.1, build 25G76, Darwin 25.6.0,
x86_64. It covered 30 paired calls and 120 independent restoration challenges.
Its ARM job did not execute and its aggregate workflow failed. The advertised
26.4 target and ARM remain unmeasured. The selected development rule is an
explicitly approved inference; no target-version or architecture success is
invented. See the unchanged
[historical review](credential-pairs/SAVED-ID-REVIEW.md) for the original
observation identifiers, fixture/log hashes, and missing signed-image digest.

## Independent guest fixture

The new fixture uses only public APIs. Eighteen independent child processes
exercise effective-only restore controls, paired permanent-drop controls,
unchanged operands, invalid-second-operand atomicity, conservative saved-only
real refusal, and temporary drop/restore with real ID zero. GID challenges first
drop effective UID, so group-zero state cannot accidentally stand in for UID
authority. Each branch has a positive control that distinguishes the intended
saved value from a blanket denial.

Before any case runs, the fixture requires a Darwin runtime, a loaded Mach-O
image, the exact current image as a regular root:root mode-6755 object,
`issetugid() == 1`, expected nonzero real IDs, and effective UID/GID zero. It
observes identity from a held image and checks the named image against it.
Missing privileged entry is a precondition failure.

Each child has an alarm and a parent-enforced monotonic deadline. Completion
requires the actual wait status and the expected fixed case receipt. A child
exit alone cannot supply the result. Parent credentials must remain unchanged.
The host model covers 262 checks across the same 18 cases, emits a distinct
synthetic marker, and is explicitly rejected by the guest CTest. Unhooked
Linux execution also cannot satisfy the guest gate.

## Candidate and input binding

The approved decision binds nine root inputs, three server inputs, and eleven
XNU inputs by SHA256. Its producer checks the exact candidate's real component
gitlinks, canonical component checkouts, current component HEADs, and committed
bytes. The approval cannot silently approve a different rule or different
implementation. Later unrelated server commits can compose the same rule only
while the bound bytes remain identical.

The normal primitive runner builds and signs the fixture, installs its fixed
guest path, and records the built and installed image before execution. The
input reader uses bounded no-follow descriptor walks. It requires matching
64-bit Mach-O bytes, distinct built/installed inodes, and explicit native
root:root mode 6755 on the installed image. It reads no credential secrets and
installs nothing itself.

The runner performs a second observation even if guest execution fails. The
two records must match exactly. Acceptance joins them to the signed build
inventory, source SHA, runtime receipt, component revisions, approved decision,
unchanged historical review, build status, primitive phase seal, and the
separate `guest-credentials.saved-ids` result. Approval or native input
protection alone supplies no passing guest case.

The old review producer remains unchanged and returns its original unresolved
status 2. The new decision has its own status and receipt. Preserving both
records makes the timing of the user's approval explicit without rewriting
the earlier evidence.

## Remaining qualification

The actual matched guest saved-ID case has not run in this continuation. A
complete Darling build/link is unavailable in this local checkout. Current
public-source route checks do not replace the loaded-image and runtime gates.
The full acceptance cohort now requires 162 unique host names and 35 unique
sudo-recipe names per layout, followed by all independent guest, policy/PAM,
delivery, and package gates. These are requirements for the next full candidate,
not counts of tests executed here.

Candidate 18 remains the last complete guest ledger: **9 passed, 10 failed,
5 not run — NOT_QUALIFIED**. The successful local development controls do not
change it.

Provenance: existing project interfaces; public Apple API manuals and Secure
Coding Guide; the retained public-API native observations; and the user's
explicit development authorization. No restricted Apple source, binary
instruction inspection, or application-specific exception informed this work.

Evidence: [saved-ID cohort](local-evidence/saved-id-rule-2026-12-03/index.json),
[XNU client cohort](local-evidence/credential-pairs-client-2026-12-03/report.json),
and the source-bound component receipts linked from those records.
