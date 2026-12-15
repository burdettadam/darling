# Next read-only guest milestone

This roadmap follows the inspected Darling and darlingserver source on
4 December 2026. It specifies the next development slice, not an activation
decision. **Public Darwin descriptor routing and production selection remain
disabled. Unchanged upstream sudo remains NOT_QUALIFIED.**

## Completed native milestone

The source now implements **shared sequential read, seek, recorded description
status, file-status flags and explicit descriptor classification**, alongside
the earlier status/open/read-at transport. All native aliases retain one
server-owned open description and cursor. The matching private protocol remains
version 1 and advertises capability mask 511, including Server-created ordinary
pipes.

The next source increment adds
[explicit final-symlink policy](FINAL-SYMLINK-POLICY-2026-12-04.md): capability
512, total mask 1023. It connects the existing recorded resolver to an appended
private RPC and dormant adapter entry. Its actual native gate and frozen
recovery pass with 380 assertions and 44 transport observations. Historical receipts below retain their original
capability masks and source identities.

The dormant XNU adapter captures a native `F_DUPFD_CLOEXEC` alias before
negotiation and classification, then retains that same object for managed
operations or explicit native dispatch. It has no descriptor-number cache,
client cursor or public development handle. The generated open requires an
atomic close-on-exec receive provider; the XNU provider supplies that hook while
ordinary receives retain their existing behavior. The existing paused
acknowledgment implementation is unchanged.

The adapter publishes the recorded metadata tuple and converts only its stated
read-access/append status subset. Its trusted-memory operations use negative Linux errno; the additional
private positional guest-delivery operation uses the common counted copyout.
It does not supply a public Darwin stat structure, sequential guest delivery
or syscall cancellation semantics. No public wrapper calls it. Every unknown
FIFO is conservatively refused, including read and read/write endpoints.
Server-owned ordinary-pipe provenance now permits explicit native
classification; public pipe routing and general imports remain open.

The source-only checkpoint was followed by successful native
[run 47480654679, attempt 1](https://github.com/burdettadam/darling/actions/runs/47480654679)
and frozen-source recovery. The actual Server/VM fixture reports **323 checks,
30 read-only transport observations, 16 startup cases and seven joined
components**. Its compiled closure includes the unchanged production adapter C
source and header. The
[verification receipt](local-evidence/readonly-description-operations-2026-12-04/native-attempt-1/verification.json)
has SHA-256
`995c69e7d4648d08888274c767cc7b2b35ed98f0c2ee19806c373ab7e9f4f85e`.
See the [completed operations report](COMPOSEFS-READONLY-OPERATIONS-2026-12-04.md)
for executed revisions and build evidence; the
[earlier transport qualification](COMPOSEFS-READONLY-TRANSPORT-2026-12-04.md)
remains separate historical evidence. This native run uses the Linux fixture
provider; it does not execute Mach-O code or the XNU guest provider. See the
[adapter contract and controls](../../src/external/xnu/darling/tests/readonly-descriptor/README.md).

## Next development streams

The earlier native gate above and the subsequent
[counted-delivery/ordinary-pipe native gate](COUNTED-DELIVERY-PIPE-PROVENANCE-2026-12-04.md)
are complete. The current state is:

1. **Counted positional guest delivery: native-qualified.** The common
   `darling_copyin_counted` / `darling_copyout_counted` primitive preserves
   native transfer counts. Existing complete-object callers retain their
   Boolean contract. The private positional adapter handles zero length,
   inaccessible pages and positive short copies without changing the shared
   cursor. The public read/pread count-width correction passes its focused
   C-dispatch control; guest execution and public managed routing remain open.
   Sequential cursor commit, partial delivery, cancellation and restart
   ordering require their own coherent design and acceptance gate.
2. **Positive ordinary-pipe provenance: native-qualified.** Server-created
   pipes use a Process-owned record with an identity-only `O_PATH` pin. Native
   controls establish that the pin does not delay EOF or suppress `EPIPE`.
   Alias close, replacement and Process retirement are covered. Unknown and
   foreign FIFO endpoints remain terminal refusals; general authenticated
   imports and public `sys_pipe` routing remain open. Records are deliberately
   retained until image/Process retirement under the shared 256-slot bound.
3. **Source-bound initial Mach-O bootstrap: bounded profile qualified.**
   The exact frozen source passed signed initial launch, public credential and
   real Mach shared-memory controls; unsigned and tampered images were refused.
   [Run 47501638776](https://github.com/burdettadam/darling/actions/runs/47501638776)
   and its [source-bound recovery](initial-macho/local-evidence/native-attempt-5/README.md)
   preserve that result. Original failed attempts 1–3 remain preserved. This
   qualifies the bounded initial profile, not later image replacement, inherited
   descriptors or set-ID transitions. See the [latest checkpoint](LATEST-CHECKPOINT.md)
   for exact executed revisions and the recovered evidence boundary.
4. **Prepared sequential-read accounting: focused native controls passed.**
   The existing shared-description transaction now separates fetching file
   bytes from accepting a bounded cursor increment. Trusted-vector readers use
   the same mechanism with their full byte count. The
   [accounting report](SEQUENTIAL-READ-ACCOUNTING-2026-12-05.md) distinguishes
   explicit fixture counts from actual guest delivery and records the remaining
   native target/image lifetime, completion and cancellation requirements.

5. **Managed-open flags and descriptor limit: focused native controls passed.**
   The dormant selected-path helper admits only read-only CLOEXEC with optional
   NOFOLLOW, reuses pathname capture and private lease adoption, and refuses a
   guest-limit violation before publishing outputs. The
   [admission report](MANAGED-OPEN-ADMISSION-2026-12-05.md) records the passing
   39 memory and 157 adapter checks and the controlled limit-query seam.
   Actual guest RLIMIT and public open routing remain unqualified.

6. **Backing stat observations: native controls passed.**
   Existing authority status preserves backing timestamps and block information
   from the verified object without inventing guest metadata or replacing the
   authoritative object key. See [backing-stat results](BACKING-STAT-OBSERVATIONS-2026-12-05.md).
   A consistent guest identity/timestamp policy, explicit missing-field handling
   and checked stat ABI projection remain outstanding.

7. **Read-only identity and positional vectors: native controls passed.**
   Exact read-only record-set ordinals and bounded guest positional vectors
   reuse the existing authority and counted-copy mechanisms.
   [Parallel results](PARALLEL-READONLY-PREREQUISITES-2026-12-05.md) retain
   both tested identities. Public device/inode projection, sequential/vector
   cancellation and the actual guest remain independent gates.

8. **Checked recorded stat conversion: native controls passed.**
   The dormant regular-file converter rejects missing source groups and
   narrowing, handles both selected inode layouts, and requires birth time
   for the wide layout. [Projection results](RECORDED-STAT-PROJECTION-2026-12-05.md)
   document the explicit-field contract; no complete guest metadata policy
   or public stat ABI is qualified.

9. **Shared read-only device identity: native controls passed.**
   One explicitly assigned device on the existing authority and canonical
   file ordinal join typed generation path, descriptor and root reporting.
   [Native results](READONLY-GUEST-DEVICE-2026-12-05.md). Startup namespace
   assignment/collision avoidance, timestamp policy and public metadata
   projection remain unqualified.

10. **Explicit read-only stat policy and common projection input: native controls passed.**
    The bound authority uses explicit backing-observation reporting selection and
    explicit flags/generation; optional statx birth time is never fabricated.
    The Server and XNU share one C projection declaration.
    [Native results](READONLY-STAT-POLICY-2026-12-05.md). A protected startup
    assignment and validated descriptor/path metadata RPC remain necessary;
    public stat/statfs/getattrlist and actual guest execution are unqualified.

11. **Private authenticated regular-file stat transport: native controls passed.**
    Capability-negotiated scalar metadata joins the existing authenticated
    lease, Server reporting projector and dormant XNU adapter. See
    [source-bound results](READONLY-STAT-RPC-2026-12-05.md), including two
    preserved fixture failures and final passing wire correction. Protected
    startup policy and collision-free assignment, path/volume reporting,
    actual guest provider and public syscall routing remain unqualified.

12. **Protected startup reporting selection: focused native controls passed.**
    Format 2 carries explicit reporting values from the protected installation
    selector through the typed startup owner into the immutable authority
    before its first reference. Format 1 remains unchanged and unassigned.
    See [source-bound results](PROTECTED-STAT-SELECTION-2026-12-05.md).
    Positive protected format-2 capture, collision-free device namespace
    policy, actual guest metadata provider and public routing remain unqualified.

After these streams and the remaining metadata/open/path contracts below are
ready, **execute one coherent public guest profile**. Through public APIs, open a
declared regular file, inspect its guest metadata, read sequentially and
positionally, seek, share state through aliases, exercise flags and close,
and verify permission denial and terminal managed refusals. Include the
relevant memory, cancellation, native descriptor and cleanup controls before
activating the supported operation set. Do not let untouched operations
expose the lease's inert-pipe behavior.

The initial bootstrap and subsequent read-only Mach-O profiles are bounded
qualification targets. They do not establish general application installation,
writable prefixes, descriptor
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
| `src/startup/mldr/mldr.c` | Initial registration and managed exec are distinct. The existing exec-image carrier is rejected without its exec transition; a distinct sealed first-launch descriptor now supplies the initial image while dyld uses the bound runtime path. The initial-image contract retains regular-file/signing checks; its bounded signed/invalid-image hosted profile is qualified at the frozen source linked above. |
| `src/external/darlingserver/src/system-config.cpp` and `src/external/darlingserver/src/process.cpp` | Signing defaults to off; the initial Process snapshots current policy and permits its initial image registration. Apply enforcement before constructing that Process. |
| `cmake/darling_parse_components.cmake`, `src/CMakeLists.txt` and `tools/upstream-sudo/darling-clang` | Existing core runtime selection and source-SDK/matching-library cross-build route; the native Server fixture does not build this Mach-O closure. |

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
acknowledgment implementation unchanged. It currently waits through
`sys_read_nocancel` in `src/linux_premigration/resources/dserver-rpc-defs.c`.
Work on that native-only acknowledgment path remains paused. Resolving it is a
separate activation dependency; public read routing must not be enabled while
it could intercept that call.

Preserve the wrappers' cancellation split and native-to-Darwin errno conversion.
Establish guest input/output-memory handling and partial-transfer behavior before
using inline RPC buffers as public syscall results. Apply existing descriptor
limits to newly received leases and retain per-alias descriptor flags.

## Gates before public activation

- Establish counted, fault-safe guest input/output-memory handling and qualify
  positional delivery before public sequential reads. Preserve the wrappers'
  `CANCELATION_POINT` / `LINUX_SYSCALL_C` split. The `read`/`pread` wrappers now
  retain `size_t` counts and native `long` results; the focused C dispatcher
  control passes, while the actual guest ABI gate remains pending. This width
  correction supplies no public chunking or sequential-delivery policy. Specify cursor commit,
  delivered bytes and caller-visible interruption together, including lost
  replies or failed output copies. Do not automatically retry a possibly
  committed operation or use trusted-buffer `memcpy` as guest copyout.
- Specify complete guest `stat` identity, timestamps, blocks, flags, and layout
  conversion. The current recorded tuple is not a Darwin stat structure; pipe
  attributes and native-owner substitution do not supply those guest fields.
- Preserve open flags, directory/relative anchors and special-device routing.
  Explicit final Follow/Reject now passes through the private absolute regular
  read-only open path and passes its native acceptance gate. The transport
  still carries no public open flags.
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
