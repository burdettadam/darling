# Focused local checks

## Incremental Linux loader and server checks

Use Bash, CMake and CTest 3.17 or later, Ninja, Python 3 and native C and
C++17 compilers. On Debian or Ubuntu install these with
`sudo apt install build-essential cmake ninja-build python3 git`.
Initialize only the pinned server submodule. From the root run

```sh
git submodule update --init src/external/darlingserver
tools/check-host.sh
tools/check-host.sh mldr
tools/check-host.sh server
tools/check-host.sh check-phases
```

The default runs ten loader fixtures plus the server's admission, phase,
descriptor, capture, observer and credential groups. The loader tests use the
repository's configuration template, real server headers and the existing
segment mapping harness. Layout retry and environment checks compile
`mldr.c` against declarations generated from the pinned server. The server supplies its own build rules, generated
process bodies, flags, test timeouts and component targets. Pass an individual
`check-GROUP` from [the server project](../../src/external/darlingserver/tests/exec)
for a narrower edit loop.

Run `tools/check-host.sh server-full` for all server execution components,
including enrollment, supervisor and kernel-dependent native controls. Those
require suitable Linux kernel features and permissions. Only the server's
own optional tests can report skips. Failures propagate to the shell.

Ninja retains independent trees under `build/host-checks`. Repeated invocations
recheck the build graph and run the selected tests even when nothing changed.
Use `CMAKE_BUILD_PARALLEL_LEVEL` to change the four-job default. Set
`DARLING_HOST_BUILD_DIR` to a fresh directory when changing compilers, flags,
worktrees or sysroots. Keep these local build trees out of release qualification.
No guest, installation, downloads or CI are involved. Run the existing loader
transition and guest suites before drawing conclusions about an actual launch.

To add five paired reader tests, follow the
[optional Rust setup](../../src/startup/mldr/RUST_MACHO.md) and run
`tools/check-host.sh --rust /path/to/burdettie-os`. Plain invocations keep
the C default even after an opt-in run.

## Cached CLI development build

On the same public fork branch, use `[ci cached-cli]` to request the optional
cached CLI development workflow. It is independent of the managed VM profile
concurrency groups. The existing `ci/Debian.Dockerfile` builds the pinned Ubuntu,
tools, LLVM and package dependency layers through BuildKit. Only the Debian
directory is its build context, so changes to Darling source do not invalidate
those layers. GitHub Actions stores these layers without publishing an image.

The CLI build uses the managed sudo-version CMake configuration with ccache
enabled. The compiler cache is limited to 2 GB, keyed by the dependency
inventory and Dockerfile, and uses compiler content hashes and preprocessor
mode. Every run has a fresh build and install tree; the cache contains compiler
objects only. A fresh link, install and the two native message queue tests
must succeed. The summary reports compile wall time and cache counters.
A cache miss builds normally, and the cache uses the existing repository
storage quota. No larger quota or paid runner is required.

This is a development feedback path, not a guest qualification. Keep the
existing cache-free managed-exec validation for the exact candidate being
qualified. It never restores these caches. The upstream unit-based build
(`tools/ci/README.md`) offers a subsequent way to reuse toolchain, sysroot
and linked CLI units; its stock package profiles are separate from this
test-specific CLI configuration.

## Quick managed exec feedback

From a root checkout on Linux, run `bash tools/upstream-sudo/initial-macho/check-fast.sh`.
It needs Bash, GNU timeout, Python 3, Git and a host C/C++ toolchain. It runs five
groups of host tests without fetching submodules, installing a guest or building
the production core. Two workers alternate through the discovered packing
tests. Dedicated workers run the loader and Debian archive tests. The last
worker runs the shorter suites. The archive tests require dpkg-deb.
Every suite runs and all must pass.

On the public fork's `work/sudo-managed-exec` branch, use `[ci exec-fast]` in
the push's head commit message to request just these checks. Omit CI skip
markers. The fast workflow uses the existing approval environment and a separate
concurrency group. It cannot qualify a guest run. Keep the native observer
and full VM checks for changes that need them.

Use `[ci sudo-host]` on the same branch for the standalone sudo recipe tests.
Combine it with `[ci exec-fast]` to run both jobs independently. The recipe job
fetches only the pinned darlingserver and XNU sources and checks the host
fixtures without a complete CLI build. Both integration layouts
still run their full suites. Four workers run the host tests in each layout.
CTest schedules the long deadline and package tests early. The build runs
alone after input verification and uses its own Make workers.

Full sudo integration overlaps dependency installation with recursive
checkout and checks both exit codes before verifying the pinned revisions.
Runners with less than 80 GiB free still remove the unused SDKs before setup.

Managed VM validation installs build dependencies directly from `debian/control`
using APT and checks them with `dpkg-checkbuilddeps`. Fetching the recursive
source tree overlaps installation once Git LFS is available. Four workers update disjoint batches of top-level
gitlinks at their recorded revisions, keeping each nested tree together. The
root LFS pull runs after checkout. Both workflows then pull LFS data in up
to four submodules at a time, including nested repositories. All pulls must
finish before the final revision and tree checks.
The core builder reads all tracked inputs before and after compilation using
up to four workers. Each scan requests the checkout path, commit and tree in
one Git invocation per repository. The same workers check sibling repositories
in groups of up to four. The parent merges their indexes in order and checks
the combined size and duplicate paths.

Each dependency worker parses every assigned depfile and checks each
distinct absolute prerequisite spelling once per scan. Aliases
and relative paths in different build directories stay distinct. Inconsistent
worker records fail the build. Look for `Core` timings in the build step log.
The Release build omits per-rule progress messages and keeps diagnostics.
To measure compiler cost, include `[ci compile-profile]` with
`[ci returning-exec]` on the same push. The optional launcher reports the
15 busiest targets by total compiler CPU time in the core step log. Elapsed
times sum overlapping invocations, so use the step duration for wall time.
The launcher adds overhead and is off by default.

Every payload check reads and hashes the inventory. Within one Python
process, identical bytes reuse the last validated inventory's profile fields.
The full inventory remains available for recovery. No state crosses runs.

The returning profile schedules the two selected message queue tests in the
same build as the core. CTest still runs each contract separately.
VM input downloads, the authority fixture build and the native Server build
overlap. Both kernel packages download concurrently after verification of
the signed checksum list. Each file must match its digest. All three tasks
must succeed before the fixture runs or VM staging begins.
Cargo starts the probe and mount helper after the authority compiler exits.
It can overlap the remaining Server build, downloads and native verification.
All workers finish before VM preparation. Runtime library collection requires
both the Cargo outputs and the checked native files.

During Composefs VM preparation, APT skips translations, AppStream catalogs
and command suggestions. Package indexes still require a successful refresh
with the existing signature checks and one retry for transient failures.
The index refresh has 240 seconds and package installation has 420 seconds.
Both share the existing 900-second limit with the rest of VM preparation.

On runners with less than 48 GiB free before setup,
it retains the Android and .NET cleanup step. The VM's existing free-space
check still applies. The job summary includes available CMake configure,
build and install times. Compare the whole core step separately since it
also checks source inventories and packages the runtime.

## Component checks

Run the changed metadata, lifecycle and package preparation components without configuring or
building the full Darling tree:

```sh
python3 -I -B tools/upstream-sudo/run-local-checks.py \
    --cmake /absolute/path/to/cmake --output /tmp/darling-local-batch
```

The output directory must be new. Omit `--output` to create a temporary directory
whose path is printed. The default is all four profiles, with two independent
drivers running at once and a 60-second limit per driver. No guest, privileged
mount, remote service, workflow or full Darling build is started.

| Profile | Existing actual-implementation controls |
| --- | --- |
| `metadata` | CMake declarations, exact catalog/manifest generations, installed payload hashes, staged installation and component/full updates, bounded direct uninstall, complete-image generation publication in its explicitly untrusted development API |
| `filesystem` | Server declaration snapshots and held membership, installer-bound sealed payload copies, protected-input rejection, startup references, filesystem descriptors, XNU shared pathname/access adapters and retained-object metadata queries/mutations; the development subtree authority's records, native operations, logical links, orderly resume and path bounds |
| `exec` | Process and Thread registration ownership, partial initialization and delayed teardown, Process attempt/check-in lifecycle, prepared queue/cleanup scheduling, scoped impersonation admission and MachPort caller refusal, constructor/Call lifetime ownership, registry publication and factory unwinding, generated RPC transport, XNU exec caller, loader registration/completion |
| `packages` | Real native archive inspection, exact lifecycle prerequisites, migration input preparation and explicit refusal to count preparation as package execution |

Use repeated `--profile` options to select a smaller affected batch:

```sh
python3 -I -B tools/upstream-sudo/run-local-checks.py \
    --profile filesystem --profile exec --cc gcc --cxx g++
```

Compiler options accept an executable name or path, not a shell command with
flags. `--cc`, `--cxx` and `--cmake` also respect their existing build-environment
defaults. `--sanitize` enables the selected drivers' existing ASan/UBSan modes;
it does not invent a separate test implementation. The wrapper clears the
startup driver's narrower mount-only selection so a full selected control
cannot accidentally become a partial success. It also selects each driver's
sanitizer environment explicitly. The constructor driver uses its existing UBSan
mode by default; the registry driver follows the same selection. `--sanitize`
selects their ASan/UBSan mode. Per-case environment
overrides are recorded with that case. Native ucontext controls, including
scoped impersonation, keep their existing UBSan configuration; ASan would
require a different fiber protocol. `--jobs 1` gives serial output.

The current default selects 42 standalone drivers: six metadata, ten filesystem,
25 exec and one package driver. The filesystem authority driver runs its four
control programs together. This driver count is separate from the complete
composition's required individual CTest names. Python drivers run with both
`-I` and `-B`, so isolated imports do not leave generated bytecode in the source.

Each case uses its committed standalone driver directly. The wrapper introduces
no behavioral oracle, copied production implementation or alternate test mode.
Missing tools, absent source, compilation failure, test failure and timeout
remain nonzero results. It preserves every test's combined output in a separate
log and records the command, exit status, duration and log hash in `report.json`.
Timeout cleanup terminates the driver's native process group and waits for the
driver before continuing.

## Source and tool record

The report records compiler/interpreter executable paths, binary hashes and
version output, including native `dpkg` and `dpkg-deb` when package controls run.
`sources-before.json` and `sources-after.json` record the root
and selected component HEAD/tree, scoped source-file hashes, file modes and
symlink targets. New files are included before staging, including ignored new
tests. A changed selected source or repository HEAD during the batch makes the
overall command fail even when every individual driver exited successfully.

This is a local stability record, not proof of an immutable running image or a
reproducible complete toolchain. System headers, linker internals and arbitrary
external symlink targets are not copied or hashed. The controls use their usual
host boundaries, including their documented stubs and extracted production
bodies. They do not execute the full server, establish filesystem admission,
exercise a native guest credential transition or supply a public event fence.

`full_build_executed`, `guest_executed` and `runtime_qualified` are always false.
The local result is separate from the existing acceptance ledger. The required
matched source build, guest regression tests and qualification gates still need
one exact composed candidate when it is ready for that execution.
