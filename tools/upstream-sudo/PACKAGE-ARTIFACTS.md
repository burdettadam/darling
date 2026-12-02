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
| `package-artifacts/results/report.json` | Blockers, source-copy summary, command/log hashes, and final preparation result |
| `package-artifacts/results/archives.json` | Created only after all actual archives and native build metadata pass inspection |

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
source content is checked again before and after the native build.

The runner calls the existing recipe, as an ordinary host user:

```sh
DARLING_SUDO_PROVIDER=qualified-stage \
DARLING_DEB_ARCHS=x86_64 \
DARLING_SUDO_WORK="$work" \
DARLING_SUDO_VERIFIED_CHECKOUT="$verified_checkout" \
DARLING_SUDO_SOURCE_SHA="$candidate_sha" \
DARLING_SUDO_RUN_ID="$run_id:$run_attempt" \
CCACHE_DISABLE=1 \
sh tools/debian/make-deb --indep-only
```

This builds the existing **Debian architecture-independent package set** with
x86_64 Mach-O slices. It is not a CLI-only archive wrapper, a native
`darling-core-native` build, or an all-architecture build. The Debian package's
`Architecture: all` and the guest image's `x86_64` slice describe different
things and are recorded separately. The existing Debian component graph,
dependency generation, mode-restoration and conffile hooks remain in use.

The native recipe runs with stdin closed, a two-hour command bound, and retained
stdout/stderr hashes. On timeout its process group is killed. The command does
not use sudo or run a package-manager install command. Build caches are disabled;
no archive upload is added. Current unsatisfied guest prerequisites keep this
full path blocked. It has not been exercised as a complete candidate package
build; host format controls do not establish full recipe completion.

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
receipt binds the complete emitted indep archive set and its build metadata.

The runner requires the native `debuild` and `dpkg-deb` tools. Their absence is a
failure after qualification, not permission to substitute a simulated builder.
RPM production and inspection are outside this increment and remain untested.

## Finished-archive inspector

The standalone inspector also always revalidates a real qualification selection:

```sh
python3 tools/upstream-sudo/package_artifacts.py \
  --selection "$work/package-artifacts/source/debbuild/sudo-package-selection.json" \
  --archive "$work/package-artifacts/darling-cli_VERSION_all.deb" \
  --archive "$work/package-artifacts/darling-system_VERSION_all.deb" \
  --output "$work/package-artifacts/results/archives.json"
```

Supply the full relevant archive set. The standalone tool records ownership
only within the explicitly supplied set; it does not claim the native package
database or an omitted package has been inspected. The generator additionally
requires the complete output set from the real `.changes` file. Output files are
created exclusively, so prior inspection evidence is not overwritten.

The inspector supports the unsigned Debian 2.0 format emitted by the existing
`-us -uc` build. It checks the ar container before invoking the native
`dpkg-deb --ctrl-tarfile` and `--fsys-tarfile` interfaces. It reads streams without
extracting archive members or executing maintainer scripts. It imposes native
decoder timeouts and member/control/uncompressed-size bounds.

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

The selection and every archive are checked again after inspection. Selection
loading repeats the prerequisite, clean-source/runtime and canonical sealed
inventory comparison. Configuration/signing/image changes cannot be excused by
updating a local selection JSON. Native dpkg tool identity/version and the source,
run, runtime, system-inventory and selection digests accompany the receipt.

Dependency fields are preserved for review; their presence does not establish
that a native package manager can resolve/install them. This increment does not
provide a missing exact-version native package or a previous released baseline.

## Qualification that remains separate

The future `packages` phase still requires genuine `guest-packages.install`,
`.upgrade`, `.remove` and `.rollback` results, package database observations,
configuration/state retention, and guest execution against package-installed
files. It needs exact baseline and candidate packages, a compatible disposable
native distribution, Root-mode evidence, and bounded shutdown/recovery. Neither
an archive pass nor normal-path file restoration can fill that gate.

`tests/package-artifacts.py` uses native `dpkg-deb --build` on small synthetic
payloads, and deliberately corrupts copies for rejection controls. It covers
bytes, owners, modes including set-ID, links, conffiles, path/container ambiguity,
unique ownership, compatible shared directories and cross-package ancestor
conflicts, live selection/inventory binding, source copies, build metadata,
timeouts, and a blocked preflight. Qualification mocks exist only in Python test
contexts; the production CLI has no bypass. The controls never install packages,
start a guest, execute the fixture payloads, or write lifecycle JUnit.

```sh
python3 tools/upstream-sudo/tests/package-artifacts.py
```

The implementation uses the existing repository's package/receipt interfaces,
native dpkg command documentation (`dpkg-deb --help`), and independently written
archive validation. No restricted Apple source or external implementation was
copied. This is preparation for the existing Root-first work, not an upstream
approval or a change to milestone 1 ownership/storage responsibility.
