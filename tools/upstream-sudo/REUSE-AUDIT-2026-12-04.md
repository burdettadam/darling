# Open-source reuse and architectural constraints

4 December 2026, America/Denver.

## Finding and scope

There are additional useful reuse opportunities, including inside the component
currently named `FilesystemAuthority`. The strongest immediate opportunity to
replace existing infrastructure is SQLite for mutable records. Composefs has
already demonstrated that upstream mechanisms can absorb prospective immutable
image, sharing, verification, mount and collection work. Native launch plumbing
and Mach-O signature tooling deserve separate, bounded comparisons. The expected
payoff from a path library is smaller than a superficial reading suggests:
Darling already uses small, strict `openat2` adapters.

Some constraints are guest-visible Darwin semantics. Others are our own
revisitable choices: virtual guest ownership over ordinary-account native files,
shared server workers, datagram RPC, custom record serialization, whole-snapshot
updates and development capacity bounds. Preserve the semantic and containment
invariants while reviewing the implementation that currently provides them.

This is a source/API audit, not a new runtime result. Inspected baseline:

| Repository | Branch | Commit |
| --- | --- | --- |
| `burdettadam/darling` | `work/sudo-metadata-exec-batch` | `b458d8c69611b414d157fa84fd0c187d8068af06` |
| `burdettadam/darlingserver` | `work/sudo-runtime-foundations` | `133749c3c826f4f7bf3ecfb66e77ad9553aa4e34` |

The authority described here is our fork's dormant, bounded component.
`productionActivationStatus()` still returns `-EOPNOTSUPP`. Its public contract
excludes trusted production admission, startup registration, guest syscall
routing and guest FD adoption. The prior [Composefs native results](COMPOSEFS-INVESTIGATION-RESULTS-2026-12-04.md)
remain evidence only for their recorded profile. No new dependency, production
activation, test result or guest-sudo qualification follows from this audit.

## Existing reuse is substantial

The root's [pinned submodules](https://github.com/burdettadam/darling/blob/b458d8c69611b414d157fa84fd0c187d8068af06/.gitmodules)
already include XNU, dyld, objc4, libdispatch, libpthread, libc/Libinfo, OpenPAM,
libkqueue, LLVM runtime libraries, libffi, Cocotron, Swift Foundation, SQLite
and libarchive. Presence does not imply every API is complete or qualified.
It does mean these are existing implementations to improve and update, rather
than new dependencies to discover.

Darling's [server architecture](https://docs.darlinghq.org/internals/darlingserver/index.html)
describes adapting XNU services into userspace.
[Kqueue channels](https://docs.darlinghq.org/internals/darlingserver/kqchannels.html)
already combine libkqueue with server/XNU state for Mach and process events.
Our code-signing path already delegates crypto primitives to OpenSSL and XML
support to libxml2. The opportunity is to narrow these adapters and avoid adding
another implementation of a mechanism that upstream already maintains.

## What the authority actually contains

The [interface](https://github.com/burdettadam/darlingserver/blob/133749c3c826f4f7bf3ecfb66e77ad9553aa4e34/internal-include/darlingserver/filesystem-authority.hpp)
and [implementation](https://github.com/burdettadam/darlingserver/blob/133749c3c826f4f7bf3ecfb66e77ad9553aa4e34/src/filesystem-authority.cpp)
combine several distinct responsibilities:

| Responsibility | Reuse boundary |
| --- | --- |
| Authenticated caller and current real/effective IDs and groups | Existing `Process` and task/Mach adapters remain the source of identity. |
| Darwin permission and credential-transition behavior | Keep a focused compatibility layer; assess narrowly reusable Darwin routines when semantics expand. |
| Mutable metadata serialization, lookup and transactions | SQLite can replace custom persistence infrastructure. |
| Immutable image construction, sharing, verification, mounting and collection | Use the pinned Composefs route demonstrated by the native investigation. |
| Native root-relative lookup and reopening | Existing `openat2` helpers; compare libpathrs for specific repeated procfs work. |
| Object binding, path traversal, open descriptions and lifetime | Preserve one coherent association between the guest operation and the native object. Libraries can provide mechanisms, but their integration remains necessary. |
| Native startup, capability reduction and confinement | Evaluate maintained launcher/capability/filter libraries against the complete transition. |
| Additional Burdettie OS owner rules | Consider an embedded policy engine only when a concrete rule set warrants it. |

The current `permission()` mode-bit predicate is about eight lines. That is not
all authorization: sticky directories, chmod/chown/create rules, credentials,
component searches, retained grants and native operations are elsewhere.
Replacing this predicate with a policy engine would leave most surrounding work.

### Responsibility map

This is the intended division of work, not an activated end-to-end route.
OpenPAM/task adapters exist; Composefs has native investigation evidence;
SQLite is planned for the mutable authority store.

```mermaid
flowchart TD
    G["Darwin programs, including sudo"] --> A["Darling syscall adapters"]
    G --> P["OpenPAM and account services"]
    A --> C["Process credentials and Mach tokens"]
    A --> F["Filesystem authority: guest rules and retained objects"]
    C -->|current caller| F
    F --> I["Composefs: immutable files"]
    F --> M["SQLite: mutable metadata"]
    F --> N["Native path adapter"]
    I --> K["Linux: EROFS, OverlayFS and fs-verity"]
    N --> K
```

Guest sudo uses authentication, credential operations and ordinary filesystem
operations through their respective adapters. A native launcher or Landlock
profile would constrain the enclosing host processes. Neither turns guest UID 0
into native host root. A future owner-policy engine would be a separate decision
hook, not a second source of guest identity.

## Candidate assessment

### 1. SQLite: clear existing infrastructure to replace

[`Records::Store`](https://github.com/burdettadam/darlingserver/blob/133749c3c826f4f7bf3ecfb66e77ad9553aa4e34/src/filesystem-records.cpp)
owns binary formats, parsing, checksums and a `records.pending` publication
sequence: write, file synchronization, name/inode checks, rename and directory
synchronization. Mutations also copy and validate snapshots.

SQLite can absorb serialization, indexed lookup, transactional metadata updates,
schema handling and database recovery. Preserve image/policy/volume/generation
identity and application constraints. The existing Darwin-side SQLite component
does not automatically supply a host ELF library linked into darlingserver.

SQLite's [atomic commit](https://sqlite.org/atomiccommit.html) covers its database.
Our separate native file mutation is outside that transaction. A crash after a
native rename but before the corresponding record commit still requires a
deliberate intent/recovery or reconciliation protocol. This is a consequence of
the split architecture, not something a database setting fixes.

[WAL](https://sqlite.org/wal.html) is optional: it changes concurrency and
checkpoint behavior and still permits one writer. Select a mode from the actual
workload. The immutable EROFS join currently has no persistent record Store;
do not add a duplicate durable per-object database to Composefs just to share
the mutable backend's representation.

**Decisive experiment:** one metadata-only mutation and interrupted reopen
through a replaceable store boundary; then one explicitly designed native-plus-
record mutation. Compare complete old/new metadata and recovery outcomes.

### 2. Composefs: continue the demonstrated reuse boundary

The [prior comparison](COMPOSEFS-INVESTIGATION-RESULTS-2026-12-04.md) passed five
native gates on the selected Linux 7.3 profile. Keep its upstream repository,
image, mount and collection mechanisms. That avoids prospective custom CAS and
collector work; it did not delete an existing production Darling CAS.

The next coherent increment remains a distinct dormant Composefs
image/policy/FID binding to the shared authority, paths and open descriptions.
Include denied guest access and stale keys from another generation. Keep the
plain-EROFS control and the existing writable OverlayFS profile separate.

Composefs and SQLite address different responsibilities. Immutable content and
image lifecycle do not provide the changing guest records or their transactions.
Conversely a database does not implement verified immutable file mounting.

### 3. Native launch and containment: useful mechanisms, lifecycle comparison needed

[Minijail](https://github.com/google/minijail) offers both a launcher and a library.
It is a credible comparison target for known Darling services/helpers. Its
documented threat model does not promise safe execution of arbitrary malicious
binaries or attacker-selected shared libraries. It must not be described as a
complete untrusted-guest sandbox.

Compare Minijail with a smaller libcap-ng/libseccomp integration where only
capability/filter handling is needed. Bubblewrap or an OCI runtime becomes more
attractive if an instance is deliberately defined as a separately launched
process with a standard namespace/mount contract. Choose one appropriate launch
boundary instead of stacking several frameworks.

The [current transition](https://github.com/burdettadam/darlingserver/blob/133749c3c826f4f7bf3ecfb66e77ad9553aa4e34/internal-include/darlingserver/native-generation-transition.hpp)
has ordered preparation, confinement, retained capture, irreversible ID/capability
changes and terminal failure behavior. The startup contract also binds process
and namespace identity before workers. A replacement must preserve the complete
transition's confinement, retained-FD ownership and terminal failure guarantees,
including nondumpability during the interval. Changed ordering or a new process
handoff requires its own qualification. Showing that a library calls `setuid`
is insufficient.

[Landlock](https://docs.kernel.org/userspace-api/landlock.html) is a separate
candidate for limiting native resources accessible to an instance. Evaluate the
actual kernel ABI and required operations. OverlayFS layers and their merged
view have distinct policy identities, and already-open FDs retain relevant
rights. Test setup ordering, inherited restrictions, lazy reads and mount
lifetime as one profile. Its native-task decisions do not distinguish multiple
virtual Darwin callers multiplexed onto a worker.

**Decisive experiment:** one complete launch/capture/drop/use/retire lifecycle
with explicit owned capabilities and failure outcomes. Retain the same guest
identity and ordinary-native-account boundary.

### 4. libpathrs: compare narrowly with the code already present

[`MountDomain::openAt`](https://github.com/burdettadam/darlingserver/blob/133749c3c826f4f7bf3ecfb66e77ad9553aa4e34/src/filesystem-object.cpp)
already uses `openat2` with `BENEATH`, `NO_MAGICLINKS` and `NO_XDEV` in roughly
30 lines. [`procOpen`](https://github.com/burdettadam/darlingserver/blob/133749c3c826f4f7bf3ecfb66e77ad9553aa4e34/src/image-generation.cpp)
adds `NO_SYMLINKS` in a roughly 15-line helper. The authority opens a final
component relative to a retained parent with `O_NOFOLLOW`.

[libpathrs](https://github.com/cyphar/libpathrs) provides maintained root-relative
resolution, FD reopening and procfs APIs, including a C interface. The concrete
overlap is repeated procfs discovery/navigation in `image-generation.cpp` and
`protected-installation.cpp`, plus possible future O_PATH reopening. The inspected
paths do not contain a large generic procfs-reopen implementation to remove.

The inspected C `inroot` interface does not expose the same resolver-policy
configuration as Rust `Root`; verify our required flags explicitly. Account for
cached descriptors, optional mount behavior and fallbacks in the selected
[kernel-feature profile](https://github.com/cyphar/libpathrs/blob/main/docs/kernel-features.md).

**Decisive experiment:** compare consolidating our small open/procfs adapters
with libpathrs, counting code actually removed and any shim introduced. Preserve
guest component-search checks, native filesystem/type checks, generation identity
and capture ordering. Net benefit is currently unproven.

### 5. apple-codesign / rcodesign: a concrete opportunity beyond filesystem code

Our [code-signing path](https://github.com/burdettadam/darlingserver/blob/133749c3c826f4f7bf3ecfb66e77ad9553aa4e34/src/code-signing.cpp)
and shared C parsers implement Mach-O signature structures and entitlements.
[apple-codesign and rcodesign](https://gregoryszorc.com/docs/apple-codesign/stable/)
provide overlapping inspection, digest and signature machinery. Start with a
pinned external differential tool and public/synthetic thin/fat, ad-hoc,
certificate, alternate-CodeDirectory and entitlement fixtures.

Its [verifier](https://github.com/indygreg/apple-platform-rs/blob/main/apple-codesign/src/verify.rs)
explicitly does not establish Apple acceptance. Darling still owns its selected
trust policy and guest-visible effects. Our current
[parser contract](https://github.com/burdettadam/darlingserver/blob/133749c3c826f4f7bf3ecfb66e77ad9553aa4e34/include/darlingserver/dc_codesign.h)
also promises bounded allocation-free parsing with borrowed input buffers.
Evaluate whether delegation preserves or deliberately changes those properties.

Current [Cargo metadata](https://github.com/indygreg/apple-platform-rs/blob/main/apple-codesign/Cargo.toml)
declares MPL-2.0 and a default notarization feature. Embedded reuse requires
explicit dependency/license review and a minimal feature selection. No embedding
or license-compatibility conclusion is made here.

### 6. libuv and standard IPC: targeted options for ordinary native work

[libuv's work queue](https://docs.libuv.org/en/v1.x/threadpool.html) could absorb
ordinary host blocking work or monitoring behind the existing completion
boundary. Its [request contract](https://docs.libuv.org/en/v1.x/request.html)
requires completion before freeing even a successfully cancelled work request;
running work may be uncancellable. It does not supply Darling's interruption,
continuation or guest-exit semantics.

Compare one backend using the existing heap-owned work lifetime. Exercise guest
exit before completion, queued/running cancellation and shutdown. Count removed
pool/monitor code against the event-loop adapter added.

Darling's [RPC rationale](https://docs.darlinghq.org/internals/darlingserver/rpc.html)
explicitly trades per-connection server FDs for Unix datagrams. A bounded
per-process seqpacket comparison could delegate connection lifetime to Linux.
Credential/thread association, FD-transfer ownership, fork/exec and interrupted
calls still need integration. Measure process/thread scale before changing it.
A larger RPC framework is better considered for a new coarse management API
than adopted wholesale for the syscall path.

### 7. Syscall User Dispatch: a later compatibility experiment

Darling's [documented syscall approach](https://docs.darlinghq.org/internals/basics/system-call-emulation.html)
routes calls through its modified libraries and identifies direct syscalls as a
compatibility limitation. Linux [Syscall User Dispatch](https://docs.kernel.org/admin-guide/syscall-user-dispatch.html)
can redirect selected foreign-code syscalls into userspace. That may support a
later raw-Darwin-syscall experiment; Darwin decoding, results, signals and Mach
semantics would still need an adapter. It supplies interception, not authority.

A scoped inspection found no SUD activation symbols in the exact root's
`src/startup/mldr`, the server's `src`/`internal-include`, or the selected
initialization, signal and generic syscall paths in pinned darling-xnu
`70339e50e7926448f75f7591e5b5723b8c06b8e5`. This is a future candidate, not an
implemented feature or an exhaustive search of every transitive dependency.
It is outside the next filesystem join and is not a sandbox replacement.

## Tools with a different authority scope

[Cedar](https://docs.cedarpolicy.com/auth/authorization.html),
[OPA](https://www.openpolicyagent.org/docs/integration) and
[Casbin](https://casbin.apache.org/docs/overview/) are candidates for additional
owner policy: host-directory exports, installation actions or access to host
integration services. The application still supplies trustworthy principals,
objects and context, then enforces the decision. A policy engine does not retain
our file objects, resolve guest path components or commit backing operations.
An embedded interface is possible; no network service is inherently required.

Keep Darwin compatibility decisions stable. Introduce an owner-policy seam when
actual rules need it, without a parallel credential truth or a new engine for a
small mode-bit predicate. Any future audit/permissive/enforced owner modes need
their own defined behavior; native confinement is not automatically reversible.

[polkit](https://www.freedesktop.org/software/polkit/docs/latest/polkit.8.html)
fits a privileged host management service that authorizes selected actions and
can request operator authentication. Guest sudo still needs OpenPAM, guest
credentials and filesystem semantics. Polkit's use of the word authority does
not make it a replacement for that stack.

XNU Kauth is closer semantically, but the current server build does not include
a ready vnode/VFS authority subsystem. This does not claim that the separate
XNU repository lacks that source. [Kauth's model](https://developer.apple.com/library/archive/technotes/tn2127/_index.html)
depends on credentials, scopes, listeners and vnodes. Adapting the expected
kernel object/locking environment may cost more than the narrow decision code
removed; that is an engineering judgment to test, not a claim of impossibility.

[Linux ACLs](https://man7.org/linux/man-pages/man5/acl.5.html) and
[Darwin ACLs](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/acl.3.html)
also differ despite overlapping API names. POSIX libacl is not automatically a
Darwin ACL implementation. FUSE supplies filesystem transport and native caller
contexts; it likewise does not turn a shared native account into independently
authenticated Darwin users.

## Which decisions limit us?

### Virtual ownership is the largest authority tradeoff

Keeping guest ownership independent of native ownership enables independent guest
privileges and our ordinary-native-account model. It also means Linux DAC cannot
be the complete guest decision maker. Every operation governed by those virtual
permissions eventually needs coherent mediation. Native access and guest
authorization remain separate checks.

An alternative deserves consideration: project guest IDs into Linux user/ID
mappings and align native file ownership, mount policy and task credentials.
[User namespaces](https://man7.org/linux/man-pages/man7/user_namespaces.7.html)
can map namespace UID 0 to an ordinary outside UID. Rootless operation therefore
does not inherently require our present virtual ownership implementation.
Such a design would be a different backend/process architecture, not a toggle
around the existing record store. Multiple independent guest identities require
suitable UID/GID mappings or delegated ranges, filesystem ownership and task
execution placement; mapping guest root alone does not supply all of these.
Preserve installation-authored guest metadata
and guest-root/host-root separation while comparing it.

Linux still does not implement every Darwin rule. For example, the archived
[Apple access contract](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/access.2.html)
allows privileged X_OK success without an execute mode bit, whereas
[Linux access](https://man7.org/linux/man-pages/man2/access.2.html) requires one
for a regular file. Saved-ID and Mach-token behavior also needs an adapter.

### Shared microthreads constrain library placement

Darling's [server microthreads](https://docs.darlinghq.org/internals/darlingserver/threads-and-friends.html)
can suspend and resume through continuations that discard an old stack. Guest
client pthread backing is a separate mechanism. An arbitrary blocking library,
thread-local state or stack destructor cannot be assumed compatible with that
server execution model. The current CMake option defaults each workqueue to a
single native worker; neither that default nor microthread scheduling is a
Darwin ABI requirement.

Use ordinary native workers or a helper with explicit owned requests where
appropriate. Switching native credentials around a shared worker does not
automatically provide independent guest-thread identity. Replacing the entire
scheduler is not required to evaluate one reusable backend.

### Development representations should remain replaceable

The record model currently caps objects at 16,385, edges at 16,384, serialized
bytes at 32 MiB and depth at 64. Process development state has 256 handle slots
and 64 thread-directory slots. Whole-snapshot copies and graph recounts happen
under a volume mutex. These are explicit bounded-development choices; their
potential scaling cost is an inference, not a measured performance result.

The constant idle backing-FD result should not become a universal ban on a
bounded library-owned descriptor. Preserve the current exact profile, then
define and qualify a changed capability budget when justified. A library name
does not justify weakening an existing test or accepting an untracked handle.

### Language and binary format determine interfaces, not a reuse prohibition

Darling already has a [Mach-O/ELF bridge](https://docs.darlinghq.org/internals/calling-host-system-apis.html).
A Rust or Linux-native library can live behind a host C ABI or process interface.
ABI layout, ownership, callbacks, TLS and loader bootstrap must be deliberate.
Changing languages alone does not resolve these contracts. Existing component
pins and compatibility targets should be explicit and reviewed rather than
allowing old implementation quirks to become permanent requirements.

## Recommended order

1. Continue the distinct dormant Composefs authority join already supported by
   native evidence. Preserve denied access, image/policy binding, stale-generation
   rejection and the plain-EROFS control.
2. Separate mutable record storage from semantic decisions; use SQLite when
   writable work resumes. Design the native-file/database recovery protocol.
3. Compare a maintained launcher against the complete startup owner/transition,
   while evaluating whole-instance native containment separately.
4. Add pinned rcodesign differential tooling before extending custom signature
   parsing substantially. Consider embedded reuse only after the comparison.
5. Compare libpathrs against consolidating the existing small native adapters.
   Revisit libuv or seqpacket only where the work they remove is identifiable.
6. Keep additional owner policy separate from baseline Darwin semantics; add a
   policy engine only for demonstrated policy complexity.

The [approved architecture boundaries](ARCHITECTURE-BOUNDARIES-2026-12-04.md)
remain in force. In particular, authentic guest credentials, installation-authored
metadata, generation-scoped object identity, retained grants, native confinement
and lifetime ownership must agree. This audit identifies replaceable mechanisms;
it supplies no new production activation or qualification.
