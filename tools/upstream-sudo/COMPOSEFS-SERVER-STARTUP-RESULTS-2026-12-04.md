# Selected filesystem ownership and actual native Server continuation

Updated 4 December 2026. Native Server qualification is pending the coordinated
CI run and frozen-source recovery. **Unchanged upstream sudo remains
NOT_QUALIFIED.** This report does not replace the last full Darling guest ledger:
9 passed, 10 failed and 5 not run.

## Implementation

The previous selector milestone captured a private immutable generation before
the parent released its waiting child. Server retained that capsule but still
loaded legacy installation declarations independently. That left the selected
object/policy view disconnected from the actual Server/Process filesystem state.

`StartupFilesystem` now owns one interpretation of startup. Its legacy branch
loads the existing directory/catalog declarations. Its Composefs branch consumes
the captured authority, creates the shared path context and leaves legacy
declarations empty. Construction occurs before the actual Server starts workers
or opens its client listener. The native legacy directory references remain
separate; their identities never become private-image policy identities.

The owner duplicates the original waiting child's already-retained pidfd before
the coordinator releases it. The private Process attachment accepts its first
binding only for that exact live native child and an actual registered main
Thread. It checks existing fork, exec and attachment history, then rechecks the
process/thread state under the existing locks before publication. It neither
reopens a caller-supplied numeric PID nor accepts an arbitrary PathContext.

Actual check-in invokes the attachment before `notifyCheckin`, so refusal cannot
consume fork readiness or wake a waiting parent. A repeated check-in preserves
the existing path context, current directory, handle table and shared description
offsets. A selected startup state refuses development detach and fork capture.
There is no guest umask import yet, so its umask and creation paths refuse
explicitly instead of supplying a fabricated mask.

## Native execution gate

The [native adapter](server-startup/README.md) imports the production CMake
targets. It compiles the actual `darlingserver` executable and a native ELF
fixture containing every production Server source except the main entry point.
The fixture links the real duct-tape implementation, signature parser, libsimple
and actual generated RPC wrappers. Server, Process, Thread, registries, task
credentials and RPC handling are not replaced by test implementations.

The fixture constructs Server with a selected image, releases its original
native client and enters the actual Server event loop. The client uses the real
Unix datagram listener with kernel-supplied credentials. A separate native
observer calls the existing internal filesystem API on those registered
Process/Thread objects. It does not turn internal handles into Darwin file
descriptors.

The required sequence is:

1. Initial real check-in attaches the selected context to the original native
   child, whose guest credential tuple is server-owned root.
2. The internal observer opens the explicitly authored `private/config` with
   guest UID/GID 999:888 and mode 0000, duplicates its description and changes
   the selected current directory.
3. Real credential RPCs temporarily change effective guest IDs to 999:888. An
   unauthorized change to another UID must fail without changing task state.
4. A fresh internal open must return `EACCES`. The previously authorized open
   description must remain readable, with its shared offset preserved.
5. Repeated real check-in must preserve that description and current directory.
   Saved-ID restoration must allow a new open and complete read.
6. Another actual native process must receive `EPERM` when it attempts to borrow
   the original child's startup authority.
7. Native private-backing and server-descriptor access must remain denied. Both
   native clients must exit and be reaped, and the initial real Process/Thread
   registry entries must retire.
8. The outer supervisor kills and reaps the still-running Server, then checks
   namespace retirement, final upstream GC and bounded fixture cleanup.

The writable legacy prefix uses a fresh empty root-owned lower and an
ordinary-owned upper. It exposes the Server socket without exposing a duplicate
of the private payload. This was corrected before the new native run after
review showed that the image projection's native 0444 configuration would have
been readable through a reused legacy lower. The independent observer binds
the lower's path and device/inode, requires `ENOENT` for the potential private
copy, and verifies that the lower stays empty through teardown.

Live GC runs after the selected image's named reference is removed and before
the native client is released. It must retain the image and generation-only
objects while the Server holds the mounted image. After all instance holders
retire, the selected image and unique objects must be collected while the other
generation and shared objects remain. Every lock observation is bound to the
independently selected image digest.

## Fourth candidate and evidence

| Input | Exact revision |
| --- | --- |
| Root candidate | `5cb64d81630a136e3b977768013c412c3e43cc2a` |
| Root tree | `51bf71f31ba67daa0c5bb09913705e65a789a93b` |
| Server | `6cea720693d667e5ec55ab7be7a8c2b06beb0db1` |
| Server tree | `a8b77f1362f13c749ff49525288369cd84f871d1` |
| Native MIG/bootstrap | `85ad4719da80171d0850e983430a214f073fb523` |
| XNU header source | `70339e50e7926448f75f7591e5b5723b8c06b8e5` |
| pthread header source | `a19a89daeb2dcc26bf98287830bbae15cf5d1277` |

The fourth coordinated run is
[47466736424](https://github.com/burdettadam/darling/actions/runs/47466736424),
workflow attempt 1, job `145505293758`. It again built both executables and
passed all preliminary gates, including 24 build controls. Inventory reached
a MIG custom-command depfile outside the usual target directories and refused
an unknown working directory. Its absolute prerequisites need no directory
inference. The next correction retains that requirement only for relative
inputs. The runtime manifest and complete failed evidence are preserved;
final build receipts and VM/Server execution remain pending.

The third coordinated run was
[47465188900](https://github.com/burdettadam/darling/actions/runs/47465188900),
workflow attempt 1, job `145500110309`. Both native executables built. The new
compiler gate verified identical settings for all 38 shared translation units;
each target had 39 source files. The runtime-library manifest was emitted.
Post-build dependency inventory then failed when it treated an empty linker
Make rule as a filename. The full failure evidence is preserved, including the
runtime manifest. Final binary/build receipts were not emitted and the VM did
not start. Native execution and frozen-source recovery remain pending.

The second run, `47463646466`, had built only the production target: its fixture
compilation exposed missing inherited CMake directory definitions. The effective
compiler-settings gate and 16 focused controls corrected that mismatch. All
six CI suites passed with zero skips in the third run: 27 VM, 48 startup,
11 Server, 16 build, 11 dependency and 19 source-FD tests, plus 71 coordinator
and 18 startup-filesystem assertions.

The format-4 contract keeps the six earlier component joins and adds a distinct
`server_startup_joined` outcome through the host, guest, native supervisor and
private namespace reports. It binds the compact build receipt, full inventory,
runtime manifest and both executable digests. The seven existing guest transport
files and their bounds are unchanged.

The full build inventory binds all five exact source repositories, SDK symlink
maps, actual compiler inputs, generated inputs, system headers, build tools,
original and packaged binaries, and the copied shared-library closure. A clean
local source preflight read 9,207 entries, including 8,763 regular files and 444
symlinks, hashing 106,724,564 regular source bytes. Its 1,548,113-byte source
inventory is a preflight observation, not a compiled or executed result.

[Frozen-source recovery](composefs-backing/recover-server.md) checks the original
log-group bytes, exact Git trees/blobs, all seven transported outputs, independent
selection/helper/image bindings and the executed validators. It does not rebuild
the native executables or recover the original generated/binary bytes; the
recovered build observations remain hash-bound evidence with that explicit limit.

## Checks and preserved failures

The [evidence index](local-evidence/composefs-server-startup-2026-12-04/README.md)
preserves the local checks and all four CI failures. Local owner, Process and
exec/check-in tests are distinct from the actual Server runtime gate. Their logs
are retained without attributing working-tree checks to an exact final commit
when no before-run source snapshot was taken.

The first CI attempt, run `47462635861`, stopped before compilation: relative
bootstrap/pthread URLs resolved to unavailable public fork repositories. The
workflow now uses the public upstream clone URLs for the same pinned commits.
The first real-tree source inventory also exposed an incorrect CMake-marker
requirement for XNU; that local failure and its correction are preserved. Current
build controls include header-only repositories and canonical generated/system
dependency paths. No completed historical run was rerun or replaced.

## Remaining boundaries

The production main executable is compiled but is not executed by this fixture.
The running client is native ELF, not launchd or a Mach-O guest. Internal
filesystem calls on actual registered objects do not qualify public Darwin
open/read/dup/close routing, fork inheritance, descriptor allocation, mapped files,
Darwin set-ID exec, or unchanged sudo. Production activation remains disabled.

The next implementation must connect the authenticated guest descriptor route
and its lifetime rules, then complete actual launchd/Darwin execution and set-ID
acceptance. Composefs continues to own immutable storage, mounting and GC;
SQLite mutable records and native writable-file/database recovery remain
separate work.
