# Protected installed payload capture — 3 December 2026

The existing bounded native installation workflow passed its new payload
controls in [run 47066108124:1](https://github.com/burdettadam/darling/actions/runs/47066108124).
The workflow timestamps span 60 seconds. It used the existing `ci-approval`
environment and standard public GitHub-hosted runner, without a Darling guest
build, caches or artifact uploads.

| Source | Exact revision |
| --- | --- |
| Work-branch implementation | `ec9842fad4cb224f9b0905573cc4a022995f06e1` |
| Executed test-branch commit | `60111e1c62422bba8848904039d02a117fa0e420` |
| Shared root source tree | `31b5425d796b5958442c4ba4cbe68034ae68f2fb` |
| Server component | `c0942ccd003b181db7ab389539a8e9e7914df695` |

The test commit preserves the previous test-branch history and uses exactly the
work-branch tree. The [source inventory](local-evidence/protected-payload-2026-12-03/hosted/source-inventory.json)
is identical before and after execution. The [evidence index](local-evidence/protected-payload-2026-12-03/hosted/index.json)
binds the retrieved workflow record, report, observations and logs. Original
native/build/producer log hashes match the report produced by the runner.

## What actually ran

The control ran on x86_64 Ubuntu 26.04, kernel `7.0.0-1018-aws`, with ordinary
native caller `1001:1001` and an ext-family lower backing. Its unchanged fixed
supervisor created the protected fixture and actual kernel overlay. Each
reader permanently dropped native privilege before opening its own readable
source. No privileged readable source descriptor was supplied to the reader.

Three fixed fixture variants were produced by actual full CMake installation,
including the ordinary Python payload finalizer. The native probe linked the
production installation reader, protection checks, held object implementation,
and sealed payload capture. It did not execute the complete Darling server.

| Added observation | Result |
| --- | --- |
| Protected matching record and source | Exact expected bytes returned in a separate read-only copy with the retained protected source/snapshot binding |
| Sealed copy | All four seals observed; writes, growth and shrinkage through a writable description of that copy refused |
| Snapshot lifetime | Captured bytes remained readable after the originating declaration snapshot object was released |
| Ordinary-owned or writable record | Load refused with `EPERM` |
| Malformed record | Load refused with `EINVAL` |
| Record for another declaration generation | Load refused with `ESTALE` |
| Changed native source bytes | Same-object, same-length byte change observed, and payload capture refused with `ESTALE` |
| Restored native source bytes | A subsequent complete positive capture passed |

All original mandatory controls remained present and passed. The actual
ID-mapped mount refusal also passed. The FUSE-specific fixture remains
`NOT_RUN`; no FUSE daemon was added. Every child was reaped and the fixed
fixture subtree was removed. No failed observation was replaced by cleanup
success.

## Qualification boundary

These observations establish protected input handling and installer-matching
immutable **copies** on this native configuration. The installed source remains
mutable, as the changed-byte control explicitly demonstrates. Installation
freshness, persistent prefix origin, shared guest access/ownership, set-ID
eligibility, fork/exec credential transitions and guest execution all remain
independent requirements. All eight qualification fields in the executed
[report](local-evidence/protected-payload-2026-12-03/hosted/report.json) remain false.

Candidate 18 remains the latest full guest execution: **9 passed, 10 failed,
5 not run — NOT_QUALIFIED**. This native result does not change that ledger or
qualify the later Thread-registration composition.
