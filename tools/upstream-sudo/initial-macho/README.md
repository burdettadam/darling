# Source-bound initial Mach-O bootstrap

This is a bounded first-launch investigation for the selected Composefs startup
path. It builds the production core and executes the existing
[`policy/command.c`](../policy/command.c) caller through the original selected
startup child. The target is one successful signed Mach-O invocation, with
unsigned and modified copies refused by the existing signing gate.

The first hosted attempt failed during the core build before guest execution.
The missing scoped-wake implementations in its kernel-async fixture are now
included from the production Server source. The focused test and actual CMake
target pass. The second hosted attempt passed that target, mldr and
system_kernel, then exposed a missing core D-Bus wrapper producer at the
mDNSResponder link. That component selection and its explicit installation
metadata are now corrected; the full hosted initial-execution gate remains
pending.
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

The policy caller is compiled from its existing C source with the same SDK,
DarlingCLT linker and syslibroot recipe used by the sudo integration build.
`adhoc-sign` signs a copy. The tampered control changes one byte in that owned
image's `__TEXT,__text` section after signing; it does not inspect or alter an
Apple binary. The unsigned control has no signature load command.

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

The first-launch result keeps actual policy output and native signing/status
observations inline. Larger startup, selector, command and GC observations are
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

Local host controls are preserved under `local-evidence/`: 33 descriptor/helper
checks, 61 existing loader-transition checks, 32 loader-image checks and 22
Python payload/receipt tests. The separate optional VM contract suite reports
36 tests, with its existing local root-owned-runtime skip. These counts are
host evidence, not a successful native guest run.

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
