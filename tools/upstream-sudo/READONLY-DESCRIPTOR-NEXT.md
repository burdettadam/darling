# Next read-only descriptor milestone

This roadmap follows the inspected Darling and darlingserver source on
4 December 2026. It specifies the next development slice, not an activation
decision. **Public Darwin descriptor routing and production selection remain
disabled. Unchanged upstream sudo remains NOT_QUALIFIED.**

## Immediate slice

Extend the authenticated native descriptor transport with **shared sequential
read, seek, recorded metadata/status, file-status flags, and explicit routing**.
Keep one server-owned open description for every native alias of a lease.
Use the existing Process/Thread admission and captured kernel writer identity;
do not introduce public numeric development handles or a client-owned cursor.

The current protocol supplies selected-Process status, absolute-path regular
read-only open, metadata at open, and bounded positional reads. Native close and
duplication already supply alias lifetime. Extend the actual Server fixture to
verify the added operations before introducing a dormant Darwin wrapper adapter.

## Server implementation

Paths in this section are relative to `src/external/darlingserver/`.

| File | Existing mechanism to extend or reuse |
| --- | --- |
| `src/process-readonly-filesystem.cpp` | `_selectReadonlyFilesystem`, open/read-at, admission and publication checks. |
| `src/filesystem-open-description.cpp` | `RegularOpenDescription::read`, `seek`, `status`, and `setFlags`; shared cursor and status ownership. |
| `src/process-filesystem.cpp` | Existing internal sequential-read, seek, and description-status delegation. Retain lease-only selection for the new RPCs. |
| `src/call.cpp` | Authenticated `ReadonlyFilesystem*` handlers and owned reply construction. |
| `scripts/generate-rpc-wrappers.py` | Bounded wire fields, descriptor ownership, and complete reply validation. |
| `include/darlingserver/readonly-filesystem-protocol.h` | Explicit supported capabilities, limits, and metadata contract. |
| `tests/host/server_startup_test.cpp` | Actual Server, generated RPCs, selected Process, aliases, and retirement acceptance. |

Sequential operations must use the existing shared description. Positional
reads continue to leave its cursor unchanged. Define and test byte progress,
interruption, and result publication together; the internal read-at result does
not establish the public syscall delivery contract.

## Darwin wrapper entry points

The following paths are relative to
`src/external/xnu/darling/src/libsystem_kernel/emulation/`.
The existing syscall table already selects these wrappers; no new public syscall
number is needed.

| File | Entry point or responsibility |
| --- | --- |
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
permission, lifetime, or unsupported-operation refusal is terminal; it is not
an instruction to retry against native backing.

The guest provider is in
`include/linux_premigration/resources/dserver-rpc-defs.h` and
`src/linux_premigration/resources/dserver-rpc-defs.c`, under the emulation prefix
above. Establish received-descriptor ownership and close-on-exec behavior before
adoption. Preserve internal transport reads/closes on their native path so the
filesystem adapter cannot recursively route its own IPC. This slice does not
change the earlier paused acknowledgment implementation.

Preserve the wrappers' cancellation split and native-to-Darwin errno conversion.
Establish guest input/output-memory handling and partial-transfer behavior before
using inline RPC buffers as public syscall results. Apply existing descriptor
limits to newly received leases and retain per-alias descriptor flags.

## Gates before public activation

- Specify complete guest `stat` identity, timestamps, blocks, flags, and layout
  conversion. The current recorded tuple is not a Darwin stat structure; pipe
  attributes and native-owner substitution do not supply those guest fields.
- Preserve open flags, final-symlink policy, directory/relative anchors, and
  special-device routing. The current transport admits only absolute regular
  read-only opens and carries no public open flags.
- Cover sibling `readv.c` / `preadv.c` wrappers and explicitly handle unsupported
  write, mapping, readiness, pathname-query, storage-control, and export uses.
  Ordinary operations must observe the managed file contract, not pipe behavior.
- Keep fork/exec inheritance, launchd/Mach-O execution, and wider guest acceptance
  separate. A passing native descriptor profile does not qualify these paths.

Use focused source tests and the existing actual Server/VM profile for this
slice. Preserve prior evidence and qualification boundaries. The first public
adapter remains dormant until its complete supported operation set is verified.
