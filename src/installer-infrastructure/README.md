# Installer infrastructure

The shared BOM reader is maintained in the pinned bomutils fork and used by both lsbom and the installer engine. mkbom retains the upstream writer. The installer builds the SQLite journal and recovery utility by default; native BOM and plist receipts remain authoritative.

Guest qualification run #2 passed the opt-in implementation on the previous installer pin, including BOM upgrade, SQLite VFS replay and GUI installation. This promotion integrates the same implementations with the newer pre-upgrade ordering and removes their build switches. Qualification of these exact default pins is required before merging into the active sudo branch.

## Recovery

`installer-journal status` reports unresolved attempts; `cancel ID` is limited to Prepared. Root may reconcile an interrupted attempt using `reconcile ID restore-receipts|finish-receipts|manual-verified NOTE`. Verify actual payload and script effects independently before reconciling. Receipt restoration is not a general filesystem or package-script rollback.

Standalone `uninstaller` and `pkgutil --forget` take the installation lease and check for unresolved attempts before changing files. Both use the shared receipt publisher to remove the BOM and plist. Only the uninstaller removes payload files. Neither action creates an undo record for payload removal.

## Validation

Run `sh src/installer-infrastructure/qualify-host.sh` from a checkout with the pinned components. The script compares all ten supported CLI modes against the original pinned lsbom, tests malformed and large multi-leaf fixtures and exercises the journal and receipt replay. Enable only `DARLING_INSTALLER_INFRA_TESTS` to build the guest test executable. No runtime selection switches are required.

Debug-only raw BOM block dumps, alternate tree variants and large receipt limits still require follow-up. All six superseded installer parser files are physically removed, and the standalone receipt lookup test now builds the common reader. The final pin contains these deletions of unused files and the regression script update; host qualification passed again after removal. The final qualification also packages the isolated signed upstream sudo stage, verifies the installed entries and native receipt, and requires a resolved journal. The staged executables are not run.

## Provenance

Based on the pinned GPL-2.0-or-later bomutils format definitions and lsbom traversal by Fabian Renn and contributors. SQLite is the existing public-domain library. No private Apple code was used.
