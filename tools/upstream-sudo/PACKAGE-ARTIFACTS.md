# Native Debian artifact preparation

This prepares and inspects actual Debian package archives. It does not install
packages, start a guest, qualify authentication, or supply native package
lifecycle results. The existing `darling-cli` component remains the sole
selected sudo producer and `shim` remains the default provider.

The working runtime scope remains Root launcher mode with an ordinary initial
guest account. The artifact receipt labels that as an **intended** scope and
leaves `observed_startup_mode` unset. It cannot infer observed launcher mode from
configuration, native ownership, or a filesystem selection. Rootless and NonRoot
remain unqualified. This work changes no storage choice or metadata format:
the observed existing overlay path remains the experimental baseline. The
milestone 1 owner supplies the separate runtime mode/lifecycle evidence.

## Immutable preparation phase

The workflow owner invokes this through a separate `package-artifacts` phase:

```sh
python3 tools/upstream-sudo/run-phase.py --phase package-artifacts \
  --work "$SUDO_DARLING_EXPERIMENT" --source-sha "$GITHUB_SHA" \
  --run-id "$GITHUB_RUN_ID:$GITHUB_RUN_ATTEMPT" -- \
  python3 tools/upstream-sudo/run-package-artifacts.py
```

The inner runner accepts no argument that bypasses qualification. It requires
the ordinary invoking user on the public `burdettadam/darling` GitHub-hosted
runner, canonical separate experiment/checkouts, the exact candidate SHA and
run/attempt, and the installed `/usr` runtime. It consumes the existing workflow
environment; it introduces no package installation privilege.

Every gate returned by the current acceptance collector must pass except
`Package-manager install, upgrade and removal`. This includes normal-path guest
execution/restoration, milestone 1 lifecycle, and any newly required account or
credential boundary gates. The package lifecycle exception avoids requiring an
archive's later installation before that archive exists. Artifact preparation
introduces no new acceptance gate and does not require its own phase seal as a
prerequisite. It must still execute through the sealed phase wrapper above.

The four fixed phase outputs are:

| Path relative to the experiment | Meaning |
|---|---|
| `results/package-artifacts.status` | `blocked`, `1` for failure, or `0` after actual archive inspection |
| `package-artifacts/results/prerequisites.json` | Exact prior acceptance report |
| `package-artifacts/results/report.json` | Blockers, source-copy summary, command/log hashes, original-identity checks, and candidate summary |
| `package-artifacts/results/archives.json` | Created only after all actual archives, native candidate/runtime projection, build metadata and final original-identity checks pass |

Missing prerequisites produce a blocked report with an empty command list,
`guest_execution=false`, `installation_changed=false`, and
`package_manager_qualified=false`. No source copy, package build, package install
or guest operation occurs. No package-lifecycle status or JUnit is written.
An existing phase directory is not reused; retries need a fresh experiment.

Do not put this partial preparation into the `packages` lifecycle phase and add
the guest results later. A completed phase seals absent outputs as absent. The
future lifecycle runner must consume the separate sealed artifact receipt.

## Existing Debian recipe and generation scope

After prerequisites pass, the runner repeats the existing package producer's
live source/runtime verification and exact comparison of the canonical
`sudo-system-stage`/`sudo-system-build` with the sealed system inventory. It
copies tracked source and recursive-component files into
`package-artifacts/source`, preserving actual materialized LFS bytes and symlink
targets. Git metadata and untracked checkout files are not copied. The original
checkout, installed runtime, stage and build receipts remain separate. Tracked
source content is checked again before and after the native build. The final
check runs even when the build or archive inspection fails: it independently
checks the original source and installed runtime, then the completed source
copy. The exact original `runtime-inputs.json` bytes must retain their earlier
digest. A coherent replacement of that receipt cannot excuse runtime drift.

The runner calls the existing recipe, as an ordinary host user:

```sh
DARLING_SUDO_PROVIDER=qualified-stage \
DARLING_DEB_ARCHS=x86_64 \
DARLING_SUDO_WORK="$work" \
DARLING_SUDO_VERIFIED_CHECKOUT="$verified_checkout" \
DARLING_SUDO_SOURCE_SHA="$candidate_sha" \
DARLING_SUDO_RUN_ID="$run_id:$run_attempt" \
CCACHE_DISABLE=1 \
sh tools/debian/make-deb
```

The existing no-option recipe invokes `debuild -b`, building **both** the
architecture-independent package collection with x86_64 Mach-O slices and
`darling-core-native` for the native amd64 host. One invocation generates one
real source version/changelog for both package classes. It does not assign a
different version to manufacture a baseline or an upgrade. The native build
uses the existing `debbuild-native`, `DARLING_BUILD_MACHO=OFF` and `core_native`
component; the independent build uses `debbuild` and the existing component
collection. The normal build-dependency checks, native tests, dependency
generation, stripping, mode-restoration and conffile hooks remain enabled.

The Debian guest packages' `Architecture: all`, the native package's `amd64`,
and the guest images' x86_64 slices describe different things. These are recorded
separately; this is not an all-architecture build. The generated collection may
contain mutually conflicting GUI/developer variants, so it is not an install
argument list. The concrete CLI dependency subset is derived as described below.

The native recipe runs with stdin closed, a two-hour command bound, and retained
stdout/stderr hashes. On timeout its process group is killed. The command does
not use sudo or run a package-manager install command. Build caches are disabled;
no archive upload is added. Current unsatisfied guest prerequisites keep this
full path blocked. It has not been exercised as a complete candidate package
build; host format controls do not establish full recipe completion.

The [eighth candidate](EIGHTH-CANDIDATE-RESULTS.md) passed the registered
55-control artifact runner in both full sudo recipes. Its actual artifact phase
recorded 16 unsatisfied prerequisites, an empty command list and no installation
change, then returned its explicit blocked result. No genuine candidate package
build or package-manager lifecycle operation ran in that phase.

The runner publishes a compact JSON report in the job log, including blockers,
candidate/run and receipt hashes, command results, and output archive hashes.
It prints at most 64 build-output records and explicitly counts any omitted
records; it never prints the archive-member inventory. For each available build
stdout/stderr file, it publishes the last 60 lines within the final 16 KiB,
quoting each line. This retains bounded failure context and provenance when the
disposable VM is removed. Publication does not change command statuses or
qualification flags. Blocked runs publish their report without build log tails.

Exactly one new unsigned `.changes` file must enumerate the outputs. Every
SHA-256 and size must match; the `Files` and checksum inventories must agree.
Unlisted `.deb`/`.ddeb` files are rejected. Actual archive package names and
versions must equal the `.changes` `Binary` and `Version` fields. The output
receipt binds the complete emitted combined archive set and its build metadata,
including any actual native debug-symbol archives. A missing native package,
mixed source/version, or non-amd64 native package fails inspection.

The runner requires the native `debuild`, `dpkg-deb` and `dpkg` tools. Their absence is a
failure after qualification, not permission to substitute a simulated builder.
RPM production and inspection are outside this increment and remain untested.

## Finished-archive inspector

The standalone inspector also always revalidates a real qualification selection:

```sh
python3 tools/upstream-sudo/package_artifacts.py \
  --selection "$work/package-artifacts/source/debbuild/sudo-package-selection.json" \
  --archive "$work/package-artifacts/darling-cli_VERSION_all.deb" \
  --archive "$work/package-artifacts/darling-system_VERSION_all.deb" \
  --archive "$work/package-artifacts/darling-core_VERSION_all.deb" \
  --archive "$work/package-artifacts/darling-core-native_VERSION_amd64.deb" \
  --archive "$work/package-artifacts/darling-cli-gui-common_VERSION_all.deb" \
  --archive "$work/package-artifacts/darling-cli-python2-common_VERSION_all.deb" \
  --output "$work/package-artifacts/results/archives.json"
```

The example names the current CLI closure; add a repeated `--archive` for every
other emitted archive when inspecting a complete build. The standalone tool records ownership
only within the explicitly supplied set; it does not claim the native package
database or an omitted package has been inspected. The generator additionally
requires the complete output set from the real `.changes` file. Output files are
created exclusively, so prior inspection evidence is not overwritten.

The inspector supports the unsigned Debian 2.0 format emitted by the existing
`-us -uc` build. It checks the ar container before invoking the native
`dpkg-deb --ctrl-tarfile` and `--fsys-tarfile` interfaces. It reads streams without
extracting archive members or executing maintainer scripts. It imposes native
decoder timeouts and member/control/uncompressed-size bounds.

The production inspector also reads component catalogs from the same data
streams, with the installer's aggregate catalog count and byte limits. Only
the CLI dependency closure contributes guest declarations. The shared installer
parser rejects duplicate physical paths across components. Each selected
object, including shared directories, must have an explicit declaration for
its physical destination with the intended guest UID/GID 0/0, stage type,
mode and literal link target where applicable. Native archive ownership cannot
fill in a missing guest record. This checks packaging intent only. The normal
prefix still needs independent guest ownership and access validation.

For a stage using `/etc` or `/var`, the inspector requires the corresponding
core package link to `private/etc` or `private/var` and checks the explicit
guest records for the link and `private` directory. The CLI package continues
to own the selected files below those physical directories. The separate
loader image resolver still rejects cross-package redirects.

The receipt records every decoded member's type, numeric UID/GID, mode, content
hash or symlink target, plus control fields, dependency metadata, conffiles and
the complete archive's digest/size. It requires:

- Exact selected sudo/plugin bytes, modes and object types from the qualified
  selection, with numeric archive ownership `0:0` for those trusted image
  objects. Archive metadata does not certify guest-visible ownership.
- Exact selected symlink targets and valid same-archive regular-file hard links.
- Every selected guest configuration file declared as a packaged regular
  conffile, with no duplicate/ambiguous declarations.
- `darling-cli` as the only archive owner of every selected nondirectory payload
  path. Every selected directory and every named ancestor must be a real,
  root-owned directory in that archive. Selected directories retain stage modes;
  other parents use the package producer's `0755` mode. Companion archives may
  share those directories only with identical type, UID, GID and mode. A
  companion symlink/file at an ancestor or incompatible shared directory fails,
  as does any competing file or shim producer.
- Matching package versions and the existing CLI `Architecture: all` metadata.
- No duplicate normalized paths, absolute/traversing member paths, non-directory
  parent aliases, hard-link cycles, unsupported special objects, or unreviewed
  archive ACL/xattr metadata.

The selection and every archive are checked again after successful inspection;
selection/live identity is also rechecked after failed inspection. Selection
loading repeats the prerequisite, clean-source/runtime and canonical sealed
inventory comparison. Configuration/signing/image changes cannot be excused by
updating a local selection JSON. Native dpkg tool identity/version and the source,
run, runtime, system-inventory and selection digests accompany the receipt.

## Candidate set and CLI dependency closure

`package_candidate.py` consumes the decoded real archives. It requires one
amd64 `darling-core-native`, the existing architecture-all CLI components, and
one `darling` source/version across the collection. Its `candidate_set` receipt
binds the source SHA, actual package/version/architecture identities and each
archive's hash, size and path. It does not infer Git provenance from a Debian
version: the runner separately binds the materialized source copy to the exact
verified checkout and records the real `.changes` output inventory.

Starting at `darling-cli`, it follows the actual binary `Depends` and
`Pre-Depends` fields through concrete candidate archives. Version constraints
use native `dpkg --compare-versions`; `darling-core` must require exactly the
same-version native core. Missing or ambiguous internal alternatives, mixed
candidate/external alternatives, virtual candidate providers, unsupported
architecture qualifiers, and an applicable `Conflicts`/`Breaks` relationship
inside the selected subset fail closed. This deliberately supports the existing
binary recipe rather than acting as a replacement package-manager solver.

The receipt lists every selected package/hash, dependency edge, external
dependency clause, excluded package, and applicable conflict among excluded
variants. The current metadata gives a six-package CLI subset: `darling-cli`,
`darling-system`, `darling-core`, `darling-core-native`,
`darling-cli-gui-common`, and `darling-cli-python2-common`. The generated GUI and
CLI developer variants remain outside this subset; their conflicting metadata
is preserved. External dependencies are recorded for the native resolver and
`native_dependency_resolution_qualified` remains false. No `--force`, ignored
dependencies, native install or simulated dependency success is introduced.

## Separate archive-derived runtime expectation

The inspector projects every path in the immutable original runtime receipt,
including all mandatory paths in `manifest.RUNTIME_FILES`, through the **selected CLI
subset only**. This differs from the existing selected-sudo ownership checks,
which continue to inspect the complete supplied collection for competing sudo
payloads and parent aliases. Excluded GUI variants cannot substitute a runtime
file into the intended CLI installation.

The selected source component rules provide the following ownership map. The
finished archive inspection still fails if actual emitted files disagree or
are absent; source rules alone are not archive evidence.

| Mandatory runtime paths, relative to `/usr` | Existing component/package |
|---|---|
| `bin/darling`, `bin/darlingserver`, guest `usr/libexec/darling/mldr`, developer `DarlingCLT/usr/bin/ld` | `core_native` / `darling-core-native` |
| Guest `bin/sh` | `system` / `darling-system` |
| Guest `usr/bin/id` from `shell_cmds` | `cli` / `darling-cli` |
| Guest `bin/cat` from `text_cmds` | `cli` / `darling-cli` |
| Guest `usr/bin/stat` linking to `../../bin/stat` from `file_cmds` | `cli` / `darling-cli` |
| Guest `usr/lib/dyld`, `libSystem.B.dylib`, and the 35 required `usr/lib/system/` libraries listed in [manifest.py](manifest.py) | `core` / `darling-core` |
| Guest `usr/lib/libc++.1.dylib`, `libc++abi.dylib`, `libobjc.A.dylib`, `libresolv.9.dylib` | `core` / `darling-core` |
| Guest `usr/lib/libz.1.dylib` loaded by `sudoers.so` | `core` / `darling-core` |
| Guest `usr/lib/libncurses.5.4.dylib` loaded by `bin/sh` | `core` / `darling-core` |
| Guest `usr/lib/libutil1.0.dylib` | `cli` / `darling-cli` |
| Guest `usr/lib/libssl.48.dylib`, `libcrypto.46.dylib` | TLS library stack under `system` and `cli`; exact owner recorded from the emitted archives |
| Guest `usr/lib/libpam.2.dylib` | `cli_gui_common` / `darling-cli-gui-common` |

Here “guest” means the `libexec/darling/` subtree; the developer linker is under
`libexec/darling/Library/Developer/`. These component defaults are selected in
`src/CMakeLists.txt`, with the package relationship closure in `debian/control`.

Resolution uses archive members only, never the host filesystem. Every required
file and ancestor must exist in that subset. Directory metadata must agree
across owners and be `0:0`, mode `0755`; nondirectory owners must be unique.
Relative links may move through leading parent components, and absolute targets
must stay under `/usr`. Targets must remain within their owning archive. Missing
targets, cycles, more than 40 link traversals, excessive path/component lengths,
parent traversal after an unresolved named component, competing owners and
non-directory ancestors fail. Hard-link metadata checks remain in force. The
receipt retains each alias and terminal path with the owning archive digest.

All projected objects must have root numeric ownership and no group/world
writability. Native expected modes are `04755` for the launcher and `0755` for
the server, ordinary loader and developer linker. The native payload must have
an ELF64 little-endian AMD64 header, `ET_EXEC` or `ET_DYN`, a nonzero entry and
bounded program-header table coordinates. This is **header, architecture and
type validation**, not proof of complete program integrity, successful loading,
set-ID execution or guest credentials. The previously qualified selected sudo
and plugin bytes retain the existing Mach-O/signing/inventory checks.

After resolving aliases, the archive inspector streams the packages owning
the seven guest startup commands, dyld and 50 required guest libraries a second time. It
checks each terminal member against its projected metadata and digest,
reading one image at a time with a 64 MiB per-image inspection limit.
The `runtime_projection.guest_images` map records the x86_64 Mach-O type,
install name and distinct dylib loads by guest path. Dylib identities must
match the guest paths and loads must stay within the required library set.
All seven commands must have execute bits and their required library loads.
The original receipt and the package must both match the shellspawn job
definition installed verbatim from the source tree.
Each executable's `dylinker` and the packaged loader's `dylinker_id` must name
`/usr/lib/dyld`. The [delivery checks](DELIVERY.md) apply the same rule
to the staged sudo executables.
These static checks leave symbol resolution, installation and execution
for separate validation.

Each projected file records its original receipt hash and the packaged hash.
The receipt lists all differing paths and binds the original receipt digest.
Rebuilt or stripped native files, and rebuilt guest files, may legitimately
differ; those bytes become a separate `archive-derived-runtime-expectation`.
They never replace `runtime-inputs.json`, inherit earlier guest results, or
silently satisfy the existing live-runtime verifier. Even an exact hash match
leaves `observed_runtime`, `runtime_qualified` and
`prior_qualification_inherited` false. Observation after actual installation and
fresh guest qualification are separate work.

## Qualification that remains separate

The future `packages` phase still requires genuine `guest-packages.install`,
`.upgrade`, `.remove` and `.rollback` results, package database observations,
configuration/state retention, and guest execution against package-installed
files. It needs exact baseline and candidate packages, a compatible disposable
native distribution, Root-mode evidence, and bounded shutdown/recovery. Neither
an archive pass nor normal-path file restoration can fill that gate. Candidate
generation is executable but remains blocked until all earlier gates pass.
A genuine prior baseline and its provenance have not been supplied; no previous
version or baseline qualification is synthesized here.

A future installed baseline/candidate must have its own immutable,
archive-bound observation and guest results. If it runs inside the existing
`packages` phase, that outer phase must still restore and verify the original
source-installed runtime/receipt before sealing. Package-state, configuration
and data retention, the previous package database, maintainer-script effects,
and recovery after failure require an actual native transaction. A projected
hash inventory does not implement that recovery or make this a runnable native
lifecycle test without those inputs.

`tests/package-artifacts.py` uses native `dpkg-deb --build` on small synthetic
payloads, and deliberately corrupts copies for rejection controls. It covers
bytes, owners, modes including set-ID, links, conffiles, path/container ambiguity,
unique ownership, compatible shared directories and cross-package ancestor
conflicts, live selection/inventory binding, source copies, build metadata,
timeouts, and a blocked preflight. Additional candidate controls compile a tiny
host ELF image without executing it, put its bytes into real dpkg-built native
archives, and check native identity/modes, dependency closure/conflicts, all
required runtime paths, package-local links and explicit rebuilt-byte differences.
They also check final original-identity verification after build/inspection
failure and reject rewriting the original receipt. Qualification mocks exist only in Python test
contexts; the production CLI has no bypass. The controls never install packages,
start a guest, execute the fixture payloads, or write lifecycle JUnit.

```sh
python3 tools/upstream-sudo/tests/package-artifacts.py
```

The implementation uses the existing repository's package/receipt interfaces,
native dpkg command documentation (`dpkg-deb --help`, `dpkg --help`),
[Debian relationship policy](https://www.debian.org/doc/debian-policy/ch-relationships.html),
the [public ELF header specification](https://gabi.xinuos.com/elf/02-eheader.html)
and installed public ELF definitions, and independently written archive
validation. No restricted Apple source or external implementation was
copied. This is preparation for the existing Root-first work, not an upstream
approval or a change to milestone 1 ownership/storage responsibility.
