# Resource installation and native capture continuation

3 December 2026, America/Denver. **Unchanged upstream sudo remains NOT_QUALIFIED.**

## Recovered publication

The previous conversation stopped after three of six parent tree batches. The
remaining source, original test results and publication journal were intact.
The existing publisher resumed the acknowledged journal, checked every returned
tree, and advanced the work branch with its expected-parent lease.

The recovered libarchive checkpoint is published as
`54aea069b91efd5da26c3b2333dd5c8b957a4b96`, with tree
`1c121b5bbc867ff7cbf1ae4ca45eb2eeb4c93a5d`. This exactly matches the frozen
local candidate. The previously published certificate provider was independently
read back before continuation. Completed build/test runs were not repeated to
recover the upload.

## Installation changes

### Literal names in the conventional install manifest

The shared archive installer now removes `DESTDIR` while pathname records are
still newline-delimited text. It then appends the serialized text without
iterating the records as a CMake list. Unmatched brackets and a trailing
backslash in installed basenames therefore preserve the following record and
its prefix. The interface adds no new filename restriction.

An actual component-install regression failed on all three unusual basenames
with the preceding implementation. It now passes, including a following normal
basename and a directory-only archive. All seven selected installer tests pass.
The original failing and passing outputs are retained in
[manifest evidence](local-evidence/manifest-installation-2026-12-03/README.md).

### Producer-owned XZ resources

The XZ/liblzma producer now uses the existing shared libarchive interface for
its public headers, documentation/examples and manuals. Its previous static
`usr` copy selected 41 regular files, 16 literal links and five directories;
the new archive and guest catalog describe that same 62-object payload.
The compiled library, executable and library alias keep their existing target
installation paths.

Selection belongs to the producer and is restricted to those public scopes.
An unrelated new `usr` subtree is rejected. Regular bytes, directory membership
and literal-link changes use the normal build dependency graph. The producer
supplies explicit guest `0:0` ownership and ordinary data/directory/link modes;
native source ownership and modes do not synthesize guest policy. There is no
new checked-in resource inventory.

The shared `usr/share/doc` parent moves from optional groff/CLI ownership to
core with its existing `0:0/0755` guest policy. Groff reuses that declaration,
so selecting the system XZ resources does not require CLI resources. Private
service and account trees remain outside this family.

See [XZ policy and tests](../install/xz-resource-metadata.md) and
[original producer evidence](local-evidence/xz-resource-installation-2026-12-03/README.md).

## Native capture qualification

The new native C++ fixture links the actual production reader and calls the
public `StartupProtectedGeneration::captureAndDrop` factory. There is no
test replacement for credentials, namespaces, filesystem observations or
successful protected capture.

The prepared hosted test reuses the production publisher and existing small
root-owned publication fixture. A child must capture the selected publication,
permanently change to the ordinary identity, retain access through its private
capsule and retire all captured descriptors. It checks actual UID/GID and
filesystem IDs, supplementary groups, capabilities, non-dumpability, restored
signal mask, payload bytes, literal object observations, close-on-exec flags,
ordinary pathname denial and refusal to regain native root. The root parent
independently observes the child's credentials while the capsule remains held.
A second child with a wrong manifest digest must terminate with `EX_OSERR`.

The controller binds its exact root commit, server gitlink/HEAD, compiled
production units and private headers, publisher/runner source and consumer
bytes. The native fixture uses a protected directory under `/root` and removes
only its owned fixture. Unsupported conditions, source drift, refused capture,
protocol failure or cleanup failure cannot become a passing receipt.

The new job runs only on `test/sudo-native-capture` in public
`burdettadam/darling`, using the existing `ci-approval` environment and standard
`ubuntu-26.04` runner. The older publisher and FID jobs skip on this branch.
There are no caches, artifact uploads, full CLI builds or guest launches.

At the initial source checkpoint, native-root execution was **NOT RUN**. Local actual
ordinary refusal and launcher controls passed, as did the production-linked
Clang 19 fixture compilation. Independent review found no remaining blocking
items. The existing local executor lacks the native identity/capability
preconditions, so local refusal results do not establish the successful native
transition. See [preparation receipt](local-evidence/native-capture-preparation-2026-12-03/README.md)
and [runner instructions](image-generation-native/README.md).

The continuation source was published as
`96697e54bc9630babe12770b4e761d2d2eae98a6`. Its first hosted capture attempt,
[run 47282784141](https://github.com/burdettadam/darling/actions/runs/47282784141),
passed dependency setup and the ordinary launch controls, then failed at C++
linking before any native launch. Resolving `/usr/bin/clang++` changed the
invoked driver to `clang`; that invocation omitted the C++ runtime. The fix
preserves the driver pathname while separately recording and hashing its
resolved binary. A real local standard-library link reproduces the preceding
failure; the corrected driver link/run and both launch refusals pass. The
original hosted output is retained losslessly in compressed text alongside
compact [driver correction evidence](local-evidence/native-capture-driver-2026-12-03/README.md).
The corrected source is `7cd2fc6ce4fa85f9e898f02230f23908bd6b88c6`.

### Actual native result

[Run 47283509707](https://github.com/burdettadam/darling/actions/runs/47283509707)
completed successfully. The single `capture_transition` job passed; the older
publisher and FID jobs skipped. The production-linked fixture compiled with
Ubuntu Clang 21.1.8, all three ordinary/driver controls passed, and the actual
native result is `passed` with source stability and cleanup verified.

| Observation | Actual result |
| --- | --- |
| Protected generation | Real production publication; six declared entries; unselected |
| Identity after capture/drop | Real/effective/saved/filesystem UID and GID all 1001; supplementary group exactly 1001 |
| Capabilities | Effective, permitted, inheritable and ambient sets all zero, independently observed by the root parent |
| Confinement | Non-dumpable; original nonempty signal mask restored; native root reacquisition refused |
| Private data | Protected regular/alias/config reads passed; ordinary pathname reopen refused with `EACCES` |
| Descriptor lifetime | 23 additional retained descriptors, all close-on-exec; every descriptor retired |
| Wrong independent manifest digest | Actual child terminated with `EX_OSERR` (71), reporting stale input |
| Cleanup | Both children reaped and only the owned private fixture removed |
| Host policy | `fs.suid_dumpable` observed as 2 before and after; unchanged |
| Provenance | All 60 source hashes match the exact published Git objects; before/after maps agree |

The native component is qualified for this fixed input and host. No-new-privileges
was observed as zero and is retained honestly in the receipt; this test does not
claim a new process-wide exec admission policy. Every broader runtime, guest,
backing, overlay, package, migration and power-loss qualification field remains
false. The six-entry result does not establish full-image descriptor capacity or
arbitrary startup signal-handler discipline. Independent review matched the
receipts to the original job output and committed source without rerunning tests.
See [the complete native receipt](local-evidence/native-capture-qualified-2026-12-03/README.md).

## Exact source and normal integration

| Scope | Revision |
| --- | --- |
| Published resource continuation | `96697e54bc9630babe12770b4e761d2d2eae98a6` |
| Successful native test root | `7cd2fc6ce4fa85f9e898f02230f23908bd6b88c6` |
| Frozen composed normal root | `1a5304717fe45eeb6828f4f230e15a9037c5db5f` |
| Published native fixture/server | `6cf95cf0b66e6ffee2af93402a830cd52e6af8b0` |
| Server tree | `a9fc01046b70d9ff5c830ac6a15e4f4377060bd0` |
| Published XZ provider | `5571a7bf2915eb43165e84d53cd298041dc6b7a1` |
| XZ provider tree | `c0123dbba2a65c1561938724e43cc417ba114358` |
| Certificate provider | `41a7d1cb2d296c5cff9d3ae8872f27872cb31313` |

The XZ fork rejected connector writes; the authorized browser published the
single reviewed CMake file. Complete editor readback matched all 7,500 bytes,
and independent Git API readback verified its complete tree and single parent.
The server fixture used the bounded publisher and its complete tree also
matches the locally tested candidate. Neither publication changed upstream.

The existing normal CLI/x86_64/Release build used Clang 19, Swift/Metal disabled,
and two jobs. Only the following relevant normal checks ran:

| Check | Observed result |
| --- | --- |
| Normal CMake configure | Passed in 28.614 seconds |
| Actual `guest-archive-xz-resources` build | Passed in 0.870 seconds |
| `guest_install`, `guest_lzma_archive`, `guest_command_manual_metadata` | All three passed, 18 focused cases, 11.960 seconds including command overhead |
| Private normal XZ archive installation | 62 selected entries plus five explicitly declared shared core ancestors; 67 physical objects matched |

The installation check independently reads the pax archive and compares the
selected payload with the full configured guest catalog and installed native
objects. It checks file bytes against both source and archive, literal link
targets, ownership/modes, exact namespace membership and ancestor policy.
It is a resource subset, not a new whole-image census or complete-image claim.
Original outputs and receipts are in
[normal evidence](local-evidence/xz-and-capture-normal-2026-12-03/README.md).
The initial resource publication adds only documentation and compact evidence to
the frozen normal implementation above. The subsequent compiler-driver fix
changes the isolated native harness, not the production resource or server
implementation. The final result checkpoint adds only documentation and receipts
to the successful native test root.

## Remaining runtime work

The protected generation is still unselected by live startup. Production
activation remains `EOPNOTSUPP`; the legacy mounted lower is unchanged. Actual
native capture/drop has passed the bounded component gate. A trusted selector
and binding to the actual runtime mount remain required, as do complete
installation authoring, authenticated guest
filesystem/descriptor routing, native fork/exec and independent saved-ID
controls, then unchanged sudo/PAM/policy/PTY and delivery/package acceptance.
The [next implementation handoff](PROTECTED-AUTHORITY-NEXT-2026-12-03.md) identifies
the protected read-only authority backing and the existing shared path/record/
open-description APIs it must use before live selection can be joined safely.

The last real guest ledger remains candidate18: **9 passed, 10 failed, five not
run**. The last whole-image installation census remains the earlier measured
9,691 authored of 11,847 paths. Later focused resource additions do not justify
a projected global percentage. Protected integration/upstream-PR refs and the
separately held libkqueue and native StackPool drafts are untouched.
