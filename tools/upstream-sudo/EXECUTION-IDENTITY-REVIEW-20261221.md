# Execution identity review, 21 December 2026

**Decision: keep privileged execution disabled.** The existing development approval covers paired IDs. It does not settle which ownership record and completed image replacement can authorize an identity change. That decision needs maintainer review.

## Evidence reviewed

The [integrated candidate](https://github.com/burdettadam/darling/commit/7bec3fed96a9ff42fdd7f68733e142f4ce1cb898) pins DarlingServer at `ed1f61147529` and XNU at `34ab718135d1`. All ten root files and 14 component files listed in [the saved-ID decision](credential-saved-ids/development-decision.json) matched their recorded SHA-256 digests. This verifies source consistency only.

The [ordinary guest run](https://github.com/burdettadam/darling/actions/runs/50762499547) established refusal and wait completion. The [earlier integrated run](https://github.com/burdettadam/darling/actions/runs/50570625126) saw the requested file metadata but stopped before direct policy. These runs have different inputs and cannot form a single passing result.

## What the present checks can establish

- The ordinary replacement probe in [command.c](policy/command.c) compares public process observations, including saved IDs and groups. When effective and saved IDs are equal, the same observation is consistent with multiple transition timings.
- [The primitive phase](run-privilege-contracts.sh) records a standalone fork result. [Acceptance](acceptance.py) requires both the fork snapshot and an independently observed exec transaction in the combined transition report. The standalone report cannot satisfy that requirement. The [negative controls](tests/acceptance.py) explicitly reject relabeling it.
- The [transition specification](credential-completion/TRANSITION-BOUNDARIES.md) requires evidence of failure preserving state and successful replacement completing on the same runtime. A file mode, launcher status or taint flag alone cannot establish those facts.

## Remaining decision and qualification

Maintainers must settle the ownership and completion evidence for the general guest process model, including what invalidates it after restart or replacement. Preserve host isolation and existing refusal behavior whenever evidence is missing or inconsistent. Require the complete transition report and the independent ownership, saved-ID, policy, PAM, command, delivery and rollback results from one source and runtime before promotion.

[Integrated run 129](https://github.com/burdettadam/darling/actions/runs/50823235175) is the candidate run. Its own final ledger determines qualification. The 79 local acceptance controls test the ledger itself.

## Integrated qualification follow-up

[Run 143](https://github.com/burdettadam/darling/actions/runs/50837706738) at `992909df` passed all 367 host regressions and the updated acceptance inventory. The final ledger records nine passed, eleven failed and four unrun gates. The ordinary identity decision, complete guest transition, and persistent ownership requirements are still open; production remains disabled.

The [selected integration run 386](https://github.com/burdettadam/darling/actions/runs/50837706829) and [disk branch run 384](https://github.com/burdettadam/darling/actions/runs/50837192574) passed the read-only descriptor transport prerequisite. [Disk guest run 9](https://github.com/burdettadam/darling/actions/runs/50832145452) passed the native and ordinary guest parser suites. This does not qualify the parser in the selected runtime; the opt-in adapter remains unchanged.

The [installer run 10](https://github.com/burdettadam/darling/actions/runs/50831654153) and [archive guest run 9](https://github.com/burdettadam/darling/actions/runs/50829779191) passed after the integrated archive changes. Requalify the newer ordinary process observation and matched source tree in the existing free hosted workflows.
