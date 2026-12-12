# Native pathname work and approved validation

## Status and authorization

The v38 feature batch was completed and manually reviewed before validation.
The user then authorized tests and CI in the same request: "Another. After this
one, tests and do ci/cd. Fix anything that needs fixing." This supersedes the
earlier test pause. Historical checkpoint records retain the restrictions and
results that applied when they were written.

The Server source is `1c6647912fa64a82baa906473628a1242d72cab9`, tree
`c4c53ebf057912d9777e0c94cc95689f585e7caa`, descended from
`b090e57c6c636c3db4eb58e6ac9c54ab1d3fe62a`. The root baseline is
`13c4c9605fd93778185dba7f3ddf1e6d336d6dd5`. Development remains on
`work/sudo-managed-exec` in the user's forks. XNU, dyld and Libc pins are unchanged.

Local validation covers the accumulated v36/v37 work and this increment.
The full production build and fixed-VM run are pending at this source checkpoint.
The subsequent fixture correction and successful exact-source full run are
recorded in [the completed validation report](NATIVE-PATH-VALIDATION-2026-12-11.md);
the preparation state and local attempts below remain historical evidence.
Unmodified sudo remains **NOT_QUALIFIED: 9 passed / 10 failed / 5 not run**.
Restricted startup and production activation remain **OFF**.

## Implemented behavior

Seven retained authority operations now accept `NativeWorkContext` and return
`NativeWorkOutcome`: status, readlink, directory search, retained parent and
child lookup, access, and open. Their existing integer-returning overloads remain
available. Controlled admission uses the existing timed authority lock and
checks retirement before publishing candidate status, link text or references.
Reference issuance marks authority history only when publication succeeds.
Concrete permission, native and identity errors retain their existing behavior;
a pure stop does not poison authority state.

PathResolver carries the same context through resolve, status, readlink,
access, open and selected-open operations. Traversal checks each path component
and symlink substitution, passes the context through lower authority admission,
and publishes only a completed candidate. Cancellation cannot be interpreted as
an allowed missing final component. Existing root/cwd/dirfd confinement,
credential basis, symlink policy, dotdot and trailing-slash semantics remain.

The existing owned executable-preparation worker now uses this controlled
resolver before preparing its retained executable image. Its copied predicate
reads the worker's retirement token; Process still performs the authoritative
publication-status check. This closes the legacy resolver wait in that path.
It does not move every synchronous pathname RPC into a worker or interrupt a
native syscall already in progress.

## Validation and fixes

The first validation attempts exposed stale host fixture signatures from the
two previously untested batches. The fixtures now use the production typed work
and cancellation-domain objects, and extract the actual native-outcome and
image-selection helpers. Existing assertions were preserved. Two region-query
worker-count expectations were updated for the deliberate owned-worker design;
their independent no-text-fallback and mapping assertions remain. The allocation
failure sweep also covers cancellation-domain allocation.

| Local target | Final result |
| --- | --- |
| Native-work lock/deadline controls | 5 passed |
| Retained-image transport | 37/37 |
| Executable preparation | 21/21 |
| Path context / resolver / queries / mutations | 50 / 107 / 50 / 143 passed |
| Authority records / accounting / resume / native authority / bounds | 83 / 2 / 1 / 144 / 30 passed |
| Exec attempts | 166/166 |
| Exec transport / generated constructors | 463 / 57 passed |
| Read-only generator / client / no-cloexec / dispatch / queue / registration | 26 / 1008 / 9 / 675 / 28 / 24 passed |
| Fork completion under UBSan | 38/38 |
| Actual scheduler blocking / region / ordinary lifetime / lifetime scheduler | 9 / 19 / 9 / 6 passing groups or checks |
| Process filesystem / open descriptions | 625 / 640 passed |
| Composefs ordinary-refusal build and invocation | passed; runtime not admitted |
| XNU executable preparation | 19/19 |

Counts use each target's own reporting unit; they are not one aggregate test
count. The authority bounds checks are listed once. Failed attempts and their
subsequent successful results remain in the private validation record.

The focused root contracts ran 173 cases: 162 passed, one existing native
root-owned-loader prerequisite skipped, and ten native-observer cases failed
locally at initial ptrace admission. The unchanged XNU memory controls reported
24 failures among 39 checks with native `process_vm_*` calls returning EPERM.
This host reports an active syscall filter. Those observations are consistent
with local execution restrictions, but do not prove their exact cause or count
as passes. The same checks remain required in CI without weaker assertions,
new skips, fallback success, or host policy changes.

New controls cover canceled and expired lock admission, a deadline spanning
transport admission and polling, pre-send preservation versus post-send channel
retirement, exact accepted-work provenance, inherited retirement, unchanged
outputs on stopped traversal, and cleanup after actual executable-copy progress.
The copy observation uses a test-only linker wrapper forwarding the real write.

## CI boundary and remaining work

The existing managed-exec workflow includes these relevant component checks,
the actual production core build, and its Linux 7.3 VM replacement/lifecycle
cases. The root source commit opts in with `[ci managed-exec]`. The GitHub-hosted
runner and `ci-approval` environment remain; no paid infrastructure, caches or
artifact uploads were introduced. Source publication is not runtime activation.

Before this run, the last validated runtime was root
`776de5bb58dfb06435f5eb79ad162c313a8f23f8`, Server
`5abcdb3fb892dd009f71305d1a469899603b3b9f`, in
[run 48868540062](https://github.com/burdettadam/darling/actions/runs/48868540062).
The new CI result must be recorded against its exact tested root commit.

Cooperative checkpoints do not guarantee callback completion time. Process lock
waits, unconverted callers, native calls already executing and bounded record
search internals remain outside some checkpoints. No blanket join was added.
Final predecessor destruction, all-old-work completion, observer retirement,
restricted activation, selected native fork and full sudo/plugin execution
remain separate unfinished milestones.
