# Package lifecycle preparation

`prepare-package-lifecycle.py` prepares exact inputs for the future native
package lifecycle producer. It installs nothing and has no privileged executor.
Even when every input passes, the result remains **NOT_EXECUTED**, with
`execution_ready=false` and every package/runtime/rollback qualification flag
false. It writes no package lifecycle status, JUnit cases or `packages` phase
seal. The existing failing acceptance gates are unchanged.

## Run boundary

Run the preparation as the ordinary user on the existing approved public
`burdettadam/darling` GitHub-hosted x86_64 runner, using its explicit source,
experiment, `/usr` installation and run-attempt environment:

```sh
python3 -I tools/upstream-sudo/prepare-package-lifecycle.py \
    --baseline-archive /absolute/path/to/debs_20260608.zip
```

The CLI accepts only the already-downloaded historical archive path. It offers
no alternate trust specification, fake prerequisite, command override or
execution switch. It performs no download. The whole preparation has a
ten-minute bound; existing native archive readers retain their own process-group
timeouts. Missing native `dpkg`/`dpkg-deb` tools are failures, not skipped passes.

The fixed output directory is the new
`$SUDO_DARLING_EXPERIMENT/package-lifecycle-preparation`. Existing output,
including a symlink to another location, is refused. It retains:

| File | Meaning |
| --- | --- |
| `prerequisites.json` | Actual same-source/run acceptance result before inspection |
| `report.json` | Prepared, blocked or failed input result, input hashes and explicit execution blockers |
| `plan.json` | Only for successfully prepared inputs: exact archives, ownership/architecture migration and still-required native observations |

Exit 0 means input preparation succeeded, 2 means earlier evidence blocked it,
and 1 means inspection or final verification failed. Exit 0 never means a
package was installed or qualified. A final write failure also exits nonzero;
partial output is not a completed preparation result.

## What preparation verifies

1. The complete acceptance ledger must have the matching source/runtime receipt
   and every earlier gate passed. Only the package lifecycle gate itself is
   excluded to avoid a circular prerequisite. Missing and duplicate gate names
   fail closed.
2. The `package-artifacts` invocation must have a matching completed seal,
   zero command/status and its unchanged inspected archive report. The current
   production selection repeats clean-source, live outer-runtime and canonical
   signed-system-inventory checks.
3. The actual Debian `.changes` file must still identify the exact complete
   generated archive set. Every selected input is a distinct canonical regular
   direct output of that artifact directory. At most 64 archives, 1 GiB each
   and 8 GiB aggregate, are supported; JSON input/output is bounded to 128 MiB.
4. The existing real `dpkg-deb` readers re-inspect every archive. Content,
   ownership, configuration declarations, dependency closure, runtime projection
   and tool identity must match the sealed receipt. Archive metadata remains
   distinct from an observed installed runtime.
5. The existing fixed official baseline inspector rechecks the complete pinned
   ZIP, inner archives, maintainer-script/control metadata and runtime anchors.
   Native Debian version comparison must establish that its actual CLI version
   is strictly older than the same candidate CLI archive.
6. Before publishing a plan, the original source/runtime and selected inventory
   are rechecked, the acceptance cohort must be unchanged, and captured input
   bytes must still match the inspected bytes. Failed reinspection never
   publishes a plan or erases an earlier error.

A deadline failure keeps the result failed without starting another lengthy
verification after expiry; it explicitly records that final identity was not
rechecked and publishes no plan.

These are bounded same-run consistency checks, not independent attestation or
a filesystem transaction against concurrent writers.

## Exact planned migration

The historical set is the fixed official `v0.1.20260608` ZIP whose actual
Debian package version is `0.1.20260609~noble`. Its concrete CLI subset has five
`amd64` packages. The current subset has those five components as `all` plus
`darling-core-native:amd64`. The plan binds actual archive bytes and identities,
records native launcher/server/mldr ownership transferring from `darling-core`
to the new native package, and requires the reverse transfer plus native-package
removal on rollback. It retains excluded GUI/developer variants separately and
lists unresolved native dependency clauses for both sets.

The baseline's published-byte/tag association does not become independent
source-to-binary provenance. Its original [provenance limitations](PACKAGE-BASELINE.md)
remain in the plan. The candidate's archive-derived runtime projection likewise
does not inherit source-installed runtime qualification.

## Missing execution capabilities

The plan always lists these three blockers; no input can switch them to passed:

| Blocker | Required next implementation/evidence |
| --- | --- |
| `private_package_root` | A transaction-capable private root with actually installed native dependencies, native resolver evidence, private mount/PID/database state, bounded owned-process teardown and unchanged outer runtime |
| `installed_metadata_finalization` | The implemented normal package finalizer must be observed in the actual target dependency/runtime installation, with settled package states, the exact installed generations and partial update/removal witnesses |
| `packaged_runtime_witness` | Independent baseline/candidate package-state, ordinary guest, retained-prefix and rollback observations bound to those exact installed archives |

The existing [native isolation control](package-isolation/README.md) runs a
fixed read-only `dpkg-query`; its success does not make it an arbitrary-command
package supervisor. Its safeguards must remain intact when a separate executor
is developed. Copying a package database does not install its claimed native
dependencies, and deleting an isolated root does not prove native rollback.

### Normal component-install metadata finalization

`debian/rules` stages packages one CMake component at a time. The
ordinary-install generation and payload finalizers deliberately run only for a
full install. The new [normal package finalizer](../debian/guest-metadata.md)
therefore composes `generation.manifest` and `payloads.manifest` during core
configuration and file-trigger processing, after package payload transformations.
It uses the exact installed component catalogs and shared ordinary payload
recorder; unlisted objects receive no defaults.

Both the catalog directory and lower payload tree use `interest-noawait`.
A bounded native control shows why this matters: reinstalling the native
dependency alone can return dpkg exit zero with an awaited core trigger still
pending and the native package still triggers-awaited. The noawait lane runs
the core trigger and reaches installed state for both packages. Qualification
must independently require every selected package to be fully configured,
with no pending/awaited triggers and matching completed metadata; a command's
exit zero is insufficient.

The ordinary-host controls use small test-authored archives, the production
finalizer/maintainer scripts and an explicit shutdown stand-in. They do not
install the authentic baseline, actual candidate dependencies or Darling guest
runtime. The execution blocker remains until those target observations exist.

## Genuine execution still required

The plan describes two future lanes: fresh candidate install followed by native
removal; and authentic baseline install, existing-prefix setup, candidate
upgrade, then native rollback to the exact baseline. Both need real configured
package states, native ownership/content observations, ordinary guest execution,
verified shutdown and preserved outer runtime. Upgrade/removal/rollback failures
remain failures even if teardown later succeeds. Native removal must check
expected conffile and prefix retention, separately from executable removal.

Only those real operations may supply `results/package-lifecycle.status` and
the four `guest-packages.install`, `.upgrade`, `.remove`, `.rollback` cases in
`delivery-runtime/results/package-lifecycle.xml`. Preparation supplies none.

## Local controls and provenance

```sh
python3 -I tools/upstream-sudo/tests/package-lifecycle.py
```

Recommended standalone recipe CTest name: `upstream_sudo_package_lifecycle`.
The suite reuses the existing candidate and baseline native fixture builders;
it compiles one small native ELF with `cc` and uses actual `dpkg-deb` containers,
tar readers, package relationships, phase checks and `dpkg --compare-versions`.
Prior guest/live qualification and release pins are explicitly modeled only in
test-local Python patches. Production has no such options. Missing required
tools fail the suite, and no maintainer script, guest or package install runs.

Controls cover each missing/failed prerequisite, exact source/run/phase binding,
archive and baseline drift, missing native packages, version ordering, changed
maintainer scripts, final verification failure, immutable output and successful
preparation that still remains NOT_EXECUTED. The existing failed observations
and earlier guest ledger are not replaced by these controls.

Implementation reuses project acceptance/inspection code and independently
organizes the required lifecycle observations. Native operation semantics are
documented by Debian's [dpkg manual](https://manpages.debian.org/unstable/dpkg/dpkg.1.en.html)
and [maintainer-script policy](https://www.debian.org/doc/debian-policy/ch-maintainerscripts.html).
No external implementation, restricted source or binary instructions were copied.
