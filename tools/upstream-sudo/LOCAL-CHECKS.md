# Focused local checks

Run the changed metadata, lifecycle and package preparation components without configuring or
building the full Darling tree:

```sh
python3 -I tools/upstream-sudo/run-local-checks.py \
    --cmake /absolute/path/to/cmake --output /tmp/darling-local-batch
```

The output directory must be new. Omit `--output` to create a temporary directory
whose path is printed. The default is all four profiles, with two independent
drivers running at once and a 60-second limit per driver. No guest, privileged
mount, remote service, workflow or full Darling build is started.

| Profile | Existing actual-implementation controls |
| --- | --- |
| `metadata` | CMake declarations, exact catalog/manifest generations, installed payload hashes, staged installation and component/full updates, bounded direct uninstall |
| `filesystem` | Server declaration snapshots and held membership, installer-bound sealed payload copies, protected-input rejection, startup references, filesystem descriptors, XNU shared pathname/access adapters and retained-object metadata queries/mutations |
| `exec` | Process and Thread registration ownership, partial initialization and delayed teardown, Process attempt/check-in lifecycle, prepared queue/cleanup scheduling, constructor/Call lifetime ownership, registry publication and factory unwinding, generated RPC transport, XNU exec caller, loader registration/completion |
| `packages` | Real native archive inspection, exact lifecycle prerequisites, migration input preparation and explicit refusal to count preparation as package execution |

Use repeated `--profile` options to select a smaller affected batch:

```sh
python3 -I tools/upstream-sudo/run-local-checks.py \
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
overrides are recorded with that case. `--jobs 1` gives serial output.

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
