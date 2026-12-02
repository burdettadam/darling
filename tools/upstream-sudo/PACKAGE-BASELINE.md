# Historical native package baseline

An authentic prior shim package set is available from the official Darling
release. [package_baseline.py](package_baseline.py) verifies its pinned bytes and
inspects the native archives without installing packages, extracting a package
filesystem, running maintainer scripts, or starting Darling. This removes the
need to invent an older version of the current candidate or ask for a baseline
that can already be obtained publicly.

This is an archive preflight. It produces no `package-lifecycle.status`, no
`guest-packages.*` JUnit cases, and no positive runtime qualification. Existing
acceptance and phase-sealing rules remain in force. Its receipt is separate from
the original source-installed `runtime-inputs.json` and cannot replace it.

## Fixed public baseline

The repository specification is
[package-baseline/official-20260608.json](package-baseline/official-20260608.json).
The command line has no option to substitute a different specification.

| Item | Verified value |
|---|---|
| Official release | [`v0.1.20260608`](https://github.com/darlinghq/darling/releases/tag/v0.1.20260608), release ID `336355927` |
| Tag commit | `e947f0d5a3c6bba27e3631d9bf0da2a9840e6894` |
| Root tree | `4132f563b64b019b92d65816a11bc8dc6b84feb2` |
| Binary asset | [`debs_20260608.zip`](https://github.com/darlinghq/darling/releases/download/v0.1.20260608/debs_20260608.zip), asset ID `443070782` |
| Downloaded size | `118018438` bytes |
| Downloaded SHA-256 | `27469ef3932da2e91dd7fb34b70e3628a3e54b7af9fb5480051f44af35eca1fd` |
| Actual native package version | `0.1.20260609~noble` |
| Actual native package architecture | `amd64` |

The tag and asset name contain June 8; the archive directory and real Debian
control fields contain June 9. Installation and upgrade comparisons must use
the actual control-field version. The ZIP contains exactly one directory and
21 `.deb` files. It contains no `.changes`, `.buildinfo`, source package, or
source-to-binary attestation. All 21 inner archive hashes are pinned; the five
packages below are the concrete CLI dependency subset and receive full native
control/payload inspection.

| CLI package | Native archive size | Native archive SHA-256 |
|---|---:|---|
| `darling-cli` | 14956740 | `d716affd060271c528c8f9cefd21852625f5e2631a3a26633fd9c5c6daee22c1` |
| `darling-core` | 19837662 | `b4e4c66bf474326c9f10992e024076df0e9d1b1279e487483d93abf058824c87` |
| `darling-system` | 7567496 | `d3ed43f03c02cb6a8a5f6f578c526706596633c8c332c6b58b270173de1c5312` |
| `darling-cli-gui-common` | 12162496 | `7cee217c1c230c249336768baebf773390146aa26ac7e21d5a7f0a2efde4a5a8` |
| `darling-cli-python2-common` | 1120 | `f502a9571001b24d801cac0798d076a7cbdb506bde9253772f84f05a7d2c84cd` |

The actual baseline `usr/libexec/darling/usr/bin/sudo` is a regular file owned
solely by `darling-cli`, with numeric owner/group `0:0`, mode `0755`, size
`17688`, and SHA-256
`b03747b65db0fc9282b558e1ddfdd38bb4dfee62ea2c54870d2b588d3207e844`.
The associated historical
[`src/tools/sudo.c`](https://github.com/darlinghq/darling/blob/e947f0d5a3c6bba27e3631d9bf0da2a9840e6894/src/tools/sudo.c)
and
[`src/tools/CMakeLists.txt`](https://github.com/darlinghq/darling/blob/e947f0d5a3c6bba27e3631d9bf0da2a9840e6894/src/tools/CMakeLists.txt)
describe the existing shim provider. The archive is a historical release;
changing the version of the current upstream-sudo candidate does not produce
this baseline.

## What source provenance establishes

The reviewed tag identifies the root source tree, `.gitmodules`, 149 root
gitlink entries, the shim build path, native packaging files, and the historical
workflow. The specification records the root-gitlink count and canonical
inventory digest plus the relevant Libinfo, darlingserver, OpenPAM and XNU
entries. This review did not materialize and verify every recursive submodule
checkout. The root Git metadata alone is not a complete recursive source-build
receipt.

The official
[successful workflow run](https://github.com/darlinghq/darling/actions/runs/27184280697)
has the same root SHA. Its
[pinned workflow source](https://github.com/darlinghq/darling/blob/e947f0d5a3c6bba27e3631d9bf0da2a9840e6894/.github/workflows/actions.yaml)
uses recursive checkout, the existing `tools/debian/make-deb`, and separate
binary/source artifact uploads. The binary build job ran for approximately
108 minutes. The workflow does not publish the release or bind the later
release asset's bytes to that job. The run's artifact API returned no available
artifacts at the December 2, 2026 review. Successful historical CI is supporting
context, not independent proof that a particular release archive came from
that exact build.

The same release advertises `darling-source.tar.xz`, size `505807588`, with
SHA-256
`4fc9eb9a94af2aa396d4fafa0b6bbf0bcd7e210170854d143c080de3b5bb8df7`.
Those source-asset values are release metadata; that download was not verified
by this preflight. The historical source-archive workflow explicitly omits Git
metadata and `.gitmodules`. A tarball alone cannot establish the recursive
gitlink provenance required of a new build.

Accordingly the receipt keeps
`independent_source_to_binary_provenance_verified=false`,
`recursive_checkout_verified=false`, and
`release_asset_binding_verified=false`. It distinguishes verified published
archive bytes and reviewed tag association from a reproduced, source-bound
build. A future historical rebuild can start from this root SHA, materialize
and verify the full recursive source graph, and record its actual toolchain,
native dependencies, build commands, package version and output metadata. It
must retain its own new-build identity. Running today's date-derived packaging
recipe and claiming it is the old official archive would be incorrect.

## Read-only inspection

Download the pinned URL into a new scratch file with a bounded HTTPS client,
then inspect it as an ordinary host user:

```sh
python3 tools/upstream-sudo/package_baseline.py \
  --archive "$scratch/debs_20260608.zip" \
  --output "$scratch/baseline-inspection.json"
```

The input must be an existing canonical regular file. The output must be a new
file in an existing canonical directory; prior evidence is not overwritten.
The program performs no network requests. The whole command has a ten-minute
bound; native archive readers retain their own bounded process-group cleanup.
The ZIP size, full digest, exact member set, sizes, types and each inner archive
digest must match the specification before its result can pass. Duplicate,
traversing, encrypted, symbolic-link, or unsupported ZIP entries fail.

Only the five selected opaque `.deb` files are copied into a private temporary
directory, using generated filenames. The existing `dpkg-deb` reader inspects
their tar streams without extracting package files. The preflight compares
actual native package identities, relationship fields, conffiles and complete
control-member hashes with the reviewed pins. It records payload inventory
digests, the concrete CLI dependency edges, all unresolved external dependency
clauses, and archive-derived launcher/server/mldr/shim/shutdown-script anchors.
The three native image checks examine the public ELF header only and explicitly
leave execution unqualified. Temporary archive copies are removed on exit.

When an actual current candidate archive exists, an optional argument checks
genuine upgrade version ordering:

```sh
python3 tools/upstream-sudo/package_baseline.py \
  --archive "$scratch/debs_20260608.zip" \
  --candidate-cli "$candidate/darling-cli_VERSION_all.deb" \
  --output "$scratch/baseline-with-candidate-version.json"
```

The optional archive must actually identify `darling-cli`, source `darling`,
architecture `all`. Native `dpkg --compare-versions` must establish that the
baseline control-field version is strictly older. The receipt records the
actual candidate archive digest and version. Equal versions, older candidate
versions, and fabricated filename-only versions fail. This check does not
verify candidate source, the selected upstream-sudo payload, dependency
resolution, or a completed upgrade. Without the optional archive the comparison
is absent, rather than a positive assumption about a future package version.

## Native transaction work still required

The old CLI subset owns native launcher/server/mldr files in `darling-core` and
has no `darling-core-native`. Its packages are all `amd64`; the current recipe
uses `all` guest components and a separate `amd64` native core. A real upgrade
and rollback must exercise that package architecture and file-ownership
migration through the native manager. Archive inspection does not establish
that the current `Breaks`/`Replaces` declarations or a reverse migration work.

The old subset's external dependencies include `libfuse2t64`, `libc6-i386`,
`libgcc-s1`, `libstdc++6`, and `xdg-user-dirs`. Availability of packages with
those names does not establish a complete native dependency solution or runtime
compatibility on a current runner. None of these native dependencies was
installed or resolved as part of this inspection. Its five packages have no
conffile declarations. Its core package has actual `postinst` and `prerm`
scripts that invoke the shipped shutdown helper; their side effects and timeout
behavior remain untested.

The baseline CLI subset also omits the current runtime receipt's
`Library/Developer/DarlingCLT/usr/bin/ld` path. The current source-installed
runtime receipt cannot be reused as evidence for this old package runtime.
Baseline and candidate package runtimes need separate, appropriate observations
bound to the respective native archives and run identity.

A future isolated package root can preserve the outer source-installed runtime
by giving the transaction its own root filesystem, native package database,
private mounts and PID namespace. It must demonstrate that isolation on the
approved standard runner, retain a bounded process cleanup path, and verify
the original outer runtime and its unchanged receipt before and after the
transaction. It must not bind the outer `/usr`, `/etc`, or package database
writable into the test root. Plain `chroot` is not a complete sandbox and does
not itself close inherited descriptors or isolate processes; see the
[Linux chroot contract](https://www.man7.org/linux/man-pages/man2/chroot.2.html)
and [util-linux namespace documentation](https://kernel.googlesource.com/pub/scm/utils/util-linux/util-linux/+/master/sys-utils/unshare.1.adoc).
No isolation capability or VM availability is assumed by this preflight.

The eventual producer must retain the existing prerequisite gates, run identity,
source/runtime manifests, real native command status and rollback observations.
This standalone preflight binds the fixed specification and archive bytes; it
does not carry a current candidate's sealed run identity. The producer must
revalidate the baseline inputs within its own approved run and bind the result
to that run's source/runtime receipts. Importing an unsealed inspection JSON
does not supply that binding.
Only actual successful install, upgrade, remove and rollback operations may
produce the four reserved `guest-packages.*` cases. An isolated root does not
make successful deletion of the test directory equivalent to a successful
native rollback. Missing provenance or runtime prerequisites must remain
explicit blocked outcomes.

## Controls and provenance

`tests/package-baseline.py` uses small synthetic packages built by native
`dpkg-deb`. It covers fixed-release rejection, corrupt/missing/duplicate/unsafe
ZIP contents, excluded-member verification, changed package identities and
maintainer scripts, shim bytes/modes, competing owners, incomplete dependency
closure, genuine Debian version ordering, preserved prior output, and timeout
failure. A command guard permits only native archive-read commands during the
positive control and verifies that maintainer scripts were not executed.
Synthetic controls cannot pass the production release pins and do not supply
guest or package-manager qualification.

Implementation sources were public GitHub release/commit/workflow metadata,
the project's native packaging and archive readers, public format headers, and
read-only inventory of the published Debian archive. No restricted source,
instruction-level binary inspection, package installation, or guest execution
was used.
