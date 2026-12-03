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
