# Counted positional delivery and positive ordinary-pipe provenance

4 December 2026, America/Denver. This checkpoint follows the verified
[shared read-only description milestone](COMPOSEFS-READONLY-OPERATIONS-2026-12-04.md).
It adds a common counted native memory primitive, a dormant positional-delivery
adapter operation and positive routing for ordinary pipes created by the Server.
**The combined native CI result is pending. Public guest ABI qualification is
false, production selection remains disabled, and unchanged upstream sudo
remains NOT_QUALIFIED.**

## Published source and evidence scope

| Component | Published fork commit | Tree |
| --- | --- | --- |
| darlingserver | `2d88fecd0fd10c513c7aee87ca193a47142a2b00` | `29a0251372a39045a329d565cc7fe1ec032bd154` |
| XNU | `8b96664ca27ff25d5fb7c14fa6d0f6c1d6174f19` | `f3f3477945c2e800597fdee2d933124c9d478ef2` |

The [local evidence index](local-evidence/counted-delivery-pipe-provenance-2026-12-04/README.md)
preserves exact logs, original command metadata, source manifests, native probe
results and meaningful failed attempts. All 17 recorded Server-owned files and
13 recorded XNU files match their published object bytes. The copied historical
manifests retain their original prepublication base revisions and wording.

This report contains no new native-run qualification. The earlier successful
Server run cannot establish behavior introduced by these commits. The combined
root candidate, actual execution receipt and frozen-source recovery result must
be recorded after the pending native gate.

## Common counted memory primitive

XNU's `darling/src/libsystem_kernel/emulation/include/common/user_memory.h`
and `darling/src/libsystem_kernel/emulation/src/common/user_memory.c` now provide
`darling_copyin_counted` and
`darling_copyout_counted`. Each valid nonempty request obtains the current native
PID and performs one self `process_vm_readv` or `process_vm_writev`. It returns
the actual count, including a positive short count, or negative Linux errno.
There is no access probe, retry loop, signal-recovery copy or `memcpy` fallback.

Zero bytes do not access either address. Counts exceeding native `LONG_MAX`
return `EINVAL`; wrapping address ranges return `EFAULT`. The caller owns the
trusted side and supplies nonoverlapping ranges. A short transfer has already
changed a destination prefix and is not rolled back. These are internal native
memory rules, not public Darwin syscall or cancellation semantics.

The existing complete-object helpers in
`darling/src/libsystem_kernel/emulation/src/xnu_syscall/mach/impl/mach_sq.c`
delegate to Boolean complete-transfer adapters in this common lower layer.
They still succeed only when every requested byte transfers. No Mach queue
activation or initialization dependency was added to the common primitive.

The private `darling_readonly_read_at_guest` operation in
`darling/src/libsystem_kernel/emulation/src/xnu_syscall/bsd/helper/misc/readonly_descriptor.c`
first completes one admitted, bounded positional read and validates its reply.
It then delivers only the returned bytes through counted copyout. Source refusal
or malformed reply touches no guest destination. EOF and zero-byte results do
not inspect that destination. Full, partial and refused delivery leave the
Server-owned cursor unchanged. Existing trusted-memory adapter entry points
retain their previous interface; sequential guest delivery is not implemented.

## Positive ordinary-pipe provenance

Server `internal-include/darlingserver/native-pipe.hpp` creates a blocking Linux
pipe with CLOEXEC endpoint ownership and retains an `O_PATH` identity reference.
This pin retains the inode identity without retaining a reader or writer. Native
component controls establish EOF, `POLLHUP`, final-reader loss and `EPIPE` while
the pin exists, including aliases and final endpoint close.

`Process::createNativePipe` reuses the existing reservation and publication path.
It publishes both prepared endpoint owners only after the selected Process,
registered Thread, session and image checks succeed. Each pipe consumes one
of the selected session's **256 shared descriptor-table slots**. The record
contains no filesystem grant or backing-file descriptor. Exhaustion returns
`EMFILE`; errors preserve both caller output owners and retire prepared state.

The record stays occupied after endpoint close until Process/image retirement.
This is a deliberate bounded retention policy: HUP does not establish that all
aliases, queued references or reopened endpoints have disappeared. No global
negative registry, permanent tombstone or client-asserted ordinary identity was
introduced. Selected fork/exec inheritance remains unsupported.

Classification captures the actual descriptor before inspection. A positive
record owned by the same selected Process permits an explicit native route for
either endpoint, aliases and reopened endpoints of that ordinary pipe. Final
publication rechecks ownership and lifetime. Unknown FIFOs, foreign origins,
retired managed leases and reopened managed endpoints remain terminal refusals.
A classification error never permits native fallback. General `SCM_RIGHTS`
imports and unregistered native internal pipes do not gain provenance from
descriptor possession alone.

## Additive private protocol and integration

The appended `native_pipe_create()` RPC has no input descriptor or claimed
identity and returns reader then writer. The original **131** RPC schemas,
numbers, wire layouts and prototypes are unchanged. Protocol version remains
**1**; capability bit **256** raises the declared mask to **511**.

Both endpoint outputs require the existing atomic CLOEXEC receive hook. A
provider without that hook refuses before sending. Full envelope and rights
validation precede output publication; malformed, missing, extra or repeated
indices cannot publish one endpoint. Overlapping output destinations are
refused locally. Generated owners close both endpoints on reply allocation or
delivery failure. A successful Server commit can leave its bounded identity
record retained after a lost reply; the caller must not replay creation.

The native Server fixture compiles the actual dormant XNU adapter and common
memory module as native C alongside its generated Linux RPC provider. New
observations exercise counted positional delivery, guard-page short delivery,
memory refusals, positive ordinary-pipe creation/classification, alias and
descriptor replacement, EOF/EPIPE and Process retirement. The fixture remains
ELF/native. Its new code is not evidence that a Darwin program or the XNU guest
receive/S2C provider executed.

## Focused results, including failures

| Control | Recorded local result |
| --- | --- |
| Preliminary native O_PATH lifetime probe | 384 checks passed in 16 bounded rounds. |
| Production native-pipe component | 23 checks passed normally and under final ASan/UBSan. |
| Process/filesystem lifecycle | 392/392 checks passed normally and under final ASan/UBSan. |
| Final generator / client / unsupported-provider controls | 13 / 358 / 6 passed. |
| Final actual handlers / queue / registration controls | 151 / 24 / 24 passed. |
| Existing adapter before edits and with common module linked | 65 checks passed in each recorded attempt. |
| Counted memory, first attempt | 29 checks, 17 failures. |
| Counted memory, final attempt | 30 checks, 18 failures. |
| Adapter with real guest delivery | 102 checks, 8 failures. |
| Root build contracts | 32 tests: 27 passed, 5 failed for unavailable CMake. |
| Root recovery / Server receipt contracts | Latest recovery: 26 tests passed; Server receipt: 14 tests passed. The original 25-pass recovery attempt remains preserved. |

The [second recovery attempt](local-evidence/counted-delivery-pipe-provenance-2026-12-04/counted-pipe-integration-evidence/recovery-controls-attempt-2.log)
adds the optional initial-native-build closure, target and runtime refusal
regression. It passes 26 tests and does not execute or qualify a native guest.

The first sanitizer attempts report LeakSanitizer's ptrace incompatibility and
remain preserved as unsuccessful attempts. Completed component/protocol/Process
sanitizer runs use `ASAN_OPTIONS=detect_leaks=0`; AddressSanitizer and
UndefinedBehaviorSanitizer pass, with descriptor-count and exact-owner cleanup
checks enabled. No LeakSanitizer qualification is claimed. The final XNU
memory/adapter revision has no sanitizer execution claim.

The memory failures remain open qualification failures in this environment.
An independent native syscall probe, outside the helper, also returned
`-1/EPERM` for self readv and writev and left its destinations unchanged; the
process reported an active seccomp filter. That corroborates the local
restriction but does not qualify successful transfer, partial delivery or
fault behavior. No fallback, skipped case or substituted successful copy was
added. Likewise, the five CMake-dependent failures remain visible rather than
being presented as a passing 32-test build suite.

The native CI additions should execute these focused commands in the intended
Linux environment, alongside existing gates:

```sh
sh "$server_root/tests/run-native-pipe.sh"
sh "$server_root/tests/run-readonly-filesystem-protocol.sh"
DSERVER_IMAGE_PUBLISHER_ROOT="$darling_root" sh "$server_root/tests/run-process-filesystem.sh"
sh "$xnu_root/darling/tests/user-memory/run-host.sh" cc
sh "$xnu_root/darling/tests/readonly-descriptor/run-host.sh" "$server_root" cc
```

## Boundaries preserved and next gates

The public read/pread declarations and wrappers, their existing cancellation
points, native syscall routes and the paused push-acknowledgment implementation
are unchanged. Original before/after hashes are retained. Public `sys_pipe`
routing is not activated. The private adapter's 4,096-byte limit does not define
a public short-read rule, and a counted positional copy does not settle shared
sequential cursor commit, partial delivery, cancellation or restart ordering.

The next finite gates are:

1. **Complete the native execution and recovery gate.** Require the genuine
   30-check memory suite and 102-check adapter suite to pass, rerun the missing
   CMake controls, execute the combined actual Server observations, and verify
   the committed source/compiled/generated/runtime evidence. Preserve this
   checkpoint's failed local attempts when adding the native result.
2. **Establish the source-bound initial Mach-O bootstrap separately.** Bind the
   matching loader, dyld, libSystem and signing/runtime closure and execute the
   bounded initial credential probe. This report does not qualify that parallel
   work or remove the selected-image exec guards.
3. **Finish one coherent public read-only guest profile before activation.**
   Resolve count/result ABI widths, guest metadata and supported descriptor
   operations, native/internal pipe routing, authenticated imports and bounded
   retention, cancellation/restart, and sequential delivery ordering. Execute
   the profile through public APIs and the actual guest provider.
4. **Retain installation and sudo as later outcome gates.** Writable namespace
   and metadata behavior, broader guest compatibility, authenticated descriptor
   inheritance and executable-image transitions remain necessary. These native
   primitives alone do not install general applications or run unchanged sudo.

## Provenance

Implementation derives from the existing Darling ownership and Mach-SQ copy
paths, clean project source, native Linux controls and public API documentation.
The [Linux process_vm manual](https://man7.org/linux/man-pages/man2/process_vm_readv.2.html)
describes actual transferred counts, remote-page partial transfers and
non-atomic behavior. No restricted source, Apple binary inspection, copied
third-party implementation or new dependency was used.
