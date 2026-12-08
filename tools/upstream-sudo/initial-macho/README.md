# Source-bound initial Mach-O bootstrap

This is a bounded first-launch investigation for the selected Composefs startup
path. It builds the production core and executes the
[`policy/command.c`](../policy/command.c) caller through the original selected
startup child. Its optional `caller-memory` mode checks guest identity and
named-entry shared memory. The signed Mach-O invocation succeeds; unsigned and
modified copies are refused by the existing signing gate.

## Verified initial execution and shared memory

[Run 47501638776](https://github.com/burdettadam/darling/actions/runs/47501638776),
attempt 1, job `145616771581`, passes the actual hosted gate and offline recovery
against the executed source. Its root is
`1b4c9af3c257840072ab0eaf3c92b25ddd612860`, selecting Server
`64388d5dbba57438e75cb25397245da0fefca998` and XNU
`2c536a0321dc5a6cbb997212bccdaee1666d585c`.
The [verification receipt](local-evidence/native-attempt-5/verification.json)
has SHA-256
`b8f5f70ec4f1497f6f155566202e98673f454347eb8b85289e28f0bad69db7dc`.

All three signed/unsigned/tampered cases complete. The signed guest reports
the expected identity and verifies zero-filled shared views, requested
alignment, writes visible through both views, and successful mapping and port
release. Neither refused image emits those guest results. Recovery checks the
native Server source and compiled inputs, the actual guest output, signing
state, selected startup, lifetime and cleanup using the frozen validators.
This qualifies the bounded initial Mach-O execution only. Public guest file
routing, managed exec, fork/exec inheritance, launchd, sudo and production
selection remain unqualified.

The separate core source/compiler/output inventory is bound by its recorded
hashes; recovery does not independently rehash every core dependency blob or
reproduce or preserve the built binaries. The full, roughly 40 MB core
inventory remains in the original GitHub job log and separate recovery archive.
The committed evidence contains the bounded verification receipt, not all raw
inventories. Local controls remain separate from this hosted execution result.

## Earlier build failures

The first hosted attempt failed during the core build before guest execution.
The missing scoped-wake implementations in its kernel-async fixture are now
included from the production Server source. The focused test and actual CMake
target pass. The second hosted attempt passed that target, mldr and
system_kernel, then exposed a missing core D-Bus wrapper producer at the
mDNSResponder link. That component selection and its explicit installation
metadata are now corrected. The third hosted attempt completed all six core
preparation commands, then failed because the final source/compiler inventory
exceeded its 64 MiB serialized-file bound. The complete inventory now uses a
bounded lossless text envelope, used by the verified hosted execution above.
Local contract controls do **not** qualify a Mach-O launch. A successful hosted
receipt must separately bind the built core, native Server fixture, selected
startup observations, actual policy output, signing state and final cleanup.

## Recovered first attempt and build correction

[Run 47488141176](https://github.com/burdettadam/darling/actions/runs/47488141176)
at root `a3e3b41f7c14ff997f0fe85ac79b6857bcb5f501` failed linking
`dserver_kernel_async_test`. Its fixture extracts the production
`Thread::runBlocking()` but omitted the two production scheduler methods that
the scoped wake path calls. Server
`79cd8ba14bc11d181373a4c2c13a68074908a17c` includes those method bodies through
the existing extractor. No runtime implementation or test selection changes.

The [original hosted failure](local-evidence/native-attempt-1/README.md) is
preserved with source/workflow bindings. The
[local correction evidence](local-evidence/kernel-async-repair/README.md)
reproduces that link failure before the change, passes all 16 existing async
checks after it, and builds the actual CMake target with its CTest passing.
These controls qualify the fixture repair, not Mach-O guest execution.

[Run 47491650747](https://github.com/burdettadam/darling/actions/runs/47491650747)
at root `c821a3eafb2951322096f9d6fedee3bcbda4f176` reached 84% and failed
linking core-selected mDNSResponder with `ld: library not found for -ldbus`.
The [original second failure](local-evidence/native-attempt-2/README.md) is
preserved as lossless bounded build-log chunks and original workflow metadata.
Its guest step was skipped. The
[component repair](local-evidence/core-component-repair/README.md) makes the
existing optional wrapper and shared native library directory core-owned.
The strengthened baseline regression fails as expected; all 18 installed
library metadata tests pass after the correction. Their native fixture does
not replace the full core build or guest gate.

[Run 47493627306](https://github.com/burdettadam/darling/actions/runs/47493627306)
at root `a7bcbc42cdd1ec2a6c9fdee29c39be570b5f7b7c` completed configure,
compile, install, policy-caller compilation, signing and loader packaging with
exit status 0. The failure came afterward while serializing
`core-build-inventory.json`. Its
[original evidence](local-evidence/native-attempt-3/README.md) preserves the
successful command results, full build/install output and final size refusal.
The inventory was not written, so its exact oversized byte count is unknown;
the evidence establishes only that it exceeded 67,108,864 bytes. No guest ran.

## Bounded lossless core inventory

`core-build-inventory.json` carries a canonical JSON envelope with kind
`darling-initial-macho-core-inventory-envelope`, format 1 and encoding
`gzip+base64`. The original canonical inner inventory is retained unchanged,
including every recorded source member, Git blob identity, materialized byte
hash, compiler input, tool, command and output binding. The envelope records
the decoded byte count and SHA-256. The enclosing build receipt and payload
binding continue to hash the exact transported envelope bytes.

The file's existing **64 MiB** transport limit stays in place. Compressed gzip
bytes have a separate **48 MiB** limit; decoded canonical JSON has an explicit
**256 MiB** limit. The shared decoder enforces the declared decoded size during
decompression, checks its hash, and requires one complete gzip stream without
unused or unconsumed input. It rejects truncated streams, concatenated
members, trailing bytes, noncanonical base64, duplicate JSON members and
unsupported envelope fields or versions. Historical plain canonical format-1
inventories remain readable under their original bound.

The builder and binding/recovery readers share this codec. Copying, VM
staging and log transport retain their existing exact-byte bindings. Recovery
uses the decoder from the executed source snapshot. Size diagnostics and
section counts are recorded in `build-result.json` even when a packing limit
refuses, so a later failure identifies its actual sizes without dumping an
unbounded inventory. These representation changes do not remove source
records or qualify guest execution.

The implementation uses Python's standard
[gzip-compatible zlib stream interface](https://docs.python.org/3/library/zlib.html)
and [base64 codec](https://docs.python.org/3/library/base64.html). Its
decompression limit uses `Decompress.decompress(max_length=...)`; the decoder
does not use an unbounded decompression flush.

## Ownership and signing boundary

`__mldr_initial_image=1:<fd>` is a distinct internal first-launch carrier. It
does not create an exec transition or grant a filesystem handle. The source is
a read-only native regular descriptor, nonempty and at most 64 MiB, with
`F_SEAL_WRITE`, `F_SEAL_GROW`, `F_SEAL_SHRINK` and `F_SEAL_SEAL`. Duplicate or
noncanonical carriers, descriptors below 3, writable descriptors, unsealed
files and a carrier combined with managed exec state are refused.

The loader retains this descriptor through its existing address-layout retries,
sets close-on-exec after retries and before first check-in, consumes the same
object without reopening its diagnostic pathname, and closes ownership after
loading. The carrier is removed from guest environment. A first-launch image
requires an observed **enforce** policy before image registration/mapping; an
unavailable/off/warn policy is refused. The existing image registration,
signature validation and sealed mapping machinery remain the implementation.

The native fixture creates the image only after the coordinator's real readiness
release. The independently observed startup descriptor roles therefore remain
unchanged: the ordinary child initially holds only its three streams and one
control socket. It never receives the selected private root. The fixture installs
enforcement through the existing `SystemConfig` before constructing the Server;
the first registered Process acquires its normal guest credential state.

The observer records that Process's nonzero signing generation and requires it
to remain unchanged. This is distinct from the configuration generation. The
original child is namespace PID 1: Linux filters its self-directed `SIGKILL`, so
the loader's existing `_exit(1)` is the expected negative-case termination. The
unsigned/invalid Server state, exact refusal text and absence of policy output
are also required. No production signal behavior is changed.

## Production core and separate runtime payload

`build.py` uses the existing root CMake graph with `COMPONENTS=core`, x86_64,
Mach-O enabled, ad-hoc signing enabled, Release, and test credential-token
activation disabled. It requires fresh out-of-source directories and clean
materialized recursive gitlinks before and after compilation. A `DESTDIR`
installation never replaces a host Darling installation.

The payload copies the installed guest root's `usr/lib` and installed mldr.
Archives and libtool descriptions are omitted from this runtime profile. The
normal installation's host-root aliases, developer SDK and mutable temporary
directories are absent. Relative symlinks must close inside the bounded runtime
manifest; absolute, dangling and cyclic links are refused. Each regular image
is bounded at 64 MiB and the total runtime at 512 MiB.

The original built and installed ELF mldr must match. Only the packaged copy is
changed with the source-inventoried host `patchelf` tool: its interpreter is
`/opt/composefs-runtime/ld-linux-x86-64.so.2`, and its forced RPATH is
`/opt/composefs-runtime`. The builder verifies those values and unchanged
`DT_NEEDED`, recording the command, tool and all three byte references. Direct
execution then preserves `/proc/self/exe` as mldr for the unchanged layout retry
implementation. Invoking the ELF interpreter as the executable would lose that
identity; the preserved local probe documents this integration constraint.

The fixed `mldr-native-build` file is the exact unchanged built stage, used only
for host `ldd` inventory. `contract.runtime_loader` verifies it against the bound
core receipt before the existing VM runtime packer reads it. It is not staged as
the guest executable. The final runtime manifest binds the packaged ELF bytes.

The policy caller is compiled from its C source with the same SDK, DarlingCLT
linker and syslibroot recipe used by the sudo integration build. This profile
adds `-DDARLING_POLICY_MACH_VM=1` and invokes `caller-memory`; the existing
`caller`, `allowed` and `denied` modes retain their identity-only behavior.
The core inventory and recovery bind that source, define and execution mode.
`adhoc-sign` signs a copy. The tampered control changes one byte in that owned
image's `__TEXT,__text` section after signing; it does not inspect or alter an
Apple binary. The unsigned control has no signature load command.

## Guest shared-memory source trace

The caller creates a one-page named entry with `mach_make_memory_entry_64`, then
uses `mach_vm_map` to map two shared views of it. Named-entry mapping exercises
the Server path; self-task anonymous allocation alone can use Darling's native
fast path. The Server's `Process::mapFile` delegates to `Thread::mapFile`, whose
existing S2C request is consumed by the actual guest
`dserver_rpc_receive_message_with_flags` provider. The two-page alignment request
also exercises the existing reservation trimming through S2C `munmap`.

The provider shares the generated client's descriptor collector. Before a
memory operation it validates the complete typed message, truncation flags and
exact received-rights count. It releases owned rights before another receive
or a send failure. The caller checks both views and their cleanup through
public Mach APIs; the signed case must emit its identity line followed by the
exact `MACH_VM_SHARED_MAP` result. The two refused images must emit neither.
These observations cover this first-launch shared-memory path, not public
Darwin file routing or concurrent fork/exec descriptor inheritance.

## Native and VM integration

The root native builder's optional `--initial-macho` target compiles
`initial_macho_test.cpp` against the same production Server translation units
and settings as the production native executable. The actual
`src/startup/mldr/initial_image.c` validator is a separate C target. The fixture
has no substitute RPC provider: the production mldr performs check-in and
subsequent guest RPC.

The VM uses an explicit optional format-5 `initial_macho` binding. Formats
1/3/4 retain their historical schemas and defaults. Existing preparer, copied
native runtime, startup coordinator, Server, instance observer, selector and GC
helpers are reused. `copy_payload` pins source directories without following
symlinks, checks ownership, validates bounded bytes before writing, and verifies
the copied manifest. No global monkey-patching or second VM pipeline is used.

The first-launch format-2 result keeps actual policy and shared-memory output
and native signing/status observations inline. Larger startup, selector,
command and GC observations are
validated by the existing observer functions and reduced to bounded summaries
and hashes. Those hashes identify observations; recovery does not pretend they
contain the full original observations. The three-case result is capped at
24 KiB and still uses the existing 250 KiB namespace receipt cap.

The optional investigation has explicit failure ceilings: namespace 815 s,
native 900 s, controller 910 s, QEMU 1080 s and VM watch 1090 s. Historical
95/180/190/360/370 s defaults are unchanged. The workflow allows 3000 s around
VM preparation/build/execution, 7200 s for the core compile, and 180 minutes for
the whole free hosted job. These are experiment failure bounds, not production
timing changes.

## Commands and evidence

The public-fork workflow is
[`initial-macho-vm.yaml`](../../../.github/workflows/initial-macho-vm.yaml),
branch `test/sudo-initial-macho-linux73`, environment `ci-approval`, on the free
GitHub-hosted Ubuntu 26.04 runner. It uses no cache, artifact upload, paid runner,
guest network or shared host directory. Disposable-runner space preparation is
the existing project's removal of unused dotnet/Android SDK directories, guarded
by `RUNNER_ENVIRONMENT=github-hosted`.

```sh
python3 -I -B tools/upstream-sudo/initial-macho/build.py \
  --checkout "$GITHUB_WORKSPACE" \
  --work "$RUNNER_TEMP/initial-macho-core-build" \
  --output "$RUNNER_TEMP/initial-macho-core" --jobs 4

python3 -I -B tools/upstream-sudo/composefs-backing/vm-run.py \
  --authority --server-startup \
  --initial-macho-build "$RUNNER_TEMP/initial-macho-core" \
  --cargo "$COMPOSEFS_CARGO" --rustc "$COMPOSEFS_RUSTC" \
  --work "$RUNNER_TEMP/composefs-vm-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
```

`recover.py` operates offline on one already fetched decoded job log and exact
workflow metadata. It preserves transported guest bytes through the existing
extractor, then uses the executed Git sources for format-5 VM validation and
the shared native compiler/source closure checker. It binds the separate core
source/compiler/output manifests as recorded build observations. It explicitly
does **not** claim an independent local rehash of every core dependency blob,
a reproduced binary, or preserved binary bytes. A pre-VM core failure can be
captured without inventing an execution result.

```sh
python3 -I -B tools/upstream-sudo/initial-macho/recover.py \
  --raw-log /absolute/full-job.log --workflow /absolute/workflow.json \
  --checkout /absolute/darling --root-commit FULL_ROOT_SHA \
  --server-commit FULL_SERVER_SHA --work /absolute/fresh-recovery-work \
  --evidence /absolute/fresh-evidence
```

Original host controls are preserved under `local-evidence/`: 33 descriptor/helper
checks, 61 existing loader-transition checks, 32 loader-image checks and 22
Python payload/receipt tests. The separate optional VM contract suite reports
36 tests, with its existing local root-owned-runtime skip. These counts are
host evidence, not a successful native guest run.

The [inventory-envelope controls](local-evidence/inventory-envelope/README.md)
record a complete 31-test pass, including 180,000 distinct source rows whose
decoded inventory exceeds the old 64 MiB limit. Final review added a base64
padding regression and bounded duplicate-key diagnostics; the two affected
tests pass against the final source. The exact tested/final source hashes and
adjustment patch are preserved. These controls validate the codec and its
binding/copy paths; the separately recovered hosted result above establishes
the initial guest gate for its exact source.

## Qualification limit and provenance

A completed positive and two negative cases qualify this source-bound initial
Mach-O bootstrap only. Public Darwin file routing, general application
installation, managed exec, fork/exec descriptor inheritance, launchd, sudo and
production selection remain unqualified. The selected-startup exec guard and
the paused read acknowledgment path are unchanged. This is a next prerequisite
for real guest activation, not an installed application or a switched sudo.

The new descriptor contract follows the public Linux
[memfd_create](https://man7.org/linux/man-pages/man2/memfd_create.2.html) and
[file-sealing](https://man7.org/linux/man-pages/man2/F_GET_SEALS.2const.html)
contracts. It uses existing project-owned startup, loader, signing and policy
caller code and ordinary CMake/ELF packaging mechanisms. No restricted Apple
source, Apple binary inspection, application-specific behavior or external
implementation code informed this change.

## Isolated selected regular-stat investigation (candidate)

The test-only branch `test/sudo-initial-macho-stat-linux73` selects XNU `88ea03905dee0eb81198a16c82c27bf8b213a17e`.
The core builder explicitly opts into `DARLING_TEST_READONLY_STAT_PROBE`;
normal builds and dyld's static emulation exclude the probe. It opens only the
existing authored private/config fixture through the existing authenticated
read-only adapter, invokes the production wide stat delivery helper, and
retires the owned transport descriptor. The signed Mach-O caller resolves the
probe, verifies the guest owner/mode/identity/size/flags/generation and missing
birth time, and exercises an inaccessible result and actual partial guard-page
copy. The observer requires its exact bounded stat line after the shared-memory
line; unsigned and tampered images may emit neither. The original qualified
bootstrap source and evidence are unchanged. The first candidate run
[47681238149](https://github.com/burdettadam/darling/actions/runs/47681238149)
passed native controls and the complete source-built core, but VM admission
was blocked by the unchanged historical branch/workflow profile. No VM or
Mach-O guest ran. The follow-up binds the new exact branch and workflow in
both the controller and recovery validator, preserving the other restrictions;
public file syscall routing, managed exec and sudo remain unqualified.

## Follow-up retained-alias and legacy stat investigation (candidate)

The exact earlier private stat profile at root `d11178244d36672cd393ee7f1d06dd0d5fb30a70` and XNU
`88ea03905dee0eb81198a16c82c27bf8b213a17e` completed successfully in
[run 47696899442](https://github.com/burdettadam/darling/actions/runs/47696899442).
That branch and its earlier failed attempt remain unchanged. The new isolated
profile selects XNU `5eb4f9a79084e545c6f240879ff6f91aee0d34fe` and uses the existing opt-in probe.
It obtains an independently retained, classified alias of the same lease,
projects legacy stat, retires the first alias, compares wide stat identity and
shared fields on the remaining alias, and uses the existing counted wide
copyout for the actual guest output and guard-page cases. The observer requires
both additional exact success fields and retains signing and ordered-output
refusals. No public filesystem routing, new authority, managed exec, set-ID,
installation, or sudo qualification is asserted before acceptance. This
candidate has not run.

## Follow-up managed descriptor dispatch (candidate)

Preserve the completed retained-alias profile at root `d7548aa305f7b0133c9902909c5664cec234e63c` (run [47762854140](https://github.com/burdettadam/darling/actions/runs/47762854140)) and the native dispatch profile (run [47822428967](https://github.com/burdettadam/darling/actions/runs/47822428967)). This isolated test profile joins both XNU histories at `b9cca598a0564d0490b8593e573d65595f3edeef`. It invokes the typed dormant dispatcher for managed legacy/wide stat, checks invalid descriptor capture, preserves retained alias closure, and exercises actual guest copyout including inaccessible and partial guard pages. No native callback is supplied; real native dispatch, public stat routing, managed exec, installation and sudo remain unqualified. The signed observer requires `dispatch=1 invalid_fd=1` as well as all earlier exact success fields. No successful run is claimed before the completed receipt.

## Authenticated native pipe fstat investigation (candidate)

This separate profile builds on the managed dispatch candidate, which is not yet qualified, and pins XNU `62f6dadcc279c6ef8af88f6ed702fb03349bfbeb`. A test-only fixed-path signed caller exercises actual native pipe creation and classifier provenance, both typed dispatchers and retained read alias closure, matching reader/writer device and inode, native counted copyout and refusal of missing callback and an unregistered FIFO. Native callbacks reuse existing native converters with zeroed trusted storage and deliberately accept only the fixture's FIFO type. The observer requires all existing fields plus `native_pipe=1 native_alias=1 native_refusals=1`. This does not qualify generic native errno mapping, BPF aliases, older peers, startup selection or public routing. BPF uses a per-process numeric-fd table; the private raw capture does not preserve that table, so do not generalize this callback to BPF. No production changes or successful run claimed.


## Isolated BPF stat identity capture candidate

Pinned XNU d57c067061ad9b6f33bdda7db1520152ed01a6b8. This profile retains a private CLOEXEC descriptor and snapshots immutable BPF metadata by Linux SO_COOKIE under the existing registry lock. A synthetic registry entry on an unprivileged local socket exercises retained identity, replacement of the original numeric fd before bookkeeping, post-retirement snapshot survival and refusal when no registry authority remains. The exact signed observer also requires `bpf_cookie_capture=1`. No raw packet socket, CAP_NET_RAW, public syscall change, production activation, concurrent stress qualification or generic native callback integration is claimed. A real BPF guest qualification remains open. Prior native pipe and managed dispatch evidence remains pinned to the original branches.

## Combined captured stat dispatch candidate

Pinned XNU `6f7cbbbbd5cd75a43cc61ef7f1c16d12400d7c0c`. This isolated profile exercises the existing signed managed and ordinary native pipe probes through one cookie-aware retained capture and authenticated adoption path. The synthetic socket-cookie observer remains unchanged and independent; it does not establish authentication of an actual AF_PACKET device. Native callbacks receive the captured identity, and the selected pipe callbacks refuse BPF. Controlled dispatch tests cover BPF route conflicts, authentication refusal and absent callbacks. No privilege, public syscall, or production selection changes. No earlier profile is superseded.

## Selected native stat projection candidate

Pinned XNU `757606975a3295df375f8fdca714cdaba1426f3c`. The signed native pipe probe uses the private native projection callbacks, which preserve raw Linux errno, use the existing ABI converters with zeroed output, and reject unsupported native types. The synthetic BPF socket-cookie probe transfers its exact retained alias into the authenticated classifier after registry retirement, projects both ABI layouts and verifies the Darwin-encoded device number without a second conversion. The exact observer additionally requires `bpf_authenticated_projection=1`. This is real classifier and projection coverage on local sockets, not a real AF_PACKET device or concurrency qualification. No capabilities, public routing, or production selection change. Historical profiles remain pinned.

## Isolated BPF alias transaction candidate

Pinned XNU `7f29cd5f627f0809608a41b0d4e9f7f97da4771f`. The selected signed profile exercises cooperating public descriptor mutation wrappers (not public stat routing) using synthetic unprivileged local sockets. It requires `bpf_alias_lifecycle=1` for duplicate, close, failed/self duplication, replacement and final retirement, and `bpf_alias_race=1` for two-thread shared-target replacement/capture and alias churn. The reader verifies the immutable device identity against the actual retained socket cookie. The two stable source aliases survive until both workers finish. No real AF_PACKET or inherited BPF state qualification is claimed. Global lock scope, blocking close/dup2, signal reentrancy, raw bypasses and fork remain promotion gates. All prior profiles remain pinned.

## Isolated capture lock-scope candidate

Pinned XNU `284e9f99ac92c8856ebb5ff2bd9049900d92f32d`. A separate mutation gate serializes cooperating descriptor mutations and numeric public lookup; private cookie capture only requires the shorter registry lock. The signed test holds a real dup2 replacement between kernel completion and registry publication and requires a second thread to capture the replacement's actual cookie and immutable identity before publication is allowed. The observer requires `bpf_capture_progress=1` in addition to all earlier controls. This qualifies neither arbitrary blocking close behavior nor mutation-gate contention, signal reentrancy, fork, raw bypasses, or AF_PACKET. Public stat remains unchanged; preserve earlier profiles.

## Private capture signal and live fork preflight candidate

Pinned XNU `6e31b1bf0031c0f4f0d87788f9fa0a87ec210c11`. The signed fixture checks real BPF registry preflight during alias lifetime, refusal with an active transient reference, and return to a consistent inventory after retirement. It also checks exact calling-thread signal mask restoration after successful capture, invalid descriptor and unregistered selected-domain refusal. Observer requires `bpf_fork_preflight=1 bpf_capture_signal_mask=1` in addition to earlier controls. The shared mask policy is the existing psynch policy, applied only around private capture; blocking mutation operations are not masked. Native Linux controls exercise deferred delivery and nested mask restoration separately. No public fork recovery, complete signal reentrancy, real AF_PACKET, public stat routing or privilege change is qualified. Preserve previous profiles.
