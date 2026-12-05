# Recorded stat projection — 5 December 2026

Candidate XNU [`b0d3a1ddac51b385d4db54188b3d3bf49b6c8029`](https://github.com/burdettadam/darling-xnu/commit/b0d3a1ddac51b385d4db54188b3d3bf49b6c8029),
with unchanged Server `64dd31278ead816afef83c889e5c1e6f25672b08`, adds a dormant projection from explicitly
supplied guest-policy values to the regular-file legacy and wide Darwin stat
layouts. Missing source groups, out-of-range fields and invalid timestamps
refuse before output publication. Wide stat requires explicit birth time;
legacy does not contain that field. Reserved fields are zero. The converter
does not derive identity from a native pipe, replace ownership with caller
credentials or equate content revision with st_gen.

This is a private trusted-buffer converter, not a public stat ABI or guest
metadata policy. It does not assign devices, choose timestamp/block semantics,
invent a creation time, or activate file routing. The host fixture compiles
the production code against selected declarations from the pinned public
headers with their primitive types mapped on Linux x86_64. No ARM64/32-bit
guest, complete SDK, full Mach-O build or Composefs VM is executed. Public
stat, statfs, getattrlist, sequential delivery and sudo remain unqualified.

## Verified native result

[Run 47580915932](https://github.com/burdettadam/darling/actions/runs/47580915932), attempt 1,
job `145864919809`, completed successfully at root `54ba9490a9b8792a69d078032711cbe63e81d02f`, tree
`c7edff876d39dc896ccdd6eb2c4cfeee791d583c`. All job steps passed: **24/24 recorded-stat projection
checks**, 39/39 counted memory and 172/172 adapter controls. The actual
selected source identities and clean worktrees were verified. The
[verification receipt](local-evidence/recorded-stat-projection-2026-12-05/hosted-attempt-1/verification.json)
and [decoded job log](local-evidence/recorded-stat-projection-2026-12-05/hosted-attempt-1/job.log)
preserve the exact outcome. No new full guest or mounted authority execution
is implied. The source compiles both layout projection bodies in the x86_64
host fixture; it does not qualify the full SDK or 32-bit/ARM64 guest layouts.

## Remaining join

Provide policy-selected complete guest values from the same admitted object,
including a consistent logical device allocation, the read-only object ordinal
within its exact canonical identity domain, explicit guest timestamps and
creation-time availability, block accounting, flags and file generation.
Coordinate the identity with statfs and getattrlist. A missing field must
not be synthesized to make the converter succeed. No production activation
or public managed routing before the composed guest contract is established.
