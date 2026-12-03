# Installed payload capture and Process cleanup — 3 December 2026

This batch continues the recovered **Branch · Integration Result Review** work,
including milestone 1 implementation. It follows the user's instruction to make
coherent changes with short local controls and avoid another long CI cycle.
The accepted ownership source remains explicit installation-supplied guest UID,
GID and mode. Native Linux ownership and permissions remain backing constraints.

The root base is `c13414070aa8af61c5fabbfd737981760544fd98`, and the server base is
`50b8925be31f7dd2c296d901dec188fa9a2a3028`. XNU remains
`25f43c3bf5ae3bbc837f00470883e3bafe9e48b1`, Libinfo remains
`52801f36331f16328d8c532684b207933196ff8a`, and unchanged sudo remains
`d1b48c651cec19fe37d1f0d3299d2283fb0f88e4`. The containing root commit's gitlink
identifies the resulting server composition. Local source inventories record
the exact bytes exercised before publication.

**The sudo replacement remains NOT QUALIFIED.** This batch does not replace the
latest complete guest result: candidate 18 passed 9 gates, failed 10 and did not
run 5. That candidate's full source build, installation, 146 required host cases
and two 32-case unchanged-sudo recipe suites passed. Its ownership and privileged
entry prerequisites did not. No full build, guest, workflow or native privileged
installation experiment ran for this new composition.

## Installer records actual declared file contents

The ordinary full installation now finalizes an optional `payloads.manifest`
after all payload and declaration rules. The record binds the exact declaration
generation to the size and SHA-256 of every explicitly declared regular file.
Directories and symlinks stay in the existing declaration catalogs. The file set
must match those catalogs exactly; undeclared files receive no default metadata.
Guest UID/GID/mode still come exclusively from the authored declarations.

The producer uses held native directories, no-follow opens and bounded streaming
reads. Missing files, symlinks, FIFOs, nonregular objects, invalid catalog sets,
conflicting declarations, changed inputs and exceeded limits fail explicitly.
It withdraws its previous ordinary completion record before capture, writes a
new private file, renames it into place and verifies the published bytes. Failed
publication removes only the producer's own output. Catalog updates also
withdraw old payload records, including selected-component updates and failures
validating generated catalog inputs.

The record is a content observation, not an installation epoch or proof that
the original file can never change. A failed child install before the catalog
phase may leave an old historical record alongside changed bytes. Concurrent
installers and whole-install rollback remain outside this mechanism. Capturing
bytes later must verify them against the record; it cannot simply trust that a
past full install succeeded.

### Correct installation order

Review found that CMake's former `CMP0082 OLD` behavior ran root install rules
before subdirectory rules even when the root finalizer appeared last in source.
That could record old component bytes or run before those bytes existed. The
root minimum is now **CMake 3.14**, and the payload finalizer requires
`CMP0082 NEW` and rejects parallel subdirectory installation. The declaration-only
module still supports CMake 3.13. Payload finalization requires host Python 3.7
or newer, without third-party Python dependencies.

The root rules now explicitly preserve the needed order: shutdown of the
selected direct installation, base directories and aliases, component payloads,
declaration catalogs, then the payload record. The base `etc` and `var` aliases
must exist before components install files through them. Staged installation
still skips shutdown. The shutdown hook and payload finalizer use the runtime
prefix. Existing `InstallSymlink` rules still embed their configured prefix, so
this change does not claim arbitrary runtime relocation of the whole image.

Actual child-directory controls cover first install, byte replacement, shutdown
failure before writes, interruption after a child replacement, staged install,
and files installed through the root's real `etc` and `var` aliases. The original
28-entry core-layout expectations remain intact. See the detailed
[format and installation contract](../../cmake/guest-metadata-payloads.md).

## Server returns installer-matching sealed copies

An eager installation snapshot accepts an absent payload record as the existing
declaration-only state. A present record must have the exact schema, generation
digest and regular-file set. The protected-input path applies its existing
native protection rules to this new input too. Conflicting content records for
retained hard-link aliases are refused. The exact payload record has its own
digest, separate from both declaration content and snapshot lifetime identity.

`capturePayload` takes a caller-supplied read-only regular-file descriptor and
the exact retained snapshot token. It requires membership of that same held
native object. It does not reopen an O_PATH installation member or upgrade the
caller's native access. It copies bytes into its own memfd, seals that copy
against writing, growth and shrinkage, and then hashes the sealed copy. Only a
matching size and digest produce a read-only result. Hashing after sealing is
essential: checking only the source or a still-writable copy would not establish
the contents returned to the next stage.

The returned immutable copy, source object and snapshot binding can outlive the
original snapshot. Failure leaves previous outputs unchanged. The source inode
itself remains mutable. This API does not establish current installation
freshness, persistent prefix origin, the caller's authorized route, guest access
rights or set-ID eligibility. Those decisions still belong in the shared
operation path and authoritative Process state. See the
[server reader and capture contract](../../src/external/darlingserver/tests/guest-metadata.md).

## Unpublished Process state has an owned cleanup path

The previous registration constructor could acquire a native task whose raw
callback context was the Process before publication had a reliable cleanup
owner. A later allocation, semaphore creation or monitor-registration failure
could leave the native context alive after its C++ owner was gone. Deferring
cleanup through ordinary `kernelAsync` was insufficient because queue or worker
allocation could fail while already unwinding.

Registration now first creates a shared Process owner, its lifetime descriptor
owner and a prepared cleanup job. Registry prepares all three index slots before
initialization acquires native task state. It reserves the Process identity
before `dtape_task_create`, which caches that identity immediately. Once an ID
has been handed to initialization it is consumed even if initialization fails;
a native task surviving asynchronous cleanup cannot share its cached ID with a
later registration. Allocation failures before that handoff still preserve the
counter. Reentrant lookups, size and entry copies hide empty provisional slots.

A move-only pending-registration guard owns the incomplete Process until both
initialization and monitor registration succeed. Failure posts a prepared job
that destroys the fork semaphore and releases the native task on a kernel
microthread. A self-reference keeps the Process callback context alive until
the native task's actual final disposal, even if another retained task reference
outlives the first cleanup callback. Parent-task retention has its own prepared
release job, allocated before the retain and tied to the exact selected task.

The server starts a dedicated cleanup microthread before accepting ordinary
registration. Its C++ owner, startup stack, callback and reusable native queue
slot are prepared before native thread creation. Startup performs the existing
microthread-required dtape initialization and waits for the worker's first park.
Posting transfers an already-owned intrusive job and wakes the existing worker;
it does not allocate a queue node, create another native worker or use the
allocating general `kernelAsync` queue. The existing scheduler releases the
queue lock only after parking, avoiding a lost wakeup. Callbacks execute after
that queue lock is released.

This lane is restricted to reference and semaphore cleanup. A callback must not
wait for another job on that same lane. The worker has process lifetime; it is
not a general shutdown protocol. Ordinary Thread constructor rollback and the
general `kernelAsync` allocation/exception boundary remain separate work. This
batch changes no credential formula or native fork-boundary authority.

## Direct uninstall keeps its selected installation

The direct uninstaller accepts an explicit absolute prefix, or resolves one
installed launcher once. A missing launcher no longer falls back to the current
directory. The configured CMake uninstall target passes its own prefix. A sudo
handoff preserves that prefix as a separate argument instead of rediscovering
the target from a different PATH or constructing a `su -c` command.

Shared deletion parents must not be symlinks. The existing shutdown helper must
succeed before any removal. Removal failures stay failures, and the launcher is
removed last. The dedicated Darling payload tree retains its existing removal
scope. Guest metadata cleanup uses only bounded, validated component basenames
from `generation.manifest`; it does not glob arbitrary JSON files or use catalog
payload paths as deletion targets. A matching ordinary payload record can be
removed after header and generation verification. Unlisted or unvalidated
metadata is retained and reported. Empty parent directories alone are pruned.

This is bounded direct-install cleanup, not package-manager transactional
removal or a race-proof filesystem transaction. The original production shutdown
helper is unchanged. Its older fixture needed a realistic private installation
and native parent/executable attribution; all fourteen original scenarios and
assertions were preserved. See the
[uninstall controls](../../tests/direct-uninstall.md).

## Local validation and exact evidence

The [evidence index](local-evidence/payload-lifecycle-2026-12-03/index.json)
records commands, source hashes, logs and limitations. It preserves earlier
failed reproductions and superseded input cohorts rather than relabeling them
as passes. The final composed local result is recorded in
[report.json](local-evidence/payload-lifecycle-2026-12-03/report.json).

After recovery, all **19 focused drivers passed** in **39.983 seconds** on
3 December 2026, using two local jobs. The before/after inventories are identical
and contain **865 source objects**: 131 root-repository objects, 260 server
objects and 474 XNU objects. Their recorded bytes, modes and symlink targets
were checked again when this evidence was copied. The report, both inventories
and all nineteen driver logs are preserved byte-for-byte, and their hashes match
the report and evidence index. Recorded HEAD/tree values identify the committed
bases at execution; the inventories identify the actual working-tree inputs,
including new files that were not yet tracked.

The composed run covers declaration and payload installation, direct uninstall,
the existing filesystem adapters, held metadata, Process/Registry cleanup and
exec transport/loader controls. It was not an execution of the complete host
suite. Five server drivers retain their explicit undefined-sanitizer setting;
the earlier address-sanitizer reader/capture receipt remains separate evidence
for its own input cohort. The earlier 71-test acceptance result and all fourteen
legacy shutdown scenarios also retain their separate receipts and limitations.

Future complete compositions now require **154 unique host test names**: the
unchanged 128-case baseline and 26 recovered component controls. This adds
`guest_metadata_payloads`, `direct_uninstall`,
`darlingserver_workqueue_prepared` and `darlingserver_kernel_cleanup`. The
acceptance tests exercise every required name's absence as a failure. That new
requirement is not a claim that all 154 ran in a full build in this batch.

Local native fixtures use real production code at their documented extracted
method or linked-module boundaries, with controlled dtape/guest endpoints.
They do not execute the complete server. The available local compiler is GCC,
not the production Clang build. The updated native installation harness was
strictly compiled and its ordinary refusal paths were exercised; no privileged
native positive or mount test was attempted here. The earlier successful
34-second native protection run remains evidence for its old exact composition.

## Remaining work and explicit pauses

The next filesystem boundary still needs complete shared ancestor/object
authorization, trusted creation receipts, persistent prefix origin, copy-up and
alias continuity, restart/migration semantics and the unresolved host-group
projection. A stat-only owner substitution would not satisfy those requirements.

Automatic approval review rejected the delegated XNU ancestor-resolution work
with the stated reason **“flagged for possible cybersecurity risk.”** That task
was left paused, with no XNU implementation change in this batch. The previously
rejected libkqueue public event-receipt repair also remains paused and was not
retried. No alternative tool or agent was used to bypass either rejection.

Actual native fork-boundary credential capture and an independent managed-exec
completion witness remain required. The saved-ID pair contract separately needs
permitted behavioral evidence and the explicit maintainer approval required by
AGENTS.md sections 3 and 10; proposed answers and local cleanup tests are not
that evidence or approval. Direct unchanged sudo, PAM, policy and command/terminal
qualification depend on those real prerequisites. Genuine package install,
upgrade, removal and rollback remain outstanding after runtime qualification.

Development and publication remain on the user's public fork work branches.
Neither protected integration/PR branch is moved. No upstream PR, issue, comment
or message, full CI run, paid infrastructure, cache or artifact upload is part
of this batch.
