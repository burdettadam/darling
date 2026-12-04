# Composefs capture/drop component evidence

This directory records the subsequent path-based native capture/drop increment.
The earlier two-image authority result is preserved separately in
[the recovered authority evidence](../composefs-authority-native-2026-12-04/README.md).

The implemented server is `49bbe701d0b12df9a74fff9b4d27a5035c7d55d2`, tree
`a56358023108c14b952d0b9cf3ca3b2537fdfb96`, based on
`d74277ce65b9cc3c8006c635261476c00e4127e3`. Local candidate
`33c9c631b4f206b8b924025798ecbfa25621f36b` has the identical published tree.

## Focused local checks

- `local/server-checks.json`: exact commands, output, baseline commit, changed
  file hashes and diff hash. The Composefs and directory native consumers build
  through their ordinary compiler recipes and their ordinary refusal modes
  pass. The existing transition model passes 45 checks and the startup ownership
  model/ordinary controls pass 17. Source hashes remain unchanged during the run.
- The direct-inclusion protected-reader GCC driver fails on
  `-Werror=subobject-linkage` at both the baseline and changed source, with the
  same affected declarations. Both complete diagnostics are preserved. No
  compiler flags or assertions were changed to suppress the result.
- `local/harness-checks.json`: the final local VM/receipt/harness contracts and
  before/after source hashes. The runtime-union test's loader-ownership skip is
  recorded explicitly. Local checks do not provide a native-root success.

## Passing native capture/drop component

[Run 47417239407](https://github.com/burdettadam/darling/actions/runs/47417239407),
attempt 1, job `145336101803`, passed on root
`3530242a743154ca6315daa1212c19a1a55581bb` and server
`49bbe701d0b12df9a74fff9b4d27a5035c7d55d2`.
The [verification receipt](attempt-1/verification.json) checks this exact source
and runtime separately from the preceding two-image authority result.
Host, guest and native reports all record `completed`; both `authority_joined`
and `capture_drop_joined` are true through every report layer.

| Component observation | Actual result |
| --- | --- |
| Original two-image authority | 466 assertions; 12 entries per image; native FID collision observed; cross-generation refusal, same-image policy isolation and old-description lifetime passed |
| Original confinement-loss control | 205 assertions; refusal and sticky withdrawal passed |
| New native capture/drop route | 273 assertions; transition completed; original signal mask restored; explicit guest policy and shared paths/descriptions passed |
| New actor at readiness | Exactly one retained mounted-root descriptor; no data descriptor; ordinary real/effective/saved/filesystem UID/GID 1001 and supplementary group 1001 |
| New actor confinement | Dumpability zero, no-new-privileges one, effective/permitted/inheritable/ambient capabilities zero |
| Same-UID sibling controls | Four original siblings plus one capture/drop sibling; four `EACCES` refusals each, 20 total; all reaped |
| Wrong selected image digest | Terminal exit 71 before readiness, empty stdout, child reaped; diagnostic reported a stale file handle |
| Mount profile | Source-FD mounting for both images, no proc-path fallback; readonly/nosuid/nodev OverlayFS views with required fs-verity |
| Cleanup | All actor descriptors and child processes retired; both mounts, private procfs, namespace and fixture retired; VM reaped; outer mounts unchanged |
| Wider qualification | All ten fields remain false; new actor and wrong-image control explicitly report `production_startup: false` |

Assertion counts include observation helpers. The VM kernel was
`7.3.7-070307-generic`; the public GitHub host remained `7.0.0-1020-azure`.
The fixture owns the attached mounts through descriptor retirement. This result
qualifies the bounded native capture/drop component; complete production startup,
authenticated guest syscalls, Darwin exec and unchanged sudo remain unqualified.

## Exact source and compact receipts

Recovery compared all 112 bound source files against Git blobs at the recorded
commits: 35 root inputs and 77 server compilation inputs. The root server gitlink
matches the server source. The input, native-receipt, original authority and new
capture/drop validators were reconstructed from that frozen source; current
working files and the preceding authority implementation were not substituted.

| Binding | SHA-256 |
| --- | --- |
| Root source inventory | `704054978ede531f1daa4bc26939c2a75f2aaaec1e4944e404f071f6cdf14a7c` |
| Server compilation inventory | `49779644a5c78648638e89a5fc9569221125a5b190dfac02950ec793b0dddeb2` |
| Executed C++ consumer | `502aa344ed11f5892c88e639ff278ad12b925897118771c68c6b352358b78f48` |

`attempt-1/` preserves the exact host report, guest report, native report, empty
native stderr, VM input contract, build report, runtime loader manifest, source
inventory and host/guest tool inventories. All seven extracted guest files
reconcile to the host transport's byte counts and hashes, with native stdout
and stderr also bound by the guest report. Before/after source inventories were
byte-identical across the host and guest; each tool inventory also matched its
after-run copy. The verification receipt maps these identical originals to one
preserved copy and records every retained file hash.

`workflow.json` is compact GitHub run/job metadata; `verification.json` is a
derived recovery check, not another execution. The full log, duplicate
inventories and runtime binaries are not duplicated here. The linked workflow
retains the original log. No CI artifact or cache was created by this recovery.
