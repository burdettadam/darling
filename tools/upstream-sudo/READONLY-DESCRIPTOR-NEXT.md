# Next read-only guest milestone

This roadmap follows the inspected Darling and darlingserver source on
4 December 2026. It specifies the next development slice, not an activation
decision. **Public Darwin descriptor routing and production selection remain
disabled. Unchanged upstream sudo remains NOT_QUALIFIED.**

## Completed source milestone; native qualification pending

The source now implements **shared sequential read, seek, recorded description
status, file-status flags and explicit descriptor classification**, alongside
the earlier status/open/read-at transport. All native aliases retain one
server-owned open description and cursor. The matching private protocol remains
version 1 and advertises the implemented capability mask 255.

The dormant XNU adapter captures a native `F_DUPFD_CLOEXEC` alias before
negotiation and classification, then retains that same object for managed
operations or explicit native dispatch. It has no descriptor-number cache,
client cursor or public development handle. The generated open requires an
atomic close-on-exec receive provider; the XNU provider supplies that hook while
ordinary receives retain their existing behavior. The existing paused
acknowledgment implementation is unchanged.

The adapter publishes the recorded metadata tuple and converts only its stated
read-access/append status subset. It uses trusted internal memory and negative
Linux errno. It does not supply a public Darwin stat structure, public guest
memory handling or syscall cancellation semantics. No public wrapper calls it.
Every unknown FIFO object is conservatively refused, including read and
read/write endpoints; ordinary pipe routing remains a public-activation gate.

Focused local controls pass, and the actual native Server fixture has been
extended to call the unchanged production adapter through generated RPCs.
**The new composed native Server/VM run and frozen-source recovery are pending
at this source checkpoint.** Fixture assertions and receipt fields describe the
required execution; they are not a completed result. Preserve the prior passing
transport evidence separately. See the
[adapter contract and controls](../../src/external/xnu/darling/tests/readonly-descriptor/README.md).

## Next milestone sequence

1. **Qualify the exact composed native source.** Freeze the root, server and XNU
   revisions, build both native executables, run the existing Server/VM profile
   and recover its frozen source/compiled-input evidence. Require the new
   shared-operation and adapter observations alongside the original startup,
   credential, alias and retirement cases. Keep public guest and production
   qualification flags false; record an executed result only after it exists.
2. **Complete the public read-only descriptor contract while routing stays
   dormant.** Develop guest memory/result delivery, full recorded metadata and
   open/path semantics, and ordinary native descriptor classification through
   the shared layers below. These bounded implementation areas can proceed in
   parallel. The private 4096-byte RPC limit is not the public read-count
   contract, and a server-committed cursor update is not a completed guest copy.
3. **Establish a source-bound initial Mach-O bootstrap.** Connect an owned
   initial guest probe to the actual selected startup child and existing loader
   registration. Bind the initial image and required loader/runtime inputs to
   the selected candidate. Preserve image validation, signing checks, stack
   construction, captured child identity and native confinement. The current
   normal startup and image restrictions below must be resolved explicitly.
4. **Execute one coherent public guest profile.** Through public APIs, open a
   declared regular file, inspect its guest metadata, read sequentially and
   positionally, seek, share state through aliases, exercise flags and close,
   and verify permission denial and terminal managed refusals. Include the
   relevant memory, cancellation, native descriptor and cleanup controls before
   activating the supported operation set. Do not let untouched operations
   expose the lease's inert-pipe behavior.

This first Mach-O profile is a proposed bounded qualification target. It does
not establish general application installation, writable prefixes, descriptor
fork/exec inheritance, launchd, set-ID execution or sudo. Those later joins
retain their independent implementation and acceptance gates.

## Selected startup and image boundary

Changing `DSERVER_INIT` alone cannot reach a selected guest probe. The current
server starts `mldr` with the guest `vchroot` helper, and that helper calls
`execv` on the selected init path. Both the actual checkout handler and Process
exec admission deliberately refuse selected Composefs image replacement.

| Source | Concrete boundary to preserve or complete |
| --- | --- |
| `src/external/darlingserver/src/darlingserver.cpp` | `spawnLaunchd` starts `mldr` with `vchroot`; an alternate init path still passes through that helper. |
| `src/vchroot/vchroot.c` | The helper opens/changes the prefix and then calls `execv` on its target. |
| `src/external/darlingserver/src/call.cpp` | Selected Composefs checkout returns `EOPNOTSUPP` before mutating the exec listener. |
| `src/external/darlingserver/src/process.cpp` | `Process::noteExecCheckout` refuses a selected startup filesystem before publishing an exec attempt. |
| `src/external/darlingserver/src/process-startup-filesystem.cpp` | First attachment belongs to the retained original native child; fork children and already-replaced images cannot obtain a fresh selected root/table through check-in. |
| `src/startup/mldr/mldr.c` | Initial registration and managed exec are distinct. Inherited executable input must be a native read-only regular descriptor; initial images and dyld still have their existing pathname route. |

An inert pipe writer lease cannot satisfy the loader's native regular-file,
read-access and seek requirements. Do not pass it as an executable image or
remove the selected exec guards to obtain a guest pass. A directly bootstrapped
initial Mach-O probe may avoid the later `vchroot`-to-init replacement, but it
needs an explicit initial-image and namespace contract using the existing
loader/startup mechanisms. Its execution would not qualify later image
replacement, inherited descriptors or set-ID transitions.

## Server implementation

Paths in this section are relative to `src/external/darlingserver/`.

| File | Implemented mechanism to retain and extend |
| --- | --- |
| `src/process-readonly-filesystem.cpp` | Captured descriptor classification, open/read-at/read/seek/description/flags, admission and publication checks. |
| `src/filesystem-open-description.cpp` | `RegularOpenDescription::read`, `seek`, `status`, and `setFlags`; shared cursor and status ownership. |
| `src/process-filesystem.cpp` | Existing internal sequential-read, seek, and description-status delegation. Public transport continues to require an authenticated lease. |
| `src/call.cpp` | Authenticated `ReadonlyFilesystem*` handlers and owned reply construction. |
| `scripts/generate-rpc-wrappers.py` | Bounded wire fields, descriptor ownership, and complete reply validation. |
| `include/darlingserver/readonly-filesystem-protocol.h` | Explicit supported capabilities, limits, and metadata contract. |
| `tests/host/server_startup_test.cpp` | Actual Server, generated RPCs, selected Process, shared operations, production adapter, aliases and retirement acceptance. |

Sequential operations use the existing shared description; positional reads
leave its cursor unchanged. Retain those properties through the public memory
and interruption contract. The native fixture resets the transport cursor and
flags before its retained credential/lifetime cases, and the adapter controls
use a separate open description.

## Darwin wrapper entry points

The following paths are relative to
`src/external/xnu/darling/src/libsystem_kernel/emulation/`.
The existing syscall table already selects these wrappers; no new public syscall
number is needed.

| File | Entry point or responsibility |
| --- | --- |
| `src/xnu_syscall/bsd/helper/misc/readonly_descriptor.c` and its matching header | Completed dormant adapter: pinned operand, capability negotiation, lease adoption, bounded operations and explicit status conversion. |
| `src/xnu_syscall/bsd/impl/fcntl/open.c` | `sys_open` / `sys_open_nocancel` delegate to the shared openat path. |
| `src/xnu_syscall/bsd/impl/fcntl/openat.c` | `sys_openat_common`: logical guest-path selection before native vchroot expansion; flags, devices, and descriptor limits. |
| `src/xnu_syscall/bsd/impl/unistd/read.c` | `sys_read_common`: shared sequential reads; preserve cancelable/noncancelable and ordinary native paths. |
| `src/xnu_syscall/bsd/impl/unistd/pread.c` | `sys_pread_common`: signed offset, public count, bounded transport, and partial-result handling. |
| `src/xnu_syscall/bsd/impl/unistd/lseek.c` | `sys_lseek`: seek the same description used by sequential reads. |
| `src/xnu_syscall/bsd/impl/stat/fstat.c` | `sys_fstat` / `sys_fstat64`: recorded guest metadata and both supported layouts. |
| `src/xnu_syscall/bsd/impl/stat/fstat64_extended.c` | Existing delegation to `sys_fstat64`. |
| `src/conversion/stat/common.c` | Keep recorded metadata conversion distinct from the existing native stat conversion. |
| `src/xnu_syscall/bsd/impl/unistd/close.c` | `sys_close_nocancel` and `close_internal`: retain native lease retirement and existing subsystem hooks. |
| `src/xnu_syscall/bsd/impl/unistd/dup.c` | `sys_dup`: native alias lifetime plus descriptor-limit enforcement. |
| `src/xnu_syscall/bsd/impl/unistd/dup2.c` | `sys_dup2`: preserve replacement behavior in both managed/native directions. |
| `src/xnu_syscall/bsd/impl/fcntl/fcntl.c` | `sys_fcntl_common`: descriptor flags/duplication remain per alias; file-status operations use the shared description. |
| `src/xnu_syscall/bsd/helper/misc/nofile_limit.c` | Existing guest descriptor-limit checks and cleanup of rejected new descriptors. |

## Routing and provider requirements

Routing must distinguish ordinary native descriptors from selected leases while
retaining the inspected kernel object throughout the operation. Account for
duplication, destination replacement, and descriptor-number reuse. A managed
permission, lifetime, unsupported-operation or transport refusal is terminal.
Only an explicit successful native classification permits native dispatch, and
that dispatch must use the retained descriptor. Resolve ordinary FIFO provenance
without treating an error as permission to retry natively or exempting guessed
descriptor numbers. The current all-unknown-FIFO refusal prevents general pipe
compatibility and must remain visible until a complete routing contract exists.

The guest provider is in
`include/linux_premigration/resources/dserver-rpc-defs.h` and
`src/linux_premigration/resources/dserver-rpc-defs.c`, under the emulation prefix
above. Atomic close-on-exec reception and private adoption are implemented;
public per-alias descriptor behavior and limits remain to be integrated. Keep
internal transport reads/closes on their native path so a future filesystem
adapter cannot recursively route its own IPC. Preserve the earlier paused
acknowledgment implementation.

Preserve the wrappers' cancellation split and native-to-Darwin errno conversion.
Establish guest input/output-memory handling and partial-transfer behavior before
using inline RPC buffers as public syscall results. Apply existing descriptor
limits to newly received leases and retain per-alias descriptor flags.

## Gates before public activation

- Establish fault-safe guest input/output-memory handling, cancellation and
  partial progress for public counts, including counts larger than one private
  RPC. Specify what the caller observes when a sequential operation commits
  before its reply or output copy fails. Do not retry a possibly committed
  operation automatically or use trusted-buffer `memcpy` as guest copyout.
- Specify complete guest `stat` identity, timestamps, blocks, flags, and layout
  conversion. The current recorded tuple is not a Darwin stat structure; pipe
  attributes and native-owner substitution do not supply those guest fields.
- Preserve open flags, final-symlink policy, directory/relative anchors, and
  special-device routing. The current transport admits only absolute regular
  read-only opens and carries no public open flags.
- Complete descriptor limits, per-alias flags, native/managed `dup2` replacement
  and existing close/dup subsystem hooks. The native retained reference for one
  operation does not supply fork/exec inheritance or ordinary FIFO routing.
- Cover sibling `readv.c` / `preadv.c` wrappers and explicitly handle unsupported
  write, mapping, readiness, pathname-query, storage-control, and export uses.
  Ordinary operations must observe the managed file contract, not pipe behavior.
- Qualify the real XNU receive/provider path inside the Mach-O profile. The
  native Server fixture links the same adapter C module but uses its native
  Linux RPC provider; that run does not execute the guest provider's S2C path.
- Keep subsequent fork/exec inheritance, full launchd startup, set-ID execution
  and wider guest acceptance separate. The bounded initial Mach-O profile must
  state exactly which of these paths it executes and which remain absent.

Use focused source controls for each concrete change and the existing actual
Server/VM profile for the composed native join. Preserve prior evidence and
qualification boundaries. Public routing remains dormant until its complete
supported operation set and the relevant guest profile are verified.

## Provenance

This sequence follows the inspected Darling/darlingserver implementation and
the accepted shared-authority boundaries; it proposes no application-specific
exceptions or new credential authority. The adapter's linked contract records
the public Apple `dup`/`fcntl` and Linux `F_DUPFD_CLOEXEC`/`recvmsg` documentation
that informed its ownership and flag behavior. Public memory, open/stat and
execution extensions must use their documented contracts and independent
behavioral controls. No restricted Apple implementation or binary inspection
informed this roadmap.
