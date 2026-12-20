# Installer infrastructure candidates

The parent branch follows the sudo/libarchive candidate and the installer
receipt publication checkpoint. These sources and patches are intentionally
not wired into the default guest build yet.

## Shared BOM reader

The existing bomutils reader in lsbom mixes block lookup, path traversal, and
presentation. BomReader extracts that traversal into a reusable structured API
using bomutils' pinned format definitions, preserving leaf order for lsbom and
resolving parent paths for installer consumers. The trial bomutils patch
retains its CLI formatter. The trial installer patch replaces the BOMStore
and BOMFilesBTree implementation behind the existing installer interfaces
when DARLING_INSTALLER_SHARED_BOM is enabled. No native receipt format changes.
The writer remains upstream bomutils mkbom.

Pinned bomutils: c2796cb074aa81e122b16a42164b62945de9a293.
Pinned installer: c4a79b3f3885f251e7d01e8c8450998f83c2f793.

Compatibility boundaries before adoption:

- Size64, alternate tree variants and real package BOMs still need guest and
  corpus qualification; the trial installer preserves its existing size64=0.
- The installer interface assumes root item id 1. Other roots are rejected
  by the trial adapter rather than remapped without evidence.
- The lsbom trial retains normal formatting/filter switches but not the raw
  block-dump diagnostics from high -D levels. Restore or explicitly retire
  those diagnostics before replacing tooling for wider use.
- The new reader holds structured entries in memory; memory and directory
  lookup performance still need qualification. An optimized host CLI
  smoke benchmark (10,101 paths, 13 launches, -O2, path-only mode) measured
  9.50 ms for the pinned CLI and 9.24 ms for the tuned shared-reader trial;
  matching output was verified. This is not a guest benchmark or proof of
  statistically significant speedup. Run BENCHMARK=1 for a local comparison.
- Both consumers use the same implementation source; linking into a single
  reusable library target and deleting old parser code comes after validating
  the cross-build and guest consumer contracts.

## SQLite journal

InstallJournal uses the already pinned guest sqlite3 API. It stores attempts,
not installed-package metadata. The private database uses a versioned schema,
bound SQL statements, a database-enforced single unresolved attempt, and
compare-and-set phase transitions. Native .plist and .bom files remain
authoritative.

Prepared -> Applying -> Publishing -> Committed

Prepared may become Failed before effects begin. Applying/Publishing may become
NeedsReview, which remains unresolved until explicit Reconciled. A process
exit leaves the last durable phase in place; neither opening the journal nor
starting another install auto-clears an unresolved attempt. JournalAttempt
records failed/unresolved state on normal exception unwinding.

The installer patch optionally wires the journal into the shared CLI/GUI
component installer before preflight, removal or payload work and commits
the recorded attempt after native receipt publication. It is off by default.
It does not cover Distribution-level check scripts, uninstall commands,
pkgutil forget, concurrent writers using the old installer, or crash recovery
of native files. The private database is not a replacement for receipts.
There is no auto-rollback or invented transactional filesystem behavior.
An explicit reconciliation tool, journal location/permissions qualification,
BOM/plist pair publication, and a complete upgrade recovery protocol must be
validated before default activation.

## Reproduce

From the parent checkout with all three submodules populated:

    sh src/installer-infrastructure/qualify-host.sh

The script copies the source submodules, applies the patches only to temporary
copies, compiles the two lsbom frontends plus installer adapter, tests a
724-entry multi-leaf and empty tree in ten CLI modes, and verifies negative
fixtures and existing receipt lookup. It compiles the journal against the
pinned SQLite header (3.32.3), links a host SQLite library and demonstrates
phase validity, a second writer being refused, process-exit persistence,
exception unwind, explicit reconciliation and SQLite database integrity.

Host development requirements: C++11 compiler, git, Python 3 with sqlite3,
and host SQLite library (development linker package, or set SQLITE_LIBS for
an explicit host library). No new runtime dependency was introduced. Tests run
on Debian 13 with SQLite 3.46.1 and the pinned guest header; guest dylib and
Darwin VFS behavior are not qualified by this test.

Trial patches are under patches/. Apply to isolated submodule branches only,
then build with DARLING_INSTALLER_SHARED_BOM and
DARLING_INSTALLER_SQLITE_JOURNAL enabled and run existing guest installer,
receipt, upgrade, failure and signed sudo integration suites. Do not merge
or activate defaults until those pass. Keep pulling the validated archive
and compression pins into the parent integration candidate.

## Provenance

Existing GPL-2.0-or-later bomutils format definitions and lsbom traversal and
formatter at the pinned commit (copyright Fabian Renn, with contributions
by Joseph Coffland, Julian Devlin and Baron Roberts) are used in the refactor.
The candidate source uses those headers without vendoring; the trial patch
retains the original lsbom copyright and license. SQLite is the existing
public-domain library. Journal state transitions and test fixtures are
original. No private Apple code, disassembly or restricted material was used.
