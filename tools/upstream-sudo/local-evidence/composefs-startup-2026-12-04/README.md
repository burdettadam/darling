# Composefs fixed-instance startup evidence

This continuation adds a dormant typed startup owner and exercises the existing
instance topology around the passing native capture/drop component. The earlier
[capture/drop evidence](../composefs-capture-2026-12-04/README.md) remains a
separate frozen result.

The implemented server is `dba11441cdbdeced260b75237bc22e10b6c6ecbc`, tree
`a437b4761ddd2baa7b4c4146b27ee0299463f97b`, based on
`49bbe701d0b12df9a74fff9b4d27a5035c7d55d2`. Local candidate
`0c69738e7c60d291dac79d7ff6c1decb13f911df` has the identical published tree.

## Local source checks

- `local/server-checks.json` records 25 passing explicit-model ownership checks,
  the strict native consumer build and its actual ordinary refusal controls.
  The initial model compile's missing `<cstdint>` and its correction are retained.
  A final build-recipe correction keeps the new compilation unit Composefs-only;
  its passing follow-up build, exact final source hashes and binary digest are
  recorded separately from the original passing batch.
- `local/harness-checks.json` preserves exact commands, output and stable source
  hashes. The VM/receipt suite passes 15 tests, with its existing root-owned-loader
  precondition skip; the separate staged protocol/lifecycle contract suite passes
  13 tests. These tests do not mount native images or qualify guest execution.
- `local/partition-followup.json` records the six added authored-size regression
  controls and all 19 passing startup contract tests. The new both-profile test
  fails specifically for the authority fixture against immutable root
  `e6a8091b0f1dc5b8b0e9a32c92fb027bab00b3b4`, then passes with the corrected helper.
  Both generations must declare the same positive shared size, and the actual
  common object must match it; object size and partition cardinality checks
  remain required. Protected native file observation is modeled in this local
  regression, and its scope does not extend to native mounts or collection.
- `local/cleanup-followup.json` records eight additional cleanup and descriptor
  controls, with all 27 startup tests passing. Immutable `342b978` fails all 15
  missing/false/integer fixture-removal evidence subcases; the current validator
  refuses them. Actor descriptor non-inheritance is exercised by actual ordinary
  processes. Root metadata, native cleanup and phase observations are explicitly
  modeled for control-flow tests; this local result does not qualify native
  fixture retirement. The shared native cleanup source and bounds are unchanged.
- `local/real-tu-syntax/receipt.json` records direct syntax compilation of the
  actual `darlingserver.cpp` and `server.cpp` production translation units with
  real production headers and freshly generated current RPC/config/rtsig inputs.
  Both pass using GCC 14.2. No Process stubs or edited production headers are used.
  The exact generated configuration and rtsig header are retained; reproducible
  RPC generation commands and hashes are recorded.
- `local/real-tu-syntax/final-source-check.json` preserves the final source
  comparison and the additional passing syntax check for
  `startup-composefs-generation.cpp` after its explicit `<new>` include.
  These are direct reconstructed compiler invocations, not the previous normal
  Clang 19 build configuration, linking, installation or a guest run.

## Native scope

The combined authority workflow now requires a third literal component outcome,
`startup_owner_joined`, after its previous authority and capture/drop controls.
Five fresh-repository cases cover normal retirement, helper refusal, terminal
capture failure, abrupt parent death and an explicitly retained namespace
descriptor. The native fixture launches and reaps the fixed upstream mount
helper, observes source-FD mounting before capture, and exercises the real typed
handoff while a launchd-like ordinary child waits in the same mount namespace.

Upstream GC must retain the selected image object, registered image symlink and
unique payload throughout live/pinned use, then collect them after all
required references retire while preserving the other generation and shared
data. The observer stays outside the tested instance namespace. Process,
descriptor and mount retirement, cleanup of every case fixture and cleanup of
the shared outer fixture are part of the result.
Capture-time validation has already hashed the regular payloads. The actor
retains no data descriptor during GC and reopens A-only afterward; this is not
a first-ever or cold-cache read. The fixture uses private mount propagation and
does not qualify live slave propagation, retained `StartupDirectories`, full
Server construction or actual launchd descendants.

## First native attempt

[Run 47423135236](https://github.com/burdettadam/darling/actions/runs/47423135236),
job `145356609140`, at root `e6a8091b0f1dc5b8b0e9a32c92fb027bab00b3b4`
failed with `ValueError: external fixture object sizes differ` before launching
the first startup actor. The upstream image build succeeded with the authored
64 KiB shared object and 4096/8192-byte unique objects. The reused partition
helper still required the original comparison fixture's 4 MiB shared size.
The narrow correction above preserves exact fixture binding and all other gates.
The original failed outcome is retained in [attempt-1](attempt-1/verification.json)
separately from the corrected source. Recovery verifies 37 root and 79 server
inputs against exact Git objects and reconciles all seven guest output hashes.
The original 466/205/273 assertion controls and 20 sibling denials passed, and
outer cleanup and source stability passed. All three combined join fields
remain false because the lifecycle did not execute.

## Second native attempt

[Run 47424502956](https://github.com/burdettadam/darling/actions/runs/47424502956),
job `145361351384`, at root `342b978449a3ccea4266199e63c9d934fd4f0274`
completed all five lifecycle cases. Normal and namespace-pin cases each passed
263 assertions; the terminal statuses were 0, 72, 71, -9 and 0 respectively.
Selected image objects, registrations and unique payloads followed every
required live/pinned/retired GC observation while B/shared data remained.
All instance children, mounts and private procfs retired. Startup sibling probes
added 12 denials to the preceding 20, for 32 `EACCES` denials in total.

Final outer cleanup failed with `ValueError: fixture object bound exceeded`:
all five completed repositories accumulated under the original 256-object
fixture limit. `root_fixture_removed` is false, so outer capture/drop and startup
joins are false and host/guest acceptance refuses. Final host inventories and
host source/tool stability were not reached; guest before/after inventories and
all seven transport outputs reconcile. This remains a failed combined attempt.
Its [frozen verification](attempt-2/verification.json) binds all 116 source files.

This correction retires each individually pinned case fixture through
the existing bounded cleanup, preserving the original object/byte/depth and
mount/identity protections. Its verified result follows.

## Passing third native attempt

[Run 47428748590](https://github.com/burdettadam/darling/actions/runs/47428748590),
job `145376116528`, passes at root
`c24abe5546157d51e299fd9c3477e0ad0435f026` and unchanged server
`dba11441cdbdeced260b75237bc22e10b6c6ecbc`, on actual Linux
`7.3.7-070307-generic`. See [verification](attempt-3/verification.json),
[native result](attempt-3/guest/native.json), [guest result](attempt-3/guest/guest-report.json)
and [host result](attempt-3/report.json).

| Case | Exit / assertion result | Case fixture removed |
| --- | --- | --- |
| Normal | 0; 263 assertions, 12 entries | `true` |
| Helper refusal | 72; no attachment, capture or readiness | `true` |
| Capture failure | 71; no ready owner | `true` |
| Parent kill | -9; adopted child also retires and is reaped | `true` |
| Namespace pin | 0; 263 assertions, 12 entries; pin outlives both processes | `true` |

Every fixture records its own root-owned `0700` identity pin, original 256-object
and 64 MiB bounds, and literal removal result. Inodes may be reused after prior
retirement; identity is checked within each case, not compared across cases.
The selected image object, image registration and unique payload follow every
live/pinned/retired GC observation while the other generation and shared data
remain. All instance children, mounts, namespace and procfs references retire;
the shared outer fixture is removed too. The original 466/205/273 controls pass
again, and all 32 same-UID sibling probes receive `EACCES`.

Host, guest, native and namespace receipts are complete and report all three
component joins true. Final source, tool, consumer, runtime and kernel/boot
artifact stability checks pass. All seven guest transport outputs reconcile
their byte counts and hashes. Validators reconstructed from the frozen source
accept the result; all 37 root and 79 server inputs match exact Git objects and
the server gitlink. CI runs all 16 VM tests and all 27 startup tests with zero
skips. All ten wider qualification fields remain false.

| Binding | SHA-256 |
| --- | --- |
| Root source inventory | `c63e26cd1b12a5f2f47d0b63054290b7bf0ca18ef54e9c6dc23f3b18c8149a9b` |
| Server compilation inventory | `86928e3031a57c59533fb8f6c0c0060d122f666d0127999b6db266854d46b93b` |
| Executed native consumer | `d447cafdf66806c375e08a124cab09b4f1585915919842fb28a6f50794305ecd` |
| Exact native receipt | `c174856b790e4bddb89dcd37f456b475e740f9ed5e9cfe4b7aa3496f80019203` |

The production
selection is still empty, and the installed-helper/source-FD-only contract,
complete Darling guest startup, authenticated guest routing and unchanged sudo
remain unqualified. Every wider qualification field remains false.
