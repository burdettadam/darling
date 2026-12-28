# Approved saved-ID development decision — 3 December 2026

The user explicitly approved saved-ID development and delegated architecture
choice in the current Burdettie OS continuation. This document records the
selected general implementation rule and its limits. It supersedes the need
to request that development authorization again; it does not change historical
observations or grant runtime qualification.

The earlier [review](../credential-pairs/SAVED-ID-REVIEW.md), JSON ledger and
native public-API fixture remain unchanged. Their unresolved fields accurately
describe that earlier checkpoint. `development-decision.json` is a separate,
source-bound decision based on the user's subsequent instruction.

## Selected architecture and rule

The general server task credential layer owns real, effective and saved IDs.
Each public paired syscall transmits both operands in one existing typed
credentials RPC. The client adds no identity cache, two-call emulation,
application-specific exception or host-credential change.

Authorization uses the complete pre-call tuple. Effective UID zero authorizes
either UID or GID pair. Otherwise a real operand may keep its value or select
the previous real/effective ID, and an effective operand may keep its value or
select the previous real/effective/saved ID. Both must be allowed before any
state changes. A saved-only real request is conservatively denied because that
transition was not measured and the archived Apple manual does not establish
that additional permission.

Every successful pair assigns its saved ID to the resulting effective ID,
including `(-1, -1)`. The implementation labels this generalization `QUIRK:`.
Denied operations preserve the entire tuple and associated tokens, taint and
notifications. UID failure atomicity is a conservative development choice,
consistent with the observations, that adds no privilege. Supplementary groups
and the separate effective-only setter contracts remain independent.

## Evidence and explicit inference

The public Apple [setreuid](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/setreuid.2.html)
and [setregid](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/setregid.2.html)
manuals establish simultaneous operations, unchanged operands and unprivileged
swaps. They omit the full saved-ID formula. Apple's
[Secure Coding Guide](https://developer.apple.com/library/archive/documentation/Security/Conceptual/SecureCodingGuide/Articles/AccessControl.html)
distinguishes paired setters from effective-only temporary changes. No external
implementation or binary instructions were used to fill the gap.

The retained native fixture measured 30 paired calls and 120 independent
restoration challenges on macOS 26.6.1, build 25G76, Darwin 25.6.0, x86_64.
The ARM job did not execute and the aggregate workflow failed. The original
fixture/log hashes, job identity and missing signed-image digest remain in the
historical review. These measurements do not directly read saved IDs.

Two observations distinguish the chosen formula from conditional preservation:
starting at `(R,0,0)`, pair `(-1,R)` prevents restoring zero; starting at
`(R,A,0)`, pair `(-1,-1)` allows later restoration to A and refuses zero after
normalization to real. Group challenges first remove effective UID authority.
All measured cases are consistent with saved becoming resulting effective.
Applying that formula to nonzero saved IDs, repeated calls and other supported
tuples is the approved development inference, not another native measurement.

The advertised 26.4 environment and ARM architecture are therefore explicitly
unqualified by these observations. The generated conforming public libsyscall
entry route is selected for this implementation; there is no version-dependent
credential dispatch or claim about every historical compatibility ABI.

## Independent execution requirement

The new public guest fixture has its own `guest-credentials.saved-ids` case.
It must enter as an ordinary real user through a verified root-owned mode-6755
Mach-O image and prove its privileged starting state before exercising the
rule. Independent child calls distinguish effective-only restoration from pair
updates, check no-op pair behavior, failure atomicity, conservative real-ID
refusal and real-ID-zero temporary transitions. Host models cannot satisfy
that case, and a failed privilege precondition remains a failure.

`decision.py` verifies the unchanged historical record, the exact committed
decision/root inputs and bound component source bytes at the candidate's actual
gitlinks. Source drift requires a refreshed explicit review of the affected
decision inputs. Successful verification emits a development receipt with both
runtime and native-target qualification false. It writes no JUnit result.
The runtime runner and acceptance ledger require this receipt separately from
actual saved-ID guest execution, exact probe-image/source bindings and the
phase's normal completion seal.

This decision is a recorded project choice, not independent attestation. The
full replacement remains subject to every existing guest, sudo/PAM, delivery
and package gate; earlier candidate failures are retained.

## Delegated source review, 15 December 2026

Codex reviewed the following revisions under the project owner's explicit
delegation. I accept these five changes for continued development of the
existing paired-ID rule. The original user decision, its native observation
record and the required guest test keep their original scope. This review
does not grant independent maintainer sign-off, runtime qualification or
production activation.

The previous [development decision](https://github.com/burdettadam/darling/blob/ac3e9226d1c1297ed8a5b16f0564d6176c4e1ed8/tools/upstream-sudo/credential-saved-ids/development-decision.json)
records the earlier hashes. Nine of fourteen component inputs were identical.

### DarlingServer

Reviewed `f438fce97030a159570f04374c728dbf2ecfd498` through
`166ddd6fc84e18695e9f8e2aa28d2a1429a260c9`.

- `task-credentials.c` adds planning and completion for exec. The paired
  setters are unchanged. The caller in `src/process.cpp` selects ordinary
  execution only. Completion rechecks the selected attempt and object.
  A stale credential snapshot or changed taint prevents application.
  Successful completion preserves real IDs and records the resulting
  effective IDs as saved IDs. Any extension of the caller's policy needs
  its own review.
- `rpc-supplement.h` adds wire layout support for big-endian clients and
  Mach message memory flags. The paired operation values are unchanged.
  The host checks cover x86_64. PowerPC compatibility remains unmeasured here.

### XNU

Reviewed `59c72a5cbc6a9e666aa321ad0177ed15878c06eb` through
`0c35af700d3dee4b1b62af3f83254ea4c1a73b03`.

- `bsd/kern/syscalls.master` changes slot 218 for protected file opening.
  The paired-ID declarations at 126 and 127 are intact.
- `bsd_syscall_table.c` adds unrelated syscall entries and updates slot
  218. Both paired calls still dispatch to the same implementations.
- The emulation `CMakeLists.txt` still builds both handlers. The nine new
  filesystem and startup test options default to off. The source-specific
  ARM64 early-initialization compiler exception is outside this x86_64
  review. It does not apply to the paired handlers.

Fourteen focused host CTests passed, including the server's paired-ID,
exec-plan, process-startup and admission controls and the XNU client tests.
The normal guest qualification and production gates remain required.

## Guest runner review, 16 December 2026

Under the owner's delegated development review, Codex reviewed the shared
test runner against `2f3515fe6c045957e59901bb4f6de0331845b09c`. A second
reviewer checked the diff. After a nonzero launcher exit, the runner now
reports a bounded guest exit record before cleanup. The record is diagnostic
only. Both failure markers and the unconditional failure remain in place.
The successful launcher path and paired-ID rules are unchanged.

All 14 wrapper controls passed. In an ordinary Linux 7.3.7 VM, both the
ownership comparison and the version probe reported guest and launcher
exit 1. Neither failure qualifies the saved-ID contract. The original review,
component bindings, required guest gate and production restrictions stand.

## Development input review, 19 December 2026

Two reviewers compared Darling `f57a7d5dd32c9abf6dbaa99d2f5f457942b73b1d`
through `7442d2b8ff3d108d58c2f6d9be51a5caa65de58a` and their component pins.
The runner now sources the shared IPC builder, so the decision also binds
that script. The legacy stat helper links only into the ownership fixture.

Server `27f840d16e1ca5271e62c19cddf310acabfe33ff` updates IPC, executable
hashes, audit version and work intervals. XNU
`6113f31589cfed07b435ad2c0e602496e49293c4` adds sources, optional fork
controls off by default, and syscall entries 375 and 499. Entries 126 and
127, paired handlers, server credential implementation and saved-ID fixture
are unchanged. This review retains the development rule only. Guest
qualification and production review remain outstanding.

## Ownership probe review, 19 December 2026

Two reviewers compared the runner at `ac87d1d6510045513a329c8cde5d532c30e3fa15`
and `85dc677b2b1d1492dc7ec893bb61bb320099a168`. Commit
`f51506fb92d99ffe12827a85f911887499f672af` moved the signed ownership
probe outside the declared data subtree. Both guest invocations use the
new location. The runner checks that the destination is absent, verifies
the installed bytes and requires root ownership and mode 0755.
All bound Server and XNU sources still match their reviewed Git contents.
The saved-ID development rule is unchanged. Guest qualification and
production activation still require separate evidence and review.

## Pinned XNU review, 19 December 2026

Two reviewers compared the saved-ID inputs from XNU
`0dbf3912bd4a9837f389e694e358490180fceb41` to
`b7d05b6c2084e26eb8e4b4223ac8e4456734e7c2`. The only bound source
change adds syscall 530 for kqueue_workloop_ctl. Paired-ID entries 126
and 127 and their implementations are unchanged. This retains the
development decision only. Guest and production review remain open.

## Credential comparison development review, 21 December 2026

Under the owner's delegated development review, the implementing agent reviewed
the exact 24 bound inputs at Darling `8c62355acf99d5dd04ea0a7f56a91905a607ffc1`,
DarlingServer `5ffc8fee37335501e95a1ba1e2254a5a54eacda2` and XNU
`fe5a53f93e44a5f601fbcfe6caf4b0d017f399eb`. All ten root and eleven XNU
inputs and two of three Server inputs still matched the previous committed
digests. The sole changed component source was `task-credentials.c`. Its
old field-by-field inequality is exactly the logical negation of the shared
field-by-field equality in `credentials.h`; all three uses retain the
original test, state updates and call order. The paired-ID operation and
its authorization are unchanged. The independent numeric equality and 650
paired-ID checks passed; the existing taint, exec-plan, and token host
controls passed. This review permits only continued development of the
same reviewed rule. It is not an independent reviewer sign-off, fresh
native measurement, guest qualification, or production activation. The
existing guest test and full acceptance requirements remain mandatory.

The shared comparison now lives in the internal task credential header.
Bind that header as an additional required component input so later drift of
the moved comparison cannot escape the saved-ID development decision. The
header's new function compares exactly the same six values, field by field,
without considering padding, tokens, groups or history. The rule, original
approval scope and independent runtime requirement remain unchanged.


## Exec saved-ID finalization development review, 21 December 2026

Under the existing delegated development rule, the implementing agent
reviewed the DarlingServer change from `5ffc8fee37335501e95a1ba1e2254a5a54eacda2`
to `9925a22b07d6531a2fad4b692b6d12e4afa5ddcf` and the new selected XNU pin
`0377fc71e1d2c4a44e64d0e0f1283ea60072af83`. The XNU changes since the previous
bound cohort do not modify any of the eleven reviewed XNU inputs.

In `task-credentials.c`, both existing completion routes assign the resulting
effective UID and GID to their corresponding saved fields via one private
value-only helper. The planned path still edits its staged tuple; the legacy
path still edits the current tuple under its existing lock. Their validation,
authority selection, history semantics and notification ordering are unchanged.
The paired-ID setter and its authorization are byte-for-byte unchanged.
Six ordinary input tuples, each with both known-history states, produced the
independent expected tuple with identical tokens and notification behavior
through both existing paths (24 assertions). All fourteen selected local
host invocations passed; the new controls passed byte-identically when
linked to the preceding production source. Twenty repeats of the 59-check
exec-plan suite passed.

Refresh only the reviewed documentation and the changed component source
digest. This is a delegated development-only review, not a second reviewer
sign-off, a new native observation, an executable-identity approval, or
runtime qualification. The existing saved-ID and full acceptance gates remain
mandatory; privileged execution and production selection are unchanged.

## Installed-group observation consolidation, 21 December 2026

Run 146 confirmed the public process credential projection agrees with
ordinary scalar IDs, including preserved saved IDs at stable barriers.
The privilege and fork fixtures were using different group interfaces:
the Darwin-extension reader reports directory membership, while the
strict POSIX reader reports the installed supplementary list.

Under the existing delegated development scope, the implementing agent
reviewed the runner change. A shared strict POSIX object is compiled once
and linked into both fixtures; the Darwin-extension flags on the other
translation units are unchanged. The observation checks compare complete
installed group multisets at the same existing barriers, independently of
saved IDs. No credential mutation, acceptance gate, or authorization rule
has changed. Local protocol/source tests passed (10/10), as did the
declaration-only fixture syntax check and eight synthetic observation
controls. The native socket controller requires the hosted runner.

Refresh the exact runner and review digests only. This is a diagnostic
development review, not independent approval, a native observation or
runtime qualification. Existing acceptance and activation requirements
remain mandatory.

## Exec baseline and managed stat review, 22 December 2026

For candidate 6a04260f, I compared the three changed component inputs with
the bytes identified by the previous decision. The Server header factors
out executable field and policy checks. Planning and locked application now
reject reserved real, effective or saved IDs. Trusted set-ID plans require
a set-ID mode bit. Ordinary plans still reject either bit. The paired
setter, saved-ID assignment and publication ordering are unchanged.

The XNU emulation build adds an opt-in managed stat definition for the
emulation target. It defaults off and leaves both paired syscall wrappers
unchanged. The local credential and PAM profile passed 30 checks. Live
indexed ownership passed copy-up and remount checks. Neither result
establishes guest credential activation or guest authentication.

This development review updates three component digests and the digest
of this document. All runtime and independent acceptance requirements remain.

## Reconciled credential development review, 22 December 2026

The active branch and credential consolidation histories now share a candidate.
Run 262 restored ordinary prefix startup and completed host qualification.
The independent hard-link check failed in default overlay mode. The explicit
indexed experiment now supports the credential consolidation branch, keeping
the same disposable hosted runner restrictions, mount checks and guest tests.

DarlingServer 5bc5e5152593 shares a value-only comparison of the six numeric
IDs and known history across plan comparison, startup and locked completion.
The existing input validity checks, group comparisons, lock acquisition,
image authority, refusal paths and publication order are retained. The
paired-ID setter and saved-ID assignment are unchanged. The host checks for
task credentials, exec plans, credential operations, taint, Process credential
operations, exec admission and retained startup submission all passed.
This is a source-binding refresh under the existing development approval.
It supplies no runtime qualification and changes no acceptance requirement.

## Shared CLI generation review, 24 December 2026

The indexed startup changes since bb3e62e6 concern mount ownership. The
generation runner supplies a private bind mount. The privilege suite checks
the namespace, mount ID, flags and absence of nested mounts before making
the lower read-only. It checks the ID again before returning control to
the namespace owner for verification and unmount. Standalone runs still
create and release their own bind mount.

The saved-ID fixture, paired setters, expected identities and guest pass
criteria are unchanged. This review refreshes the two development input
digests under the existing delegation. Runtime qualification remains open.

## Held file metadata review, 24 December 2026

The XNU emulation build can now report the permissions and ownership of
a resolved file without enabling whole-path dispatch. The new option
defaults off. The existing managed stat profile also enables this lookup.
The definition is private to emulation. The dyld variant is unchanged.

Removing those four CMake lines reproduces the prior bound digest. No
paired-ID syscall, saved-ID assignment, credential expectation or acceptance
criterion changed. This refresh covers development inputs only. Guest
runtime qualification remains open.

## Execution transaction branch review, 25 December 2026

The indexed startup selector also accepts pushes to work/sudo-exec-transaction.
Removing that one branch alternative restores the previous script byte for
byte. The fixture, expected IDs, transition rules and pass criteria are
unchanged. This temporary qualification profile carries no guest result.

## Execution-policy ABI review, 25 December 2026

The bound Server header at 86287bbc used an unfixed C++ enumeration for
the execution credential policy. The reviewed header at 6a7efb2d uses
`uint32_t` in C++ and asserts the same storage size in C. This keeps an
unknown value representable until admission rejects it, including when
compiled with UndefinedBehaviorSanitizer.

The policy values, paired-ID transition rules, fixture and guest acceptance
criteria are unchanged. This refresh applies only to the Server header and
this review. It establishes development eligibility only.

## Managed read-only I/O review, 27 December 2026

XNU `29436c35` changes only the emulation CMake configuration. The new
option defaults to off and groups existing read-only wrappers without the
fixed-path test probe. It requires managed path stat and rejects credential
token activation. Independent review confirmed that the paired-ID syscalls,
saved-ID rules and guest expectations are unchanged. This refresh covers
development inputs only. Runtime qualification remains open.

## Guest credential writer review, 27 December 2026

Server `16ddad93` removes the unused collapsed-ID writer and its declaration.
Independent review found no production callers. The host fixtures now use
typed operations. The paired-ID rules and guest acceptance criteria are
unchanged. Both linked server variants matched their previous SHA-256 hashes.
This refresh covers development only. Guest qualification remains open.
