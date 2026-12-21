# Composefs authority native investigation evidence

4 December 2026, America/Denver. This directory preserves the first failed native
attempt and the passing rerun for the distinct Composefs-to-authority investigation. The original
[Composefs responsibility comparison](../../COMPOSEFS-INVESTIGATION-RESULTS-2026-12-04.md)
and [plain EROFS authority control](../../EROFS-AUTHORITY-RESULTS-2026-12-04.md)
remain separate evidence.

## Original failed attempt

| Item | Recorded value |
| --- | --- |
| Workflow | [Run 47414213223](https://github.com/burdettadam/darling/actions/runs/47414213223), attempt 1, job `145325496001` |
| Branch | `test/sudo-composefs-authority-linux73` |
| Root source | `9c2e0c133cb0b84b9ee1dadadfa3b38e31b39d59` |
| Server source | `d74277ce65b9cc3c8006c635261476c00e4127e3` |
| Observed VM kernel | `7.3.7-070307-generic` |
| Source membership | 35 root files and 77 server compilation inputs |
| Outcome | Host, guest and native reports failed; `authority_joined` remained false |
| Recovery verification | [Exact source and receipt checks](failed-attempt-1/verification.json) |

The native controller stopped with `KeyError: 'profile'` immediately after a
successful `composefs-probe profile` invocation. That command returns its
profile fields at the top level; only the separate build response nests them
under `profile`. The controller used the build shape for the profile command.

All three explicit-policy installation publications completed. The failure
preceded the Composefs build, mount and C++ authority capture, so no guest
permission, cross-generation, policy-isolation or description-lifetime behavior
was exercised. The reports record cleanup of the private procfs/namespace,
all children and the fixture, with unchanged outer mounts. They do not turn an
early failed experiment into a passing authority result.

The subsequent profile-shape correction was published at root
`0dc0008b74d218d5476725d2720e41408b5b8252`, retaining the same server pin. Its
focused regression consumes the observed flat response and requires the literal
boolean false for `production_activation`. The passing rerun is recorded
separately below; these original failed receipts remain unchanged.

## Passing authority rerun

[Run 47415431728](https://github.com/burdettadam/darling/actions/runs/47415431728),
attempt 1, job `145329752568`, completed successfully on the corrected root
`0dc0008b74d218d5476725d2720e41408b5b8252` and the same server
`d74277ce65b9cc3c8006c635261476c00e4127e3`. The host, guest and native reports
all record `completed`; the explicit authority join and required behavior checks
passed. See [attempt 2 verification](attempt-2/verification.json).

| Observation | Actual result |
| --- | --- |
| Positive-path assertions | 466, including observation helpers |
| Confinement-loss assertions | 205; access refused and withdrawal remained sticky |
| Entries | 12 in each selected image |
| Image-local native FID collision | Observed; complete authority keys still rejected cross-generation use |
| Same-image policy isolation | Passed with a distinct explicit config-owner declaration |
| Shared paths/descriptions and old-description lifetime | Passed |
| Idle capabilities | Exactly two root descriptors, no data descriptor before actor release |
| Actor identities | Real/effective/saved/filesystem UID/GID 1001; group 1001; effective/permitted/inheritable/ambient capabilities zero; no-new-privileges one; dumpability zero |
| Same-UID sibling controls | Two siblings per actor; four `EACCES` refusals each, 16 refusals total; all reaped |
| Mount profile | Both images used the source-FD route with no proc-path fallback; readonly/nosuid/nodev OverlayFS views with required fs-verity |
| Cleanup | Both actor descriptor sets retired; mounts, private procfs, namespace, fixture and VM retired; all children reaped; outer mounts unchanged |
| Wider qualification | All ten fields remain false |

The exact executed C++ consumer SHA-256 is
`76403c39b93c2cef6fb9c91b04bef06e7a3f556828ea14dd7d75c283b57d99c8`.
Its 77-file compilation-source digest is
`643676fec3e6529babc4b436d76f7e759da759dd15792972e6ae5a5c5cc4a1e8`;
the 35-file root-source digest is
`5b1aa45d6db2e47679466692dcb0c783d0ff03a78068d7fa814595be9596f653`.
All source membership and hashes were checked against the exact Git objects.
The input/receipt and authority-observation validators were reconstructed from
that frozen source before checking the saved result. Later working-tree changes
were not used to validate this earlier run.

The VM ran `7.3.7-070307-generic`; the GitHub runner host remained
`7.0.0-1020-azure`. Both mounted views remained attached until consumers retired.
This run does not extend the separate upstream GC investigation or prove
detached-root lifetime. The deliberate confinement-loss case tests withdrawal,
not confidentiality during the unconfined interval.

## Compact source and output preservation

Each attempt's `report.json`, `guest/guest-report.json` and `guest/native.json`
are the exact single-line JSON bytes recovered from its original job log, with
their terminating newlines. The latter two reconcile to the original host
transport's byte counts and SHA-256 values; native stdout/stderr also reconcile
to the guest report. Empty `guest/native.stderr` is retained explicitly.

The remaining preserved inputs are the VM contract (`guest-input.json`), build
report, loader manifest, source inventory and host/guest tool inventories. The
contract binds the exact root/server sources, compiled C++ consumer, Rust probe,
payload, runtime library contents, kernel and build inputs. Recovery compared
all 112 source hashes with Git blobs at the recorded commits and verified the
root's server gitlink. Runtime binaries themselves are not duplicated here.

Host and guest source inventories were byte-identical before and after the run
and to one another. Each tool inventory likewise matched its corresponding
after-run copy. Only one copy of each identical inventory is preserved;
each `verification.json` records these comparisons and all retained file hashes.
The original host transport retains the expected guest-file hashes as well.

`workflow.json` is a compact selection of live GitHub run/job metadata. The
recovery verification is a derived receipt, not another runtime execution.
The complete job log, package listing and duplicate inventories are deliberately
omitted from this compact recovery directory; the linked workflow remains their
source. No CI artifact or cache was created by this recovery.

## Scope

Every recorded wider qualification field remains false: runtime admission,
production backing, trusted selection, continuous integrity, guest execution,
guest-root authority, overlay copy-up, package lifecycle, migration and
power-loss recovery. The passing component run supplies no upstream sudo
qualification and no uninterrupted production startup/capture/drop evidence.
Further capture/drop development has separate source and qualification; it
inherits no passing result from these frozen inputs.
