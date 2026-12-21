# Actual native Server startup qualification

This adapter builds the production `darlingserver` executable and an ELF fixture
containing every source in its actual CMake target except `src/darlingserver.cpp`.
The fixture has its own entry point and links the same real duct-tape, code
signature parser and libsimple targets. It also compiles the actual generated
RPC wrapper implementation with a Linux socket provider and the dormant XNU
read-only descriptor adapter as native C. The fixture supplies that adapter's
raw Linux syscall bridge. There are no substitute Server, Process, Thread, task,
registry, RPC or descriptor-adapter implementations.

The scope is native production Server integration. The fixture does not execute
the production launcher's `main`, launchd, Mach-O code, a Darwin open/read syscall,
or unchanged sudo. Its filesystem observer invokes the existing internal opaque
handle APIs on an actually registered Process and Thread. The native client also
exercises the generated authenticated read-only descriptor transport directly
and through the actual dormant XNU adapter, including real SCM_RIGHTS writer
leases and native close/dup lifetime. These are internal native routes, not a
public Darwin descriptor ABI or Darwin runtime qualification.

**The expanded read/seek/status/flags/classification profile passes its actual
native CI run and frozen-source recovery.** [Run 47480654679](https://github.com/burdettadam/darling/actions/runs/47480654679)
executes all 323 Server assertions and all 30 read-only observations. The
[operations report](../COMPOSEFS-READONLY-OPERATIONS-2026-12-04.md) records exact
source and evidence bindings. The earlier positional-read transport's native
results remain separately preserved in
[the transport report](../COMPOSEFS-READONLY-TRANSPORT-2026-12-04.md).
The native adapter join does not execute the XNU guest receive/S2C provider.

## Build

Use the root checkout's exact gitlinks for `darlingserver`, `bootstrap_cmds`,
`xnu` and `libpthread`. The last two provide the public header bytes reached by
bootstrap's original source-SDK symlinks; they are not built as Mach-O targets.
The XNU gitlink also supplies the actual adapter source
`darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/helper/misc/readonly_descriptor.c`
and its corresponding header under `emulation/include/`. This one adapter is
compiled into a native static library linked only to the fixture.
Clang, CMake 3.20 or later, Make, Python 3, Bison, Flex, OpenSSL 3 development
headers, LibXml2 development headers and native binutils are required.
The optional initial Mach-O lifecycle fixture also uses binutils `objdump` to
verify its allocator interception in the source-built native objects and ELF
executables.

```sh
python3 -B tools/upstream-sudo/server-startup/build.py \
  --checkout "$DARLING_SRC" --work "$SERVER_BUILD_WORK" \
  --output "$SERVER_PAYLOAD" --jobs 4
```

Both output directories must be fresh. All tracked inputs must be clean and
every component HEAD must equal the root gitlink. The builder requests one
CMake target, `server-startup-binaries`, so Make can schedule `darlingserver`,
`server-startup-test` and the optional `initial-macho-test` under one job
limit. This does not install or run a complete CLI runtime or invoke the
historical sudo ledger.

`NativeTarget.cmake` derives the fixture's settings from the production target
and its owning directory. Directory definitions are evaluated when CMake
generates the build and are not returned by the target's `COMPILE_DEFINITIONS`
property. Directory options, in contrast, are already captured in the target's
`COMPILE_OPTIONS` when it is created; later directory options must not be added.
This preserves the selected production settings without hardcoding their values.

The standalone adapter compiles the common Server C++ files once in the
`server_common` object library. The production and test executables each
compile their own entry point. Before and after the build, the builder
checks the common compiler options against the production entry point and
requires every executable's link command to use that exact set of objects
once. The production source count must still match the original target.
Relative include inputs and response files remain unsupported. Version 3
submission evidence requires identical production and fixture records for
each shared object. Recovery preserves the distinct paths in version 2.
Each executable's final link and calls are still checked separately.

The generated RPC and XNU adapter C units
are recorded separately from the compared Server C++ units. Adapter include
directories apply only to the adapter target and fixture entry point; they must
not alter any shared Server translation unit's settings.

The initial Mach-O fixture links a separate, native C++17 allocator observer
library and uses GNU ld's `--wrap=free` only on that fixture executable. Its
three preallocated, single-use atomic slots observe the forwarding control and
the exact retained predecessor Task and Thread allocations. No observer is
linked into the production executable, and no shared Server source is compiled
with different settings. The observer library has its own native include scope
so the bootstrap SDK headers do not affect the system C++ library headers.

After linking, the builder verifies external `free` relocations in the actual
Task/Thread objects, the normal allocator route in each production destructor,
the wrapped route in each fixture destructor, and forwarding from `__wrap_free`
to the real allocator. Inspection is limited to the project's own native ELF
glue; it does not inspect guest or Apple binaries. Binary, object, tool, link
command and bounded inspection hashes are recorded in
`initial_macho.native_deallocation_link`. A wrapper symbol or advertised link
flag without the effective call sites fails this gate. Actual completed native
deallocation remains a separate runtime observation in the guest case receipt.
The same link observation is written as a complete, bounded
`native-deallocation-link.json` in the native build directory, hashed with the
other generated inputs, and printed by the hosted lane. The VM controller
rechecks the linked call routes before staging and after execution.

The output directory contains:

| File | Meaning |
| --- | --- |
| `darlingserver` | Production main and its complete native implementation, compiled but not executed by this proof |
| `server-startup-test` | Actual native Server fixture with generated RPC client code and the dormant XNU descriptor adapter |
| `build-inventory.json` | Full source trees, source-SDK symlink maps, resolved compiler/linker input closure, dependency records, generated objects and archives, system headers and native link inputs, tool identities, configuration, and binary/runtime hashes |
| `build-receipt.json` | Compact counts, source commits, source digest and byte-length/SHA-256 bindings to the complete inventory and runtime manifest |
| `runtime.json` | Exact ELF shared-library closure from the two produced executables |

The full inventory is separate from the VM report. Its canonical JSON bytes
include a final newline and are bound by SHA-256 and byte length. The existing
VM runtime packer carries the library union; it must include every entry in
`runtime.json` exactly. A successful build receipt always records
`runtime_executed=false`, `darwin_guest_qualified=false` and
`launchd_qualified=false`.

The dependency reader handles the literal Make rules emitted by the compiler
and linker. It collects prerequisites from every rule, preserves repeated
inputs until inventory deduplication, and treats empty `-MP`/linker rules as
targets with no prerequisites. It decodes Make escapes rather than shell quotes.
Relative inputs resolve from the target's CMake binary directory, identified by
its `CMakeFiles/<target>.dir` records. Absolute prerequisites need no working
directory lookup, including native MIG's custom-command records outside target
`.dir` folders. A relative input in a nested record with no demonstrated working
directory is still refused. The inventory hashes the dependency records themselves,
actual generated objects/static archives, and canonical system CRT/library/script
inputs. It does not discard linker records or strip colons from filenames.
Recipes, variable expansion, order-only rules, unsupported syntax and path names
that cannot be represented by the existing recovery schema cause an explicit
refusal naming the offending dependency file. The existing 256 MiB input-file
and 16 MiB inventory limits still apply; each dependency record is bounded at
16 MiB before parsing.

The twenty-nine `test-build.py` controls check source and dependency refusals, including
dirty sources, moved gitlinks, untracked consumed headers, project symlinks that
escape the checkout, missing component repositories, and canonical generated
and system paths containing lexical parent components. A header-only Makefile repository
must retain its exact gitlink without being mistaken for a CMake project.
Compiler-command controls reject missing definitions, option differences, include
leaks or reordering, missing or duplicate shared sources, and dependency-mode
changes. A small independent CMake/G++ scope model uses the actual inheritance
helper, builds under both model policy values, and demonstrates that the previous
target-only copy is refused before model compilation. This model explicitly does
not compile Darling Server. CMake, GCC, G++, GNU ld and Make are required for these controls;
set `CMAKE` to an absolute executable path when CMake is outside `PATH`. These
checks also compile and link a tiny independent GCC/GNU-ld fixture to inspect
real dependency records, including phony rules, repeated library inputs and
relative object paths from a nested target directory. Literal filename escaping,
later-rule missing inputs and unsupported records have focused controls. These
checks also run a real CMake/GCC custom command with the native MIG `-M -MT -MF`
pattern, requiring all absolute prerequisites to be retained outside target
`.dir` folders and refusing missing absolute or unowned relative inputs. These
controls also bind the adapter's generated `darling/emulation` include mapping
to the exact tracked XNU source tree, refusing an alternate tree or an untracked
consumed header. These checks are build-control evidence, not native Server or
Darwin runtime evidence.

## Shared read-only descriptor contract

The internal protocol remains version **1**, with capabilities **255**. The
original status/open/read-at calls retain their layouts; classification,
sequential read, seek, describe and set-flags calls are appended. Opens still
accept only bounded absolute regular-file paths: at most 4,095 path bytes in a
4,096-byte field. Each read transfers at most 4,096 bytes. A successful status
reply advertises implemented internal operations; it does not activate public
syscalls or select a production image.

Native aliases of an inert writer share one server-owned open description.
Sequential reads advance its cursor by the returned byte count; positional
reads leave it unchanged. Begin/current/end seeks use that same cursor.
Description replies contain the recorded kind, UID/GID, mode, size, link count
and revision, together with offset, read access and shared status flags. The
supported mutable flag is APPEND. These private values are neither native pipe
attributes nor a complete Darwin `stat` structure. Per-alias close-on-exec flags
remain native descriptor state.

The Process pins the inspected kernel descriptor for each operation. Cursor and
flag changes are staged under the description lock, then committed after the
Process/Thread/session/image-epoch and lease publication checks. Refusal before
commit preserves shared state and caller outputs. A successful server commit
followed by an undelivered or rejected reply remains an executed operation: the
adapter must not automatically retry a sequential read, seek or flag update.
This is not a public cancellation or guest-memory delivery contract.

Classification has an explicit successful native or managed result. Only an
admitted owned `O_WRONLY` lease is managed; non-FIFO objects can be native.
Every other FIFO object is refused, including ordinary pipes, unknown or retired
writers, and reader/read-write endpoints reopened through a native descriptor
path. Their native type cannot establish that they are unrelated to a lease.
An error never authorizes native fallback. General pipe routing remains a gate
before any public activation.

The dormant adapter captures a close-on-exec duplicate before negotiation and
classification, retaining it through dispatch. A positively native route uses
that retained descriptor even if the original number is closed or reused.
Received open leases require an atomic CLOEXEC receive provider before adoption.
The adapter uses raw native operations for ownership and internal transport;
it does not route its own IPC through public descriptor wrappers.

The expanded fixture's `readonly_transport` receipt has **format 2** and requires
**30 true observations**. It retains the previous 17 transport observations and
adds the generated shared operations, cursor/positional-read behavior, seek
bounds, recorded description metadata, shared flags, explicit classification,
unknown-FIFO refusal, alias/reuse behavior, rejected-operation state, and the
actual adapter chain, pinned native fallback and terminal refusal. The key for
the FIFO boundary is `unknown_fifo_terminal_refusal`.

The following scope fields must remain false:

| Receipt field | Unqualified behavior |
| --- | --- |
| `public_darwin_fd_abi` | Public Darwin descriptor wrappers and their complete operation set |
| `public_sequential_read_qualified` | Public guest sequential-read semantics |
| `public_guest_memory_delivery` | Guest copyin/copyout, memory faults and delivery completion |
| `fork_exec_inheritance` | Guest fork/exec descriptor inheritance |

Earlier format-1 receipts retain their original meaning and evidence. The new
format distinguishes the expanded native profile; it does not upgrade those
older results or replace the wider guest qualification ledger.

## Fixture and outer supervisor

The fixture uses the established startup-owner argument layout:

```text
server-startup-test --installed GENERATION_PATH GENERATION_ID MANIFEST_SHA256
  IMAGE_PATH IMAGE_VERITY_SHA256 PRIVATE_MOUNT UID GID INSTALLATION LOWER PREFIX
```

`PREFIX` is a fresh `/tmp/darling-server-prefix-<case>/mount` directory with an
ordinary-user-traversable parent. The fixture creates fresh `upper` and `work`
siblings, mounts a real writable legacy OverlayFS there, and captures those
actual startup directory references. Its logical prefix root is owned by the
specified ordinary native UID/GID with mode 0700. The selected immutable
Composefs installation remains separately protected by native root.

The actual-Server case supplies a separate empty, root-owned mode-0700 lower
directory. It does not reuse image A's native projection as this exposed lower:
that would make a second copy of `private/config` readable through the ordinary
prefix, independently of the selected authority's policy. The outer observer
binds the retained lower FD to its exact path/device/inode, observes `ENOENT`
for `prefix/private/config`, and verifies the lower remains empty after the
processes retire. The earlier sixteen coordinator cases retain their original
inputs and meanings.

The fixture starts as native root in an existing private mount namespace. It
clones an ordinary native ELF client as PID 1 of a child PID namespace before
opening protected selection inputs. Its three stdout records are:

1. `phase=instance`: the native client is blocked on the real startup readiness
   socket. The fixture waits up to 45 seconds for supervisor byte `M`.
2. `ready=true`, `phase=server-ready`: the real coordinator completed the helper
   and capture/drop transaction, independently supplied generation/manifest/image
   values match the owner, and the actual Server constructor consumed that owner
   before workers and the listener. Descriptor lists separate the retained root,
   real legacy directories, original child guard, duplicated startup pidfd and
   four native server event/socket descriptors. The fixture waits up to 45 seconds
   for supervisor byte `G`, permitting live-GC observation.
3. `passed=true`: actual generated check-in and credential calls completed;
   internal filesystem, expanded descriptor and actual dormant-adapter
   observations and negative controls passed; both native
   clients exited and were reaped; the initial Process and Thread were removed
   from the actual registries. The real Server loop remains running. The external
   supervisor must kill/reap its exact process and retire every namespace holder
   before checking final GC and deleting the native writable prefix.

The native client allows 120 seconds for the real guard's readiness byte, then
uses five-second RPC send/receive timeouts and bounded observer phase waits. The
outer VM controller still owns the overall process deadline. The legacy
`launchd_pid`/`launchd_waiting` wire field names are retained for the existing
supervisor; this PID is explicitly the ELF native client in this profile.

The client first receives a server-owned guest-root credential tuple. The
observer opens the authored mode-0000 configuration, duplicates its open
description and selects a relative directory. Actual credential RPCs temporarily
drop guest effective IDs to 999:888; a fresh open must fail with `EACCES` while the
already-authorized description keeps its cursor and can still read. A repeated
real check-in must preserve that table and directory. Saved-ID restoration must
permit a fresh read. A separate actual native process must be refused the
original startup child's retained-pidfd authority. Guest credential changes
never change the client's native UID/GID or grant private backing access.

The direct RPC controls additionally exercise shared cursors across native
aliases, independent opens, unchanged positional-read offsets, EOF and zero
reads, seek boundaries, flag updates, descriptor reuse and reopened FIFO
refusals. The actual adapter controls use a separate managed open and alias;
they also replace an original native descriptor number and verify that explicit
native dispatch still reads through its retained original object. Foreign
Process and Process-death controls refuse the new operations without publishing
outputs or converting an admission refusal into native access.

The outer controller also observes the server process, descriptor provenance,
same-native-UID denial, current mount state and GC behavior independently. No
stdout boolean substitutes for those external observations.
