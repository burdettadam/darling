# Authenticated pathname stat dispatch

This candidate advances the sudo metadata path from private typed queries to
the actual public `stat` and `lstat` entry points in an isolated qualification
build. Production activation and the unchanged sudo acceptance ledger remain
separate gates.

## Namespace decision

The Server owns the decision. The guest does not infer native routing from a
missing object, unavailable capability, refused attachment or failed request.

| Authenticated startup state | Result |
| --- | --- |
| Live immutable Legacy owner, admitted Process/Thread, no current or previous development attachment | Native, with no supplied metadata |
| Selected Composefs owner matching the Process attachment | Managed metadata after effective-credential traversal and publication recheck |
| Empty, stale, mismatched, unadmitted or conflicting selection | Terminal error |

The dispatcher reuses the recorded regular-file, directory and symlink
projection. Follow and Retain are explicit final-component policies. Selection
grants neither a read lease nor a native descriptor. Relative managed paths
remain unsupported until cwd and directory anchors have their own authenticated
contract; native relative paths retain the existing resolver.

## Negotiation and compatibility

The existing status wire shape is unchanged. Capability `8192` advertises the
new combined dispatch operation; a selected managed peer advertises the full
mask `16383`. An authenticated Legacy peer advertises only `8192`, so older
managed adapters still refuse because their required capability set is absent.
The new adapter checks the dispatch capability before sending the appended
request. This matters because older Server versions reject unknown call
numbers before constructing a reply.

The actual dispatch authenticates again after negotiation. A native reply must
have empty metadata, a managed reply must have a valid typed tuple, and neither
an error nor an unknown route invokes the native callback. The historical
regular-only pathname operation checks object kind before reporting fields,
preserving its nonregular refusal when reporting policy is absent.

## Guest boundary

Both Darwin stat layouts use one fault-aware capture of the original guest
pathname. The native callback receives those retained bytes and keeps the
existing BSD error convention. Managed conversion and counted copyout share
the prior typed stat implementation. Direct `fstatat` behavior is unchanged.

`DARLING_TEST_PATH_STAT_DISPATCH` defaults to OFF and requires the isolated
readonly stat probe profile. Its definition applies only to `emulation`, not
`emulation_dyld`. The signed fixture checks ordinary libc `stat`/`lstat` calls
as well as both lower syscall layouts, including literal and followed symlinks,
recorded identity, mode-zero metadata, missing paths and output faults.

## Qualification and next gates

Implementation branches are `work/sudo-path-stat-dispatch` in the Server and
XNU forks. Root profiles are `test/sudo-path-stat-dispatch-native` and
`test/sudo-initial-macho-stat-dispatch-linux73`. Exact commits, commands and
observed outcomes are recorded in [LATEST-CHECKPOINT.md](LATEST-CHECKPOINT.md).

The signed profile covers selected Managed startup. Native Legacy selection
has component controls; an actual signed Legacy guest witness remains a
separate requirement before general public activation.

Passing a bounded profile does not enable production routing. Remaining work
includes authenticated relative anchors, coherent public open/read/ownership
behavior, stable image and target lifetime, irreversible read delivery,
descriptor inheritance and managed execution. Unchanged sudo/PAM/policy/PTY
acceptance follows those gates. No upstream submission is part of this change.

Provenance: existing public Darling source and its documented private protocol,
the prior typed metadata qualification profiles, and the public stat contract.
No restricted Apple implementation material is used.
