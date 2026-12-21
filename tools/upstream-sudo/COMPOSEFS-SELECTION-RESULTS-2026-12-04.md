# Trusted Composefs installation selection and startup continuation

4 December 2026, America/Denver. This continues the recovered, fully published
[protected coordinator checkpoint](COMPOSEFS-COORDINATOR-RESULTS-2026-12-04.md).
It implements trusted selection and connects it to the real parent startup
point. Its complete Linux 7.3 native component profile passes. **Unchanged upstream sudo
remains NOT_QUALIFIED**; the last full guest ledger is still **9 passed / 10 failed
/ 5 not run**.

## Implementation

The installer publishes one bounded `selection.json` beside `code`, `generation`,
`mount` and `repo` in a protected installation root. It does not write into the
strict generation publisher's store. Its explicit inputs bind the generation
identifier, exact policy-manifest hash, kernel fs-verity image digest, logical
volume, installed static-helper hash and authorized native launcher UID/GID.
Guest UID/GID/mode remain the producer's independently authored policy.

The writer reuses the existing publisher's descriptor-bound directories,
native-root and backing checks, protected-code checks and no-replace rename.
It measures the actual image with the public fs-verity ioctl, verifies the
registered image link, writes and synchronizes a private pending record,
publishes without replacement, synchronizes its directory and reads back the
exact object and bytes. It revalidates inputs through publication. Ambiguous or
post-publication failure retains the possible published outputs for inspection.
There is no automatic selector replacement or weaker publication fallback.

The server reader reuses the shared metadata parser and existing coordinator
node graph. It accepts exactly the versioned schema, requires protected native
ancestry and a single-link non-executable record, and compares the record's
permitted UID/GID with the current launcher's independently captured identity.
The final native identity and supplementary groups come from the runtime.
SHA-256 binds the held static helper's bytes at selection and again immediately
before execution. Replaced record names or changed held inputs refuse.

`DARLING_COMPOSEFS_INSTALLATION_ROOT` is a fixed build-time path and defaults to
empty. A nonempty path requires native Root mode and a valid selection; absence
and rejection are errors. The actual parent startup point adopts the already
waiting child, re-establishes and checks native non-dumpability after temporary
ID changes, verifies its captured groups, selects the installation, and invokes
the existing helper/capture/drop coordinator. Required failure paths retire the
child. Root-granted request descriptors retire before the permanent native ID
transition.

The [installer contract](../install/composefs-installation-selection.md) records
the schema, layout, invocation and publication states. The server's
`tests/startup-composefs-selection.md` records reader invariants and public API
provenance. No new external dependency or Apple behavior is introduced.

## Focused local verification

| Check | Observed result |
| --- | --- |
| Installed selector parser, identity and held-descriptor hashing | 43 checks passed |
| Existing coordinator ownership and process controls | 71 checks passed |
| Actual ordinary installer publication/refusal controls | 16 tests passed |
| Startup and compact-evidence contract | 47 tests passed |
| VM receipt contract | 23 tests; 22 passed, one existing local runtime-loader prerequisite skip |
| Offline recovery controls | Five tests passed |
| Combined native authority consumer | Compiled and linked; ordinary execution refused protected authority as required |
| Real `darlingserver.cpp` translation unit | Syntax checks passed with selection disabled and a configured installation |
| CMake registration | Configure passed and discovered the selector test |

The [local evidence](local-evidence/composefs-selection-2026-12-04/README.md)
preserves commands, source bindings and receipts. Local controls do not supply native-root authority, measured image admission,
Darwin execution or a fully linked Darling build. The ordinary writer's positive
controls deliberately emit a development record kind that the runtime refuses.

## Verified native source and profile

[Run 47454186300](https://github.com/burdettadam/darling/actions/runs/47454186300),
workflow attempt 1, job `145463346879`, completed successfully on observed Linux
`7.3.7-070307-generic`. It ran once on the new source; no previous successful run
was substituted for this change.

| Source binding | Exact identity |
| --- | --- |
| Root commit | `489c189b781c5929cec77bbeda8b62af2bb22692` |
| Root tree | `7a0fae4fb3b2262c991621a5c1998b1a45d69062` |
| Server commit and root gitlink | `6c4c5c77bbf338f95f161080e74333d34ebcc255` |
| Server tree | `af77a0f244701139229e7011d611dc79a1225324` |
| Dedicated static helper SHA-256 | `6e331fe5ae023cb7d0d574dfba414ddfc877abbaff71b92150cd39ff4564d7d6` |
| Native authority consumer SHA-256 | `4e8dd98c68f0b9a3e19c07e4c398df79b7d408ecac8545eeab1363a5787a1bb0` |
| Verification receipt SHA-256 | `0aa1c10f0a0a021d7d272025e0bee44237c1c3d9b88ccb05aed06659caf949b6` |

The Linux 7.3 component profile invoked the actual native installer writer and
server selector, then the existing static helper, authority capture/drop and
startup owner. It preserves all eleven prior lifecycle cases and adds missing
selection, malformed selection, unauthorized launcher, wrong helper digest and
same-byte selector inode replacement. The six required joins include the new
`installed_selector_joined` outcome. All six joins are true through the host,
guest, native and namespace receipts. All sixteen cases completed with required
cleanup. Normal and namespace-pin each report 274 native assertions.

The five added selector controls observed their exact expected refusal:

| Controlled condition | Native result |
| --- | --- |
| Missing required record | `-ENOENT` (`-2`) |
| Malformed record | `-EINVAL` (`-22`) |
| Unauthorized native launcher | `-EPERM` (`-1`) |
| Installed helper hash mismatch | `-ESTALE` (`-116`) |
| Same record bytes under a substituted inode | `-ESTALE` (`-116`) |

Each of those controls reports actual selector invocation, no helper launch or
capture entry, child reaping and descriptor retirement. The original eleven
cases still cover ordinary startup, helper failure/timeout/parent death,
image-policy capture refusal, parent death, retained namespace lifetime and
protected-code/ancestry/runtime/volume refusal.

The original authority, confinement-loss and capture/drop actors still report
466, 205 and 273 assertions. Their access denials and the startup denials total
32 same-UID refusals, all `EACCES`. The dedicated helper's source-FD injection
cases preserve errno 22, 95 and 5 before fallback or attachment, with required
descriptor and image-lock retirement. Native source and runtime inventories
remain stable. All child, fixture, namespace, proc-mount and outer-mount cleanup
gates pass. A configured selector cannot enable guest
authority; `guest_activation` remains false.

Repeated provenance details are deduplicated by exact value and SHA-256 only.
The compact transport retains its existing 160 KiB startup and 250 KiB authority
limits. Offline recovery verifies bounded, exact expansion before following
provenance paths, while hashing and retaining the original transported bytes.
The new [recovery driver](composefs-backing/recover-selection.md) freezes the
executed Git source, requires the six joins and sixteen cases, and checks all
seven transport files, actual native publication, helper/image/launcher binding,
the original access-denial actors, source-FD refusals and complete cleanup.

CI reports zero skips: 23 VM, 47 startup, 11 dependency and 19 source-FD contract
tests, plus 71 coordinator checks. These are distinct from the local selector,
writer and recovery controls above.

The [preserved original receipts and verification](local-evidence/composefs-selection-2026-12-04/attempt-1/verification.json)
bind all 50 root and 90 server inputs, the exact gitlink and seven transported
guest outputs. Recovery uses only validators reconstructed from those executed
Git blobs. It also joins each selector's policy to the outer independent policy
A selection, including the intentional policy-A/image-B capture refusal. All
final inventories were observed; no missing inventory was inferred.

The actual lifecycle receipt is 159,008 bytes within its unchanged 160 KiB limit;
exact expansion restores 242,164 bytes. All 118 detail-table entries are used and
their hashes verify. The original native transport is 221,922 bytes, within its
unchanged 250 KiB limit. Full decoded logs remain in recovery scratch; the
completed job log was fetched once. No Actions artifact or cache was used. The
recorded static link closure and binary hash do not constitute an inventory of
every linked system archive's bytes.

## Remaining boundaries

This implements the selection contract and real parent wiring. The component
fixture does not construct the full Server, run launchd or establish a live
shared-master mount topology. The selected private view remains distinct from
the legacy lower and Server installation declarations. Full startup must join
those responsibilities explicitly before an authenticated guest open/read route
can use the protected image. Guest authority activation still returns
`EOPNOTSUPP`; no on-disk record enables it.

After that join, continue through authenticated Process/Thread identity, Darwin
set-ID exec and unchanged sudo acceptance. SQLite mutable persistence and
database/native-file recovery remain separate work. The fork work branches are
the only publication targets; upstream PRs, protected integration branches and
the historical guest acceptance ledger remain outside this component change.
