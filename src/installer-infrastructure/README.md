# Installer infrastructure

The shared BOM reader is maintained in the pinned bomutils fork and used by both lsbom and the installer engine. mkbom retains the upstream writer. The installer builds the SQLite journal and recovery utility by default; native BOM and plist receipts remain authoritative.

Guest qualification run #2 passed the opt-in implementation on the previous installer pin, including BOM upgrade, SQLite VFS replay and GUI installation. This promotion integrates the same implementations with the newer pre-upgrade ordering and removes their build switches. Guest runs #3 and #4 validated the default implementation; the result is integrated into the active sudo branch. The lifecycle follow-up shares journal admission, preflight snapshots and native publication across install, uninstall and forget. Schema v3 migrates existing v2 journals, defaulting historical operations to install.

## Recovery

`installer-journal status` reports unresolved attempts; `cancel ID` is limited to Prepared. Root may reconcile an interrupted attempt using `reconcile ID restore-receipts|finish-receipts|manual-verified NOTE`. Verify actual payload and script effects independently before reconciling. Receipt restoration is not a general filesystem or package-script rollback.

Standalone `uninstaller` and `pkgutil --forget` take the installation lease and check for unresolved attempts before changing files. Both use the shared receipt publisher to remove the BOM and plist. Only the uninstaller removes payload files. Both record the native before/after receipt pair before mutation. Neither action creates an undo record for payload removal.

## Validation

Run `sh src/installer-infrastructure/qualify-host.sh` from a checkout with the pinned components. The script compares eleven CLI modes (including historical level-one diagnostics) against the original pinned lsbom, tests malformed and large multi-leaf fixtures and exercises the journal and receipt replay. Enable only `DARLING_INSTALLER_INFRA_TESTS` to build the guest test executable. No runtime selection switches are required.

The lifecycle tests cover alternate root numbering, removal replay, schema migration, oversized receipt refusal before payload mutation, and guest forget/uninstall including failure. Uninstall requires a BOM; forget removes only native receipts. Receipts remain bounded at 64 MiB per image until streaming snapshots are implemented; other BOM tree layouts (including nonempty Size64/HLIndex) require representative fixtures. Level-two block lookup and level-four raw attribute dumps now use checked shared-reader offsets; higher debug output ordering is not byte-identical to the historical interleaved traversal. Journaling cannot undo arbitrary payload or script effects. Filesystem snapshots must not be assumed to cover external install targets or other guest processes. All six superseded installer parser files are physically removed, and the standalone receipt lookup test now builds the common reader. The final pin contains these deletions of unused files and the regression script update; host qualification passed again after removal. The final qualification also packages the isolated signed upstream sudo stage, verifies the installed entries and native receipt, and requires a resolved journal. The staged executables are not run.

## Provenance

Based on the pinned GPL-2.0-or-later bomutils format definitions and lsbom traversal by Fabian Renn and contributors. SQLite is the existing public-domain library. No private Apple code was used.

## Upstream preparation and rollback boundary

- bomutils: shared checked reader and restored diagnostics, with standalone build and guest build support. Proposed PR title: "Share BOM path traversal and preserve lsbom diagnostics".
- Darling installer: one receipt transaction across install, uninstall and forget, preserving native plist/BOM receipts. Proposed paired PR title: "Journal package lifecycle operations and stage receipt snapshots before effects". The installer changes depend on the parent Darling infrastructure and the shared reader pin; submit together or in dependency order.
- Filesystem rollback is separate from receipt replay. A copy-on-write or filesystem snapshot of a dedicated guest volume could eventually provide a bounded rollback domain, but arbitrary alternate install targets and scripts can modify other filesystems. Do not advertise or implement automatic general rollback without a qualified volume and execution boundary.

No private Apple code was used in either component.
